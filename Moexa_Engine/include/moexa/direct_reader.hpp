// Parallel direct (unbuffered) reads of experts from several drives (ADR 0016).
//
// Each drive gets its own worker threads and queue, so the top-k experts of a
// layer, placed on different drives by StripedLayout, are read in parallel.
// Reads bypass the OS page cache (O_DIRECT on Linux, FILE_FLAG_NO_BUFFERING on
// Windows), as measured in tools/ssd_read_bench.py; offsets, sizes and buffers
// must therefore be multiples of the alignment (4096 bytes).
//
// This is a portable thread-pool version. On the board, an io_uring backend can
// replace the workers behind the same interface.
#pragma once

#include <algorithm>
#include <condition_variable>
#include <cstdint>
#include <cstdlib>
#include <deque>
#include <future>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <malloc.h>
#else
#include <fcntl.h>
#include <unistd.h>
#endif

namespace moexa {

constexpr std::uint64_t kDirectAlign = 4096;

inline bool is_aligned(std::uint64_t v) { return v % kDirectAlign == 0; }

// Page-aligned buffer suitable for direct reads.
class AlignedBuffer {
public:
    explicit AlignedBuffer(std::size_t bytes) : size_(bytes) {
        if (!is_aligned(bytes) || bytes == 0) throw std::invalid_argument("buffer size must be a positive multiple of 4096");
#ifdef _WIN32
        data_ = _aligned_malloc(bytes, kDirectAlign);
#else
        if (posix_memalign(&data_, kDirectAlign, bytes) != 0) data_ = nullptr;
#endif
        if (!data_) throw std::bad_alloc();
    }
    ~AlignedBuffer() {
#ifdef _WIN32
        _aligned_free(data_);
#else
        std::free(data_);
#endif
    }
    AlignedBuffer(const AlignedBuffer &) = delete;
    AlignedBuffer & operator=(const AlignedBuffer &) = delete;
    void * data() { return data_; }
    std::size_t size() const { return size_; }

private:
    void * data_ = nullptr;
    std::size_t size_;
};

// One file or block device opened for unbuffered reads.
class DirectFile {
public:
    explicit DirectFile(const std::string & path) {
#ifdef _WIN32
        handle_ = CreateFileA(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING,
                              FILE_FLAG_NO_BUFFERING, nullptr);
        if (handle_ == INVALID_HANDLE_VALUE) throw std::runtime_error("cannot open " + path);
#else
        fd_ = ::open(path.c_str(), O_RDONLY | O_DIRECT);
        if (fd_ < 0) throw std::runtime_error("cannot open " + path);
#endif
    }
    ~DirectFile() {
#ifdef _WIN32
        CloseHandle(handle_);
#else
        ::close(fd_);
#endif
    }
    DirectFile(const DirectFile &) = delete;
    DirectFile & operator=(const DirectFile &) = delete;

    // Reads exactly `bytes` at `offset` into `dst`; all three must be aligned.
    void read(std::uint64_t offset, void * dst, std::uint64_t bytes) const {
        if (!is_aligned(offset) || !is_aligned(bytes) || !is_aligned(reinterpret_cast<std::uintptr_t>(dst))) {
            throw std::invalid_argument("direct reads need 4096-byte aligned offset, size and buffer");
        }
        auto * out = static_cast<char *>(dst);
        std::uint64_t done = 0;
        while (done < bytes) {
            // Large requests are split so each call stays under 32-bit limits.
            const std::uint64_t chunk = std::min<std::uint64_t>(bytes - done, 1ull << 30);
#ifdef _WIN32
            OVERLAPPED ov{};
            const std::uint64_t at = offset + done;
            ov.Offset = static_cast<DWORD>(at & 0xFFFFFFFFu);
            ov.OffsetHigh = static_cast<DWORD>(at >> 32);
            DWORD got = 0;
            if (!ReadFile(handle_, out + done, static_cast<DWORD>(chunk), &got, &ov) || got != chunk) {
                throw std::runtime_error("short or failed direct read");
            }
#else
            const ssize_t got = ::pread(fd_, out + done, chunk, static_cast<off_t>(offset + done));
            if (got != static_cast<ssize_t>(chunk)) throw std::runtime_error("short or failed direct read");
#endif
            done += chunk;
        }
    }

private:
#ifdef _WIN32
    HANDLE handle_ = INVALID_HANDLE_VALUE;
#else
    int fd_ = -1;
#endif
};

// Per-drive worker pools; read() returns a future that completes when the data is in dst.
class DirectReader {
public:
    DirectReader(const std::vector<std::string> & paths, unsigned threads_per_drive) {
        if (paths.empty() || threads_per_drive == 0) throw std::invalid_argument("need drives and threads");
        for (const auto & path : paths) {
            drives_.push_back(std::make_unique<Drive>(path, threads_per_drive));
        }
        for (auto & drive : drives_) {
            for (unsigned t = 0; t < threads_per_drive; ++t) {
                drive->workers.emplace_back([d = drive.get(), t] { d->run(t); });
            }
        }
    }

    ~DirectReader() {
        for (auto & drive : drives_) drive->stop();
    }

    DirectReader(const DirectReader &) = delete;
    DirectReader & operator=(const DirectReader &) = delete;

    std::future<void> read(std::uint32_t drive, std::uint64_t offset, void * dst, std::uint64_t bytes) {
        if (drive >= drives_.size()) throw std::out_of_range("drive out of range");
        return drives_[drive]->submit(offset, dst, bytes);
    }

    std::size_t drives() const { return drives_.size(); }

private:
    struct Request {
        std::uint64_t offset;
        void * dst;
        std::uint64_t bytes;
        std::promise<void> done;
    };

    struct Drive {
        // One handle per worker: on Windows, I/O on a handle opened without
        // FILE_FLAG_OVERLAPPED is serialized, so a shared handle would allow
        // only one read in flight per drive (measured: 1.6 vs 2.5 GB/s).
        Drive(const std::string & path, unsigned threads) {
            for (unsigned t = 0; t < threads; ++t) files.push_back(std::make_unique<DirectFile>(path));
        }

        std::future<void> submit(std::uint64_t offset, void * dst, std::uint64_t bytes) {
            Request req{offset, dst, bytes, {}};
            auto fut = req.done.get_future();
            {
                std::lock_guard<std::mutex> lock(mu);
                if (stopping) throw std::runtime_error("reader is stopping");
                queue.push_back(std::move(req));
            }
            cv.notify_one();
            return fut;
        }

        void run(unsigned worker) {
            const DirectFile & file = *files[worker];
            for (;;) {
                Request req;
                {
                    std::unique_lock<std::mutex> lock(mu);
                    cv.wait(lock, [this] { return stopping || !queue.empty(); });
                    if (queue.empty()) return;  // stopping and drained
                    req = std::move(queue.front());
                    queue.pop_front();
                }
                try {
                    file.read(req.offset, req.dst, req.bytes);
                    req.done.set_value();
                } catch (...) {
                    req.done.set_exception(std::current_exception());
                }
            }
        }

        void stop() {
            {
                std::lock_guard<std::mutex> lock(mu);
                stopping = true;
            }
            cv.notify_all();
            for (auto & w : workers) w.join();
        }

        std::vector<std::unique_ptr<DirectFile>> files;
        std::mutex mu;
        std::condition_variable cv;
        std::deque<Request> queue;
        bool stopping = false;
        std::vector<std::thread> workers;
    };

    std::vector<std::unique_ptr<Drive>> drives_;
};

}  // namespace moexa
