"""Prototype ordinary FP candidates without relaxing the in-flight FCSR scoreboard."""
from pathlib import Path
path=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210/sim/simx/core.cpp');text=path.read_text()
assert 'SIMX_OOO_FP_ISSUE' not in text
marker='bool is_window_load(const instr_trace_t* trace) {'
helper='''bool is_window_fp(const instr_trace_t* trace) {
  const auto& instr = *trace->instr_ptr;
  return std::holds_alternative<FpuType>(trace->op_type)
      && !instr.is_macro_op() && !instr.is_wstall() && !instr.get_issue_yield()
      && instr.get_fu_lock() == instr.get_fu_unlock()
      && !(instr.fcsr_reads() & ~Instr::FCSR_FRM)
      && !(instr.fcsr_writes() & ~Instr::FCSR_FFLAGS);
}

bool window_fcsr_conflict(const instr_trace_t* older, const instr_trace_t* younger) {
  const auto& a = *older->instr_ptr;
  const auto& b = *younger->instr_ptr;
  bool flag_or = is_window_fp(older) && is_window_fp(younger);
  return (a.fcsr_writes() & b.fcsr_reads()) || (a.fcsr_reads() & b.fcsr_writes())
      || ((a.fcsr_writes() & b.fcsr_writes()) && !flag_or);
}

'''
assert text.count(marker)==1;text=text.replace(marker,helper+marker)
old='if (!is_window_alu(candidate) && !(load_bypass_ && is_window_load(candidate))) {'
assert text.count(old)==1;text=text.replace(old,'if (!is_window_alu(candidate) && !(load_bypass_ && is_window_load(candidate))\n             && !(fp_issue_ && is_window_fp(candidate))) {')
old='can_cross_in_window(ibuffer->peek_at(index - 1), cross_fp_, cross_store_)'
assert text.count(old)==1;text=text.replace(old,'can_cross_in_window(ibuffer->peek_at(index - 1), cross_fp_ || fp_issue_, cross_store_)')
old='conflict = window_register_conflict(ibuffer->peek_at(older), candidate)'
assert text.count(old)==1;text=text.replace(old,old+'\n                  || window_fcsr_conflict(ibuffer->peek_at(older), candidate)')
old='            load_bypasses_ += (index != 0 && is_window_load(trace));'
assert text.count(old)==1;text=text.replace(old,old+'\n            fp_bypasses_ += (index != 0 && is_window_fp(trace));')
old='<< " load_bypasses=" << load_bypasses_;'
assert text.count(old)==1;text=text.replace(old,'<< " load_bypasses=" << load_bypasses_ << " fp_issue=" << fp_issue_ << " fp_bypasses=" << fp_bypasses_;')
old='  uint64_t load_bypasses_ = 0;'
assert text.count(old)==1;text=text.replace(old,old+'\n  const bool fp_issue_ = window_option("SIMX_OOO_FP_ISSUE");\n  uint64_t fp_bypasses_ = 0;')
path.write_text(text)
print('Added opt-in FP candidate issue; existing in-flight FCSR serialization unchanged')
