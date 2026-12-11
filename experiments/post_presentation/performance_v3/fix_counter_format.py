from pathlib import Path
p=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210/sim/simx/scoreboard.cpp')
s=p.read_text();assert 'std::cout << "FCSR_STATS' in s
p.write_text(s.replace('std::cout << "FCSR_STATS','std::cout << std::dec << "FCSR_STATS',1))
