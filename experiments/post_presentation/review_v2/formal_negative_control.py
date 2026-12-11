"""Confirm the formal checker rejects a cached-column compaction fault."""
from pathlib import Path
import json
import os
import subprocess
HERE=Path(__file__).resolve().parent
original=HERE/'results/equivalence/c5-d5-m1'
out=HERE/'results/formal_negative_control'
out.mkdir(parents=True,exist_ok=True)
for name in ('direct.sv','miter.sv'):(out/name).write_bytes((original/name).read_bytes())
source=(original/'cached.sv').read_text()
old='dependency[(row + 1) % CAPACITY][col + 1]'
assert source.count(old)==1
(out/'cached.sv').write_text(source.replace(old,'dependency[(row + 1) % CAPACITY][col]'))
(out/'check.ys').write_text('read_verilog -formal -sv direct.sv cached.sv miter.sv\nprep -top issue_window -flatten\nmemory_map\nopt\ndffunmap\nchformal -lower\nsat -seq 8 -set-assumes -prove-asserts -verify -timeout 30 -dump_vcd counterexample.vcd\n')
env=os.environ.copy();env['LD_LIBRARY_PATH']='/home/zhao2003/cs254a_project3/rtl_tools/usr/lib/x86_64-linux-gnu:'+env.get('LD_LIBRARY_PATH','')
with (out/'check.log').open('w') as f:
    result=subprocess.run(['/home/zhao2003/tools/yosys/bin/yosys','-Q','-s','check.ys'],cwd=out,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=90)
text=(out/'check.log').read_text()
detected=result.returncode!=0 and 'model found: FAIL!' in text and (out/'counterexample.vcd').exists()
info=dict(fault='cached column compaction',detected=detected,returncode=result.returncode,
          criterion='functional SAT counterexample, not a compilation or setup failure')
(out/'result.json').write_text(json.dumps(info,indent=2)+'\n')
print(info)
if not detected:raise SystemExit('formal negative control did not produce the required counterexample')
