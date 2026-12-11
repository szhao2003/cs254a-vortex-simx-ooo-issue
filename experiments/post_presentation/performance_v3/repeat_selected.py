"""Repeat promising designs; separate frontend, flag overlap, and OoO contributions."""
import argparse,csv,hashlib,json,os,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent));import run_simx as runner
parser=argparse.ArgumentParser();parser.add_argument('--quick',action='store_true');parser.add_argument('--output',type=Path);options=parser.parse_args()
ROOT=Path(os.environ.get('VORTEX_PERF','/home/zhao2003/cs254a_project3/vortex_perf_20261210'));BUILD=ROOT/'build';OUT=options.output or HERE/('results/selected_quick' if options.quick else 'results/selected');OUT.mkdir(parents=True,exist_ok=True)
rows=[]
profiles=[('serial_i',0,0,0,0),('serial_alu',1,0,0,0),('flags_i',0,0,0,1),('flags_all',1,0,1,1),
 ('stream_serial_i',0,1,0,0),('stream_serial_all',1,1,1,0),('stream_flags_i',0,1,0,1),('stream_flags_all',1,1,1,1)]
for slots,warps in (((4,1),) if options.quick else ((4,1),(4,4),(4,8),(8,1),(8,4))):
 env=os.environ.copy();env.update(CONFIGS=f'-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS={warps} -DVX_CFG_NUM_THREADS=4 -DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1 -DVX_CFG_IBUF_SIZE={slots} -DVX_CFG_L1_LINK_LATENCY=0',
 MAKEFLAGS='-j4',SIMX_GTO='1',SIMX_OOO_STATS='1',SIMX_OOO_SCAN_DEPTH=str(slots+1),SIMX_OOO_HEAD_FIRST='0',SIMX_OOO_CROSS_STORE='0',SIMX_OOO_LOAD_PRIORITY='0',SIMX_OOO_REJECT_FIRST_BYPASS='0',SIMX_FCSR_SERIAL_READERS='1')
 env.pop('SIMX_OOO_TEST_HOLD_PC',None)
 tasks=[('mixfu','-n8 -i16'),('conv3','-n16')]
 if not options.quick and slots==4 and warps in (1,4): tasks.append(('mixfu','-n16 -i64'))
 for appname,args in tasks:
  app=BUILD/'tests/regression'/appname;directory=OUT/f'{appname}-{args.replace(" ","_").replace("-","")}-b{slots}-w{warps}';directory.mkdir(exist_ok=True)
  for policy,ooo,stream,expanded,flags in profiles:
   env.update(SIMX_OOO_WINDOW=str(ooo),SIMX_FETCH_LINE_BUFFER=str(stream),SIMX_FETCH_EARLY_PC=str(stream),SIMX_OOO_LOAD_BYPASS=str(expanded),SIMX_OOO_CROSS_FP=str(expanded),SIMX_OOO_FP_ISSUE=str(expanded),SIMX_FCSR_OVERLAP=str(flags))
   repeats=[]
   for repeat in (1,2):
    log=directory/f'{policy}-{repeat}.log';command=['./ci/blackbox.sh','--driver=simx',f'--app={app}',f'--args={args}'] if policy=='serial_i' and repeat==1 else ['make','-C',str(app),'run-simx',f'OPTS={args}']
    text=runner.run(command,BUILD,log,env);r=runner.parse(text);p={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',re.findall(r'^PROTO_STATS .*',text,re.M)[0])};f={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',re.findall(r'^FCSR_STATS .*',text,re.M)[0])}
    row=dict(workload=appname,args=args,warps=warps,buffer_slots=slots,scan_depth=slots+1,data_link_latency=0,policy=policy,repeat=repeat,cycles=r['cycles'],instrs=r['instrs'],bypasses=r['bypassed'],load_bypasses=p['load_bypasses'],fp_bypasses=p['fp_bypasses'],line_hits=p['line_hits'],fetch_requests=p['fetch_requests'],early_handoffs=p['early_handoffs'],**f,kernel_sha256=hashlib.sha256((app/'kernel.vxbin').read_bytes()).hexdigest(),log=os.path.relpath(log,HERE))
    rows.append(row);repeats.append({k:v for k,v in row.items() if k not in ('repeat','log')})
    with (OUT/'cycles.csv').open('w',newline='') as out:w=csv.DictWriter(out,list(row));w.writeheader();w.writerows(rows)
    print(row,flush=True)
   assert repeats[0]==repeats[1],(directory,policy)
(OUT/'complete.json').write_text(json.dumps({'rows':len(rows),'repeats':2,'all_repeats_identical':True,'all_application_outputs_checked':True,'fcsr_counter_limit':16,'serial_control_tracks_readers':True},indent=2))
