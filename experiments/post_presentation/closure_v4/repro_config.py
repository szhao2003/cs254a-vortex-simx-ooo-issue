"""Portable paths and fresh-output policy for the published v4 entry points."""
import os
import re
import shutil
import hashlib
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[2]

def vortex_root():
    value = os.environ.get('VORTEX_ROOT')
    if not value:
        raise RuntimeError('Set VORTEX_ROOT to a clean pinned Vortex checkout with the v4 patch applied; see docs/REPRODUCE.md.')
    root = Path(value).expanduser().resolve()
    if not (root / 'build/config.mk').is_file():
        raise RuntimeError(f'Configure Vortex first: {root}/build/config.mk is missing.')
    config = (root/'build/config.mk').read_text()
    if not re.search(r'^VORTEX_HOME\s*\?=\s*'+re.escape(str(root))+r'\s*$',config,re.M):
        raise RuntimeError('Configured VORTEX_HOME differs from VORTEX_ROOT; rerun configure in this checkout.')
    if os.environ.get('VORTEX_HOME') and Path(os.environ['VORTEX_HOME']).resolve()!=root:
        raise RuntimeError('Unset the conflicting VORTEX_HOME environment variable before running.')
    return root

def output_dir(name):
    base = Path(os.environ.get('VORTEX_OUTPUT', str(REPOSITORY/'reproduction-output'))).expanduser().resolve()
    archive = REPOSITORY/'experiments'
    if base == archive or archive in base.parents:
        raise RuntimeError('VORTEX_OUTPUT must be outside the archived study directory.')
    directory = base / name
    if directory.exists() and any(directory.iterdir()):
        raise RuntimeError(f'Refusing to reuse results in {directory}; choose a new VORTEX_OUTPUT directory.')
    directory.mkdir(parents=True, exist_ok=True)
    runners = ('repro_config.py','run_performance.py','boundary_controls_runner.py','run_validation.py',
        'check_flags.py','check_frontend.py','mixed_flags_runner.py','run_smoke.py','run_frontend_rtl.py',
        'run_window_rtl.py','rtl_cost.py','run_fcsr_cost.py','run_legacy_formal.py',
        'check_mixed_flags.py','run_boundary_controls.py')
    inputs = [HERE/p for p in runners]+list(HERE.glob('*.sv'))+list(HERE.glob('*.h'))+list(HERE.glob('*.cpp'))
    inputs += [HERE.parent/p for p in ('run_capacity_rtl.py','run_cached_rtl.py','bounded_reference.py','issue_window_bounded.sv','issue_window_cached.sv')]
    runner = Path(sys.argv[0]).resolve()
    manifest = dict(run_id=str(uuid.uuid4()),started_utc=datetime.now(timezone.utc).isoformat(),
        output_directory=str(directory),runner=str(runner),runner_sha256=hashlib.sha256(runner.read_bytes()).hexdigest() if runner.is_file() else None,
        source_sha256={str(p.relative_to(REPOSITORY)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs})
    (directory/'RUN.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return directory

def log_path(path):
    return str(path.resolve())

def tool(name, default):
    value = os.environ.get(name, default)
    found = shutil.which(value)
    if not found:
        raise RuntimeError(f'{name} executable not found: {value}. See docs/REPRODUCE.md.')
    return found

def liberty():
    value = os.environ.get('LIBERTY')
    if not value or not Path(value).is_file():
        raise RuntimeError('Set LIBERTY to NangateOpenCellLibrary_typical.lib; see docs/REPRODUCE.md.')
    return Path(value).expanduser().resolve()

def tool_env():
    env = os.environ.copy()
    prefix = env.get('RTL_RUNTIME_PREFIX')
    if prefix:
        root = Path(prefix).expanduser().resolve()
        env['LD_LIBRARY_PATH'] = str(root/'lib/x86_64-linux-gnu') + ':' + env.get('LD_LIBRARY_PATH','')
        tcl = root/'share/tcltk/tcl8.6'
        if tcl.is_dir(): env.setdefault('TCL_LIBRARY',str(tcl))
    return env
