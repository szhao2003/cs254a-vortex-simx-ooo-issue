"""Retry only the proof, without rerunning completed cycle comparisons."""
from pathlib import Path
import json
import os
import subprocess
HERE=Path(__file__).resolve().parent
directory=HERE/'results/equivalence/c5-d5-m1'
env=os.environ.copy()
env['LD_LIBRARY_PATH']='/home/zhao2003/cs254a_project3/rtl_tools/usr/lib/x86_64-linux-gnu:'+env.get('LD_LIBRARY_PATH','')
result_path=directory.parent/'formal_result.json'
script=directory/'prove.ys'
text=script.read_text()
if 'chformal -lower' not in text:
    script.write_text(text.replace('sat -seq', 'chformal -lower\nsat -seq'))
text=script.read_text()
if 'dffunmap' not in text: script.write_text(text.replace('chformal -lower','dffunmap\nchformal -lower'))
wrapper=directory/'miter.sv'
text=wrapper.read_text()
text=text.replace(' always @(posedge clk) begin\n   past_valid<=1;\n`ifdef FORMAL\n   if(!past_valid) assume(reset);\n`endif\n end',
                  ' always @(posedge clk) past_valid<=1;\n`ifdef FORMAL\n always @* if(!past_valid) assume(reset);\n`endif')
wrapper.write_text(text)
info=json.loads(result_path.read_text())
log=directory/'formal.log'
if log.exists(): (directory/'formal_previous_attempt.log').write_bytes(log.read_bytes())
try:
    with log.open('w') as f:
        result=subprocess.run(['/home/zhao2003/tools/yosys/bin/yosys','-Q','-s','prove.ys'],cwd=directory,
                              env=env,stdout=f,stderr=subprocess.STDOUT,timeout=120)
    text=log.read_text()
    info['status']='proved_inductively' if result.returncode==0 and 'Induction step proven: SUCCESS!' in text else 'not_proven'
    info['returncode']=result.returncode
    info.pop('reason',None)
except subprocess.TimeoutExpired:
    info.update(status='not_proven',reason='120 second proof timeout')
result_path.write_text(json.dumps(info,indent=2)+'\n')
print(info)
