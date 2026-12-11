module width_probe;
 initial begin
  $display("WIDTH ibuffer=%0d scoreboard=%0d register_ids=%0d special_ids=%0d", $bits(VX_gpu_pkg::ibuffer_t), $bits(VX_gpu_pkg::scoreboard_t), VX_gpu_pkg::NUM_REGS, VX_gpu_pkg::NUM_XREGS);
  $finish;
 end
endmodule
