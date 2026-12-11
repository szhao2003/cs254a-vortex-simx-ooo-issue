"""Reuse the checked cost/reference flow for only missing five-entry points."""
from pathlib import Path
HERE=Path(__file__).resolve().parent
STUDY=HERE.parent
template=(STUDY/'run_capacity_rtl.py').read_text()
template=template.replace('HERE = Path(__file__).resolve().parent', 'HERE = Path(__file__).resolve().parents[1]')
jobs=[('rtl_direct_missing', 'issue_window_bounded.sv', 'SCAN_DEPTH = 2', ((5,3),(5,4))),
      ('rtl_cached_bounded', 'issue_window_cached.sv', 'SCAN_DEPTH = 4', ((5,1),(5,2),(5,3),(5,4)))]
for label,source,default,points in jobs:
    code=template.replace("RESULT = HERE / 'results/rtl_capacity'", f"RESULT = HERE / 'review_v2/results/{label}'")
    code=code.replace("'issue_window_bounded.sv'",repr(source))
    code=code.replace('((4, 2), (5, 1), (5, 2), (5, 5))',repr(points))
    code=code.replace(".replace('SCAN_DEPTH = 2', f'SCAN_DEPTH = {depth}')",f".replace({default!r}, f'SCAN_DEPTH = {{depth}}')")
    exec(compile(code,str(__file__),'exec'),{'__file__':str(__file__),'__name__':'__main__'})
