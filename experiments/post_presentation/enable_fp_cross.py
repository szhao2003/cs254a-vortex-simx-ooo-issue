"""Add opt-in crossing of non-control FP instructions by integer ALUs only."""
from pathlib import Path
path = Path('/home/zhao2003/cs254a_project3/vortex_research_20261210/sim/simx/core.cpp')
text = path.read_text()
assert 'RESEARCH_STATS' in text and 'SIMX_OOO_CROSS_FP' not in text
old = 'bool can_cross_in_window(const instr_trace_t* trace) {'
new = '''bool can_cross_in_window(const instr_trace_t* trace, bool cross_fp) {
  // Only the younger pure integer ALU moves. The older FP instruction keeps
  // its own order, rounding state, flags, lane mask, and sequencer behavior.
  // Typed RAW/WAR/WAW checks still apply to every crossed entry, including
  // integer/FP conversions. No memory or control instruction is added here.
  if (cross_fp && std::holds_alternative<FpuType>(trace->op_type)) {
    const auto& instr = *trace->instr_ptr;
    if (!instr.is_macro_op() && !instr.is_wstall() && !instr.get_issue_yield()
     && (instr.get_fu_lock() == instr.get_fu_unlock()))
      return true;
  }'''
assert text.count(old) == 1
text = text.replace(old, new)
old = 'can_cross_in_window(ibuffer->peek_at(index - 1))'
assert text.count(old) == 1
text = text.replace(old, 'can_cross_in_window(ibuffer->peek_at(index - 1), cross_fp_)')
text = text.replace('  ResearchStats research_;', '  ResearchStats research_;\n  const bool cross_fp_ = window_option("SIMX_OOO_CROSS_FP");')
text = text.replace('<< " head_first=" << head_first_;', '<< " head_first=" << head_first_ << " cross_fp=" << cross_fp_;')
path.write_text(text)
print('Added opt-in FP crossing; all existing modes retain their policy by default')
