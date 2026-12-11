"""Measure sequential handoff separately from line reuse and candidate classes."""
import csv,hashlib,importlib.util,json,os,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;STUDY=HERE.parent;REPO=STUDY.parents[1];sys.path.insert(0,str(STUDY));import run_simx as runner
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210');BUILD=ROOT/'build';OUT=HERE/'results/handoff';OUT.mkdir(parents=True,exist_ok=True)
spec=importlib.util.spec_from_file_location('matrix',REPO/'tests/b0_probe/run_matrix.py');matrix=importlib.util.module_from_spec(spec);spec.loader.exec_module(matrix)
profiles=[('original_i',0,0,0,0,0,0),('original_alu',1,0,0,0,0,0),('line_i',0,1,0,0,0,0),
          ('stream_i',0,1,1,0,0,0),('stream_alu',1,1,1,0,0,0),('stream_load',1,1,1,1,1,0),('stream_all',1,1,1,1,1,1)]
rows=[]
for latency,warps in ((0,1),(8,1),(24,1),(0,4)):
 env=os.environ.copy();env.update(CONFIGS=f'-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS={warps} -DVX_CFG_NUM_THREADS=4 -DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1 -DVX_CFG_IBUF_SIZE=8 -DVX_CFG_L1_LINK_LATENCY={latency}',
    MAKEFLAGS='-j4',SIMX_GTO='1',SIMX_OOO_STATS='1',SIMX_OOO_SCAN_DEPTH='9',SIMX_OOO_HEAD_FIRST='0',SIMX_OOO_CROSS_STORE='0',SIMX_OOO_LOAD_PRIORITY='0',SIMX_OOO_REJECT_FIRST_BYPASS='0')
 env.pop('SIMX_OOO_TEST_HOLD_PC',None)
 for workload,args in (('controlled8','-n4 -x4 -y1'),('conv3','-n16'),('mstress',f'-n{128//(warps*4)}')):
  if workload=='controlled8':
    app=matrix.stage_app(ROOT);(app/'kernel.cpp').write_text(matrix.kernel_source(8,0))
  else:app=BUILD/'tests/regression'/workload
  directory=OUT/f'{workload}-w{warps}-link{latency}';directory.mkdir(exist_ok=True)
  for policy,ooo,line,early,loads,boundary,fp in profiles:
    env.update(SIMX_OOO_WINDOW=str(ooo),SIMX_FETCH_LINE_BUFFER=str(line),SIMX_FETCH_EARLY_PC=str(early),SIMX_OOO_LOAD_BYPASS=str(loads),SIMX_OOO_CROSS_FP=str(boundary),SIMX_OOO_FP_ISSUE=str(fp))
    log=directory/f'{policy}.log';command=['./ci/blackbox.sh','--driver=simx',f'--app={app}',f'--args={args}'] if policy=='original_i' else ['make','-C',str(app),'run-simx',f'OPTS={args}']
    text=runner.run(command,BUILD,log,env);r=runner.parse(text);p={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',re.findall(r'^PROTO_STATS .*',text,re.M)[0])}
    row=dict(workload=workload,args=args,warps=warps,buffer_slots=8,scan_depth=9,data_link_latency=latency,policy=policy,
       cycles=r['cycles'],instrs=r['instrs'],bypasses=r['bypassed'],load_bypasses=p['load_bypasses'],fp_bypasses=p['fp_bypasses'],early_handoffs=p['early_handoffs'],
       line_hits=p['line_hits'],nonempty_warp_cycles=sum(p[f'occupancy_{i}'] for i in range(1,18)),
       supplied_at_most_2=sum(p[f'occupancy_{i}'] for i in (1,2)),max_selected=max((i for i in range(18) if p[f'selected_{i}']),default=0),
       kernel_sha256=hashlib.sha256((app/'kernel.vxbin').read_bytes()).hexdigest(),log=str(log.relative_to(HERE)))
    rows.append(row)
    with (OUT/'cycles.csv').open('w',newline='') as f:w=csv.DictWriter(f,list(row));w.writeheader();w.writerows(rows)
    print(row,flush=True)
(OUT/'complete.json').write_text(json.dumps({'rows':len(rows),'repeats':1,'purpose':'performance-first screen'},indent=2))
