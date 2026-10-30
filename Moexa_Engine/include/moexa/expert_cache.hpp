// Byte-budget LRU cache of MoE experts held in DRAM (ADR 0014, ADR 0016).
//
// Keys are (layer, expert). The cache stores no data itself; it decides which
// experts stay resident so the engine knows when to read from NVMe. Pinned
// experts (for example, prefetched ones still in use) are never evicted.
// Policy matches simulator/expert_cache.py "lru", which measured hit rates of
// 0.80-0.85 for GPT-OSS-20B at device-like cache sizes.
#pragma once

#include <cstdint>
#include <list>
#include <optional>
#include <unordered_map>
#include <vector>

namespace moexa {

struct ExpertKey {
    std::uint32_t layer = 0;
    std::uint32_t expert = 0;
    bool operator==(const ExpertKey & o) const { return layer == o.layer && expert == o.expert; }
};

struct ExpertKeyHash {
    std::size_t operator()(const ExpertKey & k) const {
        return (static_cast<std::size_t>(k.layer) << 32) ^ k.expert;
    }
};

class ExpertCache {
public:
    explicit ExpertCache(std::uint64_t capacity_bytes) : capacity_(capacity_bytes) {}

    // Counts a hit or miss; on a hit the expert becomes most recently used.
    bool lookup(const ExpertKey & key) {
        auto it = index_.find(key);
        if (it == index_.end()) {
            ++misses_;
            return false;
        }
        ++hits_;
        order_.splice(order_.end(), order_, it->second);
        return true;
    }

    bool contains(const ExpertKey & key) const { return index_.count(key) != 0; }

    // Makes room by evicting least recently used, unpinned experts. Returns the
    // evicted keys, or nothing if the expert cannot fit (too large, or too much
    // is pinned); the cache is then unchanged. Inserting a resident key touches it.
    std::optional<std::vector<ExpertKey>> insert(const ExpertKey & key, std::uint64_t bytes) {
        if (auto it = index_.find(key); it != index_.end()) {
            order_.splice(order_.end(), order_, it->second);
            return std::vector<ExpertKey>{};
        }
        if (bytes > capacity_) {
            return std::nullopt;
        }
        // Check first that enough unpinned bytes exist, so failure has no side effects.
        std::uint64_t freeable = capacity_ - used_;
        for (const Entry & e : order_) {
            if (freeable >= bytes) break;
            if (e.pins == 0) freeable += e.bytes;
        }
        if (freeable < bytes) {
            return std::nullopt;
        }
        std::vector<ExpertKey> evicted;
        for (auto it = order_.begin(); capacity_ - used_ < bytes;) {
            if (it->pins != 0) {
                ++it;
                continue;
            }
            used_ -= it->bytes;
            evicted.push_back(it->key);
            index_.erase(it->key);
            it = order_.erase(it);
        }
        order_.push_back(Entry{key, bytes, 0});
        index_[key] = std::prev(order_.end());
        used_ += bytes;
        return evicted;
    }

    // Pinned experts are skipped by eviction. Returns false if not resident.
    bool pin(const ExpertKey & key) {
        auto it = index_.find(key);
        if (it == index_.end()) return false;
        ++it->second->pins;
        return true;
    }

    bool unpin(const ExpertKey & key) {
        auto it = index_.find(key);
        if (it == index_.end() || it->second->pins == 0) return false;
        --it->second->pins;
        return true;
    }

    std::uint64_t capacity_bytes() const { return capacity_; }
    std::uint64_t used_bytes() const { return used_; }
    std::size_t size() const { return index_.size(); }
    std::uint64_t hits() const { return hits_; }
    std::uint64_t misses() const { return misses_; }
    double hit_rate() const {
        const std::uint64_t total = hits_ + misses_;
        return total ? static_cast<double>(hits_) / static_cast<double>(total) : 0.0;
    }

private:
    struct Entry {
        ExpertKey key;
        std::uint64_t bytes;
        std::uint32_t pins;
    };
    std::uint64_t capacity_;
    std::uint64_t used_ = 0;
    std::uint64_t hits_ = 0;
    std::uint64_t misses_ = 0;
    std::list<Entry> order_;  // front = least recently used
    std::unordered_map<ExpertKey, std::list<Entry>::iterator, ExpertKeyHash> index_;
};

}  // namespace moexa
