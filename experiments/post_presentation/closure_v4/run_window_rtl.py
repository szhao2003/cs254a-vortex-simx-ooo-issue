"""Matched cached metadata-window costs for in-order, integer and expanded issue."""
import csv,json,re,tempfile
from pathlib import Path
from rtl_cost import run,cost,VERILATOR
HERE=Path(__file__).resolve().parent;OUT=HERE/'results/window_rtl';OUT.mkdir(parents=True,exist_ok=True)
rows=list(csv.DictReader((OUT/'costs.csv').open())) if (OUT/'costs.csv').exists() else []
checks=list(csv.DictReader((OUT/'checks.csv').open())) if (OUT/'checks.csv').exists() else []
for capacity in (5,9):
 for name,ooo,expanded in (('inorder',0,0),('integer',1,0),('expanded',1,1)):
  if any(int(r['capacity'])==capacity and r['design']==name for r in rows):continue
  directory=OUT/f'c{capacity}-{name}';directory.mkdir(exist_ok=True);rtl=directory/'issue_window.sv';rtl.write_bytes((HERE/'issue_window_expanded.sv').read_bytes())
  with tempfile.TemporaryDirectory(prefix='expanded-window-') as tmp:
   cpp=Path(tmp)/'reference.cpp';cpp.write_bytes((HERE/'window_reference.cpp').read_bytes());obj=Path(tmp)/'obj'
   run([VERILATOR,'--cc','--exe','--build','--assert','-Wno-fatal','-j','4','-MAKEFLAGS','OPT_FAST=-O0 OPT_SLOW=-O0','--top-module','issue_window',f'-GCAPACITY={capacity}',f'-GSCAN_DEPTH={capacity}',f'-GOOO={ooo}',f'-GLOAD_BYPASS={expanded}',f'-GFP_BYPASS={expanded}','-CFLAGS',f'-DTEST_CAPACITY={capacity} -DTEST_OOO={ooo} -DTEST_EXPANDED={expanded}','--Mdir',str(obj),str(rtl),str(cpp)],directory/'build.log')
   run([str(obj/'Vissue_window')],directory/'check.log')
  text=(directory/'check.log').read_text();assert 'PASSED' in text;checks.append(dict(capacity=capacity,design=name,**{k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',text)}))
  row=dict(capacity=capacity,design=name,metadata_bits=35,**cost(directory,rtl,'issue_window',dict(CAPACITY=capacity,SCAN_DEPTH=capacity,OOO=ooo,LOAD_BYPASS=expanded,FP_BYPASS=expanded),'reset push_valid push_regs* push_mask* push_kind* push_fcsr_reads* push_fcsr_writes* entry_ready* accept'));rows.append(row);print(row,flush=True)
  for file,data in (('costs',rows),('checks',checks)):
   with (OUT/f'{file}.csv').open('w',newline='') as out:w=csv.DictWriter(out,list(data[0]));w.writeheader();w.writerows(data)
(OUT/'scope.json').write_text(json.dumps(dict(metadata_bits=35,checks='typed register RAW/WAR/WAW, FCSR RAW/WAR/WAW with ordinary FP sticky-OR exception, LSU issue order and boundaries',external='scoreboard/FU readiness, full instruction storage, arbitration, FCSR tracker and frontend',mapping='same constrained ABC settings as buffered frontend study'),indent=2))
