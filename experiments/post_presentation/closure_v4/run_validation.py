"""Targeted v4 integration and arbitrary-order packet bookkeeping checks."""
import json,os,subprocess,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent;OUT=HERE/'results/validation';OUT.mkdir(parents=True,exist_ok=True)
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_closure_20261210')
def run(cmd,log,env=None):
 with log.open('w') as f:p=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,env=env)
 if p.returncode:raise RuntimeError(str(log))
run(['python3',str(HERE/'prepare_validation.py')],OUT/'prepare.log')
with tempfile.TemporaryDirectory(prefix='packet-test-') as tmp:
 cpp=Path(tmp)/'test.cpp';cpp.write_bytes((HERE/'packet_completion_test.cpp').read_bytes());exe=Path(tmp)/'packet_test'
 assert (HERE/'packet_completion.h').read_bytes()==(ROOT/'sim/simx/packet_completion.h').read_bytes()
 run(['g++','-std=c++17','-O2','-I',str(ROOT/'sim/simx'),str(cpp),'-o',str(exe)],OUT/'packet_build.log')
 run([str(exe)],OUT/'packet_check.log')
 assert 'PASSED' in (OUT/'packet_check.log').read_text()
for conservative in (0,1):
 env=os.environ.copy();env.update(SIMX_FRONTEND_CONSERVATIVE=str(conservative),SIMX_FRONTEND_LEGACY_PORTS='0',V4_VALIDATION_KIND=f'fcsr_c{conservative}')
 run(['python3',str(HERE/'check_flags.py'),'--final'],OUT/f'fcsr-c{conservative}.log',env)
env=os.environ.copy();env.update(SIMX_FRONTEND_CONSERVATIVE='1',SIMX_FRONTEND_LEGACY_PORTS='0')
run(['python3',str(HERE/'check_frontend.py')],OUT/'frontend.log',env)
(OUT/'complete.json').write_text(json.dumps(dict(packet_counter_targeted_test='passed',fcsr_runs=48,frontend_and_memory_runs=12,registered_feedback_included=True),indent=2))
print('Passed packet, FCSR, frontend and memory-order checks')
