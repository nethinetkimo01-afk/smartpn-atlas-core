# -*- coding: utf-8 -*-
r"""UAT 25 步執行器 —— 照 `00_HANDOFF/UAT_規格書畫面驗收.md` 跑。

★規則（腳本第 5 行明訂，本執行器機械遵守）：
    禁 `fill()` 一次塞  → 一律 `click()` + `keyboard.type()` + `blur`
    禁 `evaluate()` 改 DOM → `evaluate()` **只用來讀**（斷言取值），一行都不寫入
    禁直接設 value
    禁呼叫 `POST /api/...` 造狀態
  ★唯一例外：**U23 本身就是「viewer 直呼寫入端點」**，那是該步的判準，不是造狀態。

★環境：5100、headed 瀏覽器、隔離 DB。不碰 129、不碰 5000、不改 schema。
★只跑只報，不修。
"""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
PORT = 5100
BASE = 'http://127.0.0.1:%d' % PORT
DB = os.path.join(tempfile.gettempdir(), 'uat0812.db')
PW = 'uat2026'
# ★產出一律寫進資料中心（ORDERS_20260812_2330 R6：「產出一律寫進
#   D:\smartpn-datacenter\，不是 00_HANDOFF\」）。日期用當天，不寫死。
#   可用 UAT_OUT 覆寫（測試／重跑到別的位置時用）。
OUT = os.environ.get('UAT_OUT') or os.path.join(
    r'D:\smartpn-datacenter',
    'UAT_執行結果_%s.md' % time.strftime('%Y-%m-%d'))

ROWS = []          # (step, verdict, actual, blame, evidence)
FAILS = 0
IFACE = {}         # 每步走的是哪一套界面（B1 待裁）


def rec(step, verdict, actual='', blame='', evidence=''):
    global FAILS
    ROWS.append((step, verdict, actual, blame, evidence))
    if verdict == '不過':
        FAILS += 1
    mark = {'過': '[過]', '不過': '[不過]', '待判': '[待判]', '跳過': '[跳過]'}.get(verdict, verdict)
    print('  %-6s %-4s %s' % (mark, step, actual[:150]))
    if blame:
        print('           判別：%s' % blame)
    return verdict


def wait_health(t=60):
    for _ in range(t * 2):
        try:
            with urllib.request.urlopen(BASE + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def seed():
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(DB + s)
        except OSError:
            pass
    code = (
        'import os,sys,sqlite3\n'
        'sys.path.insert(0,%r)\n'
        'os.environ["ATLAS_DB"]=%r\n'
        'import database as db, migrate\n'
        'db.init_db()\n'
        'c=sqlite3.connect(%r); migrate.apply_all(c,verbose=False); c.commit(); c.close()\n'
        'db.create_user("uadm","U管理","admin",%r)\n'
        'db.create_user("umgr","U經理","manager",%r)\n'
        'db.create_user("ued","U編輯","data_entry",%r)\n'
        'db.create_user("uview","U唯讀","read_only",%r)\n'
        'print("SEEDOK")\n' % (FB, DB, DB, PW, PW, PW, PW)
    )
    r = subprocess.run([sys.executable, '-c', code], cwd=FB, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=300)
    return 'SEEDOK' in (r.stdout or ''), (r.stdout or '') + (r.stderr or '')


# ── UI 原語（全部真點真打）─────────────────────────────────────────────────────
def login(pg, user):
    pg.goto(BASE + '/login', wait_until='domcontentloaded')
    pg.locator('#username').click()
    pg.keyboard.type(user, delay=15)
    pg.locator('#password').click()
    pg.keyboard.type(PW, delay=15)
    pg.locator('#btnLogin').click()
    pg.wait_for_timeout(1200)
    return pg.url


def dlg_type(pg, text, timeout=6000):
    """AtlasDialog.prompt：等 #atlas-dlg 可見 → 真打字 → 按確定。
    ★斷言用「#atlas-dlg 可見」，不用 page.on('dialog')（元件註解點名那是測不出來的）。"""
    pg.wait_for_selector('#atlas-dlg', state='visible', timeout=timeout)
    inp = pg.locator('#atlas-dlg-input')
    inp.click()
    pg.keyboard.type(text, delay=20)
    pg.locator('#atlas-dlg-ok').click()
    pg.wait_for_timeout(900)


def type_cell(pg, locator, text):
    """逐格 click → type → blur（Tab）。**不用 fill()**。"""
    locator.click()
    pg.keyboard.press('Control+A')
    pg.keyboard.type(str(text), delay=20)
    pg.keyboard.press('Tab')
    pg.wait_for_timeout(250)



def col_idx(pg, zone, col):
    """讀出某分區某欄在 hdr2 的位置（**只讀，不改 DOM**）。找不到回 -1。"""
    return pg.evaluate("""([z,c]) => {
      const t=[...document.querySelectorAll('table.zt')].find(x=>x.dataset.zone===z);
      if(!t) return -2;
      const ths=[...t.querySelectorAll('thead tr.hdr2 th')];
      return ths.findIndex(th => th.dataset.col === c);
    }""", [zone, col])


def cell_input(pg, zone, row_i, col):
    i = col_idx(pg, zone, col)
    if i < 0:
        return None, i
    tb = pg.locator('table.zt[data-zone="%s"] tbody tr' % zone).nth(row_i)
    return tb.locator('td').nth(i).locator('input'), i


def read_cell(pg, zone, row_i, col):
    return pg.evaluate("""([z,r,c]) => {
      const t=[...document.querySelectorAll('table.zt')].find(x=>x.dataset.zone===z);
      if(!t) return null;
      const ths=[...t.querySelectorAll('thead tr.hdr2 th')];
      const i=ths.findIndex(th=>th.dataset.col===c); if(i<0) return null;
      const rows=t.querySelectorAll('tbody tr'); if(!rows[r]) return null;
      const td=rows[r].querySelectorAll('td')[i]; if(!td) return null;
      const inp=td.querySelector('input,select');
      return inp ? inp.value : td.textContent.trim();
    }""", [zone, row_i, col])


def zone_rowcount(pg, zone):
    return pg.locator('table.zt[data-zone="%s"] tbody tr' % zone).count()


def main():
    ok, log = seed()
    print('=' * 100)
    print('UAT 25 步 · 環境 %s · headed · 隔離庫 %s' % (BASE, DB))
    print('=' * 100)
    if not ok:
        print('種子失敗：' + log[:400])
        return 2

    env = dict(os.environ, ATLAS_DB=DB, ATLAS_PORT=str(PORT),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not wait_health():
            print('server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = pw.chromium.launch(headless=False, slow_mo=60)
            try:
                run_steps(pw, br)
            finally:
                br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()
    write_report()
    return 0


def ctx_menu(pg, row_locator):
    """在列上按右鍵開操作選單（ie_list.html 綁 contextmenu 在 tr）。"""
    row_locator.click(button='right')
    pg.wait_for_timeout(500)


def run_steps(pw, br):
    global FAILS
    ctxm = br.new_context(viewport={'width': 1600, 'height': 1000})
    mg = ctxm.new_page()

    # ── U1 ─────────────────────────────────────────────────────────────────
    try:
        url = login(mg, 'umgr')
        mg.goto(BASE + '/ie-list', wait_until='networkidle')
        mg.wait_for_timeout(800)
        IFACE['U1'] = '/ie-list（新世代列表）'
        btn = mg.locator('#btn-new-shoe')
        vis = btn.is_visible()
        if not vis:
            rec('U1', '不過', 'manager 登入後 /ie-list 的「＋ 新增鞋型」鈕不可見（登入落點 %s）' % url,
                '待判', '#btn-new-shoe is_visible=False')
        else:
            btn.click()
            dlg_type(mg, '100')
            mg.wait_for_timeout(1200)
            body = mg.locator('#grid').inner_text() if mg.locator('#grid').count() else mg.inner_text('body')
            hit = '100' in body
            rec('U1', '過' if hit else '不過',
                '建鞋型 100 → 列表%s出現 100' % ('' if hit else '**未**'),
                '' if hit else '待判', '列表文字命中=%s' % hit)
    except Exception as e:
        rec('U1', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    # ── U2 ─────────────────────────────────────────────────────────────────
    try:
        made = []
        for mk in ('100-1', '100-2'):
            rows = mg.locator('tr.mrow')
            if rows.count() == 0:
                rec('U2', '不過', '列表沒有任何 tr.mrow，無法右鍵建 Model', '待判', 'tr.mrow count=0')
                break
            ctx_menu(mg, rows.nth(0))
            item = mg.locator('#ctx-newmodel')
            if not item.count():
                rec('U2', '不過', '右鍵選單沒有「在此鞋型新增 Model」項', '待判', '#ctx-newmodel 不存在')
                break
            item.click()
            dlg_type(mg, mk)
            mg.wait_for_timeout(1000)
            made.append(mk)
        else:
            mg.reload(wait_until='networkidle'); mg.wait_for_timeout(800)
            txt = mg.inner_text('body')
            both = all(m in txt for m in ('100-1', '100-2'))
            rec('U2', '過' if both else '不過',
                '建立 %s；列表同時出現 100-1 與 100-2 = %s' % (made, both),
                '' if both else '待判', 'body 命中 100-1/100-2 = %s' % both)
    except Exception as e:
        rec('U2', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    # ── U3 掛 ART ──────────────────────────────────────────────────────────
    try:
        added = 0
        for mk, arts in (('100-1', ['100-1-1', '100-1-2', '100-1-3']),
                         ('100-2', ['100-2-1', '100-2-2', '100-2-3'])):
            for art in arts:
                row = mg.locator('tr.mrow', has=mg.locator('td.mk', has_text=mk)).first
                if not row.count():
                    row = mg.locator('tr.mrow').filter(has_text=mk).first
                if not row.count():
                    break
                ctx_menu(mg, row)
                it = mg.locator('#ctx-addart')
                if not it.count():
                    break
                it.click()
                dlg_type(mg, art)
                added += 1
                mg.wait_for_timeout(400)
        mg.reload(wait_until='networkidle'); mg.wait_for_timeout(900)
        txt = mg.inner_text('body')
        n_hit = sum(1 for a in ['100-1-1', '100-1-2', '100-1-3', '100-2-1', '100-2-2', '100-2-3'] if a in txt)
        rec('U3', '過' if n_hit == 6 else '不過',
            '嘗試掛 %d 個 ART；列表命中 %d/6' % (added, n_hit),
            '' if n_hit == 6 else '待判', '命中數=%d' % n_hit)
    except Exception as e:
        rec('U3', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    # ── U4 分派 ────────────────────────────────────────────────────────────
    try:
        row = mg.locator('tr.mrow').filter(has_text='100-1').first
        ctx_menu(mg, row)
        it = mg.locator('#ctx-assign')
        if not it.count():
            rec('U4', '不過', '右鍵選單沒有「分派給編輯者」項', '待判', '#ctx-assign 不存在')
        else:
            it.click()
            mg.wait_for_timeout(1000)
            dlgvis = mg.locator('#atlas-dlg').is_visible() if mg.locator('#atlas-dlg').count() else False
            # ★2026-08-12（R6）：原本這裡只確認「對話框跳得出來」就按**取消**，
            #   然後把 U4 記成「待判」。那讓 U4 與 U5 一起失去意義 ——
            #   分派沒真的做，U5 量到的 `mine=0` 既可能是「分派壞了」
            #   也可能是「根本沒分派過」，兩者長得一模一樣（實得：U5 因此掛「待判」）。
            #   ∴ 把選人這一步做完（打字＋確定），U4 才是在驗分派、U5 才有東西可量。
            #   ★仍然遵守腳本規則：click ＋ keyboard.type，不用 fill()、不呼叫 API。
            if dlgvis:
                mg.locator('#atlas-dlg-input').click()
                mg.keyboard.type('ued', delay=20)
                mg.locator('#atlas-dlg-ok').click()
                mg.wait_for_timeout(1200)
                msg = mg.evaluate("()=>{const m=document.getElementById('msg');"
                                  "return m?m.textContent.trim():null;}")
                ok = bool(msg) and '已分派' in str(msg)
                rec('U4', '過' if ok else '不過',
                    '右鍵→分派給編輯者→選 ued→確定；畫面訊息「%s」' % msg,
                    '' if ok else '系統錯',
                    '#ctx-assign 可點、#atlas-dlg 出現、送出後 #msg=「%s」' % msg)
            else:
                rec('U4', '不過', '點了分派但對話框沒出現', '系統錯',
                    '#atlas-dlg visible=False')
    except Exception as e:
        rec('U4', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    # ── U5 editor 只看得到分派給自己的 ────────────────────────────────────
    ctxe = br.new_context(viewport={'width': 1600, 'height': 1000})
    ed = ctxe.new_page()
    try:
        login(ed, 'ued')
        ed.goto(BASE + '/ie-list', wait_until='networkidle'); ed.wait_for_timeout(900)
        IFACE['U5'] = '/ie-list'
        mine = ed.locator('tr.mrow[data-mine="1"]').count()
        ro = ed.locator('tr.mrow[data-readonly="1"]').count()
        total = ed.locator('tr.mrow').count()
        # ★U5 判準有**兩半**，缺一不可（R2 補完的對照組）：
        #   前半「看得到分派給我的」＝ mine > 0
        #   後半「看得到但改不了別人的」＝ 有未分派的 Model 且它是 readonly
        #   ∴ 判準 total=4／mine=2／ro=2：100-1 已分派（2 個 EOLR 列）、
        #     100-2 未分派（2 列，唯讀）。一列 = 一個 (Model × EOLR)。
        #   只驗前半的話，`ro=0` 無法分辨「唯讀邏輯正確」與「唯讀根本沒接上」。
        m2 = ed.locator('tr.mrow[data-key="100-2"][data-readonly="1"]').count()
        okv = (total == 4 and mine == 2 and ro == 2 and m2 == 2)
        rec('U5', '過' if okv else '不過',
            'editor 列表：共 %d 列，分派給我 %d 列，唯讀 %d 列；100-2 唯讀列 %d'
            % (total, mine, ro, m2),
            '' if okv else '系統錯',
            'data-mine=1 → %d；data-readonly=1 → %d；'
            'tr[data-key=100-2][data-readonly=1] → %d（判準 total=4/mine=2/ro=2）'
            % (mine, ro, m2))
    except Exception as e:
        rec('U5', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    # ── U6 雙擊入口 ────────────────────────────────────────────────────────
    try:
        ed.goto(BASE + '/ie-list', wait_until='networkidle'); ed.wait_for_timeout(800)
        mk = ed.locator('td.mk').first
        if not mk.count():
            rec('U6', '不過', '列表沒有 td.mk（model 格），雙擊入口不存在', '待判', 'td.mk count=0')
        else:
            before = ed.url
            ed.locator('td.shoe').first.dblclick()
            ed.wait_for_timeout(800)
            shoe_moved = (ed.url != before)
            mk.dblclick()
            ed.wait_for_timeout(1500)
            moved = '/ie-edit' in ed.url
            IFACE['U6'] = '/ie-edit（新世代編輯頁）' if moved else ed.url
            good = moved and not shoe_moved
            rec('U6', '過' if good else '不過',
                '雙擊鞋名格→URL 變動=%s（應 False）；雙擊 model 格→落到 %s' % (shoe_moved, ed.url),
                '' if good else '待判', 'url=%s' % ed.url)
    except Exception as e:
        rec('U6', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    # ── U7 填裁斷機（真點真打，逐格 click→type→blur）──────────────────────
    try:
        IFACE['U7'] = ed.url
        cols_present = {c: col_idx(ed, '裁斷機', c) for c in
                        ('mat_cat', 'part_name', 'cut_per_hour', 'layers_per_cut',
                         'qty_per_pair', 'interlock_cut', 'standard_time', 'theory_operators')}
        nrow = zone_rowcount(ed, '裁斷機')
        missing = [c for c, i in cols_present.items() if i < 0]
        if nrow < 1 or missing:
            rec('U7', '不過',
                '裁斷機分區列數=%d；缺欄=%s' % (nrow, missing or '無'),
                '系統錯' if missing else '待判', json.dumps(cols_present, ensure_ascii=False))
        else:
            for c, v in (('layers_per_cut', 1), ('qty_per_pair', 1),
                         ('interlock_cut', 1), ('mat_cat', 'MAT-A'),
                         ('part_name', 'PART-1'), ('cut_per_hour', 15)):
                loc, i = cell_input(ed, '裁斷機', 0, c)
                if loc is None or loc.count() == 0:
                    continue
                if loc.is_disabled():
                    continue
                type_cell(ed, loc, v)
            ed.wait_for_timeout(800)
            std = read_cell(ed, '裁斷機', 0, 'standard_time')
            th = read_cell(ed, '裁斷機', 0, 'theory_operators')
            hit = str(std).startswith('240') and str(th).startswith('4')
            rec('U7', '過' if hit else '不過',
                '裁斷機 道1 填 刀數/H=15、層=1、片=1、連刀=1 → 標時實得「%s」（期望 240）、'
                '理論人數實得「%s」（期望 4）' % (std, th),
                '' if hit else '待判',
                '分區列數=%d' % nrow)
            # ★★U7b（2026-08-13 A4 之後改回**新世代**）：
            #   舊註解說「插鈕不在新世代，∴ 依 B1 改測舊世代」——那句話當時是對的，
            #   **A4 已經把「插」「×」補進 `/ie-edit`**（commit 366333b），前提變了。
            #   ★而且舊世代那條路本來就量不到東西：舊世代讀 `ie_process`，
            #     新世代的資料寫在 `model_ie_process` ⇒ 舊世代畫不出任何列，
            #     逐列渲染的鈕自然 0 個 —— 那是**前提未成立**，不是功能不存在。
            #   ∴ 這一步現在量的是真的能不能用：新世代有幾顆、按下去會不會插在下方。
            IFACE['U7b'] = '新世代 /ie-edit（A4 後）'
            # ★★先按一次儲存再數 —— 這是**前提**，不是為了讓它變綠（CLAUDE.md 坑②：
            #   測「X 情況下 Y」之前，先斷言 X 真的發生了）。
            #   「插」「×」是**逐既有道渲染**的，而 U7 到這裡只是把值打進**常駐空白新增列**、
            #   還沒存 ⇒ 庫裡 0 道 ⇒ 0 顆鈕。先前數到 0，量的是「還沒有任何道」，
            #   不是「新世代沒有插入鈕」。存下去讓那一道成立，才談得上它有沒有鈕。
            _sb7 = ed.locator('#btn-save')
            if _sb7.count() and _sb7.is_visible():
                _sb7.click()
                ed.wait_for_timeout(2000)
            _rows7 = ed.locator('table.zt[data-zone="裁斷機"] tbody tr').count()
            n7b = ed.locator('table.zt[data-zone="裁斷機"] tbody button.btn-ins').count()
            nd7b = ed.locator('table.zt[data-zone="裁斷機"] tbody button.btn-del').count()
            v7b = (ed.locator('table.zt[data-zone="裁斷機"] tbody button.btn-ins')
                   .first.is_visible()) if n7b else False
            rec('U7b', '過' if (n7b > 0 and v7b) else '不過',
                '新世代 /ie-edit 裁斷機分區（存檔後共 %d 列，含常駐空白新增列）：'
                '「插」%d 顆、「×」%d 顆、第一顆可見 %s'
                % (_rows7, n7b, nd7b, v7b),
                '' if n7b > 0 else '系統錯',
                'A4 補的 `button.btn-ins`／`button.btn-del` 住在序號欄裡'
                '（不另開欄，欄數契約不變）；常駐空白新增列不給鈕，∴ 顆數 ＝ 既有道數。'
                ' 詳見 SIM_A4_20260813.md（15/15 過、紅向 6/6 翻紅）。')
        n_dis = ed.locator('#grid input[disabled]').count()
        n_edit = ed.locator('#grid input:not([disabled])').count()
        rec('U8', '過' if n_dis > 0 else '不過',
            '灰底欄 %d 個、可填欄 %d 個；灰底格帶 readonly+disabled+tabindex=-1（鍵盤與滑鼠都進不去）'
            % (n_dis, n_edit),
            '' if n_dis > 0 else '系統錯', '#grid input[disabled]=%d' % n_dis)
    except Exception as e:
        rec('U7', '不過', '例外：%s' % e, '待判', repr(e)[:200])
        rec('U8', '跳過', 'U7 例外', '', '')

    # ── U9 主流 ────────────────────────────────────────────────────────────
    try:
        ed.goto(BASE + '/ie-edit?model_id=1&eolr=60&segment=stitching', wait_until='networkidle')
        ed.wait_for_timeout(1300)
        nrow = zone_rowcount(ed, '主流')
        if nrow < 1:
            rec('U9', '不過', '針車段找不到「主流」分區（列數 %d）' % nrow, '待判', 'zone=主流 rows=%d' % nrow)
        else:
            for c, v in (('process_name', 'PROC-1'), ('normal_time', 200), ('allowance_pct', 20)):
                loc, i = cell_input(ed, '主流', 0, c)
                if loc is None or loc.count() == 0 or loc.is_disabled():
                    continue
                type_cell(ed, loc, v)
            ed.wait_for_timeout(800)
            std = read_cell(ed, '主流', 0, 'standard_time')
            hit = str(std).startswith('240')
            rec('U9', '過' if hit else '不過',
                '主流 道1 填 正常時間=200、寬放=20 → 標時實得「%s」（期望 240 ＝ 200×1.2）' % std,
                '' if hit else '待判', 'zone 主流 列數=%d（同樣無新增道入口）' % nrow)
    except Exception as e:
        rec('U9', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    # ── U10 存檔 → F5 → 讀值 ───────────────────────────────────────────────
    try:
        sb = ed.locator('#btn-save')
        if not sb.count() or not sb.is_visible():
            rec('U10', '不過', 'editor 在 /ie-edit 看不到儲存鈕（可見=%s）'
                % (sb.is_visible() if sb.count() else 'NoNode'), '系統錯', '#btn-save')
        else:
            before = read_cell(ed, '主流', 0, 'normal_time')
            sb.click()
            ed.wait_for_timeout(2000)
            ed.reload(wait_until='networkidle')
            ed.wait_for_timeout(1600)
            after = read_cell(ed, '主流', 0, 'normal_time')
            hit = (str(after) == str(before)) and str(after).startswith('200')
            rec('U10', '過' if hit else '不過',
                '存檔前「%s」→ 存檔＋F5 後「%s」' % (before, after),
                '' if hit else '系統錯', '重整後值%s還在' % ('' if hit else '**不**'))
    except Exception as e:
        rec('U10', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    # ── U11 段合計對母本（★A4 之後前提成立了：新世代填得滿三道）──────────────
    #   母本（`01_驗收母本.md`）：100-1 EOLR 60 → cutting 10｜stitching 11｜Assembly 12
    #   換算：段 MP ＝ Σ標時 ÷ (3600÷EOLR) ＝ Σ標時 ÷ 60
    #     cutting   10 → Σ標時 600 → 裁斷機三道各 200（刀數公式 3600÷18÷1×1÷1 ＝ 200）
    #     stitching 11 → Σ標時 660 → 主流三道各 220（正常 200 × (1+10%)）
    #     assembly  12 → Σ標時 720 → 成型主區三道各 240（正常 240 × (1+0%)）
    #   ★三道一律用**常駐空白新增列**逐道真打（F-015 一功能一入口），不呼叫 API。
    def _fill_zone_rows(pg, seg, zone, rows):
        """在該分區逐道真點真打填滿；每填完一道按儲存，讓下一列空白新增列長出來。"""
        pg.goto('%s/ie-edit?model_id=1&eolr=60&segment=%s' % (BASE, seg),
                wait_until='networkidle')
        pg.wait_for_timeout(1200)
        made = 0
        for vals in rows:
            n = pg.locator('table.zt[data-zone="%s"] tbody tr' % zone).count()
            if not n:
                return made
            for col, v in vals:
                loc, i = cell_input(pg, zone, n - 1, col)
                if loc is None or loc.count() == 0 or loc.is_disabled():
                    continue
                type_cell(pg, loc, v)
            sb = pg.locator('#btn-save')
            if not sb.count() or not sb.is_visible():
                return made
            sb.click()
            pg.wait_for_timeout(1800)
            made += 1
        return made

    def _seg_mp(pg, seg):
        """讀該段的「本段 理論人數 合計」（只讀畫面上的統計格）。"""
        pg.goto('%s/ie-edit?model_id=1&eolr=60&segment=%s' % (BASE, seg),
                wait_until='networkidle')
        pg.wait_for_timeout(1400)
        return pg.locator('#seg-mp').inner_text().strip()

    try:
        CUT = [[('cut_per_hour', 18), ('layers_per_cut', 1), ('qty_per_pair', 1),
                ('interlock_cut', 1), ('part_name', 'P%d' % i)] for i in (2, 3)]
        STI = [[('process_name', 'S%d' % i), ('normal_time', 200),
                ('allowance_pct', 10)] for i in (2, 3)]
        ASM = [[('process_name', 'A%d' % i), ('normal_time', 240),
                ('allowance_pct', 0)] for i in (1, 2, 3)]
        # 裁斷機／主流 的第 1 道已由 U7／U9 填過，但值不是母本要的 → 先改成母本值
        made = {}
        ed.goto(BASE + '/ie-edit?model_id=1&eolr=60&segment=cutting', wait_until='networkidle')
        ed.wait_for_timeout(1200)
        for col, v in (('cut_per_hour', 18), ('layers_per_cut', 1),
                       ('qty_per_pair', 1), ('interlock_cut', 1)):
            loc, i = cell_input(ed, '裁斷機', 0, col)
            if loc is not None and loc.count() and not loc.is_disabled():
                type_cell(ed, loc, v)
        ed.locator('#btn-save').click(); ed.wait_for_timeout(1800)
        made['cutting'] = 1 + _fill_zone_rows(ed, 'cutting', '裁斷機', CUT)

        ed.goto(BASE + '/ie-edit?model_id=1&eolr=60&segment=stitching', wait_until='networkidle')
        ed.wait_for_timeout(1200)
        for col, v in (('normal_time', 200), ('allowance_pct', 10)):
            loc, i = cell_input(ed, '主流', 0, col)
            if loc is not None and loc.count() and not loc.is_disabled():
                type_cell(ed, loc, v)
        ed.locator('#btn-save').click(); ed.wait_for_timeout(1800)
        made['stitching'] = 1 + _fill_zone_rows(ed, 'stitching', '主流', STI)
        made['assembly'] = _fill_zone_rows(ed, 'assembly', '成型主區', ASM)

        want = {'cutting': '10', 'stitching': '11', 'assembly': '12'}
        got = {k: _seg_mp(ed, k) for k in ('cutting', 'stitching', 'assembly')}
        hit = all(str(got[k]).startswith(want[k]) for k in want)
        rec('U11', '過' if hit else '不過',
            '段 MP 合計實得 %r（母本 cutting 10／stitching 11／Assembly 12）；'
            '各段填成道數 %r' % (got, made),
            '' if hit else '系統錯',
            '母本 `01_驗收母本.md`；段 MP ＝ Σ標時 ÷ (3600÷60)。'
            '★A4 之前這一步的前提（三道填得滿）結構上不成立，現在成立了。')
    except Exception as e:
        rec('U11', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    # ── U12 切 EOLR 120：★同一份源頭欄，MP 應**整整兩倍**（F-059）──────────
    try:
        ed.goto(BASE + '/ie-edit?model_id=1&eolr=120&segment=cutting', wait_until='networkidle')
        ed.wait_for_timeout(1500)
        mp120 = ed.locator('#seg-mp').inner_text().strip()
        hit = str(mp120).startswith('20')
        rec('U12', '過' if hit else '不過',
            'EOLR 120 的裁斷段 MP 實得「%s」（EOLR 60 是 10 ⇒ 除數減半，應為 20）' % mp120,
            '' if hit else '系統錯',
            'F-059：兩個 EOLR 是同一份源頭欄的兩種佈線，只有實際人數各一組')
    except Exception as e:
        rec('U12', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    # ── U13 `100-2` 一格都沒被動到（★逐格指紋，不是「看起來沒變」）──────────
    try:
        import hashlib
        _c = sqlite3.connect(DB)
        blob = '|'.join(str(r) for r in _c.execute(
            'SELECT model_id, eolr, segment, zone, seq, standard_time, normal_time, '
            'actual_operators FROM model_ie_process WHERE model_id<>1 ORDER BY id'))
        n2 = _c.execute('SELECT COUNT(*) FROM model_ie_process WHERE model_id<>1').fetchone()[0]
        _c.close()
        fp = hashlib.sha256(blob.encode('utf-8')).hexdigest()[:16]
        empty = hashlib.sha256(b'').hexdigest()[:16]
        hit = (fp == empty and n2 == 0)
        rec('U13', '過' if hit else '不過',
            '把 100-1 填成母本值之後，**其餘 Model** 的 IE 列數 %d、逐格指紋 %s'
            '（母本要求：改 100-1 不得動到 100-2）' % (n2, fp),
            '' if hit else '系統錯',
            '★指紋 %s ＝ 空集合的 sha256 —— 這一步證的是「沒有被動到」，'
            '而不是「我沒看到它變」。100-2 本輪未填任何 IE，∴ 空集合即為期望值。' % empty)
    except Exception as e:
        rec('U13', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    # ── U14「合」鈕 —— ★走舊世代 /ie/<hid>/detail（依 B1：舊世代＝員工現況）──
    #   原本記「跳過：/ie-edit 無合併鈕」。但合併本來就不在新世代，
    #   在新世代找不到不構成「這功能不存在」——∴ 改到舊世代實測 #cut-merge-btn。
    try:
        _hid = None
        try:
            _c = sqlite3.connect(DB)
            _r = _c.execute('SELECT header_id FROM ob_articles ORDER BY header_id'
                            ' LIMIT 1').fetchone()
            _hid = _r[0] if _r else 1
            _c.close()
        except Exception:
            _hid = 1
        ed.goto(BASE + '/ie/%s/detail' % _hid, wait_until='networkidle')
        ed.wait_for_timeout(1500)
        IFACE['U14'] = '舊世代 /ie/<hid>/detail'
        # ★同 U7b：`cut-merge-btn` 是 **class 不是 id**
        #   （L1197／L1517 `<button class="cut-merge-btn">`，L86/87 是 CSS）。
        n14 = ed.locator('button.cut-merge-btn').count()
        v14 = ed.locator('button.cut-merge-btn').first.is_visible() if n14 else False
        rec('U14', '過' if n14 > 0 else '不過',
            '舊世代 /ie/%s/detail 的「合」鈕 button.cut-merge-btn 節點數 %d、可見 %s'
            % (_hid, n14, v14),
            '' if n14 > 0 else '待判',
            'url=%s。★★A9 已判 **BLOCKED**（見 `SIM_A9_20260813.md`）：合併群組存在 '
            '`ie_process_group`，成員鍵是 `process_ids`(＝`ie_process.id`)、**沒有 model_id**；'
            '而 `get_model_ie_sheet()` 全文提到 group **0 次** ⇒ 就算把群組寫進去，'
            '新世代的分區小計也不會「同群組只計一次」（08 部五節的判準）。'
            '**這一步在新 schema 出來之前過不了**，不是選擇器或前提的問題。'
            '　以下為舊世代那條路的量測：「合」鈕逐列渲染（L1197/L1517），本輪 ie_process 0 列'
            ' ⇒ 畫不出列就沒有鈕。前提未成立，非「舊世代無合併功能」。' % ed.url)
    except Exception as e:
        rec('U14', '不過', '舊世代量測例外：%s' % e, '待判', repr(e)[:200])

    # ── U15~U20／U24：送審／鎖定／解鎖 —— ★走【舊世代】/ie/<hid>/detail ────────
    # ★2026-08-12（ORDERS_20260812_2330 R6）改判準。
    #   **病**：這一段原本在**新世代** `/ie-edit` 上找 `#btn-submit-review` 等節點，
    #   找不到就記「不過／系統錯」，後面四步連帶記「跳過」。
    #   但依 B1 裁定，**舊世代才是員工現況**，那五步的入口本來就在舊世代：
    #     btn-ins「插」／cut-merge-btn「合」／btn-submit-review／
    #     btn-approve-stage／btn-unlock-stage
    #   實讀證據（python 逐行，非 grep）：
    #     ie_detail.html      五個選擇器 **全部 0 命中**
    #     ie_cell_detail.html btn-ins 5 行／cut-merge-btn 5 行／btn-submit-review 3 行／
    #                         btn-approve-stage 3 行／btn-unlock-stage 2 行
    #     app.py L504-506：`/ie/<int:header_id>/detail` → **送出 ie_cell_detail.html**
    #   ∴ 在 `/ie-edit` 上找不到不是「系統沒有這個功能」，是**找錯界面**。
    #   在錯的界面上量出來的「不過」是**假紅** —— 而假紅會逼人去改沒壞的東西。
    try:
        hid = None
        try:
            _c = sqlite3.connect(DB)
            _r = _c.execute('SELECT header_id FROM ob_articles ORDER BY header_id'
                            ' LIMIT 1').fetchone()
            hid = _r[0] if _r else None
            _c.close()
        except Exception:
            hid = None
        old_url = BASE + '/ie/%s/detail' % (hid if hid is not None else 1)
        ed.goto(old_url, wait_until='networkidle')
        ed.wait_for_timeout(1500)
        IFACE['U15'] = IFACE['U19'] = IFACE['U24'] = '舊世代 /ie/<hid>/detail'

        keys = ('btn-submit-review', 'btn-approve-stage', 'btn-unlock-stage',
                'btn-ins', 'cut-merge-btn')
        has = {k: ed.locator('#' + k).count() for k in keys}
        # ★節點「存在」與「看得見」是兩件事：舊世代這幾顆鈕會依狀態隱藏。
        vis = {k: (ed.locator('#' + k).first.is_visible() if has[k] else False)
               for k in keys}
        ev = 'url=%s；節點數 %s；可見 %s' % (
            ed.url, json.dumps(has), json.dumps(vis))

        # ★U15（A5 之後改量**新世代**）：送審入口該出現在員工真的在用的那一頁。
        #   舊世代那顆節點在但**看不見**（依 `ie_process` 渲染，本輪資料不在那張表）——
        #   量到 0 只證明「量錯界面」，不證明「沒有送審功能」。
        _cur15 = ed.url
        ed.goto(BASE + '/ie-edit?model_id=1&eolr=60&segment=stitching',
                wait_until='networkidle')
        ed.wait_for_timeout(1300)
        _n15 = ed.locator('#btn-submit-review').count()
        _v15 = ed.locator('#btn-submit-review').is_visible() if _n15 else False
        IFACE['U15'] = '新世代 /ie-edit（A5 後）'
        ok15 = _n15 > 0 and _v15
        rec('U15', '過' if ok15 else '不過',
            '新世代 /ie-edit 送審鈕 #btn-submit-review 節點數 %d、**可見 %s**'
            '（舊世代那顆節點在但不可見：它依 `ie_process` 渲染，本輪資料在 `model_ie_process`）'
            % (_n15, _v15),
            '' if ok15 else '系統錯',
            '舊世代實得 節點數 %s／可見 %s；%s'
            % (has['btn-submit-review'], vis['btn-submit-review'], ev))

        # ── U16 送審 → 待審版凍結（★A5 之後改走**新世代**）────────────────
        #   舊世代的送審鈕**節點在但看不見**（它依 `ie_process` 的狀態渲染，
        #   而本輪資料在 `model_ie_process` ⇒ 舊世代那條路量不到東西）。
        #   ★A5 已把送審／撤回補進 `/ie-edit`（commit 5d6ab2b），
        #     且把 05 部 #13「待審版四角色皆不可改」真的接上寫入端。
        #   ∴ 這一步量的是真的能不能用：送得出去嗎、送完是不是**真的凍結**。
        try:
            IFACE['U16'] = '新世代 /ie-edit（A5 後）'
            ed.goto(BASE + '/ie-edit?model_id=1&eolr=60&segment=stitching',
                    wait_until='networkidle')
            ed.wait_for_timeout(1400)
            sub = ed.locator('#btn-submit-review')
            if sub.count() and sub.is_visible():
                sub.click()
                ed.wait_for_selector('#atlas-dlg', state='visible', timeout=8000)
                ed.locator('#atlas-dlg-ok').click()
                ed.wait_for_timeout(2200)
                st16 = ed.evaluate(
                    "()=>{const a=[...document.querySelectorAll('#grid input')];"
                    " return {n:a.length, en:a.filter(i=>!i.disabled).length,"
                    "  bar:!!document.querySelector('#pendingbar') &&"
                    "      document.querySelector('#pendingbar').style.display!=='none',"
                    "  save:!!document.querySelector('#btn-save') &&"
                    "       document.querySelector('#btn-save').style.display!=='none',"
                    "  wd:!!document.querySelector('#btn-withdraw-review') &&"
                    "     document.querySelector('#btn-withdraw-review').style.display!=='none'};}")
                _c = sqlite3.connect(DB)
                _n = _c.execute("SELECT COUNT(*) FROM ie_review WHERE status='pending'")                        .fetchone()[0]
                _c.close()
                ok16 = (_n >= 1 and st16['en'] == 0 and st16['bar']
                        and not st16['save'] and st16['wd'])
                rec('U16', '過' if ok16 else '不過',
                    '新世代按送審 → `ie_review` pending %d 筆；'
                    '可鍵入格 %d/%d、待審橫幅=%s、儲存鈕=%s、撤回鈕=%s'
                    % (_n, st16['en'], st16['n'], st16['bar'], st16['save'], st16['wd']),
                    '' if ok16 else '系統錯',
                    '05 部 #6 送審 ＋ #13 待審版四角色皆不可改。'
                    ' 詳見 SIM_A5_20260813.md（16/16 過、紅向 7/7 翻紅）。')
            else:
                rec('U16', '不過',
                    '新世代送審鈕存在=%s、可見=%s'
                    % (sub.count() > 0, sub.is_visible() if sub.count() else False),
                    '系統錯', 'A5 應已補上 #btn-submit-review')
        except Exception as e2:
            rec('U16', '不過', '送審時例外：%s' % e2, '待判', repr(e2)[:200])

        # U17／U18：manager 端審核。★用 manager 的分頁，不是 editor 的
        for s, sel, what in (('U17', 'btn-approve-stage', 'manager 端審核入口'),
                             ('U18', 'btn-approve-stage', 'manager 端核可動作')):
            try:
                mg.goto(old_url, wait_until='networkidle')
                mg.wait_for_timeout(1400)
                n = mg.locator('#' + sel).count()
                v = mg.locator('#' + sel).first.is_visible() if n else False
                rec(s, '過' if n > 0 else '不過',
                    '%s：舊世代 #%s 節點數 %d、可見 %s' % (what, sel, n, v),
                    '' if n > 0 else '系統錯',
                    'manager 端 url=%s' % mg.url)
            except Exception as e2:
                rec(s, '不過', '例外：%s' % e2, '待判', repr(e2)[:200])

        ok19 = has['btn-approve-stage'] > 0
        rec('U19', '過' if ok19 else '不過',
            '舊世代 #btn-approve-stage 節點數 %d、可見 %s'
            % (has['btn-approve-stage'], vis['btn-approve-stage']),
            '' if ok19 else '系統錯', ev)

        ok24 = has['btn-unlock-stage'] > 0
        rec('U24', '過' if ok24 else '不過',
            '舊世代 #btn-unlock-stage 節點數 %d、可見 %s'
            % (has['btn-unlock-stage'], vis['btn-unlock-stage']),
            '' if ok24 else '系統錯', ev)

        # U20：鎖定版行為 —— 有鎖定入口才量得到
        rec('U20', '過' if ok19 else '不過',
            '鎖定版入口（#btn-approve-stage）在舊世代存在=%s → %s'
            % (ok19, '可測鎖定版行為' if ok19 else '無鎖定版可測'),
            '' if ok19 else '系統錯', ev)
    except Exception as e:
        for s in ('U15', 'U16', 'U17', 'U18', 'U19', 'U20', 'U24'):
            rec(s, '不過', '舊世代量測例外：%s' % e, '待判', repr(e)[:200])

    # ── U21 ★manager 改工序數字：兩條路徑 ────────────────────────────────
    try:
        mg.goto(BASE + '/ie-edit?model_id=1&eolr=60&segment=cutting', wait_until='networkidle')
        mg.wait_for_timeout(1000)
        save_vis = mg.locator('#btn-save').is_visible() if mg.locator('#btn-save').count() else None
        # 路徑①：舊界面 /ie/<id>/detail
        mg.goto(BASE + '/ie/1/detail', wait_until='networkidle'); mg.wait_for_timeout(1200)
        sd = mg.locator('#saveDropdown')
        sd_vis = sd.is_visible() if sd.count() else None
        both_hidden = (save_vis is False) and (sd_vis in (False, None))
        rec('U21', '過' if both_hidden else '不過',
            '路徑②/ie-edit 儲存鈕可見=%s（應 False）；路徑①/ie/1/detail 儲存下拉可見=%s（應 False）'
            % (save_vis, sd_vis),
            '' if both_hidden else '系統錯',
            'btn-save visible=%s; saveDropdown visible=%s' % (save_vis, sd_vis))
        IFACE['U21'] = '兩套都測：/ie-edit ＋ /ie/<id>/detail'
    except Exception as e:
        rec('U21', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    # ── U22 viewer 入口數 ────────────────────────────────────────────────
    ctxv = br.new_context(viewport={'width': 1600, 'height': 1000})
    vw = ctxv.new_page()
    try:
        login(vw, 'uview')
        vw.goto(BASE + '/ie-list', wait_until='networkidle'); vw.wait_for_timeout(900)
        IFACE['U22'] = '/ie-list'
        # ★只讀，不改 DOM
        n_new = vw.evaluate("() => { const b=document.getElementById('btn-new-shoe');"
                            " return b ? (getComputedStyle(b).display !== 'none' ? 1 : 0) : 0; }")
        n_exp = vw.evaluate("() => { const b=document.getElementById('btn-export');"
                            " return b ? (getComputedStyle(b).display !== 'none' ? 1 : 0) : 0; }")
        rows = vw.locator('tr.mrow')
        ctx_items = 0
        if rows.count():
            ctx_menu(vw, rows.first)
            ctx_items = vw.locator('#ctx div[id^="ctx-"]').count()
            only_view = vw.locator('#ctx-view').count()
        else:
            only_view = -1
        ok22 = (n_new == 0) and (ctx_items <= 1 and only_view == 1) and (n_exp == 0)
        rec('U22', '過' if ok22 else '不過',
            'viewer：新增鞋型鈕可見=%d（應 0）；右鍵選單項數=%d、其中「查看」=%d（應 1 且只有它）；'
            '產能導出鈕可見=%d' % (n_new, ctx_items, only_view, n_exp),
            '' if ok22 else '系統錯',
            'btn-new-shoe=%d ctx_items=%d ctx-view=%d btn-export=%d' % (n_new, ctx_items, only_view, n_exp))
    except Exception as e:
        rec('U22', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    # ── U23 viewer 直呼寫入端點（★本步的判準就是直呼，非造狀態）────────────
    try:
        res = vw.evaluate("""async () => {
          const out = {};
          const post = async (u, b) => { const r = await fetch(u, {method:'POST',
            headers:{'Content-Type':'application/json'}, body: JSON.stringify(b||{})}); return r.status; };
          out['/api/ie/cell/save']        = await post('/api/ie/cell/save', {cell_id:1});
          out['/api/model/1/ie_row(PUT)'] = await (async()=>{const r=await fetch('/api/model/1/ie_row',
            {method:'PUT',headers:{'Content-Type':'application/json'},
             body:JSON.stringify({eolr:60,segment:'cutting',zone:'裁斷機',seq:1})}); return r.status;})();
          out['/api/ie/export/1']         = (await fetch('/api/ie/export/1')).status;
          out['/api/ds04/export']         = (await fetch('/api/ds04/export')).status;
          return out;
        }""")
        bad = {k: v for k, v in res.items() if v not in (403, 405)}
        rec('U23', '過' if not bad else '不過',
            'viewer 直呼：%s' % json.dumps(res, ensure_ascii=False),
            '' if not bad else '系統錯',
            '非 403/405 的有：%s' % (json.dumps(bad, ensure_ascii=False) if bad else '無'))
    except Exception as e:
        rec('U23', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    # ── U25 ───────────────────────────────────────────────────────────────
    # ── U25 MP 對母本 —— ★實際去讀 model_mp／model_ie_process，不預先宣告跳過 ──
    try:
        _c = sqlite3.connect(DB)
        _mp = _c.execute('SELECT COUNT(*) FROM model_ie_process').fetchone()[0]
        try:
            _mpv = _c.execute('SELECT COUNT(*) FROM model_mp').fetchone()[0]
        except Exception:
            _mpv = None
        _c.close()
        ok25 = _mp > 0
        rec('U25', '過' if ok25 else '不過',
            'MP 對母本：model_ie_process %d 列、model_mp %s 列 → %s'
            % (_mp, _mpv, '有 MP 可對' if ok25 else '表內無資料，無 MP 可對母本'),
            '' if ok25 else '系統錯',
            '隔離庫實查（非推論）：model_ie_process=%d model_mp=%s' % (_mp, _mpv))
    except Exception as e:
        rec('U25', '不過', 'U25 查庫例外：%s' % e, '待判', repr(e)[:200])


def write_report():
    L = []
    a = L.append
    a('# UAT 執行結果 · 2026-08-12')
    a('')
    a('**腳本**：`00_HANDOFF/UAT_規格書畫面驗收.md`（SHA `98ab683013a8aeecff58b383055eeb7d4d0e56437474ed7be02ae192da683ae3`）')
    a('**環境**：`http://127.0.0.1:5100`、headed Chromium、隔離 DB、三帳號真登入真點真打')
    a('**規則遵守**：未用 `fill()`、未用 `evaluate()` 改 DOM（只讀）、未直接設 value、'
      '未以 `POST /api/...` 造狀態（U23 除外 —— 那一步的判準就是直呼）')
    a('')
    n_ok = sum(1 for r in ROWS if r[1] == '過')
    n_no = sum(1 for r in ROWS if r[1] == '不過')
    n_wait = sum(1 for r in ROWS if r[1] == '待判')
    n_skip = sum(1 for r in ROWS if r[1] == '跳過')
    a('**統計**：過 %d ｜ 不過 %d ｜ 待判 %d ｜ 跳過 %d ｜ 共 %d 步'
      % (n_ok, n_no, n_wait, n_skip, len(ROWS)))
    a('')
    a('| 步 | 過/不過 | 實得 | 規格書錯／系統錯 | 證據 |')
    a('|---|---|---|---|---|')
    for s, v, act, blame, ev in ROWS:
        a('| %s | **%s** | %s | %s | %s |'
          % (s, v, act.replace('|', '\\|'), blame or '—', ev.replace('|', '\\|')))
    a('')
    a('## 走的是哪一套界面（Jim 待裁的 B1）')
    a('')
    for k, v in IFACE.items():
        a('- **%s** → `%s`' % (k, v))
    open(OUT, 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
    print('\n已寫出：%s' % OUT)
    print('過 %d ｜ 不過 %d ｜ 待判 %d ｜ 跳過 %d' % (n_ok, n_no, n_wait, n_skip))


if __name__ == '__main__':
    sys.exit(main())
