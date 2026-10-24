# -*- coding: utf-8 -*-
"""第 6 批第 82 條(9-4-a)②:在 HEAD 樹複本上跑 test_t1_seven_asserts.py,輸出落 9_待刪\\032_recheck\\b06_t1.txt(經 heavy.py run 4 起)。"""
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b06_http as H      # noqa: E402  只借 tree

BOX = H.BOX
t = H.tree()
env = dict(os.environ, TEMP=BOX, TMP=BOX, PYTHONIOENCODING='utf-8', SMARTPN_TEST_OUT=os.path.join(BOX, 'b06_t1_out'))
r = subprocess.run([sys.executable, os.path.join('tests', 'test_t1_seven_asserts.py')], cwd=os.path.join(t, 'flask_backend'),
                   capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=1500)
p = os.path.join(BOX, 'b06_t1.txt')
io.open(p, 'w', encoding='utf-8').write('rc=%s\n' % r.returncode + r.stdout + '\n---stderr---\n' + r.stderr)
print('落檔 %s rc=%s' % (p, r.returncode))
