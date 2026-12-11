#include "packet_completion.h"
#include <cassert>
#include <iostream>
int main(){PacketCompletion p;unsigned checks=0,releases=0,rejected=0;
 p.reserve(0,1);p.reserve(1,1);p.reserve(0,2);
 int order[]={7,3,0,5,1,6,2,4}; // EOP first; completion order deliberately scrambled.
 for(int i=0;i<8;++i){bool done=p.complete(0,1,order[i],8);assert(done==(i==7));releases+=done;++checks;
   if(i<3){bool other=p.complete(1,1,2-i,3);assert(other==(i==2));releases+=other;++checks;}}
 assert(p.complete(0,2,0,1));++releases;++checks;
 try{p.complete(0,2,0,1);assert(false);}catch(const std::runtime_error&){++rejected;}
 p.reserve(0,3);assert(!p.complete(0,3,0,2));
 try{p.complete(0,3,0,2);assert(false);}catch(const std::runtime_error&){++rejected;}
 try{p.complete(0,3,1,3);assert(false);}catch(const std::runtime_error&){++rejected;}
 assert(p.complete(0,3,1,2));++releases;
 p.reserve(0,4);p.reset();p.reserve(0,4);assert(p.complete(0,4,5,1));++releases;
 assert(releases==5&&rejected==3);
 std::cout<<"PASSED reordered_packet_checks="<<checks<<" releases="<<releases<<" invalid_sequences_rejected="<<rejected<<"\n";
}
