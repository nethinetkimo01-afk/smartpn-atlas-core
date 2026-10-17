# -*- coding: utf-8 -*-
r"""PR-125：**動態 post 欄群接到畫面層**（三步一起，不拆）—— 中樞 2026-08-06 裁定。

## 為什麼是 class-1，不是版面優化

D-4／F-127 把 post 清單長表化（`model_post_op`，可以有第 7、第 8 組），
`zone_rollup()` 也早就吃 `_post_dyn` —— 但 `get_model_ie_sheet()` 的 `post_fields`
讀的是 `post_fields_of(ztype)` ＝ **固定六個 key**。
∴ 修正前的實際狀態是「**算得對（七組有進小計）、畫面卻只畫得出六組**」：
員工建七組 post 的鞋型時，**第 7 組結構上填不進去**，而畫面不會說。

## 三步（一起做，拆開會安靜地對不起來）

| 步 | 內容 |
|---|---|
| ① 後端 | `post_fields` 改讀 `model_post_ops()`；每組帶 `op_id`；`post_source` 標 `dynamic`／`legacy` |
| ② 前端 | `ps-/po-/pa-` 的 key 跟著動態清單走（前 6 組沿用 `legacy_key`，新組用 `op<id>`）|
| ③ 存檔 | `saveAll()` 對有 `op_id` 的組改送 `post_values`，後端寫 `model_ie_post_value`（**同一個交易**）|

## 驗收（中樞逐字）

建一個七組 post 的 Model → 畫面畫出七組徽章 → 各填一組 → 存 → 重開值還在
→ 後端 Σ 與畫面一致。

## 紅向（中樞逐字）

① 只改前端不改後端 → 畫面填的與庫裡存的對不起來 → **必紅**
② 七組的第 7 組畫不出來 → **必紅**
"""
import json as _j
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), 'screenshots', 'pr125_dynamic_post')
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'pr125_%d.db' % os.getpid())
R = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []


def _v(v):
    VERDICTS.append(v)
    print('  ' + v.line())
    return v


EOLR = 120
DIV = 3600.0 / EOLR
PW = 'uitest2026'
SHOT_N = [0]

# 劇本 2-1 的裁斷機 post 七組（前 6 組沿用 legacy_key，第 7 組是**新組、沒有舊欄可放**）
POST7 = [('印线', 'post_marking', 120.0), ('磨皮', 'post_polish', 80.0),
         ('削皮', 'post_skiving', 50.0), ('擦膠', 'post_heat', 40.0),
         ('贴补强', 'post_attach', 30.0), ('涂边', 'post_edge', 20.0),
         ('强式片皮', None, 60.0)]                      # ★第 7 組 ＝ 六欄制放不下的那一組


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


# 埠:紅向修理隊 C 這支只准用 5848-5851(本機 5000/5040/5140/5797 不得用);環境變數 PR125_PORTS 可覆寫(逗號分隔)
PORTS = [int(x) for x in (os.environ.get('PR125_PORTS') or '5848,5849,5850,5851').split(',')]


def freeport(exclude=()):
    for p in PORTS:
        if p in exclude:
            continue
        s = socket.socket()
        try:
            s.bind(('127.0.0.1', p))
        except OSError:
            continue
        finally:
            s.close()
        return p
    raise SystemExit('[X] 埠 %s 全被占用' % PORTS)


# 紅向①(產品層)用的「被弄壞的後端」:_ie_row_write 的「寫動態 post 值」那一段被關掉(＝前端已改送 post_values、後端沒改)。
#   行程內換函式 + RF.replace_once(錨點恰好一次);換不成 → exit 97 不起服務 → 呼叫端紅向判無效。
RED_LAUNCH = r"""
import inspect, os, runpy, sys, textwrap
FB, TOOLS = sys.argv[1], sys.argv[2]
os.chdir(FB); sys.path.insert(0, FB); sys.path.insert(0, TOOLS)
import database as db
import redframe as RF
orig = db._ie_row_write
try:
    src = RF.replace_once(textwrap.dedent(inspect.getsource(orig)),
                          "    if post_values:\n        rid = conn.execute(",
                          "    if False and post_values:\n        rid = conn.execute(")
except RF.RedInvalid as ex:
    sys.stderr.write('RedInvalid:%s\n' % ex); raise SystemExit(97)
g = dict(db.__dict__)
exec(compile(src, '<red:_ie_row_write>', 'exec'), g)
db._ie_row_write = g['_ie_row_write']
if db._ie_row_write is orig:
    sys.stderr.write('RedInvalid:_ie_row_write 沒被換掉\n'); raise SystemExit(97)
runpy.run_path(os.path.join(FB, 'serve.py'), run_name='__main__')
"""


def wait_health(base, t=30):
    for _ in range(t * 2):
        try:
            with urllib.request.urlopen(base + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def shot(pg, name):
    SHOT_N[0] += 1
    p = os.path.join(SHOTS, '%02d_%s.png' % (SHOT_N[0], name))
    pg.screenshot(path=p, full_page=True)
    try:
        rel = os.path.relpath(p, ROOT)
    except ValueError:           # 產出目錄與 repo 不同磁碟(SMARTPN_TEST_OUT 指到 C:)→ 印絕對路徑
        rel = p
    print('     [截圖] %s' % rel.replace('\\', '/'))


def login_cookie(base, user):
    rq = urllib.request.Request(base + '/api/login', method='POST',
                                headers={'Content-Type': 'application/json'},
                                data=_j.dumps({'username': user, 'password': PW}).encode())
    with urllib.request.urlopen(rq) as f:
        return (f.getheader('Set-Cookie') or '').split(';')[0]


def call(base, path, cookie, method='GET', body=None):
    data = _j.dumps(body).encode() if body is not None else None
    rq = urllib.request.Request(base + path, method=method, data=data,
                                headers={'Content-Type': 'application/json', 'Cookie': cookie})
    try:
        with urllib.request.urlopen(rq) as f:
            return f.status, _j.loads(f.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'replace')
        try:
            return e.code, _j.loads(raw)
        except Exception:
            return e.code, {'raw': raw[:200]}


def zone_of(base, mid, cookie, zname='裁斷機'):
    st, j = call(base, '/api/model/%d/ie?eolr=%d&segment=cutting' % (mid, EOLR), cookie)
    return next((z for z in (j.get('zones') or []) if z.get('zone') == zname), {})


def sql(stmt, args=()):
    c = sqlite3.connect(WORK); c.execute(stmt, args); c.commit(); c.close()


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(WORK); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    db.create_user('ed', '陳員工', 'data_entry', PW)
    c = sqlite3.connect(WORK)
    ed = c.execute("SELECT id FROM sys_users WHERE username='ed'").fetchone()[0]
    c.close()
    m = db.create_model('P125-M1', 'P125-SHOE', 'mgr')['model_id']
    db.add_art_to_model(m, 'P125-ART-1', eolr=EOLR, user='mgr')
    # ★建**七組** post（manager 的設定動作；D-4 說加第 7 組只是多一列，不動 schema）
    c = sqlite3.connect(WORK)
    for i, (nm, lk, _v) in enumerate(POST7, start=1):
        c.execute('INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,legacy_key,active)'
                  ' VALUES(?,?,?,?,?,?,1)', (m, 'cutting', '裁斷機', i, nm, lk))
    c.commit(); c.close()
    return db, m, ed


def main():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e); return 2
    os.makedirs(SHOTS, exist_ok=True)
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s)
        except OSError:
            pass
    db, MID, EDID = setup()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1',
               PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('PR-125 動態 post 接到畫面層（三步一起）　port %d　EOLR=%d' % (port, EOLR))
    print('=' * 96)
    try:
        ck('P0 隔離 serve.py 起得來（前提自證）', wait_health(base), base)
        mgr = login_cookie(base, 'mgr')
        call(base, '/api/model/%d/assign' % MID, mgr, 'POST', {'user_id': EDID})
        ed = login_cookie(base, 'ed')
        call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
             {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
              'part_name': 'D1', 'layers_per_cut': 4, 'qty_per_pair': 12,
              'cut_per_hour': 300, 'interlock_cut': 1, 'actual_operators': 2})

        # ═══ ① 後端：post_fields 走動態清單 ═══════════════════════════════════
        print('\n-- ① 後端 post_fields 改讀 model_post_ops() --')
        zc = zone_of(base, MID, ed)
        pf = zc.get('post_fields') or []
        ck('B-1 ★★後端回的 post 清單 ＝ **七組**（先前固定六組，第 7 組結構上不存在）',
           len(pf) == 7, '實得 %d 組：%s' % (len(pf), [p.get('label') for p in pf]))
        ck('B-2 ★清單標明來源是 `dynamic`（不是靜態六欄那條路）',
           zc.get('post_source') == 'dynamic', 'post_source=%r' % zc.get('post_source'))
        ck('B-3 ★前 6 組沿用 `legacy_key`（既有畫面/測試/存檔路徑零影響）',
           [p['key'] for p in pf[:6]] == [lk for _, lk, _v in POST7[:6]],
           '實得 %s' % [p['key'] for p in pf[:6]])
        k7 = pf[6]['key'] if len(pf) > 6 else None
        ck('B-4 ★★第 7 組沒有舊欄可放 → key 用 `op<id>`（六欄制**結構上**放不下的那一組）',
           bool(k7) and k7.startswith('op') and pf[6]['op_id'],
           '第 7 組 key=%r op_id=%r label=%r'
           % (k7, pf[6].get('op_id') if len(pf) > 6 else None,
              pf[6].get('label') if len(pf) > 6 else None))

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            URL = base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (MID, EOLR)
            pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(1400)
            Z = 'table.zt[data-zone="裁斷機"] '

            # ═══ ② 前端：畫面真的畫出七組 ══════════════════════════════════
            print('\n-- ② 前端：畫面畫出七組 --')
            n_grp = pg.locator(Z + 'thead tr.hdr1 th[data-ph1]').count()
            labels = pg.eval_on_selector_all(
                Z + 'thead tr.hdr1 th[data-ph1]',
                "els=>els.map(e=>e.textContent.replace(/\\s+/g,' ').trim())")
            ck('F-1 ★★★畫面畫出 **7 組** post 欄群（紅向②：第 7 組畫不出來 → 這一條必紅）',
               n_grp == 7, '實得 %d 組：%s' % (n_grp, labels))
            ck('F-2 ★★第 7 組「%s」真的在畫面上（六欄制時它連格子都沒有）' % POST7[6][0],
               POST7[6][0] in labels, '實得 %s' % labels)
            n_cols = pg.locator(Z + 'thead tr.hdr2 th').count()
            # ★期望值更新 2026-10-12(中樞 20261012_0940 條 5;依據 C-310 + C-505):原『10(裁斷機欄)』是 C-310/C-505 之前的主欄數。
            #   現行 = 1(序號) + 11(材料、部件、層數、片數、標準刀數、連刀、寬放率%、正常時間、標準時間、理論人數、實際人數;C-310 加 寬放率%/正常時間,C-505 拿掉 生產目標)
            #   + 7×3 post 欄 = 33。實量 hdr2 = 序號｜材料｜部件｜層數｜片數/雙｜標準刀數/H｜連刀｜寬放率%｜正常時間｜標準時間｜理論人數｜實際人數 + 21(對帳材料見
            #   DC_產出\對帳材料_pr125_F-3欄數與紅向1_TypeError_唯讀查證_20261012.md)。
            ck('F-3 ★欄數契約：1(序號) ＋ 11(裁斷機欄) ＋ 7×3 ＝ 33',
               n_cols == 1 + 11 + 7 * 3, '實得 %d 欄' % n_cols)
            pg.evaluate("()=>expandAllPosts('裁斷機',true)"); pg.wait_for_timeout(300)
            has7 = pg.locator(Z + 'tbody tr[data-seq="1"] :is(input,select).ps-' + k7).count()
            ck('F-4 ★★第 7 組**填得進去**：`:is(input,select).ps-%s` 在該列上存在且可編輯' % k7,
               has7 == 1 and pg.locator(Z + 'tbody tr[data-seq="1"] :is(input,select).ps-'
                                        + k7).is_editable(),
               '實得 %d 個輸入格' % has7)
            shot(pg, '畫面畫出七組post')

            # ═══ ③ 存檔：各填一組 → 存 → 重開值還在 ═══════════════════════
            print('\n-- ③ 各填一組 → 存 → 重開值還在 --')
            for (nm, lk, v) in POST7:
                key = lk or k7
                el = pg.locator(Z + 'tbody tr[data-seq="1"] :is(input,select).ps-' + key)
                el.click(); el.press('Control+a'); el.press_sequentially(str(v), delay=8)
            ac7 = pg.locator(Z + 'tbody tr[data-seq="1"] :is(input,select).pa-' + k7)
            ac7.click(); ac7.press_sequentially('1.5', delay=10)
            pg.wait_for_timeout(250)
            posted = []
            pg.on('request', lambda rq: posted.append(rq.post_data or '')
                  if rq.method == 'POST' and rq.url.endswith('/ie_rows') else None)
            pg.click('#btn-save'); pg.wait_for_timeout(1800)
            msg = pg.locator('#msg').inner_text()
            ck('S-1 ★存檔成功（畫面回報）', '已儲存' in msg, '#msg %r' % msg)
            ck('S-2 ★★送出的 body 裡有 `post_values`（＝走長表那條路，不是六欄）',
               posted and '"post_values"' in posted[0] and '"op_id"' in posted[0],
               'body 片段 %r' % (posted[0][:180] if posted else None))
            # 重開頁
            pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(1400)
            pg.evaluate("()=>expandAllPosts('裁斷機',true)"); pg.wait_for_timeout(300)
            back = {}
            for (nm, lk, v) in POST7:
                key = lk or k7
                back[nm] = pg.locator(Z + 'tbody tr[data-seq="1"] :is(input,select).ps-' + key).input_value()
            bad = [(nm, back[nm], v) for (nm, lk, v) in POST7
                   if abs(float(back[nm] or -1) - v) > 1e-9]
            ck('S-3 ★★★重開頁後**七組的值全部還在**（逐組比，不是抽樣）',
               not bad, '對上 %d 組／對不上 %s' % (7 - len(bad), bad or '無'))
            v_ac7 = pg.locator(Z + 'tbody tr[data-seq="1"] :is(input,select).pa-' + k7).input_value()
            ck('S-4 ★第 7 組的**實際人數**也存得回來 ＝ 1.5（M032 那一欄在新路上沒漏）',
               abs(float(v_ac7 or -1) - 1.5) < 1e-9, '實得 %r' % v_ac7)
            shot(pg, '重開後七組值還在')

            # ═══ 後端 Σ 與畫面一致 ═════════════════════════════════════════
            print('\n-- 後端 Σ 與畫面一致 --')
            zc2 = zone_of(base, MID, ed)
            # ★期望值更新 2026-10-10(中樞 20261010_1620 條 1;依據 C-310 + BT-18):裁斷機標時 = 正常時間 × (1+寬放10%)。
            #   D1 正常時間 36 → 標時 39.6;原值 436.0(=36+400)2026-08-06 起過期。七組 400 不乘寬放(條 2:post 組手填的就是標準時間)。
            exp_sec = 36.0 * 1.10 + sum(v for _n, _k, v in POST7)      # D1 標時 39.6(C-310)＋ 七組 Σ400 ＝ 439.6
            scr_sec = pg.locator('span[data-zone-sec="裁斷機"]').inner_text()
            scr_th = pg.locator('td[data-zone-th="裁斷機"]').inner_text()
            ck('Σ-1 ★★後端分區 IE 秒 ＝ 39.6(D1,C-310 寬放) ＋ 七組 Σ%d ＝ %.1f（第 7 組**有進**小計）'
               % (sum(v for _n, _k, v in POST7), exp_sec),
               abs((zc2.get('zone_ie_sec') or 0) - exp_sec) < 1e-6,
               '後端實得 %r' % zc2.get('zone_ie_sec'))
            # ★理論人數 ＝ 分區 IE 秒 ÷ (3600÷EOLR)。**這裡沒有水蜘蛛列**
            #   （`actual_operators=2` 是 D1 的實際人數，不是理論人數）——
            #   第一版把水蜘蛛那 +2 也加進來，是我算錯，不是畫面錯。
            # ★取樣來源修正 2026-10-12(中樞 20261012 條 2;依據 ⑨系統基本功能 第 7 條『全程完整精度,取整只在顯示層』):
            #   完整精度只能在【後端值】比(zone_ie_sec / zone_theory,1e-6);畫面是顯示層取整(理論人數一位小數 14.7),
            #   畫面值只比到【顯示精度內】(≤ 半個末位 0.05)。期望值(exp_sec、DIV)與程式、顯示一字未動。
            ck('Σ-2 ★★★畫面分區小計 ＝ 後端（**畫面填的與庫裡存的對得起來** ← 紅向①的正面）',
               abs((zc2.get('zone_ie_sec') or 0) - exp_sec) < 1e-6
               and abs((zc2.get('zone_theory') or 0) - exp_sec / DIV) < 1e-6
               and abs(float(scr_sec) - (zc2.get('zone_ie_sec') or 0)) <= 0.05 + 1e-9
               and abs(float(scr_th) - (zc2.get('zone_theory') or 0)) <= 0.05 + 1e-9,
               '畫面 IE秒 %s／理論 %s vs 後端 %.4f／%.6f（側算 %.6f）'
               % (scr_sec, scr_th, zc2.get('zone_ie_sec'), zc2.get('zone_theory'),
                  exp_sec / DIV))
            ck('Z 全程 0 個 JS 例外', not errs, '實得 %d 個：%s' % (len(errs), errs[:2]))

            # ═══ 紅向① 只改前端不改後端 → 兩邊對不起來 ═════════════════════
            print('\n-- 紅向①：只改前端不改後端（值寫進舊六欄，畫面讀長表）--')
            # 模擬「② 做了、③ 沒做」：把第 6 組的值用**舊六欄**那條路直接寫進去
            st_l, _ = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                           {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                            'post_edge_std': 999})
            pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(1300)
            pg.evaluate("()=>expandAllPosts('裁斷機',true)"); pg.wait_for_timeout(250)
            shown = pg.locator(Z + 'tbody tr[data-seq="1"] :is(input,select).ps-post_edge').input_value()
            zc3 = zone_of(base, MID, ed)
            c = sqlite3.connect(WORK)
            # ★查詢鍵更新 2026-10-12(中樞 20261012_0940 條 5;依據 C-310 + C-505 與 Jim 2026-10-06『同一 Model+ART 的 EOLR 60/120 工序內容完全相同,
            #   資料只存一份』):Model 層的列一律存在 eolr=CANON_EOLR=0,不再存 60/120;原 `eolr=EOLR(120)` 查不到列 ⇒ fetchone() 回 None ⇒ TypeError。
            #   `eolr=0` 不是 bug。只改查詢鍵;期望值(畫面 20、舊欄 999)一字未動。
            raw6 = c.execute("SELECT post_edge_std FROM model_ie_process WHERE model_id=? "
                             "AND eolr=0 AND zone='裁斷機' AND seq=1",
                             (MID,)).fetchone()[0]
            c.close()
            # ★2026-10-17(紅向修理隊 C):上一輪把這段當紅向判 → 無效(觀測值與正向相同)。它其實是「正確行為」的正面實證
            #   (999 寫舊欄不該出現在畫面),不是破壞。保留為 R-1/R-2 斷言;真正的紅向①改在本檔最後:
            #   起一個「後端不寫 post_values」的服務(只改前端不改後端),同一畫面填值→存→重開 → S-3 必紅。
            ck('R-1 ★★紅向①實證：走**舊六欄**寫進去的 999 **不會**出現在畫面上'
               '（畫面讀的是長表）—— 這就是「只改前端不改後端」會發生的事',
               abs(float(shown or -1) - 20.0) < 1e-9 and float(raw6 or 0) == 999.0,
               '庫裡舊欄 post_edge_std=%r／畫面顯示 %r（長表的值 20）' % (raw6, shown))
            ck('R-2 ★★紅向①實證：小計也**沒有**被那 999 污染（口徑只認一條路）',
               abs((zc3.get('zone_ie_sec') or 0) - exp_sec) < 1e-6,
               '分區 IE 秒仍是 %r（不是 %.1f）' % (zc3.get('zone_ie_sec'), exp_sec + 979))

            # ═══ 紅向② 第 7 組畫不出來 → 必紅 ══════════════════════════════
            print('\n-- 紅向②：停用第 7 組 → 畫面必須掉回六組 --')
            sql("UPDATE model_post_op SET active=0 WHERE model_id=? AND zone='裁斷機' "
                "AND seq=7", (MID,))
            pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(1300)
            n6 = pg.locator(Z + 'thead tr.hdr1 th[data-ph1]').count()
            _c = sqlite3.connect(WORK)
            _act7 = _c.execute("SELECT active FROM model_post_op WHERE model_id=? AND zone='裁斷機' AND seq=7", (MID,)).fetchone()
            _c.close()
            _v(RF.judge('紅向② 停用第 7 組', 'F-1',
                        RF.observations([('F-1', n_grp == 7, labels)]),
                        [('F-1', n6 == 7, pg.eval_on_selector_all(Z + 'thead tr.hdr1 th[data-ph1]',
                                                                  "els=>els.map(e=>e.textContent.replace(/\\s+/g,' ').trim())"))],
                        None if (_act7 and _act7[0] == 0) else '破壞沒下成功:第 7 組 active=%r' % (_act7,)))
            ck('R-3 ★★紅向②實證：停用第 7 組 → 畫面**當場掉到 6 組**'
               '（F-1 那一條在這個狀態下必紅 ＝ 它真的在測第 7 組）',
               n6 == 6, '實得 %d 組' % n6)
            sql("UPDATE model_post_op SET active=1 WHERE model_id=? AND zone='裁斷機' "
                "AND seq=7", (MID,))
            pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(1300)
            ck('R-4 ★還原後回到 7 組（證明上一條不是永遠紅）',
               pg.locator(Z + 'thead tr.hdr1 th[data-ph1]').count() == 7,
               '實得 %d 組' % pg.locator(Z + 'thead tr.hdr1 th[data-ph1]').count())

            # ═══ 紅向①(產品層) 只改前端不改後端 → 填的存不進去 → S-3 必紅 ═══════════
            print('\n-- 紅向①(產品層)：後端 _ie_row_write 不寫 post_values(前端照送) --')
            red_res, red_mech = [], None
            # 先把該列長表值清掉(否則重開看到的是先前存好的值,觀測不到破壞)
            c = sqlite3.connect(WORK)
            _rid = c.execute("SELECT id FROM model_ie_process WHERE model_id=? AND eolr=0 AND zone='裁斷機' AND seq=1",
                             (MID,)).fetchone()[0]
            _ndel = c.execute('DELETE FROM model_ie_post_value WHERE row_id=?', (_rid,)).rowcount
            c.commit(); c.close()
            rport = freeport(exclude=(port,)); rbase = 'http://127.0.0.1:%d' % rport
            lf = WORK + '_redlaunch.py'
            io_ = open(lf, 'w', encoding='utf-8'); io_.write(RED_LAUNCH); io_.close()
            rsrv = subprocess.Popen([sys.executable, '-u', lf, FB, os.path.join(ROOT, 'tools')], cwd=FB,
                                    env=dict(env, ATLAS_PORT=str(rport)),
                                    stdout=subprocess.DEVNULL, stderr=open(lf + '.err', 'w', encoding='utf-8'))
            try:
                if not wait_health(rbase, 30):
                    rsrv.poll()
                    _er = open(lf + '.err', encoding='utf-8', errors='replace').read()
                    red_mech = '壞後端沒起來(exit=%r):%s' % (rsrv.returncode, _er[-300:])
                elif _ndel < 7:
                    red_mech = '前提不成立:清長表只清掉 %d 格(要 7)' % _ndel
                else:
                    ctx2 = br.new_context(viewport={'width': 1600, 'height': 1000})
                    p2 = ctx2.new_page()
                    p2.goto(rbase + '/login', wait_until='domcontentloaded')
                    p2.locator('#username').fill('ed'); p2.locator('#password').fill(PW)
                    p2.click('button[type=submit]'); p2.wait_for_timeout(1200)
                    RURL = rbase + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (MID, EOLR)
                    p2.goto(RURL, wait_until='networkidle'); p2.wait_for_timeout(1400)
                    p2.evaluate("()=>expandAllPosts('裁斷機',true)"); p2.wait_for_timeout(300)
                    for (nm, lk, v) in POST7:
                        el = p2.locator(Z + 'tbody tr[data-seq="1"] :is(input,select).ps-' + (lk or k7))
                        el.click(); el.press('Control+a'); el.press_sequentially(str(v), delay=8)
                    p2.wait_for_timeout(250)
                    p2.click('#btn-save'); p2.wait_for_timeout(1800)
                    rmsg = p2.locator('#msg').inner_text()
                    p2.goto(RURL, wait_until='networkidle'); p2.wait_for_timeout(1400)
                    p2.evaluate("()=>expandAllPosts('裁斷機',true)"); p2.wait_for_timeout(300)
                    back_r = {}
                    for (nm, lk, v) in POST7:
                        back_r[nm] = p2.locator(Z + 'tbody tr[data-seq="1"] :is(input,select).ps-' + (lk or k7)).input_value()
                    bad_r = [(nm, back_r[nm], v) for (nm, lk, v) in POST7
                             if abs(float(back_r[nm] or -1) - v) > 1e-9]
                    red_res = [('S-3', not bad_r, back_r)]
                    print('     壞後端存檔訊息 %r;重開後 %s' % (rmsg, back_r))
                    ctx2.close()
            finally:
                try:
                    rsrv.terminate(); rsrv.wait(timeout=10)
                except Exception:
                    try:
                        rsrv.kill()
                    except Exception:
                        pass
                for _f in (lf, lf + '.err'):
                    try:
                        os.remove(_f)
                    except OSError:
                        pass
            _v(RF.judge('紅向① 只改前端不改後端(產品 _ie_row_write 不寫 post_values)', 'S-3',
                        RF.observations([('S-3', not bad, back)]), red_res, red_mech))
            br.close()

    finally:
        try:
            srv.terminate(); srv.wait(timeout=10)
        except Exception:
            try:
                srv.kill()
            except Exception:
                pass
        for s in ('', '-shm', '-wal'):
            try:
                os.remove(WORK + s)
            except OSError:
                pass

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('PR-125 動態 post 畫面層： %d 綠 / %d 紅' % (g, b))
    print('紅向框架:' + RF.summary(VERDICTS))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if (b == 0 and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
