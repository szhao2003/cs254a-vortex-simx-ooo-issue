#include "Vfrontend_slice.h"
#include "verilated.h"
#include <array>
#include <cassert>
#include <deque>
#include <iostream>
#include <random>
#ifndef TEST_LINE
#define TEST_LINE 1
#define TEST_EARLY 1
#define TEST_REGISTER 1
#define TEST_WARPS 4
#endif
struct Entry {uint32_t pc,wid,word=0;bool early=false;};
bool seq(uint32_t c){auto op=c&127,f=(c>>12)&7;
 switch(op){case 0x13:case 0x33:case 0x37:case 0x17:return true;
 case 3:return f<=2||f==4||f==5;case 0x23:return f<=2;case 7:case 0x27:return f==2;
 case 0x43:case 0x47:case 0x4b:case 0x4f:return ((c>>25)&3)==0;
 case 0x53:switch(c>>25){case 0:case 4:case 8:case 12:case 16:case 20:case 44:case 80:case 112:case 120:return true;case 96:case 104:return ((c>>20)&31)<=1;default:return false;}
 default:return false;}}
int main(int argc,char**argv){Verilated::commandArgs(argc,argv);Vfrontend_slice d;std::mt19937 g(29);
 std::deque<Entry> fq,dq;std::array<uint32_t,16> line{};uint32_t tag=0;bool valid=false,hv=false;Entry h{};
 unsigned transfers=0,hits=0,fills=0,feedback=0,stalls=0,checks=0;
 auto reset=[&](){d.clk=0;d.reset=1;d.fetch_valid=d.rsp_valid=0;d.eval();d.clk=1;d.eval();d.clk=0;d.reset=0;d.eval();fq.clear();dq.clear();valid=hv=false;};reset();
 for(unsigned cycle=0;cycle<12000;++cycle){if(cycle==4000||cycle==8000)reset();
  d.clk=0;d.invalidate=(g()%37==0);d.fetch_valid=(g()%100<75);d.fetch_pc=0x1000+(g()%4)*64+(g()%16)*4;d.fetch_wid=g()%TEST_WARPS;
  d.rsp_valid=(g()%100<45);d.rsp_pc=0x1000+(g()%4)*64+(g()%16)*4;d.rsp_wid=g()%TEST_WARPS;d.req_ibuf_ready=g()%100<72;d.rsp_ibuf_ready=g()%100<72;d.miss_ready=g()%100<65;d.decode_ready=g()%100<64;
  std::array<uint32_t,16> payload{};
  for(unsigned i=0;i<16;++i){uint32_t choices[]={0x13,0x33,0x63,0x73,0xf,0x6f,0x2007,0x2027,0x53,0x43,0x60000053,0x68100053};payload[i]=choices[(g()+i)%12];d.rsp_line[i]=payload[i];}
  bool dpop=!dq.empty()&&d.decode_ready,room=dq.size()<2||dpop,rr=room&&d.rsp_ibuf_ready,rf=d.rsp_valid&&rr;
  bool old=TEST_LINE&&valid&&!d.invalidate&&!fq.empty()&&tag==(fq.front().pc>>6);
  bool fresh=TEST_LINE&&rf&&!fq.empty()&&(uint32_t(d.rsp_pc)>>6)==(fq.front().pc>>6);
  bool hit=old||fresh,lf=!fq.empty()&&hit&&!rf&&room&&d.req_ibuf_ready;
  bool mv=!fq.empty()&&!hit,fp=lf||(mv&&d.miss_ready),fr=fq.size()<2||fp;
  Entry emitted{};bool emit=rf||lf;
  if(emit){emitted=rf?Entry{d.rsp_pc,d.rsp_wid,payload[(d.rsp_pc>>2)&15],false}:Entry{fq.front().pc,fq.front().wid,line[(fq.front().pc>>2)&15],false};emitted.early=TEST_EARLY&&seq(emitted.word);}
  d.eval();++checks;
  auto check=[&](bool ok){if(!ok){std::cerr<<"mismatch cycle="<<cycle<<"\n";std::abort();}};
  check(bool(d.fetch_ready)==fr&&bool(d.rsp_ready)==rr&&bool(d.miss_valid)==mv&&bool(d.decode_valid)==!dq.empty());
  if(mv)check(d.miss_pc==fq.front().pc&&d.miss_wid==fq.front().wid);
  if(!dq.empty())check(d.decode_pc==dq.front().pc&&d.decode_word==dq.front().word&&d.decode_wid==dq.front().wid&&bool(d.decode_early)==dq.front().early);
  bool hand=TEST_REGISTER?hv:(emit&&emitted.early);Entry handentry=TEST_REGISTER?h:emitted;
  check(bool(d.handoff_valid)==hand);if(hand){check(d.handoff_pc==handentry.pc+4&&d.handoff_wid==handentry.wid);++feedback;}
  if(d.fetch_valid&&!fr)++stalls;
  d.clk=1;d.eval();d.clk=0;
  if(dpop)dq.pop_front();if(emit)dq.push_back(emitted);
  if(fp)fq.pop_front();if(d.fetch_valid&&fr)fq.push_back({d.fetch_pc,d.fetch_wid});
  if(d.invalidate)valid=false;if(TEST_LINE&&rf){valid=true;tag=d.rsp_pc>>6;line=payload;}
  hv=emit&&emitted.early;h=emitted;
  transfers+=emit;hits+=lf;fills+=rf;
  assert(fq.size()<=2&&dq.size()<=2);
 }
 assert(transfers>100&&fills>100&&stalls>100);if(TEST_LINE)assert(hits>50);if(TEST_EARLY)assert(feedback>100);else assert(feedback==0);
 std::cout<<"PASSED checks="<<checks<<" transfers="<<transfers<<" hits="<<hits<<" responses="<<fills<<" feedback="<<feedback<<" blocked_fetches="<<stalls<<"\n";
}
