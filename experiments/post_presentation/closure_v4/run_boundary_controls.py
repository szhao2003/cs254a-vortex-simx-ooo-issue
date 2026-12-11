"""Run the checked-in FP-boundary attribution fixture without rewriting it."""
import subprocess,sys
from pathlib import Path
subprocess.run([sys.executable,str(Path(__file__).resolve().with_name('boundary_controls_runner.py'))],check=True)
