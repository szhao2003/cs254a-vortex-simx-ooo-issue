module issue_cached #(
    parameter bit OOO = 1'b1,
    parameter integer CAPACITY = 4,
    parameter integer SCAN_DEPTH = 3
) (
    input  logic        clk,
    input  logic        reset,
    input  logic        push_valid,
    output logic        push_ready,
    input  logic [23:0] push_regs,
    input  logic [3:0]  push_mask,
    input  logic [1:0]  push_kind,
    input  logic [CAPACITY-1:0] entry_ready,
    input  logic        accept,
    output logic        selected_valid,
    output logic [$clog2(CAPACITY)-1:0] selected_index,
    output logic [23:0] selected_regs,
    output logic [3:0]  selected_mask,
    output logic [1:0]  selected_kind,
    output logic [2:0]  occupancy,
    output wire [CAPACITY*30-1:0] queue_state,
    output wire [CAPACITY*CAPACITY-1:0] dependency_state
);
    localparam logic [1:0] ALU = 2'd0, LOAD = 2'd1;
    logic [29:0] entries [0:CAPACITY-1];
    logic [CAPACITY-1:0] eligible;
    logic pop, push;
    logic dependency [0:CAPACITY-1][0:CAPACITY-1];
    wire [CAPACITY-1:0] incoming_conflict;

    // Three sources occupy the low 18 bits. Zero denotes no dependency.
    function automatic logic reads_reg(input logic [17:0] sources,
                                       input logic [5:0] reg_id);
        reads_reg = reg_id != 0 && (sources[5:0] == reg_id
                 || sources[11:6] == reg_id || sources[17:12] == reg_id);
    endfunction

    function automatic logic conflict(input logic [23:0] older,
                                       input logic [23:0] younger);
        conflict = reads_reg(younger[17:0], older[23:18])
                || reads_reg(older[17:0], younger[23:18])
                || (younger[23:18] != 0 && younger[23:18] == older[23:18]);
    endfunction

    // One shared comparison against the incoming instruction per stored slot.
    // The triangular dependency matrix follows both row and column compaction.
    for (genvar old = 0; old < CAPACITY; old++) begin : compare_incoming
        assign incoming_conflict[old] = conflict(entries[old][23:0], push_regs);
    end
    for (genvar row = 1; row < CAPACITY; row++) begin : cache_row
        wire row_shift = pop && (|eligible[row:0]);
        wire row_insert = push && ((pop && occupancy == 3'(row + 1))
                               || (!pop && occupancy == 3'(row)));
        for (genvar col = 0; col < row; col++) begin : cache_col
            wire col_shift = pop && (|eligible[col:0]);
            always_ff @(posedge clk) begin
                if (!reset) begin
                    if (row_insert)
                        dependency[row][col] <= col_shift ? incoming_conflict[col + 1]
                                                         : incoming_conflict[col];
                    else if (row_shift && row < CAPACITY - 1)
                        dependency[row][col] <= col_shift ? dependency[(row + 1) % CAPACITY][col + 1]
                                                         : dependency[(row + 1) % CAPACITY][col];
                end
            end
        end
    end

    // Readiness is indexed by current queue position. Selection is recomputed
    // each cycle and consumed only when accept and selected_valid are high.
    always_comb begin
        eligible = '0;
        for (int i = 0; i < CAPACITY; i++) begin
            eligible[i] = i < int'(occupancy) && entry_ready[i];
            if (i != 0) begin
                eligible[i] &= OOO && i < SCAN_DEPTH && entries[i][29:28] == ALU;
                for (int j = 0; j < i; j++) begin
                    eligible[i] &= (entries[j][29:28] == ALU || entries[j][29:28] == LOAD)
                        && !dependency[i][j];
                end
            end
        end
        selected_valid = |eligible;
        selected_index = $clog2(CAPACITY)'(CAPACITY - 1);
        for (int i = CAPACITY - 1; i >= 0; i--)
            if (eligible[i]) selected_index = $clog2(CAPACITY)'(i);
        {selected_kind, selected_mask, selected_regs} = entries[selected_index];
    end

    assign pop = selected_valid && accept;
    assign push_ready = occupancy < 3'(CAPACITY) || pop;
    assign push = push_valid && push_ready;

    always_ff @(posedge clk) begin
        if (reset) begin
            occupancy <= 0;
        end else begin
            occupancy <= occupancy + {2'b0, push} - {2'b0, pop};
        end
    end

    for (genvar i = 0; i < CAPACITY; i++) begin : queue_entry
        // The oldest eligible entry wins. A prefix OR therefore says whether
        // the removed entry is at or before this slot, without encoding and
        // decoding selected_index on the queue-update path.
        wire shift_entry = pop && (|eligible[i:0]);
        wire insert_entry = push && ((pop && occupancy == 3'(i + 1))
                                 || (!pop && occupancy == 3'(i)));
        always_ff @(posedge clk) begin
            if (!reset) begin
                if (insert_entry)
                    entries[i] <= {push_kind, push_mask, push_regs};
                else if (shift_entry && i < CAPACITY - 1)
                    entries[i] <= entries[(i + 1) % CAPACITY];
            end
        end
    end

    for (genvar r=0; r<CAPACITY; r++) begin : debug_row
        assign queue_state[r*30+:30] = entries[r];
        for (genvar c=0; c<CAPACITY; c++) begin : debug_col
            assign dependency_state[r*CAPACITY+c] = (r>c) ? dependency[r][c] : 1'b0;
        end
    end
endmodule
