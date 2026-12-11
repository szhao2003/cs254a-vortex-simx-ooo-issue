"""Measure bounded-lookahead RTL at fixed four-entry storage and constraints."""
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
LIB = Path(os.environ.get('LIBERTY', '/home/zhao2003/cs254a_project3/rtl_tools/NangateOpenCellLibrary_typical.lib'))
YOSYS = os.environ.get('YOSYS', '/home/zhao2003/tools/yosys/bin/yosys')
VERILATOR = os.environ.get('VERILATOR', '/home/zhao2003/tools/verilator/bin/verilator')
STA = os.environ.get('STA', '/home/zhao2003/cs254a_project3/rtl_tools/usr/bin/sta')
env = os.environ.copy()
if Path('/home/zhao2003/cs254a_project3/rtl_tools/usr/share/tcltk/tcl8.6').exists():
    env.setdefault('TCL_LIBRARY', '/home/zhao2003/cs254a_project3/rtl_tools/usr/share/tcltk/tcl8.6')
env['LD_LIBRARY_PATH'] = '/home/zhao2003/cs254a_project3/rtl_tools/usr/lib/x86_64-linux-gnu:' + env.get('LD_LIBRARY_PATH', '')
RESULT = HERE / 'results/rtl_capacity'
RESULT.mkdir(parents=True, exist_ok=True)
source = (HERE / 'issue_window_bounded.sv').read_text()
reference = (HERE / 'bounded_reference.py').read_text()
areas = {}
for match in re.finditer(r'cell\s*\(\s*([^\)]+)\s*\)\s*\{(.*?)(?=\n  cell|\Z)', LIB.read_text(), re.S):
    area = re.search(r'\barea\s*:\s*([\d.]+)', match[2])
    if area: areas[match[1].strip().strip('"')] = float(area[1])

def command(args, log, cwd=None):
    with log.open('w') as f:
        status = subprocess.run(args, stdout=f, stderr=subprocess.STDOUT, env=env, cwd=cwd)
    if status.returncode:
        raise RuntimeError(f'failed: {args}; {log}')

costs, checks = [], []
for capacity, depth in ((4, 2), (5, 1), (5, 2), (5, 5)):
    directory = RESULT / f'capacity{capacity}-scan{depth}'
    directory.mkdir(exist_ok=True)
    rtl = directory / 'issue_window.sv'
    rtl.write_text(source.replace('CAPACITY = 4', f'CAPACITY = {capacity}').replace('SCAN_DEPTH = 2', f'SCAN_DEPTH = {depth}'))
    model = directory / 'reference.py'
    model.write_text(reference)
    for mode in (0, 1):
        # Independent cycle comparison for both policies, including full refill,
        # every removal index allowed by the policy, masks, banks, and resets.
        with tempfile.TemporaryDirectory(prefix='cs254a-scan-ref-') as temporary:
            obj = Path(temporary)
            cpp = obj / 'window_reference.cpp'
            cpp.write_bytes((REPO / 'tests/rtl/window_reference.cpp').read_bytes())
            command([VERILATOR, '--cc', '--exe', '--build', '--assert', '-j', '4',
                     '--top-module', 'issue_window', f"-GOOO=1'b{mode}",
                     '--Mdir', str(obj / 'obj'), str(rtl), str(cpp)], directory / f'build-{mode}.log')
            for seed in (11, 29, 47, 83, 101):
                vectors = obj / 'vectors.txt'
                command(['python3', str(model), str(vectors), '--mode', str(mode),
                         '--seed', str(seed), '--capacity', str(capacity), '--depth', str(depth), '--cycles', '20000'], directory / f'generate-{mode}-{seed}.log')
                command([str(obj / 'obj/Vissue_window'), str(vectors)], directory / f'check-{mode}-{seed}.log')
                detail = json.loads(vectors.with_suffix('.json').read_text())
                (directory / f'coverage-{mode}-{seed}.json').write_text(json.dumps(detail, indent=2))
                checks.append(dict(capacity=capacity, depth=depth, mode=mode, seed=seed, cycles=detail['cycles'], passed=1))
        mapped = directory / f'mapped-{mode}.v'
        netlist = directory / f'mapped-{mode}.json'
        script = f'read_verilog -sv "{rtl}"; chparam -set OOO {mode} issue_window; synth -top issue_window -flatten; dfflibmap -liberty "{LIB}"; abc -liberty "{LIB}"; stat -liberty "{LIB}"; write_verilog -noattr "{mapped}"; write_json "{netlist}"'
        command([YOSYS, '-Q', '-p', script], directory / f'yosys-{mode}.log')
        tcl = directory / f'timing-{mode}.tcl'
        report = directory / f'critical-{mode}.rpt'
        tcl.write_text(f'''read_liberty {{{LIB}}}
read_verilog {{{mapped}}}
link_design issue_window
create_clock -name clk -period 2.0 [get_ports clk]
set_input_delay -clock clk 0.1 [get_ports {{reset push_valid push_regs* push_mask* push_kind* entry_ready* accept}}]
set_output_delay -clock clk 0.1 [all_outputs]
set_load 0.005 [all_outputs]
report_checks -path_delay max -digits 4
report_checks -path_delay max -group_count 5 -fields {{capacitance slew input_pin net}} -digits 4 > {{{report}}}
exit
''')
        command([STA, '-exit', tcl.name], directory / f'sta-{mode}.log', directory)
        timing = (directory / f'sta-{mode}.log').read_text()
        if re.search(r'^(Error|Warning):', timing, re.M): raise RuntimeError(timing)
        synthesis = (directory / f'yosys-{mode}.log').read_text()
        area = float(re.findall(r'Chip area for module.*?:\s*([\d.]+)', synthesis)[-1])
        slack = float(re.findall(r'(-?[\d.]+)\s+slack \((?:MET|VIOLATED)\)', timing)[-1])
        counts = {}
        for cell in json.loads(netlist.read_text())['modules']['issue_window']['cells'].values():
            counts[cell['type']] = counts.get(cell['type'], 0) + 1
        missing = set(counts) - set(areas)
        if missing: raise RuntimeError(f'unknown library cells: {missing}')
        cell_area = sum(areas[k] * n for k, n in counts.items())
        if abs(cell_area - area) > .01: raise RuntimeError('cell-area sum mismatch')
        storage = sum(areas[k] * n for k, n in counts.items() if 'DFF' in k)
        costs.append(dict(capacity=capacity, depth=depth, mode=mode, area_um2=area, slack_ns=slack,
                          storage_area_um2=storage, combinational_area_um2=round(area-storage, 6),
                          cells=sum(counts.values()), flops=sum(n for k,n in counts.items() if 'DFF' in k),
                          rtl_sha256=hashlib.sha256(rtl.read_bytes()).hexdigest()))
        (directory / f'cell-counts-{mode}.json').write_text(json.dumps(counts, indent=2))
        print(costs[-1], flush=True)
        for name, rows in [('costs', costs), ('checks', checks)]:
            with (RESULT / f'{name}.csv').open('w', newline='') as f:
                writer = csv.DictWriter(f, list(rows[0])); writer.writeheader(); writer.writerows(rows)
(RESULT / 'provenance.json').write_text(json.dumps({
    'library_sha256': hashlib.sha256(LIB.read_bytes()).hexdigest(), 'clock_ns': 2,
    'io_delay_ns': .1, 'load_pf': .005, 'wire_parasitics': False,
    'initial_rtl_sha256': hashlib.sha256(source.encode()).hexdigest(),
    'notes': 'Matched capacity within every pair; five entries model four buffered instructions plus staging head. No full GPU claim.'
}, indent=2))
