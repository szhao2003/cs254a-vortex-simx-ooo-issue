"""Rerun the declared five-entry Direct/Cached proof in a fresh directory."""
import json,subprocess
from pathlib import Path
from repro_config import output_dir,tool,tool_env
HERE=Path(__file__).resolve().parent
source=HERE.parent/'review_v2/results/equivalence/c5-d5-m1'
out=output_dir('legacy_formal')
for name in ('direct.sv','cached.sv','miter.sv','prove.ys'):
    (out/name).write_bytes((source/name).read_bytes())
with (out/'formal.log').open('w') as f:
    p=subprocess.run([tool('YOSYS','yosys'),'-Q','-s','prove.ys'],cwd=out,env=tool_env(),stdout=f,stderr=subprocess.STDOUT,timeout=120)
assert p.returncode==0 and 'Induction step proven: SUCCESS!' in (out/'formal.log').read_text()
(out/'complete.json').write_text(json.dumps(dict(status='proved_inductively',scope='five-entry full-scan Direct/Cached contract; initial reset and declared valid-state invariants; not frontend/whole GPU'),indent=2))
print('Scoped legacy formal proof passed')
