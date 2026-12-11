"""Opt-in reference-counted FCSR tracking with commutative FP flag writers."""
from pathlib import Path
root=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210/sim/simx')
h=root/'scoreboard.h';s=h.read_text();assert 'flag_overlap_' not in s
s=s.replace('#include <deque>','#include <deque>\n#include <array>')
s=s.replace('    uint64_t due;','    uint64_t due;\n    uint8_t reads = 0;\n    bool commutative = false;')
s=s.replace('  std::vector<uint8_t> in_use_fcsr_;','''  std::vector<uint8_t> in_use_fcsr_;
  bool flag_overlap_ = false;
  std::vector<std::array<uint32_t, 2>> fcsr_readers_, fcsr_writers_;
  std::vector<uint32_t> noncomm_flags_;
  static bool commutative_flags(const instr_trace_t* trace);''');h.write_text(s)
p=root/'scoreboard.cpp';s=p.read_text().replace('#include <algorithm>','#include <algorithm>\n#include <cstdlib>\n#include <cstring>')
s=s.replace('  this->on_reset();','''  const char* option = std::getenv("SIMX_FCSR_OVERLAP");
  flag_overlap_ = option && std::strcmp(option, "1") == 0;
  fcsr_readers_.resize(VX_CFG_NUM_WARPS);
  fcsr_writers_.resize(VX_CFG_NUM_WARPS);
  noncomm_flags_.resize(VX_CFG_NUM_WARPS);
  this->on_reset();''',1)
s=s.replace('  owners_.clear();','''  std::fill(fcsr_readers_.begin(), fcsr_readers_.end(), std::array<uint32_t,2>{});
  std::fill(fcsr_writers_.begin(), fcsr_writers_.end(), std::array<uint32_t,2>{});
  std::fill(noncomm_flags_.begin(), noncomm_flags_.end(), 0);
  owners_.clear();''',1)
s=s.replace('    if (r.fcsr != 0) {','''    if (flag_overlap_ && (r.fcsr || r.reads)) {
      for (unsigned bit=0; bit<2; ++bit) {
        if (r.reads & (1u<<bit)) { assert(fcsr_readers_[r.wid][bit]); --fcsr_readers_[r.wid][bit]; }
        if (r.fcsr & (1u<<bit)) { assert(fcsr_writers_[r.wid][bit]); --fcsr_writers_[r.wid][bit]; }
      }
      if ((r.fcsr & Instr::FCSR_FFLAGS) && !r.commutative) {
        assert(noncomm_flags_[r.wid]); --noncomm_flags_[r.wid];
      }
    } else if (r.fcsr != 0) {''',1)
old='''  if (in_use_fcsr_.at(trace->wid) & (instr.fcsr_reads() | instr.fcsr_writes())) {
    return true;
  }'''
new='''  if (flag_overlap_) {
    for (unsigned bit=0; bit<2; ++bit) {
      const auto mask = 1u<<bit;
      if ((instr.fcsr_reads() & mask) && fcsr_writers_[trace->wid][bit]) return true;
      if (instr.fcsr_writes() & mask) {
        if (fcsr_readers_[trace->wid][bit]) return true;
        const bool shared_or = mask == Instr::FCSR_FFLAGS && commutative_flags(trace)
                            && noncomm_flags_[trace->wid] == 0;
        if (fcsr_writers_[trace->wid][bit] && !shared_or) return true;
      }
    }
  } else if (in_use_fcsr_.at(trace->wid) & (instr.fcsr_reads() | instr.fcsr_writes())) {
    return true;
  }'''
assert s.count(old)==1;s=s.replace(old,new)
marker='void Scoreboard::reserve_fcsr(instr_trace_t* trace) {'
helper='''bool Scoreboard::commutative_flags(const instr_trace_t* trace) {
  const auto& instr = *trace->instr_ptr;
  return std::holds_alternative<FpuType>(trace->op_type)
      && !instr.is_macro_op() && !instr.is_wstall() && !instr.get_issue_yield()
      && instr.get_fu_lock() == instr.get_fu_unlock()
      && !(instr.fcsr_reads() & ~Instr::FCSR_FRM)
      && instr.fcsr_writes() == Instr::FCSR_FFLAGS;
}

'''
assert s.count(marker)==1;s=s.replace(marker,helper+marker)
old='''  uint8_t fields = trace->instr_ptr->fcsr_writes();'''
reserve='''  uint8_t fields = trace->instr_ptr->fcsr_writes();
  if (flag_overlap_) {
    for (unsigned bit=0; bit<2; ++bit) {
      if (trace->instr_ptr->fcsr_reads() & (1u<<bit)) ++fcsr_readers_[trace->wid][bit];
      if (fields & (1u<<bit)) ++fcsr_writers_[trace->wid][bit];
    }
    if ((fields & Instr::FCSR_FFLAGS) && !commutative_flags(trace)) ++noncomm_flags_[trace->wid];
    return;
  }
  if (!fields) return;'''
assert s.count(old)==2;s=s.replace(old,reserve,1)
pos=s.index('void Scoreboard::release_fcsr');before=s[:pos];after=s[pos:]
after=after.replace(old,'''  uint8_t fields = trace->instr_ptr->fcsr_writes();
  if (flag_overlap_) {
    pending_releases_.push_back({trace->wid, {RegType::None,0}, fields,
        SimPlatform::instance().cycles() + kReleaseDelay,
        trace->instr_ptr->fcsr_reads(), commutative_flags(trace)});
    this->tick_wake();
    return;
  }
  if (!fields) return;''',1);p.write_text(before+after)
p=root/'core.cpp';s=p.read_text();s=s.replace('if (uop_trace->instr_ptr->fcsr_writes()) {','if (uop_trace->instr_ptr->fcsr_writes() || uop_trace->instr_ptr->fcsr_reads()) {');s=s.replace('if (trace->eop && trace->instr_ptr->fcsr_writes()) {','if (trace->eop && (trace->instr_ptr->fcsr_writes() || trace->instr_ptr->fcsr_reads())) {');p.write_text(s)
print('Installed optional FCSR reader/writer counters; ordinary FFLAGS OR writers may overlap')
