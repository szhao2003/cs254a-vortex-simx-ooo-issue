"""Local controller cost only, using the previous rounds' library/constraints."""
import csv,hashlib,json,os,re,subprocess,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent;OUT=HERE/'results/fcsr_rtl';OUT.mkdir(parents=True,exist_ok=True)
LIB=Path('/home/zhao2003/cs254a_project3/rtl_tools/NangateOpenCellLibrary_typical.lib');YOSYS='/home/zhao2003/tools/yosys/bin/yosys';VERILATOR='/home/zhao2003/tools/verilator/bin/verilator';STA='/home/zhao2003/cs254a_project3/rtl_tools/usr/bin/sta'
env=os.environ.copy();env.update(TCL_LIBRARY='/home/zhao2003/cs254a_project3/rtl_tools/usr/share/tcltk/tcl8.6',LD_LIBRARY_PATH='/home/zhao2003/cs254a_project3/rtl_tools/usr/lib/x86_64-linux-gnu:'+env.get('LD_LIBRARY_PATH',''))
def run(cmd,log,cwd=None):
 with log.open('w') as out:p=subprocess.run(cmd,cwd=cwd,env=env,stdout=out,stderr=subprocess.STDOUT)
 if p.returncode:raise RuntimeError(str(log))
rows=[];checks=[]
for warps in (1,4):
 for shared in (0,1):
  directory=OUT/f'w{warps}-shared{shared}';directory.mkdir(exist_ok=True)
  rtl=directory/'fcsr_tracker.sv';rtl.write_bytes((HERE/'fcsr_tracker.sv').read_bytes())
  with tempfile.TemporaryDirectory(prefix='fcsr-ref-') as tmp:
   obj=Path(tmp)/'obj';cpp=Path(tmp)/'fcsr_reference.cpp';cpp.write_bytes((HERE/'fcsr_reference.cpp').read_bytes())
   run([VERILATOR,'--cc','--exe','--build','--assert','-Wno-fatal','-j','4','--top-module','fcsr_tracker',f'-GWARPS={warps}',f'-GSHARED={shared}','-CFLAGS',f'-DTEST_WARPS={warps} -DTEST_SHARED={shared}','--Mdir',str(obj),str(rtl),str(cpp)],directory/'build.log')
   run([str(obj/'Vfcsr_tracker')],directory/'check.log')
  line=(directory/'check.log').read_text();assert 'PASSED' in line
  checks.append(dict(warps=warps,shared=shared,**{k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',line)}))
  mapped=directory/'mapped.v';net=directory/'mapped.json'
  script=f'read_verilog -sv "{rtl}"; chparam -set WARPS {warps} -set SHARED {shared} fcsr_tracker; synth -top fcsr_tracker -flatten; dfflibmap -liberty "{LIB}"; abc -liberty "{LIB}"; stat -liberty "{LIB}"; write_verilog -noattr "{mapped}"; write_json "{net}"'
  run([YOSYS,'-Q','-p',script],directory/'yosys.log')
  tcl=directory/'timing.tcl';tcl.write_text(f'''read_liberty {{{LIB}}}
read_verilog {{{mapped}}}
link_design fcsr_tracker
create_clock -name clk -period 2.0 [get_ports clk]
set_input_delay -clock clk 0.1 [get_ports {{reset issue_valid issue_wid* issue_reads* issue_writes* issue_commutative release_*}}]
set_output_delay -clock clk 0.1 [all_outputs]
set_load 0.005 [all_outputs]
report_checks -path_delay max -digits 4
report_checks -path_delay max -group_count 5 -digits 4 > critical.rpt
exit
''')
  run([STA,'-exit','timing.tcl'],directory/'sta.log',directory)
  text=(directory/'sta.log').read_text();assert not re.search(r'^(Error|Warning):',text,re.M),text
  area=float(re.findall(r'Chip area for module.*?:\s*([\d.]+)',(directory/'yosys.log').read_text())[-1]);slack=float(re.findall(r'(-?[\d.]+)\s+slack \((?:MET|VIOLATED)\)',text)[-1])
  cells=json.loads(net.read_text())['modules']['fcsr_tracker']['cells'];counts={}
  for c in cells.values():counts[c['type']]=counts.get(c['type'],0)+1
  (directory/'cell-counts.json').write_text(json.dumps(counts,indent=2))
  row=dict(warps=warps,shared=shared,limit=16,area_um2=area,slack_ns=slack,flops=sum(n for c,n in counts.items() if 'DFF' in c),cells=len(cells));rows.append(row);print(row,flush=True)
  for name,data in (('costs',rows),('checks',checks)):
   with (OUT/f'{name}.csv').open('w',newline='') as out:w=csv.DictWriter(out,list(data[0]));w.writeheader();w.writerows(data)
(OUT/'provenance.json').write_text(json.dumps(dict(library_sha256=hashlib.sha256(LIB.read_bytes()).hexdigest(),rtl_sha256=hashlib.sha256((HERE/'fcsr_tracker.sv').read_bytes()).hexdigest(),clock_ns=2,io_delay_ns=.1,load_pf=.005,wire_parasitics=False,scope='FCSR readiness/reservation controller only; excludes FPU, register scoreboard, window, frontend, release transport and delay'),indent=2))
