"""Quick genuine-FP-candidate screen, separate from older FP boundary relaxation."""
import csv,json,os,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent));import run_simx as runner
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210');BUILD=ROOT/'build';OUT=HERE/'results/fp_issue';OUT.mkdir(parents=True,exist_ok=True)
rows=[]
profiles=[('line_i',0,0,0,0),('line_alu',1,0,0,0),('line_load_fp_boundary',1,1,1,0),('line_fp_issue',1,0,0,1),('line_all',1,1,1,1)]
for latency in (0,8):
 env=os.environ.copy();env.update(CONFIGS=f'-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS=1 -DVX_CFG_NUM_THREADS=4 -DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1 -DVX_CFG_IBUF_SIZE=8 -DVX_CFG_L1_LINK_LATENCY={latency}',
    MAKEFLAGS='-j4',SIMX_GTO='1',SIMX_OOO_STATS='1',SIMX_OOO_SCAN_DEPTH='9',SIMX_FETCH_LINE_BUFFER='1',SIMX_OOO_HEAD_FIRST='0',SIMX_OOO_CROSS_STORE='0',SIMX_OOO_LOAD_PRIORITY='0',SIMX_OOO_REJECT_FIRST_BYPASS='0')
 env.pop('SIMX_OOO_TEST_HOLD_PC',None)
 for appname,args in (('conv3','-n16'),('dotproduct','-n128'),('sgemm','-n16')):
  app=BUILD/'tests/regression'/appname;directory=OUT/f'{appname}-link{latency}';directory.mkdir(exist_ok=True)
  for policy,ooo,loads,boundary,fp in profiles:
    env.update(SIMX_OOO_WINDOW=str(ooo),SIMX_OOO_LOAD_BYPASS=str(loads),SIMX_OOO_CROSS_FP=str(boundary),SIMX_OOO_FP_ISSUE=str(fp))
    log=directory/f'{policy}.log';command=['./ci/blackbox.sh','--driver=simx',f'--app={app}',f'--args={args}'] if policy=='line_i' else ['make','-C',str(app),'run-simx',f'OPTS={args}']
    text=runner.run(command,BUILD,log,env);r=runner.parse(text);p={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',re.findall(r'^PROTO_STATS .*',text,re.M)[0])}
    row=dict(workload=appname,args=args,warps=1,buffer_slots=8,scan_depth=9,data_link_latency=latency,policy=policy,
       cycles=r['cycles'],instrs=r['instrs'],bypasses=r['bypassed'],load_bypasses=p['load_bypasses'],fp_bypasses=p['fp_bypasses'],log=str(log.relative_to(HERE)))
    rows.append(row)
    with (OUT/'cycles.csv').open('w',newline='') as f:w=csv.DictWriter(f,list(row));w.writeheader();w.writerows(rows)
    print(row,flush=True)
(OUT/'complete.json').write_text(json.dumps({'rows':len(rows),'repeats':1,'purpose':'candidate screening'},indent=2))
