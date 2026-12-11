"""Quick matched load-bypass screen on upstream memory and arithmetic kernels."""
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import sys
HERE=Path(__file__).resolve().parent;STUDY=HERE.parent;sys.path.insert(0,str(STUDY));import run_simx as runner
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210');BUILD=ROOT/'build';OUT=HERE/'results/load_screen';OUT.mkdir(parents=True,exist_ok=True)
profiles=[('original_i',0,0,0),('original_alu',1,0,0),('original_load',1,0,1),
          ('line_i',0,1,0),('line_alu',1,1,0),('line_load',1,1,1)]
rows=[]
for slots,warps in ((4,1),(4,4),(8,1),(8,4)):
    config=f'-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS={warps} -DVX_CFG_NUM_THREADS=4 -DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1 -DVX_CFG_IBUF_SIZE={slots}'
    env=os.environ.copy();env.update(CONFIGS=config,MAKEFLAGS='-j4',SIMX_GTO='1',SIMX_OOO_STATS='1',SIMX_OOO_SCAN_DEPTH=str(slots+1),SIMX_OOO_HEAD_FIRST='0',
        SIMX_OOO_CROSS_FP='0',SIMX_OOO_CROSS_STORE='0',SIMX_OOO_LOAD_PRIORITY='0',SIMX_OOO_TRACE_ARB='0',SIMX_OOO_REJECT_FIRST_BYPASS='0')
    env.pop('SIMX_OOO_TEST_HOLD_PC',None)
    tasks=[('mstress',f'-n{128//(warps*4)}'),('sgemm','-n16')]
    for workload,args in tasks:
        app=BUILD/'tests/regression'/workload;directory=OUT/f'{workload}-w{warps}-b{slots}';directory.mkdir(exist_ok=True)
        for policy,ooo,line,loads in profiles:
            env.update(SIMX_OOO_WINDOW=str(ooo),SIMX_FETCH_LINE_BUFFER=str(line),SIMX_OOO_LOAD_BYPASS=str(loads))
            command=['./ci/blackbox.sh','--driver=simx',f'--app={app}',f'--args={args}'] if policy=='original_i' else ['make','-C',str(app),'run-simx',f'OPTS={args}']
            log=directory/f'{policy}.log';text=runner.run(command,BUILD,log,env);report=runner.parse(text)
            stats=re.findall(r'^PROTO_STATS .*',text,re.M);assert len(stats)==1
            counters={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',stats[0])}
            row=dict(workload=workload,args=args,warps=warps,buffer_slots=slots,scan_depth=slots+1,policy=policy,ooo=ooo,line_buffer=line,load_bypass=loads,
                cycles=report['cycles'],instrs=report['instrs'],bypasses=report['bypassed'],load_bypasses=counters['load_bypasses'],line_hits=counters['line_hits'],
                max_selected=max((i for i in range(18) if counters[f'selected_{i}']),default=0),log=str(log.relative_to(HERE)),
                kernel_sha256=hashlib.sha256((app/'kernel.vxbin').read_bytes()).hexdigest())
            rows.append(row)
            with (OUT/'cycles.csv').open('w',newline='') as f:
                w=csv.DictWriter(f,list(row));w.writeheader();w.writerows(rows)
            print(row,flush=True)
(OUT/'complete.json').write_text(json.dumps({'rows':len(rows),'repeats':1,'purpose':'screen only'},indent=2))
