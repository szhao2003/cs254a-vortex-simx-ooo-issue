"""Measure a five-entry reconstruction of the initial encode/compare update."""
from pathlib import Path
HERE=Path(__file__).resolve().parent
STUDY=HERE.parent
source=(STUDY/'issue_window_bounded.sv').read_text()
start=source.index('    always_ff @(posedge clk) begin')
source=source[:start]+'''    always_ff @(posedge clk) begin
        if (reset) begin
            occupancy <= 0;
        end else begin
            occupancy <= occupancy + {2'b0, push} - {2'b0, pop};
            for (int i = 0; i < CAPACITY; i++) begin
                if (push && i == int'(occupancy) - int'(pop))
                    entries[i] <= {push_kind, push_mask, push_regs};
                else if (pop && i >= int'(selected_index) && i < CAPACITY - 1)
                    entries[i] <= entries[(i + 1) % CAPACITY];
            end
        end
    end
endmodule
'''
(HERE/'issue_window_initial_style.sv').write_text(source)
template=(STUDY/'run_capacity_rtl.py').read_text()
template=template.replace('HERE = Path(__file__).resolve().parent','HERE = Path(__file__).resolve().parents[1]')
template=template.replace("RESULT = HERE / 'results/rtl_capacity'", "RESULT = HERE / 'review_v2/results/rtl_initial_style'")
template=template.replace("'issue_window_bounded.sv'", "'review_v2/issue_window_initial_style.sv'")
template=template.replace('((4, 2), (5, 1), (5, 2), (5, 5))','((5, 5),)')
exec(compile(template,str(__file__),'exec'),{'__file__':str(__file__),'__name__':'__main__'})
