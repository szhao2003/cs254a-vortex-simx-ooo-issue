"""Screen unmodified upstream kernels and retain errors as well as regressions."""
import csv,hashlib,json,os,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent));import run_simx as runner
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210');BUILD=ROOT/'build';OUT=HERE/'results/apps';OUT.mkdir(parents=True,exist_ok=True)
rows=[]
profiles=[('original_i',0,0,0,0),('stream_i',0,1,0,0),('stream_all',1,1,1,0),('flags_i',0,1,0,1),('flags_all',1,1,1,1)]
for slots in (8,16):
 env=os.environ.copy();env.update(CONFIGS=f'-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS=1 -DVX_CFG_NUM_THREADS=4 -DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1 -DVX_CFG_IBUF_SIZE={slots} -DVX_CFG_L1_LINK_LATENCY=0',
 MAKEFLAGS='-j4',SIMX_GTO='1',SIMX_OOO_STATS='1',SIMX_OOO_SCAN_DEPTH=str(slots+1),SIMX_OOO_HEAD_FIRST='0',SIMX_OOO_CROSS_STORE='0',SIMX_OOO_LOAD_PRIORITY='0',SIMX_OOO_REJECT_FIRST_BYPASS='0')
 env.pop('SIMX_OOO_TEST_HOLD_PC',None)
 for appname,args in (('mixfu','-n8 -i16'),('softmax','-n16'),('jacobi','-n16'),('pathfinder','-n16'),('conv3','-n32')):
  app=BUILD/'tests/regression'/appname;directory=OUT/f'{appname}-b{slots}';directory.mkdir(exist_ok=True)
  for policy,ooo,stream,expanded,flags in profiles:
   env.update(SIMX_OOO_WINDOW=str(ooo),SIMX_FETCH_LINE_BUFFER=str(stream),SIMX_FETCH_EARLY_PC=str(stream),SIMX_OOO_LOAD_BYPASS=str(expanded),SIMX_OOO_CROSS_FP=str(expanded),SIMX_OOO_FP_ISSUE=str(expanded),SIMX_FCSR_OVERLAP=str(flags))
   log=directory/f'{policy}.log';command=['./ci/blackbox.sh','--driver=simx',f'--app={app}',f'--args={args}'] if policy=='original_i' else ['make','-C',str(app),'run-simx',f'OPTS={args}']
   row=dict(workload=appname,args=args,warps=1,buffer_slots=slots,scan_depth=slots+1,data_link_latency=0,policy=policy,status='passed',cycles='',instrs='',bypasses='',load_bypasses='',fp_bypasses='',kernel_sha256='',log=str(log.relative_to(HERE)))
   try:
    text=runner.run(command,BUILD,log,env);r=runner.parse(text);p={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',re.findall(r'^PROTO_STATS .*',text,re.M)[0])}
    row.update(cycles=r['cycles'],instrs=r['instrs'],bypasses=r['bypassed'],load_bypasses=p['load_bypasses'],fp_bypasses=p['fp_bypasses'],kernel_sha256=hashlib.sha256((app/'kernel.vxbin').read_bytes()).hexdigest())
   except Exception as exc: row['status']='failed: '+str(exc)
   rows.append(row)
   with (OUT/'cycles.csv').open('w',newline='') as f:w=csv.DictWriter(f,list(row));w.writeheader();w.writerows(rows)
   print(row,flush=True)
   if row['status']!='passed' and policy=='original_i': break
(OUT/'complete.json').write_text(json.dumps({'rows':len(rows),'repeats':1,'purpose':'unmodified upstream application screening; failures retained'},indent=2))
