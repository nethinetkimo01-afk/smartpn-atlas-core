# -*- coding: utf-8 -*-
"""閘:測試 / 驗證腳本的產物預設不得寫進資料中心(錯誤帳第 8 筆:修理隊跑測試沒設 SMARTPN_TEST_OUT,
原地覆寫了 DC 5_產出\\測試產物 裡 23 張舊截圖)。

掃 repo 追蹤中的 .py:`SMARTPN_TEST_OUT` 沒設時退回 DC 路徑的寫法 → 不過。
白名單(刻意的,逐名):三支演練工具(演練證據本來就留在 DC 測試產物、每輪檔名不同)、
test_ih_pack_readme.py(它是從 DC 讀既有截圖當輸入,不是寫)。
正向:現行 repo 0 處。紅向(過紅向框架):掃描清單多一個違規檔 → 必須翻紅。
用法:python tools/test_no_dc_output.py
"""
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import redframe as RF            # noqa: E402

BAD = re.compile(r"SMARTPN_TEST_OUT['\"]\)\s*or\s*r?['\"][A-Za-z]:\\\\?smartpn-datacenter", re.I)
ALLOW = {'tools/poll_drill.py', 'tools/run_drill_bg.py', 'tools/run_drill_segments.py', 'test_ih_pack_readme.py'}


def tracked():
    out = subprocess.run(['git', 'ls-files', '*.py'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.split()
    return {f: open(os.path.join(ROOT, f), encoding='utf-8', errors='replace').read() for f in out if os.path.exists(os.path.join(ROOT, f))}


def scan(files, allow):
    return sorted(f for f, t in files.items() if f not in allow and BAD.search(t))


def main():
    files = tracked()
    me = os.path.relpath(os.path.abspath(__file__), ROOT).replace(os.sep, '/')
    files.pop(me, None)                                     # 本檔的說明 / 紅向字串不算
    hits = scan(files, ALLOW)
    pos = [('N1', not hits, tuple(hits))]
    print(('✓ ' if not hits else '✗ ') + 'N1 現行 repo:SMARTPN_TEST_OUT 沒設就寫進 DC 的寫法 = %d 處%s' % (len(hits), '' if not hits else ' ' + str(hits[:5])))
    base = RF.observations(pos)
    vs = []
    fake = dict(files)
    fake['test_紅向假檔.py'] = "SHOTS = (os.environ.get('SMARTPN_TEST_OUT') or r'D:\\smartpn-datacenter\\DC\\5_產出\\測試產物')"
    h1 = scan(fake, ALLOW)
    vs.append(RF.judge('R1 多一支預設寫 DC 的測試', 'N1', base, [('N1', not h1, tuple(h1))]))
    for v in vs:
        print('  ' + v.line())
    print('紅向框架:' + RF.summary(vs))
    sys.exit(0 if not hits and all(v.counted for v in vs) else 1)


if __name__ == '__main__':
    main()
