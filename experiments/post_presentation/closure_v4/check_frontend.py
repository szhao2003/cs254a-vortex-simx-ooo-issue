"""Application integration checks for refills, module reload and control flow."""
import json,os,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent));import run_simx as runner
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_closure_20261210');BUILD=ROOT/'build';OUT=HERE/'results/frontend_checks';OUT.mkdir(parents=True,exist_ok=True)
env=os.environ.copy();env.update(CONFIGS='-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS=4 -DVX_CFG_NUM_THREADS=4 -DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1 -DVX_CFG_IBUF_SIZE=4',MAKEFLAGS='-j4',SIMX_GTO='1',SIMX_OOO_STATS='1',SIMX_OOO_SCAN_DEPTH='5',SIMX_OOO_HEAD_FIRST='0',SIMX_OOO_CROSS_STORE='0',SIMX_OOO_LOAD_PRIORITY='0',SIMX_OOO_REJECT_FIRST_BYPASS='0',SIMX_FCSR_SERIAL_READERS='1',SIMX_FETCH_LINE_BUFFER='1',SIMX_FETCH_EARLY_PC='1',SIMX_FCSR_OVERLAP='1')
env.pop('SIMX_OOO_TEST_HOLD_PC',None);rows=[]
for appname in ('module_reload','multikernel','diverge_large','fence','raw_order','ldst_order'):
 app=BUILD/'tests/regression'/appname
 for ooo in (0,1):
  env.update(SIMX_OOO_WINDOW=str(ooo),SIMX_OOO_LOAD_BYPASS=str(ooo),SIMX_OOO_CROSS_FP=str(ooo),SIMX_OOO_FP_ISSUE=str(ooo))
  log=OUT/f'{appname}-ooo{ooo}.log';cmd=['./ci/blackbox.sh','--driver=simx',f'--app={app}','--args=-n64'] if not ooo else ['make','-C',str(app),'run-simx','OPTS=-n64']
  try:
   text=runner.run(cmd,BUILD,log,env);assert 'PASSED' in text;status='passed'
  except Exception as exc:status='failed: '+str(exc)
  row=dict(workload=appname,ooo=ooo,status=status,log=str(log.relative_to(HERE)));rows.append(row);print(row,flush=True)
  (OUT/'checks.json').write_text(json.dumps(rows,indent=2))
assert all(r['status']=='passed' for r in rows)
