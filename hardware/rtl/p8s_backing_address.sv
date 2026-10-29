// P8S NVM: proposed canonical backing-byte address, not a DDR4 controller.
//
// This block is only combinational wiring. It does not implement a DDR PHY,
// training, SPD, command/state decoding, arbitration, storage, or service timing.
// No signal here proves physical DIMM compatibility or a usable NVM backend.
//
// Inputs must already be normalized by a qualified upstream endpoint:
// - row is the selected bank's row recorded from ACT, not READ/WRITE address bits;
// - rank-specific address mirroring, if used, has been undone;
// - col is the data column after mode-correct burst sequencing;
// - byte_lane identifies one of the eight payload bytes on the x64 interface.
// DDR4 A10/AP and A12/BC control semantics belong in the upstream decoder.
//
// Proposed organization: 2 channels x 2 slots/channel x 2 ranks/slot x
// 4 bank groups x 4 banks/group x 2^17 rows x 2^10 columns x 8 bytes.
// This spans 2^37 payload bytes (128 GiB), before ECC, spares, or metadata.
// It is a private backing-store map, not the CPU physical-address mapping.
module p8s_backing_address (
    input  wire        channel,
    input  wire        slot,
    input  wire        rank,
    input  wire [1:0]  bg,
    input  wire [1:0]  ba,
    input  wire [16:0] row,
    input  wire [9:0]  col,
    input  wire [2:0]  byte_lane,
    output wire [36:0] backing_address
);
    // [36] channel, [35] slot, [34] rank, [33:32] BG, [31:30] BA,
    // [29:13] row, [12:3] column, [2:0] byte lane.
    assign backing_address = {channel, slot, rank, bg, ba, row, col, byte_lane};
endmodule
