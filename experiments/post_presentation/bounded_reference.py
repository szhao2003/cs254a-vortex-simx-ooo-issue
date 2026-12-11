#!/usr/bin/env python3
"""Generate cycle-level expectations from a list-based window model."""
import argparse
import json
import random
from collections import Counter
from pathlib import Path


def entry(dst, sources=(0, 0, 0), mask=15, kind=0):
    return (dst, tuple(sources), mask, kind)


CAPACITY = 4
SCAN_DEPTH = 2

def selection(queue, ready, ooo):
    for index, (dst, sources, mask, kind) in enumerate(queue):
        if not ready & (1 << index):
            continue
        if index == 0:
            return index
        if not ooo or index >= SCAN_DEPTH or kind != 0:
            continue
        reads = set(sources) - {0}
        writes = {dst} - {0}
        older_reads = {reg for item in queue[:index] for reg in item[1]} - {0}
        older_writes = {item[0] for item in queue[:index]} - {0}
        if any(item[3] not in (0, 1) for item in queue[:index]):
            continue
        if reads & older_writes or writes & older_reads or writes & older_writes:
            continue
        return index
    return None


def packed(item):
    dst, sources, _, _ = item
    return (dst << 18) | sum(value << (6 * i) for i, value in enumerate(sources))


def generate(output, ooo, seed, cycles):
    rng = random.Random(seed)
    queue = []
    counts = Counter()
    rows = []

    def cycle(item=entry(0), push=False, accept=False, ready=0, reset=False):
        nonlocal queue
        index = selection(queue, ready, ooo)
        valid = index is not None
        pop = valid and accept
        can_push = len(queue) < CAPACITY or pop
        selected = queue[index] if valid else entry(0, mask=0)
        before = len(queue)
        if reset:
            counts['reset_nonempty' if queue else 'reset_empty'] += 1
            queue = []
        else:
            if valid:
                counts[f'select_{index}'] += 1
                counts[f'mask_{selected[2]}'] += 1
                counts[f'kind_{selected[3]}'] += 1
            if valid and not accept:
                counts['backpressure'] += 1
            if push and not can_push:
                counts['full_reject'] += 1
            if pop:
                del queue[index]
                counts['pop'] += 1
            if push and can_push:
                queue.append(item)
                counts['push'] += 1
            if pop and push and can_push:
                counts['simultaneous'] += 1
                if before == CAPACITY:
                    counts['full_refill'] += 1
        # Inputs; combinational expectations before the edge; next occupancy.
        rows.append((int(reset), int(push), int(accept), packed(item), item[2],
                     item[3], ready, int(can_push), int(valid), index or 0,
                     packed(selected), selected[2], selected[3], before, len(queue)))

    def fill(items):
        cycle(reset=True)
        for item in items:
            cycle(item, push=True)

    # RAW and WAR on every source slot, including the typed-register bank bit.
    for source in range(3):
        for reg in (1, 31, 32, 63):
            srcs = [0, 0, 0]
            srcs[source] = reg
            fill([entry(reg, kind=1), entry(2 if reg != 2 else 3, srcs)])
            cycle(ready=2, accept=True)
            counts[f'raw_src{source}'] += 1
            fill([entry(3, srcs), entry(reg)])
            cycle(ready=2, accept=True)
            counts[f'war_src{source}'] += 1
    fill([entry(7), entry(7)])
    cycle(ready=2, accept=True)
    counts['waw_case'] += 1
    for boundary in (2, 3):
        fill([entry(0, kind=boundary), entry(8)])
        cycle(ready=2, accept=True)
        counts[f'boundary_{boundary}'] += 1
    # Equal low register indices in different banks must not alias.
    fill([entry(1, kind=1), entry(2, (33, 0, 0))])
    cycle(ready=2, accept=True)
    counts['register_banks'] += 1
    fill([entry(0), entry(0, (0, 0, 0))])
    cycle(ready=2, accept=True)
    counts['zero_register'] += 1
    for mask in range(16):
        for kind in range(4):
            fill([entry(5, mask=mask, kind=kind)])
            cycle(ready=1, accept=True)
    for selected in range(CAPACITY):
        fill([entry(8 + i, mask=i + 1) for i in range(CAPACITY)])
        cycle(ready=1 << selected, accept=False, push=True)
        cycle(entry(20, mask=10), ready=1 << selected, accept=True, push=True)
        # Drain checks compaction and the appended tail, including index 3.
        for _ in range(CAPACITY):
            cycle(ready=(1 << CAPACITY) - 1, accept=True)
    # Head wins when every entry is ready; reset wins over push and pop.
    fill([entry(8 + i) for i in range(CAPACITY)])
    cycle(ready=(1 << CAPACITY) - 1, accept=True)
    cycle(entry(9), push=True, accept=True, ready=(1 << CAPACITY) - 1, reset=True)

    for n in range(cycles):
        # Periodic fill and drain phases ensure pressure at both boundaries.
        phase = n % 192
        push = phase < 64 or (phase >= 128 and rng.random() < .65)
        accept = phase >= 64 and rng.random() < .75
        ready = rng.randrange(1 << CAPACITY)
        if 64 <= phase < 128:
            ready = (1 << CAPACITY) - 1
        dst = rng.randrange(8) if rng.random() < .8 else rng.randrange(64)
        sources = tuple(rng.randrange(8) if rng.random() < .8 else rng.randrange(64)
                        for _ in range(3))
        cycle(entry(dst, sources, rng.randrange(16), rng.choices((0, 1, 2, 3), (7, 2, 1, 1))[0]),
              push, accept, ready, reset=rng.random() < .005)
    for _ in range(CAPACITY):
        cycle(ready=(1 << CAPACITY) - 1, accept=True)
    required = ['reset_nonempty', 'backpressure', 'full_reject', 'full_refill',
                'simultaneous', 'select_0', 'register_banks', 'zero_register',
                'waw_case', 'boundary_2', 'boundary_3']
    required += [f'{hazard}_src{i}' for hazard in ('raw', 'war') for i in range(3)]
    required += [f'mask_{i}' for i in range(16)]
    required += [f'kind_{i}' for i in range(4)]
    if ooo:
        required += [f'select_{i}' for i in range(1, min(SCAN_DEPTH, CAPACITY))]
    missing = [name for name in required if not counts[name]]
    if missing:
        raise RuntimeError(f'missing coverage: {missing}')
    output.write_text(''.join(' '.join(map(str, row)) + '\n' for row in rows))
    return dict(mode=int(ooo), seed=seed, cycles=len(rows), coverage=dict(sorted(counts.items())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--mode', type=int, choices=(0, 1), required=True)
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--capacity', type=int, choices=(4, 5), default=4)
    parser.add_argument('--depth', type=int, choices=(1, 2, 3, 4, 5), default=2)
    parser.add_argument('--cycles', type=int, default=20000)
    args = parser.parse_args()
    CAPACITY, SCAN_DEPTH = args.capacity, args.depth
    summary = generate(args.output, bool(args.mode), args.seed, args.cycles)
    args.output.with_suffix('.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(f"Generated mode={args.mode} seed={args.seed}: {summary['cycles']} cycles")
