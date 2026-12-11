#include "Vissue_window.h"
#include "verilated.h"
#include <cassert>
#include <iostream>
#include <random>
#include <vector>
#ifndef TEST_CAPACITY
#define TEST_CAPACITY 5
#define TEST_OOO 1
#define TEST_EXPANDED 1
#endif
struct Entry {uint32_t regs,mask,kind,r,w;};
bool reads(uint32_t regs,unsigned id){return id&&((regs&63)==id||((regs>>6)&63)==id||((regs>>12)&63)==id);}
bool conflict(Entry a,Entry b){unsigned ad=(a.regs>>18)&63,bd=(b.regs>>18)&63;
 return reads(b.regs,ad)||reads(a.regs,bd)||(ad&&ad==bd)||(a.w&b.r)||(a.r&b.w)||((a.w&b.w)&&!(a.kind==2&&b.kind==2))||(b.kind==1&&(a.kind==1||a.kind==3));}
int main(int argc,char**argv){Verilated::commandArgs(argc,argv);Vissue_window d;std::vector<Entry> q;std::mt19937 g(101);unsigned checks=0,pop_push=0,fp=0,load=0,full=0;
 auto reset=[&](){d.reset=1;d.clk=0;d.eval();d.clk=1;d.eval();d.clk=0;d.reset=0;d.eval();q.clear();};reset();
 for(unsigned t=0;t<18000;++t){if(t==6000||t==12000)reset();Entry in{g()&0xffffff,g()&15,g()%5,0,0};
  if(in.kind==2){in.r=(g()%2)*2;in.w=g()%2;}else if(in.kind==4){in.r=g()%4;in.w=g()%4;}
  d.clk=0;d.push_valid=g()%100<78;d.accept=g()%100<73;d.entry_ready=g()&((1u<<TEST_CAPACITY)-1);d.push_regs=in.regs;d.push_mask=in.mask;d.push_kind=in.kind;d.push_fcsr_reads=in.r;d.push_fcsr_writes=in.w;
  int selected=-1;
  for(unsigned i=0;i<q.size();++i){bool ok=(d.entry_ready>>i)&1;
   if(i){ok=ok&&TEST_OOO&&(q[i].kind==0||(TEST_EXPANDED&&(q[i].kind==1||q[i].kind==2)));
    for(unsigned j=0;j<i&&ok;++j)ok=(q[j].kind==0||q[j].kind==1||(TEST_EXPANDED&&q[j].kind==2))&&!conflict(q[j],q[i]);}
   if(ok){selected=i;break;}}
  d.eval();++checks;assert(d.occupancy==q.size());assert(bool(d.selected_valid)==(selected>=0));
  if(selected>=0){auto e=q[selected];assert(d.selected_index==selected&&d.selected_regs==e.regs&&d.selected_mask==e.mask&&d.selected_kind==e.kind&&d.selected_fcsr_reads==e.r&&d.selected_fcsr_writes==e.w);}
  bool pop=selected>=0&&d.accept,ready=q.size()<TEST_CAPACITY||pop,push=d.push_valid&&ready;assert(bool(d.push_ready)==ready);
  full+=q.size()==TEST_CAPACITY;pop_push+=pop&&push;
  if(pop&&selected>0){fp+=q[selected].kind==2;load+=q[selected].kind==1;}
  d.clk=1;d.eval();d.clk=0;
  if(pop)q.erase(q.begin()+selected);if(push)q.push_back(in);
 }
 assert(full&&pop_push);if(TEST_OOO&&TEST_EXPANDED)assert(fp&&load);else assert(!fp&&!load);
 std::cout<<"PASSED checks="<<checks<<" simultaneous="<<pop_push<<" full_cycles="<<full<<" fp_bypasses="<<fp<<" load_bypasses="<<load<<"\n";
}
