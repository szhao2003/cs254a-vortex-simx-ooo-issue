"""Stop only the original oversized-sort sweep, identified by its stdout file."""
from pathlib import Path
import os
import signal
proc=Path('/proc')
table={}
roots=[]
for folder in proc.iterdir():
    if not folder.name.isdigit():continue
    try:
        pid=int(folder.name)
        command=(folder/'cmdline').read_bytes().split(b'\0')
        stat=(folder/'stat').read_text().split(') ',1)[1].split()
        table[pid]=int(stat[1])
        if command and command[0].endswith(b'python3') and any(x.endswith(b'/review_v2/run_performance.py') for x in command):
            target=os.readlink(folder/'fd/1')
            if target.endswith('/review_v2/performance-run.log'):
                roots.append(pid)
    except (OSError,ValueError):pass
assert len(roots)<=1,roots
if roots:
    root=roots[0];children={root}
    while True:
        expanded=children | {pid for pid,parent in table.items() if parent in children}
        if expanded==children:break
        children=expanded
    # Stop the driver first so it cannot schedule another oversized repetition.
    for pid in [root,*sorted(children-{root},reverse=True)]:
        try:os.kill(pid,signal.SIGTERM)
        except ProcessLookupError:pass
    print('Stopped owned oversized-trial driver and descendants:',sorted(children))
else:print('Original trial has already exited; no process was signaled.')
