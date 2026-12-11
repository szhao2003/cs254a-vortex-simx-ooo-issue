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

#include "scoreboard.h"
#include <algorithm>
#include <cstdlib>
#include <cstring>
#include <iostream>

using namespace vortex;

Scoreboard::Scoreboard(const SimContext& ctx, const char* name)
  : SimObject<Scoreboard>(ctx, name)
  , in_use_regs_(VX_CFG_NUM_WARPS)
  , in_use_fcsr_(VX_CFG_NUM_WARPS, 0) {
  for (auto& in_use_reg : in_use_regs_) {
    in_use_reg.resize((int)RegType::Count);
  }
  const char* option = std::getenv("SIMX_FCSR_OVERLAP");
  flag_overlap_ = option && std::strcmp(option, "1") == 0;
  const char* serial = std::getenv("SIMX_FCSR_SERIAL_READERS");
  track_fcsr_ = flag_overlap_ || (serial && std::strcmp(serial,"1") == 0);
  fcsr_readers_.resize(VX_CFG_NUM_WARPS);
  fcsr_writers_.resize(VX_CFG_NUM_WARPS);
  noncomm_flags_.resize(VX_CFG_NUM_WARPS);
  this->on_reset();
}

Scoreboard::~Scoreboard() {
  const char* stats = std::getenv("SIMX_OOO_STATS");
  if (stats && std::strcmp(stats,"1") == 0)
    std::cout << std::dec << "FCSR_STATS overlap=" << flag_overlap_
              << " track_readers=" << track_fcsr_
              << " blocked_checks=" << fcsr_blocked_checks_
              << " shared_reservations=" << shared_flag_reservations_
              << " peak_flag_writers=" << peak_flag_writers_ << std::endl;
}

void Scoreboard::on_reset() {
  for (auto& in_use_reg : in_use_regs_) {
    for (auto& mask : in_use_reg) {
      mask.reset();
    }
  }
  std::fill(in_use_fcsr_.begin(), in_use_fcsr_.end(), 0);
  std::fill(fcsr_readers_.begin(), fcsr_readers_.end(), std::array<uint32_t,2>{});
  std::fill(fcsr_writers_.begin(), fcsr_writers_.end(), std::array<uint32_t,2>{});
  std::fill(noncomm_flags_.begin(), noncomm_flags_.end(), 0);
  fcsr_blocked_checks_ = shared_flag_reservations_ = peak_flag_writers_ = 0;
  fcsr_packets_.reset();
  owners_.clear();
  commit_counts_.clear();
  pending_releases_.clear();
}

void Scoreboard::on_tick() {
  uint64_t now = SimPlatform::instance().cycles();
  while (!pending_releases_.empty() && pending_releases_.front().due <= now) {
    auto& r = pending_releases_.front();
    if (track_fcsr_ && (r.fcsr || r.reads)) {
      for (unsigned bit=0; bit<2; ++bit) {
        if (r.reads & (1u<<bit)) { assert(fcsr_readers_[r.wid][bit]); --fcsr_readers_[r.wid][bit]; }
        if (r.fcsr & (1u<<bit)) { assert(fcsr_writers_[r.wid][bit]); --fcsr_writers_[r.wid][bit]; }
      }
      if ((r.fcsr & Instr::FCSR_FFLAGS) && !r.commutative) {
        assert(noncomm_flags_[r.wid]); --noncomm_flags_[r.wid];
      }
    } else if (r.fcsr != 0) {
      in_use_fcsr_.at(r.wid) &= ~r.fcsr;
    } else {
      owners_.erase(get_reg_id(r.reg, r.wid));
      in_use_regs_.at(r.wid).at((int)r.reg.type).reset(r.reg.idx);
    }
    pending_releases_.pop_front();
  }
  if (pending_releases_.empty()) {
    this->tick_sleep();
  }
}

bool Scoreboard::in_use(instr_trace_t* trace) const {
  auto& instr = *trace->instr_ptr;
  if (track_fcsr_) {
    for (unsigned bit=0; bit<2; ++bit) {
      const auto mask = 1u<<bit;
      if (((instr.fcsr_reads() & mask) && fcsr_readers_[trace->wid][bit] >= kFcsrCountLimit)
       || ((instr.fcsr_writes() & mask) && fcsr_writers_[trace->wid][bit] >= kFcsrCountLimit)) {
        ++fcsr_blocked_checks_; return true;
      }
      if ((instr.fcsr_reads() & mask) && fcsr_writers_[trace->wid][bit]) { ++fcsr_blocked_checks_; return true; }
      if (instr.fcsr_writes() & mask) {
        if (fcsr_readers_[trace->wid][bit]) { ++fcsr_blocked_checks_; return true; }
        const bool shared_or = flag_overlap_ && mask == Instr::FCSR_FFLAGS && commutative_flags(trace)
                            && noncomm_flags_[trace->wid] == 0;
        if (fcsr_writers_[trace->wid][bit] && !shared_or) { ++fcsr_blocked_checks_; return true; }
      }
    }
  } else if (in_use_fcsr_.at(trace->wid) & (instr.fcsr_reads() | instr.fcsr_writes())) {
    ++fcsr_blocked_checks_;
    return true;
  }
  if (trace->wb) {
    assert(trace->dst_reg.type != RegType::None);
    if (in_use_regs_.at(trace->wid).at((int)trace->dst_reg.type).test(trace->dst_reg.idx)) {
      return true;
    }
  }
  for (uint32_t i = 0; i < trace->src_regs.size(); ++i) {
    if (trace->src_regs[i].type != RegType::None) {
      if (in_use_regs_.at(trace->wid).at((int)trace->src_regs[i].type).test(trace->src_regs[i].idx)) {
        return true;
      }
    }
  }
  return false;
}

std::vector<Scoreboard::reg_use_t> Scoreboard::get_uses(instr_trace_t* trace) const {
  std::vector<reg_use_t> out;
  if (trace->wb) {
    assert(trace->dst_reg.type != RegType::None);
    if (in_use_regs_.at(trace->wid).at((int)trace->dst_reg.type).test(trace->dst_reg.idx)) {
      uint32_t reg_id = get_reg_id(trace->dst_reg, trace->wid);
      auto owner = owners_.at(reg_id);
      out.push_back({trace->dst_reg.type, trace->dst_reg.idx, owner->fu_type, owner->op_type, owner->uuid});
    }
  }
  for (uint32_t i = 0; i < trace->src_regs.size(); ++i) {
    if (trace->src_regs[i].type != RegType::None) {
      if (in_use_regs_.at(trace->wid).at((int)trace->src_regs[i].type).test(trace->src_regs[i].idx)) {
        uint32_t reg_id = get_reg_id(trace->src_regs[i], trace->wid);
        auto owner = owners_.at(reg_id);
        out.push_back({trace->src_regs[i].type, trace->src_regs[i].idx, owner->fu_type, owner->op_type, owner->uuid});
      }
    }
  }
  return out;
}

void Scoreboard::reserve(instr_trace_t* trace) {
  uint32_t reg_id = get_reg_id(trace->dst_reg, trace->wid);
  assert(trace->wb);
  in_use_regs_.at(trace->wid).at((int)trace->dst_reg.type).set(trace->dst_reg.idx);
  assert(owners_.count(reg_id) == 0);
  owners_[reg_id] = trace;
}

void Scoreboard::release(instr_trace_t* trace) {
  uint32_t reg_id = get_reg_id(trace->dst_reg, trace->wid);
  assert(trace->wb);
  assert(in_use_regs_.at(trace->wid).at((int)trace->dst_reg.type).test(trace->dst_reg.idx));
  assert(owners_.count(reg_id) != 0);
  commit_counts_.erase(reg_id);
  pending_releases_.push_back({trace->wid, trace->dst_reg, 0,
                               SimPlatform::instance().cycles() + kReleaseDelay});
  this->tick_wake();
}

bool Scoreboard::commutative_flags(const instr_trace_t* trace) {
  const auto& instr = *trace->instr_ptr;
  return std::holds_alternative<FpuType>(trace->op_type)
      && !instr.is_macro_op() && !instr.is_wstall() && !instr.get_issue_yield()
      && instr.get_fu_lock() == instr.get_fu_unlock()
      && !(instr.fcsr_reads() & ~Instr::FCSR_FRM)
      && instr.fcsr_writes() == Instr::FCSR_FFLAGS;
}

bool Scoreboard::commit_fcsr_packet(instr_trace_t* trace) {
  return fcsr_packets_.complete(trace->wid, trace->fcsr_id, trace->pid, trace->num_pkts);
}

void Scoreboard::reserve_fcsr(instr_trace_t* trace) {
  fcsr_packets_.reserve(trace->wid, trace->fcsr_id);
  uint8_t fields = trace->instr_ptr->fcsr_writes();
  if (track_fcsr_) {
    if ((fields & Instr::FCSR_FFLAGS) && fcsr_writers_[trace->wid][0]) ++shared_flag_reservations_;
    for (unsigned bit=0; bit<2; ++bit) {
      if (trace->instr_ptr->fcsr_reads() & (1u<<bit)) ++fcsr_readers_[trace->wid][bit];
      if (fields & (1u<<bit)) ++fcsr_writers_[trace->wid][bit];
    }
    peak_flag_writers_ = std::max(peak_flag_writers_, fcsr_writers_[trace->wid][0]);
    if ((fields & Instr::FCSR_FFLAGS) && !commutative_flags(trace)) ++noncomm_flags_[trace->wid];
    return;
  }
  if (!fields) return;
  assert((in_use_fcsr_.at(trace->wid) & fields) == 0);
  in_use_fcsr_.at(trace->wid) |= fields;
}

void Scoreboard::release_fcsr(instr_trace_t* trace) {
  uint8_t fields = trace->instr_ptr->fcsr_writes();
  if (track_fcsr_) {
    pending_releases_.push_back({trace->wid, {RegType::None,0}, fields,
        SimPlatform::instance().cycles() + kReleaseDelay,
        trace->instr_ptr->fcsr_reads(), commutative_flags(trace)});
    this->tick_wake();
    return;
  }
  if (!fields) return;
  assert((in_use_fcsr_.at(trace->wid) & fields) == fields);
  pending_releases_.push_back({trace->wid, {RegType::None, 0}, fields,
                               SimPlatform::instance().cycles() + kReleaseDelay});
  this->tick_wake();
}

bool Scoreboard::commit_packet(instr_trace_t* trace) {
  uint32_t reg_id = get_reg_id(trace->dst_reg, trace->wid);
  auto& n = commit_counts_[reg_id];
  ++n;
  if (n >= trace->num_pkts) {
    // All packets committed; release() will erase the counter entry.
    return true;
  }
  return false;
}
