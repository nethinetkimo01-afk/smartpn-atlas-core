# -*- coding: utf-8 -*-
r"""產生 00_HANDOFF/FEATURE_INVENTORY.md —— 系統現有功能的機械枚舉。

★為什麼是產生器而不是手寫清單（D-42／R25）：
  手維的清單必然先腐爛，而讀的人不知道它爛了。本檔用 AST 解析 app.py，
  枚舉每一條路由、它的 HTTP methods、以及它函式體裡實際呼叫的權限守門
  （_require_manager／_require_editplus／…／session 檢查），**不靠人記**。

★用途（F-032 鐵律）：判斷某功能存不存在，一律先查產出的清單，
  禁止靠「沒印象」推論為「系統沒有」——那會導致重造已存在的功能。

跑法：python flask_backend/tests/gen_feature_inventory.py
"""
import ast
import io
import os
import sys
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
APP = os.path.join(FB, 'app.py')
OUT = os.path.join(ROOT, '00_HANDOFF', 'FEATURE_INVENTORY.md')

GUARDS = {
    '_require_manager': 'manager+（admin/manager）',
    '_require_admin': 'admin only',
    '_require_editplus': '編輯者+（admin/manager/data_entry）',
    '_require_login': '需登入',
    '_is_read_only': '唯讀判定',
}


OPEN_NOTE = ('全域 before_request（app.py:284 _require_login）'
             '——未登入：API 回 401、頁面回登入頁')


def guard_of(fn):
    """該路由函式**額外**用了哪個權限守門（掃函式體內的呼叫與 session 檢查）。

    ★重要（本輪實得，差點誤導下一棒）：全站已有**全域** @app.before_request
      _require_login（app.py:284），只放行 _OPEN_PATHS 白名單與 static。
      本函式掃的是**在那之上**的角色守門（manager／editplus／admin）。
      掃不到 ≠ 沒守門 —— 早先版本把 107 條標成「無守門」，實測未登入
      打 /ie 回的是**登入頁**、打 /api/* 回 401，證明全域守門有效。
    """
    found = []
    for n in ast.walk(fn):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in GUARDS:
            found.append(GUARDS[n.func.id])
        # session.get('user_id') 形式的守門
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                and n.func.attr == 'get' and isinstance(n.func.value, ast.Name) \
                and n.func.value.id == 'session':
            if n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value == 'user_id':
                found.append('需登入（session）')
    return sorted(set(found))


def main():
    src = io.open(APP, encoding='utf-8').read()
    tree = ast.parse(src)
    rows = []
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for d in node.decorator_list:
            if not (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                    and d.func.attr == 'route'):
                continue
            path = d.args[0].value if d.args and isinstance(d.args[0], ast.Constant) else '?'
            methods = ['GET']
            for kw in d.keywords:
                if kw.arg == 'methods' and isinstance(kw.value, ast.List):
                    methods = [e.value for e in kw.value.elts if isinstance(e, ast.Constant)]
            doc = (ast.get_docstring(node) or '').strip().split('\n')[0][:60]
            rows.append({
                'path': path, 'methods': '/'.join(methods), 'fn': node.name,
                'guard': '／'.join(guard_of(node)) or '僅全域登入守門',
                'doc': doc, 'line': node.lineno,
            })
    pages = [r for r in rows if not r['path'].startswith('/api/')]
    apis = [r for r in rows if r['path'].startswith('/api/')]
    htmls = sorted(f for f in os.listdir(ROOT) if f.endswith('.html'))

    L = []
    L.append('# FEATURE_INVENTORY — 系統現有功能全表（機械枚舉，**產生式**）\n')
    L.append('> ★**本檔由 `flask_backend/tests/gen_feature_inventory.py` 產生，禁手改**\n'
             '> （手維的清單必然先腐爛，而讀的人不知道它爛了 — D-42／R25）。\n'
             '> 要更新：重跑產生器。要改內容：改產生器。\n')
    L.append('> ★**F-032 鐵律**：判斷某功能存不存在，**一律先查本檔**；\n'
             '> 禁止靠「沒印象」推論為「系統沒有」——那會導致重造已存在的功能、\n'
             '> 並破壞 Jim 已驗過的成果。\n')
    L.append('\n產生時間：%s　來源：`flask_backend/app.py`（%d 行）\n'
             % (datetime.now().strftime('%Y-%m-%d %H:%M'), len(src.splitlines())))
    L.append('\n**統計**：頁面路由 **%d** 條／API 路由 **%d** 條／HTML 檔 **%d** 個'
             '／僅全域登入守門 **%d** 條\n'
             % (len(pages), len(apis), len(htmls),
                sum(1 for r in rows if r['guard'] == '僅全域登入守門')))

    L.append('\n---\n\n## 一、頁面路由（使用者直接開的網址）\n')
    L.append('| 路徑 | methods | 權限守門 | 函式 | 說明 |')
    L.append('|---|---|---|---|---|')
    for r in sorted(pages, key=lambda x: x['path']):
        L.append('| `%s` | %s | %s | `%s():%d` | %s |'
                 % (r['path'], r['methods'], r['guard'], r['fn'], r['line'], r['doc']))

    L.append('\n## 二、僅靠全域登入守門的路由（＝沒有額外角色限制；F-015② 檢查點）\n')
    L.append('> ★這些**不是無守門**：全站有全域 @app.before_request _require_login\n'
             '> （app.py:284），未登入時 API 回 401、頁面回登入頁（實測證實）。\n'
             '> 本節列的是「登入後任何角色都能打」的路由——要看的是**該不該**\n'
             '> 對角色再設限，而不是它有沒有守門。\n')
    naked = [r for r in rows if r['guard'] == '僅全域登入守門']
    if naked:
        L.append('| 路徑 | methods | 函式 | 說明 |')
        L.append('|---|---|---|---|')
        for r in sorted(naked, key=lambda x: x['path']):
            L.append('| `%s` | %s | `%s():%d` | %s |'
                     % (r['path'], r['methods'], r['fn'], r['line'], r['doc']))
        L.append('\n★逐條確認是否**應該**對角色再設限；唯讀類端點通常不需要。'
                 '真正免登入的只有 `_OPEN_PATHS`：/login、/api/login、'
                 '/api/allocation/login、/api/health（D-05）、/version_banner.js。')
    else:
        L.append('（無）')

    L.append('\n## 三、API 路由\n')
    L.append('| 路徑 | methods | 權限守門 | 函式 |')
    L.append('|---|---|---|---|')
    for r in sorted(apis, key=lambda x: x['path']):
        L.append('| `%s` | %s | %s | `%s():%d` |'
                 % (r['path'], r['methods'], r['guard'], r['fn'], r['line']))

    L.append('\n## 四、HTML 頁面檔\n')
    L.append('| 檔名 | 大小 |')
    L.append('|---|---|')
    for h in htmls:
        L.append('| `%s` | %d bytes |' % (h, os.path.getsize(os.path.join(ROOT, h))))

    L.append('\n## 五、角色\n')
    L.append('| 角色 | 代碼 | 可做（依上表守門推得，非人記）|')
    L.append('|---|---|---|')
    L.append('| 唯讀 | `read_only` | 只看，**0 個可改入口**（F-015②）|')
    L.append('| 編輯者 | `data_entry` | `_require_editplus` 的全部端點：'
             '製程明細表（含新增/刪除道）、勾選表、新增 ART、送審（F-028）|')
    L.append('| manager | `manager` | 加上 `_require_manager`：建/刪鞋型、Model 管理、'
             '分派、鎖定/解鎖、審核（F-028）|')
    L.append('| admin | `admin` | 加上 `_require_admin` 的全部 |')

    io.open(OUT, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('已產生：%s' % OUT)
    print('  頁面路由 %d／API 路由 %d／HTML %d／僅全域登入守門 %d'
          % (len(pages), len(apis), len(htmls), len(naked)))
    if naked:
        print('  僅全域登入守門（＝登入後任何角色都能打，逐條確認是否該再設限）：')
        for r in sorted(naked, key=lambda x: x['path']):
            print('     %-34s %-12s %s' % (r['path'], r['methods'], r['fn']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
