"""Extend the cached window's matched metadata boundary; retain v1/v2 RTL."""
from pathlib import Path
HERE=Path(__file__).resolve().parent;p=HERE.parent/'issue_window_cached.sv';s=p.read_text()
s=s.replace('parameter integer CAPACITY = 4,','parameter integer CAPACITY = 5,\n    parameter bit LOAD_BYPASS = 0,\n    parameter bit FP_BYPASS = 0,')
s=s.replace('parameter integer SCAN_DEPTH = 4','parameter integer SCAN_DEPTH = 5')
s=s.replace('logic [1:0]  push_kind','logic [2:0]  push_kind').replace('logic [1:0]  selected_kind','logic [2:0]  selected_kind')
s=s.replace('    input  logic [CAPACITY-1:0] entry_ready,','    input logic [1:0] push_fcsr_reads, push_fcsr_writes,\n    input  logic [CAPACITY-1:0] entry_ready,')
s=s.replace('    output logic [2:0]  occupancy','    output logic [1:0] selected_fcsr_reads, selected_fcsr_writes,\n    output logic [$clog2(CAPACITY+1)-1:0] occupancy')
s=s.replace("    localparam logic [1:0] ALU = 2'd0, LOAD = 2'd1;","    localparam logic [2:0] ALU=0, LOAD=1, FP=2, STORE=3, BOUNDARY=4;\n    localparam integer CW=$clog2(CAPACITY+1);")
s=s.replace('logic [29:0] entries','logic [34:0] entries')
old='        assign incoming_conflict[old] = conflict(entries[old][23:0], push_regs);'
new='''        wire [1:0] ar=entries[old][32:31], aw=entries[old][34:33];
        wire both_fp=(entries[old][30:28]==FP)&&(push_kind==FP);
        wire special=(|(aw & push_fcsr_reads)) || (|(ar & push_fcsr_writes))
                   || ((|(aw & push_fcsr_writes)) && !both_fp);
        wire memory_order=(push_kind==LOAD)
                         && ((entries[old][30:28]==LOAD)||(entries[old][30:28]==STORE));
        // Do not charge the integer-only baseline for disabled candidate checks.
        assign incoming_conflict[old] = conflict(entries[old][23:0], push_regs)
            || (FP_BYPASS && push_kind==FP && special)
            || (LOAD_BYPASS && memory_order);'''
assert old in s;s=s.replace(old,new)
s=s.replace("3'(row + 1)","CW'(row + 1)").replace("3'(row)","CW'(row)").replace("3'(CAPACITY)","CW'(CAPACITY)").replace("3'(i + 1)","CW'(i + 1)").replace("3'(i)","CW'(i)")
s=s.replace('entries[i][29:28] == ALU','(entries[i][30:28] == ALU || (LOAD_BYPASS && entries[i][30:28] == LOAD) || (FP_BYPASS && entries[i][30:28] == FP))')
s=s.replace('(entries[j][29:28] == ALU || entries[j][29:28] == LOAD)','(entries[j][30:28] == ALU || entries[j][30:28] == LOAD || (FP_BYPASS && entries[j][30:28] == FP))')
s=s.replace('{selected_kind, selected_mask, selected_regs}', '{selected_fcsr_writes, selected_fcsr_reads, selected_kind, selected_mask, selected_regs}')
s=s.replace("occupancy + {2'b0, push} - {2'b0, pop}","occupancy + {{(CW-1){1'b0}}, push} - {{(CW-1){1'b0}}, pop}")
s=s.replace('{push_kind, push_mask, push_regs}','{push_fcsr_writes, push_fcsr_reads, push_kind, push_mask, push_regs}')
(HERE/'issue_window_expanded.sv').write_text(s)
print('Created matched 35-bit cached window with ordinary FP/load and FCSR/memory checks')
