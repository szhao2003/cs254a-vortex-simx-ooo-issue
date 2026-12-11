"""Matched application and controlled lookahead/scheduling sweeps in Linux."""
import argparse
import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
LINUX = Path(os.environ.get('VORTEX_RESEARCH', '/home/zhao2003/cs254a_project3/vortex_research_20261210'))
BUILD = LINUX / 'build'
POLICIES = [('i4', 0, 5, 0), ('s2', 1, 2, 0), ('s3', 1, 3, 0),
            ('s4', 1, 4, 0), ('legacy5', 1, 5, 0), ('head_first5', 1, 5, 1)]
FP_POLICIES = [('i4', 0, 5, 0), ('legacy5', 1, 5, 0), ('s2', 1, 2, 0),
               ('fp2', 1, 2, 0), ('fp3', 1, 3, 0), ('fp4', 1, 4, 0), ('fp5', 1, 5, 0)]

def run(cmd, cwd, log, env):
    with log.open('w') as f:
        result = subprocess.run(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f'command failed: {cmd}; {log}')
    return log.read_text()

def parse(text):
    if 'PASSED!' not in text:
        raise RuntimeError('missing output correctness confirmation')
    perf = re.findall(r'^PERF: instrs=(\d+), cycles=(\d+),', text, re.M)
    if not perf:
        raise RuntimeError('missing cycle result')
    window = re.findall(r'^WINDOW_STATS .*', text, re.M)
    detail = re.findall(r'^RESEARCH_STATS .*', text, re.M)
    if not window or len(window) != len(detail):
        raise RuntimeError('missing research counters')
    totals = {}
    for line in window + detail:
        for key, value in re.findall(r'(\w+)=(\d+)', line):
            if key in ('depth', 'head_first'):
                continue
            totals[key] = totals.get(key, 0) + int(value)
    return {'instrs': int(perf[-1][0]), 'cycles': int(perf[-1][1]), **totals}

def sweep(app, args, config, output, common, expected=None):
    env = os.environ.copy()
    local = '/home/zhao2003/cs254a_project3/rtl_tools/usr'
    env['LD_LIBRARY_PATH'] = local + '/lib/x86_64-linux-gnu:' + env.get('LD_LIBRARY_PATH', '')
    env['LIBRARY_PATH'] = local + '/lib/x86_64-linux-gnu:' + env.get('LIBRARY_PATH', '')
    env['CPLUS_INCLUDE_PATH'] = local + '/include:' + env.get('CPLUS_INCLUDE_PATH', '')
    env['OCL_ICD_LIB_DIR'] = local + '/lib/x86_64-linux-gnu'
    env.update(CONFIGS=config, MAKEFLAGS='-j4', SIMX_GTO='1', SIMX_OOO_STATS='1',
               SIMX_OOO_REJECT_FIRST_BYPASS='0', VORTEX_DRIVER='simx')
    # Build/run the matched baseline using the upstream driver to honor app defaults.
    for name, enabled, depth, head in POLICIES:
        env.update(SIMX_OOO_WINDOW=str(enabled), SIMX_OOO_SCAN_DEPTH=str(depth),
                   SIMX_OOO_HEAD_FIRST=str(head), SIMX_OOO_CROSS_FP=str(int(name.startswith('fp'))))
        reports = []
        for repeat in (1, 2):
            log = output / f'{name}-{repeat}.log'
            if name == 'i4' and repeat == 1:
                cmd = ['./ci/blackbox.sh', '--driver=simx', f'--app={app}', f'--args={args}']
                cwd = BUILD
            else:
                cmd = ['make', '-C', str(app), 'run-simx', f'OPTS={args}']
                cwd = BUILD
            result = parse(run(cmd, cwd, log, env))
            reports.append(result)
        if reports[0] != reports[1]:
            raise RuntimeError(f'non-repeatable counters: {common} {name}')
        if expected and name in ('i4', 'legacy5'):
            key = 'in_order_cycles' if name == 'i4' else 'o4_cycles'
            if reports[0]['cycles'] != int(expected[key]):
                raise RuntimeError(f'initial result not reproduced: {common} {name} {reports[0]["cycles"]} != {expected[key]}')
        yield dict(common, policy=name, depth=depth, head_first=head, **reports[0])
        print(common, name, reports[0]['cycles'], 'bypasses', reports[0].get('bypassed'), flush=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('kind', choices=['apps', 'matrix'])
    parser.add_argument('--output', type=Path, default=HERE / 'results')
    parser.add_argument('--fp', action='store_true')
    options = parser.parse_args()
    global POLICIES
    if options.fp:
        POLICIES = FP_POLICIES
    options.output.mkdir(parents=True, exist_ok=True)
    rows = []
    def save():
        keys = list(dict.fromkeys(key for row in rows for key in row))
        with (options.output / f'{options.kind}.csv').open('w', newline='') as f:
            writer = csv.DictWriter(f, keys)
            writer.writeheader()
            writer.writerows(rows)
    if options.kind == 'apps':
        initial = list(csv.DictReader((REPO / 'results/gto_app_cycles.csv').open()))
        # Group identical hardware configurations to avoid unnecessary rebuilds.
        initial.sort(key=lambda row: (int(row['warps_per_core']), int(row['cores']), row['workload']))
        for row in initial:
            workload, cores, warps = row['workload'], int(row['cores']), int(row['warps_per_core'])
            if workload == 'memory_probe':
                # The controlled app source is staged from the exact archived kernel below.
                spec = importlib.util.spec_from_file_location('matrix', REPO / 'tests/b0_probe/run_matrix.py')
                mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
                app = mod.stage_app(LINUX)
                (app / 'kernel.cpp').write_text(mod.kernel_source(4, 0))
                args = '-n64 -x4 -y1'
            else:
                folder = 'opencl' if workload.startswith('opencl_') else 'regression'
                name = workload.split('_', 1)[-1] if '_' in workload else workload
                app = BUILD / 'tests' / folder / name
                args = f'-n{row["input"]}'
            config = f'-DVX_CFG_NUM_CORES={cores} -DVX_CFG_NUM_WARPS={warps} -DVX_CFG_NUM_THREADS=4'
            output = options.output / f'{workload}-c{cores}-w{warps}'
            output.mkdir(exist_ok=True)
            common = dict(workload=workload, cores=cores, warps=warps, input=row['input'])
            for result in sweep(app, args, config, output, common, row):
                rows.append(result); save()
    else:
        spec = importlib.util.spec_from_file_location('matrix', REPO / 'tests/b0_probe/run_matrix.py')
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        app = mod.stage_app(LINUX)
        for warps in (1, 2, 4):
            for case, count, position in mod.CASES:
                source = mod.kernel_source(count, position)
                (app / 'kernel.cpp').write_text(source)
                output = options.output / f'w{warps}-{case}'
                output.mkdir(exist_ok=True)
                (output / 'kernel.cpp').write_text(source)
                common = dict(workload=case, warps=warps, cores=1, independent=count, fillers=position)
                config = f'-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS={warps} -DVX_CFG_NUM_THREADS=4'
                for result in sweep(app, '-n4 -x4 -y1', config, output, common):
                    rows.append(result); save()
    (options.output / f'{options.kind}-complete.json').write_text(json.dumps({'rows': len(rows), 'repeats': 2}, indent=2))

if __name__ == '__main__':
    main()
