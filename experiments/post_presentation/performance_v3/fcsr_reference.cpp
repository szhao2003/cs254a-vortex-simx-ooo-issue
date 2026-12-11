#include "Vfcsr_tracker.h"
#include "verilated.h"
#include <algorithm>
#include <array>
#include <cassert>
#include <iostream>
#include <random>
#include <vector>
#ifndef TEST_WARPS
#define TEST_WARPS 4
#endif
#ifndef TEST_SHARED
#define TEST_SHARED 1
#endif
struct Token { unsigned wid,r,w; bool c; };
int main(int argc,char**argv) {
  Verilated::commandArgs(argc,argv); Vfcsr_tracker d;
  std::mt19937 rng(47);std::vector<Token> live;
  const std::array<Token,10> kinds={{{0,0,0,false},{0,0,1,true},{0,2,1,true},
    {0,1,0,false},{0,2,0,false},{0,3,0,false},{0,1,1,false},
    {0,2,2,false},{0,3,3,false},{0,0,2,false}}};
  unsigned checks=0,simultaneous=0,saturated=0,peak_writers=0,peak_readers=0;
  auto ready=[&](Token q) {
    unsigned r[2]={},w[2]={},noncomm=0;
    for(auto t:live)if(t.wid==q.wid){for(unsigned b=0;b<2;++b){r[b]+=!!(t.r&(1u<<b));w[b]+=!!(t.w&(1u<<b));}noncomm+=!!(t.w&1)&&!t.c;}
    peak_writers=std::max(peak_writers,w[0]);peak_readers=std::max(peak_readers,std::max(r[0],r[1]));
    for(unsigned b=0;b<2;++b){unsigned mask=1u<<b;
      if((q.r&mask)&&(w[b]||r[b]>=16))return false;
      if(q.w&mask){if(r[b]||w[b]>=16)return false;if(w[b]&&!(TEST_SHARED&&b==0&&q.c&&!noncomm))return false;}}
    return true;
  };
  auto drive=[&](Token q,bool valid,int release) {
    d.clk=0;d.issue_wid=q.wid;d.issue_reads=q.r;d.issue_writes=q.w;d.issue_commutative=q.c;d.issue_valid=valid;
    d.release_valid=release>=0;
    Token old={};if(release>=0)old=live.at(release);
    d.release_wid=old.wid;d.release_reads=old.r;d.release_writes=old.w;d.release_commutative=old.c;
    d.eval();bool ref=ready(q);++checks;
    if(bool(d.issue_ready)!=ref){std::cerr<<"ready mismatch at check "<<checks<<"\n";std::abort();}
    if(valid&&!ref)++saturated;
    if(valid&&ref&&release>=0)++simultaneous;
    d.clk=1;d.eval();
    if(release>=0)live.erase(live.begin()+release);
    if(valid&&ref&&(q.r||q.w))live.push_back(q);
    d.clk=0;d.eval();
  };
  auto reset=[&](){d.reset=1;d.issue_valid=d.release_valid=0;d.clk=0;d.eval();d.clk=1;d.eval();d.clk=0;d.reset=0;d.eval();live.clear();};
  reset();
  // Reach reader capacity, check refusal, then release all reservations.
  for(unsigned w=0;w<TEST_WARPS;++w){for(int i=0;i<17;++i)drive({w,2,0,false},true,-1);}
  while(!live.empty())drive({0,0,0,false},false,0);
  // Shared writers reach the bound; serialized writers remain one deep.
  for(unsigned w=0;w<TEST_WARPS;++w){for(int i=0;i<17;++i)drive({w,0,1,true},true,-1);}
  while(!live.empty())drive({0,0,0,false},false,0);
  for(unsigned cycle=0;cycle<20000;++cycle){
    if(cycle==7000||cycle==15000)reset();
    Token q=kinds[rng()%kinds.size()];q.wid=rng()%TEST_WARPS;
    int release=(!live.empty()&&rng()%100<48)?int(rng()%live.size()):-1;
    drive(q,rng()%100<80,release);
    if(cycle%64==0)for(unsigned wid=0;wid<TEST_WARPS;++wid)for(auto t:kinds){t.wid=wid;drive(t,false,-1);}
  }
  while(!live.empty())drive({0,0,0,false},false,0);
  assert(peak_readers==16&&saturated&&simultaneous);
  assert(peak_writers==(TEST_SHARED?16u:1u));
  std::cout<<"PASSED checks="<<checks<<" simultaneous="<<simultaneous<<" blocked_offers="<<saturated<<" peak_readers="<<peak_readers<<" peak_writers="<<peak_writers<<"\n";
}
