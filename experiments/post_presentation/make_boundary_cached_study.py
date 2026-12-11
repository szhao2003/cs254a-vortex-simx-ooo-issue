"""Fold older ordering-boundary checks into the cached blocking relation."""
from pathlib import Path
HERE = Path(__file__).resolve().parent
source = (HERE / 'issue_window_cached.sv').read_text()
old = 'assign incoming_conflict[old] = conflict(entries[old][23:0], push_regs);'
new = '''assign incoming_conflict[old] = conflict(entries[old][23:0], push_regs)
            || !(entries[old][29:28] == ALU || entries[old][29:28] == LOAD);'''
assert source.count(old) == 1
source = source.replace(old, new)
old = '(entries[j][29:28] == ALU || entries[j][29:28] == LOAD)\n                        && !dependency[i][j]'
assert source.count(old) == 1
source = source.replace(old, '!dependency[i][j]')
(HERE / 'issue_window_cached_boundary.sv').write_text(source)
runner = (HERE / 'run_cached_rtl.py').read_text()
runner = runner.replace("'results/rtl_cached'", "'results/rtl_cached_boundary'")
runner = runner.replace("'issue_window_cached.sv'", "'issue_window_cached_boundary.sv'")
(HERE / 'run_boundary_cached_rtl.py').write_text(runner)
