// One channel: two logical sockets x two ranks x sixteen banks = 64 banks.
// Packed phase zero occupies each input/output vector's least significant bits.
module p8s_open_rows (
    input  wire          clk,
    input  wire          reset,
    input  wire [11:0]   command,
    input  wire [23:0]   target,
    input  wire [67:0]   activate_row,
    input  wire [3:0]    auto_precharge,
    output reg  [3:0]    read_issue,
    output reg  [3:0]    write_issue,
    output reg  [67:0]   issue_row,
    output reg  [3:0]    fault,
    output wire [63:0]   bank_open,
    output wire [1087:0] bank_row
);
    // target per phase = {slot, rank, bank_group[1:0], bank[1:0]}.
    wire [3:0] bank_read [0:63];
    wire [3:0] bank_write [0:63];
    wire [67:0] bank_issue_row [0:63];
    wire [3:0] bank_fault [0:63];
    genvar bank, phase;
    generate
        for (bank = 0; bank < 64; bank = bank + 1) begin: banks
            wire [3:0] bank_select;
            wire [3:0] rank_select;
            for (phase = 0; phase < 4; phase = phase + 1) begin: phases
                assign bank_select[phase] = target[phase*6 +: 6] == bank;
                assign rank_select[phase] = target[phase*6+4 +: 2] == (bank / 16);
            end
            p8s_row_bank state_cell (
                .clk(clk), .reset(reset), .command(command),
                .bank_select(bank_select), .rank_select(rank_select),
                .activate_row(activate_row), .auto_precharge(auto_precharge),
                .read_issue(bank_read[bank]), .write_issue(bank_write[bank]),
                .issue_row(bank_issue_row[bank]), .fault(bank_fault[bank]),
                .bank_open(bank_open[bank]), .bank_row(bank_row[bank*17 +: 17])
            );
        end
    endgenerate
    integer index;
    always @* begin
        read_issue = 0;
        write_issue = 0;
        issue_row = 0;
        fault = 0;
        for (index = 0; index < 64; index = index + 1) begin
            read_issue = read_issue | bank_read[index];
            write_issue = write_issue | bank_write[index];
            issue_row = issue_row | bank_issue_row[index];
            fault = fault | bank_fault[index];
        end
    end
endmodule
