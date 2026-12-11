#pragma once
#include <cstdint>
#include <map>
#include <set>
#include <stdexcept>
#include <utility>

// One reservation per instruction, independent of destination register and EOP.
// Packet count is learned at commit, after the dispatcher has split the mask.
class PacketCompletion {
  struct State { uint32_t expected=0; std::set<int> seen; };
  std::map<std::pair<uint32_t,uint64_t>,State> live_;
public:
  void reset() { live_.clear(); }
  void reserve(uint32_t wid,uint64_t uuid) {
    if (!live_.emplace(std::make_pair(wid,uuid),State{}).second)
      throw std::runtime_error("duplicate FCSR reservation");
  }
  bool complete(uint32_t wid,uint64_t uuid,int pid,uint32_t count) {
    auto it=live_.find({wid,uuid});
    if(it==live_.end()||!count) throw std::runtime_error("unreserved FCSR packet");
    auto& s=it->second;
    if(s.expected&&s.expected!=count) throw std::runtime_error("FCSR packet count changed");
    s.expected=count;
    if(!s.seen.insert(pid).second||s.seen.size()>count) throw std::runtime_error("duplicate FCSR packet");
    if(s.seen.size()!=count)return false;
    live_.erase(it);return true;
  }
};
