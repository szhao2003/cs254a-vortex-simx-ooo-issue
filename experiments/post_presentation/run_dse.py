"""Fixed, paired SGEMM2 size/warp/core extension; retain every result."""
import csv
import json
from pathlib import Path
import run_simx as experiment

HERE = Path(__file__).resolve().parent
OUT = HERE / 'results/dse'
OUT.mkdir(parents=True, exist_ok=True)
experiment.POLICIES = [('i4', 0, 5, 0), ('legacy5', 1, 5, 0),
                       ('s2', 1, 2, 0), ('fp2', 1, 2, 0)]
rows = []
# Fixed factorial design: no per-workload policy tuning or discarded failures.
for cores in (1, 4):
    for warps in (4, 8, 32):
        for size in (16, 32):
            output = OUT / f'c{cores}-w{warps}-n{size}'
            output.mkdir(exist_ok=True)
            config = f'-DVX_CFG_NUM_CORES={cores} -DVX_CFG_NUM_WARPS={warps} -DVX_CFG_NUM_THREADS=4'
            common = dict(workload='opencl_sgemm2', cores=cores, warps=warps, input=size)
            app = experiment.BUILD / 'tests/opencl/sgemm2'
            for result in experiment.sweep(app, f'-n{size}', config, output, common):
                rows.append(result)
                fields = list(dict.fromkeys(key for row in rows for key in row))
                with (OUT / 'cycles.csv').open('w', newline='') as f:
                    writer = csv.DictWriter(f, fields); writer.writeheader(); writer.writerows(rows)
(OUT / 'complete.json').write_text(json.dumps({'rows': len(rows), 'repeats': 2}, indent=2))
