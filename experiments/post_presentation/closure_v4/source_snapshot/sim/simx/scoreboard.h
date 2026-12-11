// Copyright © 2019-2023
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
// http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

#pragma once

#include "types.h"
#include "instr_trace.h"
#include "packet_completion.h"
#include <deque>
#include <array>
#include <unordered_map>
#include <vector>

namespace vortex {

// Tracks per-warp register reservations between issue and writeback.
class Scoreboard : public SimObject<Scoreboard> {
public:
  struct reg_use_t {
    RegType  reg_type;
    uint32_t reg_id;
    FUType   fu_type;
    OpType   op_type;
    uint64_t uuid;
  };

  Scoreboard(const SimContext& ctx, const char* name);
  ~Scoreboard();

  bool in_use(instr_trace_t* trace) const;

  std::vector<reg_use_t> get_uses(instr_trace_t* trace) const;

  void reserve(instr_trace_t* trace);

  // The destination is written to the register file the cycle after
  // commit and clears in the scoreboard the cycle after that; a dependent
  // instruction sees it free from then on.
  void release(instr_trace_t* trace);

  // Per-packet commit notifier. Returns true when every SIMD-split packet
  // for the instruction owning this destination register has committed
  // (i.e., when the caller should call release()). For non-split traces
  // (num_pkts==1) this returns true on the first call. Independent of the
  // dispatcher's `eop` flag — eop fires on the last DISPATCHED packet,
  // but cache responses may complete out of order, so we count COMMITS.
  bool commit_packet(instr_trace_t* trace);

  // FCSR fields (Instr::FCSR_*) the instruction writes: claimed at
  // issue, freed on the same schedule as a destination register once the
  // instruction's last packet commits.
  void reserve_fcsr(instr_trace_t* trace);
  void release_fcsr(instr_trace_t* trace);
  bool commit_fcsr_packet(instr_trace_t* trace);

protected:
  void on_reset();
  void on_tick();

private:
  static uint32_t get_reg_id(const RegOpd& reg, uint32_t wid) {
    return (wid << RegOpd::ID_BITS) | reg.id();
  }

  // A committed result is written back from the commit arbiter's output
  // register, and the issue stage reads a registered readiness.
  static constexpr uint32_t kReleaseDelay = 2;

  struct pending_release_t {
    uint32_t wid;
    RegOpd   reg;
    uint8_t  fcsr;
    uint64_t due;
    uint8_t reads = 0;
    bool commutative = false;
  };

  std::vector<std::vector<RegMask>> in_use_regs_;
  std::vector<uint8_t> in_use_fcsr_;
  PacketCompletion fcsr_packets_;
  bool flag_overlap_ = false;
  bool track_fcsr_ = false;
  static constexpr uint32_t kFcsrCountLimit = 16;
  mutable uint64_t fcsr_blocked_checks_ = 0;
  uint64_t shared_flag_reservations_ = 0;
  uint32_t peak_flag_writers_ = 0;
  std::vector<std::array<uint32_t, 2>> fcsr_readers_, fcsr_writers_;
  std::vector<uint32_t> noncomm_flags_;
  static bool commutative_flags(const instr_trace_t* trace);
  std::deque<pending_release_t> pending_releases_;
  std::unordered_map<uint32_t, instr_trace_t*> owners_;
  std::unordered_map<uint32_t, uint32_t> commit_counts_;

  friend class SimObject<Scoreboard>;
};

}
