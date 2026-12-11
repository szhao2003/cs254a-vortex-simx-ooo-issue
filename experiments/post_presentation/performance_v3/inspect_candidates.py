from pathlib import Path
root=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210')
for name in ('dotproduct','dotproduct2','pathfinder','conv3','relu'):
    folder=root/'tests/regression'/name
    print('\nAPP',name)
    print((folder/'common.h').read_text()[:600])
    print((folder/'Makefile').read_text()[:650])
    print((folder/'kernel.cpp').read_text()[:2500])
for name in ('sim/common/mem_sim.cpp','sim/simx/mem/lsu_mem_adapter.cpp','sim/simx/socket.cpp'):
    path=root/name
    if path.exists():
        print('\n',name)
        print('\n'.join(line for line in path.read_text().splitlines() if any(x in line for x in ('LATENCY','latency','bypass','DCACHE_ENABLED'))))
