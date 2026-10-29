// Logical row metadata only. No payload cells, DDR pin decode or timing checks.
// Four normalized command phases are processed in order before one state edge.
module p8s_row_bank (
    input  wire        clk,
    input  wire        reset,
    input  wire [11:0] command,
    input  wire [3:0]  bank_select,
    input  wire [3:0]  rank_select,
    input  wire [67:0] activate_row,
    input  wire [3:0]  auto_precharge,
    output reg  [3:0]  read_issue,
    output reg  [3:0]  write_issue,
    output reg  [67:0] issue_row,
    output reg  [3:0]  fault,
    output reg         bank_open,
    output reg  [16:0] bank_row
);
    // Internal normalized opcodes, NOT DDR4 command-pin encodings.
    localparam [2:0] NOP = 0, ACT = 1, RD = 2, WR = 3, PRE = 4, PREA = 5;
    reg [4:0] open_step;
    reg [16:0] row_step [0:4];
    integer phase;

    always @* begin
        open_step = 0;
        row_step[0] = 0;
        if (!reset) begin
            open_step[0] = bank_open;
            row_step[0] = bank_row;
        end
        read_issue = 0;
        write_issue = 0;
        issue_row = 0;
        fault = 0;
        for (phase = 0; phase < 4; phase = phase + 1) begin
            open_step[phase + 1] = open_step[phase];
            row_step[phase + 1] = row_step[phase];
            if (!reset) begin
                if (command[phase*3 +: 3] == PREA && rank_select[phase]) begin
                    open_step[phase + 1] = 0;
                    row_step[phase + 1] = 0;
                end else if (bank_select[phase]) begin
                    case (command[phase*3 +: 3])
                        NOP, PREA: begin end
                        ACT: begin
                            if (open_step[phase])
                                fault[phase] = 1;
                            else begin
                                open_step[phase + 1] = 1;
                                row_step[phase + 1] = activate_row[phase*17 +: 17];
                            end
                        end
                        RD, WR: begin
                            // AP timing is deliberately unsupported at this stage.
                            if (!open_step[phase] || auto_precharge[phase])
                                fault[phase] = 1;
                            else begin
                                read_issue[phase] = command[phase*3 +: 3] == RD;
                                write_issue[phase] = command[phase*3 +: 3] == WR;
                                issue_row[phase*17 +: 17] = row_step[phase];
                            end
                        end
                        PRE: begin
                            open_step[phase + 1] = 0;
                            row_step[phase + 1] = 0;
                        end
                        default: fault[phase] = 1;
                    endcase
                end
            end
        end
    end

    // reset is synchronous; no assumed or fabricated power-up register value.
    always @(posedge clk) begin
        bank_open <= open_step[4];
        bank_row <= row_step[4];
    end
endmodule
