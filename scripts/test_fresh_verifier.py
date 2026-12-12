"""Regression checks using temporary copies of a completed reproduction output."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import shutil
import tempfile

REPO = Path(__file__).resolve().parents[1]
STUDY = REPO / 'experiments/post_presentation/closure_v4'
spec = importlib.util.spec_from_file_location('verify_fresh', STUDY / 'verify_fresh.py')
verifier = importlib.util.module_from_spec(spec)
import sys
sys.path.insert(0, str(STUDY))
spec.loader.exec_module(verifier)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    source = parser.parse_args().output.expanduser().resolve()
    with tempfile.TemporaryDirectory(prefix='cs254a-verifier-regression-') as temporary:
        root = Path(temporary)
        for name in ('fcsr_c0', 'fcsr_c1', 'fcsr_mixed', 'frontend_checks', 'validation', 'window_rtl'):
            shutil.copytree(source / name, root / name)
            manifest = root / name / 'RUN.json'
            info = json.loads(manifest.read_text())
            info['output_directory'] = str(root / name)
            manifest.write_text(json.dumps(info))
            for filename in ('checks.csv', 'checks.json'):
                path = root / name / filename
                if path.is_file():
                    path.write_text(path.read_text().replace(str(source), str(root)))
        def validate():
            verifier.Verifier(root).validation()
        def rtl():
            verifier.Verifier(root).costs('window_rtl', STUDY / 'results/window_rtl', ('capacity', 'design'), 6)
        validate()
        rtl()
        print('Unmodified copied validation and RTL evidence passed')
        def reject(path, change, check, expected):
            original = path.read_bytes()
            try:
                path.write_text(change(path.read_text()))
                try:
                    check()
                except ValueError as error:
                    assert expected in str(error), str(error)
                    print('Rejected: ' + str(error))
                else:
                    raise AssertionError('Corrupted evidence unexpectedly accepted')
            finally:
                path.write_bytes(original)
        def duplicate(text):
            rows = json.loads(text)
            rows[1] = dict(rows[0])
            return json.dumps(rows)
        reject(root / 'frontend_checks/checks.json', duplicate, validate, 'duplicate frontend/memory')
        log = next((root / 'fcsr_c0').glob('*.log'))
        reject(log, lambda text: re.sub(r'(number of points: )([0-9]+)', lambda m: m[1] + str(int(m[2]) + 1), text, count=1), validate, 'output count mismatch')
        reject(root / 'window_rtl/c5-inorder/check.log', lambda text: text.replace('checks=18000', 'checks=17999'), rtl, 'CSV/log mismatch: checks')
        validate()
        rtl()
        print('All three corruption regressions passed; original evidence was not modified')


if __name__ == '__main__':
    main()
