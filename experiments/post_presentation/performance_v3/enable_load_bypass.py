"""Allow independent loads across arithmetic only, preserving memory issue order."""
from pathlib import Path
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210')
path=ROOT/'sim/simx/core.cpp';text=path.read_text()
assert 'SIMX_OOO_LOAD_BYPASS' not in text
marker='bool can_cross_in_window(const instr_trace_t* trace, bool cross_fp, bool cross_store) {'
helper='''bool is_window_load(const instr_trace_t* trace) {
  const auto* type = std::get_if<LsuType>(&trace->op_type);
  const auto& instr = *trace->instr_ptr;
  return type && *type == LsuType::LOAD && !instr.is_macro_op()
      && !instr.is_wstall() && !instr.get_issue_yield()
      && instr.get_fu_lock() == instr.get_fu_unlock()
      && !instr.fcsr_reads() && !instr.fcsr_writes();
}

'''
assert text.count(marker)==1;text=text.replace(marker,helper+marker)
old='if (!is_window_alu(candidate)) {'
assert text.count(old)==1;text=text.replace(old,'if (!is_window_alu(candidate) && !(load_bypass_ && is_window_load(candidate))) {')
old='conflict = window_register_conflict(ibuffer->peek_at(older), candidate);'
new='''conflict = window_register_conflict(ibuffer->peek_at(older), candidate)
                  || (is_window_load(candidate) && ibuffer->peek_at(older)->fu_type == FUType::LSU);'''
assert text.count(old)==1;text=text.replace(old,new)
old='            ++proto_selected_[std::min(17u, index)];'
assert text.count(old)==1;text=text.replace(old,old+'\n            load_bypasses_ += (index != 0 && is_window_load(trace));')
old='<< " fetch_requests=" << perf_stats_.ifetches;'
assert text.count(old)==1;text=text.replace(old,'<< " fetch_requests=" << perf_stats_.ifetches << " load_bypass=" << load_bypass_\n            << " load_bypasses=" << load_bypasses_;')
old='  const bool load_priority_ = window_option("SIMX_OOO_LOAD_PRIORITY");'
assert text.count(old)==1;text=text.replace(old,old+'\n  const bool load_bypass_ = window_option("SIMX_OOO_LOAD_BYPASS");\n  uint64_t load_bypasses_ = 0;')
path.write_text(text)
print('Added opt-in memory-order-preserving ordinary-load bypass')
