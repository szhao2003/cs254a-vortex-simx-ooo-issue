// Local FCSR reservation controller, not an integrated GPU/FPU implementation.
// Release inputs arrive at the registered-readiness boundary (the caller owns
// commit/packet accounting and the two-cycle release delay used by SimX).
module fcsr_tracker #(
  parameter integer WARPS = 4,
  parameter integer SHARED = 1,
  parameter integer LIMIT = 16,
  parameter integer WB = (WARPS > 1) ? $clog2(WARPS) : 1,
  parameter integer CB = $clog2(LIMIT+1)
)(
  input wire clk, reset,
  input wire issue_valid,
  input wire [WB-1:0] issue_wid,
  input wire [1:0] issue_reads, issue_writes,
  input wire issue_commutative,
  output reg issue_ready,
  input wire release_valid,
  input wire [WB-1:0] release_wid,
  input wire [1:0] release_reads, release_writes,
  input wire release_commutative
);
  reg [CB-1:0] readers_ff [0:WARPS-1];
  reg [CB-1:0] readers_rm [0:WARPS-1];
  reg writer_rm [0:WARPS-1];
  // A noncommutative writer cannot coexist with any other flag writer.
  reg exclusive_ff [0:WARPS-1];
  localparam integer FWB = SHARED ? CB : 1;
  reg [FWB-1:0] writers_ff [0:WARPS-1];
  wire take = issue_valid && issue_ready;
  integer w;
  always @* begin
    issue_ready = 1'b0;
    if (issue_wid < WARPS) begin
      issue_ready = 1'b1;
      if (issue_reads[0] && (writers_ff[issue_wid] != 0 || readers_ff[issue_wid] >= LIMIT)) issue_ready=1'b0;
      if (issue_reads[1] && (writer_rm[issue_wid] || readers_rm[issue_wid] >= LIMIT)) issue_ready=1'b0;
      if (issue_writes[0]) begin
        if (readers_ff[issue_wid] != 0 || writers_ff[issue_wid] >= LIMIT) issue_ready=1'b0;
        if (writers_ff[issue_wid] != 0 && !(SHARED && issue_commutative && !exclusive_ff[issue_wid])) issue_ready=1'b0;
      end
      if (issue_writes[1] && (readers_rm[issue_wid] != 0 || writer_rm[issue_wid])) issue_ready=1'b0;
    end
  end
  always @(posedge clk) begin
    if (reset) begin
      for (w=0; w<WARPS; w=w+1) begin
        readers_ff[w]<=0; readers_rm[w]<=0; writers_ff[w]<=0;
        writer_rm[w]<=0; exclusive_ff[w]<=0;
      end
    end else begin
      for (w=0; w<WARPS; w=w+1) begin
        case ({take && issue_wid==w && issue_reads[0],release_valid && release_wid==w && release_reads[0]})
          2'b10: readers_ff[w]<=readers_ff[w]+1'b1;
          2'b01: readers_ff[w]<=readers_ff[w]-1'b1;
          default: ;
        endcase
        case ({take && issue_wid==w && issue_reads[1],release_valid && release_wid==w && release_reads[1]})
          2'b10: readers_rm[w]<=readers_rm[w]+1'b1;
          2'b01: readers_rm[w]<=readers_rm[w]-1'b1;
          default: ;
        endcase
        case ({take && issue_wid==w && issue_writes[0],release_valid && release_wid==w && release_writes[0]})
          2'b10: writers_ff[w]<=writers_ff[w]+1'b1;
          2'b01: writers_ff[w]<=writers_ff[w]-1'b1;
          default: ;
        endcase
        if (release_valid && release_wid==w && release_writes[1]) writer_rm[w]<=1'b0;
        if (take && issue_wid==w && issue_writes[1]) writer_rm[w]<=1'b1;
        if (release_valid && release_wid==w && release_writes[0] && !release_commutative) exclusive_ff[w]<=1'b0;
        if (take && issue_wid==w && issue_writes[0] && !issue_commutative) exclusive_ff[w]<=1'b1;
      end
    end
  end
endmodule
