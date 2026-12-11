"""Frontend FIFO/line/handoff reference checks and matched local cost models."""
import csv,hashlib,json,os,re,subprocess,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent;OUT=HERE/'results/frontend_rtl';OUT.mkdir(parents=True,exist_ok=True)
LIB=Path('/home/zhao2003/cs254a_project3/rtl_tools/NangateOpenCellLibrary_typical.lib');YOSYS='/home/zhao2003/tools/yosys/bin/yosys';VERILATOR='/home/zhao2003/tools/verilator/bin/verilator';STA='/home/zhao2003/cs254a_project3/rtl_tools/usr/bin/sta'
env=os.environ.copy();env.update(TCL_LIBRARY='/home/zhao2003/cs254a_project3/rtl_tools/usr/share/tcltk/tcl8.6',LD_LIBRARY_PATH='/home/zhao2003/cs254a_project3/rtl_tools/usr/lib/x86_64-linux-gnu:'+env.get('LD_LIBRARY_PATH',''))
def run(cmd,log,cwd=None):
 with log.open('w') as out:p=subprocess.run(cmd,cwd=cwd,env=env,stdout=out,stderr=subprocess.STDOUT)
 if p.returncode:raise RuntimeError(str(log))
areas={}
for m in re.finditer(r'cell\s*\(\s*([^\)]+)\s*\)\s*\{(.*?)(?=\n  cell|\Z)',LIB.read_text(),re.S):
 a=re.search(r'\barea\s*:\s*([\d.]+)',m[2])
 if a:areas[m[1].strip().strip('"')]=float(a[1])
rows=[];checks=[]
constraints=OUT/'abc.constr';constraints.write_text('set_driving_cell BUF_X1\nset_load 5.0\n')
for warps in (1,4):
 for name,line,early,registered in (('baseline',0,0,0),('line',1,0,0),('early_fast',0,1,0),('early_registered',0,1,1),('combined_fast',1,1,0),('combined_registered',1,1,1)):
  directory=OUT/f'w{warps}-{name}';directory.mkdir(exist_ok=True);rtl=directory/'frontend_slice.sv';rtl.write_bytes((HERE/'frontend_slice.sv').read_bytes())
  with tempfile.TemporaryDirectory(prefix='frontend-ref-') as tmp:
   cpp=Path(tmp)/'reference.cpp';cpp.write_bytes((HERE/'frontend_reference.cpp').read_bytes());obj=Path(tmp)/'obj'
   run([VERILATOR,'--cc','--exe','--build','--assert','-Wno-fatal','-j','4','--top-module','frontend_slice',f'-GWARPS={warps}',f'-GLINE_REUSE={line}',f'-GEARLY={early}',f'-GREGISTER_FEEDBACK={registered}','-CFLAGS',f'-DTEST_WARPS={warps} -DTEST_LINE={line} -DTEST_EARLY={early} -DTEST_REGISTER={registered}','--Mdir',str(obj),str(rtl),str(cpp)],directory/'build.log')
   run([str(obj/'Vfrontend_slice')],directory/'check.log')
  text=(directory/'check.log').read_text();assert 'PASSED' in text;checks.append(dict(warps=warps,design=name,**{k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',text)}))
  mapped=directory/'mapped.v';net=directory/'mapped.json'
  script=f'read_verilog -sv "{rtl}"; chparam -set WARPS {warps} -set LINE_REUSE {line} -set EARLY {early} -set REGISTER_FEEDBACK {registered} frontend_slice; synth -top frontend_slice -flatten; dfflibmap -liberty "{LIB}"; abc -liberty "{LIB}" -constr "{constraints}" -D 2000; stat -liberty "{LIB}"; write_verilog -noattr "{mapped}"; write_json "{net}"'
  run([YOSYS,'-Q','-p',script],directory/'yosys.log')
  tcl=directory/'timing.tcl';tcl.write_text(f'''read_liberty {{{LIB}}}
read_verilog {{{mapped}}}
link_design frontend_slice
create_clock -name clk -period 2.0 [get_ports clk]
set_input_delay -clock clk 0.1 [get_ports {{reset invalidate fetch_valid fetch_pc* fetch_wid* miss_ready req_ibuf_ready rsp_ibuf_ready rsp_valid rsp_pc* rsp_wid* rsp_line* decode_ready}}]
set_output_delay -clock clk 0.1 [all_outputs]
set_load 0.005 [all_outputs]
report_checks -path_delay max -digits 4
report_checks -path_delay max -group_count 5 -digits 4 > critical.rpt
exit
''');run([STA,'-exit','timing.tcl'],directory/'sta.log',directory)
  timing=(directory/'sta.log').read_text();assert not re.search(r'^(Error|Warning):',timing,re.M),timing
  area=float(re.findall(r'Chip area for module.*?:\s*([\d.]+)',(directory/'yosys.log').read_text())[-1]);slack=float(re.findall(r'(-?[\d.]+)\s+slack \((?:MET|VIOLATED)\)',timing)[-1])
  cells=json.loads(net.read_text())['modules']['frontend_slice']['cells'];counts={}
  for c in cells.values():counts[c['type']]=counts.get(c['type'],0)+1
  assert not set(counts)-set(areas);total=sum(areas[k]*n for k,n in counts.items());assert abs(total-area)<.01
  sequential=sum(areas[k]*n for k,n in counts.items() if 'DFF' in k)
  row=dict(warps=warps,design=name,line=line,early=early,registered=registered,area_um2=area,sequential_area_um2=sequential,combinational_area_um2=round(area-sequential,6),slack_ns=slack,flops=sum(n for k,n in counts.items() if 'DFF' in k),cells=len(cells),cell_area_sum_um2=total);rows.append(row);print(row,flush=True)
  for file,data in (('costs',rows),('checks',checks)):
   with (OUT/f'{file}.csv').open('w',newline='') as out:w=csv.DictWriter(out,list(data[0]));w.writeheader();w.writerows(data)
(OUT/'provenance.json').write_text(json.dumps(dict(library_sha256=hashlib.sha256(LIB.read_bytes()).hexdigest(),clock_ns=2,io_delay_ns=.1,output_load_pf=.005,abc_driver='BUF_X1',abc_load_ff=5,abc_delay_target_ps=2000,wire_parasitics=False,scope='one frontend slice; two-entry fetch/decode staging, optional 64-byte line copy and early handoff; excludes scheduler/warp PCs, I-cache/MSHR and full decoder'),indent=2))
