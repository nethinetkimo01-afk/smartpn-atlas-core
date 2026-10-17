# -*- coding: utf-8 -*-
r"""I-G 隊列 6：**十一種狀態畫面各一張截圖** ＋ **三語各一張**（列表頁／編輯頁）。

> 依 `IE_UI_SPEC.md` §五「狀態層」全表（12 條，含 §五第 3 列「無分派(editor)」）
> ＋ §七驗收第 5 項「十一種狀態畫面各一張截圖，**訊息人看得懂**」、
>   第 6 項「三語切換，欄位標題與工序名都變」。
>
> `TASK_BOARD.md:135` 記的「十一種」＝ 骨架／無 Model／離線／駁回／必填指名／鎖定／
> 存檔中·成功·失敗／權限不足／分區 0 列。**本檔多拍一張「無分派」**（§五表裡有，
> 十一種的數法漏掉它）—— 寧可多一張，不要少一種狀態沒人看過。

## 為什麼不是「跑一跑截個圖」

截圖本身**證明不了任何事**：畫面長什麼樣是人眼判斷，而人眼要能判斷的前提是
「這張圖真的是那個狀態」。∴ 每一張都先**斷言那個狀態真的成立**（DOM 實得），
斷言過了才截圖。截圖是給中樞審的證物，斷言是證明證物沒拍錯東西。

★三語不驗「有字」而驗「**三種語言互不相同**」——
  只驗有字的話，語言表整份壞掉退回中文也是綠的（那正是 §六 fail-loud 要防的形狀）。

## 口徑

隔離庫（`%TEMP%\igs_<pid>.db`）＋ 隔離 `serve.py`（隨機 port）。
資料全合成去識別化：`IGS-SHOE`／`IGS-M1`／`IGS-M2`／`IGS-ART-1`。**未接任何真形狀複本。**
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
BATCH = 'IG_20260806_states'
# 預設寫暫存區:曾原地覆寫 DC 舊截圖(錯誤帳第 8 筆);要留證據才設 SMARTPN_TEST_OUT
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), 'screenshots', BATCH)
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'igs_%d.db' % os.getpid())
R = []
EOLR = 120
PW = 'igstest2026'
SHOT_N = [0]
SHOE = 'IGS-SHOE'
MK1, MK2 = 'IGS-M1', 'IGS-M2'
SHOE2 = 'IGS-SHOE2'                      # ★只建鞋型、底下不建 Model —— §五「無 Model」那張
ART1 = 'IGS-ART-1'
SRC1 = [(1, 'IGS 工序甲', 12.0), (2, 'IGS 工序乙', 18.0), (3, 'IGS 工序丙', 24.0)]
# ★堆疊的特徵字：存檔失敗那一張**不得**出現這些（§五「不顯示堆疊」）
STACK_MARKS = ('Traceback', 'File "', 'line 1', 'at Object', '<anonymous>',
               'sqlite3.', 'werkzeug', '  at ')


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
    """★截圖**只在斷言過之後**呼叫 —— 不驗就拍等於拍了不知道是什麼的東西。"""
    SHOT_N[0] += 1
    p = os.path.join(SHOTS, '%02d_%s.png' % (SHOT_N[0], name))
    try:
        pg.screenshot(path=p, full_page=True)
        print('     [截圖] %s' % os.path.relpath(p, ROOT).replace('\\', '/'))
    except Exception as e:
        print('     [截圖失敗] %s：%s' % (name, e))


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
    for un, dn, role in (('mgr', '王經理', 'manager'), ('ed', '陳員工', 'data_entry'),
                         ('ed2', '李員工', 'data_entry'), ('ro', '林唯讀', 'read_only')):
        db.create_user(un, dn, role, PW)
    c = sqlite3.connect(WORK)
    c.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at)"
              " VALUES (?,?,1,datetime('now'),datetime('now'))", (SHOE, EOLR))
    hid = c.execute('SELECT last_insert_rowid()').fetchone()[0]
    for seq, nm, stt in SRC1:
        c.execute('INSERT INTO ie_process (header_id, art, segment, zone, seq,'
                  ' process_name, standard_time, value_type)'
                  " VALUES (?,?,'stitching','主流',?,?,?,'manual')", (hid, ART1, seq, nm, stt))
    c.commit()
    ids = {u: c.execute('SELECT id FROM sys_users WHERE username=?', (u,)).fetchone()[0]
           for u in ('ed', 'ed2', 'ro')}
    c.close()
    return db, ids


def ui_login(ctx, base, user):
    pg = ctx.new_page()
    pg.goto(base + '/login', wait_until='domcontentloaded')
    pg.locator('#username').fill(user)
    pg.locator('#password').fill(PW)
    pg.click('button[type=submit]')
    pg.wait_for_timeout(1200)
    return pg


def dlg_prompt(pg, value):
    """真點頁面內對話框（`atlas_dialog.js`）：等它出現 → 填 → 按確認。"""
    pg.wait_for_selector('#atlas-dlg', timeout=6000)
    pg.locator('#atlas-dlg-input').fill(value)
    pg.click('#atlas-dlg-ok')
    pg.wait_for_timeout(900)


def edit_url(base, mid):
    return base + '/ie-edit?model_id=%d&eolr=%d' % (mid, EOLR)


def open_edit(pg, base, mid, seg=None):
    pg.goto(edit_url(base, mid), wait_until='networkidle')
    pg.wait_for_timeout(900)
    if seg:
        # ★頁籤鈕 id ＝ `tab-<segment>`（`renderTabs()`）—— 真點它，不呼叫 `setSeg()`
        pg.click('#tab-%s' % seg)
        pg.wait_for_timeout(900)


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
    db, UID = setup()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1',
               PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('I-G 隊列 6：十一種狀態截圖 ＋ 三語截圖　port %d　EOLR=%d　批號 %s'
          % (port, EOLR, BATCH))
    print('=' * 96)
    try:
        ck('P-0 隔離 serve.py 起得來（前提自證）', wait_health(base), base)
        mgr_ck = login_cookie(base, 'mgr')
        ed_ck = login_cookie(base, 'ed')

        # ── 建置：M1（掛 ART，有內容）／M2（不掛 ART，無內容）───────────────
        st, m1 = call(base, '/api/model/create', mgr_ck, 'POST',
                      {'model_key': MK1, 'display_name': MK1})
        st, m2 = call(base, '/api/model/create', mgr_ck, 'POST',
                      {'model_key': MK2, 'display_name': MK2})
        MID1 = m1.get('model_id') or m1.get('id') or 0
        MID2 = m2.get('model_id') or m2.get('id') or 0
        call(base, '/api/model/%d/add_art' % MID1, mgr_ck, 'POST', {'art': ART1, 'eolr': EOLR})
        call(base, '/api/model/%d/assign' % MID1, mgr_ck, 'POST', {'user_id': UID['ed']})
        st, sh1 = call(base, '/api/model/%d/ie?eolr=%d&segment=stitching' % (MID1, EOLR), mgr_ck)
        n1 = sum(len(z.get('rows') or []) for z in (sh1.get('zones') or []))
        # ★分區骨架是**依段別固定給的**（不是有資料才長出來）——∴「不掛 ART 的 Model」
        #   在多數段仍會回一堆空分區，而 `renderGrid()` 的「無 Model」分支條件是
        #   **zones 整個為空**。哪一段真的回空，用實得決定，不用猜的（第一版就是猜錯）。
        SEG_ALL = ('cutting', 'stitching', 'assembly', 'stf')
        z2 = {}
        for sg in SEG_ALL:
            st, s2 = call(base, '/api/model/%d/ie?eolr=%d&segment=%s' % (MID2, EOLR, sg), mgr_ck)
            z2[sg] = [(zz.get('zone'), len(zz.get('rows') or []))
                      for zz in (s2.get('zones') or [])]
        print('     [實得] M2（未掛 ART）逐段分區：%s'
              % {k: (len(v), sum(n for _, n in v)) for k, v in z2.items()})
        EMPTY_SEG = [sg for sg in SEG_ALL if not z2[sg]]
        ck('P-1 前提自證：M1 **有** IE 內容（%d 道）、M2 **一道都沒有**（逐段合計 %d 道）'
           % (n1, sum(sum(n for _, n in v) for v in z2.values())),
           MID1 > 0 and MID2 > 0 and n1 == len(SRC1)
           and sum(sum(n for _, n in v) for v in z2.values()) == 0,
           'M1=%d／M2=%d；zones 整個為空的段＝%s' % (MID1, MID2, EMPTY_SEG or '無'))

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            errs = []

            def newctx():
                return br.new_context(viewport={'width': 1600, 'height': 1000})

            ectx = newctx()
            epg = ui_login(ectx, base, 'ed')
            epg.on('pageerror', lambda e: errs.append('ed:' + str(e)))

            # ══ 狀態 1／12：載入中 = 骨架列（不是空白也不是轉圈）═══════════════
            print('\n' + '═' * 92)
            print('【狀態 1/12】載入中 —— 骨架列')
            print('═' * 92)
            hold = {'on': True}

            def slow_ie(route):
                # ★把載入 API 押住 → 骨架必然在畫面上停留夠久，可以拍到它。
                #   不押住的話本機幾十毫秒就過去了，「拍不到」會被誤讀成「沒有骨架」。
                # ★這裡的 sleep **可以**用（S-06 那裡不行）：`showSkeleton()` 在
                #   `load()` 發 fetch **之前**就已同步畫進 DOM，∴ 即使 sync API 的
                #   handler 阻塞了主執行緒，骨架也早就在畫面上等著被拍。
                #   S-06 要驗的則是「請求在飛的當下」按鈕的狀態 —— 阻塞會直接毀掉那個時點。
                if hold['on']:
                    time.sleep(4)
                route.continue_()

            epg.route('**/api/model/*/ie?*', slow_ie)
            epg.goto(edit_url(base, MID1), wait_until='commit')
            epg.wait_for_selector('#st-loading', timeout=8000)
            sk = epg.locator('#st-loading .skel').count()
            spin = epg.evaluate("()=>document.querySelectorAll('#grid .spinner,#grid img').length")
            txt = epg.locator('#st-loading b').inner_text()
            ck('S-01a ★載入中畫的是**骨架列**（實得 %d 條 .skel），不是空白也不是轉圈'
               '（轉圈元件 %d 個）' % (sk, spin), sk >= 6 and spin == 0,
               '#st-loading 在場／骨架 %d 條' % sk)
            ck('S-01b ★而且有一句人看得懂的話（實得 %r）' % txt, bool(txt.strip()), txt)
            shot(epg, '狀態01_載入中_骨架列')
            # ★先等在飛的那一發回來**再** unroute：handler 還沒 continue 就把路由拆掉
            #   會噴「Route is already handled」，而那是測試自己的錯、不是產品的錯。
            hold['on'] = False
            epg.wait_for_timeout(5000)
            epg.unroute('**/api/model/*/ie?*')

            # ══ 狀態 2／12：無 Model ═══════════════════════════════════════════
            # ★§五那一列寫的是「明確文字：『這個鞋型還沒有 Model』**＋ manager 才見的
            #   「新增 Model」**」——「manager 才見」這半句就指明它是**列表頁**的狀態，
            #   不是編輯頁。第一版拿「沒有 IE 內容的 Model」去拍編輯頁，拍錯了對象：
            #   分區骨架是依段別固定給的，未掛 ART 的 Model 照樣回一堆空分區
            #   ∴ 永遠走不到 `renderGrid()` 的 nomodel 分支（實得見 P-1 那行）。
            print('\n【狀態 2/12】無 Model（列表頁：有鞋型、底下還沒有 Model）')
            mctx = newctx()
            mpg = ui_login(mctx, base, 'mgr')
            mpg.on('pageerror', lambda e: errs.append('mgr:' + str(e)))
            mpg.goto(base + '/ie-list', wait_until='networkidle'); mpg.wait_for_timeout(900)
            ck('S-02a 前提自證：**manager 才見**的「新增鞋型」入口在場',
               mpg.locator('#btn-new-shoe').is_visible(),
               '按鈕文字 %r' % mpg.locator('#btn-new-shoe').inner_text())
            mpg.click('#btn-new-shoe')
            dlg_prompt(mpg, SHOE2)
            row = mpg.locator('tr.mrow[data-shoe="%s"]' % SHOE2)
            t2 = row.inner_text() if row.count() else ''
            ck('S-02b ★無 Model：講清楚**為什麼沒有東西**（不是一張空表、也不是靜靜留白）。'
               '實得該列文字 %r' % t2.replace('\n', ' ')[:56],
               row.count() == 1 and len(t2.strip()) > 8 and '⟪' not in t2,
               '命中 %d 列' % row.count())
            shot(mpg, '狀態02_無Model_列表頁')
            mctx.close()

            # ══ 狀態 3／12：無分派（editor 列表頁）════════════════════════════
            print('\n【狀態 3/12】無分派（editor）')
            e2ctx = newctx()
            e2pg = ui_login(e2ctx, base, 'ed2')       # ★ed2 什麼都沒被分派
            e2pg.on('pageerror', lambda e: errs.append('ed2:' + str(e)))
            e2pg.goto(base + '/ie-list', wait_until='networkidle'); e2pg.wait_for_timeout(900)
            # ★★紅向修理隊 E1(2026-10-17):合約已改 —— IE 總表上方那條藍底說明列(含 #hint-mine)
            #   整條移除(DC `1_規格/M1_IE/10_SPEC.md:1379` 5-9-4-2 第 1 件;C-910)。
            #   ∴ S-03 改驗:說明列節點數 0,且「我的」標記 0 個(ed2 確實 0 筆分派)。
            n_hint = e2pg.locator('#hint-mine').count() + e2pg.locator('div.hint').count()
            mine_n = e2pg.locator('td.mineflag .tag-mine').count()
            ck('S-03 ★★無分派：畫面上「我的」標記 0 個,且說明列已移除(5-9-4-2)。'
               '實得說明列節點 %d／「我的」標記 %d 個' % (n_hint, mine_n),
               mine_n == 0 and n_hint == 0,
               '前提自證：ed2 確實 0 筆分派')
            shot(e2pg, '狀態03_無分派_editor列表頁')
            e2ctx.close()

            # ══ 狀態 4／12：分區 0 列 ═════════════════════════════════════════
            print('\n【狀態 4/12】分區 0 列')
            # ★判「哪個分區是 0 列」要以**後端實得**為準，不能用「畫面上有沒有填了值的格」
            #   —— 空白新增列的部分欄本來就有預設值（如放寬率），第一版拿它當
            #   「有資料」的判準，於是 8 個分區全被算成非空、0 個 0 列分區（假紅）。
            st, shc = call(base, '/api/model/%d/ie?eolr=%d&segment=cutting' % (MID1, EOLR),
                           ed_ck)
            back = {(zz.get('zone') or ''): len(zz.get('rows') or [])
                    for zz in (shc.get('zones') or [])}
            zero_zones = [z for z, n in back.items() if n == 0]
            print('     [實得] cutting 段後端逐分區列數：%s' % back)
            ck('S-04a 前提自證：後端**真的有 0 列的分區**（%d／%d 個分區）'
               % (len(zero_zones), len(back)), len(zero_zones) > 0, str(zero_zones[:3]))
            open_edit(epg, base, MID1, 'cutting')
            z = epg.evaluate("""(zeros)=>{
              const out=[];
              zeros.forEach(zn=>{
                const t=document.querySelector('#grid table.zt[data-zone="'+
                        zn.replace(/"/g,'\\\\"')+'"]');
                if(!t){ out.push({zone:zn, found:false}); return; }
                out.push({zone:zn, found:true,
                          head:t.querySelectorAll('thead th').length,
                          rows:t.querySelectorAll('tbody tr[data-zone][data-seq]').length});
              });
              return out;
            }""", zero_zones)
            bad4 = [x for x in z if not x.get('found') or x.get('head', 0) == 0
                    or x.get('rows', 99) > 1]
            ck('S-04b ★分區 0 列：**分區仍顯示**（表頭欄數 >0）且底下只有那一列空白新增列'
               '（實得 %s）' % [(x['zone'], x.get('head'), x.get('rows')) for x in z[:3]],
               not bad4, '不合格分區：%s' % (bad4 or '無'))
            shot(epg, '狀態04_分區0列')

            # ══ 狀態 5／12：必填未填 —— 指名哪一格 ════════════════════════════
            print('\n【狀態 5/12】必填未填（指名到格）')
            # ★★實得推翻了第一版的前提：**必填檢查在「送審」關卡，不在「存檔」關卡**
            #   （`submit_model_review()` 回 `incomplete`；`ie_rows` 存檔不驗必填 ——
            #    設計上讓人可以先存半張表，送審才要求填完）。第一版把 nt 清空後存檔，
            #   實得是「**已儲存 3 道**」＝ 系統行為正確，是我的劇本挑錯了觸發點。
            #   ∴ §五「必填未填 → 指名哪一格」在系統裡由**兩條路**共同承擔，兩條都驗：
            #     ①送審關卡：擋下並在訊息裡**指名到格**（不是只說「有欄位未填」）
            #     ②存檔關卡：值不合法時**紅框指名到那一格**（隊列 5 修好的那條路）
            # ★★紅向修理隊 E1(2026-10-17):合約已改 —— 送審【完全不擋】、只提示不阻止
            #   (DC `1_規格/02_確認結果.md:10189` BT-28;產品碼 database.py C-450)。
            #   ∴ S-05-1 改驗「HTTP 200 照送,提示仍指名到格」;送出後立刻真的撤回送審
            #   (使用者本來就做得到的動作),否則後面的存檔狀態全撞「待審版不可改」。
            st_sb, w_sb = call(base, '/api/model/%d/review/submit' % MID1, ed_ck, 'POST', {})
            cells = (w_sb.get('notice_args') or {}).get('cells', '')
            ck('S-05-1 ★★送審關卡：必填沒填就送審 → HTTP %d 照送 ＋ 提示**指名到格**'
               '（實得 %r）' % (st_sb, (w_sb.get('notice') or w_sb.get('error') or '')[:70]),
               st_sb == 200 and w_sb.get('incomplete')
               and len(w_sb.get('missing') or []) > 0
               and ('道' in cells or '第' in cells),
               'missing %d 格／cells=%r' % (len(w_sb.get('missing') or []), cells[:60]))
            st_wd, w_wd = call(base, '/api/model/%d/review/withdraw' % MID1, ed_ck, 'POST', {})
            ck('S-05-1w 前提自證：撤回送審成功(回到草稿,後面的存檔狀態才驗得到)',
               st_wd == 200 and w_wd.get('ok') is not False,
               'HTTP %d／%r' % (st_wd, str(w_wd)[:60]))
            open_edit(epg, base, MID1, 'stitching')
            # 只填一格（部件名稱），必填的正常時間留空 → 存檔必被擋
            # ★欄位識別走 class（`SRC_CLASS`：normal_time→'nt'、process_name→'pn'），
            #   不是 data-* 屬性 —— 產品碼實得如此，選錯了會拿到「找不到格」的假紅。
            # ★★而且**必須真的造出一列會被送出的資料**：`saveAll()` 只送
            #   「該列至少有一欄非空」（`any`）的列。第一版只把必填的 nt **清空**，
            #   那一列於是整列皆空 → 根本不進送出清單 → 走的是「沒有要存的列」那條路，
            #   驗到的完全不是必填未填（假紅，而且是**測試自己造成的**）。
            #   ∴ 改成：同一列的工序名填字（any=true）、必填的正常時間留空。
            # ②存檔關卡：真打字（不是塞 value）——`press_sequentially` 才會走完整的
            #   輸入事件鏈，和使用者做的事一樣。
            cell = epg.locator('#grid table.zt tbody tr[data-seq] :is(input,select).nt'
                               ':not([readonly]):not([disabled])').first
            ck('S-05a 前提自證：找得到可輸入的「正常時間」格', cell.count() > 0, '')
            cell.click(); cell.press('Control+a'); cell.press_sequentially('abc', delay=15)
            epg.click('#btn-save')
            epg.wait_for_timeout(2500)
            bad = epg.evaluate("()=>[...document.querySelectorAll('#grid :is(input,select).bad')]"
                               ".map(e=>e.className)")
            note = epg.evaluate("()=>{const n=document.getElementById('badnote');"
                                "return n? {vis:n.style.display!=='none', txt:n.textContent}:null;}")
            m5 = epg.locator('#msg').inner_text()
            ck('S-05-2a ★★★存檔關卡：值不合法 → **紅框指名到那一格**'
               '（實得 :is(input,select).bad ＝ %d 個，不得為 0）' % len(bad), len(bad) > 0,
               '★這條在隊列 5 之前從來沒生效過（重繪當場把紅框沖掉）；實得 %s' % bad[:2])
            ck('S-05-2b ★而且訊息**指名是哪一道**、不是只說「有欄位未填」。實得 %r'
               % (m5[:64]), ('道' in m5 or '第' in m5) and '⟪' not in m5,
               '#badnote=%r' % (note or {}).get('txt', '')[:50])
            shot(epg, '狀態05_必填未填_指名到格')
            # ★把這一格改回合法值再往下 —— 不留一個壞值給後面的狀態（存檔中／存檔成功
            #   都要真的存得進去，帶著壞值會讓它們變成驗到別的東西）。
            cell.click(); cell.press('Control+a'); cell.press_sequentially('20', delay=15)

            # ══ 狀態 6／12：存檔中 ════════════════════════════════════════════
            print('\n【狀態 6/12】存檔中')
            open_edit(epg, base, MID1, 'stitching')
            epg.evaluate("""()=>{
              const nt=document.querySelector(
                '#grid :is(input,select).nt:not([readonly]):not([disabled])');
              if(nt){ nt.value='33'; nt.dispatchEvent(new Event('input',{bubbles:true})); }
            }""")
            # ★★不能用「route handler 裡 time.sleep」來押住存檔請求：
            #   playwright **sync API 的 route handler 跑在主執行緒上**，sleep 會把整條
            #   連線一起卡住 —— 等我回來檢查時存檔早已完成、按鈕已還原（第一版實得
            #   `disabled=False／文字 '儲存'`，看起來像「存檔中沒實作」的假紅）。
            #   ∴ 改在**頁面內**把這一發 fetch 換成永不 resolve 的 Promise：
            #   請求真的懸在半空，畫面真的停在「存檔中」，而測試端一點都沒被阻塞。
            epg.evaluate("""()=>{
              window.__origFetch = window.fetch;
              window.fetch = function(u,o){
                return String(u).indexOf('/ie_rows')>=0
                  ? new Promise(function(){})        // 永遠 pending
                  : window.__origFetch(u,o);
              };
              saveAll();                             // 不 await：同步段已把按鈕改掉
            }""")
            epg.wait_for_timeout(500)
            sb = epg.evaluate("()=>{const b=document.getElementById('btn-save');"
                              "return {dis:b.disabled, txt:b.textContent};}")
            ck('S-06 ★存檔中：存檔鈕 **disabled ＋ 文字改「儲存中」**'
               '（實得 disabled=%s／文字 %r）' % (sb['dis'], sb['txt']),
               sb['dis'] is True and len(sb['txt'].strip()) > 0 and '⟪' not in sb['txt'],
               '★不改的話使用者會連按 → 同一批送兩次')
            shot(epg, '狀態06_存檔中')

            # ══ 狀態 7／12：存檔成功 ══════════════════════════════════════════
            print('\n【狀態 7/12】存檔成功')
            # 還原 fetch → 重新開頁 → 這次讓它**真的存進去**（不是把上一發放行，
            # 那一發的 Promise 已經永遠 pending，放行不了）
            epg.evaluate("()=>{ if(window.__origFetch) window.fetch=window.__origFetch; }")
            open_edit(epg, base, MID1, 'stitching')
            epg.evaluate("""()=>{
              const tr=[...document.querySelectorAll('#grid tr[data-zone][data-seq]')]
                .find(r=>r.querySelector(':is(input,select).nt:not([readonly]):not([disabled])'));
              if(tr){ const nt=tr.querySelector(':is(input,select).nt');
                      nt.value='33'; nt.dispatchEvent(new Event('input',{bubbles:true})); }
            }""")
            epg.click('#btn-save')
            epg.wait_for_timeout(2500)
            cls7 = epg.evaluate("()=>{const m=document.getElementById('msg');"
                                "return {cls:m.className, txt:m.textContent};}")
            ck('S-07 ★存檔成功：綠色提示條（class 含 ok），訊息人看得懂。實得 %r'
               % cls7['txt'][:60], 'ok' in cls7['cls'] and '⟪' not in cls7['txt']
               and len(cls7['txt'].strip()) > 4,
               'class=%r' % cls7['cls'])
            shot(epg, '狀態07_存檔成功')
            # ★§五「存檔成功」還寫著「**3 秒自動消失**」—— 量它，不猜它。
            #   實作的 `msg()` 沒有任何 setTimeout ∴ 預期量到「不會消失」。
            #   **刻意不判紅、也不順手修**：`msg()` 是 14 支既有測試共用的讀取點
            #   （`grep -rln '#msg' tests/*.py` 實得 14），加自動清除會改掉它們全部的
            #   時序前提 —— 那是「一組三步」的形狀，拆開做會安靜地對不起來（同 Q4_GAP）。
            #   ∴ 如實記錄 → 列 QUEUE_STATE 待裁，不在截圖批裡夾帶行為變更。
            epg.wait_for_timeout(3500)
            still = epg.evaluate("()=>{const m=document.getElementById('msg');"
                                 "return {cls:m.className, txt:m.textContent};}")
            print('     [記] §五「3 秒自動消失」實得：3.5 秒後提示條 %s'
                  '（class=%r）→ **未實作**，列 QUEUE_STATE 待裁，本批不改'
                  % ('仍在' if still['txt'].strip() else '已消失', still['cls']))

            # ══ 狀態 8／12：存檔失敗（不顯示堆疊）═════════════════════════════
            print('\n【狀態 8/12】存檔失敗')
            open_edit(epg, base, MID1, 'stitching')
            epg.evaluate("""()=>{
              const nt=document.querySelector(
                '#grid :is(input,select).nt:not([readonly]):not([disabled])');
              if(nt){ nt.value='44'; nt.dispatchEvent(new Event('input',{bubbles:true})); }
            }""")
            epg.route('**/api/model/*/ie_rows', lambda r: r.fulfill(
                status=500, content_type='application/json',
                body=_j.dumps({'error': '伺服器忙碌中，這一批沒有存進去（已全部回復原值），'
                                        '請稍後再試一次'}, ensure_ascii=False)))
            epg.click('#btn-save')
            epg.wait_for_timeout(2500)
            m8 = epg.evaluate("()=>{const m=document.getElementById('msg');"
                              "return {cls:m.className, txt:m.textContent};}")
            hits = [s for s in STACK_MARKS if s in m8['txt']]
            ck('S-08a ★存檔失敗：紅色提示條（class 含 err）。實得 %r' % m8['txt'][:60],
               'err' in m8['cls'] and len(m8['txt'].strip()) > 4, 'class=%r' % m8['cls'])
            ck('S-08b ★★訊息**人看得懂、不顯示堆疊**（堆疊特徵字命中 %d 個）' % len(hits),
               not hits and '⟪' not in m8['txt'], '命中：%s' % (hits or '無'))
            shot(epg, '狀態08_存檔失敗')
            epg.unroute('**/api/model/*/ie_rows')

            # ══ 狀態 9／12：權限不足 —— 入口【不顯示】不是顯示後禁用 ══════════
            print('\n【狀態 9/12】權限不足')
            # ★★紅向修理隊 E1(2026-10-17):唯讀帳號【只看得到鎖定版】(C-640;DC `1_規格/M1_IE/10_SPEC.md:10573`;
            #   產品碼 app.py:3610)。MID1 此刻沒鎖 ⇒ viewer 拿到「還沒有鎖定版」、0 個輸入格 ⇒ S-09 原寫法是空測
            #   (實得:抽掉 applyReadonly() 的唯讀早退,S-09 照綠)。∴ 先鎖這一版(佈景),S-09 加前提
            #   「輸入格 > 0」,量完解鎖(狀態 10 自己會再鎖)。
            call(base, '/api/model/%d/lock' % MID1, mgr_ck, 'POST', {'eolr': EOLR})
            rctx = newctx()
            rpg = ui_login(rctx, base, 'ro')
            rpg.on('pageerror', lambda e: errs.append('ro:' + str(e)))
            rpg.goto(edit_url(base, MID1), wait_until='networkidle'); rpg.wait_for_timeout(1200)
            s9 = rpg.evaluate("""()=>{
              const b=document.getElementById('btn-save');
              const ins=[...document.querySelectorAll('#grid input')];
              return {saveHidden: b? (b.style.display==='none') : true,
                      saveDisabledButVisible: b? (b.style.display!=='none' && b.disabled) : false,
                      total: ins.length,
                      open: ins.filter(i=>!i.disabled && !i.readOnly).length};
            }""")
            ck('S-09 ★★權限不足：該入口**不顯示**（不是顯示後禁用）＋ 0 個可輸入格。'
               '實得 存檔鈕隱藏=%s／顯示但禁用=%s／輸入格 %d 個中 %d 個可改'
               % (s9['saveHidden'], s9['saveDisabledButVisible'], s9['total'], s9['open']),
               s9['saveHidden'] and not s9['saveDisabledButVisible'] and s9['open'] == 0
               and s9['total'] > 0,
               '★「顯示後禁用」也算不合格 —— §五指定的是不顯示；★前提:輸入格 > 0(0 格 = 空測)')
            shot(rpg, '狀態09_權限不足_唯讀帳號')
            rctx.close()
            call(base, '/api/model/%d/lock' % MID1, mgr_ck, 'DELETE', {'eolr': EOLR})

            # ══ 狀態 10／12：鎖定版 ═══════════════════════════════════════════
            print('\n【狀態 10/12】鎖定版')
            # ★E1:C-513 起通過版是【每個 EOLR 各一個】,鎖要說是哪個 EOLR(不帶 = 不鎖任何一版的這一個 EOLR,
            #   編輯頁看【這一版】就不是鎖定版)。本檔 EOLR=120。
            st, lk = call(base, '/api/model/%d/lock' % MID1, mgr_ck, 'POST', {'eolr': EOLR})
            # ★POST 的回應鍵不見得叫 `locked`（第一版就是拿它當判準 → locked=None 假紅）。
            #   鎖有沒有真的上，**用 GET 回讀**才是實得，不是看寫入端回了什麼。
            st_g, lg = call(base, '/api/model/%d/lock' % MID1, mgr_ck)
            ck('S-10a 前提自證：後端**真的鎖上了**（POST 回 %s／GET 回讀 locked=%s）'
               % (str(lk)[:40], lg.get('locked')),
               bool(lg.get('locked')), 'GET 全文 %s' % str(lg)[:80])
            open_edit(epg, base, MID1, 'stitching')
            s10 = epg.evaluate("""()=>{
              const b=document.getElementById('lockbar');
              const ins=[...document.querySelectorAll('#grid input')];
              const sv=document.getElementById('btn-save');
              return {vis: b? (b.style.display!=='none') : false, txt: b? b.textContent : '',
                      total: ins.length, open: ins.filter(i=>!i.disabled && !i.readOnly).length,
                      saveHidden: sv? (sv.style.display==='none') : true,
                      saveVisDisabled: sv? (sv.style.display!=='none' && sv.disabled === true) : false};
            }""")
            # ★★紅向修理隊 E1(2026-10-17):合約已改 —— editor 開鎖定版 ⇒ 欄位照常可改、
            #   儲存【看得到但按不下去】、改按另存新版(DC `1_規格/M1_IE/既有功能清單.md:91` E60;
            #   依據 修正單_20261005_鎖定.md、10_SPEC 8-2-a;產品碼 ie_model_edit.html 修正單 7a)。
            #   ∴ S-10b 改驗:常駐橫幅可見且有字、存檔鈕可見但 disabled(不是藏起來、也不是可按)。
            ck('S-10b ★★鎖定版：頁頂**常駐**提示 ＋ 存檔鈕看得到但按不下去（E60）。'
               '實得 橫幅可見=%s／%d 個輸入格中 %d 個可改／存檔鈕可見且禁用=%s'
               % (s10['vis'], s10['total'], s10['open'], s10['saveVisDisabled']),
               s10['vis'] and len(s10['txt'].strip()) > 2 and s10['saveVisDisabled']
               and '⟪' not in s10['txt'],
               '橫幅文字 %r' % s10['txt'][:50])
            shot(epg, '狀態10_鎖定版')
            call(base, '/api/model/%d/lock' % MID1, mgr_ck, 'DELETE', {'eolr': EOLR})

            # ══ 狀態 11／12：已駁回 —— 顯示原因原文、輸入格恢復可編輯 ═════════
            print('\n【狀態 11/12】已駁回')
            # 先把必填補完才送得出審（這不是繞過，是使用者本來就要做的事）
            st, sheet = call(base, '/api/model/%d/ie?eolr=%d&segment=stitching'
                             % (MID1, EOLR), ed_ck)
            for zz in (sheet.get('zones') or []):
                for rr in (zz.get('rows') or []):
                    call(base, '/api/model/%d/ie_row' % MID1, ed_ck, 'PUT',
                         {'eolr': EOLR, 'segment': 'stitching', 'zone': zz.get('zone'),
                          'seq': rr.get('seq'), 'process_name': rr.get('process_name') or 'IGS',
                          'normal_time': 20})
            st, sub = call(base, '/api/model/%d/review/submit' % MID1, ed_ck, 'POST', {})
            ck('S-11a 前提自證：editor 送審成功（manager 才有東西可駁回）', st == 200,
               'HTTP %d %s' % (st, str(sub)[:60]))
            REASON = 'IGS 駁回原因原文：第 2 道的正常時間看起來多打了一個 0，請核對後重送'
            st, q = call(base, '/api/ie/review/queue', mgr_ck)
            rid = (q.get('queue') or q.get('rows') or q.get('reviews') or [{}])[0].get('id')
            st, rj = call(base, '/api/ie/review/%s/reject' % rid, mgr_ck, 'POST',
                          {'reason': REASON, 'reject_reason': REASON})
            ck('S-11b 前提自證：manager **真的駁回了**（review_id=%s，HTTP %d）' % (rid, st),
               st == 200, str(rj)[:80])
            open_edit(epg, base, MID1, 'stitching')
            s11 = epg.evaluate("""()=>{
              const b=document.getElementById('rejectbar');
              const ins=[...document.querySelectorAll('#grid input')];
              return {vis: b? (b.style.display!=='none') : false, txt: b? b.textContent : '',
                      open: ins.filter(i=>!i.disabled && !i.readOnly).length};
            }""")
            ck('S-11c ★★★已駁回：頁頂顯示**駁回原因原文**（不是只有「被駁回」三個字）。'
               '實得橫幅可見=%s' % s11['vis'],
               s11['vis'] and REASON[:20] in s11['txt'],
               '橫幅文字 %r' % s11['txt'][:70])
            ck('S-11d ★而且輸入格**恢復可編輯**（實得 %d 個可改，不得為 0——'
               '被駁回卻改不了等於死路）' % s11['open'], s11['open'] > 0, '')
            shot(epg, '狀態11_已駁回_顯示原因原文')

            # ══ 狀態 12／12：離線 ═════════════════════════════════════════════
            print('\n【狀態 12/12】離線')
            ectx.set_offline(True)
            epg.evaluate("()=>window.dispatchEvent(new Event('offline'))")
            epg.wait_for_timeout(600)
            s12 = epg.evaluate("""()=>{
              const b=document.getElementById('offbar');
              const r=document.getElementById('btn-retry');
              return {on: b? b.classList.contains('on') : false,
                      txt: b? b.textContent : '',
                      retry: !!r, retryTxt: r? r.textContent : ''};
            }""")
            ck('S-12 ★離線：頂部橫幅 ＋ **重新連線鈕**（不是靜靜地存不進去）。'
               '實得 橫幅=%s／重連鈕=%s' % (s12['on'], s12['retry']),
               s12['on'] and s12['retry'] and '⟪' not in s12['txt']
               and len(s12['retryTxt'].strip()) > 0, '橫幅文字 %r' % s12['txt'][:50])
            shot(epg, '狀態12_離線')
            ectx.set_offline(False)
            epg.evaluate("()=>window.dispatchEvent(new Event('online'))")

            # ══ 三語：列表頁 ＋ 編輯頁 各三張 ═════════════════════════════════
            print('\n' + '═' * 92)
            print('【三語】列表頁 ＋ 編輯頁 各 zh／en／vi 一張')
            print('═' * 92)
            lctx = newctx()
            lpg = ui_login(lctx, base, 'ed')
            lpg.on('pageerror', lambda e: errs.append('lang:' + str(e)))
            lpg.goto(base + '/ie-list', wait_until='networkidle'); lpg.wait_for_timeout(900)
            seen_list = {}
            for lg in ('zh', 'en', 'vi'):
                lpg.click('#lang-%s' % lg)               # ★真點語言鈕，不是直接呼叫 API
                lpg.wait_for_timeout(700)
                got = lpg.evaluate("""()=>{
                  const th=[...document.querySelectorAll('#grid thead th')].map(x=>x.textContent.trim());
                  const btn=document.getElementById('btn-export');
                  return {th:th, btn:btn?btn.textContent.trim():'',
                          stored:(()=>{try{return localStorage.getItem('ie_lang')}catch(e){return null}})(),
                          bad:document.body.innerText.indexOf('⟪')>=0};
                }""")
                seen_list[lg] = got
                ck('L-%s 列表頁切到 %s：表頭有字、持久化鍵 ie_lang=%r、無 fail-loud 記號'
                   % (lg, lg, got['stored']),
                   len(got['th']) > 0 and got['stored'] == lg and not got['bad'],
                   '表頭樣本 %s' % got['th'][:3])
                shot(lpg, '三語_列表頁_%s' % lg)
            th_sets = {lg: tuple(v['th']) for lg, v in seen_list.items()}
            ck('L-DIFF ★★★三語列表頁表頭**互不相同**（三組全等就是語言表沒生效／全退回中文）',
               len(set(th_sets.values())) == 3,
               'zh=%s／en=%s／vi=%s' % (th_sets['zh'][:2], th_sets['en'][:2], th_sets['vi'][:2]))
            lctx.close()

            seen_edit = {}
            open_edit(epg, base, MID1, 'stitching')
            for lg in ('zh', 'en', 'vi'):
                epg.click('#lang-%s' % lg)
                epg.wait_for_timeout(900)
                got = epg.evaluate("""()=>{
                  const th=[...document.querySelectorAll('#grid table.zt thead th')]
                            .map(x=>x.textContent.trim()).filter(s=>s);
                  const sv=document.getElementById('btn-save');
                  return {th:th.slice(0,8), save:sv?sv.textContent.trim():'',
                          stored:(()=>{try{return localStorage.getItem('ie_lang')}catch(e){return null}})(),
                          bad:document.body.innerText.indexOf('⟪')>=0};
                }""")
                seen_edit[lg] = got
                ck('E-%s 編輯頁切到 %s：欄位標題有字、存檔鈕 %r、無 fail-loud 記號'
                   % (lg, lg, got['save']),
                   len(got['th']) > 0 and got['stored'] == lg and not got['bad']
                   and len(got['save']) > 0, '欄標樣本 %s' % got['th'][:3])
                shot(epg, '三語_編輯頁_%s' % lg)
            eth = {lg: tuple(v['th']) for lg, v in seen_edit.items()}
            esv = {lg: v['save'] for lg, v in seen_edit.items()}
            ck('E-DIFF ★★★三語編輯頁**欄位標題互不相同**（§七驗收第 6 條）',
               len(set(eth.values())) == 3,
               'zh=%s／en=%s／vi=%s' % (eth['zh'][:2], eth['en'][:2], eth['vi'][:2]))
            ck('E-DIFF2 ★存檔鈕三語也互不相同（實得 %s）' % list(esv.values()),
               len(set(esv.values())) == 3, '')
            epg.click('#lang-zh')                      # 收尾切回中文，不留狀態給下一支

            ck('Z-1 ★全程 0 個 JS 例外', not errs, '實得 %d 個：%s' % (len(errs), errs[:2]))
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
    print('十一種狀態 ＋ 三語截圖： %d 綠 / %d 紅　截圖 %d 張（%s）'
          % (g, b, SHOT_N[0], BATCH))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
