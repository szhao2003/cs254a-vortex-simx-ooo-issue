"""Fill missing software DSE points, then run a fixed upstream application suite."""
import csv
import json
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import run_simx as runner
OUT=HERE/'results/performance'
OUT.mkdir(parents=True,exist_ok=True)
rows=list(csv.DictReader((OUT/'cycles.csv').open())) if (OUT/'cycles.csv').exists() else []

def save():
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with (OUT/'cycles.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,keys);w.writeheader();w.writerows(rows)

def experiment(app,args,cores,warps,family,policies):
    runner.POLICIES=policies
    directory=OUT/f'{family}-{app.name}-c{cores}-w{warps}-{args.replace(" ","_")}'
    if all(any(r['log_directory']==directory.name and r['policy']==p[0] for r in rows) for p in policies):
        print('REUSE completed',directory.name,flush=True)
        return
    directory.mkdir(exist_ok=True)
    config=f'-DVX_CFG_NUM_CORES={cores} -DVX_CFG_NUM_WARPS={warps} -DVX_CFG_NUM_THREADS=4'
    common=dict(family=family,workload=app.name,cores=cores,warps=warps,args=args,log_directory=directory.name)
    # The shared runner builds through i4. When only missing policies are
    # requested, explicitly build the identical config once without measuring
    # an extra baseline row or replacing its archived evidence.
    if policies[0][0]!='i4':
        import os
        env=os.environ.copy()
        local='/home/zhao2003/cs254a_project3/rtl_tools/usr'
        env.update(CONFIGS=config,MAKEFLAGS='-j4',SIMX_GTO='1',SIMX_OOO_WINDOW='0',SIMX_OOO_STATS='1',SIMX_OOO_CROSS_FP='0',SIMX_OOO_HEAD_FIRST='0')
        env['LD_LIBRARY_PATH']=local+'/lib/x86_64-linux-gnu:'+env.get('LD_LIBRARY_PATH','')
        env['LIBRARY_PATH']=local+'/lib/x86_64-linux-gnu:'+env.get('LIBRARY_PATH','')
        env['CPLUS_INCLUDE_PATH']=local+'/include:'+env.get('CPLUS_INCLUDE_PATH','')
        env['OCL_ICD_LIB_DIR']=local+'/lib/x86_64-linux-gnu'
        runner.run(['./ci/blackbox.sh','--driver=simx',f'--app={app}',f'--args={args}'],runner.BUILD,directory/'configuration-control.log',env)
    for result in runner.sweep(app,args,config,directory,common):
        rows.append(result);save()

# Add depths 3 and 4 to every existing size/core/warp configuration, not only
# to points where full scanning was previously favorable.
for cores in (1,4):
 for warps in (4,8,32):
  for size in (16,32):
    experiment(runner.BUILD/'tests/opencl/sgemm2',f'-n{size}',cores,warps,'missing_dse',
               [('s3',1,3,0),('s4',1,4,0)])

# Chosen from upstream semantics before looking at speedups. wgather is a lane
# intrinsic test, not memory gather, so it is deliberately not relabeled as a
# memory application. stencil3d has an upstream option-parser mismatch for -b;
# use the default block size of two and specify only the valid -n option.
suite=[('sgemv','-m64 -n64','vectorized matrix-vector multiply'),
       ('stencil3d','-n8','27-neighbor three-dimensional stencil'),
       ('sort','fixed total 256 elements','integer ordering workload'),
       ('chase','-b65536 -i256 -w0','dependent pointer loads')]
(OUT/'suite.json').write_text(json.dumps(suite,indent=2))
policies=[('i4',0,5,0),('s1',1,1,0),('s2',1,2,0),('s3',1,3,0),('s4',1,4,0),('legacy5',1,5,0)]
for cores in (1,4):
 for name,args,_ in suite:
    if name=='sort': args=f'-n{256//(cores*4*4)}'
    experiment(runner.BUILD/'tests/regression'/name,args,cores,4,'applications',policies)
(OUT/'complete.json').write_text(json.dumps({'rows':len(rows),'repeats':2},indent=2))
