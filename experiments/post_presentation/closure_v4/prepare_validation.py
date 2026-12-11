"""Reuse the directed fixtures, without changing the v3 evidence or runner."""
from pathlib import Path
HERE=Path(__file__).resolve().parent;OLD=HERE.parent/'performance_v3'
(HERE/'fcsr_kernel.cpp').write_bytes((OLD/'fcsr_kernel.cpp').read_bytes())
text=(OLD/'check_flags.py').read_text().replace('vortex_perf_20261210','vortex_closure_20261210').replace("'results/fcsr_validated'","'results/fcsr_validated'")
text=text.replace("HERE/('results/fcsr_validated' if options.final else 'results/fcsr_diagnostics')", "HERE/('results/'+os.environ.get('V4_VALIDATION_KIND','fcsr_validated') if options.final else 'results/fcsr_diagnostics')")
(HERE/'check_flags.py').write_text(text)
text=(OLD/'check_frontend.py').read_text().replace('vortex_perf_20261210','vortex_closure_20261210')
text=text.replace("('module_reload','multikernel','diverge_large','fence')","('module_reload','multikernel','diverge_large','fence','raw_order','ldst_order')")
(HERE/'check_frontend.py').write_text(text)
print('Derived final-source targeted integration runners')
