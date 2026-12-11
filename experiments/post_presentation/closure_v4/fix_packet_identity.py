"""Functional packet identity must not depend on debug-only trace UUIDs."""
from pathlib import Path
r=Path('/home/zhao2003/cs254a_project3/vortex_closure_20261210/sim/simx')
p=r/'instr_trace.h';s=p.read_text();assert 'fcsr_id' not in s;s=s.replace('  bool        fetch_pc_advanced;','  bool        fetch_pc_advanced;\n  uint64_t    fcsr_id = 0;');s=s.replace('    , fetch_pc_advanced(rhs.fetch_pc_advanced)','    , fetch_pc_advanced(rhs.fetch_pc_advanced)\n    , fcsr_id(rhs.fcsr_id)');p.write_text(s)
p=r/'core.cpp';s=p.read_text();s=s.replace('            scoreboard_->reserve_fcsr(uop_trace);','            uop_trace->fcsr_id = ++fcsr_sequence_;\n            scoreboard_->reserve_fcsr(uop_trace);');s=s.replace('  const bool frontend_conservative_', '  uint64_t fcsr_sequence_ = 0;\n  const bool frontend_conservative_',1);p.write_text(s)
p=r/'scoreboard.cpp';s=p.read_text().replace('fcsr_packets_.complete(trace->wid, trace->uuid,','fcsr_packets_.complete(trace->wid, trace->fcsr_id,').replace('fcsr_packets_.reserve(trace->wid, trace->uuid);','fcsr_packets_.reserve(trace->wid, trace->fcsr_id);');p.write_text(s)
print('Dedicated functional token assigned at reservation and copied to packets')
