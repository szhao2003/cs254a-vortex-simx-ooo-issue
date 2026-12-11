"""Record concrete elaboration/flow evidence and source-defined payload widths."""
from pathlib import Path
import json
import os
import subprocess
import tempfile
HERE=Path(__file__).resolve().parent;OUT=HERE/'results/broader_cost';OUT.mkdir(parents=True,exist_ok=True)
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_research_20261210')
probe=OUT/'width_probe.sv'
probe.write_text('''module width_probe;
 initial begin
  $display("WIDTH ibuffer=%0d scoreboard=%0d register_ids=%0d special_ids=%0d", $bits(VX_gpu_pkg::ibuffer_t), $bits(VX_gpu_pkg::scoreboard_t), VX_gpu_pkg::NUM_REGS, VX_gpu_pkg::NUM_XREGS);
  $finish;
 end
endmodule
''')
with tempfile.TemporaryDirectory(prefix='cs254a-width-') as temporary:
    cmd=['/home/zhao2003/tools/verilator/bin/verilator','--binary','--top-module','width_probe','-Wno-fatal','-j','4',
         '--Mdir',temporary,'-I'+str(ROOT/'build/hw'),'-I'+str(ROOT/'hw/rtl'),'-I'+str(ROOT/'hw/rtl/libs'),
         '-DVX_CFG_XLEN=32','-DVX_CFG_NUM_WARPS=32','-DVX_CFG_NUM_CORES=4','-DVX_CFG_NUM_THREADS=4','-DNDEBUG',
         str(ROOT/'hw/rtl/VX_gpu_pkg.sv'),str(probe)]
    with (OUT/'elaborate.log').open('w') as f:
        result=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT)
    info={'configuration':'RV32, 4 cores, 32 warps/core, 4 lanes, release UUID width', 'elaboration_returncode':result.returncode}
    if result.returncode==0:
        output=subprocess.check_output([str(Path(temporary)/'Vwidth_probe')],text=True)
        (OUT/'widths.log').write_text(output);info['width_output']=output
env=os.environ.copy();env['LD_LIBRARY_PATH']='/home/zhao2003/cs254a_project3/rtl_tools/usr/lib/x86_64-linux-gnu:'+env.get('LD_LIBRARY_PATH','')
result=subprocess.run(['/home/zhao2003/tools/yosys/bin/yosys','-Q','-p','help read_slang'],text=True,capture_output=True,env=env)
(OUT/'yosys_frontend.log').write_text(result.stdout+result.stderr)
info['read_slang_available']='No such command' not in result.stdout
info['decision']='No integrated GPU area is claimed. Keep actual metadata-window costs, an explicit replication model, and conditional shared-area thresholds. The current broader upstream flow needs a missing SystemVerilog frontend and architectural integration/calibration; source-defined payload widths alone do not establish its area.'
(OUT/'assessment.json').write_text(json.dumps(info,indent=2)+'\n')
print(info)
