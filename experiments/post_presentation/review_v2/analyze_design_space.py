"""Audit reused/new evidence and join simulated cycles with scoped RTL costs."""
import csv
import json
import math
from pathlib import Path
import re
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

HERE=Path(__file__).resolve().parent;STUDY=HERE.parent;OUT=HERE/'results';FIG=HERE/'figures';FIG.mkdir(exist_ok=True)
def read(path):return list(csv.DictReader(path.open()))
def save(name,rows):
    with (OUT/name).open('w',newline='') as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
old=read(STUDY/'results/apps.csv');dse=read(STUDY/'results/dse/cycles.csv');new=read(OUT/'performance/cycles.csv')
assert len(new)==json.loads((OUT/'performance/complete.json').read_text())['rows']==72
newlogs=0
for row in new:
 for repeat in (1,2):
    path=OUT/'performance'/row['log_directory']/f'{row["policy"]}-{repeat}.log'
    text=path.read_text();assert 'PASSED!' in text
    assert re.findall(r'^PERF: instrs=(\d+), cycles=(\d+),',text,re.M)[-1]==(row['instrs'],row['cycles'])
    if row['workload']=='sort':assert 'number of points: 256' in text
    newlogs+=1

points={}
def add(workload,cores,warps,size,depth,cycles,instrs,source,issue_width=None,fetch_width=None):
    iw=issue_width or (2 if int(warps)==32 else 1)
    fw=fetch_width or iw
    key=(workload,int(cores),int(warps),str(size),iw,fw,int(depth))
    record=dict(workload=workload,cores=int(cores),warps=int(warps),input=str(size),issue_width=iw,fetch_width=fw,depth=int(depth),cycles=int(cycles),instrs=int(instrs),source=source)
    if key in points:
        assert points[key]['cycles']==record['cycles'] and points[key]['instrs']==record['instrs'],key
    else:points[key]=record
for rows,label in ((old,'round1 applications'),(dse,'round1 SGEMM2 factorial')):
 for r in rows:
    depth={'i4':1,'s2':2,'s3':3,'s4':4,'legacy5':5}.get(r['policy'])
    if depth:add(r['workload'],r['cores'],r['warps'],r['input'],depth,r['cycles'],r['instrs'],label)
for r in new:
    depth={'i4':1,'s1':1,'s2':2,'s3':3,'s4':4,'legacy5':5}[r['policy']]
    workload='opencl_sgemm2' if r['family']=='missing_dse' else 'native_'+r['workload']
    size=r['args'] if r['family']=='applications' else re.search(r'-n(\d+)',r['args'])[1]
    if r['workload']=='sort':size='256 total elements'
    add(workload,r['cores'],r['warps'],size,depth,r['cycles'],r['instrs'],'round2 measured')
fixed=read(OUT/'fixed_width_warps/cycles.csv')
assert len(fixed)==json.loads((OUT/'fixed_width_warps/complete.json').read_text())['rows']==20
for r in fixed:
    d={'i4':1,'s2':2,'s3':3,'s4':4,'legacy5':5}[r['policy']]
    for repeat in (1,2):
        path=OUT/'fixed_width_warps'/r['log_directory']/f'{r["policy"]}-{repeat}.log'
        text=path.read_text();assert 'PASSED!' in text
        assert re.findall(r'^PERF: instrs=(\d+), cycles=(\d+),',text,re.M)[-1]==(r['instrs'],r['cycles'])
        newlogs+=1
    add(r['workload'],r['cores'],r['warps'],r['input'],d,r['cycles'],r['instrs'],'round2 fixed-width measured',1,1)
groups={key[:-1] for key in points}
for group in groups:
    assert all((*group,d) in points for d in range(1,6)),group
    assert len({points[(*group,d)]['instrs'] for d in range(1,6)})==1,group
save('software_depths.csv',list(points.values()))

hardware=[]
def costs(path,kind):
    rows=read(path)
    for r in rows:
        if r.get('capacity')!='5':continue
        depth=int(r['depth']);mode=int(r['mode'])
        if mode==1 and depth==1:continue  # Identical head-only control, retained in raw cost CSV.
        if mode==0 and depth!=5:continue
        name=kind+('_inorder' if mode==0 else f'_d{depth}')
        hardware.append(dict(variant=name,kind=kind,depth=1 if mode==0 else depth,capacity=5,
            area_um2=float(r['area_um2']),slack_ns=float(r['slack_ns']),
            meets_2ns=float(r['slack_ns'])>=0,source_csv=path.relative_to(STUDY).as_posix()))
costs(STUDY/'results/rtl_capacity/costs.csv','direct')
costs(OUT/'rtl_direct_missing/costs.csv','direct')
costs(STUDY/'results/rtl_cached/costs.csv','cached')
costs(OUT/'rtl_cached_bounded/costs.csv','cached')
costs(OUT/'rtl_initial_style/costs.csv','initial_style')
# Elaboration has repeated in-order controls. Preserve raw tables but do not
# duplicate identical points in the joined design space.
unique={}
for h in hardware:
    if h['depth']==1 and h['kind']=='cached':continue
    if h['variant'] in unique:assert h['area_um2']==unique[h['variant']]['area_um2']
    unique[h['variant']]=h
hardware=list(unique.values());save('hardware_depths.csv',hardware)
joined=[];thresholds=[]
for group in sorted(groups):
    baseline=points[(*group,1)]['cycles']
    current=[]
    for h in hardware:
        p=points[(*group,h['depth'])]
        item=dict(p,**{k:v for k,v in h.items() if k!='depth'})
        item['cycle_reduction_pct']=100*(baseline-p['cycles'])/baseline
        item['replicated_window_area_per_core_um2']=p['warps']*h['area_um2']
        current.append(item)
        if h['meets_2ns'] and h['depth']>1:
            speedup=baseline/p['cycles'];delta=h['area_um2']-1301.006
            threshold=p['warps']*delta/(speedup-1) if speedup>1 and delta>=0 else None
            thresholds.append(dict(workload=p['workload'],cores=p['cores'],warps=p['warps'],input=p['input'],issue_width=p['issue_width'],fetch_width=p['fetch_width'],variant=h['variant'],
                speedup=speedup,additional_window_area_per_core_um2=p['warps']*delta,
                required_baseline_core_area_um2=threshold,
                assumptions='fixed full-GPU frequency; only measured window delta replicated; other added integration cost zero; baseline core area unknown'))
    for a in current:
        a['pareto_feasible_2ns']=a['meets_2ns'] and not any(b['meets_2ns'] and b['area_um2']<=a['area_um2'] and b['cycles']<=a['cycles']
            and (b['area_um2']<a['area_um2'] or b['cycles']<a['cycles']) for b in current)
    joined+=current
save('joint_design_space.csv',joined);save('conditional_area_thresholds.csv',thresholds)

plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False})
selected=[('opencl_sgemm2',4,32,'16',2,2),('opencl_sgemm3',4,32,'16',2,2),('opencl_sgemm',4,32,'32',2,2),('opencl_sgemm2',4,8,'32',1,1)]
fig,axes=plt.subplots(2,2,figsize=(12,8))
for ax,group in zip(axes.flat,selected):
    data=[r for r in joined if (r['workload'],r['cores'],r['warps'],r['input'],r['issue_width'],r['fetch_width'])==group]
    baseline=points[(*group,1)]['cycles']
    for r in data:
        marker={'direct':'o','cached':'s','initial_style':'D'}[r['kind']]
        color='#4682a8' if r['kind']=='cached' else '#7d8790'
        ax.scatter(r['area_um2'],r['cycles']/baseline,marker=marker,color=color,s=35)
        if not r['meets_2ns']:ax.scatter(r['area_um2'],r['cycles']/baseline,marker='x',color='#a33a3a',s=60)
    clusters=[]
    for r in sorted(data,key=lambda r:(r['cycles'],r['area_um2'])):
        label=('C' if r['kind']=='cached' else 'D' if r['kind']=='direct' else 'Old')+str(r['depth'])
        found=next((c for c in clusters if c['cycles']==r['cycles'] and abs(c['x']-r['area_um2'])<65),None)
        if found:found['labels'].append(label)
        else:clusters.append(dict(cycles=r['cycles'],x=r['area_um2'],labels=[label]))
    for c in clusters:
        label='/'.join(c['labels'])
        if set(c['labels'])=={'Old1','D1'}:label='I1 (both)'
        offset=(-65,10) if c['x']>2150 else (4,-15) if label.startswith('C') else (4,9)
        ax.annotate(label,(c['x'],c['cycles']/baseline),xytext=offset,textcoords='offset points',fontsize=7)
    front=sorted((r for r in data if r['pareto_feasible_2ns']),key=lambda r:r['area_um2'])
    ax.plot([r['area_um2'] for r in front],[r['cycles']/baseline for r in front],'--',color='#4682a8',linewidth=.9)
    ax.axhline(1,color='black',linewidth=.5);ax.set_title(f'{group[0]}: {group[1]} cores, {group[2]} warps, n={group[3]}\nIssue/fetch width {group[4]}/{group[5]}')
    ax.set_xlabel('Standalone 5-entry metadata-window area (um²)');ax.set_ylabel('SimX cycles / matched in-order cycles')
    ax.margins(x=.08,y=.2)
fig.suptitle('Joint software / module-cost analysis; red crosses fail 2 ns; dashed = feasible Pareto frontier',fontsize=11)
fig.text(.5,.012,'D = direct prefix-OR; C = cached; Old = encode/compare; I1 = head-only (both queue-update styles).',ha='center',fontsize=9)
fig.tight_layout(rect=(0,.035,1,.95));fig.savefig(FIG/'pareto_by_workload.png',dpi=180);plt.close(fig)

fig,axes=plt.subplots(2,2,figsize=(11,7))
for ax,(cores,size) in zip(axes.flat,((1,'16'),(1,'32'),(4,'16'),(4,'32'))):
    for d,color in zip(range(1,6),('#333333','#b0c7d7','#8baec6','#5e92b5','#28658e')):
        values=[points[('opencl_sgemm2',cores,w,size,1,1,d)]['cycles'] for w in (4,8,32)]
        ax.plot((4,8,32),values,marker='o',color=color,label=f'depth {d}')
    ax.set_xticks((4,8,32));ax.set_xlabel('Configured warps/core');ax.set_ylabel('SimX cycles')
    ax.set_title(f'SGEMM2, {cores} core(s), n={size}')
axes[0,0].legend(frameon=False,ncol=2,fontsize=8)
fig.suptitle('More warps vs deeper scanning: fixed issue/fetch width 1, input, cores, lanes and GTO',fontsize=11)
fig.tight_layout(rect=(0,0,1,.95));fig.savefig(FIG/'warps_vs_depth.png',dpi=180);plt.close(fig)

equiv=read(OUT/'equivalence/cycle_checks.csv');assert len(equiv)==90 and all(r['passed']=='1' for r in equiv)
formal=json.loads((OUT/'equivalence/formal_result.json').read_text());assert formal['status']=='proved_inductively'
negative=json.loads((OUT/'formal_negative_control/result.json').read_text());assert negative['detected']
gto=json.loads((OUT/'gto_correctness/checks.json').read_text());assert len(gto)==20 and all(r['passed'] for r in gto)
writeback=json.loads((OUT/'gto_correctness/writeback_checks.json').read_text())
assert len(writeback)==20 and all(r['exactly_once_releases'] and r['no_release_before_last_writeback_packet'] for r in writeback)
assert any(r['depth']==5 and r['case']=='deep' and r['max_index']==4 for r in gto)
rtlcycles=0
for folder in ('rtl_direct_missing','rtl_cached_bounded','rtl_initial_style'):
    rows=read(OUT/folder/'checks.csv');assert all(r['passed']=='1' for r in rows);rtlcycles+=sum(int(r['cycles']) for r in rows)
summary=dict(new_release_logs_checked=newlogs,new_performance_rows=len(new)+len(fixed),reused_round1_release_logs=660,
    distinct_complete_software_depth_groups=len(groups),joined_design_points=len(joined),
    pairwise_cycle_checks=sum(int(r['cycles']) for r in equiv),pairwise_configurations=18,
    additional_rtl_reference_cycles=rtlcycles,formal_status=formal['status'],formal_negative_control=negative['detected'],
    gto_directed_runs=len(gto),gto_writeback_audits=len(writeback),gto_deep_index=4,
    note='Counts across model variants are not unique stimuli or exhaustive coverage. Trace analysis is reported separately.')
(OUT/'AUDIT.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
