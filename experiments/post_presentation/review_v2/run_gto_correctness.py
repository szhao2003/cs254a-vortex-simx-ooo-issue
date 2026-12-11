"""Directed GTO-on checks, including a debug-only fully populated deep window."""
from collections import Counter
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess

HERE=Path(__file__).resolve().parent;STUDY=HERE.parent;REPO=STUDY.parents[1]
OUT=HERE/'results/gto_correctness';OUT.mkdir(parents=True,exist_ok=True)
LINUX=Path('/home/zhao2003/cs254a_project3/vortex_research_20261210')
TOOLS='/home/zhao2003/tools_vortex302'
env=os.environ.copy();env.update(CONFIGS='-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS=4 -DVX_CFG_NUM_THREADS=4',
    SIMX_GTO='1',SIMX_OOO_STATS='1',SIMX_OOO_HEAD_FIRST='0',SIMX_OOO_CROSS_FP='0',SIMX_OOO_TRACE_ARB='1',MAKEFLAGS='-j4')
env.pop('SIMX_OOO_TEST_HOLD_PC',None)
spec=importlib.util.spec_from_file_location('matrix',REPO/'tests/b0_probe/run_matrix.py')
matrix=importlib.util.module_from_spec(spec);spec.loader.exec_module(matrix)
deep=OUT/'deep.cpp';deep.write_text(matrix.kernel_source(1,3))
cases=[('quick',REPO/'baseline/b0-probe/kernel.cpp','-n1'),
       ('hazards',REPO/'tests/correctness/hazards.cpp','-n1'),
       ('boundaries',REPO/'tests/correctness/boundaries.cpp','-n8'),('deep',deep,'-n8')]
event=re.compile(r'^TRACE\s+(\d+): .*?-(pipeline decode|pipeline issue|pipeline commit|instruction counted|window bypass|operand reject):.*?wid=(\d+), cta_id=(\d+), tmask=([01]+), PC=0x([0-9a-f]+),.*\(#(\d+)\)$',re.M)
rows=[]

def run_case(name,source,args,depth,baseline=False,hold=None):
    folder=OUT/f'{name}-{("baseline" if baseline else "d"+str(depth))}'
    folder.mkdir(exist_ok=True)
    trial=env.copy();trial.update(SIMX_OOO_SCAN_DEPTH=str(depth),SIMX_OOO_REJECT_FIRST_BYPASS=str(int(name=='quick' and not baseline)))
    if hold:trial['SIMX_OOO_TEST_HOLD_PC']=hex(hold)
    command=['bash',str(REPO/'baseline/b0-probe/run.sh'),str(LINUX),TOOLS,str(folder),str(source),args,'b1' if baseline else 'o4']
    with (folder/'runner.log').open('w') as f:
        result=subprocess.run(command,env=trial,stdout=f,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError(str(folder/'runner.log'))
    # The upstream driver may rebuild the kernel after the helper's initial
    # disassembly. Capture the final executable, rather than an earlier target.
    with (folder/'kernel.disasm').open('w') as f:
        subprocess.run([TOOLS+'/llvm-vortex/bin/llvm-objdump','-d',str(LINUX/'build/tests/regression/b0_probe/kernel.elf')],stdout=f,check=True)
    (folder/'kernel_source.cpp').write_bytes(source.read_bytes())
    text=(folder/'trace.log').read_text();assert 'PASSED!' in text
    records=event.findall(text)
    issued=[r for r in records if r[1]=='pipeline issue'];committed=[r for r in records if r[1]=='instruction counted']
    assert len(issued)==len({r[6] for r in issued}), 'duplicate issue'
    assert len(committed)==len({r[6] for r in committed}), 'duplicate commit'
    assert {r[6] for r in issued}=={r[6] for r in committed},'lost or extra instruction'
    identity=Counter(tuple(r[2:6]) for r in issued)
    if not baseline:
        assert identity==identities[name],('changed dynamic instruction identities',name,depth)
    bypasses=[r for r in records if r[1]=='window bypass']
    indices=[int(x) for x in re.findall(r'-window bypass: index=(\d+)',text)]
    assert len(indices)==len(bypasses) and all(0<i<depth for i in indices)
    byid={}
    for r in records:byid.setdefault(r[6],{})[r[1]]=(int(r[0]),r[4])
    for r in bypasses:
        item=byid[r[6]]
        assert item['pipeline decode'][1]==item['pipeline issue'][1]==item['pipeline commit'][1]
    rejected=[r for r in records if r[1]=='operand reject']
    if name=='quick' and not baseline:
        injected=re.findall(r'^TRACE\s+(\d+): .*?-operand reject: injected=1,.*\(#(\d+)\)$',text,re.M)
        assert len(injected)==1
        time,uuid=injected[0]
        assert int(time)<byid[uuid]['pipeline issue'][0]
    if name=='boundaries' and not baseline:
        subprocess.run(['python3',str(REPO/'tests/correctness/check_boundaries.py'),str(folder)],check=True)
    if name=='deep' and not baseline and depth==5:
        assert 4 in indices,'fully populated fifth-position bypass was not exercised'
    rows.append(dict(case=name,depth=depth,baseline=baseline,issued=len(issued),counted_instructions=len(committed),
        commit_packet_beats=sum(r[1]=='pipeline commit' for r in records),
        bypasses=len(bypasses),max_index=max(indices,default=0),injected_retries=int(name=='quick' and not baseline),debug_head_hold=bool(hold),passed=True))
    print(rows[-1],flush=True)
    return identity,folder

identities={}
hold_pc=None
for name,source,args in cases:
    identities[name],folder=run_case(name,source,args,1,baseline=True)
    if name=='deep':
        assembly=(folder/'kernel.disasm').read_text()
        xor=[int(x,16) for x in re.findall(r'^([0-9a-f]+):.*\bxor\b',assembly,re.M)]
        assert len(xor)==1
        hold_pc=xor[0]-16
        assert re.search(rf'^{hold_pc:x}:.*\badd\b',assembly,re.M)
for depth in (2,3,4,5):
 for name,source,args in cases:
    run_case(name,source,args,depth,hold=hold_pc if name=='deep' else None)
(OUT/'checks.json').write_text(json.dumps(rows,indent=2)+'\n')
