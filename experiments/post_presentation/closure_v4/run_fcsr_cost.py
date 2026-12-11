"""Remap unchanged, previously verified controller using v4 mapping settings."""
import csv,hashlib,json
from pathlib import Path
from rtl_cost import cost
HERE=Path(__file__).resolve().parent;OLD=HERE.parent/'performance_v3';OUT=HERE/'results/fcsr_rtl';OUT.mkdir(parents=True,exist_ok=True)
source=OLD/'fcsr_tracker.sv';prior=json.loads((OLD/'results/fcsr_rtl/provenance.json').read_text());assert hashlib.sha256(source.read_bytes()).hexdigest()==prior['rtl_sha256']
(HERE/'fcsr_tracker.sv').write_bytes(source.read_bytes());rows=[]
for warps in (1,4):
 for shared in (0,1):
  directory=OUT/f'w{warps}-shared{shared}';directory.mkdir(exist_ok=True);rtl=directory/'fcsr_tracker.sv';rtl.write_bytes(source.read_bytes())
  row=dict(warps=warps,shared=shared,**cost(directory,rtl,'fcsr_tracker',dict(WARPS=warps,SHARED=shared),'reset issue_valid issue_wid* issue_reads* issue_writes* issue_commutative release_*'));rows.append(row);print(row,flush=True)
  with (OUT/'costs.csv').open('w',newline='') as out:w=csv.DictWriter(out,list(row));w.writeheader();w.writerows(rows)
(OUT/'scope.json').write_text(json.dumps(dict(rtl_sha256=prior['rtl_sha256'],functional_validation_reused='../performance_v3/results/fcsr_rtl/checks.csv',mapping='same constrained ABC mapping as v4 frontend/window',excluded='packet-completion bookkeeping, return transport, register scoreboard and FPU'),indent=2))
