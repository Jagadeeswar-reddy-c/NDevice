// Placement of MoE experts across striped NVMe drives (ADR 0014, ADR 0016).
//
// Each expert is stored whole on one drive, so one miss is one large read
// (4-16 MB reads ran near the drive's limit in docs/reports/ssd-read.md).
// Experts are dealt round-robin by global index (layer * experts + expert), so
// the top-k experts of one layer usually land on different drives and can be
// read in parallel. Offsets are aligned for O_DIRECT reads.
#pragma once

#include <cstdint>
#include <stdexcept>

namespace moexa {

struct ExpertLocation {
    std::uint32_t drive;
    std::uint64_t offset;  // bytes from the start of the drive's model region
    std::uint64_t bytes;   // unpadded expert size to read
};

class StripedLayout {
public:
    StripedLayout(std::uint32_t drives, std::uint32_t layers, std::uint32_t experts_per_layer,
                  std::uint64_t expert_bytes, std::uint64_t alignment = 4096)
        : drives_(drives), layers_(layers), experts_(experts_per_layer), bytes_(expert_bytes),
          align_(alignment) {
        if (drives == 0 || layers == 0 || experts_per_layer == 0 || expert_bytes == 0) {
            throw std::invalid_argument("drives, layers, experts and expert size must be positive");
        }
        if (alignment == 0 || (alignment & (alignment - 1)) != 0) {
            throw std::invalid_argument("alignment must be a power of two");
        }
        slot_ = (expert_bytes + alignment - 1) / alignment * alignment;
    }

    ExpertLocation locate(std::uint32_t layer, std::uint32_t expert) const {
        if (layer >= layers_ || expert >= experts_) {
            throw std::out_of_range("layer or expert out of range");
        }
        const std::uint64_t g = static_cast<std::uint64_t>(layer) * experts_ + expert;
        return ExpertLocation{static_cast<std::uint32_t>(g % drives_), (g / drives_) * slot_, bytes_};
    }

    // Bytes the model region needs on drive d (whole slots, including padding).
    std::uint64_t drive_bytes(std::uint32_t d) const {
        if (d >= drives_) throw std::out_of_range("drive out of range");
        const std::uint64_t total = static_cast<std::uint64_t>(layers_) * experts_;
        const std::uint64_t slots = total / drives_ + (d < total % drives_ ? 1 : 0);
        return slots * slot_;
    }

    std::uint64_t slot_bytes() const { return slot_; }
    std::uint32_t drives() const { return drives_; }

private:
    std::uint32_t drives_, layers_, experts_;
    std::uint64_t bytes_, align_, slot_;
};

}  // namespace moexa
