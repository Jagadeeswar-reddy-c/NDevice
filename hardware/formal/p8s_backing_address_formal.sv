// Combinational formal harness for the proposed canonical address wiring.
// Every bit of both requests is an unconstrained top-level input. These are
// normalized endpoint fields, not raw DDR4 commands or CPU physical addresses.
// This proves only the small decoder's two-state mathematical properties.
module p8s_backing_address_formal (
    input wire [36:0] request_a,
    input wire [36:0] request_b
);
    wire [36:0] address_a;
    wire [36:0] address_b;
    localparam [36:0] MAX_ADDRESS = 37'h1fffffffff;

    // Independent arithmetic formulation, widened before every shift/add.
    // Keep the upper bound representable: 2^37 does not fit in 37 bits.
    wire [37:0] arithmetic_a =
        ({37'd0, request_a[36]} << 36) +
        ({37'd0, request_a[35]} << 35) +
        ({37'd0, request_a[34]} << 34) +
        ({36'd0, request_a[33:32]} << 32) +
        ({36'd0, request_a[31:30]} << 30) +
        ({21'd0, request_a[29:13]} << 13) +
        ({28'd0, request_a[12:3]} << 3) +
        {35'd0, request_a[2:0]};
    wire [37:0] arithmetic_b =
        ({37'd0, request_b[36]} << 36) +
        ({37'd0, request_b[35]} << 35) +
        ({37'd0, request_b[34]} << 34) +
        ({36'd0, request_b[33:32]} << 32) +
        ({36'd0, request_b[31:30]} << 30) +
        ({21'd0, request_b[29:13]} << 13) +
        ({28'd0, request_b[12:3]} << 3) +
        {35'd0, request_b[2:0]};
    wire [37:0] module_base_a = {1'b0, request_a[36:35], 35'd0};
    wire [37:0] module_base_b = {1'b0, request_b[36:35], 35'd0};

    p8s_backing_address decoder_a (
        .channel         (request_a[36]),
        .slot            (request_a[35]),
        .rank            (request_a[34]),
        .bg              (request_a[33:32]),
        .ba              (request_a[31:30]),
        .row             (request_a[29:13]),
        .col             (request_a[12:3]),
        .byte_lane       (request_a[2:0]),
        .backing_address (address_a)
    );

    p8s_backing_address decoder_b (
        .channel         (request_b[36]),
        .slot            (request_b[35]),
        .rank            (request_b[34]),
        .bg              (request_b[33:32]),
        .ba              (request_b[31:30]),
        .row             (request_b[29:13]),
        .col             (request_b[12:3]),
        .byte_lane       (request_b[2:0]),
        .backing_address (address_b)
    );

    always @* begin
        // Recover every field independently for each arbitrary request.
        assert (address_a[36]    == request_a[36]);
        assert (address_a[35]    == request_a[35]);
        assert (address_a[34]    == request_a[34]);
        assert (address_a[33:32] == request_a[33:32]);
        assert (address_a[31:30] == request_a[31:30]);
        assert (address_a[29:13] == request_a[29:13]);
        assert (address_a[12:3]  == request_a[12:3]);
        assert (address_a[2:0]   == request_a[2:0]);
        assert (address_b[36]    == request_b[36]);
        assert (address_b[35]    == request_b[35]);
        assert (address_b[34]    == request_b[34]);
        assert (address_b[33:32] == request_b[33:32]);
        assert (address_b[31:30] == request_b[31:30]);
        assert (address_b[29:13] == request_b[29:13]);
        assert (address_b[12:3]  == request_b[12:3]);
        assert (address_b[2:0]   == request_b[2:0]);

        // The two-bit module identity selects a disjoint 32 GiB partition.
        // 00=A1, 01=A2, 10=B1, 11=B2 in this proposed internal convention.
        assert (address_a[36:35] == request_a[36:35]);
        assert (address_b[36:35] == request_b[36:35]);
        assert ({1'b0, address_a} == arithmetic_a);
        assert ({1'b0, address_b} == arithmetic_b);
        assert (({1'b0, address_a} >= module_base_a) &&
                ({1'b0, address_a} < module_base_a + 38'h800000000));
        assert (({1'b0, address_b} >= module_base_b) &&
                ({1'b0, address_b} < module_base_b + 38'h800000000));

        // Both boundaries span the entire 37-bit payload range; no address
        // bits are dropped or reserved by this wiring block.
        assert ((request_a == 37'd0) == (address_a == 37'd0));
        assert ((request_b == 37'd0) == (address_b == 37'd0));
        assert ((request_a == MAX_ADDRESS) == (address_a == MAX_ADDRESS));
        assert ((request_b == MAX_ADDRESS) == (address_b == MAX_ADDRESS));

        // Different normalized field tuples cannot alias; identical tuples
        // always produce the same address in the two separate instances.
        assert ((request_a == request_b) || (address_a != address_b));
        assert ((request_a != request_b) || (address_a == address_b));

        // Reachability goals. The Yosys script also requests an explicit SAT
        // model containing zero and maximum requests after the proof.
        cover ((request_a == 37'd0) && (address_a == 37'd0));
        cover ((request_b == MAX_ADDRESS) && (address_b == MAX_ADDRESS));
    end
endmodule
