# -*- coding: utf-8 -*-
"""audit_editor_write_gates.py — 唯讀靜態稽核:每一支『會寫入』的路由,對 editor(data_entry)用的是哪一道閘。

為什麼要有(Jim 2026-10-13 補查):指派前置條件只管「指派」這個動作;而『editor 能不能編輯』是另一套判斷
(`_require_model_assigned` / `_can_edit_ie` / `_require_editplus` …)。要確認它沒有洞,先把所有寫入路由逐一分類:
  A 只有 admin/manager 進得來                (editor 一律 403)
  B 對 editor 要求『已指派』                  (`_require_model_assigned` / `_can_edit_ie` / `user_is_assigned_model` / `get_assigned_header_ids`)
  C editor 進得來、且路由本身沒有查指派       ★這一類逐條看:是設計(例如自己改密碼)還是洞
  D 找不到任何閘                              ★必須逐條說明(登入閘由全域 before_request 管)
只讀 app.py 原始碼(ast),不連庫、不起服務。  python tools/audit_editor_write_gates.py [--json 路徑]
結束碼 0 = 稽核跑完(分類結果另看輸出);不是 gate。"""
import ast
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, 'flask_backend', 'app.py')

ASSIGN_GATES = ('_require_model_assigned', '_can_edit_ie', 'user_is_assigned_model', 'get_assigned_header_ids', '_header_assigned_to', 'is_assigned')
EDITOR_OPEN_GATES = ('_require_editplus', '_require_editor', '_require_ie_editor')     # 這三支都放 data_entry 進來(看角色、不看指派)
MANAGER_GATES = ('_require_manager', '_require_admin', '_require_admin_or_manager', '_require_agent_admin')


def routes(tree):
    out = []
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef):
            continue
        for d in fn.decorator_list:
            if isinstance(d, ast.Call) and getattr(d.func, 'attr', '') == 'route' and d.args:
                path = d.args[0].value if isinstance(d.args[0], ast.Constant) else '?'
                methods = ['GET']
                for kw in d.keywords:
                    if kw.arg == 'methods' and isinstance(kw.value, (ast.List, ast.Tuple)):
                        methods = [e.value for e in kw.value.elts if isinstance(e, ast.Constant)]
                out.append((fn, path, methods))
    return out


def called(fn):
    names = set()
    for n in ast.walk(fn):
        if isinstance(n, ast.Call):
            f = n.func
            names.add(f.id if isinstance(f, ast.Name) else getattr(f, 'attr', ''))
    return names


def main():
    src = open(APP, encoding='utf-8').read()
    tree = ast.parse(src)
    # 輔助函式自己也可能呼叫閘(例如 _x_json 包一層):一階展開
    defs = {f.name: f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)}
    rows = []
    for fn, path, methods in routes(tree):
        wm = [m for m in methods if m in ('POST', 'PUT', 'DELETE', 'PATCH')]
        if not wm:
            continue
        cs = called(fn)
        for h in list(cs):                                   # 一階展開
            if h in defs and h != fn.name and h.startswith('_'):
                cs |= called(defs[h])
        has_assign = [g for g in ASSIGN_GATES if g in cs]
        has_open = [g for g in EDITOR_OPEN_GATES if g in cs]
        has_mgr = [g for g in MANAGER_GATES if g in cs]
        unit = [g for g in cs if g in ('_unit_allowed', '_require_unit', '_require_perm')]
        if has_assign:
            cls = 'B'
        elif has_mgr and not has_open:
            cls = 'A'
        elif has_open:
            cls = 'C'
        else:
            cls = 'D'
        rows.append({'path': path, 'methods': wm, 'fn': fn.name, 'cls': cls, 'gates': has_assign + has_open + has_mgr + unit, 'line': fn.lineno})
    rows.sort(key=lambda r: (r['cls'], r['path']))
    cnt = {}
    for r in rows:
        cnt[r['cls']] = cnt.get(r['cls'], 0) + 1
    print('寫入路由 %d 支:A(僅 admin/manager) %d／B(editor 要已指派) %d／C(editor 進得來、沒查指派) %d／D(找不到閘) %d' % (
        len(rows), cnt.get('A', 0), cnt.get('B', 0), cnt.get('C', 0), cnt.get('D', 0)))
    for c, title in (('C', 'C 類:editor 進得來、路由本身沒查指派(★逐條看是設計還是洞)'), ('D', 'D 類:找不到任何閘(★逐條說明)')):
        print('\n== %s ==' % title)
        for r in rows:
            if r['cls'] == c:
                print('  %-46s %-12s L%-5d %s  閘=%s' % (r['path'], '/'.join(r['methods']), r['line'], r['fn'], ','.join(r['gates']) or '(無)'))
    if '--json' in sys.argv:
        p = sys.argv[sys.argv.index('--json') + 1]
        json.dump(rows, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
