"""Same-input cycle comparison and inductive SAT proof of direct/cached RTL."""
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
REPO = STUDY.parents[1]
OUT = HERE / 'results/equivalence'
OUT.mkdir(parents=True, exist_ok=True)
VERILATOR = os.environ.get('VERILATOR', '/home/zhao2003/tools/verilator/bin/verilator')
YOSYS = os.environ.get('YOSYS', '/home/zhao2003/tools/yosys/bin/yosys')

def debug_source(path, name, capacity, depth, mode):
    text = path.read_text().replace('module issue_window #(', f'module {name} #(')
    text = text.replace("parameter bit OOO = 1'b0", f"parameter bit OOO = 1'b{mode}")
    text = text.replace('CAPACITY = 4', f'CAPACITY = {capacity}')
    default = 'SCAN_DEPTH = 2' if name=='issue_direct' else 'SCAN_DEPTH = 4'
    text = text.replace(default, f'SCAN_DEPTH = {depth}')
    text = text.replace('output logic [2:0]  occupancy', '''output logic [2:0]  occupancy,
    output wire [CAPACITY*30-1:0] queue_state,
    output wire [CAPACITY*CAPACITY-1:0] dependency_state''')
    tail = '''
    for (genvar r=0; r<CAPACITY; r++) begin : debug_row
        assign queue_state[r*30+:30] = entries[r];
        for (genvar c=0; c<CAPACITY; c++) begin : debug_col
'''
    tail += "            assign dependency_state[r*CAPACITY+c] = "
    tail += ("1'b0;\n" if name=='issue_direct' else "(r>c) ? dependency[r][c] : 1'b0;\n")
    tail += '        end\n    end\n'
    return text.replace('endmodule', tail+'endmodule')

def miter(capacity):
    return f'''module issue_window (
 input wire clk, reset, push_valid, accept,
 input wire [23:0] push_regs,
 input wire [3:0] push_mask,
 input wire [1:0] push_kind,
 input wire [{capacity-1}:0] entry_ready,
 output wire push_ready, selected_valid,
 output wire [{(capacity-1).bit_length()-1}:0] selected_index,
 output wire [23:0] selected_regs,
 output wire [3:0] selected_mask,
 output wire [1:0] selected_kind,
 output wire [2:0] occupancy,
 output wire match
);
 localparam CAPACITY={capacity};
 wire cr, cv; wire [{(capacity-1).bit_length()-1}:0] ci;
 wire [23:0] cg; wire [3:0] cm; wire [1:0] ck; wire [2:0] cn;
 wire [CAPACITY*30-1:0] dq,cq;
 wire [CAPACITY*CAPACITY-1:0] dd,cd;
 issue_direct direct(.clk,.reset,.push_valid,.accept,.push_regs,.push_mask,.push_kind,.entry_ready,
   .push_ready,.selected_valid,.selected_index,.selected_regs,.selected_mask,.selected_kind,.occupancy,
   .queue_state(dq),.dependency_state(dd));
 issue_cached cached(.clk,.reset,.push_valid,.accept,.push_regs,.push_mask,.push_kind,.entry_ready,
   .push_ready(cr),.selected_valid(cv),.selected_index(ci),.selected_regs(cg),.selected_mask(cm),.selected_kind(ck),.occupancy(cn),
   .queue_state(cq),.dependency_state(cd));
 function automatic conflict(input [23:0] old, input [23:0] young);
   reg raw_h,war_h,waw_h;
   begin
     raw_h=0; war_h=0;
     for(integer s=0;s<3;s=s+1) begin
       raw_h=raw_h || (old[23:18]!=0 && old[23:18]==young[s*6+:6]);
       war_h=war_h || (young[23:18]!=0 && young[23:18]==old[s*6+:6]);
     end
     waw_h=young[23:18]!=0 && young[23:18]==old[23:18];
     conflict=raw_h || war_h || waw_h;
   end
 endfunction
 reg past_valid=0;
 always @(posedge clk) past_valid<=1;
`ifdef FORMAL
 always @* if(!past_valid) assume(reset);
`endif
 wire [CAPACITY-1:0] queue_equal;
 wire [CAPACITY*CAPACITY-1:0] cache_equal;
 for(genvar r=0;r<CAPACITY;r++) begin : invariants
   assign queue_equal[r] = (r>=occupancy) || dq[r*30+:30]==cq[r*30+:30];
   for(genvar c=0;c<CAPACITY;c++) begin : column
     assign cache_equal[r*CAPACITY+c]=(r>=occupancy || c>=r) ||
       cd[r*CAPACITY+c]==conflict(cq[c*30+:24],cq[r*30+:24]);
   end
 end
 assign match=(!past_valid) || (occupancy<=CAPACITY && occupancy==cn && push_ready==cr && selected_valid==cv
   && (!selected_valid || (selected_index==ci && selected_regs==cg && selected_mask==cm && selected_kind==ck))
   && (&queue_equal) && (&cache_equal));
`ifdef FORMAL
 always @* if(past_valid) begin
   assert(occupancy<=CAPACITY);
   assert(occupancy==cn);
   assert(push_ready==cr);
   assert(selected_valid==cv);
   if(selected_valid) begin
     assert(selected_index==ci);
     assert(selected_regs==cg);
     assert(selected_mask==cm);
     assert(selected_kind==ck);
   end
   assert(&queue_equal);
   assert(&cache_equal);
 end
`endif
endmodule
'''

def run(cmd, log, cwd=None, timeout=None):
    env=os.environ.copy()
    env['LD_LIBRARY_PATH']='/home/zhao2003/cs254a_project3/rtl_tools/usr/lib/x86_64-linux-gnu:'+env.get('LD_LIBRARY_PATH','')
    with log.open('w') as f:
        result = subprocess.run(cmd,cwd=cwd,stdout=f,stderr=subprocess.STDOUT,timeout=timeout,env=env)
    if result.returncode: raise RuntimeError(f'{cmd[0]} failed; {log}')

rows=[]
for capacity in (4,5):
 for depth in range(1,capacity+1):
  for mode in (0,1):
    directory=OUT/f'c{capacity}-d{depth}-m{mode}'
    directory.mkdir(exist_ok=True)
    direct=directory/'direct.sv'; cached=directory/'cached.sv'; wrapper=directory/'miter.sv'
    direct.write_text(debug_source(STUDY/'issue_window_bounded.sv','issue_direct',capacity,depth,mode))
    cached.write_text(debug_source(STUDY/'issue_window_cached.sv','issue_cached',capacity,depth,mode))
    wrapper.write_text(miter(capacity))
    with tempfile.TemporaryDirectory(prefix='cs254a-equivalence-') as temporary:
      temp=Path(temporary); cpp=temp/'check.cpp'
      text=(REPO/'tests/rtl/window_reference.cpp').read_text()
      text=text.replace('dut.entry_ready = row[6]; dut.eval();','dut.entry_ready = row[6]; dut.eval();\n        if (!dut.match) { std::cerr << "PAIR FAIL before cycle=" << cycle << "\\n"; return 1; }')
      text=text.replace('dut.clk = 1; dut.eval();','dut.clk = 1; dut.eval();\n        if (!dut.match) { std::cerr << "PAIR FAIL after edge\\n"; return 1; }')
      cpp.write_text(text)
      run([VERILATOR,'--cc','--exe','--build','--assert','-j','4','--top-module','issue_window',
           '--Mdir',str(temp/'obj'),str(direct),str(cached),str(wrapper),str(cpp)],directory/'build.log')
      for seed in (11,29,47,83,101):
        vectors=temp/'vectors.txt'
        run(['python3',str(STUDY/'bounded_reference.py'),str(vectors),'--mode',str(mode),'--seed',str(seed),
             '--capacity',str(capacity),'--depth',str(depth),'--cycles','20000'],directory/f'generate-{seed}.log')
        run([str(temp/'obj/Vissue_window'),str(vectors)],directory/f'check-{seed}.log')
        info=json.loads(vectors.with_suffix('.json').read_text())
        (directory/f'coverage-{seed}.json').write_text(json.dumps(info,indent=2))
        rows.append(dict(capacity=capacity,depth=depth,ooo=mode,seed=seed,cycles=info['cycles'],passed=1))
    print(f'PASS direct/cached c{capacity} depth{depth} mode{mode}',flush=True)
    with (OUT/'cycle_checks.csv').open('w',newline='') as f:
      w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)

# Full-depth five-entry case is the largest cached relation. The invariants
# compare all valid payloads and every valid pair, not only externally valid outputs.
directory=OUT/'c5-d5-m1'
script=directory/'prove.ys'
script.write_text('read_verilog -formal -sv direct.sv cached.sv miter.sv\n'
 'prep -top issue_window -flatten\nmemory_map\nopt\n'
 'dffunmap\nchformal -lower\nsat -seq 2 -tempinduct -maxsteps 8 -set-assumes -prove-asserts -verify -timeout 60\n')
formal={'scope':'capacity5 depth5 OoO; reset on first edge; arbitrary subsequent inputs; valid queue and dependency invariants',
        'status':'not completed','timeout_seconds':120}
try:
    run([YOSYS,'-Q','-s',script.name],directory/'formal.log',cwd=directory,timeout=120)
    text=(directory/'formal.log').read_text()
    formal['status']='proved_inductively' if 'Induction step proven: SUCCESS!' in text else 'inspect_log'
except (subprocess.TimeoutExpired,RuntimeError) as error:
    formal['status']='not_proven';formal['reason']=str(error)
formal['direct_source_sha256']=hashlib.sha256((STUDY/'issue_window_bounded.sv').read_bytes()).hexdigest()
formal['cached_source_sha256']=hashlib.sha256((STUDY/'issue_window_cached.sv').read_bytes()).hexdigest()
(OUT/'formal_result.json').write_text(json.dumps(formal,indent=2)+'\n')
print(formal,flush=True)
