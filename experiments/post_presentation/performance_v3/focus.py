"""Focused native-application and existing data-link-latency opportunity sweep."""
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
HERE=Path(__file__).resolve().parent;STUDY=HERE.parent;REPO=STUDY.parents[1]
sys.path.insert(0,str(STUDY));import run_simx as runner
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210');BUILD=ROOT/'build';OUT=HERE/'results/focus';OUT.mkdir(parents=True,exist_ok=True)
spec=importlib.util.spec_from_file_location('matrix',REPO/'tests/b0_probe/run_matrix.py');matrix=importlib.util.module_from_spec(spec);spec.loader.exec_module(matrix)
profiles=[('line_i',0,0,0),('line_alu',1,0,0),('line_load',1,1,0),('line_load_fp',1,1,1)]
rows=[]
for latency in (0,8,24):
    slots=8;warps=1
    config=f'-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS=1 -DVX_CFG_NUM_THREADS=4 -DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1 -DVX_CFG_IBUF_SIZE=8 -DVX_CFG_L1_LINK_LATENCY={latency}'
    env=os.environ.copy();env.update(CONFIGS=config,MAKEFLAGS='-j4',SIMX_GTO='1',SIMX_OOO_STATS='1',SIMX_OOO_SCAN_DEPTH='9',
       SIMX_FETCH_LINE_BUFFER='1',SIMX_OOO_HEAD_FIRST='0',SIMX_OOO_CROSS_STORE='0',SIMX_OOO_LOAD_PRIORITY='0',SIMX_OOO_TRACE_ARB='0',SIMX_OOO_REJECT_FIRST_BYPASS='0')
    env.pop('SIMX_OOO_TEST_HOLD_PC',None)
    for workload,args in [('conv3','-n16'),('mstress','-n32'),('controlled8','-n4 -x4 -y1'),('controlled12','-n4 -x4 -y1')]:
        if workload.startswith('controlled'):
            app=matrix.stage_app(ROOT);source=matrix.kernel_source(int(workload.removeprefix('controlled')),0)
            (app/'kernel.cpp').write_text(source)
        else:app=BUILD/'tests/regression'/workload
        directory=OUT/f'{workload}-link{latency}';directory.mkdir(exist_ok=True)
        if workload.startswith('controlled'):(directory/'kernel.cpp').write_text(source)
        for policy,ooo,loads,fp in profiles:
            env.update(SIMX_OOO_WINDOW=str(ooo),SIMX_OOO_LOAD_BYPASS=str(loads),SIMX_OOO_CROSS_FP=str(fp))
            log=directory/f'{policy}.log'
            command=['./ci/blackbox.sh','--driver=simx',f'--app={app}',f'--args={args}'] if policy=='line_i' else ['make','-C',str(app),'run-simx',f'OPTS={args}']
            text=runner.run(command,BUILD,log,env);report=runner.parse(text)
            counters={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',re.findall(r'^PROTO_STATS .*',text,re.M)[0])}
            row=dict(workload=workload,args=args,cores=1,warps=1,buffer_slots=8,scan_depth=9,data_link_latency=latency,policy=policy,
               ooo=ooo,line_buffer=1,load_bypass=loads,cross_fp=fp,cycles=report['cycles'],instrs=report['instrs'],bypasses=report['bypassed'],
               load_bypasses=counters['load_bypasses'],line_hits=counters['line_hits'],log=str(log.relative_to(HERE)),
               kernel_sha256=hashlib.sha256((app/'kernel.vxbin').read_bytes()).hexdigest())
            rows.append(row)
            with (OUT/'cycles.csv').open('w',newline='') as f:
                w=csv.DictWriter(f,list(row));w.writeheader();w.writerows(rows)
            print(row,flush=True)
(OUT/'complete.json').write_text(json.dumps({'rows':len(rows),'repeats':1,'latency_scope':'existing core-to-data-L1 link, each direction; not DRAM latency'},indent=2))
