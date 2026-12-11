"""Audit completed runs and produce factual tables/figures for later writing."""
import csv
import hashlib
import json
from pathlib import Path
import re

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = HERE / 'results'
FIG = HERE / 'figures'
FIG.mkdir(exist_ok=True)

def read(path):
    return list(csv.DictReader(path.open()))

def save(path, rows):
    with path.open('w', newline='') as f:
        fields = list(dict.fromkeys(key for row in rows for key in row))
        writer = csv.DictWriter(f, fields); writer.writeheader(); writer.writerows(rows)

def table(rows, fields):
    return '\n'.join(['| ' + ' | '.join(fields) + ' |', '| ' + ' | '.join('---' for _ in fields) + ' |'] +
                     ['| ' + ' | '.join(str(row[key]) for key in fields) + ' |' for row in rows])

apps, matrix, fp, dse = (read(OUT / p) for p in ('apps.csv', 'matrix.csv', 'fp/apps.csv', 'dse/cycles.csv'))
for rows, count, marker in ((apps,72,'apps-complete.json'), (matrix,126,'matrix-complete.json'),
                            (fp,84,'fp/apps-complete.json'), (dse,48,'dse/complete.json')):
    assert len(rows) == count == json.loads((OUT / marker).read_text())['rows']

# Independent raw release-log audit; the runner's self-check is not the only
# evidence that the table corresponds to actual successful executions.
checked = 0
for family, rows in [('apps',apps), ('matrix',matrix), ('fp',fp), ('dse',dse)]:
    instruction_counts = {}
    for row in rows:
        key = row['workload'], row['cores'], row['warps'], row.get('input', '')
        instruction_counts.setdefault(key, row['instrs'])
        assert instruction_counts[key] == row['instrs'], ('instruction-count mismatch', family, key)
        if family in ('apps','fp'):
            directory = OUT / ('fp' if family == 'fp' else '') / f"{row['workload']}-c{row['cores']}-w{row['warps']}"
        elif family == 'matrix':
            directory = OUT / f"w{row['warps']}-{row['workload']}"
        else:
            directory = OUT / 'dse' / f"c{row['cores']}-w{row['warps']}-n{row['input']}"
        for repeat in (1,2):
            log = directory / f"{row['policy']}-{repeat}.log"
            text = log.read_text()
            assert 'PASSED!' in text, log
            counts = re.findall(r'^PERF: instrs=(\d+), cycles=(\d+),', text, re.M)[-1]
            assert counts == (row['instrs'],row['cycles']), log
            checked += 1

initial = {(r['workload'],r['cores']):r for r in read(REPO / 'results/gto_app_cycles.csv')}
for row in apps:
    if row['policy'] in ('i4','legacy5'):
        field = 'in_order_cycles' if row['policy']=='i4' else 'o4_cycles'
        assert row['cycles'] == initial[row['workload'],row['cores']][field]
old_matrix = {(r['case'],r['warps'],r['mode']):r for r in read(REPO / 'results/gto_window_matrix.csv')}
for row in matrix:
    if row['policy'] in ('i4','legacy5'):
        mode = 'b1' if row['policy']=='i4' else 'o4'
        assert row['cycles'] == old_matrix[row['workload'],row['warps'],mode]['cycles']

comparison = []
for base in (row for row in apps if row['policy']=='i4'):
    same = [r for r in apps if (r['workload'],r['cores'])==(base['workload'],base['cores'])]
    f = {r['policy']:r for r in fp if (r['workload'],r['cores'])==(base['workload'],base['cores'])}
    item = dict(workload=base['workload'],cores=base['cores'],warps=base['warps'],input=base['input'],baseline_cycles=int(base['cycles']))
    for row in same + [f['fp2'],f['fp5']]:
        p = row['policy']
        item[p+'_cycles'] = int(row['cycles'])
        item[p+'_reduction_pct'] = round(100*(int(base['cycles'])-int(row['cycles']))/int(base['cycles']),4)
    comparison.append(item)
save(OUT / 'application_comparison.csv', comparison)

occupancy = []
for row in apps:
    if row['policy'] != 'legacy5': continue
    total = sum(int(row[f'occupancy_{i}']) for i in range(1,6))
    blocked = sum(int(row[f'blocked_occupancy_{i}']) for i in range(1,6))
    bypasses = sum(int(row[f'selected_{i}']) for i in range(1,5))
    assert bypasses == int(row['bypassed'])
    occupancy.append(dict(workload=row['workload'],cores=row['cores'],nonempty_warp_cycles=total,
        delivered_at_most_2_pct=round(100*sum(int(row[f'occupancy_{i}']) for i in (1,2))/total,2),
        blocked_at_most_2_pct=round(100*sum(int(row[f'blocked_occupancy_{i}']) for i in (1,2))/blocked,2),
        accepted_bypasses=bypasses,adjacent_bypass_pct=round(100*int(row['selected_1'])/bypasses,2) if bypasses else 0,
        fifth_position_bypasses=int(row['selected_4']),offered_bypasses=int(row['offered']),unaccepted_offers=int(row['lost'])))
save(OUT / 'occupancy_summary.csv', occupancy)

costs = []
checked_cycles = 0
for family in ('rtl','rtl_capacity','rtl_cached','rtl_cached_boundary'):
    rows = read(OUT / family / 'checks.csv')
    assert all(r['passed']=='1' for r in rows)
    checked_cycles += sum(int(r['cycles']) for r in rows)
    for row in read(OUT / family / 'costs.csv'):
        costs.append(dict(family=family, **row))
save(OUT / 'all_rtl_costs.csv', costs)
for family, expected in (('bounded_mutations',11),('cached_mutations',13)):
    rows = read(OUT / family / 'checks.csv')
    assert len(rows)==expected and all(r['passed']=='1' for r in rows)

summary = dict(release_logs_verified=checked, configuration_policy_rows=len(apps)+len(matrix)+len(fp)+len(dse),
               rtl_reference_cycles=checked_cycles, detected_new_mutations=22, mutation_controls=2,
               initial_applications_reproduced=12, initial_controlled_configurations_reproduced=21,
               notes='Independent RTL model checks are not full SimX/RTL equivalence. Two deterministic repetitions are not a statistical performance study.')
(OUT / 'AUDIT.json').write_text(json.dumps(summary,indent=2)+'\n')

plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False})
fig, ax = plt.subplots(figsize=(11,4.5))
x = np.arange(len(comparison)); width=.25
for offset, policy, label, color in ((-1,'legacy5','Initial full scan','#8f9aa6'),(0,'s2','Adjacent-only scan','#83b6d4'),(1,'fp2','Adjacent + FP crossing','#c2d7e4')):
    ax.bar(x+offset*width,[r[policy+'_reduction_pct'] for r in comparison],width,label=label,color=color)
ax.axhline(0,color='black',linewidth=.7)
ax.set_xticks(x,[r['workload'].replace('regression_','native_').replace('opencl_','cl_')+'\n'+r['cores']+' core(s)' for r in comparison],rotation=35,ha='right')
ax.set_ylabel('Cycle reduction vs matched in-order (%)')
ax.legend(frameon=False,ncol=3)
fig.tight_layout(); fig.savefig(FIG/'application_ablation.png',dpi=180); plt.close(fig)

fig, ax = plt.subplots(figsize=(8,4))
labels, storage, logic = [],[],[]
for family,cap,depth,mode,label in (('rtl_capacity','5','1','0','In-order'),('rtl_capacity','5','2','1','Adjacent'),('rtl_capacity','5','5','1','Full, direct checks'),('rtl_cached','5','5','1','Full, cached checks')):
    row = next(r for r in costs if r['family']==family and r.get('capacity')==cap and r['depth']==depth and r['mode']==mode)
    labels.append(label); storage.append(float(row['storage_area_um2'])); logic.append(float(row['combinational_area_um2']))
ax.bar(labels,storage,label='Flip-flops',color='#a8c9df');ax.bar(labels,logic,bottom=storage,label='Combinational cells',color='#778b9b')
ax.set_ylabel('Mapped cell area (um²)');ax.set_title('Five stored metadata entries; same library and constraints')
ax.legend(frameon=False);fig.tight_layout();fig.savefig(FIG/'area_breakdown.png',dpi=180);plt.close(fig)

fields=['workload','cores','baseline_cycles','legacy5_cycles','s2_cycles','fp2_cycles']
text = '''# Checked optimization results

These are experiment notes for a later report, not a rewritten final report. The initial implementation, original CSVs, and submitted PDFs are retained.

## Main findings

- Buffer capacity and scan depth are different. The original SimX scans up to five delivered entries (four configured buffer slots plus the staged head). Both software modes share that capacity. The original standalone RTL has four entries. Call the initial software policy `legacy5`, rather than silently treating its cost as the four-entry module's cost.
- Native workloads frequently expose only one or two delivered entries. OpenCL has more deeper occupancy. Accepted adjacent bypasses are common, but rare deeper selections can still change subsequent execution substantially; do not predict cycle preservation from bypass-position percentages alone.
- Adjacent-only scanning is a low-cost alternative, not a universal performance replacement. It preserves the 4.06% best original controlled-probe reduction and improves single-core SGEMM2 from 18,656 to 18,318 cycles, but loses some four-core OpenCL benefits and regresses some workloads.
- Full-lookahead dependency caching preserves the window's selection contract. Comparisons are performed against the incoming instruction and cached in a triangular matrix. Both dependency-matrix rows and columns compact on removal; simultaneous refill uses the surviving older entries. Extra state is six bits for four entries and ten bits for five entries.
- Four-entry cached O4 area is 1,524.978 um² versus 1,643.348 for the initial module, with slack +0.5037 ns versus +0.4249 ns. Its own matched in-order implementation is 1,048.040 um²; the initial in-order implementation is 1,046.710 um². Keep these baselines explicit.
- For the five-entry extended cost model, direct full scanning costs 2,266.054 um² and fails the 2 ns constraint (slack -0.8408 ns). Cached full scanning costs 1,934.086 um² and passes (+0.4233 ns). Adjacent-only costs 1,433.208 um² (+0.2912 ns); its in-order baseline costs 1,301.006 um² (+0.8153 ns).
- Head-first cross-warp filtering and FP-boundary relaxation do not consistently improve the application suite. Leave them disabled by default. FP crossing leaves the younger class restricted to pure integer ALUs and still protects register hazards, memory order, control, macros, and masks; this is an experimental extension, not a claimed full GPU implementation.
- Folding boundary checks into the cached dependency bits was also tested. It is worse than the register-only cache on area in both capacities, so retain the register-only cache.

## All original applications

'''
text += table(comparison,fields) + '\n\n'
text += '''## How to interpret the measurements

All original baseline/legacy application cycles and all 21 controlled baseline/legacy configurations were reproduced. Every new performance row is repeated twice and requires output correctness and identical counters. The fixed DSE includes one/four cores, 4/8/32 warps, and SGEMM2 sizes 16/32; all points, including regressions, are retained. Any improvement from a changed configuration must be labeled as a configuration study, not attributed to a new scheduling method.

SimX cycles, standalone metadata-window area, and pre-layout timing are separate measurements. The cached RTL is checked against an independent queue/register-set model; it is not integrated into Vortex RTL and does not establish a 5% end-to-end SimX/RTL match. The extended five-entry model aligns entry-count accounting, not every detail of a real GPU staging/scoreboard interface. It excludes full instruction payload storage, scoreboard, cross-warp arbitration, FUs, and memory system. FP decode classification is outside the cost boundary. No whole-core area, power, energy, place-and-route, or physical clock measurement is claimed.

Do not divide a 5% GPU cycle reduction by a 57% local-module area increase and call it GPU efficiency. If a baseline core area A and W replicated windows were known, an explicitly conditional model could use overhead W*(A_O-A_I)/A. Neither A nor complete integration cost has been measured here, so no whole-core efficiency number is supplied.

Occupancy percentages use nonempty per-warp issue observations, not all GPU cycles. Blocked occupancy excludes lock/yield/sequence-start cases that never reach the scan. Candidate rejection counts are scan events, not a disjoint cycle breakdown. Unaccepted bypass offers include arbitration and downstream availability; they are not purely scheduler losses.

## Audit totals

'''
text += '\n'.join(f'- {k}: {v}' for k,v in summary.items()) + '\n'
if (HERE / 'review_v2/RESULTS.md').exists():
    text += '\n<!-- SECOND_REVIEW -->\n\n## Second review completed\n\nSee [review_v2/RESULTS.md](review_v2/RESULTS.md) for the current equivalence proof, complete depth/cost DSE, fixed-width More Warps comparison and packet-aware trace analysis. First-round results above are retained as history.\n'
(HERE / 'RESULTS.md').write_text(text, encoding='utf-8')
print(json.dumps(summary,indent=2))
