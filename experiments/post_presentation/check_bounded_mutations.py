"""Check that the bounded five-position reference campaign detects real faults."""
import csv
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = HERE / 'results/bounded_mutations'
OUT.mkdir(parents=True, exist_ok=True)
source = (HERE / 'issue_window_bounded.sv').read_text().replace('CAPACITY = 4', 'CAPACITY = 5')
changes = {
 'missing_raw': ('&& !reads_reg(entries[i][17:0], entries[j][23:18])', ''),
 'missing_war': ('&& !reads_reg(entries[j][17:0], entries[i][23:18])', ''),
 'missing_waw': ("&& !(entries[i][23:18] != 0 && entries[i][23:18] == entries[j][23:18])", ''),
 'cross_boundary': ('entries[j][29:28] == ALU || entries[j][29:28] == LOAD', "1'b1"),
 'lost_mask': ('{selected_kind, selected_mask, selected_regs} = entries[selected_index];', "{selected_kind, selected_mask, selected_regs} = entries[selected_index]; selected_mask = '0;"),
 'pop_without_accept': ('assign pop = selected_valid && accept;', 'assign pop = selected_valid;'),
 'broken_compaction': ('entries[(i + 1) % CAPACITY]', 'entries[i]'),
 'youngest_first': ('for (int i = CAPACITY - 1; i >= 0; i--)', 'for (int i = 0; i < CAPACITY; i++)'),
 'zero_is_dependency': ('reg_id != 0 && (', "1'b1 && ("),
 'scan_too_far': ('i < SCAN_DEPTH &&', 'i < CAPACITY &&'),
}
rows = []
with tempfile.TemporaryDirectory(prefix='cs254a-bounded-mutations-') as temporary:
    temp = Path(temporary)
    vectors = temp / 'vectors.txt'
    subprocess.run(['python3', str(HERE / 'bounded_reference.py'), str(vectors), '--mode', '1',
                    '--seed', '11', '--capacity', '5', '--depth', '2', '--cycles', '1000'], check=True)
    cpp = temp / 'window_reference.cpp'
    cpp.write_bytes((REPO / 'tests/rtl/window_reference.cpp').read_bytes())
    # Include a passing control; build errors never count as detected faults.
    for name, change in [('control', None), *changes.items()]:
        directory = OUT / name
        directory.mkdir(exist_ok=True)
        rtl = directory / 'issue_window.sv'
        changed = source
        if change:
            old, new = change
            assert source.count(old) == 1, name
            changed = source.replace(old, new)
        rtl.write_text(changed)
        obj = temp / name
        cmd = ['/home/zhao2003/tools/verilator/bin/verilator', '--cc', '--exe', '--build', '--assert',
               '-j', '4', '--top-module', 'issue_window', "-GOOO=1'b1", '--Mdir', str(obj), str(rtl), str(cpp)]
        with (directory / 'build.log').open('w') as f:
            subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, check=True)
        result = subprocess.run([str(obj / 'Vissue_window'), str(vectors)], text=True, capture_output=True)
        text = result.stdout + result.stderr
        (directory / 'check.log').write_text(text)
        mismatch = re.search(r'FAIL cycle=(\d+) signal=(\w+) actual=(\d+) expected=(\d+)', text)
        passed = result.returncode == 0 if name == 'control' else result.returncode != 0 and mismatch is not None
        rows.append(dict(case=name, passed=int(passed), cycle=mismatch[1] if mismatch else '', signal=mismatch[2] if mismatch else ''))
        print(rows[-1], flush=True)
        if not passed: raise RuntimeError(f'failed mutation check: {name}')
with (OUT / 'checks.csv').open('w', newline='') as f:
    writer = csv.DictWriter(f, list(rows[0])); writer.writeheader(); writer.writerows(rows)
