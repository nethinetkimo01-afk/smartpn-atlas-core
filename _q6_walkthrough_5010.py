# -*- coding: utf-8 -*-
# 【已作廢 2026-10-12,依 C-505 + 中樞 20261012_1045 條 2】生產目標欄已整欄移除:③-b 整頁「生産目標」格數斷言(歷史腳本,不再當回歸判準;不刪檔、斷言未改)
r"""Q6：在 **5010 真形狀沙盒**上走完整條使用者動線並截圖（G-6 出口條件之一）。

**側算基準（oracle）從哪來**：
  · 「這一版有沒有本輪的東西」的 oracle ＝ **地基條文**（F-073 生産目標欄出現次數必須 ＝ 0、
    F-059 兩版源頭欄必須一致），不是「畫面看起來對」。
  · 「值有沒有真的存進去」的 oracle ＝ **重開頁面後再讀一次**（不是存檔後的即時 DOM）。

**紅向怎麼做**：鎖定那一段內建反面斷言 —— 鎖定前 editor **改得動**（前提自證），
  鎖定後同一個動作必須被擋；只驗「鎖定後改不動」而不驗「鎖定前改得動」，
  那可能只是權限一直都不夠（空測）。

★口徑：本檔跑在 `serve_sandbox_layout.py` 起的 **拋棄式複本**（env=test、kind=test）上，
  來源沙盒庫在 repo 外。**未碰 port 5000（本尊）／正式庫／真 129。**
"""
import json as _j
import os
import sys
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
# ★截圖一律寫在 **repo 外**（D-01：真實生產資料永不進 git，報告靠本機檔案傳遞）。
#   理由不是「保險起見」——本檔跑在**真形狀 129 資料**上，畫面上就是真鞋型名；
#   而截圖是 PNG，**leak gate 掃不到它的內容**。放進 repo ＝ 一個閘門看不見的洩漏。
SHOTS = os.environ.get('Q6_SHOTS_DIR', r'D:\smartpn-secrets\q6_5010_shots')
# ★頁面內對話框回應器（沿用既有那一份，不自寫第二份——見下方 dlg.install 處的註）
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                'flask_backend', 'tests'))
import _atlas_dlg_helper as dlg          # noqa: E402
BASE = 'http://127.0.0.1:5010'
DB = os.environ.get('ATLAS_DB',
                    os.path.join(os.environ.get('TEMP', ''), 'layout_sandbox_5010.db'))
PW = 'jimdemo2026'
R = []
N = [0]


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def shot(pg, name):
    N[0] += 1
    p = os.path.join(SHOTS, '%02d_%s.png' % (N[0], name))
    pg.screenshot(path=p, full_page=True)
    print('     [截圖] %s' % os.path.relpath(p, ROOT).replace('\\', '/'))
    return p


def call(path, cookie, method='GET', body=None):
    data = _j.dumps(body).encode() if body is not None else None
    rq = urllib.request.Request(BASE + path, method=method, data=data,
                                headers={'Content-Type': 'application/json',
                                         'Cookie': cookie or ''})
    try:
        with urllib.request.urlopen(rq) as f:
            return f.status, _j.loads(f.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'replace')
        try:
            return e.code, _j.loads(raw)
        except Exception:
            return e.code, {'raw': raw[:200]}


def login_cookie(user):
    rq = urllib.request.Request(
        BASE + '/api/login', method='POST',
        headers={'Content-Type': 'application/json'},
        data=_j.dumps({'username': user, 'password': PW}).encode())
    with urllib.request.urlopen(rq) as f:
        return (f.getheader('Set-Cookie') or '').split(';')[0]


def ensure_users():
    """在**被服務的那份複本**上建示範帳號（不改來源沙盒庫）。"""
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = DB
    import database as db
    import sqlite3
    made = []
    for un, dn, role in (('demo_mgr', '王經理', 'manager'),
                         ('demo_ed', '陳員工', 'data_entry')):
        c = sqlite3.connect(DB)
        ex = c.execute('SELECT id FROM sys_users WHERE username=?', (un,)).fetchone()
        c.close()
        if not ex:
            db.create_user(un, dn, role, PW)
            made.append(un)
    c = sqlite3.connect(DB)
    ids = {r[1]: r[0] for r in c.execute('SELECT id, username FROM sys_users')}
    n_hdr = c.execute('SELECT COUNT(*) FROM ob_header').fetchone()[0]
    n_art = c.execute('SELECT COUNT(*) FROM ob_articles').fetchone()[0]
    n_mdl = c.execute('SELECT COUNT(*) FROM model').fetchone()[0]
    c.close()
    return ids, made, n_hdr, n_art, n_mdl


def main():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e)
        return 2
    os.makedirs(SHOTS, exist_ok=True)
    print('=' * 96)
    print('Q6：5010 真形狀沙盒 · 使用者角度整條動線')
    print('=' * 96)
    ids, made, n_hdr, n_art, n_mdl = ensure_users()
    ck('P-0 前提：這是**真形狀**資料，不是空庫（空庫會綠得很好看）',
       n_hdr > 100 and n_art > 100,
       'ob_header=%d／ob_articles=%d／model=%d' % (n_hdr, n_art, n_mdl))
    ck('P-1 ★前提：Model 數 ＝ 0（＝129 現場的真實起點，manager 要自己建）',
       n_mdl == 0, 'model 實得 %d 筆；本次新建帳號 %s' % (n_mdl, made))
    st, h = call('/api/health', None)
    ck('P-2 服務是隔離沙盒（env=test、kind=test），不是本尊',
       st == 200 and h.get('env') == 'test',
       'health 實得 env=%s ok=%s' % (h.get('env'), h.get('ok')))

    mgr = login_cookie('demo_mgr')
    ed = login_cookie('demo_ed')
    SHOE = None
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        mctx = br.new_context(viewport={'width': 1900, 'height': 1050})
        # ★2026-08-06 修（**第 8 支**被 I-1 打斷的既有測試）：I-1（25731c1／00a6157）
        #   把全站 window.prompt/confirm 換成頁面內對話框後，`pg.on('dialog', …)`
        #   **結構上再也不會被觸發** → 本檔實得「①-c Model 真的建起來了 ← 實得 []」。
        #   ★沿用既有那一份回應器（D-42），不自寫第二份；它真的點產品自己的
        #     #atlas-dlg-ok，不 stub AtlasDialog（繞過就變成測試自己演一遍）。
        dlg.install(mctx)
        pg = mctx.new_page()
        answers = dlg.Answer(pg)      # ★原本是 {'v': None} ＋ pg.on('dialog')

        pg.goto(BASE + '/login', wait_until='domcontentloaded')
        shot(pg, '登入頁')
        pg.locator('#username').fill('demo_mgr')
        pg.locator('#password').fill(PW)
        pg.click('button[type=submit]')
        pg.wait_for_timeout(1500)

        # ── 步驟 A/B：manager 看到真形狀鞋型，右鍵建 Model（照 MODEL_SETUP_GUIDE）──
        pg.goto(BASE + '/ie-list', wait_until='networkidle')
        pg.wait_for_timeout(2500)
        rows = pg.locator('tr.mrow, tr.srow')
        ck('①-a manager 進列表頁看得到真形狀鞋型（不是空頁）', rows.count() > 0,
           '列表實得 %d 列' % rows.count())
        shot(pg, 'manager_IE鞋型列表_真形狀')

        srow = pg.locator('tr.srow').first
        if srow.count() == 0:
            srow = rows.first
        SHOE = (srow.inner_text() or '').strip().splitlines()[0][:24]
        srow.click(button='right')
        pg.wait_for_timeout(500)
        has_new = pg.locator('#ctx-newmodel').count() == 1
        ck('①-b 右鍵有「在此鞋型新增 Model」（手冊步驟 B 的入口）', has_new,
           '#ctx-newmodel 實得 %d 個' % pg.locator('#ctx-newmodel').count())
        shot(pg, 'manager_右鍵選單')

        answers['v'] = 'Q6-DEMO-01'
        if has_new:
            pg.locator('#ctx-newmodel').click()
            pg.wait_for_timeout(2000)
        # ★端點是 `/api/models`（`app.py:2445`）—— 用 `/api/model/list` 會拿到 404，
        #   然後「Model 沒建起來」看起來像產品壞了（第一版就是這樣紅的，實際上庫裡建好了）。
        st, ml = call('/api/models', mgr)
        _all = ml.get('models') or ml.get('items') or (ml if isinstance(ml, list) else [])
        mids = [m for m in _all if m.get('model_key') == 'Q6-DEMO-01']
        ck('①-c ★Model 真的建起來了（手冊說「輸入框是空的」＝系統不做自動建議）',
           len(mids) == 1, '實得 %s' % [m.get('model_key') for m in _all][:3])
        # 回傳鍵可能是 model_id 或 id —— 兩個都收，不臆測
        MID = (mids[0].get('model_id') or mids[0].get('id')) if mids else None
        shot(pg, 'manager_建好Model')

        if MID:
            pg.goto(BASE + '/ie-list', wait_until='networkidle')
            pg.wait_for_timeout(1800)
            mrow = pg.locator('tr.mrow[data-model="%d"]' % MID)
            if mrow.count():
                mrow.first.click(button='right')
                pg.wait_for_timeout(500)
                answers['v'] = 'Q6-DEMO-ART'
                if pg.locator('#ctx-addart').count():
                    pg.locator('#ctx-addart').click()
                    pg.wait_for_timeout(2200)
            st, al = call('/api/model/%d/arts' % MID, mgr)
            arts = al.get('arts') or al.get('items') or []
            keys = [a.get('art') if isinstance(a, dict) else a for a in arts]
            # ★這條原本寫成 `ck(..., True, ...)`——條件寫死 True ＝ 只印不驗，
            #   正是本輪在 c-2c A-4 修掉的同一個病。改成真的斷言掛上去的那個 ART 在裡面。
            ck('②-a ★掛得上 ART（手冊步驟 C）；驗的是**那個 ART 真的在清單裡**，不是「呼叫沒報錯」',
               'Q6-DEMO-ART' in keys, 'arts 實得 %s' % (keys[:5] or al))
            shot(pg, 'manager_掛上ART')

            st, asg = call('/api/model/%d/assign' % MID, mgr, 'POST',
                           {'user_id': ids['demo_ed']})
            ck('②-b 分派給編輯者（手冊步驟 D —— 漏了員工會什麼都看不到）',
               st == 200 and asg.get('ok'), 'HTTP %d %s' % (st, str(asg)[:60]))

            # ── 步驟：editor 端（獨立 context，避免共用 cookie jar 的假綠）──
            ectx = br.new_context(viewport={'width': 1900, 'height': 1050})
            dlg.install(ectx)          # ★同上：原生 dialog 已不存在（見 mctx 那段註）
            epg = ectx.new_page()
            epg.goto(BASE + '/login', wait_until='domcontentloaded')
            epg.locator('#username').fill('demo_ed')
            epg.locator('#password').fill(PW)
            epg.click('button[type=submit]')
            epg.wait_for_timeout(1500)
            epg.goto(BASE + '/ie-list', wait_until='networkidle')
            epg.wait_for_timeout(2000)
            who = epg.locator('#who').inner_text() if epg.locator('#who').count() else ''
            ck('③-0 ★前提自證：畫面上真的是**員工**在看（不是共用 session 的 manager）',
               '陳員工' in who or 'data_entry' in who, '#who 實得 %r' % who)
            ck('③-a 員工看得到分派給他的 Model',
               epg.locator('tr.mrow[data-model="%d"]' % MID).count() >= 1)
            shot(epg, 'editor_看得到分派的Model')

            epg.goto(BASE + '/ie-edit?model_id=%d&eolr=60&segment=cutting' % MID,
                     wait_until='networkidle')
            epg.wait_for_timeout(2000)
            shot(epg, 'editor_IE編輯頁_裁斷_EOLR60')

            body = epg.locator('body').inner_text()
            # ★2026-08-06 **翻面**（與已落地的裁定對齊，不是放寬）：本條原本守
            #   **F-073「整頁生産目標出現次數 ＝ 0」**，而 F-073 已由 **PR-122 正式失效**
            #   （payload 帶 production_target），F-104 復活 ＝ 生産目標**應該要在**。
            #   ∴ 舊斷言現在守的是一條**已作廢的地基條文**，實得「生産目標×16」判紅，
            #   但畫面是對的、地基也是對的，錯的是這條斷言。
            #   ★同型前例：隊列 3 已把 `test_f047_editor_manual_input` 的 TGT-* 九條翻面
            #     守 F-104（79/0 → 88/0，理由見 PR-122）——本條是同一批漏網的第 10 條。
            #   ★翻面後**更嚴**：不只要求那四個字在，還要求它出現在**取值欄**上
            #     （F-051：生産目標讀排程表，不是 3600÷標時 算出來的）。
            n_tgt = body.count('生産目標') + body.count('生產目標')
            ck('③-b ★F-104（F-073 已由 PR-122 失效）：整頁「生産目標」**必須出現**',
               n_tgt > 0, '實得 生産目標×%d／生產目標×%d'
               % (body.count('生産目標'), body.count('生產目標')))
            # ★選擇器**查實不猜**（第一版我猜 `.tgt`，實得 0 格判紅——那是我猜錯不是產品錯）：
            #   `ie_model_edit.html` 的 DER_CLASS 明寫 production_target → **`tg-out`**
            #   （F-104 把生産目標放回衍生欄家族，灰底鎖死）。
            _tg = epg.locator('tr[data-zone="裁斷機"] .tg-out')
            ck('③-b2 ★生産目標欄真的畫在裁斷機列上（class＝tg-out，F-104 衍生欄家族）',
               _tg.count() > 0, '裁斷機列的 tg-out 格數 ＝ %d' % _tg.count())

            for cls, v in (('part', 'Q6示範部件'), ('lay', '4'),
                           ('qty', '12'), ('cph', '300'), ('ac', '2')):
                loc = epg.locator('tr[data-zone="裁斷機"][data-seq="1"] input.%s' % cls)
                if loc.count():
                    loc.first.click()
                    loc.first.press_sequentially(v, delay=8)
            epg.wait_for_timeout(300)
            epg.click('#btn-save')
            epg.wait_for_timeout(2000)
            msg = epg.locator('#msg').inner_text()
            ck('③-c 員工填得下去也存得起來', '已儲存' in msg, '#msg 實得 %r' % msg)
            shot(epg, 'editor_填完存檔')

            epg.reload(wait_until='networkidle')
            epg.wait_for_timeout(2000)
            st, s60 = call('/api/model/%d/ie?eolr=60&segment=cutting' % MID, ed)
            got = [r for z in s60.get('zones', []) for r in z.get('rows', [])
                   if r.get('part_name') == 'Q6示範部件']
            ck('③-d ★重開後值還在（oracle ＝ 重讀一次，不是存檔當下的 DOM）',
               len(got) == 1, '實得 %d 列' % len(got))
            shot(epg, 'editor_重開值還在')

            # ★本輪 R4：EOLR 120 應該看得到同一份源頭欄
            epg.goto(BASE + '/ie-edit?model_id=%d&eolr=120&segment=cutting' % MID,
                     wait_until='networkidle')
            epg.wait_for_timeout(2000)
            st, s120 = call('/api/model/%d/ie?eolr=120&segment=cutting' % MID, ed)
            g120 = [r for z in s120.get('zones', []) for r in z.get('rows', [])
                    if r.get('part_name') == 'Q6示範部件']
            ck('④ ★★本輪修的 F-059：切到 EOLR 120，源頭欄**已經在那裡**（先前要重填一次）',
               len(g120) == 1,
               'EOLR120 實得 %d 列；實際人數 60=%s／120=%s'
               % (len(g120), got[0].get('actual_operators') if got else None,
                  g120[0].get('actual_operators') if g120 else None))
            shot(epg, 'editor_EOLR120_源頭欄已連動')

            # ★本輪 R11：鎖定前改得動（前提自證）→ 鎖定後改不動
            st, b = call('/api/model/%d/ie_row' % MID, ed, 'PUT',
                         {'eolr': 60, 'segment': 'cutting', 'zone': '裁斷機',
                          'seq': 1, 'actual_operators': '3'})
            ck('⑤-0 ★前提自證：鎖定**前**員工改得動（否則下一條是空測）',
               st == 200 and b.get('ok'), 'HTTP %d' % st)
            st, lk = call('/api/model/%d/lock' % MID, mgr, 'POST', {})
            ck('⑤-a manager 鎖定成功', st == 200 and lk.get('ok'),
               'HTTP %d %s' % (st, str(lk)[:70]))
            st, b2 = call('/api/model/%d/ie_row' % MID, ed, 'PUT',
                          {'eolr': 60, 'segment': 'cutting', 'zone': '裁斷機',
                           'seq': 1, 'actual_operators': '999'})
            ck('⑤-b ★★鎖定後員工**繞過畫面直打 API 也改不動**（修復前實得：HTTP 200 且真的寫進去）',
               st != 200 or not b2.get('ok'), 'HTTP %d %s' % (st, str(b2)[:80]))
            st, chk = call('/api/model/%d/ie?eolr=60&segment=cutting' % MID, ed)
            v = [r.get('actual_operators') for z in chk.get('zones', [])
                 for r in z.get('rows', []) if r.get('part_name') == 'Q6示範部件']
            ck('⑤-c ★被擋之後庫內真的沒被改成 999',
               v and float(v[0]) == 3.0, '實得 %r（應仍是 3.0）' % (v[0] if v else None))
            epg.reload(wait_until='networkidle')
            epg.wait_for_timeout(2000)
            shot(epg, 'editor_鎖定後_橫幅與凍結')
            ectx.close()
        br.close()

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('Q6 5010 動線： %d 綠 / %d 紅　截圖 %d 張' % (g, b, N[0]))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
