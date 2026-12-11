read_liberty {/home/zhao2003/cs254a_project3/rtl_tools/NangateOpenCellLibrary_typical.lib}
read_verilog {/mnt/d/A Course UCLA/CS 254A/Project/Checkpoint_Repository/experiments/post_presentation/review_v2/results/rtl_cached_bounded/capacity5-scan3/mapped-0.v}
link_design issue_window
create_clock -name clk -period 2.0 [get_ports clk]
set_input_delay -clock clk 0.1 [get_ports {reset push_valid push_regs* push_mask* push_kind* entry_ready* accept}]
set_output_delay -clock clk 0.1 [all_outputs]
set_load 0.005 [all_outputs]
report_checks -path_delay max -digits 4
report_checks -path_delay max -group_count 5 -fields {capacitance slew input_pin net} -digits 4 > {/mnt/d/A Course UCLA/CS 254A/Project/Checkpoint_Repository/experiments/post_presentation/review_v2/results/rtl_cached_bounded/capacity5-scan3/critical-0.rpt}
exit
