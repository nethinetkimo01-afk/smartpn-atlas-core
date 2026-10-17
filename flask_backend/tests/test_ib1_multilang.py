# -*- coding: utf-8 -*-
r"""I-B1 三語層驗收 —— `IE_UI_SPEC.md` §六 逐條真點（隊列 5，Jim 2026-08-06 令）。

## 判準（§六原文）

| 涵蓋 | 不涵蓋 |
|---|---|
| 欄位標題、按鈕、對話框、錯誤訊息、分區名、狀態文字 | 使用者輸入的文字、備註內容 |
| 工序名 `process_name_vi`、機種名 `machine_type.name_vi` | |

**無 vi 值 → 降級顯示 zh 並標示**（淡色括號），**不空白**。持久化 `localStorage('ie_lang')`。

## 本檔的三個結構性前提（都先自證，否則後面全是空測）

| # | 前提 |
|---|---|
| P-1 | 這個 Model 的 post 清單裡**真的有一組沒有 `name_vi`** —— 否則「降級」永遠測不到 |
| P-2 | 針車段**真的有一道有 `process_name_vi`、另一道沒有** —— 同上 |
| P-3 | 機種字典裡**真的有一列 `name_vi` 是空的** —— 同上 |

## 口徑

隔離庫 ＋ 隔離 `serve.py`（隨機 port），資料合成去識別化（`IB1-M1`／`IB1-SHOE`）。
夾具骨架沿用 `test_iui_layout.py`／`test_pr125_dynamic_post.py`，**不重造**。

## 紅向（Jim 令三條，由 `_ib1_redproof.py` 實體抽掉再跑，本檔只負責「抽掉之後會紅」）

① 移除語言表 → 標題全變 `⟪col.*⟫` → `V-0`／`V-1` 必紅
② 切 vi 仍顯示中文 → `V-1v`／`V-5` 必紅
③ 重整後語言未持久 → `V-8b` 必紅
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
# 預設寫暫存區:曾原地覆寫 DC 舊截圖(錯誤帳第 8 筆);要留證據才設 SMARTPN_TEST_OUT
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), 'screenshots', 'ib1_multilang')
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'ib1_%d.db' % os.getpid())
R = []
EOLR = 120
PW = 'uitest2026'
SHOT_N = [0]

# 裁斷機 post 三組：★第 3 組**刻意不給 name_vi**（P-1 的降級來源）
POST3 = [('印线', 'post_marking', 'In vạch', 120.0),
         ('削皮', 'post_skiving', 'Lạng da', 50.0),
         ('强式片皮', None, None, 60.0)]          # ← 沒有越文名
# 針車 主流 兩道：★第 2 道**刻意不給 process_name_vi**（P-2 的降級來源）
STITCH = [(1, '車鞋舌', 'May lưỡi gà'),
          (2, '壓線', None)]
MT_NOVI = '測試機種無越文'                        # ★P-3：字典裡一列空的 name_vi


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def freeport():
    if os.environ.get('RF_TEST_PORT'):   # 紅向修理隊:指定埠(隊別埠段),未設照舊隨機
        return int(os.environ['RF_TEST_PORT'])
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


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
    # 紅向修理隊 E1:截圖落在別的磁碟(TEMP 在 C:、worktree 在 D:)時 relpath 會丟 ValueError,整支驗收中斷;改印絕對路徑
    try:
        _rp = os.path.relpath(p, ROOT)
    except ValueError:
        _rp = p
    print('     [截圖] %s' % _rp.replace('\\', '/'))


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
    m = db.create_model('IB1-M1', 'IB1-SHOE', 'mgr')['model_id']
    db.add_art_to_model(m, 'IB1-ART-1', eolr=EOLR, user='mgr')
    c = sqlite3.connect(WORK)
    for i, (nm, lk, vi, _v) in enumerate(POST3, start=1):
        c.execute('INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,name_vi,'
                  'legacy_key,active) VALUES(?,?,?,?,?,?,?,1)',
                  (m, 'cutting', '裁斷機', i, nm, vi, lk))
    # ★P-3：字典裡塞一列**沒有越文名**的機種（`name_vi` NOT NULL → 用空字串）
    mseg = c.execute("SELECT segment FROM machine_type WHERE segment LIKE 'Stitch%' "
                     "LIMIT 1").fetchone()
    mseg = mseg[0] if mseg else 'Stitching'
    c.execute('INSERT OR IGNORE INTO machine_type(segment,seq,name_zh,name_vi) '
              'VALUES(?,?,?,?)', (mseg, 9001, MT_NOVI, ''))
    c.commit(); c.close()
    return db, m, ed, mseg


def txt(pg, sel):
    lo = pg.locator(sel)
    return lo.inner_text().strip() if lo.count() else '<找不到 %s>' % sel


def setlang(pg, code):
    """★真點語言鈕（不是直接改 localStorage）—— 使用者走的就是這條路（R6 真點）。"""
    pg.click('#lang-' + code)
    pg.wait_for_timeout(500)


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
    db, MID, EDID, MSEG = setup()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1',
               PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('I-B1 三語層驗收（IE_UI_SPEC §六）　port %d　EOLR=%d' % (port, EOLR))
    print('=' * 96)
    try:
        ck('P0 隔離 serve.py 起得來（前提自證）', wait_health(base), base)
        mgr = login_cookie(base, 'mgr')
        call(base, '/api/model/%d/assign' % MID, mgr, 'POST', {'user_id': EDID})
        ed = login_cookie(base, 'ed')
        # 裁斷機一道 ＋ post 值（第 1 組有越文名、第 3 組沒有）
        body = {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                'part_name': 'D1', 'mat_cat': '皮', 'layers_per_cut': 4,
                'qty_per_pair': 12, 'cut_per_hour': 300, 'interlock_cut': 1,
                'actual_operators': 2}
        st, w = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT', body)
        zc = next((z for z in call(base, '/api/model/%d/ie?eolr=%d&segment=cutting'
                                   % (MID, EOLR), ed)[1].get('zones', [])
                   if z.get('zone') == '裁斷機'), {})
        pf = zc.get('post_fields') or []
        pvs = [{'op_id': p['op_id'], 'label': p['label'], 'std': v, 'act': ''}
               for p, (_n, _k, _vi, v) in zip(pf, POST3)]
        call(base, '/api/model/%d/ie_rows' % MID, ed, 'POST',
             {'eolr': EOLR, 'segment': 'cutting',
              'rows': [dict(body, zone='裁斷機', post_values=pvs)]})
        # 機種字典裡挑一個**有**越文名的（給 V-7a 用）
        cx = sqlite3.connect(WORK)
        mt_ok = cx.execute("SELECT name_zh,name_vi FROM machine_type WHERE segment=? "
                           "AND name_vi<>'' ORDER BY seq LIMIT 1", (MSEG,)).fetchone()
        cx.close()
        # 針車主流兩道（一道有越文工序名、一道沒有）＋ 設備種類接機種字典
        for seq, zh, vi in STITCH:
            b = {'eolr': EOLR, 'segment': 'stitching', 'zone': '主流', 'seq': seq,
                 'process_name': zh, 'normal_time': 10.0 * seq, 'allowance_pct': 10,
                 'equipment_type': (mt_ok[0] if seq == 1 else MT_NOVI)}
            if vi:
                b['process_name_vi'] = vi
            call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT', b)

        # ── 前提自證（P-1〜P-3）──────────────────────────────────────────────
        print('\n-- 前提自證：降級的三個來源真的存在（否則「降級」是空測）--')
        ck('P-1 ★post 清單第 3 組**沒有 `label_vi`**（降級來源）',
           len(pf) == 3 and pf[0].get('label_vi') and not pf[2].get('label_vi'),
           '實得 %s' % [(p.get('label'), p.get('label_vi')) for p in pf])
        st2, sh2 = call(base, '/api/model/%d/ie?eolr=%d&segment=stitching' % (MID, EOLR), ed)
        zs = next((z for z in sh2.get('zones', []) if z.get('zone') == '主流'), {})
        rws = {r['seq']: r for r in (zs.get('rows') or [])}
        ck('P-2 ★針車第 1 道有 `process_name_vi`、第 2 道沒有（降級來源）',
           rws.get(1, {}).get('process_name_vi') == 'May lưỡi gà'
           and not rws.get(2, {}).get('process_name_vi'),
           '實得 1→%r／2→%r' % (rws.get(1, {}).get('process_name_vi'),
                                rws.get(2, {}).get('process_name_vi')))
        st3, mts = call(base, '/api/machine_types', ed)
        novi = [o for o in (mts.get('options') or []) if not (o.get('name_vi') or '').strip()]
        ck('P-3 ★機種字典裡有 %d 列沒有 `name_vi`（降級來源）' % len(novi),
           len(novi) >= 1 and mt_ok is not None,
           '無越文 %s／有越文樣本 %r' % ([o['name_zh'] for o in novi][:3], mt_ok))

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            CUT = base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (MID, EOLR)
            STI = base + '/ie-edit?model_id=%d&eolr=%d&segment=stitching' % (MID, EOLR)

            # ══ V-0 語言表本體 ═══════════════════════════════════════════════
            print('\n-- V-0 語言表在場、切換器在場、預設 zh --')
            pg.goto(CUT, wait_until='networkidle'); pg.wait_for_timeout(1200)
            meta = pg.evaluate("""()=>({
              broken: !!AtlasI18n._broken, keys: AtlasI18n._keys().length,
              zones: AtlasI18n._zones().length, langs: AtlasI18n.LANGS,
              cur: AtlasI18n.lang(),
              btns: [...document.querySelectorAll('#langsw button[data-lang]')]
                      .map(b=>b.getAttribute('data-lang'))
            })""")
            ck('V-0a ★語言表真的載進來了（不是 fail-safe 空殼）',
               not meta['broken'] and meta['keys'] >= 60 and meta['zones'] >= 18,
               '字串 %d 條／分區名 %d 個／broken=%s'
               % (meta['keys'], meta['zones'], meta['broken']))
            ck('V-0b ★三語切換器在頁頂（zh／en／vi 三顆）',
               meta['btns'] == ['zh', 'en', 'vi'] and meta['langs'] == ['zh', 'en', 'vi'],
               '實得 %s' % meta['btns'])
            ck('V-0c ★沒有任何 `⟪key⟫`（缺翻譯的 fail-loud 記號）出現在畫面上',
               '⟪' not in pg.locator('body').inner_text(), 'zh 版全頁掃過')
            ck('V-0d 預設語言 ＝ zh（`localStorage` 沒值時）', meta['cur'] == 'zh',
               '實得 %r' % meta['cur'])
            shot(pg, 'zh_編輯頁_裁斷機')

            # ══ V-1 欄位標題（§六「欄位標題」）══════════════════════════════
            print('\n-- V-1 欄位標題三語 --')
            H = 'table.zt[data-zone="裁斷機"] tr.hdr2 th[data-col="%s"]'
            zh_t = (txt(pg, H % 'part_name'), txt(pg, H % 'theory_operators'))
            # ★紅向修理隊 E1(2026-10-17):欄名一律照 Jim 的 Excel(BT-18,DC `1_規格/02_確認結果.md:10010`;
            #   C-310/C-505 起執行期讀 Excel,flask_backend/ie_excel_source.py:46 Excel 欄名「部件」→ part_name)。
            #   ∴ zh 表頭是「部件」,不是舊系統自取的「部件名稱」。
            ck('V-1z zh：部件／理論人數', zh_t == ('部件', '理論人數'), '實得 %s' % (zh_t,))
            setlang(pg, 'vi')
            vi_t = (txt(pg, H % 'part_name'), txt(pg, H % 'theory_operators'))
            ck('V-1v ★★vi：欄位標題**真的變了**（Chi tiết／Số người lý thuyết,依 20261010 v2 條 4）',
               vi_t == ('Chi tiết', 'Số người lý thuyết'), '實得 %s' % (vi_t,))
            setlang(pg, 'en')
            en_t = (txt(pg, H % 'part_name'), txt(pg, H % 'theory_operators'))
            ck('V-1e en：Part Name／Theoretical MP',
               en_t == ('Part Name', 'Theoretical MP'), '實得 %s' % (en_t,))
            ck('V-1x ★三語**互不相同**（否則「切了」可能只是換了個變數名）',
               len({zh_t, vi_t, en_t}) == 3, '%s／%s／%s' % (zh_t, vi_t, en_t))

            # ══ V-2 按鈕 ＋ V-3 分區名 ＋ V-4 狀態文字 ══════════════════════
            print('\n-- V-2 按鈕／V-3 分區名／V-4 狀態文字 --')
            setlang(pg, 'vi')
            b_vi = (txt(pg, '#btn-save'), txt(pg, '#btn-back'), txt(pg, '#btn-retry'))
            ck('V-2 ★按鈕三語（儲存／返回／重新連線 → Lưu／← Quay lại／Kết nối lại）',
               b_vi == ('Lưu', '← Quay lại', 'Kết nối lại'), '實得 %s' % (b_vi,))
            z_vi = txt(pg, 'span[data-zone-name="裁斷機"]')
            ck('V-3a ★★分區名三語（裁斷機 → Máy chặt）', z_vi == 'Máy chặt', '實得 %r' % z_vi)
            zkey = pg.locator('tr.zone-h[data-zone-h="裁斷機"]').count()
            ck('V-3b ★★★`data-zone*` 仍是**原始中文鍵**（選擇器／payload／後端比對全靠它；'
               '跟著翻譯就會安靜地把整組既有斷言與存檔口打斷）', zkey == 1,
               'tr.zone-h[data-zone-h="裁斷機"] 命中 %d 個' % zkey)
            ck('V-4a ★狀態文字：離線橫幅走語言表',
               txt(pg, '#offbar-txt').startswith('📴 Không kết nối'),
               '實得 %r' % txt(pg, '#offbar-txt')[:40])
            ck('V-4b ★狀態文字：段合計標籤走語言表',
               txt(pg, '#lab-seg-mp').startswith('Tổng nhân lực lý thuyết'),
               '實得 %r' % txt(pg, '#lab-seg-mp'))
            ck('V-4c ★說明列（#legend）走語言表，不是硬編中文',
               'ô bạn phải nhập' in txt(pg, '#legend'), '實得 %r…' % txt(pg, '#legend')[:48])
            ck('V-4d ★vi 版也沒有任何 `⟪key⟫`（漏翻的 key 會在這裡現形）',
               '⟪' not in pg.locator('body').inner_text(), 'vi 版全頁掃過')
            shot(pg, 'vi_編輯頁_裁斷機')

            # ══ V-5 工序名 process_name_vi（§六 點名項）══════════════════════
            print('\n-- V-5 ★工序名：vi 模式編輯 `process_name_vi`，無值降級顯示 zh --')
            pg.goto(STI, wait_until='networkidle'); pg.wait_for_timeout(1200)
            S = 'table.zt[data-zone="主流"] tbody tr[data-seq="%d"] '
            n1 = pg.evaluate("""()=>{
              const tr=document.querySelector('table.zt[data-zone="主流"] tbody tr[data-seq="1"]');
              const i=tr.querySelector(':is(input,select).pnvi');
              return i? {v:i.value, ph:i.placeholder, fb:i.getAttribute('data-i18n-fb')} : null;
            }""")
            n2 = pg.evaluate("""()=>{
              const tr=document.querySelector('table.zt[data-zone="主流"] tbody tr[data-seq="2"]');
              const i=tr.querySelector(':is(input,select).pnvi');
              return i? {v:i.value, ph:i.placeholder, fb:i.getAttribute('data-i18n-fb')} : null;
            }""")
            ck('V-5a ★★vi 模式的工序名欄 ＝ `:is(input,select).pnvi`（`process_name_vi` 自己那一欄，'
               '不是把中文欄翻譯後存回去）', bool(n1) and n1['v'] == 'May lưỡi gà',
               '實得 %r' % (n1,))
            ck('V-5b ★★★無 vi 值 → **降級顯示 zh 並標示，不空白**（placeholder ＝「壓線 (zh)」）',
               bool(n2) and n2['v'] == '' and n2['ph'] == '壓線 (zh)' and n2['fb'] == '1',
               '實得 %r' % (n2,))
            ck('V-5c ★中文原名**一個字都沒被動到**（後端仍回原值）',
               rws.get(2, {}).get('process_name') == '壓線',
               '庫內 process_name=%r' % rws.get(2, {}).get('process_name'))
            zh_pn = pg.evaluate("""()=>{
              document.querySelector('#lang-zh').click();
              return 1;
            }""")
            pg.wait_for_timeout(600)
            back = pg.evaluate("""()=>{
              const tr=document.querySelector('table.zt[data-zone="主流"] tbody tr[data-seq="2"]');
              return {pn: (tr.querySelector(':is(input,select).pn')||{}).value,
                      pnvi: !!tr.querySelector(':is(input,select).pnvi')};
            }""")
            ck('V-5d ★切回 zh：名稱欄換回 `:is(input,select).pn` 且值 ＝ 壓線（兩欄不互相覆蓋）',
               back['pn'] == '壓線' and back['pnvi'] is False, '實得 %r' % (back,))

            # ══ V-6 post 工序名 label_vi ════════════════════════════════════
            print('\n-- V-6 ★post 徽章工序名：label_vi，無值降級 --')
            pg.goto(CUT, wait_until='networkidle'); pg.wait_for_timeout(1200)
            setlang(pg, 'vi')
            bd = pg.evaluate("""()=>{
              const tr=document.querySelector('table.zt[data-zone="裁斷機"] tbody tr[data-seq="1"]');
              // 【依 BT-38 / C-861(10_SPEC 8-4-4,取代 8-4-3):post 固定每組三欄全展開、無折疊;§5-3「預設收合成徽章」已連帶失效;徽章節點已自 ie_model_edit.html 移除】:徽章已移除,工序名改量組頭標籤 `.plabel`(同一個 postLabelHtml 產出,label_vi／降級規則不變)
              return [...document.querySelectorAll('table.zt[data-zone="裁斷機"] th[data-ph1] .plabel')].map(e=>e.textContent.trim());
            }""")
            ck('V-6a ★★有 `label_vi` 的組 → 徽章顯示越文（In vạch）',
               any(b.startswith('In vạch') for b in bd), '實得 %s' % bd)
            ck('V-6b ★★★沒有 `label_vi` 的組 → 顯示中文 ＋（zh）標示，**不空白**',
               any(('强式片皮' in b and '(zh)' in b) for b in bd), '實得 %s' % bd)
            # V-6c(徽章文字仍帶標時數字)【作廢】依 BT-38 / C-861(8-4-4):徽章節點已移除,組頭標籤只有工序名、不再帶標時;
            #   標時數字在三欄的輸入格裡(值未因此改動,由 test_iui_layout L-3x/L-3e 與逐格對帳另行覆蓋)。
            print('  [作廢] V-6c 徽章帶標時數字(依 BT-38 / C-861,徽章已移除)')
            shot(pg, 'vi_編輯頁_post徽章_含降級標示')

            # ══ V-7 機種名 machine_type.name_vi ═════════════════════════════
            print('\n-- V-7 ★機種名：字典 name_vi，無值降級；存值永遠是 name_zh --')
            pg.goto(STI, wait_until='networkidle'); pg.wait_for_timeout(1200)
            setlang(pg, 'vi')
            # ★★C-741（2026-08-21，E8／G-32）：★機種那一格★已經是真的 `<select>` ——
            #   ①`<datalist id="mtlist">` **不再輸出**（沒有人用的那一份清單必然先過期，D-42）
            #     ⇒ ★顯示名改從 `<select>` 自己的 `<option>` 文字讀（★那才是使用者真的看到的字）；
            #   ②`list=` 屬性跟著不見 ⇒ ★「有沒有下拉」的判準改成【tag 是不是 SELECT】。
            #   ★兩個欄名都認（`eq` 舊路／`s-machine_type` 現行）—— ★只認一個會讓這一條
            #     在另一條路上安靜地量不到東西（C-318 記過同型）。
            mt = pg.evaluate("""(a)=>{
              const inp=document.querySelector('table.zt[data-zone="主流"] tbody '
                       +'tr[data-seq="1"] :is(input,select).eq, '
                       +'table.zt[data-zone="主流"] tbody '
                       +'tr[data-seq="1"] :is(input,select).s-machine_type');
              const src = (inp && inp.tagName==='SELECT') ? inp
                        : document.getElementById('mtlist');
              if(!src) return {none:true};
              const q=v=>{const o=src.querySelector('option[value="'+CSS.escape(v)+'"]');
                          return o? (o.getAttribute('label') || o.textContent) : null;};
              const alt=[...document.querySelectorAll('.i18n-alt')].map(e=>e.textContent.trim());
              return {n:src.querySelectorAll('option').length, ok:q(a[0]), novi:q(a[1]),
                      alt:alt, stored: inp? inp.value : null,
                      tag: inp? inp.tagName : null,
                      hasList: inp? (inp.getAttribute('list')||'') : null};
            }""", [mt_ok[0], MT_NOVI])
            # ★紅向修理隊 E1(2026-10-17):合約已改 —— 機器顯示名 ＝【序號. 越文 中文】
            #   (C-500,Jim 2026-08-18 原檔《所用工具》逐格格式;唯一表述 flask_backend/database.py:11274
            #   `machine_label()`,前端 ie_model_edit.html `mtOptionsFor()` 加序號)。
            #   ∴ V-7a 改驗:顯示名 ＝ 「<數字>. 」＋ 越文 ＋ 空格 ＋ 中文(越文必在、中文必在、順序固定)。
            _lab = (mt['ok'] or '')
            _pre, _sep, _rest = _lab.partition('. ')
            ck('V-7a ★★機種字典有 `name_vi` → 下拉顯示名 ＝ 序號. 越文 中文（%r → %r）'
               % (mt_ok[0], mt_ok[1]),
               _sep == '. ' and _pre.isdigit() and _rest == '%s %s' % (mt_ok[1], mt_ok[0]),
               '實得 %r' % mt['ok'])
            ck('V-7b ★★★機種**沒有** `name_vi` → 顯示中文 ＋（zh），不空白',
               mt['novi'] == (MT_NOVI + ' (zh)'), '實得 %r' % mt['novi'])
            # ★★C-741:「有下拉」的判準從 `list=='mtlist'` 改成【tag 是 SELECT】——
            #   ★這是**變嚴**不是放寬:`list=` 只是「旁邊掛了一張建議清單、仍然可以亂打」,
            #   ★`<select>` 是「清單以外的值連打都打不進去」。
            ck('V-7c ★★★存值一個位元都沒變：格子裡仍是 `name_zh`（%r）—— 翻譯只做在顯示面，'
               '否則同一台機器在庫裡會有兩個名字，而編制表是用 name_zh 對的' % mt_ok[0],
               mt['stored'] == mt_ok[0] and mt['tag'] == 'SELECT',
               '實得 值=%r tag=%r list=%r' % (mt['stored'], mt['tag'], mt['hasList']))
            ck('V-7d ★格子底下有唯讀的外語副名（看得到，不必展開下拉）',
               any(x == mt_ok[1] for x in (mt['alt'] or [])), '實得 %s' % (mt['alt'] or [])[:4])
            shot(pg, 'vi_編輯頁_針車_工序名與機種名')

            # ══ V-8 持久化 localStorage('ie_lang') ══════════════════════════
            print('\n-- V-8 ★持久化：localStorage(\'ie_lang\') --')
            ls = pg.evaluate("()=>localStorage.getItem('ie_lang')")
            ck('V-8a ★切語言後寫進 `localStorage(\'ie_lang\')`', ls == 'vi', '實得 %r' % ls)
            pg.reload(wait_until='networkidle'); pg.wait_for_timeout(1400)
            after = pg.evaluate("""()=>({
              lang: AtlasI18n.lang(),
              th: (document.querySelector('table.zt[data-zone="主流"] tr.hdr2 '
                   +'th[data-col="process_name"]')||{}).textContent,
              on: (document.querySelector('#langsw button.on')||{}).getAttribute
                  ? document.querySelector('#langsw button.on').getAttribute('data-lang') : null
            })""")
            ck('V-8b ★★★**重整之後語言還在**（vi），欄位標題仍是越文，切換器仍停在 vi',
               after['lang'] == 'vi' and (after['th'] or '').strip() == 'Công đoạn'
               and after['on'] == 'vi', '實得 %r' % (after,))
            shot(pg, 'vi_重整後語言仍在')

            # ══ V-9 切語言不吃掉還沒存的輸入 ════════════════════════════════
            print('\n-- V-9 ★切語言 ＝ 重繪，重繪不得沖掉還沒存的輸入 --')
            ac = pg.locator('table.zt[data-zone="主流"] tbody tr[data-seq="1"] :is(input,select).ac')
            ac.click(); ac.press('Control+a'); ac.press_sequentially('33', delay=15)
            pg.wait_for_timeout(200)
            setlang(pg, 'en')
            keep = pg.locator('table.zt[data-zone="主流"] tbody tr[data-seq="1"] '
                              ':is(input,select).ac').input_value()
            ck('V-9 ★★填到一半切語言，**還沒存的值仍在**（33）——'
               '重繪沖掉輸入是靜默資料遺失', keep == '33', '切語言後實得 %r' % keep)

            # ══ V-10 存檔訊息 ＋ 錯誤訊息外框走語言表 ═══════════════════════
            print('\n-- V-10 狀態文字：存檔成功／存檔失敗的外框句 --')
            setlang(pg, 'vi')
            pg.click('#btn-save'); pg.wait_for_timeout(1800)
            m_ok = txt(pg, '#msg')
            ck('V-10a ★存檔成功訊息走語言表（Đã lưu …）', m_ok.startswith('Đã lưu'),
               '實得 %r' % m_ok)
            bad = pg.locator('table.zt[data-zone="主流"] tbody tr[data-seq="1"] :is(input,select).nt')
            bad.click(); bad.press('Control+a'); bad.press_sequentially('abc', delay=15)
            pg.click('#btn-save'); pg.wait_for_timeout(1800)
            m_bad = txt(pg, '#msg')
            ck('V-10b ★★存檔失敗訊息的**外框句**走語言表（Chưa lưu được: …）',
               m_bad.startswith('Chưa lưu được:'), '實得 %r' % m_bad)
            # ── 隊列 5b：後端錯誤句代碼化 ────────────────────────────────────
            ck('V-10c ★★★**後端錯誤句本體也翻了**（`error_key` → 語言表）：'
               '第 N 道前綴 ＋ 句型都是越文', 'Công đoạn 1:' in m_bad
               and 'phải là số' in m_bad, '實得 %r' % m_bad)
            ck('V-10d ★★★連句子裡的**欄名**都翻了（`fk` → `col.normal_time`）——'
               '只翻句型不翻欄名 ＝ 翻一半（「正常時間 phải là số」）',
               'Thời gian bình thường' in m_bad and '正常時間' not in m_bad,
               '實得 %r' % m_bad)
            bd_cell = pg.evaluate("""()=>{
              const tr=document.querySelector('table.zt[data-zone="主流"] tbody tr[data-seq="1"]');
              return {bad:[...tr.querySelectorAll(':is(input,select).bad')].map(e=>e.className),
                      note:(document.getElementById('badnote')||{}).textContent||''};
            }""")
            ck('V-10e ★★★翻譯**沒有把「指名到格」打斷**：那一格仍是紅框'
               '（定位吃的是後端原句 `e.raw`，不是翻譯後的句子）',
               any('nt' in c.split() for c in (bd_cell['bad'] or [])),
               '實得紅框欄 %s' % bd_cell['bad'])
            shot(pg, 'vi_存檔失敗_錯誤訊息外框')
            # 還原成合法值，免得污染後面的斷言
            bad.click(); bad.press('Control+a'); bad.press_sequentially('10', delay=15)
            pg.wait_for_timeout(200)

            # ══ V-11 回 zh 全部復原 ═════════════════════════════════════════
            print('\n-- V-11 切回 zh：全部回中文（沒有殘留外語） --')
            setlang(pg, 'zh')
            pg.wait_for_timeout(400)
            z_back = (txt(pg, '#btn-save'),
                      txt(pg, 'table.zt[data-zone="主流"] tr.hdr2 th[data-col="process_name"]'),
                      txt(pg, 'span[data-zone-name="主流"]'))
            ck('V-11 ★切回 zh：儲存／工序／流程名稱／主流',
               z_back == ('儲存', '工序／流程名稱', '主流'), '實得 %s' % (z_back,))
            ck('V-Z 全程 0 個 JS 例外', not errs, '實得 %d 個：%s' % (len(errs), errs[:2]))
            shot(pg, 'zh_切回中文_編輯頁')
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
    print('I-B1 三語層驗收： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('★不涵蓋（§六原文）：使用者輸入的文字、備註內容')
    print('★已知缺口：**後端錯誤句本體仍是中文**（外框句已三語）——隊列 5b 另修，不在此宣稱')
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
