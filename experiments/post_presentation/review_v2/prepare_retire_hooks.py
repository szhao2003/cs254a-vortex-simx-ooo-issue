"""Expose instruction-count and scoreboard-release events, distinct from packet beats."""
from pathlib import Path
path=Path('/home/zhao2003/cs254a_project3/vortex_research_20261210/sim/simx/core.cpp')
text=path.read_text()
if '-instruction counted:' in text:raise SystemExit('retirement hooks already present')
old='''      if (scoreboard_->commit_packet(trace)) {
        scoreboard_->release(trace);
      }'''
new='''      if (scoreboard_->commit_packet(trace)) {
        scoreboard_->release(trace);
        DT(3, simobject_->name() << "-scoreboard release: " << *trace);
      }'''
assert text.count(old)==1;text=text.replace(old,new)
old='''      perf_stats_.instrs += 1;

      // instruction completed'''
new='''      perf_stats_.instrs += 1;
      DT(3, simobject_->name() << "-instruction counted: " << *trace);

      // instruction completed'''
assert text.count(old)==1;text=text.replace(old,new)
path.write_text(text)
print('Added packet-aware trace observations; eop accounting is not all-packets completion')
