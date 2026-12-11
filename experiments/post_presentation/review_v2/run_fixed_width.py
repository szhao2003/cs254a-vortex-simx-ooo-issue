"""Fill W=32 points at fixed issue/fetch width; W=4/8 already default to one."""
import csv
import json
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import run_simx as runner
OUT=HERE/'results/fixed_width_warps';OUT.mkdir(parents=True,exist_ok=True)
runner.POLICIES=[('i4',0,5,0),('s2',1,2,0),('s3',1,3,0),('s4',1,4,0),('legacy5',1,5,0)]
rows=[]
for cores in (1,4):
 for size in (16,32):
    directory=OUT/f'c{cores}-w32-n{size}-iw1-fw1';directory.mkdir(exist_ok=True)
    config=f'-DVX_CFG_NUM_CORES={cores} -DVX_CFG_NUM_WARPS=32 -DVX_CFG_NUM_THREADS=4 -DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1'
    common=dict(workload='opencl_sgemm2',cores=cores,warps=32,input=size,issue_width=1,fetch_width=1,log_directory=directory.name)
    for row in runner.sweep(runner.BUILD/'tests/opencl/sgemm2',f'-n{size}',config,directory,common):
        rows.append(row)
        with (OUT/'cycles.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
(OUT/'complete.json').write_text(json.dumps({'rows':len(rows),'repeats':2,'issue_width':1,'fetch_width':1},indent=2))
