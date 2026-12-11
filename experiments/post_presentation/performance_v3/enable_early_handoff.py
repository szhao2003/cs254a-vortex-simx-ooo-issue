"""Non-speculative sequential-PC handoff after a real instruction is accepted."""
from pathlib import Path
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210')
trace=ROOT/'sim/simx/instr_trace.h';t=trace.read_text();assert 'fetch_pc_advanced' not in t
t=t.replace('  uint32_t    code;','  uint32_t    code;\n  bool        fetch_pc_advanced;')
t=t.replace('    , code(0)','    , code(0)\n    , fetch_pc_advanced(false)')
t=t.replace('    , code(rhs.code)','    , code(rhs.code)\n    , fetch_pc_advanced(rhs.fetch_pc_advanced)');trace.write_text(t)
header=ROOT/'sim/simx/scheduler.h';h=header.read_text();assert h.count('  void resume(uint32_t wid);')==1
header.write_text(h.replace('  void resume(uint32_t wid);','  void resume(uint32_t wid);\n  void resume_sequential(uint32_t wid);'))
scheduler=ROOT/'sim/simx/scheduler.cpp';s=scheduler.read_text();marker='void Scheduler::advance_pc(const instr_trace_t* trace, uint32_t inc) {'
new='''void Scheduler::resume_sequential(uint32_t wid) {
  assert(active_warps_.test(wid));
  assert(stalled_warps_next_.test(wid));
  stalled_warps_.reset(wid);
  stalled_warps_next_.reset(wid);
}

''';assert s.count(marker)==1;scheduler.write_text(s.replace(marker,new+marker))
path=ROOT/'sim/simx/core.cpp';text=path.read_text()
marker='bool is_window_alu(const instr_trace_t* trace) {'
helper='''bool sequential_word(uint32_t code) {
  uint32_t op = code & 0x7f, funct3 = (code >> 12) & 7;
  switch (op) {
  case 0x13: case 0x33: case 0x37: case 0x17: return true;
  case 0x03: return funct3 <= 2 || funct3 == 4 || funct3 == 5;
  case 0x23: return funct3 <= 2;
  case 0x07: case 0x27: return funct3 == 2;
  case 0x43: case 0x47: case 0x4b: case 0x4f: return ((code >> 25) & 3) == 0;
  case 0x53:
    switch (code >> 25) {
    case 0: case 4: case 8: case 12: case 16: case 20: case 44: case 80: case 112: case 120: return true;
    case 96: case 104: return ((code >> 20) & 31) <= 1;
    default: return false;
    }
  default: return false; // All branches, jumps, CSR, fences and custom control wait.
  }
}

''';assert text.count(marker)==1;text=text.replace(marker,helper+marker)
marker='  void invalidate_fetch_lines() {'
method='''  void sequential_handoff(instr_trace_t* trace) {
  #if !defined(VX_CFG_EXT_C_ENABLE) && !defined(VX_CFG_VM_ENABLE)
    if (early_pc_ && sequential_word(trace->code)) {
      trace->fetch_pc_advanced = true;
      scheduler_->advance_pc(trace, 4);
      scheduler_->resume_sequential(trace->wid);
      ++early_handoffs_;
    }
  #else
    __unused(trace);
  #endif
  }

''';assert text.count(marker)==1;text=text.replace(marker,method+marker)
old='''          ++ibuf_queued_.at(trace->wid);
          DP(1, "Fetch: code=0x"''';new='''          ++ibuf_queued_.at(trace->wid);
          this->sequential_handoff(trace);
          DP(1, "Fetch: code=0x"''';assert text.count(old)==1;text=text.replace(old,new)
old='''          ++line_hits_;
          fetch_latch.pop();''';new='''          ++line_hits_;
          this->sequential_handoff(trace);
          fetch_latch.pop();''';assert text.count(old)==1;text=text.replace(old,new)
old='''      scheduler_->advance_pc(trace, is_rvc ? 2 : 4);''';new='''      if (!trace->fetch_pc_advanced)
        scheduler_->advance_pc(trace, is_rvc ? 2 : 4);
      else if (trace->fetch_stall || instr->is_macro_op() || instr->get_issue_yield()
            || instr->get_fu_lock() != instr->get_fu_unlock()) {
        std::cerr << "Sequential predecode disagrees with decoded control semantics\\n";
        std::abort();
      }''';assert text.count(old)==1;text=text.replace(old,new)
old='''    if (!trace->fetch_stall) {
      scheduler_->resume(trace->wid);
    }''';new='''    if (!trace->fetch_stall && !trace->fetch_pc_advanced) {
      scheduler_->resume(trace->wid);
    }''';assert text.count(old)==1;text=text.replace(old,new)
old='<< " fp_bypasses=" << fp_bypasses_;';new='<< " fp_bypasses=" << fp_bypasses_ << " early_pc=" << early_pc_ << " early_handoffs=" << early_handoffs_;';assert text.count(old)==1;text=text.replace(old,new)
old='  uint64_t fp_bypasses_ = 0;';new=old+'\n  const bool early_pc_ = window_option("SIMX_FETCH_EARLY_PC");\n  uint64_t early_handoffs_ = 0;';assert text.count(old)==1;text=text.replace(old,new)
path.write_text(text)
print('Added guarded, single-word-per-slice sequential handoff; all controls keep original path')
