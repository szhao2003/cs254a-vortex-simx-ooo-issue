"""Bound FCSR resources and provide a correct serialized reader-tracking control."""
from pathlib import Path
r=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210/sim/simx')
p=r/'scoreboard.h';s=p.read_text().replace('  bool flag_overlap_ = false;','  bool flag_overlap_ = false;\n  bool track_fcsr_ = false;\n  static constexpr uint32_t kFcsrCountLimit = 16;');p.write_text(s)
p=r/'scoreboard.cpp';s=p.read_text();s=s.replace('''  flag_overlap_ = option && std::strcmp(option, "1") == 0;''','''  flag_overlap_ = option && std::strcmp(option, "1") == 0;
  const char* serial = std::getenv("SIMX_FCSR_SERIAL_READERS");
  track_fcsr_ = flag_overlap_ || (serial && std::strcmp(serial,"1") == 0);''')
s=s.replace('if (flag_overlap_ && (r.fcsr || r.reads))','if (track_fcsr_ && (r.fcsr || r.reads))').replace('if (flag_overlap_) {','if (track_fcsr_) {')
s=s.replace('<< " blocked_checks="','<< " track_readers=" << track_fcsr_\n              << " blocked_checks="',1)
s=s.replace('''      const auto mask = 1u<<bit;
      if ((instr.fcsr_reads()''','''      const auto mask = 1u<<bit;
      if (((instr.fcsr_reads() & mask) && fcsr_readers_[trace->wid][bit] >= kFcsrCountLimit)
       || ((instr.fcsr_writes() & mask) && fcsr_writers_[trace->wid][bit] >= kFcsrCountLimit)) {
        ++fcsr_blocked_checks_; return true;
      }
      if ((instr.fcsr_reads()''',1)
s=s.replace('const bool shared_or = mask == Instr::FCSR_FFLAGS','const bool shared_or = flag_overlap_ && mask == Instr::FCSR_FFLAGS',1)
p.write_text(s)
print('Bounded each FCSR reader/writer count at 16; added serialized-reader control')
