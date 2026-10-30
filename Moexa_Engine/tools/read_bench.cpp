// Expert-read benchmark for the Moexa engine (ADR 0014, ADR 0016).
//
// Reads expert-sized blocks at random aligned offsets across one or more
// files or block devices with DirectReader, in batches of `batch` reads that
// are all in flight at once (like the top-k experts of one layer, spread over
// drives round-robin). Reports throughput and per-batch latency. This replaces
// the Windows-only tools/ssd_read_bench.py and also runs on the board.
//
// Usage: moexa_read_bench EXPERT_MB BATCHES BATCH THREADS_PER_DRIVE FILE [FILE...]
//        moexa_read_bench --create SIZE_GB FILE   (writes an incompressible test file)
// Results describe the tested drives only.
#include "moexa/direct_reader.hpp"

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <random>
#include <string>
#include <vector>

namespace {

std::uint64_t file_size(const std::string & path) {
    std::ifstream f(path, std::ios::binary | std::ios::ate);
    if (!f) throw std::runtime_error("cannot open " + path);
    return static_cast<std::uint64_t>(f.tellg());
}

int create(double size_gb, const std::string & path) {
    const std::uint64_t total = static_cast<std::uint64_t>(size_gb * 1e9) / moexa::kDirectAlign * moexa::kDirectAlign;
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    std::mt19937_64 rng(7);
    std::vector<std::uint64_t> chunk(8 << 20 >> 3);  // 8 MiB of random words
    for (auto & w : chunk) w = rng();
    for (std::uint64_t done = 0; done < total;) {
        const std::uint64_t n = std::min<std::uint64_t>(total - done, chunk.size() * 8);
        out.write(reinterpret_cast<const char *>(chunk.data()), static_cast<std::streamsize>(n));
        done += n;
    }
    std::printf("wrote %.2f GB to %s\n", total / 1e9, path.c_str());
    return out ? 0 : 1;
}

}  // namespace

int main(int argc, char ** argv) {
    if (argc == 4 && std::string(argv[1]) == "--create") {
        return create(std::atof(argv[2]), argv[3]);
    }
    if (argc < 6) {
        std::fprintf(stderr,
                     "usage: %s EXPERT_MB BATCHES BATCH THREADS_PER_DRIVE FILE [FILE...]\n"
                     "       %s --create SIZE_GB FILE\n", argv[0], argv[0]);
        return 2;
    }
    const double expert_mb = std::atof(argv[1]);
    const int batches = std::atoi(argv[2]);
    const int batch = std::atoi(argv[3]);
    const unsigned threads = static_cast<unsigned>(std::atoi(argv[4]));
    std::vector<std::string> files(argv + 5, argv + argc);
    const std::uint64_t bytes =
        (static_cast<std::uint64_t>(expert_mb * 1024 * 1024) + moexa::kDirectAlign - 1) / moexa::kDirectAlign * moexa::kDirectAlign;
    if (bytes == 0 || batches < 1 || batch < 1 || threads < 1) {
        std::fprintf(stderr, "all sizes and counts must be positive\n");
        return 2;
    }
    std::vector<std::uint64_t> slots;
    for (const auto & f : files) {
        slots.push_back(file_size(f) / bytes);
        if (slots.back() == 0) {
            std::fprintf(stderr, "%s is smaller than one expert\n", f.c_str());
            return 2;
        }
    }

    moexa::DirectReader reader(files, threads);
    std::vector<std::unique_ptr<moexa::AlignedBuffer>> bufs;
    for (int i = 0; i < batch; ++i) bufs.push_back(std::make_unique<moexa::AlignedBuffer>(bytes));
    std::mt19937_64 rng(42);
    std::vector<double> latency_ms;
    std::uint32_t next_drive = 0;
    const auto start = std::chrono::steady_clock::now();
    for (int b = 0; b < batches; ++b) {
        const auto t0 = std::chrono::steady_clock::now();
        std::vector<std::future<void>> done;
        for (int i = 0; i < batch; ++i) {
            const std::uint32_t d = next_drive++ % files.size();  // round-robin, like StripedLayout
            const std::uint64_t slot = rng() % slots[d];
            done.push_back(reader.read(d, slot * bytes, bufs[i]->data(), bytes));
        }
        for (auto & f : done) f.get();
        latency_ms.push_back(std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count());
    }
    const double seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
    std::sort(latency_ms.begin(), latency_ms.end());
    const auto pct = [&](double p) { return latency_ms[std::min(latency_ms.size() - 1, static_cast<std::size_t>(p * latency_ms.size()))]; };
    std::printf("measured on the tested drives only\n");
    std::printf("drives %zu  expert %.1f MB  batch %d  threads/drive %u  batches %d\n", files.size(),
                bytes / 1048576.0, batch, threads, batches);
    std::printf("throughput %.2f GB/s  batch latency p50 %.1f ms  p99 %.1f ms\n",
                static_cast<double>(bytes) * batch * batches / seconds / 1e9, pct(0.5), pct(0.99));
    return 0;
}
