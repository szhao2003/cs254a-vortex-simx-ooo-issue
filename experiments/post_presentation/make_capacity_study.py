"""Generate an explicitly parameterized window and independent capacity model."""
from pathlib import Path
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
source = (REPO / 'src/rtl/issue_window.sv').read_text()
source = source.replace("parameter bit OOO = 1'b0", "parameter bit OOO = 1'b0,\n    parameter integer CAPACITY = 4,\n    parameter integer SCAN_DEPTH = 2")
source = source.replace('logic [3:0]  entry_ready', 'logic [CAPACITY-1:0] entry_ready')
source = source.replace('logic [1:0]  selected_index', 'logic [$clog2(CAPACITY)-1:0] selected_index')
source = source.replace('entries [0:3]', 'entries [0:CAPACITY-1]')
source = source.replace('logic [3:0] eligible', 'logic [CAPACITY-1:0] eligible')
source = source.replace('i < 4', 'i < CAPACITY')
source = source.replace('eligible[i] &= OOO &&', 'eligible[i] &= OOO && i < SCAN_DEPTH &&')
source = source.replace("selected_index = eligible[0] ? 2'd0 : eligible[1] ? 2'd1 : eligible[2] ? 2'd2 : 2'd3;",
'''selected_index = $clog2(CAPACITY)'(CAPACITY - 1);
        for (int i = CAPACITY - 1; i >= 0; i--)
            if (eligible[i]) selected_index = $clog2(CAPACITY)'(i);''')
source = source.replace('occupancy < 4', "occupancy < 3'(CAPACITY)")
source = source.replace('i < 3', 'i < CAPACITY - 1')
source = source.replace('(i + 1) % 4', '(i + 1) % CAPACITY')
(HERE / 'issue_window_bounded.sv').write_text(source)
model = (REPO / 'tests/rtl/window_reference.py').read_text()
model = model.replace('def selection(queue, ready, ooo):', 'CAPACITY = 4\nSCAN_DEPTH = 2\n\ndef selection(queue, ready, ooo):')
model = model.replace('if not ooo or kind != 0:', 'if not ooo or index >= SCAN_DEPTH or kind != 0:')
model = model.replace('len(queue) < 4', 'len(queue) < CAPACITY')
model = model.replace('before == 4', 'before == CAPACITY')
model = model.replace('range(4)', 'range(CAPACITY)')
model = model.replace('rng.randrange(16)', 'rng.randrange(1 << CAPACITY)')
# Keep lane masks four bits even when five positions can be ready.
model = model.replace('sources, rng.randrange(1 << CAPACITY),', 'sources, rng.randrange(16),')
model = model.replace('ready=15', 'ready=(1 << CAPACITY) - 1')
model = model.replace('ready = 15', 'ready = (1 << CAPACITY) - 1')
model = model.replace("required += ['select_1', 'select_2', 'select_3']", "required += [f'select_{i}' for i in range(1, min(SCAN_DEPTH, CAPACITY))]")
# range(CAPACITY) must not extend the four architectural instruction classes.
model = model.replace('for kind in range(CAPACITY):', 'for kind in range(4):')
model = model.replace("f'kind_{i}' for i in range(CAPACITY)", "f'kind_{i}' for i in range(4)")
model = model.replace("parser.add_argument('--cycles'", "parser.add_argument('--capacity', type=int, choices=(4, 5), default=4)\n    parser.add_argument('--depth', type=int, choices=(1, 2, 3, 4, 5), default=2)\n    parser.add_argument('--cycles'")
model = model.replace('summary = generate(', 'CAPACITY, SCAN_DEPTH = args.capacity, args.depth\n    summary = generate(')
(HERE / 'bounded_reference.py').write_text(model)
print('Generated parameterized RTL and capacity-aware independent reference')

runner = (HERE / 'run_rtl.py').read_text()
runner = runner.replace("RESULT = HERE / 'results/rtl'", "RESULT = HERE / 'results/rtl_capacity'")
runner = runner.replace("source = (REPO / 'src/rtl/issue_window.sv').read_text()", "source = (HERE / 'issue_window_bounded.sv').read_text()")
runner = runner.replace("reference = (REPO / 'tests/rtl/window_reference.py').read_text()", "reference = (HERE / 'bounded_reference.py').read_text()")
runner = runner.replace('for depth in (1, 2, 3, 4):', 'for capacity, depth in ((4, 2), (5, 1), (5, 2), (5, 5)):')
runner = runner.replace("f'scan{depth}'", "f'capacity{capacity}-scan{depth}'")
start = runner.index('    rtl.write_text(')
end = runner.index('    for mode in (0, 1):', start)
runner = runner[:start] + '''    rtl.write_text(source.replace('CAPACITY = 4', f'CAPACITY = {capacity}').replace('SCAN_DEPTH = 2', f'SCAN_DEPTH = {depth}'))
    model = directory / 'reference.py'
    model.write_text(reference)
''' + runner[end:]
runner = runner.replace("'--seed', str(seed), '--cycles', '20000'", "'--seed', str(seed), '--capacity', str(capacity), '--depth', str(depth), '--cycles', '20000'")
runner = runner.replace('dict(depth=depth,', 'dict(capacity=capacity, depth=depth,')
runner = runner.replace("'Four stored entries in every variant. Scan depth includes head. No full GPU area or frequency claim.'", "'Matched capacity within every pair; five entries model four buffered instructions plus staging head. No full GPU claim.'")
(HERE / 'run_capacity_rtl.py').write_text(runner)
