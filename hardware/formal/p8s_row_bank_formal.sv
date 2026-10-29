module p8s_row_bank_formal (
    input wire clk, reset,
    input wire [11:0] command,
    input wire [3:0] bank_select, rank_select, auto_precharge,
    input wire [67:0] activate_row
);
    wire [3:0] rd, wr, fault;
    wire [67:0] issued_row;
    wire opened;
    wire [16:0] row;
    p8s_row_bank dut (
        .clk(clk), .reset(reset), .command(command),
        .bank_select(bank_select), .rank_select(rank_select),
        .activate_row(activate_row), .auto_precharge(auto_precharge),
        .read_issue(rd), .write_issue(wr), .issue_row(issued_row),
        .fault(fault), .bank_open(opened), .bank_row(row)
    );
    // Algebraic transition specification, starting from arbitrary current state.
    wire [4:0] live;
    wire [16:0] saved [0:4];
    assign live[0] = opened;
    assign saved[0] = row;
    genvar p;
    generate for (p = 0; p < 4; p = p + 1) begin: spec
        wire [2:0] op = command[p*3 +: 3];
        wire is_access = op == 2 || op == 3;
        wire close_bank = (op == 4 && bank_select[p]) ||
                          (op == 5 && rank_select[p]);
        wire activate = op == 1 && bank_select[p] && !live[p];
        wire issue = !reset && bank_select[p] && is_access &&
                     live[p] && !auto_precharge[p];
        assign live[p+1] = !reset && !close_bank && (live[p] || activate);
        assign saved[p+1] = (reset || close_bank) ? 17'd0 :
                           (activate ? activate_row[p*17 +: 17] : saved[p]);
        always @* begin
            assert(rd[p] == (issue && op == 2));
            assert(wr[p] == (issue && op == 3));
            assert(issued_row[p*17 +: 17] == (issue ? saved[p] : 17'd0));
            assert(fault[p] == (!reset && bank_select[p] &&
                ((op == 1 && live[p]) ||
                 (is_access && (!live[p] || auto_precharge[p])) || op >= 6)));
            assert(!(rd[p] && wr[p]));
            assert(!(fault[p] && (rd[p] || wr[p])));
        end
    end endgenerate
    reg past_valid = 0;
    always @(posedge clk) begin
        past_valid <= 1;
        if (past_valid) begin
            assert(opened == $past(live[4]));
            assert(row == $past(saved[4]));
            if ($past(reset)) begin
                assert(!opened);
                assert(row == 0);
            end
        end
    end
endmodule
