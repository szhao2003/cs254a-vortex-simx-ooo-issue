"""Portable paths and fresh-output policy for the published v4 entry points."""
import os
import re
import shutil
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
