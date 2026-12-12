"""Install checksum-pinned Linux x86-64 RTL tools without replacing system tools."""
import argparse,hashlib,json,os,platform,shlex,subprocess,tarfile,urllib.request
from pathlib import Path

PACKAGES = [
 ('yosys.tar.bz2','https://raw.githubusercontent.com/vortexgpgpu/vortex-toolchain-prebuilt/86c525b57eecc4fc44b9a4494db02771ea779b52/yosys/ubuntu/focal/yosys.tar.bz2.partaa','19b438461c6d6b3d4d5b025d24f93d8752a764f637f88cd3ae8e0cc593992fd3'),
 ('verilator.tar.bz2','https://raw.githubusercontent.com/vortexgpgpu/vortex-toolchain-prebuilt/4e94befd3bafd7e98f00153c35530434b4f103e5/verilator/ubuntu/focal/verilator.tar.bz2','286052cfe14cfbab5be11ed33a1bb8f1ccdad952737f2e27af759604eb0f9190'),
 ('tcl.deb','https://archive.ubuntu.com/ubuntu/pool/main/t/tcl8.6/libtcl8.6_8.6.12+dfsg-1build1_amd64.deb','5232b051f9dcd567648ab3061848329ef15cc3a8cb1e66732be80f102dad293c'),
 ('sta.deb','https://archive.ubuntu.com/ubuntu/pool/universe/o/opensta/opensta_0~20191111gitc018cb2+dfsg-1build1_amd64.deb','b1272a4816bc2c67098872f39820f27b4dddf640205e09a31444c71c9fe41e9e'),
 ('NangateOpenCellLibrary_typical.lib','https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/master/flow/platforms/nangate45/lib/NangateOpenCellLibrary_typical.lib','8d540a4d4cf6d09d27c87ad067857a9c0c2eeb023ab7a56e058cd3113db4e9b1'),
]

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prefix',type=Path,required=True);args=p.parse_args()
 if platform.system()!='Linux' or platform.machine() not in ('x86_64','amd64'):
  p.error('These official binaries require Linux x86-64; use Ubuntu 22.04/WSL2.')
 prefix=args.prefix.expanduser().resolve()
 if prefix.exists() and any(prefix.iterdir()):p.error('Choose an unused prefix; existing tool installations are never deleted.')
 downloads=prefix/'downloads';downloads.mkdir(parents=True,exist_ok=True);records=[]
 for name,url,digest in PACKAGES:
  print('Downloading and checking '+name,flush=True);path=downloads/name
  urllib.request.urlretrieve(url,path)
  if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise RuntimeError('Checksum mismatch: '+name)
  records.append(dict(file=name,url=url,sha256=digest))
  if name.endswith('.tar.bz2'):
   with tarfile.open(path) as archive:archive.extractall(prefix,filter='data')
  elif name.endswith('.deb'):subprocess.run(['dpkg-deb','-x',str(path),str(prefix)],check=True)
  else:
   (prefix/'lib').mkdir(exist_ok=True);(prefix/'lib'/name).write_bytes(path.read_bytes())
 env=os.environ.copy();env.update(LD_LIBRARY_PATH=str(prefix/'usr/lib/x86_64-linux-gnu')+':'+env.get('LD_LIBRARY_PATH',''),TCL_LIBRARY=str(prefix/'usr/share/tcltk/tcl8.6'))
 binaries=dict(YOSYS=prefix/'yosys/bin/yosys',VERILATOR=prefix/'verilator/bin/verilator',STA=prefix/'usr/bin/sta')
 versions={}
 for name,flag,expected in [('YOSYS','-V','0.57+157'),('VERILATOR','--version','5.028'),('STA','-version','2.0.17')]:
  versions[name]=subprocess.check_output([str(binaries[name]),flag],env=env,text=True).strip()
  if expected not in versions[name]:raise RuntimeError('Unexpected tool version: '+versions[name])
  print(versions[name],flush=True)
 exports={**binaries,'LIBERTY':prefix/'lib/NangateOpenCellLibrary_typical.lib','RTL_RUNTIME_PREFIX':prefix/'usr','TCL_LIBRARY':prefix/'usr/share/tcltk/tcl8.6'}
 text='#!/usr/bin/env bash\n# Official packages and original licenses remain under this prefix.\n'
 text+=''.join('export '+key+'='+shlex.quote(str(value))+'\n' for key,value in exports.items())
 text+='export LD_LIBRARY_PATH='+shlex.quote(str(prefix/'usr/lib/x86_64-linux-gnu'))+'${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}\n'
 (prefix/'env.sh').write_text(text)
 (prefix/'INSTALL.json').write_text(json.dumps(dict(packages=records,versions=versions),indent=2)+'\n')
 print('Ready. Run: source '+shlex.quote(str(prefix/'env.sh')))

if __name__=='__main__':main()
