#!/usr/bin/env python3
"""Verify that the reference checker rejects deliberately broken RTL variants."""
import argparse
import csv
import os
from pathlib import Path
import re
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[2]
    source = (root / 'src/rtl/issue_window.sv').read_text()
    mutations = {
        'missing_raw': ('&& !reads_reg(entries[i][17:0], entries[j][23:18])', ''),
        'missing_war': ('&& !reads_reg(entries[j][17:0], entries[i][23:18])', ''),
        'missing_waw': ("&& !(entries[i][23:18] != 0 && entries[i][23:18] == entries[j][23:18])", ''),
        'cross_boundary': ('entries[j][29:28] == ALU || entries[j][29:28] == LOAD', "1'b1"),
        'lost_mask': ('{selected_kind, selected_mask, selected_regs} = entries[selected_index];',
                      "{selected_kind, selected_mask, selected_regs} = entries[selected_index]; selected_mask = '0;"),
        'pop_without_accept': ('assign pop = selected_valid && accept;', 'assign pop = selected_valid;'),
        'broken_compaction': ('entries[(i + 1) % 4]', 'entries[i]'),
        'youngest_first': ("eligible[0] ? 2'd0 : eligible[1] ? 2'd1 : eligible[2] ? 2'd2 : 2'd3",
                           "eligible[3] ? 2'd3 : eligible[2] ? 2'd2 : eligible[1] ? 2'd1 : 2'd0"),
        'zero_is_dependency': ('reg_id != 0 && (', "1'b1 && ("),
    }
    rows = []
    failed = False
    for name, (old, new) in mutations.items():
        if source.count(old) != 1:
            raise RuntimeError(f'{name}: mutation location is not unique')
        folder = output / name
        folder.mkdir(exist_ok=True)
        rtl = folder / 'issue_window.sv'
        rtl.write_text(source.replace(old, new))
        env = dict(os.environ, RTL_MODES='1', RTL_SEEDS='11', RTL_CYCLES='1000')
        run = subprocess.run(['bash', str(root / 'scripts/run_rtl_reference.sh'),
                              str(folder), str(rtl)], env=env, text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        (folder / 'run.log').write_text(run.stdout)
        match = re.search(r'FAIL cycle=(\d+) signal=(\w+) actual=(\d+) expected=(\d+)', run.stdout)
        detected = run.returncode != 0 and match is not None
        rows.append([name, int(detected), run.returncode, *(match.groups() if match else ('',) * 4)])
        print(f"{'PASS' if detected else 'FAIL'}: checker {'rejected' if detected else 'did not reject'} {name}", flush=True)
        failed |= not detected
    with (output / 'mutation_results.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['mutation', 'detected', 'exit_code', 'cycle', 'signal', 'actual', 'expected'])
        writer.writerows(rows)
    if failed:
        raise SystemExit('Mutation check failed; build errors do not count as detections')


if __name__ == '__main__':
    main()
