"""Different active lanes raise different flags in one FP packet/instruction."""
import os,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
source=(HERE/'fcsr_kernel.cpp').read_text().replace('Each lane checks its own architectural FCSR','Active lanes check the warp-level FCSR')
marker='    asm volatile("csrw fcsr, %1'
addition='''    float numerator=(x & 1) ? one : zero;
    asm volatile("csrw fflags, zero\\n\\tfdiv.s %0, %2, %3, rne\\n\\tcsrr %1, fflags"
      : "=&f"(dz), "=&r"(flags) : "f"(numerator), "f"(zero) : "memory");
    errors |= (flags != 0x18) ? 64 : 0; // Shared warp FFLAGS must collect NV|DZ.
'''
assert source.count(marker)==1;source=source.replace(marker,addition+marker)
(HERE/'mixed_flags_kernel.cpp').write_text(source)
runner=(HERE/'check_flags.py').read_text().replace("HERE/'fcsr_kernel.cpp'","HERE/'mixed_flags_kernel.cpp'")
runner=runner.replace('((4,1),(4,4),(32,4))','((4,1),(32,4))')
runner=runner.replace("(('serial_i',0,0),('serial_o',1,0),('overlap_i',0,1),('overlap_o',1,1))", "(('serial_i',0,0),('overlap_i',0,1),('overlap_o',1,1))")
path=HERE/'mixed_flags_runner.py';path.write_text(runner)
env=os.environ.copy();env.update(SIMX_FRONTEND_CONSERVATIVE='1',SIMX_FRONTEND_LEGACY_PORTS='0',V4_VALIDATION_KIND='fcsr_mixed')
subprocess.run(['python3',str(path),'--final'],env=env,check=True)
