"""Freeze final v4 sources and prove the full patch reconstructs clean files."""
import hashlib,json,subprocess,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent;REPO=HERE.parents[2];ROOT=Path('/home/zhao2003/cs254a_project3/vortex_closure_20261210')
def git(*args):return subprocess.check_output(['git','-C',str(ROOT),*args])
git('add','-N','sim/simx/packet_completion.h')
base=git('rev-parse','HEAD').decode().strip();assert base=='da55a516a48b49013724f697d3c12a48932b449f'
paths=git('diff','--name-only','HEAD').decode().splitlines();patch=REPO/'patches/simx_closure_v4_da55a516.patch';data=git('diff','--binary','HEAD');patch.write_bytes(data);hashes={}
with tempfile.TemporaryDirectory(prefix='v4-source-apply-') as tmp:
 for name in paths:
  result=subprocess.run(['git','-C',str(ROOT),'show','HEAD:'+name],capture_output=True)
  if result.returncode==0:
   p=Path(tmp)/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(result.stdout)
 subprocess.run(['git','apply','--check',str(patch)],cwd=tmp,check=True);subprocess.run(['git','apply',str(patch)],cwd=tmp,check=True)
 for name in paths:
  content=(ROOT/name).read_bytes();assert content==(Path(tmp)/name).read_bytes();p=HERE/'source_snapshot'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content);hashes[name]=hashlib.sha256(content).hexdigest()
references=['sim/simx/fpu_unit.cpp','sim/simx/fpu_unit.h','sim/simx/dispatcher.cpp','sim/common/simobject.h']
for name in references:
 target=HERE/'audit_sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
record=dict(base=base,patch_sha256=hashlib.sha256(data).hexdigest(),patch_bytes=len(data),clean_apply_and_source_identity=True,files=hashes,source_checkout=str(ROOT),toolchain='/home/zhao2003/tools_vortex302',notes='No commit/push; source hashes and complete patch freeze this snapshot. All binaries use release-safe FCSR identity. Prior v3 source remains separate.')
(HERE/'results/SOURCE_SNAPSHOT.json').write_text(json.dumps(record,indent=2));print(json.dumps(record,indent=2))
