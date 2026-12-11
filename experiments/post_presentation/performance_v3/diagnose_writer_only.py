"""Separate pre-existing writer-only readiness from the fast-frontend exposure."""
import importlib.util,json,os,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;STUDY=HERE.parent;REPO=STUDY.parents[1];sys.path.insert(0,str(STUDY));import run_simx as runner
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210');BUILD=ROOT/'build';OUT=HERE/'results/writer_only_diagnosis';OUT.mkdir(parents=True,exist_ok=True)
spec=importlib.util.spec_from_file_location('matrix',REPO/'tests/b0_probe/run_matrix.py');matrix=importlib.util.module_from_spec(spec);spec.loader.exec_module(matrix)
app=matrix.stage_app(ROOT);(app/'kernel.cpp').write_bytes((HERE/'fcsr_kernel.cpp').read_bytes())
env=os.environ.copy();env.update(CONFIGS='-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS=4 -DVX_CFG_NUM_THREADS=4 -DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1 -DVX_CFG_IBUF_SIZE=8',MAKEFLAGS='-j4',SIMX_OOO_STATS='1',SIMX_OOO_SCAN_DEPTH='9',SIMX_OOO_WINDOW='0',SIMX_OOO_LOAD_BYPASS='0',SIMX_OOO_FP_ISSUE='0',SIMX_OOO_CROSS_FP='0',SIMX_OOO_HEAD_FIRST='0',SIMX_OOO_CROSS_STORE='0',SIMX_OOO_LOAD_PRIORITY='0',SIMX_OOO_REJECT_FIRST_BYPASS='0',SIMX_FCSR_OVERLAP='0')
env.pop('SIMX_OOO_TEST_HOLD_PC',None);rows=[]
for gto in (0,1):
 for stream in (0,1):
  for readers in (0,1):
   env.update(SIMX_GTO=str(gto),SIMX_FETCH_LINE_BUFFER=str(stream),SIMX_FETCH_EARLY_PC=str(stream),SIMX_FCSR_SERIAL_READERS=str(readers))
   log=OUT/f'g{gto}-stream{stream}-readers{readers}.log'
   cmd=['./ci/blackbox.sh','--driver=simx',f'--app={app}','--args=-n4 -x4 -y1'] if not gto and not stream and not readers else ['make','-C',str(app),'run-simx','OPTS=-n4 -x4 -y1']
   try:text=runner.run(cmd,BUILD,log,env);status='passed'
   except RuntimeError:text=log.read_text();status='failed'
   assert 'PERF:' in text
   delta=[int(b)-int(a) for a,b in re.findall(r'expected=(-?\d+), actual=(-?\d+)',text)]
   row=dict(gto=gto,fast_frontend=stream,reader_tracking=readers,status=status,error_deltas=sorted(set(delta)),errors=len(delta),log=str(log.relative_to(HERE)))
   rows.append(row);print(row,flush=True);(OUT/'checks.json').write_text(json.dumps(rows,indent=2))
assert all(r['status']=='passed' for r in rows if r['reader_tracking'])
