# -*- coding: utf-8 -*-
"""往來 054 第一項:程式樹裡【建立】沙盒 / 紅向 / 比對副本的落地路徑,從 DC\\9_待刪 改到 D:\\smartpn-station\\沙盒。
只改路徑字面(三種寫法),不改判準、不改期望值;唯讀引用(列在 KEEP)與註解 / docstring 不動。
用法:python tools\\_054_repath.py [--apply]   不帶 --apply 只列。輸出 JSON(改前改後逐行)到 argv 指定檔或 stdout。"""
import io, os, sys, json, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEW = r'D:\smartpn-station\沙盒'
RULES = [
    ("os.path.join(DC, '9_待刪', ", "os.path.join(r'%s', " % NEW),
    ("os.path.join(DC_REAL, '9_待刪', ", "os.path.join(r'%s', " % NEW),
    ("os.path.join(r'D:\\smartpn-datacenter\\DC', '9_待刪', ", "os.path.join(r'%s', " % NEW),
    ("r'D:\\smartpn-datacenter\\DC\\9_待刪", "r'%s" % NEW),
    ("r'\\\\127.0.0.1\\D$\\smartpn-datacenter\\DC\\9_待刪", "r'\\\\127.0.0.1\\D$\\smartpn-station\\沙盒"),
]
# 唯讀引用(查既有證據 / 盤點 9_待刪 本身 / 掃描略過層)—— 054 第一項:唯讀引用不改
KEEP = {
    'tools/_redrun_jkeys.py': 'read-only:印 032_recheck 既有落檔的鍵',
    'tools/_redrun_b05_why.py': 'read-only:查第 5 批既有落檔',
    'tools/_046_report.py': 'read-only:讀 046 當時寫好的回報本文(一次性工具,已跑完)',
    'tools/_051_result.py': 'read-only:讀 051 當時的測試輸出(一次性工具,已跑完)',
    'tools/_045_kept_today.py': 'read-only:盤點 9_待刪 第一層',
    'tools/move_045_space.py': '操作對象就是 9_待刪 本身(045 移走空間),不是建沙盒',
    'tools/space_044.py': 'DC 分層清單(盤點用)',
    'tools/preflight.py': '掃描略過層清單',
}
KEEP_LINES = {
    ('tools/redrun_b02.py', 481): 'read-only:讀第 4 批既有落檔 b04_k5.json',
}

def comment_only(s):
    return s.lstrip().startswith('#')

def main():
    apply = '--apply' in sys.argv
    out = [a for a in sys.argv[1:] if not a.startswith('--')]
    changes, kept = [], []
    for dp, dns, fns in os.walk(ROOT):
        dns[:] = [d for d in dns if d not in ('.git', '__pycache__', 'node_modules', '_redframe_out')]
        for fn in fns:
            if not fn.endswith('.py') or fn == '_054_repath.py':
                continue
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, ROOT).replace(os.sep, '/')
            raw = io.open(p, encoding='utf-8', newline='').read()
            if '9_待刪' not in raw:
                continue
            lines = raw.split('\n')
            dirty = False
            for i, ln in enumerate(lines, 1):
                if '9_待刪' not in ln:
                    continue
                hit = [r for r in RULES if r[0] in ln]
                if not hit:
                    continue
                if rel in KEEP or (rel, i) in KEEP_LINES or comment_only(ln):
                    kept.append({'file': rel, 'line': i, 'text': ln.rstrip('\r'),
                                 'why': KEEP.get(rel) or KEEP_LINES.get((rel, i)) or '註解'})
                    continue
                new = ln
                for a, b in RULES:
                    new = new.replace(a, b)
                changes.append({'file': rel, 'line': i, 'before': ln.rstrip('\r'), 'after': new.rstrip('\r')})
                lines[i - 1] = new
                dirty = True
            if dirty and apply:
                io.open(p, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
    res = {'apply': apply, 'changes': changes, 'kept': kept,
           'n_change': len(changes), 'n_files': len({c['file'] for c in changes})}
    s = json.dumps(res, ensure_ascii=False, indent=1)
    if out:
        io.open(out[0], 'w', encoding='utf-8').write(s)
    print('apply=%s 改 %d 行 / %d 檔;唯讀留 %d 行' % (apply, res['n_change'], res['n_files'], len(kept)))

if __name__ == '__main__':
    main()
