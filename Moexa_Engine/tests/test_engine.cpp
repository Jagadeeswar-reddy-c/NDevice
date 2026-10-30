// Deterministic, hand-checked tests for the Moexa engine building blocks.
#include "moexa/direct_reader.hpp"
#include "moexa/expert_cache.hpp"
#include "moexa/expert_layout.hpp"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <vector>

// Variadic so braced arguments such as ExpertKey{0, 2} pass through whole.
#define CHECK(...)                                                                      \
    do {                                                                                \
        if (!(__VA_ARGS__)) {                                                           \
            std::fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #__VA_ARGS__); \
            std::exit(1);                                                               \
        }                                                                               \
    } while (0)

using moexa::ExpertCache;
using moexa::ExpertKey;
using moexa::StripedLayout;

static void lru_evicts_least_recent() {
    ExpertCache c(30);  // room for three 10-byte experts
    CHECK(c.insert({0, 1}, 10)->empty());
    CHECK(c.insert({0, 2}, 10)->empty());
    CHECK(c.insert({0, 3}, 10)->empty());
    CHECK(c.lookup({0, 1}));  // 1 becomes most recent; 2 is now least recent
    auto ev = c.insert({0, 4}, 10);
    CHECK(ev && ev->size() == 1 && (*ev)[0] == ExpertKey{0, 2});
    CHECK(!c.contains({0, 2}) && c.contains({0, 1}) && c.used_bytes() == 30);
}

static void hit_rate_counts_lookups() {
    ExpertCache c(100);
    c.insert({1, 0}, 10);
    CHECK(c.lookup({1, 0}));
    CHECK(!c.lookup({1, 1}));
    CHECK(c.hits() == 1 && c.misses() == 1 && c.hit_rate() == 0.5);
}

static void pinned_experts_survive() {
    ExpertCache c(20);
    c.insert({0, 1}, 10);
    c.insert({0, 2}, 10);
    CHECK(c.pin({0, 1}));
    auto ev = c.insert({0, 3}, 10);  // must evict 2, not the pinned 1
    CHECK(ev && ev->size() == 1 && (*ev)[0] == ExpertKey{0, 2});
    CHECK(c.pin({0, 3}));
    CHECK(!c.insert({0, 4}, 10));  // everything pinned: refused, nothing changed
    CHECK(c.size() == 2 && c.used_bytes() == 20);
    CHECK(c.unpin({0, 1}) && !c.unpin({0, 1}) && !c.pin({9, 9}));
    CHECK(c.insert({0, 4}, 10));
    CHECK(!c.contains({0, 1}) && c.contains({0, 3}));
}

static void oversize_and_reinsert() {
    ExpertCache c(10);
    CHECK(!c.insert({0, 0}, 11));
    CHECK(c.insert({0, 0}, 10)->empty());
    CHECK(c.insert({0, 0}, 10)->empty() && c.used_bytes() == 10);  // resident: touched, not duplicated
}

static void layout_round_robin_and_alignment() {
    // 2 drives, 2 layers, 4 experts, 5000-byte experts -> 8192-byte slots.
    StripedLayout l(2, 2, 4, 5000);
    CHECK(l.slot_bytes() == 8192);
    auto a = l.locate(0, 0), b = l.locate(0, 1), c = l.locate(0, 2), d = l.locate(1, 3);
    CHECK(a.drive == 0 && a.offset == 0);
    CHECK(b.drive == 1 && b.offset == 0);
    CHECK(c.drive == 0 && c.offset == 8192);
    CHECK(d.drive == 1 && d.offset == 3 * 8192 && d.bytes == 5000);  // global index 7
    CHECK(l.drive_bytes(0) == 4 * 8192 && l.drive_bytes(1) == 4 * 8192);
    StripedLayout odd(2, 1, 3, 4096);  // 3 experts on 2 drives: 2 + 1 slots
    CHECK(odd.drive_bytes(0) == 2 * 4096 && odd.drive_bytes(1) == 4096);
}

static void layout_rejects_bad_input() {
    bool threw = false;
    try { StripedLayout(0, 1, 1, 1); } catch (const std::invalid_argument &) { threw = true; }
    CHECK(threw);
    threw = false;
    try { StripedLayout(1, 1, 1, 1, 3000); } catch (const std::invalid_argument &) { threw = true; }
    CHECK(threw);
    threw = false;
    try { StripedLayout(1, 1, 4, 1).locate(0, 4); } catch (const std::out_of_range &) { threw = true; }
    CHECK(threw);
}

// Each 4096-byte block of drive d holds the byte value (d * 16 + block) & 0xFF.
static std::uint8_t pattern(std::uint32_t drive, std::uint64_t block) {
    return static_cast<std::uint8_t>((drive * 16 + block) & 0xFF);
}

static void direct_reader_reads_both_drives_in_parallel() {
    namespace fs = std::filesystem;
    const fs::path dir = fs::temp_directory_path() / "moexa_engine_test";
    fs::create_directories(dir);
    const std::uint64_t blocks = 64;  // 256 KiB per drive
    std::vector<std::string> paths;
    for (std::uint32_t d = 0; d < 2; ++d) {
        const fs::path p = dir / ("drive" + std::to_string(d) + ".bin");
        std::ofstream out(p, std::ios::binary | std::ios::trunc);
        std::vector<char> block(moexa::kDirectAlign);
        for (std::uint64_t b = 0; b < blocks; ++b) {
            std::memset(block.data(), pattern(d, b), block.size());
            out.write(block.data(), static_cast<std::streamsize>(block.size()));
        }
        paths.push_back(p.string());
    }
    {
        moexa::DirectReader reader(paths, 2);
        CHECK(reader.drives() == 2);
        // Four 3-block reads, alternating drives, all in flight at once.
        struct Job { std::uint32_t drive; std::uint64_t first_block; };
        const Job jobs[] = {{0, 0}, {1, 5}, {0, 40}, {1, 61}};
        std::vector<std::unique_ptr<moexa::AlignedBuffer>> bufs;
        std::vector<std::future<void>> done;
        for (const Job & j : jobs) {
            bufs.push_back(std::make_unique<moexa::AlignedBuffer>(3 * moexa::kDirectAlign));
            done.push_back(reader.read(j.drive, j.first_block * moexa::kDirectAlign, bufs.back()->data(),
                                       3 * moexa::kDirectAlign));
        }
        for (std::size_t i = 0; i < done.size(); ++i) {
            done[i].get();
            const auto * bytes = static_cast<const std::uint8_t *>(bufs[i]->data());
            for (std::uint64_t k = 0; k < 3 * moexa::kDirectAlign; ++k) {
                CHECK(bytes[k] == pattern(jobs[i].drive, jobs[i].first_block + k / moexa::kDirectAlign));
            }
        }
        // A misaligned offset is reported through the future, not lost.
        moexa::AlignedBuffer buf(moexa::kDirectAlign);
        bool threw = false;
        auto bad = reader.read(0, 100, buf.data(), moexa::kDirectAlign);
        try { bad.get(); } catch (const std::invalid_argument &) { threw = true; }
        CHECK(threw);
        // Reading past the end fails instead of returning short data.
        threw = false;
        auto past = reader.read(1, blocks * moexa::kDirectAlign, buf.data(), moexa::kDirectAlign);
        try { past.get(); } catch (const std::runtime_error &) { threw = true; }
        CHECK(threw);
    }
    fs::remove_all(dir);
}

int main() {
    lru_evicts_least_recent();
    hit_rate_counts_lookups();
    pinned_experts_survive();
    oversize_and_reinsert();
    layout_round_robin_and_alignment();
    layout_rejects_bad_input();
    direct_reader_reads_both_drives_in_parallel();
    std::puts("moexa engine tests: all passed");
    return 0;
}
