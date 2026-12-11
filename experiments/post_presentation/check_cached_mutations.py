"""Mutation checks for the full-lookahead insertion-time dependency cache."""
import csv
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = HERE / 'results/cached_mutations'
OUT.mkdir(parents=True, exist_ok=True)
source = (HERE / 'issue_window_cached.sv').read_text().replace('CAPACITY = 4', 'CAPACITY = 5').replace('SCAN_DEPTH = 4', 'SCAN_DEPTH = 5')
changes = {
 'missing_raw': ('reads_reg(younger[17:0], older[23:18])', "1'b0"),
 'missing_war': ('reads_reg(older[17:0], younger[23:18])', "1'b0"),
 'missing_waw': ("(younger[23:18] != 0 && younger[23:18] == older[23:18])", "1'b0"),
 'cross_boundary': ('entries[j][29:28] == ALU || entries[j][29:28] == LOAD', "1'b1"),
 'lost_mask': ('{selected_kind, selected_mask, selected_regs} = entries[selected_index];', "{selected_kind, selected_mask, selected_regs} = entries[selected_index]; selected_mask = '0;"),
 'pop_without_accept': ('assign pop = selected_valid && accept;', 'assign pop = selected_valid;'),
 'broken_payload_compaction': ('entries[(i + 1) % CAPACITY]', 'entries[i]'),
 'youngest_first': ('for (int i = CAPACITY - 1; i >= 0; i--)', 'for (int i = 0; i < CAPACITY; i++)'),
 'zero_is_dependency': ('reg_id != 0 && (', "1'b1 && ("),
 'broken_cache_row': ('dependency[(row + 1) % CAPACITY][col];', 'dependency[row][col];'),
 'broken_cache_column': ('dependency[(row + 1) % CAPACITY][col + 1]', 'dependency[(row + 1) % CAPACITY][col]'),
 'wrong_refill_forwarding': ('col_shift ? incoming_conflict[col + 1]', 'col_shift ? incoming_conflict[col]'),
}
rows = []
with tempfile.TemporaryDirectory(prefix='cs254a-cached-mutations-') as temporary:
    temp = Path(temporary)
    vectors = temp / 'vectors.txt'
    subprocess.run(['python3', str(HERE / 'bounded_reference.py'), str(vectors), '--mode', '1',
                    '--seed', '11', '--capacity', '5', '--depth', '5', '--cycles', '20000'], check=True)
    cpp = temp / 'window_reference.cpp'
    cpp.write_bytes((REPO / 'tests/rtl/window_reference.cpp').read_bytes())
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
