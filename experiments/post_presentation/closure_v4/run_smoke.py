"""Build/run final-source native applications in a fresh reproduction directory."""
import hashlib,json,os,re,sys
from pathlib import Path
from repro_config import vortex_root,output_dir,log_path
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent));import run_simx as runner
ROOT=vortex_root();BUILD=ROOT/'build';OUT=output_dir('smoke');rows=[]
config=(BUILD/'config.mk').read_text()
if not re.search(r'^VORTEX_HOME\s*\?=\s*'+re.escape(str(ROOT))+r'\s*$',config,re.M):
 raise RuntimeError('VORTEX_HOME differs from VORTEX_ROOT; rerun configure in this checkout.')
for appname,args,slots,expected in (('mixfu','-n16 -i64',4,(1200480,506294,509820)),('conv3','-n16',8,(50896,30467,28553))):
 app=BUILD/'tests/regression'/appname
 env=os.environ.copy();env.update(CONFIGS=f'-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS=1 -DVX_CFG_NUM_THREADS=4 -DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1 -DVX_CFG_IBUF_SIZE={slots} -DVX_CFG_L1_LINK_LATENCY=0',MAKEFLAGS='-j4',SIMX_GTO='1',SIMX_OOO_STATS='1',SIMX_OOO_SCAN_DEPTH=str(slots+1),SIMX_OOO_HEAD_FIRST='0',SIMX_OOO_CROSS_STORE='0',SIMX_OOO_LOAD_PRIORITY='0',SIMX_OOO_REJECT_FIRST_BYPASS='0',SIMX_FCSR_SERIAL_READERS='1',SIMX_FRONTEND_LEGACY_PORTS='0',SIMX_OOO_CROSS_FP='0')
 env.pop('SIMX_OOO_TEST_HOLD_PC',None)
 for idx,(name,optimized,ooo) in enumerate((('original_serial',0,0),('registered_inorder',1,0),('registered_expanded',1,1))):
  env.update(SIMX_FETCH_LINE_BUFFER=str(optimized),SIMX_FETCH_EARLY_PC=str(optimized),SIMX_FRONTEND_CONSERVATIVE=str(optimized),SIMX_FCSR_OVERLAP=str(optimized),SIMX_OOO_WINDOW=str(ooo),SIMX_OOO_FP_ISSUE=str(ooo),SIMX_OOO_LOAD_BYPASS=str(ooo))
  log=OUT/f'{appname}-{name}.log';cmd=['./ci/blackbox.sh','--driver=simx',f'--app={app}',f'--args={args}'] if idx==0 else ['make','-C',str(app),'run-simx',f'OPTS={args}']
  r=runner.parse(runner.run(cmd,BUILD,log,env))
  row=dict(workload=appname,policy=name,cycles=r['cycles'],recorded_cycles=expected[idx],matches_recorded=r['cycles']==expected[idx],instrs=r['instrs'],log=log_path(log),kernel_sha256=hashlib.sha256((app/'kernel.vxbin').read_bytes()).hexdigest());rows.append(row);print(row,flush=True)
  (OUT/'checks.json').write_text(json.dumps(rows,indent=2))
assert all(r['matches_recorded'] for r in rows),'Outputs passed, but cycles differ: check toolchain/configuration against recorded provenance.'
