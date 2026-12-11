"""Add debug-only observation and a directed-test head hold; no release policy change."""
from pathlib import Path
root=Path('/home/zhao2003/cs254a_project3/vortex_research_20261210')
path=root/'sim/simx/core.cpp'
text=path.read_text()
if 'SIMX_OOO_TEST_HOLD_PC' in text:raise SystemExit('hooks already present')
old='        bool head_blocked = scoreboard_->in_use(uop_trace);'
new=old+'''
      #ifndef NDEBUG
        // Directed correctness stress only. Holding one ready head allows all
        // five delivered positions to fill, without weakening a performance run.
        if (test_hold_pc_ && wid == 0 && uop_trace->PC == test_hold_pc_) {
          if (!test_hold_started_) {
            test_hold_started_ = true;
            test_hold_until_ = SimPlatform::instance().cycles() + 150;
          }
          if (SimPlatform::instance().cycles() < test_hold_until_)
            head_blocked = true;
        }
      #endif'''
assert text.count(old)==1;text=text.replace(old,new)
old='      if (head_first_ && head_set.any()) ready_set = head_set;'
new='''    #ifndef NDEBUG
      const auto offered_set = ready_set;
    #endif
'''+old
assert text.count(old)==1;text=text.replace(old,new)
old='        auto trace = ibuffer->peek_at(index);'
new=old+'''
      #ifndef NDEBUG
        if (trace_arb_) {
          std::ostringstream snapshot;
          snapshot << simobject_->name() << "-window arb: slot=" << iw
                   << " chosen=" << w << " index=" << index << " requests=";
          for (uint32_t r = 0; r < PER_ISSUE_WARPS; ++r)
            if (offered_set.test(r))
              snapshot << r << ":" << candidate_indices.at(r) << ":" << head_set.test(r) << ",";
          snapshot << " fu=";
          for (uint32_t f = 0; f < (uint32_t)FUType::Count; ++f)
            snapshot << f << ":" << fu_full_seen_.at(iw).test(f) << ":" << fu_credits_.at(iw).at(f) << ",";
          DT(4, snapshot.str());
        }
      #endif'''
assert text.count(old)==1;text=text.replace(old,new)
old='  bool reject_first_bypass_ = window_option("SIMX_OOO_REJECT_FIRST_BYPASS");'
new=old+'''
  const bool trace_arb_ = window_option("SIMX_OOO_TRACE_ARB");
  const uint64_t test_hold_pc_ = std::getenv("SIMX_OOO_TEST_HOLD_PC")
      ? std::strtoull(std::getenv("SIMX_OOO_TEST_HOLD_PC"), nullptr, 0) : 0;
  bool test_hold_started_ = false;
  uint64_t test_hold_until_ = 0;'''
assert text.count(old)==1;text=text.replace(old,new)
path.write_text(text)
print('Installed opt-in debug hooks; release binaries compile them out')
