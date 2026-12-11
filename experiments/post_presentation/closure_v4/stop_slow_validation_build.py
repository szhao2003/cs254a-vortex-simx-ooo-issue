"""Stop only the owned slow C++ optimizer; RTL and accepted results stay intact."""
import os,signal
from pathlib import Path
p=Path('/proc/750/cmdline')
if p.exists():
 text=p.read_bytes().replace(b'\0',b' ').decode()
 assert 'cc1plus' in text and 'TEST_CAPACITY=9' in text and 'TEST_EXPANDED=0' in text
 assert 'expanded-window-' in os.readlink('/proc/750/cwd')
 os.kill(750,signal.SIGTERM)
 print('Stopped owned nine-entry C++ optimizer; resume with test-model -O0')
