"""Instrument the isolated pinned SimX copy; leave the validated checkout alone."""
from pathlib import Path
import hashlib
import json

ROOT = Path('/home/zhao2003/cs254a_project3/vortex_research_20261210')
out = Path(__file__).resolve().parent
path = ROOT / 'sim/simx/core.cpp'
text = path.read_text()
if 'RESEARCH_STATS' in text:
    raise SystemExit('already instrumented; do not apply twice')
(out / 'initial_core.cpp').write_text(text)
(out / 'initial_types.h').write_bytes((ROOT / 'sim/simx/types.h').read_bytes())
(out / 'initial_source.json').write_text(json.dumps({
    'upstream': 'da55a516a48b49013724f697d3c12a48932b449f',
    'isolated_checkout': str(ROOT),
    'core_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
}, indent=2) + '\n')

def replace(old, new):
    global text
    assert text.count(old) == 1, old[:100]
    text = text.replace(old, new)

replace('struct WindowStats {', '''uint32_t scan_depth() {
  const char* value = std::getenv("SIMX_OOO_SCAN_DEPTH");
  if (!value) return 5; // Initial behavior includes the staging head.
  char* end = nullptr;
  unsigned long depth = std::strtoul(value, &end, 10);
  if (*end || depth < 1 || depth > 5) {
    std::cerr << "SIMX_OOO_SCAN_DEPTH must be 1..5\\n";
    std::abort();
  }
  return static_cast<uint32_t>(depth);
}

struct ResearchStats {
  uint64_t occupancy[6] = {}, blocked_occupancy[6] = {}, selected[6] = {};
  uint64_t boundary = 0, non_alu = 0, scoreboard = 0, queued = 0, fu = 0;
  uint64_t offered = 0, lost = 0;
};

struct WindowStats {''')
replace('      std::cerr << out.str();', '''      std::cerr << out.str();
      std::ostringstream detail;
      detail << "RESEARCH_STATS core=" << simobject_->name()
             << " depth=" << scan_depth_ << " head_first=" << head_first_;
      for (uint32_t i = 0; i < 6; ++i) {
        detail << " occupancy_" << i << "=" << research_.occupancy[i]
               << " blocked_occupancy_" << i << "=" << research_.blocked_occupancy[i]
               << " selected_" << i << "=" << research_.selected[i];
      }
      detail << " boundary=" << research_.boundary << " non_alu=" << research_.non_alu
             << " scoreboard=" << research_.scoreboard << " queued=" << research_.queued
             << " fu=" << research_.fu << " offered=" << research_.offered
             << " lost=" << research_.lost << '\\n';
      std::cerr << detail.str();''')
replace('      BitVector<> ready_set(PER_ISSUE_WARPS);', '''      BitVector<> ready_set(PER_ISSUE_WARPS);
      BitVector<> head_set(PER_ISSUE_WARPS);
      uint32_t bypass_requests = 0;''')
replace('        // check scoreboard against sequencer micro-op (handles uop WAW/RAW)', '''        if (window_stats_enabled_)
          ++research_.occupancy[std::min(5u, ibuffer->available())];

        // check scoreboard against sequencer micro-op (handles uop WAW/RAW)''')
replace('          ready_set.set(w);\n          if (uop_trace', '          ready_set.set(w);\n          head_set.set(w);\n          if (uop_trace')
replace('          for (uint32_t index = 1, count = ibuffer->available(); index < count; ++index) {', '''          if (window_stats_enabled_)
            ++research_.blocked_occupancy[std::min(5u, ibuffer->available())];
          for (uint32_t index = 1, count = std::min(scan_depth_, ibuffer->available()); index < count; ++index) {''')
replace('            if (!can_cross_in_window(ibuffer->peek_at(index - 1)))\n              break;', '''            if (!can_cross_in_window(ibuffer->peek_at(index - 1))) {
              if (window_stats_enabled_) ++research_.boundary;
              break;
            }''')
replace('            if (!is_window_alu(candidate))\n              continue;', '''            if (!is_window_alu(candidate)) {
              if (window_stats_enabled_) ++research_.non_alu;
              continue;
            }''')
replace('            if (scoreboard_->in_use(candidate))\n              continue;', '''            if (scoreboard_->in_use(candidate)) {
              if (window_stats_enabled_) ++research_.scoreboard;
              continue;
            }''')
replace('            if (conflict)\n              continue;', '''            if (conflict) {
              if (window_stats_enabled_) ++research_.queued;
              continue;
            }''')
replace('              ready_index = index;\n              break;\n            }', '''              ready_index = index;
              break;
            }
            if (window_stats_enabled_) ++research_.fu;''')
replace('            candidate_indices.at(w) = ready_index;', '''            ++bypass_requests;
            candidate_indices.at(w) = ready_index;''')
replace('      // The arbiter advances only on an issue that fires.', '''      if (window_stats_enabled_) research_.offered += bypass_requests;
      uint32_t accepted_bypass = 0;
      if (head_first_ && head_set.any()) ready_set = head_set;
      // The arbiter advances only on an issue that fires.''')
replace('            window_stats_.bypassed += (index != 0);', '''            window_stats_.bypassed += (index != 0);
            ++research_.selected[std::min(5u, index)];
            accepted_bypass = (index != 0);''')
replace('      // track scoreboard stalls', '''      if (window_stats_enabled_) research_.lost += bypass_requests - accepted_bypass;
      // track scoreboard stalls''')
replace('  WindowStats window_stats_;', '''  WindowStats window_stats_;
  const uint32_t scan_depth_ = scan_depth();
  const bool head_first_ = window_option("SIMX_OOO_HEAD_FIRST");
  ResearchStats research_;''')
path.write_text(text)
print('Instrumented', path)
