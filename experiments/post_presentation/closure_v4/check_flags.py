"""Integration tests of sticky flags, CSR observation/clear, FRM and masks."""
import argparse,csv,hashlib,importlib.util,json,os,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;STUDY=HERE.parent;REPO=STUDY.parents[1];sys.path.insert(0,str(STUDY));import run_simx as runner
parser=argparse.ArgumentParser();parser.add_argument('--final',action='store_true');options=parser.parse_args()
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_closure_20261210');BUILD=ROOT/'build';OUT=HERE/('results/'+os.environ.get('V4_VALIDATION_KIND','fcsr_validated') if options.final else 'results/fcsr_diagnostics');OUT.mkdir(parents=True,exist_ok=True)
spec=importlib.util.spec_from_file_location('matrix',REPO/'tests/b0_probe/run_matrix.py');matrix=importlib.util.module_from_spec(spec);spec.loader.exec_module(matrix)
rows=[]
for threads,warps in ((4,1),(4,4),(32,4)):
 lanes=' -DVX_CFG_SIMD_WIDTH=4 -DVX_CFG_NUM_FPU_LANES=4 -DVX_CFG_NUM_ALU_LANES=4 -DVX_CFG_NUM_LSU_LANES=4 -DVX_CFG_NUM_SFU_LANES=4' if options.final else ''
 env=os.environ.copy();env.update(CONFIGS=f'-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS={warps} -DVX_CFG_NUM_THREADS={threads} -DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1 -DVX_CFG_IBUF_SIZE=8'+lanes,MAKEFLAGS='-j4',SIMX_OOO_STATS='1',SIMX_OOO_SCAN_DEPTH='9',SIMX_FETCH_LINE_BUFFER='1',SIMX_FETCH_EARLY_PC='1',SIMX_OOO_HEAD_FIRST='0',SIMX_OOO_CROSS_STORE='0',SIMX_OOO_LOAD_PRIORITY='0',SIMX_OOO_REJECT_FIRST_BYPASS='0',SIMX_FCSR_SERIAL_READERS=str(int(options.final)))
 env.pop('SIMX_OOO_TEST_HOLD_PC',None)
 app=matrix.stage_app(ROOT);(app/'kernel.cpp').write_bytes((HERE/'fcsr_kernel.cpp').read_bytes())
 for gto in (0,1):
  profiles=(('serial_i',0,0),('serial_o',1,0),('overlap_i',0,1),('overlap_o',1,1)) if options.final else (('serial_i',0,0),('overlap_i',0,1),('overlap_o',1,1))
  for policy,ooo,overlap in profiles:
   env.update(SIMX_GTO=str(gto),SIMX_OOO_WINDOW=str(ooo),SIMX_FCSR_OVERLAP=str(overlap),SIMX_OOO_LOAD_BYPASS=str(ooo),SIMX_OOO_FP_ISSUE=str(ooo),SIMX_OOO_CROSS_FP=str(ooo))
   log=OUT/f't{threads}-w{warps}-g{gto}-{policy}.log'
   args='-n1 -x32 -y1' if options.final and threads==32 else '-n4 -x4 -y1'
   command=['./ci/blackbox.sh','--driver=simx',f'--app={app}',f'--args={args}'] if gto==0 and policy=='serial_i' else ['make','-C',str(app),'run-simx',f'OPTS={args}']
   try: text=runner.run(command,BUILD,log,env);status='passed'
   except RuntimeError: text=log.read_text();status='failed'
   perf=re.findall(r'^PERF: instrs=(\d+), cycles=(\d+),',text,re.M);assert perf
   r=dict(instrs=int(perf[-1][0]),cycles=int(perf[-1][1]));f=re.findall(r'^FCSR_STATS .*',text,re.M);assert len(f)==1
   counters={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',f[0])}
   row=dict(threads=threads,warps=warps,gto=gto,policy=policy,status=status,outputs=int(re.search(r'number of points: (\d+)',text)[1]),cycles=r['cycles'],instrs=r['instrs'],kernel_sha256=hashlib.sha256((app/'kernel.vxbin').read_bytes()).hexdigest(),**counters,log=str(log.relative_to(HERE)))
   rows.append(row)
   with (OUT/'checks.csv').open('w',newline='') as out:w=csv.DictWriter(out,list(row));w.writeheader();w.writerows(rows)
   print(row,flush=True)
(OUT/'complete.json').write_text(json.dumps({'runs':len(rows),'all_passed':all(r['status']=='passed' for r in rows),'checked_outputs':sum(r['outputs'] for r in rows),'scope':'integration checks; failures retained; no formal proof'},indent=2))
if options.final: assert all(r['status']=='passed' for r in rows)
