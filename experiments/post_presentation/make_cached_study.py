"""Cache pair dependencies on insertion, rather than compare all stored pairs."""
from pathlib import Path
HERE = Path(__file__).resolve().parent
source = (HERE / 'issue_window_bounded.sv').read_text()
source = source.replace('SCAN_DEPTH = 2', 'SCAN_DEPTH = 4')
source = source.replace('    logic pop, push;', '''    logic pop, push;
    logic dependency [0:CAPACITY-1][0:CAPACITY-1];
    wire [CAPACITY-1:0] incoming_conflict;''')
start = source.index('                        && !reads_reg(entries[i]')
end = source.index(';', start)
source = source[:start] + '                        && !dependency[i][j]' + source[end:]
marker = '    // Readiness is indexed by current queue position.'
insert = '''    function automatic logic conflict(input logic [23:0] older,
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

'''
source = source.replace(marker, insert + marker)
(HERE / 'issue_window_cached.sv').write_text(source)
runner = (HERE / 'run_capacity_rtl.py').read_text()
runner = runner.replace("'results/rtl_capacity'", "'results/rtl_cached'")
runner = runner.replace("'issue_window_bounded.sv'", "'issue_window_cached.sv'")
runner = runner.replace('((4, 2), (5, 1), (5, 2), (5, 5))', '((4, 4), (5, 5))')
runner = runner.replace(".replace('SCAN_DEPTH = 2', f'SCAN_DEPTH = {depth}')", ".replace('SCAN_DEPTH = 4', f'SCAN_DEPTH = {depth}')")
(HERE / 'run_cached_rtl.py').write_text(runner)
