"""Common constrained mapping and cell-area cross-check for new local models."""
import hashlib,json,os,re,subprocess
from pathlib import Path
LIB=Path('/home/zhao2003/cs254a_project3/rtl_tools/NangateOpenCellLibrary_typical.lib');YOSYS='/home/zhao2003/tools/yosys/bin/yosys';VERILATOR='/home/zhao2003/tools/verilator/bin/verilator';STA='/home/zhao2003/cs254a_project3/rtl_tools/usr/bin/sta'
env=os.environ.copy();env.update(TCL_LIBRARY='/home/zhao2003/cs254a_project3/rtl_tools/usr/share/tcltk/tcl8.6',LD_LIBRARY_PATH='/home/zhao2003/cs254a_project3/rtl_tools/usr/lib/x86_64-linux-gnu:'+env.get('LD_LIBRARY_PATH',''))
def run(cmd,log,cwd=None):
 with log.open('w') as out:p=subprocess.run(cmd,cwd=cwd,env=env,stdout=out,stderr=subprocess.STDOUT)
 if p.returncode:raise RuntimeError(str(log))
def cost(directory,rtl,top,parameters,ports):
 areas={}
 for m in re.finditer(r'cell\s*\(\s*([^\)]+)\s*\)\s*\{(.*?)(?=\n  cell|\Z)',LIB.read_text(),re.S):
  a=re.search(r'\barea\s*:\s*([\d.]+)',m[2])
  if a:areas[m[1].strip().strip('"')]=float(a[1])
 constr=directory/'abc.constr';constr.write_text('set_driving_cell BUF_X1\nset_load 5.0\n');mapped=directory/'mapped.v';net=directory/'mapped.json';params=' '.join(f'-set {k} {v}' for k,v in parameters.items())
 run([YOSYS,'-Q','-p',f'read_verilog -sv "{rtl}"; chparam {params} {top}; synth -top {top} -flatten; dfflibmap -liberty "{LIB}"; abc -liberty "{LIB}" -constr "{constr}" -D 2000; stat -liberty "{LIB}"; write_verilog -noattr "{mapped}"; write_json "{net}"'],directory/'yosys.log')
 tcl=directory/'timing.tcl';tcl.write_text(f'''read_liberty {{{LIB}}}
read_verilog {{{mapped}}}
link_design {top}
create_clock -name clk -period 2.0 [get_ports clk]
set_input_delay -clock clk 0.1 [get_ports {{{ports}}}]
set_output_delay -clock clk 0.1 [all_outputs]
set_load 0.005 [all_outputs]
report_checks -path_delay max -digits 4
report_checks -path_delay max -group_count 5 -digits 4 > critical.rpt
exit
''');run([STA,'-exit','timing.tcl'],directory/'sta.log',directory)
 timing=(directory/'sta.log').read_text();assert not re.search(r'^(Error|Warning):',timing,re.M)
 area=float(re.findall(r'Chip area for module.*?:\s*([\d.]+)',(directory/'yosys.log').read_text())[-1]);slack=float(re.findall(r'(-?[\d.]+)\s+slack \((?:MET|VIOLATED)\)',timing)[-1]);counts={}
 for c in json.loads(net.read_text())['modules'][top]['cells'].values():counts[c['type']]=counts.get(c['type'],0)+1
 assert not set(counts)-set(areas);total=sum(areas[k]*n for k,n in counts.items());assert abs(total-area)<.01;seq=sum(areas[k]*n for k,n in counts.items() if 'DFF' in k)
 return dict(area_um2=area,sequential_area_um2=seq,combinational_area_um2=round(area-seq,6),slack_ns=slack,flops=sum(n for k,n in counts.items() if 'DFF' in k),cell_area_sum_um2=total)
