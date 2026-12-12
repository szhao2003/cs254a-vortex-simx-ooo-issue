"""Verify newly generated output, explicitly rejecting the committed archives."""
import argparse,csv,hashlib,json,os,re,sys,uuid
from pathlib import Path
HERE=Path(__file__).resolve().parent;REPO=HERE.parents[2]
sys.path.insert(0,str(HERE.parent));import run_simx as parser

def require(ok,message):
    if not ok:raise ValueError(message)
def read(path):
    require(path.is_file(),'Missing fresh file: '+str(path))
    with path.open() as f:return list(csv.DictReader(f))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def inside(path,root):return path==root or root in path.parents

class Verifier:
 def __init__(self,root):
    self.root=root;self.runs=set();self.checked=[];self.cell_areas=None
 def manifest(self,name):
    directory=self.root/name;path=directory/'RUN.json'
    require(path.is_file(),'Missing fresh-run identity: '+str(path))
    info=json.loads(path.read_text());identity=str(uuid.UUID(info['run_id']))
    require(identity not in self.runs,'Repeated run identity: '+identity);self.runs.add(identity)
    require(Path(info['output_directory']).resolve()==directory.resolve(),'Run output directory does not match '+name)
    require(bool(info['source_sha256']),'Missing source fingerprints')
    for relative,digest in info['source_sha256'].items():
      source=(REPO/relative).resolve();require(inside(source,REPO),'Invalid artifact input path')
      require(source.is_file() and sha(source)==digest,'Artifact source changed since this run: '+relative)
    return directory
 def log(self,row,directory):
    path=Path(row['log']).expanduser().resolve()
    require(inside(path,directory.resolve()),'Log points outside fresh output: '+str(path))
    require(path.is_file(),'Missing fresh log: '+str(path));return path.read_text()
 def smoke(self):
    d=self.manifest('smoke');rows=json.loads((d/'checks.json').read_text());require(len(rows)==6,'Smoke requires six cases')
    expected={'mixfu':(1200480,506294,509820),'conv3':(50896,30467,28553)};policies=('original_serial','registered_inorder','registered_expanded');seen=set()
    for r in rows:
      key=(r['workload'],r['policy']);require(key not in seen,'Duplicate smoke case');seen.add(key)
      p=parser.parse(self.log(r,d));require(p['cycles']==r['cycles'],'Smoke CSV/log cycles disagree')
      require(p['instrs']==r['instrs'],'Smoke instruction count mismatch')
      require(r['cycles']==expected[r['workload']][policies.index(r['policy'])],'Smoke cycles differ from recorded result')
      require(re.fullmatch('[0-9a-f]{64}',r['kernel_sha256']) is not None,'Invalid kernel hash')
      policy={'original_serial':'original-c0-f0-i','registered_inorder':'combined-c1-f1-i','registered_expanded':'combined-c1-f1-all'}[r['policy']]
      baseline=[b for b in read(HERE/'results/performance/cycles.csv') if b['workload']==r['workload'] and b['warps']=='1' and b['scenario']=='main' and b['policy']==policy]
      require(baseline and baseline[0]['kernel_sha256']==r['kernel_sha256'],'Smoke kernel hash differs from recorded artifact')
    self.checked.append(dict(suite='smoke',cases=6))
 def performance(self):
    count=0
    for name,expected_count in (('performance',128),('boundary_controls',16)):
      d=self.manifest(name);rows=read(d/'cycles.csv');old=read(HERE/'results'/name/'cycles.csv')
      require(len(rows)==expected_count,'Incomplete fresh '+name)
      keys=('scenario','workload','warps','slots','link_latency','policy','repeat')
      baseline={tuple(r[k] for k in keys):r for r in old};seen=set();pairs={}
      for r in rows:
        key=tuple(r[k] for k in keys);require(key in baseline and key not in seen,'Missing/duplicate performance case: '+str(key));seen.add(key)
        for k,v in baseline[key].items():
          if k!='log':require(r.get(k)==v,'Fresh '+name+' differs at '+str(key)+' field '+k)
        text=self.log(r,d);p=parser.parse(text)
        for field,parsed in (('cycles','cycles'),('instrs','instrs'),('bypasses','bypassed')):
          require(int(r[field])==p[parsed],'Fresh CSV/log mismatch: '+field)
        line=re.findall(r'^PROTO_STATS .*',text,re.M);require(len(line)==1,'Missing frontend counters')
        counters={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',line[0])}
        for field in ('max_transfers','max_slice_transfers','dual_cycles','fill_forward','load_bypasses','fp_bypasses'):
          require(int(r[field])==counters[field],'Fresh counter/log mismatch: '+field)
        group=key[:-1];pairs.setdefault(group,[]).append({k:v for k,v in r.items() if k not in ('repeat','log')})
      require(seen==set(baseline),'Fresh design-point coverage differs')
      require(all(len(p)==2 and p[0]==p[1] for p in pairs.values()),'Repeat pairs disagree')
      count+=len(rows)
    self.checked.append(dict(suite='performance',runs=count,repeat_pairs=count//2))
 def costs(self,name,archive,key_fields,count,legacy=False):
    if self.cell_areas is None:
      lib=Path(os.environ.get('LIBERTY','')).expanduser()
      require(lib.is_file(),'Set LIBERTY to the pinned Nangate45 library for netlist-area verification')
      require(sha(lib)=='8d540a4d4cf6d09d27c87ad067857a9c0c2eeb023ab7a56e058cd3113db4e9b1','Library hash differs from recorded artifact')
      self.cell_areas={}
      for m in re.finditer(r'cell\s*\(\s*([^\)]+)\s*\)\s*\{(.*?)(?=\n  cell|\Z)',lib.read_text(),re.S):
        a=re.search(r'\barea\s*:\s*([\d.]+)',m[2])
        if a:self.cell_areas[m[1].strip().strip('"')]=float(a[1])
    d=self.manifest(name);rows=read(d/'costs.csv');old=read(archive/'costs.csv')
    expected={tuple(r[k] for k in key_fields):r for r in old};seen=set();require(len(rows)==count,'Incomplete fresh cost table '+name)
    for r in rows:
      key=tuple(r[k] for k in key_fields);require(key in expected and key not in seen,'Wrong/duplicate cost point');seen.add(key);b=expected[key]
      for field,tolerance in (('area_um2',.01),('slack_ns',.0002)):
        require(abs(float(r[field])-float(b[field]))<=tolerance,'Fresh '+name+' differs from recorded '+field+' at '+str(key))
      if legacy:
        model=d/f"capacity{r['capacity']}-scan{r['depth']}";suffix='-'+r['mode'];top='issue_window';rtl=model/'issue_window.sv'
        require(sha(rtl)==r['rtl_sha256'],'Legacy RTL hash mismatch')
      elif name=='frontend_rtl':model=d/f"w{r['warps']}-{r['design']}";suffix='';top='frontend_slice';rtl=model/'frontend_slice.sv'
      elif name=='window_rtl':model=d/f"c{r['capacity']}-{r['design']}";suffix='';top='issue_window';rtl=model/'issue_window.sv'
      else:model=d/f"w{r['warps']}-shared{r['shared']}";suffix='';top='fcsr_tracker';rtl=model/'fcsr_tracker.sv'
      synth=(model/('yosys'+suffix+'.log')).read_text();timing=(model/('sta'+suffix+'.log')).read_text()
      area=float(re.findall(r'Chip area for module.*?:\s*([\d.]+)',synth)[-1]);slack=float(re.findall(r'(-?[\d.]+)\s+slack \((?:MET|VIOLATED)\)',timing)[-1])
      require(abs(area-float(r['area_um2']))<.01 and abs(slack-float(r['slack_ns']))<.0002,'Fresh cost CSV/tool logs disagree')
      require(not re.search(r'^(Error|Warning):',timing,re.M),'STA error/warning')
      net=json.loads((model/('mapped'+suffix+'.json')).read_text());require(bool(net['modules'][top]['cells']),'Missing mapped cells')
      cells=list(net['modules'][top]['cells'].values())
      require(all(c['type'] in self.cell_areas for c in cells),'Unknown mapped library cell')
      require(abs(sum(self.cell_areas[c['type']] for c in cells)-area)<.01,'Mapped-netlist cell areas disagree with cost report')
      if not legacy:
        canonical=HERE/('frontend_slice.sv' if name=='frontend_rtl' else 'issue_window_expanded.sv' if name=='window_rtl' else 'fcsr_tracker.sv')
        require(rtl.read_bytes()==canonical.read_bytes(),'Synthesized RTL differs from artifact')
        require(abs(float(r['cell_area_sum_um2'])-area)<.01,'Cell-area sum mismatch')
        if name!='fcsr_rtl':
          fields=('warps','design') if name=='frontend_rtl' else ('capacity','design')
          check_key=tuple(r[k] for k in fields)
          fresh_checks=read(d/'checks.csv');old_checks=read(archive/'checks.csv')
          fresh_map={tuple(c[k] for k in fields):c for c in fresh_checks}
          old_map={tuple(c[k] for k in fields):c for c in old_checks}
          require(len(fresh_map)==len(fresh_checks) and set(fresh_map)==set(old_map),'Wrong/duplicate RTL reference coverage')
          checked=fresh_map[check_key];require(checked==old_map[check_key],'RTL reference counters differ from recorded result')
          lines=re.findall(r'^PASSED (.*)$',(model/'check.log').read_text(),re.M)
          require(len(lines)==1,'Missing or duplicate fresh RTL reference success')
          counters={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',lines[0])}
          require(set(counters)==set(checked)-set(fields),'RTL reference counter fields differ')
          for field,value in counters.items():require(value==int(checked[field]),'RTL reference CSV/log mismatch: '+field)
      else:
        for seed in (11,29,47,83,101):require('PASS: reference comparison' in (model/f"check-{r['mode']}-{seed}.log").read_text(),'Missing legacy reference success')
    require(seen==set(expected),'Cost coverage mismatch')
    self.checked.append(dict(suite=name,points=count))
 def validation(self):
    total=0
    for name,count in (('fcsr_c0',24),('fcsr_c1',24),('fcsr_mixed',12)):
      d=self.manifest(name);rows=read(d/'checks.csv');require(len(rows)==count,'Incomplete '+name)
      old={tuple(r[k] for k in ('threads','warps','gto','policy')):r for r in read(HERE/'results'/name/'checks.csv')};seen=set()
      for r in rows:
        key=tuple(r[k] for k in ('threads','warps','gto','policy'));require(key in old and key not in seen,'Wrong validation coverage');seen.add(key)
        text=self.log(r,d);require(r['status']=='passed' and 'PASSED!' in text,'Failed FCSR case')
        outputs=re.findall(r'^number of points: (\d+)\s*$',text,re.M)
        require(len(outputs)==1 and int(outputs[0])==int(r['outputs']),'FCSR CSV/log output count mismatch')
        perf=parser.parse(text)
        for field in ('cycles','instrs'):require(perf[field]==int(r[field]),'FCSR CSV/log mismatch: '+field)
        lines=re.findall(r'^FCSR_STATS (.*)$',text,re.M);require(len(lines)==1,'Missing or duplicate FCSR counters')
        counters={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',lines[0])}
        expected_fields={'overlap','track_readers','blocked_checks','shared_reservations','peak_flag_writers'}
        require(set(counters)==expected_fields,'FCSR counter fields differ')
        for field,value in counters.items():require(value==int(r[field]),'FCSR CSV/log mismatch: '+field)
        for k,v in old[key].items():
          if k!='log':require(r[k]==v,'Fresh FCSR differs: '+k)
      total+=len(rows)
    d=self.manifest('frontend_checks');rows=json.loads((d/'checks.json').read_text());require(len(rows)==12,'Incomplete frontend/memory coverage')
    expected={(r['workload'],r['ooo']) for r in json.loads((HERE/'results/frontend_checks/checks.json').read_text())};seen=set()
    for r in rows:
      key=(r['workload'],r['ooo']);require(key in expected and key not in seen,'Wrong/duplicate frontend/memory case');seen.add(key)
      require(r['status']=='passed' and 'PASSED' in self.log(r,d),'Failed frontend/memory check')
    require(seen==expected,'Frontend/memory coverage mismatch')
    d=self.manifest('validation');require('PASSED' in (d/'packet_check.log').read_text(),'Missing actual packet-helper check')
    self.checked.append(dict(suite='validation',fcsr_runs=total,frontend_memory_runs=12))
 def formal(self):
    d=self.manifest('legacy_formal');require('Induction step proven: SUCCESS!' in (d/'formal.log').read_text(),'No fresh induction success')
    archive=HERE.parent/'review_v2/results/equivalence/c5-d5-m1'
    for name in ('direct.sv','cached.sv','miter.sv','prove.ys'):require((d/name).read_bytes()==(archive/name).read_bytes(),'Formal contract changed')
    self.checked.append(dict(suite='legacy_formal',status='proved_inductively'))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--suite',choices=('smoke','performance','rtl','legacy','validation','formal','all'),default='all');args=p.parse_args()
    root=args.output.expanduser().resolve();require(root.is_dir(),'Fresh output directory does not exist')
    require(not inside(root,REPO/'experiments'),'Archived results are not fresh output; use analyze.py for archive analysis')
    v=Verifier(root);s=args.suite
    if s in ('smoke','all'):v.smoke()
    if s in ('performance','all'):v.performance()
    if s in ('rtl','all'):
      for name,keys,n in [('frontend_rtl',('warps','design'),12),('window_rtl',('capacity','design'),6),('fcsr_rtl',('warps','shared'),4)]:v.costs(name,HERE/'results'/name,keys,n)
    if s in ('legacy','all'):
      for name,archive,n in [('legacy_capacity','rtl_capacity',8),('legacy_cached','rtl_cached',4)]:v.costs(name,HERE.parent/'results'/archive,('capacity','depth','mode'),n,True)
    if s in ('validation','all'):v.validation()
    if s in ('formal','all'):v.formal()
    report=dict(status='passed',checked=v.checked,output=str(root),fresh_run_ids=sorted(v.runs),note='New output/log verification; committed tables are expected references, not substituted execution evidence.')
    (root/('verification-'+s+'.json')).write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))

if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,FileNotFoundError,IndexError) as error:
      print('Verification failed: '+str(error),file=sys.stderr);sys.exit(1)
