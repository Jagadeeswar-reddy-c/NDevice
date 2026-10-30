// Deterministic, hand-checked tests for the Moexa engine building blocks.
#include "moexa/expert_cache.hpp"
#include "moexa/expert_layout.hpp"

#include <cstdio>
#include <cstdlib>
#include <stdexcept>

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

int main() {
    lru_evicts_least_recent();
    hit_rate_counts_lookups();
    pinned_experts_survive();
    oversize_and_reinsert();
    layout_round_robin_and_alignment();
    layout_rejects_bad_input();
    std::puts("moexa engine tests: all passed");
    return 0;
}
