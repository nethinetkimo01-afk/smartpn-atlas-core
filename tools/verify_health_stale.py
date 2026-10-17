# -*- coding: utf-8 -*-
"""夜間工單 20261010 第二項自證(C-1386):只改一個靜態檔、不重啟,健康頁必須變化並出現『靜態檔已變更,行程未重啟』。
做法:把程式樹複製到暫存目錄(不動 repo / 5140),在複本上起一個真服務,
  ① 取健康頁(基準)→ ② 只往複本的一個 .html 尾端加一行註解、不重啟 → ③ 再取健康頁 → ④ 改回原樣 → ⑤ 再取。
斷言:② 之後 build 變、build_at_start 不變、stale=true、stale_note 含『靜態檔已變更,行程未重啟』;⑤ 回到 stale=false。
並用真瀏覽器把前後的健康頁各截一張圖(存 DC\\5_產出\\測試產物\\health_stale_自證\\)。
"""
import os, sys, json, time, shutil, subprocess, socket, tempfile, sqlite3, urllib.request
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _outname import stamped      # 量測輸出不得覆寫(中樞 20261012_0850 條 3)
OUT = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), 'health_stale_自證')
os.makedirs(OUT, exist_ok=True)
RES = []


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


tmp = tempfile.mkdtemp(prefix='hs_')
tree = os.path.join(tmp, 'tree')
os.makedirs(os.path.join(tree, 'flask_backend'))
for f in os.listdir(os.path.join(ROOT, 'flask_backend')):
    p = os.path.join(ROOT, 'flask_backend', f)
    if os.path.isfile(p):
        shutil.copy2(p, os.path.join(tree, 'flask_backend', f))
for f in os.listdir(ROOT):
    p = os.path.join(ROOT, f)
    if os.path.isfile(p) and f.endswith(('.html', '.js', '.css')):
        shutil.copy2(p, os.path.join(tree, f))
db = os.path.join(tmp, 'h.db')
r = subprocess.run([sys.executable, '-c', "import sys; sys.path.insert(0, r'%s'); import database as d; d.init_db(); print('ok')" % os.path.join(tree, 'flask_backend')],
                   env=dict(os.environ, ATLAS_DB=db), capture_output=True, encoding='utf-8', errors='replace')
assert 'ok' in r.stdout, r.stdout + r.stderr
s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=os.path.join(tree, 'flask_backend'),
                       env=dict(os.environ, ATLAS_DB=db, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8'),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
base = 'http://127.0.0.1:%d' % port


def health():
    with urllib.request.urlopen(base + '/api/health', timeout=5) as f:
        return json.loads(f.read().decode('utf-8'))


try:
    for _ in range(60):
        try:
            health(); break
        except Exception:
            time.sleep(0.5)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 900, 'height': 360})

        def shot(name):
            pg.goto(base + '/api/health'); pg.wait_for_timeout(300)
            pg.screenshot(path=stamped(os.path.join(OUT, name)))

        h0 = health()
        ck('① 起點:stale=false、build==build_at_start', h0['stale'] is False and h0['build'] == h0['build_at_start'] and h0['stale_note'] == '', h0)
        print('   健康頁(基準): commit=%s build=%s build_at_start=%s started_at=%s db_file=%s stale=%s' % (h0.get('commit'), h0['build'], h0['build_at_start'], h0['started_at'], h0['db_file'], h0['stale']))
        shot('1_改之前.png')
        html = [f for f in os.listdir(tree) if f.endswith('.html')][0]
        hp = os.path.join(tree, html)
        orig = open(hp, 'rb').read()
        time.sleep(0.05)
        open(hp, 'ab').write(b'\n<!-- health stale selftest -->\n')
        h1 = health()
        ck('② 只改一個靜態檔(%s)、不重啟 → build 變了' % html, h1['build'] != h0['build'], (h0['build'], h1['build']))
        ck('② build_at_start 不變(行程沒重啟)', h1['build_at_start'] == h0['build_at_start'] and h1['started_at'] == h0['started_at'], h1)
        ck('② stale=true 且明示『靜態檔已變更,行程未重啟』', h1['stale'] is True and '靜態檔已變更,行程未重啟' in h1['stale_note'], h1)
        print('   健康頁(改後): build=%s build_at_start=%s stale=%s stale_note=%s' % (h1['build'], h1['build_at_start'], h1['stale'], h1['stale_note']))
        shot('2_只改一個靜態檔_不重啟.png')
        open(hp, 'wb').write(orig)
        h2 = health()
        ck('⑤ 改回原樣 → stale=false、build 回到原值(請求時重算)', h2['stale'] is False and h2['build'] == h0['build'], h2)
        shot('3_改回原樣.png')
        b.close()
finally:
    subprocess.run(['taskkill', '/PID', str(srv.pid), '/F'], capture_output=True, creationflags=0x08000000)
    shutil.rmtree(tmp, ignore_errors=True)
print('=' * 50)
print('健康頁靜態檔自證:共 %d 條,通過 %d,沒過 %d;截圖在 %s' % (len(RES), sum(RES), len(RES) - sum(RES), OUT))
sys.exit(0 if all(RES) else 1)
