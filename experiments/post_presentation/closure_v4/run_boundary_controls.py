"""Distinguish FP candidate issue from integer work crossing an FP boundary."""
import subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
s=(HERE/'run_performance.py').read_text().split('for warps in (1,4):')[0]
s=s.replace("HERE/'results/performance'","HERE/'results/boundary_controls'")
s=s.replace("issue in ('load','all')","issue in ('load','all','load_boundary')")
s=s.replace("SIMX_OOO_CROSS_FP='0'","SIMX_OOO_CROSS_FP=str(int(issue in ('boundary','load_boundary')))")
s+='''
for app,args,slots in (('mixfu','-n16 -i64',4),('conv3','-n16',8)):
 execute(app,args,1,slots,0,[(f'combined-c{c}-f1-{i}',1,1,c,1,i,0) for c in (0,1) for i in ('boundary','load_boundary')],'boundary_control')
(OUT/'complete.json').write_text(json.dumps(dict(runs=len(rows),identical_repeats=True),indent=2))
'''
path=HERE/'boundary_controls_runner.py';path.write_text(s)
subprocess.run(['python3',str(path)],check=True)
