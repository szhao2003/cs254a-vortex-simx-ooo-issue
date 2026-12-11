"""Run the checked-in mixed-lane fixture without rewriting source files."""
import os,subprocess,sys
from pathlib import Path
env=os.environ.copy();env.update(SIMX_FRONTEND_CONSERVATIVE='1',SIMX_FRONTEND_LEGACY_PORTS='0',V4_VALIDATION_KIND='fcsr_mixed')
subprocess.run([sys.executable,str(Path(__file__).resolve().with_name('mixed_flags_runner.py')),'--final'],env=env,check=True)
