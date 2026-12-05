#!/usr/bin/env python3
"""Extract area/setup estimates and source hashes from a completed RTL run."""
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import sys

output, rtl, library = map(Path, sys.argv[1:])
rows = []
for mode, label in ((0, 'in_order'), (1, 'o4')):
    synthesis = (output / f'yosys-{mode}.log').read_text()
    timing = (output / f'sta-{mode}.log').read_text()
    area = float(re.findall(r"Chip area for module.*?:\s*([\d.]+)", synthesis)[-1])
    slack = float(re.findall(r'(-?[\d.]+)\s+slack \((?:MET|VIOLATED)\)', timing)[-1])
    period = 2.0 - slack
    if not all(map(math.isfinite, (area, slack, period))) or area <= 0 or period <= 0:
        raise RuntimeError('invalid cost result')
    rows.append((label, 4, area, 2.0, slack, round(period, 4), round(1000 / period, 1)))
with (output / 'cost.csv').open('w', newline='') as stream:
    writer = csv.writer(stream)
    writer.writerow(['mode', 'entries', 'mapped_cell_area_um2', 'clock_constraint_ns',
                     'worst_setup_slack_ns', 'estimated_min_period_ns',
                     'estimated_max_frequency_mhz'])
    writer.writerows(rows)
manifest = {
    'rtl_sha256': hashlib.sha256(rtl.read_bytes()).hexdigest(),
    'rtl_lf_sha256': hashlib.sha256(rtl.read_bytes().replace(b'\r\n', b'\n')).hexdigest(),
    'liberty_sha256': hashlib.sha256(library.read_bytes()).hexdigest(),
    'clock_ns': 2.0, 'input_output_delay_ns': 0.1, 'output_load_pf': 0.005,
    'wire_parasitics': False,
    'frequency_note': 'Constraint-derived standalone estimates, not integrated GPU frequencies.',
}
(output / 'provenance.json').write_text(json.dumps(manifest, indent=2) + '\n')
print('PASS: parsed cost.csv and recorded source/library hashes')
