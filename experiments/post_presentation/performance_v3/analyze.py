"""Recheck raw evidence and derive scoped ablations; no simulations are run."""
import csv,hashlib,json,re,sys
from collections import defaultdict
from pathlib import Path
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent));import run_simx as runner
OUT=HERE/'results';FIG=HERE/'figures';FIG.mkdir(exist_ok=True)
def read(path):return list(csv.DictReader(path.open()))
def write(name,rows):
 with (OUT/name).open('w',newline='') as f:w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
verified=[];failures=[];counts={}
for path in sorted(OUT.glob('*/cycles.csv')):
 if path.parent.name=='selected_quick':continue
 rows=read(path);counts[path.parent.name]=len(rows)
 for row in rows:
  if row.get('status','passed')!='passed':failures.append(dict(table=str(path.relative_to(HERE)),**row));continue
  log=HERE/row['log'];text=log.read_text();r=runner.parse(text)
  assert r['cycles']==int(row['cycles']) and r['instrs']==int(row['instrs']),log
  assert r['bypassed']==int(row['bypasses']),log
  verified.append(dict(log=row['log'],sha256=hashlib.sha256(log.read_bytes()).hexdigest(),cycles=r['cycles'],instrs=r['instrs']))
selected=read(OUT/'selected/cycles.csv');groups=defaultdict(dict);replicas=defaultdict(list)
for r in selected:
 key=tuple(r[k] for k in ('workload','args','warps','buffer_slots'));replicas[(key,r['policy'])].append(r)
 if r['repeat']=='1':groups[key][r['policy']]=r
for key,rows in replicas.items():
 assert len(rows)==2 and [{k:v for k,v in r.items() if k not in ('repeat','log')} for r in rows][0]==[{k:v for k,v in r.items() if k not in ('repeat','log')} for r in rows][1],key
ablation=[]
def reduction(a,b):return 100*(1-int(b['cycles'])/int(a['cycles']))
for key,p in groups.items():
 assert len(p)==8 and len({r['kernel_sha256'] for r in p.values()})==1 and len({r['instrs'] for r in p.values()})==1,key
 row=dict(zip(('workload','args','warps','buffer_slots'),key))
 row.update({name+'_cycles':int(r['cycles']) for name,r in p.items()})
 row.update(frontend_only_reduction_pct=reduction(p['serial_i'],p['stream_serial_i']),
  flag_only_original_frontend_reduction_pct=reduction(p['serial_i'],p['flags_i']),
  flag_only_stream_frontend_reduction_pct=reduction(p['stream_serial_i'],p['stream_flags_i']),
  expanded_ooo_serial_flags_reduction_pct=reduction(p['stream_serial_i'],p['stream_serial_all']),
  expanded_ooo_parallel_flags_reduction_pct=reduction(p['stream_flags_i'],p['stream_flags_all']),
  total_reduction_pct=reduction(p['serial_i'],p['stream_flags_all']),
  flag_peak_writers=int(p['stream_flags_all']['peak_flag_writers']),kernel_sha256=p['serial_i']['kernel_sha256'])
 ablation.append(row)
write('ablation_summary.csv',ablation);write('verified_logs.csv',verified)
checks=read(OUT/'fcsr_validated/checks.csv');assert len(checks)==24 and all(r['status']=='passed' for r in checks)
frontend=json.loads((OUT/'frontend_checks/checks.json').read_text());assert len(frontend)==8 and all(r['status']=='passed' for r in frontend)
rtl=read(OUT/'fcsr_rtl/checks.csv');assert len(rtl)==4 and all(int(r['peak_readers'])==16 and int(r['peak_writers'])==(16 if r['shared']=='1' else 1) for r in rtl)
source=json.loads((OUT/'SOURCE_SNAPSHOT.json').read_text());assert source['clean_patch_application_checked'] and source['applied_sources_match_running_checkout']
for name,digest in source['files'].items():assert hashlib.sha256((HERE/'source_snapshot'/name).read_bytes()).hexdigest()==digest
diagnostics=read(OUT/'fcsr_diagnostics/checks.csv')
observed_failures=[r for r in diagnostics if r['status']!='passed']
assert observed_failures and all(r['policy']=='serial_i' for r in observed_failures)
quick=read(OUT/'selected_quick/cycles.csv');assert len(quick)==32
for row in quick:
 matches=[r for r in selected if all(row[k]==r[k] for k in row if k!='log')]
 assert len(matches)==1,row
 text=(HERE/row['log']).read_text();assert runner.parse(text)['cycles']==int(row['cycles'])
diagnosis=json.loads((OUT/'writer_only_diagnosis/checks.json').read_text());assert len(diagnosis)==8
assert all(r['status']==('passed' if r['reader_tracking'] else 'failed') for r in diagnosis)
audit=dict(performance_tables=counts,performance_logs_reparsed=len(verified),screening_failures_retained=failures,selected_runs=len(selected),selected_groups=len(groups),repeat_pairs_checked=len(replicas),matched_kernel_and_instruction_counts=True,fcsr_integration_runs=len(checks),fcsr_checked_outputs=sum(int(r['outputs']) for r in checks),frontend_integration_runs=len(frontend),local_rtl_checks=sum(int(r['checks']) for r in rtl),local_rtl_configurations=len(rtl),writer_only_diagnostic_failures_retained=len(observed_failures),source_snapshot_checked=True,measurement_scope='SimX performance plus separate local controller cost, not whole-GPU PPA',screening_uses_evolving_source=True)
audit.update(quick_entrypoint_reproduced_runs=len(quick),writer_only_isolation_runs=len(diagnosis),writer_only_isolation_failures=4)
(OUT/'AUDIT.json').write_text(json.dumps(audit,indent=2))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
large=[r for r in ablation if r['workload']=='mixfu' and r['args']=='-n16 -i64' and r['buffer_slots']=='4']
fig,axes=plt.subplots(1,len(large),figsize=(10,3.8),sharey=True)
for ax,row in zip(axes,large):
 names=['serial_i','stream_serial_i','stream_flags_i','stream_flags_all'];base=row['serial_i_cycles'];values=[row[n+'_cycles']/base for n in names]
 ax.bar(range(4),values,color=['#dddddd','#c9dce8','#a5c5d9','#777777']);ax.set_xticks(range(4),['Original\nserial','Frontend\nserial','Frontend\nshared flags','Frontend +\nflags + OoO']);ax.set_title(f"MixFU, {row['warps']} resident warps");ax.set_ylim(0,1.12)
 for i,v in enumerate(values):ax.text(i,v+.02,f'{v:.3f}',ha='center')
axes[0].set_ylabel('Cycles / matched original serial baseline');fig.suptitle('The large gain comes from supply + FCSR concurrency; OoO adds less');fig.tight_layout();fig.savefig(FIG/'mixfu_ablation.png',dpi=180);plt.close(fig)
fig,ax=plt.subplots(figsize=(9,4));small=[r for r in ablation if r['args'] in ('-n8 -i16','-n16') and r['buffer_slots']=='4']
labels=[f"{r['workload']}\nW={r['warps']}" for r in small];x=list(range(len(small)))
ax.bar([a-.17 for a in x],[r['total_reduction_pct'] for r in small],.34,label='Total vs original serial',color='#b6d0e2')
ax.bar([a+.17 for a in x],[r['expanded_ooo_parallel_flags_reduction_pct'] for r in small],.34,label='OoO vs equally optimized in-order',color='#888888');ax.set_xticks(x,labels);ax.set_ylabel('Cycle reduction (%)');ax.axhline(0,color='black',linewidth=.5);ax.legend(frameon=False);fig.tight_layout();fig.savefig(FIG/'total_vs_ooo.png',dpi=180);plt.close(fig)
print(json.dumps(audit,indent=2));print(json.dumps(ablation,indent=2))
