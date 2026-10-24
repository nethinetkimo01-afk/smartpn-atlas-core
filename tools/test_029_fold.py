# -*- coding: utf-8 -*-
"""往來 029 第四項 · 外移 P / Q / R 分流(`database._moved_bucket`)驗收 + 紅向。

RB-1 資料裡放繁體「折邊」⇒ 落到 Q;簡體「折边」同樣 Q;同材共裁 / 自動化 / ATOM ⇒ P;成型 ⇒ R
RB-1b 全形「ＡＴＯＭ」⇒ P(NFKC 那一道真的在起作用)
紅向:
  RB-0 程式複本把「折邊」放回 P(029 之前的歸屬)⇒ RB-1 必翻紅
  RB-2 程式複本把 atlasNorm 那一道(_zone_norm)拿掉 ⇒ 029 要求 RB-1 翻紅
       ★NFKC + 小寫不做繁簡轉換(邊 / 边 是兩個字),Q 兩種寫法都列 ⇒ 拿掉它 RB-1 不會紅;照實記,不改判準
  RB-2b 同 RB-2 ⇒ RB-1b 必翻紅(證明那一道不是空的)
用法:python tools/test_029_fold.py
"""
import json
import os
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOX = r'D:\smartpn-datacenter\DC\9_待刪\029_fold'
CASES = [('RB-1', '折邊', 'Q'), ('RB-1', '折边', 'Q'), ('RB-1', '同材共裁', 'P'), ('RB-1', '自動化', 'P'),
         ('RB-1', 'ATOM', 'P'), ('RB-1', '成型', 'R'), ('RB-1', '电脑针车', 'Q'), ('RB-1b', 'ＡＴＯＭ', 'P')]
PROBE = r'''
import json, sys
sys.path.insert(0, %(fb)r)
import database as db
print('JSON' + json.dumps({z: db._moved_bucket(z) for z in %(zs)r}, ensure_ascii=False))
'''
NORM_OLD = "    return unicodedata.normalize('NFKC', str(s or '')).lower()"
P_OLD = "MOVED_P_ZONES = {_zone_norm(z) for z in AUTO_ZONES | {'同材共裁', '自動化'}}"


def probe(fb):
    r = subprocess.run([sys.executable, '-c', PROBE % {'fb': fb, 'zs': [z for _, z, _ in CASES]}], capture_output=True,
                       encoding='utf-8', errors='replace', cwd=fb,
                       env=dict(os.environ, ATLAS_DB=os.path.join(BOX, 'none.db'), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8'))
    line = [ln for ln in r.stdout.splitlines() if ln.startswith('JSON')]
    assert line, (r.stdout[-600:], r.stderr[-1200:])
    got = json.loads(line[-1][4:])
    res = {}
    for fid, z, want in CASES:
        res.setdefault(fid, []).append((z, want, got[z]))
    return {fid: (all(w == g for _, w, g in v), v) for fid, v in res.items()}


def copy_with(name, old, new):
    fb = os.path.join(ROOT, 'flask_backend')
    dst = os.path.join(BOX, 'code_' + name)
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(fb, dst, ignore=shutil.ignore_patterns('data', '__pycache__', '*.db', '*.db-*', 'backup_target.json'))
    os.makedirs(os.path.join(dst, 'data'), exist_ok=True)
    p = os.path.join(dst, 'database.py')
    s = open(p, encoding='utf-8').read()
    assert s.count(old) == 1, (name, old)
    open(p, 'w', encoding='utf-8').write(s.replace(old, new))
    return dst


def main():
    os.makedirs(BOX, exist_ok=True)
    base = probe(os.path.join(ROOT, 'flask_backend'))
    for fid, (ok, v) in sorted(base.items()):
        print(('✓' if ok else '✗'), fid, v)
    reds = [
        ('RB-0 折邊放回 P(029 之前的歸屬)', P_OLD, "MOVED_P_ZONES = {_zone_norm(z) for z in AUTO_ZONES | {'同材共裁', '折邊', '自動化'}}", 'RB-1', True),
        ('RB-2 拿掉 atlasNorm 那一道(029 要求翻 RB-1)', NORM_OLD, '    return str(s or \'\')', 'RB-1', True),
        ('RB-2b 拿掉 atlasNorm 那一道 ⇒ RB-1b', NORM_OLD, '    return str(s or \'\')', 'RB-1b', True),
    ]
    out = []
    for i, (name, old, new, target, want_red) in enumerate(reds):
        d = copy_with('R%d' % i, old, new)
        r = probe(d)
        flipped = not r[target][0]
        out.append((name, target, flipped))
        print('%s 紅向 %s ⇒ %s %s;%s' % ('✓' if flipped else '✗', name, target, '翻紅' if flipped else '沒紅', r[target][1]))
        shutil.rmtree(d, ignore_errors=True)
    ok = all(v[0] for v in base.values()) and out[0][2] and out[2][2]
    print('判定:正向 %s / RB-0 %s / RB-2 %s(預期沒紅,見檔頭) / RB-2b %s' % (
        all(v[0] for v in base.values()), out[0][2], out[1][2], out[2][2]))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
