"""Targeted final-source ablations, not a workload/configuration search."""
import csv,hashlib,json,os,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent));import run_simx as runner
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_closure_20261210');BUILD=ROOT/'build';OUT=HERE/'results/performance';OUT.mkdir(parents=True,exist_ok=True)
rows=[]
def execute(appname,args,warps,slots,latency,profiles,scenario):
 env=os.environ.copy();env.update(CONFIGS=f'-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS={warps} -DVX_CFG_NUM_THREADS=4 -DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1 -DVX_CFG_IBUF_SIZE={slots} -DVX_CFG_L1_LINK_LATENCY={latency}',MAKEFLAGS='-j4',SIMX_GTO='1',SIMX_OOO_STATS='1',SIMX_OOO_SCAN_DEPTH=str(slots+1),SIMX_OOO_HEAD_FIRST='0',SIMX_OOO_CROSS_STORE='0',SIMX_OOO_LOAD_PRIORITY='0',SIMX_OOO_REJECT_FIRST_BYPASS='0',SIMX_FCSR_SERIAL_READERS='1')
 env.pop('SIMX_OOO_TEST_HOLD_PC',None);app=BUILD/'tests/regression'/appname
 directory=OUT/f'{scenario}-{appname}-w{warps}-b{slots}-l{latency}';directory.mkdir(exist_ok=True)
 for idx,(name,line,early,conservative,flags,issue,legacy) in enumerate(profiles):
  env.update(SIMX_FETCH_LINE_BUFFER=str(line),SIMX_FETCH_EARLY_PC=str(early),SIMX_FRONTEND_CONSERVATIVE=str(conservative),SIMX_FRONTEND_LEGACY_PORTS=str(legacy),SIMX_FCSR_OVERLAP=str(flags),SIMX_OOO_WINDOW=str(int(issue!='i')),SIMX_OOO_LOAD_BYPASS=str(int(issue in ('load','all'))),SIMX_OOO_FP_ISSUE=str(int(issue in ('fp','all'))),SIMX_OOO_CROSS_FP='0')
  repeated=[]
  for repeat in (1,2):
   log=directory/f'{name}-{repeat}.log';cmd=['./ci/blackbox.sh','--driver=simx',f'--app={app}',f'--args={args}'] if idx==0 and repeat==1 else ['make','-C',str(app),'run-simx',f'OPTS={args}']
   text=runner.run(cmd,BUILD,log,env);r=runner.parse(text);p={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',re.findall(r'^PROTO_STATS .*',text,re.M)[0])}
   assert legacy or p['max_slice_transfers']<=1
   row=dict(scenario=scenario,workload=appname,args=args,warps=warps,slots=slots,depth=slots+1,link_latency=latency,policy=name,line=line,early=early,conservative=conservative,flags=flags,issue=issue,legacy_ports=legacy,repeat=repeat,cycles=r['cycles'],instrs=r['instrs'],bypasses=r['bypassed'],load_bypasses=p['load_bypasses'],fp_bypasses=p['fp_bypasses'],max_transfers=p['max_transfers'],max_slice_transfers=p['max_slice_transfers'],dual_cycles=p['dual_cycles'],fill_forward=p['fill_forward'],kernel_sha256=hashlib.sha256((app/'kernel.vxbin').read_bytes()).hexdigest(),log=str(log.relative_to(HERE)))
   rows.append(row);repeated.append({k:v for k,v in row.items() if k not in ('repeat','log')})
   with (OUT/'cycles.csv').open('w',newline='') as out:w=csv.DictWriter(out,list(row));w.writeheader();w.writerows(rows)
   print(row,flush=True)
  assert repeated[0]==repeated[1]
for warps in (1,4):
 for app,args,slots in (('mixfu','-n16 -i64',4),('conv3','-n16',8)):
  profiles=[]
  if warps==1:
   for conservative in (0,1):
    for label,line,early in (('original',0,0),('line',1,0),('early',0,1),('combined',1,1)):
     if conservative and not early:continue
     for flags in (0,1):profiles.append((f'{label}-c{conservative}-f{flags}-i',line,early,conservative,flags,'i',0))
    for issue in ('int','fp','load','all'):profiles.append((f'combined-c{conservative}-f1-{issue}',1,1,conservative,1,issue,0))
    profiles.append((f'combined-c{conservative}-f0-all',1,1,conservative,0,'all',0))
  else:
   profiles=[('original-c0-f0-i',0,0,0,0,'i',0),('combined-c0-f0-i',1,1,0,0,'i',0),('combined-c0-f1-i',1,1,0,1,'i',0),('combined-c0-f1-all',1,1,0,1,'all',0),('combined-c1-f1-i',1,1,1,1,'i',0),('combined-c1-f1-all',1,1,1,1,'all',0)]
  execute(app,args,warps,slots,0,profiles,'main')
execute('conv3','-n16',1,8,24,[(f'combined-c{c}-f1-{i}',1,1,c,1,i,0) for c in (0,1) for i in ('i','all')],'long_link')
for app,args,slots in (('mixfu','-n8 -i16',4),('conv3','-n16',8)):
 execute(app,args,4,slots,0,[('legacy-ports-i',1,1,0,1,'i',1),('strict-ports-i',1,1,0,1,'i',0)],'port_audit')
(OUT/'complete.json').write_text(json.dumps(dict(runs=len(rows),identical_repeats=True,issue_width=1,fetch_width=1,all_outputs_checked=True),indent=2))
