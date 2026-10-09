# -*- coding: utf-8 -*-
"""免登入端點實測掃描(夜間工單第 4 項 b):不看程式碼怎麼寫,直接對每條路由送【未登入】請求,看誰回得了資料。
  - 對 app.url_map 每條規則(有路徑參數的以 1 / x 代入)送 GET / POST / PUT / DELETE(POST 等送空 JSON,不會寫入:未登入一律被守門擋下才算「受保護」);
  - 另對專案最上層每個非 html 靜態檔送 GET(靜態檔走 static 端點,不是路由表裡的規則);
  - 「開」= 回應不是 401/403,也不是導向 /login(= 沒登入也拿得到內容或至少進得了處理函式)。
用法:python tools\\open_whitelist_scan.py [--json 輸出檔]   (臨時庫 + test_client,不開埠、不碰任何站)"""
import os, sys, json, tempfile, re, subprocess, argparse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
BE = os.path.join(ROOT, 'flask_backend')


def _blocked(r):
    """被登入守門擋下 = 導向 /login,或 401/403 且訊息是守門的「請先登入」(登入處理函式自己回的 401「帳號或密碼錯誤」不算被擋:它本來就是免登入入口)。"""
    loc = r.headers.get('Location', '')
    if r.status_code in (301, 302, 303, 307) and '/login' in loc:
        return True
    if r.status_code in (401, 403):
        try:
            return '請先' in (r.get_json(silent=True) or {}).get('error', '')
        except Exception:
            return True
    return False


def scan():
    tmp = tempfile.mkdtemp(prefix='openscan_')
    db = os.path.join(tmp, 'x.db')
    os.environ['ATLAS_DB'] = db
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, BE)
    import database as d
    d.init_db()
    import app as appmod
    c = appmod.app.test_client()
    opened = {}
    for rule in appmod.app.url_map.iter_rules():
        if rule.endpoint == 'static':
            continue
        path = re.sub(r'<(?:[^:>]+:)?[^>]+>', '1', rule.rule)
        for m in sorted(rule.methods - {'HEAD', 'OPTIONS'}):
            try:
                r = c.open(path, method=m, json={} if m != 'GET' else None, follow_redirects=False)
            except Exception as e:
                opened[(m, path)] = 'EXC %s' % type(e).__name__
                continue
            if _blocked(r):
                continue
            opened[(m, path)] = r.status_code
    for f in sorted(os.listdir(ROOT)):
        p = os.path.join(ROOT, f)
        if os.path.isfile(p) and not f.lower().endswith('.html') and os.path.splitext(f)[1].lower() in appmod._STATIC_EXT_OK:
            r = c.get('/' + f)
            if _blocked(r):
                continue
            opened[('GET', '/' + f)] = r.status_code
    for f in sorted(os.listdir(ROOT)):
        if f.lower().endswith('.html'):
            r = c.get('/' + f)
            if not _blocked(r):
                opened[('GET', '/' + f)] = r.status_code
    return opened


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', default='')
    a = ap.parse_args()
    o = scan()
    for (m, p), s in sorted(o.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        print('%-6s %-34s %s' % (m, p, s))
    print('共 %d 個(方法,路徑)未登入打得進去' % len(o))
    if a.json:
        json.dump([[m, p, s] for (m, p), s in sorted(o.items())], open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
