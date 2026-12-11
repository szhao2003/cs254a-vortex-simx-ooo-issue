// One frontend slice: two-entry fetch and decode staging, one transfer/cycle.
// I-cache tags/MSHRs, warp PCs/arbitration and full decode remain external.
module frontend_slice #(
  parameter integer WARPS=4,
  parameter integer LINE_REUSE=1,
  parameter integer EARLY=1,
  parameter integer REGISTER_FEEDBACK=1,
  parameter integer WB=(WARPS>1)?$clog2(WARPS):1
)(
  input wire clk,reset,invalidate,
  input wire fetch_valid,
  output wire fetch_ready,
  input wire [31:0] fetch_pc,
  input wire [WB-1:0] fetch_wid,
  output wire miss_valid,
  input wire miss_ready,
  output wire [31:0] miss_pc,
  output wire [WB-1:0] miss_wid,
  input wire req_ibuf_ready,rsp_ibuf_ready,
  input wire rsp_valid,
  output wire rsp_ready,
  input wire [31:0] rsp_pc,
  input wire [WB-1:0] rsp_wid,
  input wire [511:0] rsp_line,
  output wire decode_valid,
  input wire decode_ready,
  output wire [31:0] decode_pc,decode_word,
  output wire [WB-1:0] decode_wid,
  output wire decode_early,
  output wire handoff_valid,
  output wire [31:0] handoff_pc,
  output wire [WB-1:0] handoff_wid
);
  reg [31:0] fq_pc[0:1];reg [WB-1:0] fq_wid[0:1];
  reg fh,ft;reg [1:0] fc;
  reg [31:0] dq_pc[0:1],dq_word[0:1];reg [WB-1:0] dq_wid[0:1];reg dq_early[0:1];
  reg dh,dt;reg [1:0] dc;
  reg [511:0] line_data;reg [25:0] line_tag;reg line_valid;
  wire dpop=decode_valid&&decode_ready;
  wire room=(dc<2)||dpop;
  assign rsp_ready=room&&rsp_ibuf_ready;
  wire rfire=rsp_valid&&rsp_ready;
  wire old_hit=LINE_REUSE && line_valid && !invalidate && line_tag==fq_pc[fh][31:6];
  // A new fill may suppress a redundant miss, but cannot emit a second word.
  wire fill_hit=LINE_REUSE && rfire && rsp_pc[31:6]==fq_pc[fh][31:6];
  wire hit=old_hit||fill_hit;
  wire lfire=(fc!=0)&&hit&&!rfire&&room&&req_ibuf_ready;
  assign miss_valid=(fc!=0)&&!hit;
  assign miss_pc=fq_pc[fh];assign miss_wid=fq_wid[fh];
  wire fpop=lfire||(miss_valid&&miss_ready);
  assign fetch_ready=(fc<2)||fpop;
  wire fpush=fetch_valid&&fetch_ready;
  wire emit=rfire||lfire;
  wire [31:0] emit_pc=rfire?rsp_pc:fq_pc[fh];
  wire [WB-1:0] emit_wid=rfire?rsp_wid:fq_wid[fh];
  wire [31:0] emit_word=rfire?(rsp_line >> (rsp_pc[5:2]*32)):(line_data >> (fq_pc[fh][5:2]*32));
  function automatic sequential(input [31:0] code);
    reg [6:0] op,f7;reg [2:0] f3;
    begin
      op=code[6:0];f3=code[14:12];f7=code[31:25];sequential=0;
      case(op)
        7'h13,7'h33,7'h37,7'h17:sequential=1;
        7'h03:sequential=(f3<=2)||(f3==4)||(f3==5);
        7'h23:sequential=(f3<=2);
        7'h07,7'h27:sequential=(f3==2);
        7'h43,7'h47,7'h4b,7'h4f:sequential=(code[26:25]==0);
        7'h53:case(f7)
          0,4,8,12,16,20,44,80,112,120:sequential=1;
          96,104:sequential=(code[24:20]<=1);
          default:sequential=0;
        endcase
        default:sequential=0;
      endcase
    end
  endfunction
  wire seq=EARLY && sequential(emit_word);
  reg hvalid;reg [31:0] hpc;reg [WB-1:0] hwid;
  assign handoff_valid=REGISTER_FEEDBACK?hvalid:(emit&&seq);
  assign handoff_pc=REGISTER_FEEDBACK?hpc:(emit_pc+32'd4);
  assign handoff_wid=REGISTER_FEEDBACK?hwid:emit_wid;
  assign decode_valid=(dc!=0);assign decode_pc=dq_pc[dh];assign decode_word=dq_word[dh];
  assign decode_wid=dq_wid[dh];assign decode_early=dq_early[dh];
  always @(posedge clk) begin
    if(reset)begin fh<=0;ft<=0;fc<=0;dh<=0;dt<=0;dc<=0;line_valid<=0;hvalid<=0;end
    else begin
      case({fpush,fpop})2'b10:fc<=fc+1'b1;2'b01:fc<=fc-1'b1;default:;endcase
      if(fpop)fh<=!fh;
      if(fpush)begin fq_pc[ft]<=fetch_pc;fq_wid[ft]<=fetch_wid;ft<=!ft;end
      case({emit,dpop})2'b10:dc<=dc+1'b1;2'b01:dc<=dc-1'b1;default:;endcase
      if(dpop)dh<=!dh;
      if(emit)begin dq_pc[dt]<=emit_pc;dq_word[dt]<=emit_word;dq_wid[dt]<=emit_wid;dq_early[dt]<=seq;dt<=!dt;end
      if(invalidate)line_valid<=0;
      if(LINE_REUSE&&rfire)begin line_valid<=1;line_data<=rsp_line;line_tag<=rsp_pc[31:6];end
      hvalid<=emit&&seq;
      if(emit&&seq)begin hpc<=emit_pc+32'd4;hwid<=emit_wid;end
    end
  end
endmodule
