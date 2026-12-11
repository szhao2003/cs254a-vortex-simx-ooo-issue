"""Apply bounded frontend ports and packet-counted FCSR release in a v4 copy."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;ROOT=Path('/home/zhao2003/cs254a_project3/vortex_closure_20261210');R=ROOT/'sim/simx'
def change(s,a,b):assert s.count(a)==1,a;s=s.replace(a,b);return s
p=R/'core.cpp';s=p.read_text();assert 'SIMX_FRONTEND_CONSERVATIVE' not in s
s=change(s,'      scheduler_->resume_sequential(trace->wid);','''      if (frontend_conservative_) scheduler_->resume(trace->wid);
      else scheduler_->resume_sequential(trace->wid);''')
s=change(s,'  void fetch() {\n    perf_stats_', '  void fetch() {\n    frontend_cycle_transfers_ = 0;\n    perf_stats_')
s=change(s,'      this->fetch_slice(f);\n    }','''      this->fetch_slice(f);
    }
    frontend_max_cycle_transfers_ = std::max(frontend_max_cycle_transfers_, frontend_cycle_transfers_);
    if (frontend_strict_ && frontend_cycle_transfers_ > VX_CFG_FETCH_WIDTH) std::abort();''')
s=change(s,'  void fetch_slice(uint32_t f) {','''  void fetch_slice(uint32_t f) {
    uint32_t transfers = 0;
    bool filled = false;
    auto accepted = [&]() {
      ++transfers; ++frontend_cycle_transfers_;
      frontend_max_slice_transfers_ = std::max(frontend_max_slice_transfers_, transfers);
      if (transfers > 1) ++frontend_dual_cycles_;
    };''')
s=change(s,'          line.valid = true;','          line.valid = true;\n          filled = true;')
s=change(s,'        if (emit) {\n          trace->log_once(false);','        if (emit) {\n          accepted();\n          trace->log_once(false);')
s=change(s,'if (!ibuf_queue_full_r_.at(trace->wid) && decode_latch.try_push(trace)) {','if ((!frontend_strict_ || transfers == 0) && !ibuf_queue_full_r_.at(trace->wid) && decode_latch.try_push(trace)) {')
s=change(s,'          ++line_hits_;','          ++line_hits_;\n          accepted();\n          frontend_fill_forward_ += filled;')
s=change(s,'  const bool early_pc_ = window_option("SIMX_FETCH_EARLY_PC");','''  const bool frontend_conservative_ = window_option("SIMX_FRONTEND_CONSERVATIVE");
  const bool frontend_strict_ = frontend_conservative_ || !window_option("SIMX_FRONTEND_LEGACY_PORTS");
  uint32_t frontend_cycle_transfers_ = 0, frontend_max_cycle_transfers_ = 0, frontend_max_slice_transfers_ = 0;
  uint64_t frontend_dual_cycles_ = 0, frontend_fill_forward_ = 0;
  const bool early_pc_ = window_option("SIMX_FETCH_EARLY_PC");''')
s=change(s,'<< " early_handoffs=" << early_handoffs_;','''<< " early_handoffs=" << early_handoffs_
            << " strict_ports=" << frontend_strict_ << " conservative=" << frontend_conservative_
            << " max_transfers=" << frontend_max_cycle_transfers_ << " max_slice_transfers=" << frontend_max_slice_transfers_
            << " dual_cycles=" << frontend_dual_cycles_ << " fill_forward=" << frontend_fill_forward_;''')
s=change(s,'if (trace->eop && (trace->instr_ptr->fcsr_writes() || trace->instr_ptr->fcsr_reads())) {','if ((trace->instr_ptr->fcsr_writes() || trace->instr_ptr->fcsr_reads())\n     && scoreboard_->commit_fcsr_packet(trace)) {')
p.write_text(s)
p=R/'scoreboard.h';s=p.read_text().replace('#include "instr_trace.h"','#include "instr_trace.h"\n#include "packet_completion.h"');s=change(s,'  void release_fcsr(instr_trace_t* trace);','  void release_fcsr(instr_trace_t* trace);\n  bool commit_fcsr_packet(instr_trace_t* trace);');s=change(s,'  bool flag_overlap_ = false;','  PacketCompletion fcsr_packets_;\n  bool flag_overlap_ = false;');p.write_text(s)
p=R/'scoreboard.cpp';s=p.read_text();s=change(s,'  owners_.clear();','  fcsr_packets_.reset();\n  owners_.clear();');s=change(s,'void Scoreboard::reserve_fcsr(instr_trace_t* trace) {','''bool Scoreboard::commit_fcsr_packet(instr_trace_t* trace) {
  return fcsr_packets_.complete(trace->wid, trace->uuid, trace->pid, trace->num_pkts);
}

void Scoreboard::reserve_fcsr(instr_trace_t* trace) {
  fcsr_packets_.reserve(trace->wid, trace->uuid);''');p.write_text(s)
(R/'packet_completion.h').write_bytes((HERE/'packet_completion.h').read_bytes())
(HERE/'results').mkdir(exist_ok=True)
(HERE/'results/initial_patch.json').write_text(json.dumps(dict(base='da55a516a48b49013724f697d3c12a48932b449f',checkout=str(ROOT),notes='v3 preserved; explicit frontend ports and packet-counted FCSR release'),indent=2))
print('Prepared isolated v4 source')
