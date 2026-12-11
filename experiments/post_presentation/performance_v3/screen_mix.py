"""Useful-output two-chain probe: C++ scheduling versus explicit controlled order."""
import csv,hashlib,importlib.util,json,os,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;STUDY=HERE.parent;REPO=STUDY.parents[1];sys.path.insert(0,str(STUDY));import run_simx as runner
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210');BUILD=ROOT/'build';OUT=HERE/'results/mix';OUT.mkdir(parents=True,exist_ok=True)
spec=importlib.util.spec_from_file_location('matrix',REPO/'tests/b0_probe/run_matrix.py');matrix=importlib.util.module_from_spec(spec);spec.loader.exec_module(matrix)

def kernel(rounds,controlled):
    if controlled:
        operations=['lw %[lhs], 0(%[src0])','lw %[rhs], 0(%[src1])','add %[sum], %[lhs], %[rhs]']
        operations+=['srli %[tmp], %[hash], 13','xor %[hash], %[hash], %[tmp]','mul %[hash], %[hash], %[prime]',
                     'srli %[tmp], %[hash], 16','xor %[hash], %[hash], %[tmp]']*rounds
        operations+=['xor %[sum], %[sum], %[hash]','sw %[sum], 0(%[dst])']
        asm='\n'.join('            "'+op+'\\n\\t"' for op in operations)
        body='''uint32_t lhs, rhs, sum, tmp;
        asm volatile(
'''+asm+'''
            : [lhs] "=&r"(lhs), [rhs] "=&r"(rhs), [sum] "=&r"(sum), [tmp] "=&r"(tmp), [hash] "+&r"(hash)
            : [src0] "r"(src0 + index), [src1] "r"(src1 + index), [dst] "r"(dst + index), [prime] "r"(16777619u)
            : "memory");'''
    else:
        body=f'''uint32_t value = src0[index] + src1[index];
        for (uint32_t round = 0; round < {rounds}; ++round) {{
            hash ^= hash >> 13;
            hash *= 16777619u;
            hash ^= hash >> 16;
        }}
        dst[index] = value ^ hash;'''
    return '''#include <vx_spawn2.h>
#include "common.h"
__kernel void kernel_main(kernel_arg_t* __UNIFORM__ arg) {
    auto src0 = reinterpret_cast<const uint32_t*>(arg->src0_addr);
    auto src1 = reinterpret_cast<const uint32_t*>(arg->src1_addr);
    auto dst = reinterpret_cast<uint32_t*>(arg->dst_addr);
    const size_t x = blockIdx.x * blockDim.x + threadIdx.x;
    for (size_t i=0; i<arg->task_size; ++i) {
        const size_t index=x*arg->task_size+i;
        uint32_t hash=uint32_t(index)^0x9e3779b9u;
        '''+body+'''
    }
}
'''

rows=[]
for latency in (0,8,24):
 for rounds,controlled in ((2,True),(4,True),(4,False)):
    env=os.environ.copy();env.update(CONFIGS=f'-DVX_CFG_NUM_CORES=1 -DVX_CFG_NUM_WARPS=1 -DVX_CFG_NUM_THREADS=4 -DVX_CFG_ISSUE_WIDTH=1 -DVX_CFG_FETCH_WIDTH=1 -DVX_CFG_IBUF_SIZE=8 -DVX_CFG_L1_LINK_LATENCY={latency}',
       MAKEFLAGS='-j4',SIMX_GTO='1',SIMX_OOO_STATS='1',SIMX_OOO_SCAN_DEPTH='9',SIMX_OOO_HEAD_FIRST='0',SIMX_OOO_CROSS_STORE='0',SIMX_OOO_LOAD_PRIORITY='0',SIMX_OOO_FP_ISSUE='0',SIMX_OOO_CROSS_FP='0',SIMX_OOO_REJECT_FIRST_BYPASS='0')
    env.pop('SIMX_OOO_TEST_HOLD_PC',None)
    app=matrix.stage_app(ROOT);source=kernel(rounds,controlled);(app/'kernel.cpp').write_text(source)
    host=(app/'main.cpp').read_text();old='auto ref = h_src0[i] + h_src1[i];'
    assert host.count(old)==1
    ref=f'''uint32_t hash=uint32_t(i)^0x9e3779b9u;
    for (uint32_t round=0; round<{rounds}; ++round) {{ hash^=hash>>13; hash*=16777619u; hash^=hash>>16; }}
    auto ref=static_cast<TYPE>((uint32_t(h_src0[i])+uint32_t(h_src1[i]))^hash);'''
    (app/'main.cpp').write_text(host.replace(old,ref))
    directory=OUT/f'{"controlled" if controlled else "cpp"}-r{rounds}-link{latency}';directory.mkdir(exist_ok=True)
    (directory/'kernel.cpp').write_text(source);(directory/'main.cpp').write_text(host.replace(old,ref))
    profiles=[('original_i',0,0,0,0),('original_alu',1,0,0,0),('line_i',0,1,0,0),('line_alu',1,1,0,0),
              ('stream_i',0,1,1,0),('stream_alu',1,1,1,0),('stream_load',1,1,1,1)]
    for policy,ooo,line,early,loads in profiles:
        env.update(SIMX_OOO_WINDOW=str(ooo),SIMX_FETCH_LINE_BUFFER=str(line),SIMX_FETCH_EARLY_PC=str(early),SIMX_OOO_LOAD_BYPASS=str(loads))
        log=directory/f'{policy}.log';command=['./ci/blackbox.sh','--driver=simx',f'--app={app}','--args=-n4 -x4 -y1'] if policy=='original_i' else ['make','-C',str(app),'run-simx','OPTS=-n4 -x4 -y1']
        text=runner.run(command,BUILD,log,env);r=runner.parse(text);p={k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',re.findall(r'^PROTO_STATS .*',text,re.M)[0])}
        row=dict(workload='integer_mix',controlled=controlled,rounds=rounds,data_link_latency=latency,warps=1,buffer_slots=8,scan_depth=9,policy=policy,
           cycles=r['cycles'],instrs=r['instrs'],bypasses=r['bypassed'],load_bypasses=p['load_bypasses'],early_handoffs=p['early_handoffs'],
           line_hits=p['line_hits'],kernel_sha256=hashlib.sha256((app/'kernel.vxbin').read_bytes()).hexdigest(),log=str(log.relative_to(HERE)))
        rows.append(row)
        with (OUT/'cycles.csv').open('w',newline='') as f:w=csv.DictWriter(f,list(row));w.writeheader();w.writerows(rows)
        print(row,flush=True)
(OUT/'complete.json').write_text(json.dumps({'rows':len(rows),'repeats':1,'purpose':'opportunity screen; controlled and optimized C++ variants distinguished'},indent=2))
