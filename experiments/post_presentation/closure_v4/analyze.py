"""Audit final logs and compute explicitly conditional component-area budgets."""
import csv,hashlib,json,re,sys
from collections import defaultdict
from pathlib import Path
HERE=Path(__file__).resolve().parent;OUT=HERE/'results';FIG=HERE/'figures';FIG.mkdir(exist_ok=True);sys.path.insert(0,str(HERE.parent));import run_simx as runner
def read(p):return list(csv.DictReader(p.open()))
def write(name,rows):
 with (OUT/name).open('w',newline='') as f:w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
rows=read(OUT/'performance/cycles.csv')+read(OUT/'boundary_controls/cycles.csv');assert len(rows)==144
groups=defaultdict(list);identities=defaultdict(set)
for r in rows:
 text=(HERE/r['log']).read_text();p=runner.parse(text);assert p['cycles']==int(r['cycles']) and p['instrs']==int(r['instrs']) and p['bypassed']==int(r['bypasses'])
 assert r['legacy_ports']=='1' or (int(r['max_slice_transfers'])<=1 and int(r['dual_cycles'])==0 and int(r['fill_forward'])==0)
 groups[(r['scenario'],r['workload'],r['warps'],r['slots'],r['link_latency'],r['policy'])].append(r)
 identities[(r['scenario'],r['workload'],r['warps'],r['slots'],r['link_latency'])].add((r['kernel_sha256'],r['instrs']))
assert all(len(s)==1 for s in identities.values())
for key,pair in groups.items():
 assert len(pair)==2 and [{k:v for k,v in r.items() if k not in ('repeat','log')} for r in pair][0]==[{k:v for k,v in r.items() if k not in ('repeat','log')} for r in pair][1],key
unique=[p[0] for p in groups.values()];by={}
for r in unique:by[(r['scenario'],r['workload'],r['warps'],r['policy'])]=r
def cycles(workload,warps,policy,scenario='main'):return int(by[(scenario,workload,str(warps),policy)]['cycles'])
summary=[]
for workload in ('mixfu','conv3'):
 for warps in (1,4):
  base=cycles(workload,warps,'original-c0-f0-i')
  for conservative in (0,1):
   a=cycles(workload,warps,f'combined-c{conservative}-f1-i');b=cycles(workload,warps,f'combined-c{conservative}-f1-all')
   summary.append(dict(workload=workload,warps=warps,registered_feedback=conservative,baseline_cycles=base,optimized_inorder_cycles=a,expanded_cycles=b,total_inorder_reduction_pct=100*(1-a/base),total_expanded_reduction_pct=100*(1-b/base),ooo_marginal_reduction_pct=100*(1-b/a)))
write('headline_summary.csv',summary)
attribution=[]
for workload in ('mixfu','conv3'):
 for c in (0,1):
  base=cycles(workload,1,f'combined-c{c}-f1-i')
  for policy in ('i','int','boundary','load','load_boundary','fp','all'):
   scenario='boundary_control' if policy in ('boundary','load_boundary') else 'main'
   value=cycles(workload,1,f'combined-c{c}-f1-{policy}',scenario)
   attribution.append(dict(workload=workload,registered_feedback=c,issue_policy=policy,cycles=value,marginal_reduction_pct=100*(1-value/base)))
write('issue_attribution.csv',attribution)
frontend=read(OUT/'frontend_rtl/costs.csv');windows=read(OUT/'window_rtl/costs.csv');fcsr=read(OUT/'fcsr_rtl/costs.csv');assert len(frontend)==12 and len(windows)==6 and len(fcsr)==4
for table,kind in ((frontend,'frontend'),(windows,'window'),(fcsr,'fcsr')):
 for r in table:
  if kind=='frontend':directory=OUT/'frontend_rtl'/f"w{r['warps']}-{r['design']}";measured=directory/'frontend_slice.sv';canonical=HERE/'frontend_slice.sv'
  elif kind=='window':directory=OUT/'window_rtl'/f"c{r['capacity']}-{r['design']}";measured=directory/'issue_window.sv';canonical=HERE/'issue_window_expanded.sv'
  else:directory=OUT/'fcsr_rtl'/f"w{r['warps']}-shared{r['shared']}";measured=directory/'fcsr_tracker.sv';canonical=HERE/'fcsr_tracker.sv'
  assert measured.read_bytes()==canonical.read_bytes(),directory
  assert not re.search(r'^(Error|Warning):',(directory/'sta.log').read_text(),re.M),directory
for table in (frontend,windows,fcsr):
 for r in table:assert abs(float(r['cell_area_sum_um2'])-float(r['area_um2']))<.01
fe={(int(r['warps']),r['design']):r for r in frontend};wi={(int(r['capacity']),r['design']):r for r in windows};fc={(int(r['warps']),int(r['shared'])):r for r in fcsr}
model=[]
for workload,capacity in (('mixfu',5),('conv3',9)):
 for warps in (1,4):
  basecycles=cycles(workload,warps,'original-c0-f0-i')
  for conservative in (0,1):
   design='combined_registered' if conservative else 'combined_fast';df=float(fe[(warps,design)]['area_um2'])-float(fe[(warps,'baseline')]['area_um2'])
   for shared,issue in ((1,'i'),(1,'all')):
    optimized=cycles(workload,warps,f'combined-c{conservative}-f{shared}-{issue}');speedup=basecycles/optimized
    dw=warps*(float(wi[(capacity,'expanded')]['area_um2'])-float(wi[(capacity,'inorder')]['area_um2'])) if issue=='all' else 0
    dc=float(fc[(warps,1)]['area_um2'])-float(fc[(warps,0)]['area_um2']) if shared else 0
    delta=df+dw+dc
    for unknown in (0,1000,5000):
     model.append(dict(workload=workload,warps=warps,capacity=capacity,feedback=design,issue=issue,speedup=speedup,delta_frontend_um2=df,delta_window_um2=dw,delta_fcsr_um2=dc,known_component_increment_um2=delta,assumed_unmeasured_increment_um2=unknown,conditional_baseline_core_threshold_um2=(delta+unknown)/(speedup-1),is_measured_core_area=False,scope='separate component-budget model; no integration sharing; replicated per-warp metadata windows; unknown increment is illustrative'))
write('conditional_area_budget.csv',model)
fcases=[]
for name in ('fcsr_c0','fcsr_c1','fcsr_mixed'):
 data=read(OUT/name/'checks.csv');assert all(r['status']=='passed' for r in data);fcases+=data
assert len(fcases)==60
frontchecks=json.loads((OUT/'frontend_checks/checks.json').read_text());assert len(frontchecks)==12 and all(r['status']=='passed' for r in frontchecks)
rtlfront=read(OUT/'frontend_rtl/checks.csv');rtlwindow=read(OUT/'window_rtl/checks.csv');assert len(rtlfront)==12 and len(rtlwindow)==6
source=json.loads((OUT/'SOURCE_SNAPSHOT.json').read_text());assert source['clean_apply_and_source_identity']
for name,digest in source['files'].items():assert hashlib.sha256((HERE/'source_snapshot'/name).read_bytes()).hexdigest()==digest
packet=(OUT/'validation/packet_check.log').read_text();assert 'PASSED' in packet
audit=dict(performance_runs=len(rows),identical_repeat_pairs=len(groups),matched_kernel_and_instruction_counts=True,strict_port_violations=0,frontend_rtl_configurations=12,frontend_reference_cycles=sum(int(r['checks']) for r in rtlfront),window_rtl_configurations=6,window_reference_cycles=sum(int(r['checks']) for r in rtlwindow),all_buffered_frontend_slacks_positive=all(float(r['slack_ns'])>0 for r in frontend),all_expanded_window_slacks_positive=all(float(r['slack_ns'])>0 for r in windows),fcsr_integration_runs=len(fcases),fcsr_outputs_checked=sum(int(r['outputs']) for r in fcases),frontend_memory_integration_runs=len(frontchecks),arbitrary_packet_order_helper_check=True,source_reconstruction_checked=True,area_model='conditional separate-component budget only; no whole-core PPA',prior_v3_preserved=True)
audit.update(primary_performance_runs=128,boundary_attribution_runs=16)
(OUT/'AUDIT.json').write_text(json.dumps(audit,indent=2))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,2,figsize=(10,4))
for ax,workload in zip(axes,('mixfu','conv3')):
 base=cycles(workload,1,'original-c0-f0-i');names=['original-c0-f0-i','line-c0-f0-i','early-c1-f0-i','combined-c1-f0-i','combined-c1-f1-i','combined-c1-f1-all'];values=[cycles(workload,1,n)/base for n in names]
 ax.bar(range(6),values,color=['#dddddd','#d3e3ee','#d3e3ee','#b7d0e2','#95b8d1','#888888']);ax.set_xticks(range(6),['Original','Line','Early\nregistered','Combined\nserial','Combined\nshared','Combined\nshared+OoO'],rotation=30,ha='right');ax.set_title(f'{workload}, 1 warp');ax.set_ylim(0,1.12)
 for i,v in enumerate(values):ax.text(i,v+.02,f'{v:.3f}',ha='center',fontsize=9)
axes[0].set_ylabel('Cycles / original-frontend serial baseline');fig.suptitle('Final conservative feedback: attribution and interaction');fig.tight_layout();fig.savefig(FIG/'conservative_ablation.png',dpi=180);plt.close(fig)
fig,ax=plt.subplots(figsize=(8,4));selected=[r for r in frontend if r['warps']=='1'];x=list(range(len(selected)))
ax.bar(x,[float(r['sequential_area_um2']) for r in selected],label='Sequential',color='#b7d0e2');ax.bar(x,[float(r['combinational_area_um2']) for r in selected],bottom=[float(r['sequential_area_um2']) for r in selected],label='Combinational',color='#888888');ax.set_xticks(x,[r['design'].replace('_','\n') for r in selected]);ax.set_ylabel('Local frontend area (µm²)');ax.legend(frameon=False);fig.tight_layout();fig.savefig(FIG/'frontend_cost.png',dpi=180);plt.close(fig)
print(json.dumps(audit,indent=2));print(json.dumps(summary,indent=2))
