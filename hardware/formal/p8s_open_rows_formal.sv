// Partition by bank identity, never by command values. The runner checks all 64.
module p8s_open_rows_formal #(
    parameter integer WATCH_BANK = 0
) (
    input wire clk, reset,
    input wire [11:0] command,
    input wire [23:0] target,
    input wire [67:0] activate_row,
    input wire [3:0] auto_precharge
);
    wire [3:0] rd, wr, fault;
    wire [67:0] issued_row;
    wire [63:0] opened;
    wire [1087:0] rows;
    p8s_open_rows dut (
        .clk(clk), .reset(reset), .command(command), .target(target),
        .activate_row(activate_row), .auto_precharge(auto_precharge),
        .read_issue(rd), .write_issue(wr), .issue_row(issued_row),
        .fault(fault), .bank_open(opened), .bank_row(rows)
    );
    function [17:0] state_after_prefix;
        input integer count;
        reg [17:0] state;
        reg [2:0] op;
        reg [5:0] address;
        integer j;
        begin
            state = reset ? 18'd0 : {opened[WATCH_BANK], rows[WATCH_BANK*17 +: 17]};
            for (j = 0; j < 4; j = j + 1) begin
                op = command[j*3 +: 3];
                address = target[j*6 +: 6];
                if (!reset && j < count) begin
                    if ((op == 5 && address[5:4] == (WATCH_BANK / 16)) ||
                        (op == 4 && address == WATCH_BANK))
                        state = 0;
                    else if (op == 1 && address == WATCH_BANK && !state[17])
                        state = {1'b1, activate_row[j*17 +: 17]};
                end
            end
            state_after_prefix = state;
        end
    endfunction
    wire [17:0] expected_next = state_after_prefix(4);
    // Also exercise the assembled issue-output path for each constant bank.
    // This is a single-bank routing equivalence check, not an arbitrary
    // mixed-bank issue-output proof. The metadata check above has free targets.
    localparam [5:0] ROUTE_BANK = WATCH_BANK;
    wire [3:0] route_rd, route_wr, route_fault;
    wire [67:0] route_row;
    wire [63:0] route_open;
    wire [1087:0] route_rows;
    p8s_open_rows route_dut (
        .clk(clk), .reset(reset), .command(command), .target({4{ROUTE_BANK}}),
        .activate_row(activate_row), .auto_precharge(auto_precharge),
        .read_issue(route_rd), .write_issue(route_wr), .issue_row(route_row),
        .fault(route_fault), .bank_open(route_open), .bank_row(route_rows)
    );
    reg [17:0] route_state;
    reg [3:0] want_rd, want_wr, want_fault;
    reg [67:0] want_row;
    reg [2:0] route_op;
    integer p;
    always @* begin
        route_state = {route_open[WATCH_BANK], route_rows[WATCH_BANK*17 +: 17]};
        want_rd = 0;
        want_wr = 0;
        want_fault = 0;
        want_row = 0;
        route_op = 0;
        for (p = 0; p < 4; p = p + 1) begin
            route_op = command[p*3 +: 3];
            if (!reset) begin
                if (route_op == 1) begin
                    want_fault[p] = route_state[17];
                    if (!route_state[17])
                        route_state = {1'b1, activate_row[p*17 +: 17]};
                end else if (route_op == 2 || route_op == 3) begin
                    want_fault[p] = !route_state[17] || auto_precharge[p];
                    if (!want_fault[p]) begin
                        want_rd[p] = route_op == 2;
                        want_wr[p] = route_op == 3;
                        want_row[p*17 +: 17] = route_state[16:0];
                    end
                end else if (route_op == 4 || route_op == 5)
                    route_state = 0;
                else if (route_op >= 6)
                    want_fault[p] = 1;
            end
        end
        assert(route_rd == want_rd);
        assert(route_wr == want_wr);
        assert(route_row == want_row);
        assert(route_fault == want_fault);
    end
    reg past_valid = 0;
    always @(posedge clk) begin
        past_valid <= 1;
        if (past_valid) begin
            assert(opened[WATCH_BANK] == $past(expected_next[17]));
            assert(rows[WATCH_BANK*17 +: 17] == $past(expected_next[16:0]));
        end
    end
endmodule
