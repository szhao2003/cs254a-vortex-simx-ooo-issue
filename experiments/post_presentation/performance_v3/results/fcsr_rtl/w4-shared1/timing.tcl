read_liberty {/home/zhao2003/cs254a_project3/rtl_tools/NangateOpenCellLibrary_typical.lib}
read_verilog {/mnt/d/A Course UCLA/CS 254A/Project/Checkpoint_Repository/experiments/post_presentation/performance_v3/results/fcsr_rtl/w4-shared1/mapped.v}
link_design fcsr_tracker
create_clock -name clk -period 2.0 [get_ports clk]
set_input_delay -clock clk 0.1 [get_ports {reset issue_valid issue_wid* issue_reads* issue_writes* issue_commutative release_*}]
set_output_delay -clock clk 0.1 [all_outputs]
set_load 0.005 [all_outputs]
report_checks -path_delay max -digits 4
report_checks -path_delay max -group_count 5 -digits 4 > critical.rpt
exit
