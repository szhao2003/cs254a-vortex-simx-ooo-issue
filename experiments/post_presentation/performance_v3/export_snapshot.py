"""Export the complete patch, verify clean application, and hash changed sources."""
import hashlib,json,subprocess,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent;REPO=HERE.parents[2];ROOT=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210')
patch=REPO/'patches/simx_performance_v3_da55a516.patch'
def git(*args):return subprocess.check_output(['git','-C',str(ROOT),*args])
base=git('rev-parse','HEAD').decode().strip();assert base=='da55a516a48b49013724f697d3c12a48932b449f'
data=git('diff','--binary','HEAD');patch.write_bytes(data)
paths=git('diff','--name-only','HEAD').decode().splitlines();snapshot=HERE/'source_snapshot';snapshot.mkdir(exist_ok=True)
hashes={}
with tempfile.TemporaryDirectory(prefix='vortex-perf-apply-') as tmp:
 for name in paths:
  p=Path(tmp)/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(git('show','HEAD:'+name))
 subprocess.run(['git','apply','--check',str(patch)],cwd=tmp,check=True)
 subprocess.run(['git','apply',str(patch)],cwd=tmp,check=True)
 for name in paths:
  content=(ROOT/name).read_bytes();assert (Path(tmp)/name).read_bytes()==content
  p=snapshot/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content);hashes[name]=hashlib.sha256(content).hexdigest()
result=dict(base=base,patch_sha256=hashlib.sha256(data).hexdigest(),patch_bytes=len(data),clean_patch_application_checked=True,applied_sources_match_running_checkout=True,files=hashes,
 status=git('status','--short').decode().splitlines(),scope='source reconstruction checked; not a new clean build')
(HERE/'results/SOURCE_SNAPSHOT.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
