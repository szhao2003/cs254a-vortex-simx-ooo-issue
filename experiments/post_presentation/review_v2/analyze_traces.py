"""Packet-aware trace observations and independent GTO grant-history audit."""
from collections import Counter,defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent;OUT=HERE/'results/application_traces'
manifest=json.loads((OUT/'manifest.json').read_text())
assert len(manifest)==json.loads((OUT/'complete.json').read_text())['traces']==6
stage_re=re.compile(r'^TRACE\s+(\d+): (\S+)-(pipeline decode|pipeline issue|pipeline commit|instruction counted|scoreboard release|window bypass): (.*) \(#(\d+)\)$')
arb_re=re.compile(r'^TRACE\s+(\d+): (\S+)-window arb: slot=(\d+) chosen=(\d+) index=(\d+) requests=(.*?) fu=(.*)$')
mem_re=re.compile(r'^TRACE\s+(\d+): (\S+)-lsu(?:\d+)? mem-(req|rsp): (.*) \(#(\d+)\)$')
datasets={};summaries=[];first_sequences=[]
for item in manifest:
    path=OUT/item['gzip_file'];digest=hashlib.sha256()
    records={};issued_at={};arbs=[];memory=[];sequence=defaultdict(list)
    with gzip.open(path,'rb') as f:
      for raw in f:
        digest.update(raw);line=raw.decode().rstrip()
        stage=stage_re.match(line)
        if stage:
          cycle,core,kind,body,uid=stage.groups();cycle=int(cycle);key=(core,uid)
          fields=dict(re.findall(r'(wid|cta_id|tmask|PC|wb|ex)=([^, ]+)',body))
          record=records.setdefault(key,dict(core=core,uuid=uid,issue_count=0,counted=0,commit_beats=0))
          if kind=='pipeline issue':
            record.update(fields);record['issue']=cycle;record['issue_count']+=1
            issued_at[core,cycle]=key;sequence[core].append(key)
          elif kind=='pipeline commit':record['last_commit']=max(record.get('last_commit',0),cycle);record['commit_beats']+=1
          elif kind=='instruction counted':record['counted']+=1;record['counted_cycle']=cycle
          elif kind=='scoreboard release':record['release']=cycle
          elif kind=='window bypass':record['bypass_index']=int(re.search(r'index=(\d+)',body)[1])
          continue
        arb=arb_re.match(line)
        if arb:
          cycle,core,slot,chosen,index,requests,fu=arb.groups()
          req=[tuple(map(int,x.split(':'))) for x in requests.split(',') if x]
          flags=[tuple(map(int,x.split(':'))) for x in fu.split(',') if x]
          arbs.append((int(cycle),core,int(slot),int(chosen),int(index),req,flags,line));continue
        memory_match=mem_re.match(line)
        if memory_match:
          cycle,core,kind,body,uid=memory_match.groups();memory.append((int(cycle),core,kind,uid,body))
    assert digest.hexdigest()==item['uncompressed_sha256']
    issued={k:v for k,v in records.items() if v['issue_count']}
    assert len(issued)==item['instrs'] and all(r['issue_count']==r['counted']==1 for r in issued.values())
    ordinal=Counter();logical={}
    for core,keys in sequence.items():
      for key in keys:
        r=records[key];identity=(core,r['wid'],r['cta_id'],r['PC'],r['tmask']);ordinal[identity]+=1
        r['occurrence']=ordinal[identity];logical[(*identity,r['occurrence'])]=r
    for time,core,kind,uid,body in memory:
      if (core,uid) not in issued:continue
      r=issued[core,uid];name='request' if kind=='req' else 'response'
      r['first_'+name]=min(time,r.get('first_'+name,time));r['last_'+name]=max(time,r.get('last_'+name,time))
      r[name+'_packets']=r.get(name+'_packets',0)+1
    issue_width=1+max(row[2] for row in arbs)
    issued_slots={(core,time,int(records[key]['wid'])%issue_width):key for (core,time),key in issued_at.items()}
    # Rebuild from every issue: several slots can issue in the same core-cycle.
    issued_slots={(r['core'],r['issue'],int(r['wid'])%issue_width):k for k,r in issued.items()}
    order={};owners={};violations=[];bypass_with_heads=0;fu_observations=Counter()
    for time,core,slot,chosen,index,requests,flags,line in arbs:
      candidates={r[0] for r in requests}
      if item['head_first'] and any(r[2] for r in requests):candidates={r[0] for r in requests if r[2]}
      key=(core,slot);history=order.setdefault(key,list(range(32//issue_width)));owner=owners.get(key)
      expected=owner if owner in candidates else next(w for w in history if w in candidates)
      if chosen!=expected:violations.append(dict(cycle=time,core=core,expected=expected,actual=chosen))
      if (core,time,slot) in issued_slots:
        assert records[issued_slots[core,time,slot]]['wid']==str(chosen*issue_width+slot)
        history.remove(chosen);history.append(chosen);owners[key]=chosen
      bypass_with_heads+=index>0 and any(r[2] and r[0]!=chosen for r in requests)
      for fu,full,credits in flags:fu_observations[fu]+=full
    assert not violations,(item['workload'],item['policy'],violations[:3])
    loads=[r for r in issued.values() if r['ex']=='LSU' and r['wb']=='1' and 'release' in r]
    latency=[r['release']-r['issue'] for r in loads]
    split_loads=[r for r in loads if 'first_request' in r and 'last_response' in r]
    split=lambda end,start:sum(r[end]-r[start] for r in split_loads)/len(split_loads) if split_loads else None
    summary=dict(workload=item['workload'],policy=item['policy'],cycles=item['cycles'],unique_issued=len(issued),
      counted_instructions=sum(r['counted'] for r in issued.values()),commit_packet_beats=sum(r['commit_beats'] for r in issued.values()),
      bypasses=sum('bypass_index' in r for r in issued.values()),
      bypass_positions=dict(Counter(r['bypass_index'] for r in issued.values() if 'bypass_index' in r)),
      issue_width=issue_width,arbitration_snapshots=len(arbs),gto_violations=len(violations),bypasses_with_other_ready_heads=bypass_with_heads,
      fu_full_at_arbitration=dict(fu_observations),lsu_request_packets=sum(r.get('request_packets',0) for r in issued.values()),
      checked_loads=len(loads),mean_load_issue_to_scoreboard_release=sum(latency)/len(latency),
      loads_with_request_response_timing=len(split_loads),
      mean_issue_to_first_lsu_request=split('first_request','issue'),
      mean_first_request_to_last_lsu_response=split('last_response','first_request'),
      mean_last_lsu_response_to_scoreboard_release=split('release','last_response'),
      first_issue=min(r['issue'] for r in issued.values()),last_counted=max(r['counted_cycle'] for r in issued.values()),
      last_load_release=max(r['release'] for r in loads))
    summaries.append(summary)
    datasets[item['workload'],item['policy']]=dict(logical=logical,sequence=sequence,records=records,arbs=arbs)
    filename=OUT/f"{item['workload']}-{item['policy']}-instructions.csv.gz"
    fields=list(dict.fromkeys(k for r in issued.values() for k in r))
    with gzip.open(filename,'wt',newline='') as f:
      writer=csv.DictWriter(f,fields);writer.writeheader();writer.writerows(issued.values())
    print(summary,flush=True)

comparisons=[];deltas=[]
for workload,other in (('sgemm3','i4'),('sgemm3','s2'),('sgemm2','head_first5'),('sgemm2','fp5')):
    base=datasets[workload,'legacy5'];variant=datasets[workload,other]
    common=base['logical'].keys() & variant['logical'].keys()
    same_metadata=0;load_changes=[]
    for key in common:
      a,b=base['logical'][key],variant['logical'][key]
      if a['ex']!=b['ex'] or a['wb']!=b['wb']:continue
      same_metadata+=1
      if a['ex']=='LSU' and a['wb']=='1' and 'release' in a and 'release' in b:
        row=dict(workload=workload,other=other,core=a['core'],warp=a['wid'],cta=a['cta_id'],PC=a['PC'],occurrence=a['occurrence'],
          full_issue=a['issue'],other_issue=b['issue'],full_release=a['release'],other_release=b['release'],
          full_first_request=a.get('first_request'),other_first_request=b.get('first_request'),
          issue_delta=b['issue']-a['issue'],release_delta=b['release']-a['release'])
        deltas.append(row);load_changes.append(row)
    for core in sorted(base['sequence'].keys() & variant['sequence'].keys()):
      a=[base['records'][k] for k in base['sequence'][core]]
      b=[variant['records'][k] for k in variant['sequence'][core]]
      for rank,(left,right) in enumerate(zip(a,b)):
        identity=lambda r:(r['wid'],r['cta_id'],r['PC'],r['tmask'])
        if identity(left)!=identity(right):
          first_sequences.append(dict(workload=workload,other=other,core=core,sequence_rank=rank,
             full_cycle=left['issue'],other_cycle=right['issue'],full_PC=left['PC'],other_PC=right['PC'],
             full_warp=left['wid'],other_warp=right['wid'],full_bypass=left.get('bypass_index',0),other_bypass=right.get('bypass_index',0)))
          break
    comparisons.append(dict(workload=workload,other=other,matched_dynamic_identities=same_metadata,
        full_instructions=len(base['logical']),other_instructions=len(variant['logical']),matched_loads=len(load_changes),
        loads_with_changed_issue=sum(r['issue_delta']!=0 for r in load_changes),
        loads_with_changed_release=sum(r['release_delta']!=0 for r in load_changes),
        interpretation='core/warp/CTA/PC/mask/occurrence alignment; later CTA assignment may differ. Matching is not a critical-path proof.'))
for name,rows in [('first_sequence_divergence.csv',first_sequences),('matched_load_deltas.csv',deltas),('comparisons.csv',comparisons)]:
    with (OUT/name).open('w',newline='') as f:
      w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
(OUT/'summary.json').write_text(json.dumps(summaries,indent=2)+'\n')
(OUT/'analysis_complete.json').write_text(json.dumps({'traces':6,'all_cycle_counts_match':True,'all_gto_grants_checked':True,
 'observations_not_root_cause_proof':True},indent=2))
