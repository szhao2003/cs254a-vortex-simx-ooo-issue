"""Clarify policy comments and collect unchanged upstream reference sources."""
import hashlib,json,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210')
p=ROOT/'sim/simx/core.cpp';s=p.read_text()
old='''  // Only the younger pure integer ALU moves. The older FP instruction keeps
  // its own order, rounding state, flags, lane mask, and sequencer behavior.
  // Typed RAW/WAR/WAW checks still apply to every crossed entry, including
  // integer/FP conversions. No memory or control instruction is added here.'''
new='''  // This helper classifies older entries; candidate classes are checked
  // separately. The historical cross-FP option only admits younger integer
  // ALUs. New load/FP candidates have independent opt-in flags and must pass
  // typed register, FCSR, queued-LSU-order, scoreboard and FU checks.'''
assert s.count(old)==1;p.write_text(s.replace(old,new))
paths=['sim/simx/fpu_unit.cpp','sim/simx/csr_unit.cpp','sim/simx/decode.cpp']
for app in ('mixfu','conv3','softmax','jacobi','pathfinder','sgemm','dotproduct','mstress'):
 paths += [str(p.relative_to(ROOT)) for p in (ROOT/'tests/regression'/app).iterdir() if p.suffix in ('.cpp','.h') or p.name=='Makefile']
hashes={}
for name in paths:
 data=(ROOT/name).read_bytes();assert data==subprocess.check_output(['git','-C',str(ROOT),'show','HEAD:'+name])
 target=HERE/'upstream_reference'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data);hashes[name]=hashlib.sha256(data).hexdigest()
(HERE/'results/UPSTREAM_REFERENCE.json').write_text(json.dumps(dict(all_byte_identical_to_pinned_upstream=True,files=hashes),indent=2))
print('Collected unchanged upstream sources:',len(paths))
