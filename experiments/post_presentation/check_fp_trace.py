"""Check FP crossing, typed WAR protection, lane masks, and exactly-once issue."""
from collections import defaultdict
import json
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
summary = []
event = re.compile(r'^TRACE\s+(\d+): .*?-(pipeline decode|pipeline issue|pipeline commit|window bypass):.*?wid=(\d+), cta_id=(\d+), tmask=([01]+), PC=0x([0-9a-f]+),.*\(#(\d+)\)$', re.M)
for policy in ('baseline', 's2', 'fp2', 'fp5'):
    folder = root / policy
    assembly = (folder / 'kernel.disasm').read_text()
    instructions = {int(pc, 16): body for pc, body in re.findall(r'^([0-9a-f]+):\s+(.*)$', assembly, re.M)}
    pairs = {}
    for pc, body in instructions.items():
        move = re.search(r'\bfmv\.(?:w|s)\.x\s+(\w+),\s*(\w+)', body)
        xor = re.search(r'\bxor\s+(\w+),', instructions.get(pc + 4, ''))
        if move and xor:
            pairs[f'{pc + 4:x}'] = (f'{pc:x}', 'war' if move[2] == xor[1] else 'independent')
    assert sorted(kind for _, kind in pairs.values()) == ['independent', 'war'], pairs
    text = (folder / 'trace.log').read_text()
    assert 'PASSED!' in text
    records, last_fp, linked = defaultdict(dict), {}, {}
    issues = []
    for cycle, stage, warp, cta, mask, pc, uuid in event.findall(text):
        records[uuid][stage] = (int(cycle), mask)
        if stage == 'pipeline issue': issues.append(uuid)
        if stage == 'pipeline decode':
            key = warp, cta
            if pc in {pair[0] for pair in pairs.values()}: last_fp[key] = (pc, uuid)
            if pc in pairs:
                older_pc, kind = pairs[pc]
                assert key in last_fp and last_fp[key][0] == older_pc
                linked[uuid] = (last_fp[key][1], kind)
    assert len(issues) == len(set(issues)), 'duplicate issue'
    crossed = war = independent = 0
    for uuid, (older, kind) in linked.items():
        item, fp = records[uuid], records[older]
        assert item['pipeline decode'][1] == item['pipeline issue'][1] == item['pipeline commit'][1]
        before = item['pipeline issue'][0] < fp['pipeline issue'][0]
        if kind == 'war':
            assert not before, 'integer write passed older FP reader'
            war += 1
        else:
            independent += 1
            crossed += before
    assert war and independent
    if policy.startswith('fp'): assert crossed > 0, 'FP-cross policy did not exercise FP crossing'
    else: assert crossed == 0, 'original policy crossed FP boundary'
    summary.append(dict(policy=policy, war_checks=war, independent_checks=independent,
                        successful_fp_crossings=crossed, unique_issues=len(issues)))
    print(summary[-1])
(root / 'checks.json').write_text(json.dumps(summary, indent=2) + '\n')
