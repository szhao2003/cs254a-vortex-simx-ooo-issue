"""Expose actual flag-writer concurrency and FCSR readiness-check blocking."""
from pathlib import Path
r=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210/sim/simx')
p=r/'scoreboard.h';s=p.read_text();assert 'fcsr_blocked_checks_' not in s
s=s.replace('  bool flag_overlap_ = false;','''  bool flag_overlap_ = false;
  mutable uint64_t fcsr_blocked_checks_ = 0;
  uint64_t shared_flag_reservations_ = 0;
  uint32_t peak_flag_writers_ = 0;''');p.write_text(s)
p=r/'scoreboard.cpp';s=p.read_text().replace('#include <cstring>','#include <cstring>\n#include <iostream>')
s=s.replace('Scoreboard::~Scoreboard() {\n}', '''Scoreboard::~Scoreboard() {
  const char* stats = std::getenv("SIMX_OOO_STATS");
  if (stats && std::strcmp(stats,"1") == 0)
    std::cout << "FCSR_STATS overlap=" << flag_overlap_
              << " blocked_checks=" << fcsr_blocked_checks_
              << " shared_reservations=" << shared_flag_reservations_
              << " peak_flag_writers=" << peak_flag_writers_ << std::endl;
}''')
s=s.replace('  owners_.clear();','  fcsr_blocked_checks_ = shared_flag_reservations_ = peak_flag_writers_ = 0;\n  owners_.clear();',1)
s=s.replace('fcsr_writers_[trace->wid][bit]) return true;', 'fcsr_writers_[trace->wid][bit]) { ++fcsr_blocked_checks_; return true; }',1)
s=s.replace('fcsr_readers_[trace->wid][bit]) return true;', 'fcsr_readers_[trace->wid][bit]) { ++fcsr_blocked_checks_; return true; }',1)
s=s.replace('fcsr_writers_[trace->wid][bit] && !shared_or) return true;', 'fcsr_writers_[trace->wid][bit] && !shared_or) { ++fcsr_blocked_checks_; return true; }',1)
s=s.replace('    return true;\n  }\n  if (trace->wb)', '    ++fcsr_blocked_checks_;\n    return true;\n  }\n  if (trace->wb)',1)
s=s.replace('''  if (flag_overlap_) {
    for (unsigned bit=0; bit<2; ++bit) {
      if (trace->instr_ptr->fcsr_reads()''','''  if (flag_overlap_) {
    if ((fields & Instr::FCSR_FFLAGS) && fcsr_writers_[trace->wid][0]) ++shared_flag_reservations_;
    for (unsigned bit=0; bit<2; ++bit) {
      if (trace->instr_ptr->fcsr_reads()''',1)
s=s.replace('''    if ((fields & Instr::FCSR_FFLAGS) && !commutative_flags(trace)) ++noncomm_flags_[trace->wid];''','''    peak_flag_writers_ = std::max(peak_flag_writers_, fcsr_writers_[trace->wid][0]);
    if ((fields & Instr::FCSR_FFLAGS) && !commutative_flags(trace)) ++noncomm_flags_[trace->wid];''',1)
p.write_text(s)
print('Added FCSR concurrency counters')
