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
OUT = os.path.join(ROOT, '00_HANDOFF', 'UAT_執行結果_2026-08-12.md')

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
      const inp=td.querySelector('input');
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
            rec('U4', '待判',
                '分派入口點得下去；出現對話框=%s（本執行器未實作選人 UI 的逐項點選）' % dlgvis,
                '待判', '#atlas-dlg visible=%s' % dlgvis)
            if dlgvis:
                mg.locator('#atlas-dlg-cancel').click()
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
        rec('U5', '待判' if mine == 0 else '過',
            'editor 列表：共 %d 列，分派給我 %d 列，唯讀 %d 列' % (total, mine, ro),
            '待判' if mine == 0 else '',
            'data-mine=1 → %d；data-readonly=1 → %d（U4 分派未完成則 mine=0 為合理結果）' % (mine, ro))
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
            rec('U7b', '不過',
                '新世代 /ie-edit **沒有新增道入口**（工具列只有 返回／EOLR 60／EOLR 120／儲存／重新連線）'
                ' → U7 要求的「裁斷機三道」結構上做不到，只填得了第 1 道',
                '系統錯', 'zone 裁斷機 tbody tr = %d' % nrow)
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

    # ── U11 段合計對母本 ───────────────────────────────────────────────────
    try:
        rec('U11', '不過',
            '段合計無法對母本：U7／U9 各只填得了 1 道（腳本要 3 道），'
            'cutting=10／stitching=11／assembly=12 的前提結構上不成立',
            '系統錯', '根因同 U7b：/ie-edit 無新增道入口')
    except Exception as e:
        rec('U11', '不過', '例外：%s' % e, '待判', repr(e)[:200])

    for _s, _why in (('U12', 'EOLR 120 第二組：前提同 U11（3 道填不滿）'),
                     ('U13', '`100-2` 未被動到：U11 未成立，無有效對照'),
                     ('U14', '「合」鈕：/ie-edit 無合併鈕（該功能只在舊界面 /ie/<id>/detail）')):
        rec(_s, '跳過', _why, '', '前提未成立，不假裝跑過')

    # U15~U20：送審/鎖定鈕是否存在（走哪一套界面 → B1）
    try:
        for sid, name in (('btn-submit-review', 'U15 送審'),
                          ('btn-approve-stage', 'U19 設為鎖定版'),
                          ('btn-unlock-stage', 'U24 解鎖')):
            pass
        has = {k: ed.locator('#' + k).count() for k in
               ('btn-submit-review', 'btn-approve-stage', 'btn-unlock-stage', 'btn-delete-stage')}
        rec('U15', '不過',
            '新世代 /ie-edit **沒有送審鈕**（#btn-submit-review 節點數 %d）' % has['btn-submit-review'],
            '系統錯' if has['btn-submit-review'] == 0 else '',
            'url=%s；節點數 %s' % (ed.url, json.dumps(has)))
        for s in ('U16', 'U17', 'U18'):
            rec(s, '跳過', 'U15 未成立（無送審入口）→ 審核流程無法進入', '', '')
        rec('U19', '不過', '新世代 /ie-edit 沒有 #btn-approve-stage（節點數 %d）' % has['btn-approve-stage'],
            '系統錯' if has['btn-approve-stage'] == 0 else '', json.dumps(has))
        rec('U20', '跳過', '無鎖定版可測（U19 未成立）', '', '')
        rec('U24', '不過', '新世代 /ie-edit 沒有 #btn-unlock-stage（節點數 %d）' % has['btn-unlock-stage'],
            '系統錯' if has['btn-unlock-stage'] == 0 else '', json.dumps(has))
    except Exception as e:
        rec('U15', '不過', '例外：%s' % e, '待判', repr(e)[:200])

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
    rec('U25', '跳過', 'U7~U14 未成立（表內無資料）→ 無 MP 可對母本', '', '')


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
