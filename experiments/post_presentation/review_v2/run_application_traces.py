"""Collect representative regressions with arbitration and packet-aware events."""
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run_simx as runner
HERE=Path(__file__).resolve().parent;OUT=HERE/'results/application_traces';OUT.mkdir(parents=True,exist_ok=True)
RAW=Path('/home/zhao2003/cs254a_project3/review_v2_traces');RAW.mkdir(exist_ok=True)
env=os.environ.copy();local='/home/zhao2003/cs254a_project3/rtl_tools/usr'
env.update(CONFIGS='-DVX_CFG_NUM_CORES=4 -DVX_CFG_NUM_WARPS=32 -DVX_CFG_NUM_THREADS=4',MAKEFLAGS='-j4',
    SIMX_GTO='1',SIMX_OOO_WINDOW='1',SIMX_OOO_STATS='1',SIMX_OOO_TRACE_ARB='1',SIMX_OOO_REJECT_FIRST_BYPASS='0')
env.pop('SIMX_OOO_TEST_HOLD_PC',None)
env['LD_LIBRARY_PATH']=local+'/lib/x86_64-linux-gnu:'+env.get('LD_LIBRARY_PATH','')
env['LIBRARY_PATH']=local+'/lib/x86_64-linux-gnu:'+env.get('LIBRARY_PATH','')
env['CPLUS_INCLUDE_PATH']=local+'/include:'+env.get('CPLUS_INCLUDE_PATH','')
env['OCL_ICD_LIB_DIR']=local+'/lib/x86_64-linux-gnu'
cases=[('sgemm3','i4',0,5,0,0,15772),('sgemm3','legacy5',1,5,0,0,15674),('sgemm3','s2',1,2,0,0,16259),
       ('sgemm2','legacy5',1,5,0,0,12593),('sgemm2','head_first5',1,5,1,0,13107),('sgemm2','fp5',1,5,0,1,12676)]
records=[]
for name,policy,enabled,depth,head,fp,expected in cases:
    label=f'{name}-{policy}'
    raw=RAW/f'{label}.trace'
    env.update(SIMX_OOO_WINDOW=str(enabled),SIMX_OOO_SCAN_DEPTH=str(depth),SIMX_OOO_HEAD_FIRST=str(head),SIMX_OOO_CROSS_FP=str(fp))
    app=runner.BUILD/f'tests/opencl/{name}'
    runner.run(['./ci/blackbox.sh','--driver=simx',f'--app={app}','--args=-n16','--debug=4',f'--log={raw}'],
               runner.BUILD,OUT/f'{label}-driver.log',env)
    # Parsing once confirms output verification, instrumentation and cycle identity.
    report=runner.parse(raw.read_text())
    assert report['cycles']==expected,(label,report['cycles'],expected)
    packed=OUT/f'{label}.trace.gz'
    with raw.open('rb') as source, gzip.open(packed,'wb',compresslevel=6) as target:shutil.copyfileobj(source,target)
    original_hash=hashlib.sha256(raw.read_bytes()).hexdigest()
    with gzip.open(packed,'rb') as f:assert hashlib.sha256(f.read()).hexdigest()==original_hash
    records.append(dict(workload=name,policy=policy,cycles=report['cycles'],instrs=report['instrs'],raw_path=str(raw),
                        gzip_file=packed.name,uncompressed_sha256=original_hash,uncompressed_bytes=raw.stat().st_size,
                        compressed_bytes=packed.stat().st_size,depth=depth,head_first=head,fp_cross=fp))
    print(records[-1],flush=True)
    (OUT/'manifest.json').write_text(json.dumps(records,indent=2)+'\n')
(OUT/'complete.json').write_text(json.dumps({'traces':len(records),'all_cycles_match_release':True},indent=2))
