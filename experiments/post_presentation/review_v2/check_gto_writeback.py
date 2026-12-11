"""Audit last-writeback release from existing GTO traces; no new simulation."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import re
HERE=Path(__file__).resolve().parent;OUT=HERE/'results/gto_correctness'
checks=json.loads((OUT/'checks.json').read_text());rows=[]
event=re.compile(r'^TRACE\s+(\d+): .*?-(pipeline issue|pipeline commit|scoreboard release): (.*) \(#(\d+)\)$',re.M)
for item in checks:
    folder=OUT/f'{item["case"]}-{("baseline" if item["baseline"] else "d"+str(item["depth"]))}'
    text=(folder/'trace.log').read_text();writers=set();releases=Counter();last_commit={};release_time={}
    for time,stage,body,uid in event.findall(text):
        if stage=='pipeline issue' and 'wb=1,' in body:writers.add(uid)
        if stage=='pipeline commit' and 'wb=1,' in body:last_commit[uid]=max(int(time),last_commit.get(uid,0))
        if stage=='scoreboard release':releases[uid]+=1;release_time[uid]=int(time)
    assert set(releases)==writers,(folder,'missing or unexpected release')
    assert all(releases[uid]==1 and release_time[uid]>=last_commit[uid] for uid in writers)
    rows.append(dict(case=item['case'],depth=item['depth'],baseline=item['baseline'],writeback_instructions=len(writers),
                     exactly_once_releases=True,no_release_before_last_writeback_packet=True))
(OUT/'writeback_checks.json').write_text(json.dumps(rows,indent=2)+'\n')
print('PASS:',len(rows),'GTO traces, exactly-once scoreboard release after final writeback packet')
