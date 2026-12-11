"""Performance prototypes in an isolated copy; defaults retain prior behavior."""
from pathlib import Path
import hashlib
import json
ROOT=Path('/home/zhao2003/cs254a_project3/vortex_perf_20261210')
HERE=Path(__file__).resolve().parent
path=ROOT/'sim/simx/core.cpp';text=path.read_text()
assert 'SIMX_FETCH_LINE_BUFFER' not in text
(HERE/'initial_core_v3.cpp').write_text(text)
def replace(old,new):
    global text
    assert text.count(old)==1,old[:90]
    text=text.replace(old,new)
replace('bool can_cross_in_window(const instr_trace_t* trace, bool cross_fp)',
        'bool can_cross_in_window(const instr_trace_t* trace, bool cross_fp, bool cross_store)')
replace('return lsu && *lsu == LsuType::LOAD', 'return lsu && (*lsu == LsuType::LOAD || (cross_store && *lsu == LsuType::STORE))')
replace('can_cross_in_window(ibuffer->peek_at(index - 1), cross_fp_)',
        'can_cross_in_window(ibuffer->peek_at(index - 1), cross_fp_, cross_store_)')
replace('if (*end || depth < 1 || depth > 5)', 'if (*end || depth < 1 || depth > VX_CFG_IBUF_SIZE + 1)')
replace('SIMX_OOO_SCAN_DEPTH must be 1..5', 'SIMX_OOO_SCAN_DEPTH must fit IBUF_SIZE plus staged head')
replace('  void reset() {', '''  void invalidate_fetch_lines() {
    for (auto& line : fetch_lines_) line.valid = false;
  }

  void reset() {
    fetch_lines_.resize(VX_CFG_FETCH_WIDTH);
    this->invalidate_fetch_lines();''')
replace('      std::cerr << detail.str();', '''      std::cerr << detail.str();
      std::ostringstream proto;
      proto << "PROTO_STATS core=" << simobject_->name()
            << " line_buffer=" << fetch_line_enabled_ << " cross_store=" << cross_store_
            << " load_priority=" << load_priority_ << " buffer_slots=" << VX_CFG_IBUF_SIZE
            << " scan_depth=" << scan_depth_ << " line_hits=" << line_hits_
            << " fetch_requests=" << perf_stats_.ifetches;
      for (uint32_t i = 0; i < 18; ++i)
        proto << " occupancy_" << i << "=" << proto_occupancy_[i]
              << " selected_" << i << "=" << proto_selected_[i];
      proto << '\\n';
      std::cerr << proto.str();''')
# A refill is sourced only from a real, accepted I-cache response. No
# speculative PC advancement or synthetic line contents are introduced.
replace('      if (progressed) {\n        if (emit) {', '''      if (progressed) {
      #if !defined(VX_CFG_EXT_C_ENABLE) && !defined(VX_CFG_VM_ENABLE)
        if (fetch_line_enabled_) {
          auto& line = fetch_lines_.at(f);
          line.address = uint64_t(trace->PC) & ~uint64_t(VX_CFG_MEM_BLOCK_SIZE - 1);
          std::memcpy(line.bytes.data(), mem_rsp.data->data(), VX_CFG_MEM_BLOCK_SIZE);
          line.valid = true;
        }
      #endif
        if (emit) {''')
replace('    // Avoid leaking icache tags when the request port back-pressures.', '''  #if !defined(VX_CFG_EXT_C_ENABLE) && !defined(VX_CFG_VM_ENABLE)
    if (fetch_line_enabled_) {
      const auto& line = fetch_lines_.at(f);
      uint64_t address = uint64_t(req_addr) & ~uint64_t(VX_CFG_MEM_BLOCK_SIZE - 1);
      if (line.valid && line.address == address) {
        if (!ibuf_queue_full_r_.at(trace->wid) && decode_latch.try_push(trace)) {
          uint32_t offset = trace->PC & (VX_CFG_MEM_BLOCK_SIZE - 1);
          std::memcpy(&trace->code, line.bytes.data() + offset, sizeof(uint32_t));
          ++ibuf_queued_.at(trace->wid);
          ++line_hits_;
          fetch_latch.pop();
          DT(3, simobject_->name() << " fetch-line-hit: " << *trace);
        }
        return;
      }
    }
  #endif

    // Avoid leaking icache tags when the request port back-pressures.''')
replace('    // insert to ibuffer\n    trace->ibuf_time', '''    // Flush the private copy at an instruction-fence decode as well as at
    // host-driven I-cache invalidation. The prototype is for immutable code
    // during a launch; it does not add self-modifying-code support upstream.
    if ((trace->code & 0x707f) == 0x100f)
      this->invalidate_fetch_lines();

    // insert to ibuffer
    trace->ibuf_time''')
replace('        if (window_stats_enabled_)\n          ++research_.occupancy[std::min(5u, ibuffer->available())];', '''        if (window_stats_enabled_) {
          ++research_.occupancy[std::min(5u, ibuffer->available())];
          ++proto_occupancy_[std::min(17u, ibuffer->available())];
        }''')
replace('            ++research_.selected[std::min(5u, index)];', '''            ++research_.selected[std::min(5u, index)];
            ++proto_selected_[std::min(17u, index)];''')
replace('      // The arbiter advances only on an issue that fires.', '''      if (load_priority_) {
        BitVector<> load_set(PER_ISSUE_WARPS);
        for (uint32_t w = 0; w < PER_ISSUE_WARPS; ++w) {
          if (!ready_set.test(w)) continue;
          uint32_t wid = w * VX_CFG_ISSUE_WIDTH + iw;
          auto candidate = ibuffers_.at(wid)->peek_at(candidate_indices.at(w));
          auto type = std::get_if<LsuType>(&candidate->op_type);
          if (type && *type == LsuType::LOAD) load_set.set(w);
        }
        if (load_set.any()) ready_set = load_set;
      }
      // The arbiter advances only on an issue that fires.''')
replace('  const bool cross_fp_ = window_option("SIMX_OOO_CROSS_FP");', '''  const bool cross_fp_ = window_option("SIMX_OOO_CROSS_FP");
  const bool cross_store_ = window_option("SIMX_OOO_CROSS_STORE");
  const bool load_priority_ = window_option("SIMX_OOO_LOAD_PRIORITY");
  const bool fetch_line_enabled_ = window_option("SIMX_FETCH_LINE_BUFFER");
  struct FetchLine {
    std::array<uint8_t, VX_CFG_MEM_BLOCK_SIZE> bytes{};
    uint64_t address = 0;
    bool valid = false;
  };
  std::vector<FetchLine> fetch_lines_;
  uint64_t line_hits_ = 0;
  std::array<uint64_t, 18> proto_occupancy_{};
  std::array<uint64_t, 18> proto_selected_{};''')
path.write_text(text)
# Explicit flush propagation from the existing host-driven I-cache flush path.
header=ROOT/'sim/simx/core.h';h=header.read_text()
assert h.count('  Scheduler&  scheduler();')==1
header.write_text(h.replace('  Scheduler&  scheduler();','  void invalidate_fetch_lines();\n\n  Scheduler&  scheduler();'))
text=path.read_text();path.write_text(text+'\nvoid Core::invalidate_fetch_lines() { impl_->invalidate_fetch_lines(); }\n')
socket=ROOT/'sim/simx/socket.cpp';s=socket.read_text()
assert s.count('void icache_flush_begin() { icaches_->flush_begin(); }')==1
socket.write_text(s.replace('void icache_flush_begin() { icaches_->flush_begin(); }',
 '''void icache_flush_begin() {
    for (auto& core : cores_) core->invalidate_fetch_lines();
    icaches_->flush_begin();
  }'''))
(HERE/'source_identity.json').write_text(json.dumps({'upstream':'da55a516a48b49013724f697d3c12a48932b449f',
    'linux_checkout':str(ROOT),'initial_core_sha256':hashlib.sha256((HERE/'initial_core_v3.cpp').read_bytes()).hexdigest()},indent=2))
print('Prepared line reuse, bounded larger windows, store crossing and load-head priority prototypes')
