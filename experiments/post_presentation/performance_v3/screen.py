"""Small performance-first screen; no RTL/formal work before measured gains."""
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
HERE=Path(__file__).resolve().parent;STUDY=HERE.parent;REPO=STUDY.parents[1]
sys.path.insert(0,str(STUDY));import run_simx
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210');BUILD=ROOT/'build'
OUT=HERE/'results/screen';OUT.mkdir(parents=True,exist_ok=True)
spec=importlib.util.spec_from_file_location('matrix',REPO/'tests/b0_probe/run_matrix.py')
matrix=importlib.util.module_from_spec(spec);spec.loader.exec_module(matrix)
profiles=[('original_i',0,0,0,0),('original_o',1,0,0,0),('line_i',0,1,0,0),('line_o',1,1,0,0),
          ('store_o',1,0,1,0),('line_store_o',1,1,1,0),('line_load_i',0,1,0,1),('line_load_o',1,1,0,1)]
rows=[]
def run(command,folder,env,log):
    with log.open('w') as f:r=subprocess.run(command,cwd=folder,env=env,stdout=f,stderr=subprocess.STDOUT)
    if r.returncode:raise RuntimeError(f'{command}; {log}')
    return log.read_text()
for slots,warps in ((4,1),(4,4),(8,1),(8,4)):
    config=f'-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS={warps} -DVX_CFG_NUM_THREADS=4 -DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1 -DVX_CFG_IBUF_SIZE={slots}'
    env=os.environ.copy();env.update(CONFIGS=config,MAKEFLAGS='-j4',SIMX_GTO='1',SIMX_OOO_STATS='1',SIMX_OOO_SCAN_DEPTH=str(slots+1),
        SIMX_OOO_HEAD_FIRST='0',SIMX_OOO_CROSS_FP='0',SIMX_OOO_REJECT_FIRST_BYPASS='0',SIMX_OOO_TRACE_ARB='0')
    env.pop('SIMX_OOO_TEST_HOLD_PC',None)
    tasks=[('controlled_count8','-n4 -x4 -y1'),('mstress',f'-n{128//(warps*4)}')]
    if slots==4:tasks += [('controlled_count0','-n4 -x4 -y1'),('sgemm','-n16')]
    for workload,args in tasks:
        if workload.startswith('controlled'):
            app=matrix.stage_app(ROOT)
            source=matrix.kernel_source(8 if workload.endswith('8') else 0,0)
            (app/'kernel.cpp').write_text(source)
        else:app=BUILD/'tests/regression'/workload
        directory=OUT/f'{workload}-w{warps}-b{slots}';directory.mkdir(exist_ok=True)
        if workload.startswith('controlled'):(directory/'kernel.cpp').write_text(source)
        for policy,ooo,line,store,load in profiles:
            env.update(SIMX_OOO_WINDOW=str(ooo),SIMX_FETCH_LINE_BUFFER=str(line),SIMX_OOO_CROSS_STORE=str(store),SIMX_OOO_LOAD_PRIORITY=str(load))
            log=directory/f'{policy}.log'
            command=['./ci/blackbox.sh','--driver=simx',f'--app={app}',f'--args={args}'] if policy=='original_i' else ['make','-C',str(app),'run-simx',f'OPTS={args}']
            report=run_simx.parse(run(command,BUILD,env,log))
            proto=re.findall(r'^PROTO_STATS .*',log.read_text(),re.M)
            assert len(proto)==1
            info={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',proto[0])}
            assert info['line_buffer']==line and info['buffer_slots']==slots and info['scan_depth']==slots+1
            row=dict(workload=workload,args=args,warps=warps,cores=1,buffer_slots=slots,scan_depth=slots+1,policy=policy,
                ooo=ooo,line_buffer=line,cross_store=store,load_priority=load,cycles=report['cycles'],instrs=report['instrs'],
                bypasses=report['bypassed'],line_hits=info['line_hits'],fetch_requests=info['fetch_requests'],
                supplied_at_most_2=sum(info[f'occupancy_{i}'] for i in (1,2)),nonempty_warp_cycles=sum(info[f'occupancy_{i}'] for i in range(1,18)),
                max_selected=max((i for i in range(18) if info[f'selected_{i}']),default=0),log=str(log.relative_to(HERE)),
                kernel_sha256=hashlib.sha256((app/'kernel.vxbin').read_bytes()).hexdigest())
            rows.append(row)
            with (OUT/'cycles.csv').open('w',newline='') as f:
                w=csv.DictWriter(f,list(row));w.writeheader();w.writerows(rows)
            print({k:row[k] for k in ('workload','warps','buffer_slots','policy','cycles','bypasses','line_hits','max_selected')},flush=True)
(OUT/'complete.json').write_text(json.dumps({'rows':len(rows),'repeats':1,'purpose':'prototype screening, not selected final evidence'},indent=2))
