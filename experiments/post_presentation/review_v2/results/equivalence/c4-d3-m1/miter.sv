module issue_window (
 input wire clk, reset, push_valid, accept,
 input wire [23:0] push_regs,
 input wire [3:0] push_mask,
 input wire [1:0] push_kind,
 input wire [3:0] entry_ready,
 output wire push_ready, selected_valid,
 output wire [1:0] selected_index,
 output wire [23:0] selected_regs,
 output wire [3:0] selected_mask,
 output wire [1:0] selected_kind,
 output wire [2:0] occupancy,
 output wire match
);
 localparam CAPACITY=4;
 wire cr, cv; wire [1:0] ci;
 wire [23:0] cg; wire [3:0] cm; wire [1:0] ck; wire [2:0] cn;
 wire [CAPACITY*30-1:0] dq,cq;
 wire [CAPACITY*CAPACITY-1:0] dd,cd;
 issue_direct direct(.clk,.reset,.push_valid,.accept,.push_regs,.push_mask,.push_kind,.entry_ready,
   .push_ready,.selected_valid,.selected_index,.selected_regs,.selected_mask,.selected_kind,.occupancy,
   .queue_state(dq),.dependency_state(dd));
 issue_cached cached(.clk,.reset,.push_valid,.accept,.push_regs,.push_mask,.push_kind,.entry_ready,
   .push_ready(cr),.selected_valid(cv),.selected_index(ci),.selected_regs(cg),.selected_mask(cm),.selected_kind(ck),.occupancy(cn),
   .queue_state(cq),.dependency_state(cd));
 function automatic conflict(input [23:0] old, input [23:0] young);
   reg raw_h,war_h,waw_h;
   begin
     raw_h=0; war_h=0;
     for(integer s=0;s<3;s=s+1) begin
       raw_h=raw_h || (old[23:18]!=0 && old[23:18]==young[s*6+:6]);
       war_h=war_h || (young[23:18]!=0 && young[23:18]==old[s*6+:6]);
     end
     waw_h=young[23:18]!=0 && young[23:18]==old[23:18];
     conflict=raw_h || war_h || waw_h;
   end
 endfunction
 reg past_valid=0;
 always @(posedge clk) begin
   past_valid<=1;
`ifdef FORMAL
   if(!past_valid) assume(reset);
`endif
 end
 wire [CAPACITY-1:0] queue_equal;
 wire [CAPACITY*CAPACITY-1:0] cache_equal;
 for(genvar r=0;r<CAPACITY;r++) begin : invariants
   assign queue_equal[r] = (r>=occupancy) || dq[r*30+:30]==cq[r*30+:30];
   for(genvar c=0;c<CAPACITY;c++) begin : column
     assign cache_equal[r*CAPACITY+c]=(r>=occupancy || c>=r) ||
       cd[r*CAPACITY+c]==conflict(cq[c*30+:24],cq[r*30+:24]);
   end
 end
 assign match=(!past_valid) || (occupancy<=CAPACITY && occupancy==cn && push_ready==cr && selected_valid==cv
   && (!selected_valid || (selected_index==ci && selected_regs==cg && selected_mask==cm && selected_kind==ck))
   && (&queue_equal) && (&cache_equal));
`ifdef FORMAL
 always @* if(past_valid) begin
   assert(occupancy<=CAPACITY);
   assert(occupancy==cn);
   assert(push_ready==cr);
   assert(selected_valid==cv);
   if(selected_valid) begin
     assert(selected_index==ci);
     assert(selected_regs==cg);
     assert(selected_mask==cm);
     assert(selected_kind==ck);
   end
   assert(&queue_equal);
   assert(&cache_equal);
 end
`endif
endmodule
