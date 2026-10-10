# -*- coding: utf-8 -*-
# ======================================================================
# 【已作廢 2026-10-10,依 BT-28~BT-32(post 清單掛 Model 層、動態、不得寫死)+ C-1382(post 切換,只讀 model_post_op)+ 中樞裁示 20261010_1450 條 6,原測舊寫死六組行為】
#   範圍:僅斷言 ②-a(裁斷機每列 6 組 post 標時欄)、②-d(裁斷機表頭有 印线/画线、削皮、贴补强、热压 等預設組名)。其餘斷言不在本次作廢範圍。
#   本檔不刪(保留為歷史證據);斷言內容與判準一字未改,不得改成通過。清單見 flask_backend/tests/VOIDED_20261010.md
# ======================================================================
r"""C-007b：畫面欄位由分區規格驅動 —— 裁斷機同一部件列橫跨 6 組後製工序各填各的。

**要證的四件事**
  ① 渲染由 `get_zone_cols`/`post_fields_of` 驅動，**不硬編 6 欄**：分區決定欄。
  ② 「不一定都有」＝該分區沒有的欄**根本不畫**（不是渲染成 0，也不是給空輸入框）。
     斷言：裁斷機列可見 **6 組** post 欄、ATOM **0 組**、YINGHUI **2 組**。
  ③ 新 12 欄逐欄分類：`post_*_ops`（理論人數）**公式鎖死不可鍵入**；
     `post_*_std` 手填源頭欄。主標時依三套算法各走各的。
  ④ 改片數/層數/連刀 → 該列標時與理論人數**即時重算**，逐格對四個驗證值
     **39600 / 19800 / 13.75 / 7.5**。

**側算基準**：畫面讀回 ＋ 自己照公式算一遍（不呼叫產品程式）。
**紅向**：見 mutate 腳本（開放 post_*_ops 手填／裁斷機誤套寬放／ATOM 被鎖成公式）。

跑法：python flask_backend/tests/test_c007b_zone_driven_cols.py
"""
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(tempfile.gettempdir(), 'c007b_%d.db' % os.getpid())
SHOE, MK = '100', '100-1'
R = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % (d,)) if d else ''))
    return bool(ok)


def freeport():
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


def _finish():
    g = sum(1 for _, ok in R if ok); r = len(R) - g
    print('\n' + '=' * 88); print('%d 綠 / %d 紅' % (g, r))
    for n_, ok in R:
        if not ok: print('  紅 - %s' % n_)
    print('=' * 88)
    return 0 if r == 0 else 1


def main():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e); return 2
    for s in ('', '-shm', '-wal'):
        try: os.remove(WORK + s)
        except OSError: pass
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK); import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    if not db.verify_login('jim', 'uitest2026'):
        cc = sqlite3.connect(WORK)
        r0 = cc.execute("SELECT id FROM sys_users WHERE username='jim'").fetchone(); cc.close()
        if r0: db.update_user(r0[0], password='uitest2026')
        else:  db.create_user('jim', 'Jim', 'admin', 'uitest2026')
    mid = db.create_model(MK, SHOE, 'test')['model_id']

    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        print('=' * 88)
        print('C-007b：畫面欄位由分區規格驅動（裁斷機橫跨 6 組後製工序）　port %d' % port)
        print('=' * 88)
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        with sync_playwright() as pw:
            br = pw.chromium.launch(); pg = br.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.fill('#username', 'jim'); pg.fill('#password', 'uitest2026')
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=60&segment=cutting' % mid,
                    wait_until='networkidle'); pg.wait_for_timeout(1600)

            def posts_in(zone):
                return pg.locator('table.zt[data-zone="%s"] input[class^="ps-"]' % zone).count()

            def ops_in(zone):
                return pg.locator('table.zt[data-zone="%s"] input[class^="po-"]' % zone).count()

            # 每分區的列數 = 既有 0 列 + 1 空白列 + 1 新增列 = 2 列
            rows_per_zone = pg.locator('table.zt[data-zone="裁斷機"] tbody tr').count()
            ck('前提 每分區至少畫得出列', rows_per_zone >= 1, '裁斷機 %d 列' % rows_per_zone)

            # ② 「不一定都有」：裁斷機 6 組、ATOM 0 組、YINGHUI 2 組
            ck('②-a ★裁斷機每列 6 組 post 標時欄',
               posts_in('裁斷機') == 6 * rows_per_zone,
               '%d 個（%d 列 × 6）' % (posts_in('裁斷機'), rows_per_zone))
            ck('②-b ★ATOM 0 組 post 欄（根本不畫，不是畫成 0 或空框）',
               posts_in('ATOM') == 0 and ops_in('ATOM') == 0,
               'std %d／ops %d' % (posts_in('ATOM'), ops_in('ATOM')))
            n_y = pg.locator('table.zt[data-zone="YINGHUI"] tbody tr').count()
            ck('②-c ★YINGHUI 2 組 post 欄（烘鞋垫／轉印鞋垫）',
               posts_in('YINGHUI') == 2 * n_y, '%d 個（%d 列 × 2）' % (posts_in('YINGHUI'), n_y))
            head = pg.locator('table.zt[data-zone="裁斷機"] thead').inner_text()
            for lab in ('印线/画线', '削皮', '贴补强', '涂边/烘毛边', '热压', '磨皮'):
                ck('②-d 裁斷機表頭有「%s」' % lab, lab in head)

            # ① 不硬編：不同分區欄數真的不同
            n_cut = pg.locator('table.zt[data-zone="裁斷機"] thead tr.hdr2 th').count()
            n_atom = pg.locator('table.zt[data-zone="ATOM"] thead tr.hdr2 th').count()
            ck('① ★分區決定欄：裁斷機欄數 ≠ ATOM 欄數（不是同一套版面）',
               n_cut != n_atom, '裁斷機 %d 欄／ATOM %d 欄' % (n_cut, n_atom))

            # ③ post_*_ops 鎖死、post_*_std 可填
            ck('③-a ★post_*_ops（理論人數）不可鍵入',
               pg.locator('table.zt[data-zone="裁斷機"] input[class^="po-"]').first.is_disabled())
            ck('③-b ★post_*_std（標時）可鍵入（手填源頭欄）',
               pg.locator('table.zt[data-zone="裁斷機"] input[class^="ps-"]').first.is_editable())

            # ④ 三套算法 + 即時重算，逐格對四個驗證值
            cut = 'table.zt[data-zone="裁斷機"] tbody tr'
            pg.locator(cut).first.locator(':is(input,select).lay').fill('1')
            pg.locator(cut).first.locator(':is(input,select).qty').fill('11')
            pg.locator(cut).first.locator(':is(input,select).cph').fill('1')
            # ★★C-741:連刀已經是真的 `<select>` —— ★選擇器不得再寫死 `input`,
            #   ★而且 `fill()` 對 `<select>` 會直接丟錯(★不是安靜失效,★但也不是系統壞)。
            pg.locator(cut).first.locator(':is(input,select).il').select_option('1')
            pg.wait_for_timeout(400)
            v1 = pg.locator(cut).first.locator(':is(input,select).st-out').input_value()
            ck('④-1 ★裁斷機刀數公式：層1件11刀1連刀1 → 標時 39600',
               abs(float(v1) - 39600) < 1e-6, v1)
            pg.locator(cut).first.locator(':is(input,select).il').select_option('2')
            pg.wait_for_timeout(400)
            v2 = pg.locator(cut).first.locator(':is(input,select).st-out').input_value()
            ck('④-2 ★★改連刀 2 → 即時重算成 19800（沒按儲存）',
               abs(float(v2) - 19800) < 1e-6, '%s → %s' % (v1, v2))
            th2 = pg.locator(cut).first.locator(':is(input,select).th-out').input_value()
            ck('④-2b 理論人數同步重算（19800÷60 = 330）',
               abs(float(th2) - 330) < 1e-6, th2)

            atom = 'table.zt[data-zone="ATOM"] tbody tr'
            box = pg.locator(atom).first.locator(':is(input,select).s-standard_time')
            if box.count() == 0:
                box = pg.locator(atom).first.locator(':is(input,select).nt')
            # ★先看在不在，再問可不可填——不然「被鎖成公式」時 locator 會逾時中止，
            #   變成崩潰而不是乾淨判紅（紅得對，但讀的人看不出紅在哪）。
            has_src = box.count() > 0
            ck('④-3a ★ATOM 的標時是**源頭欄可鍵入**（被鎖成公式＝缺陷）',
               has_src and box.is_editable(),
               '源頭欄存在=%s' % has_src)
            if not has_src:
                ck('④-3 ★ATOM 手填標時 7.5（不套裁斷機公式）', False, 'ATOM 沒有可填的標時欄')
                ck('④-3b ★ATOM 理論人數由手填標時算出', False, '同上')
                ck('④-3c ★ATOM 沒有灰底 st-out（標時不是衍生欄）', False, '標時被做成衍生欄')
                raise SystemExit(_finish())
            box.fill('7.5'); pg.wait_for_timeout(400)
            # 手填分區：標時就是那一格源頭欄本身（沒有另一個灰底 st-out）
            v3 = box.input_value()
            ck('④-3 ★ATOM 手填標時 7.5（不套裁斷機公式）', abs(float(v3) - 7.5) < 1e-9, v3)
            th3 = pg.locator(atom).first.locator(':is(input,select).th-out').input_value()
            ck('④-3b ★ATOM 理論人數由手填標時算出（7.5÷60 = 0.125）',
               abs(float(th3) - 0.125) < 1e-9, th3)
            ck('④-3c ★ATOM 沒有灰底 st-out（標時不是衍生欄）',
               pg.locator(atom).first.locator(':is(input,select).st-out').count() == 0)

            pg.goto(base + '/ie-edit?model_id=%d&eolr=60&segment=stitching' % mid,
                    wait_until='networkidle'); pg.wait_for_timeout(1400)
            st = 'table.zt tbody tr'
            pg.locator(st).first.locator(':is(input,select).nt').fill('12.5')
            pg.locator(st).first.locator(':is(input,select).ap').fill('10')
            pg.wait_for_timeout(400)
            v4 = pg.locator(st).first.locator(':is(input,select).st-out').input_value()
            ck('④-4 ★針車 正常×(1+寬放/100)：12.5/10% → 13.75',
               abs(float(v4) - 13.75) < 1e-6, v4)
            ck('④-5 ★針車分區沒有 post 欄（三套算法各走各的，欄也各走各的）',
               pg.locator('table.zt input[class^="ps-"]').count() == 0)

            ck('零錯誤 全程零 pageerror', not errs, errs[:2])
            br.close()
    finally:
        srv.terminate()
        try: srv.wait(timeout=10)
        except Exception: srv.kill()
        for s in ('', '-shm', '-wal'):
            try: os.remove(WORK + s)
            except OSError: pass
    g = sum(1 for _, ok in R if ok); r = len(R) - g
    print('\n' + '=' * 88); print('%d 綠 / %d 紅' % (g, r))
    for n_, ok in R:
        if not ok: print('  紅 - %s' % n_)
    print('=' * 88)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
