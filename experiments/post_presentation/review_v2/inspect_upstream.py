from pathlib import Path
root=Path('/home/zhao2003/cs254a_project3/vortex_research_20261210')
for app in ('sgemv','stencil3d','wgather','vecadd','chase'):
    folder=root/'tests/regression'/app
    print('\nAPP',app)
    print((folder/'Makefile').read_text()[:1700])
    for name in ('main.cpp','kernel.cpp','common.h'):
        path=folder/name
        if path.exists():
            lines=path.read_text().splitlines()
            if name=='kernel.cpp': print('\n'.join(lines[:70]))
            else: print('\n'.join(line for line in lines if any(x in line for x in ('Usage:','num_points','count =','size =','grid_dim','block_dim','getopt','case ', '#define'))))
