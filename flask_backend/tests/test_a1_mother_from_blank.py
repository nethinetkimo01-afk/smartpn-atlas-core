# -*- coding: utf-8 -*-
r"""★母本驗收：從【完全空白】用真滑鼠真鍵盤一筆一筆建，最後逐格對 Jim 手繪母本。

**死規則（母本明文）**：**不准用後端塞值驗**。本檔全程走真實畫面：
真開 Chromium、真點按鈕、真打字。唯一不經畫面的只有「建空庫 + 開伺服器 + 建管理員帳號」
——那是**開機**，不是**建資料**。

**母本（一格不可改）**：
    鞋名 100
      Model 100-1（ART: 100-1-1, 100-1-2, 100-1-3）
        EOLR 60  → cutting 10, stitching 11, Assembly 12
        EOLR 120 → cutting 15, stitching 16, Assembly 17
      Model 100-2（ART: 100-2-1, 100-2-2, 100-2-3）
        EOLR 60  → cutting 5,  stitching 6,  Assembly 7
        EOLR 120 → cutting 9,  stitching 10, Assembly 11

**側算基準**：填完後**重整畫面**，從**畫面上讀回來**逐格對母本；
再用 `sqlite3` 直查 `model_mp` 當第二道獨立基準（畫面與 DB 兩邊都要對得上）。

**紅向**：① 改 100-1 的一格 → 100-2 的 6 格逐格 0 變動；
② 鞋名層／ART 層改 MP → 後端根本沒有那條路（端點不存在，404/405）；
③ EOLR 軸：同 Model 的 60 與 120 是兩組不同數字。

跑法：python flask_backend/tests/test_a1_mother_from_blank.py
"""
import json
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
WORK = os.path.join(tempfile.gettempdir(), 'mother_%d.db' % os.getpid())
SEGS = ('cutting_mp', 'stitching_mp', 'assembly_mp')

SHOE = '100'
MOTHER = {
    '100-1': {60: (10, 11, 12), 120: (15, 16, 17)},
    '100-2': {60: (5, 6, 7),    120: (9, 10, 11)},
}
ARTS = {'100-1': ['100-1-1', '100-1-2', '100-1-3'],
        '100-2': ['100-2-1', '100-2-2', '100-2-3']}
R = []
# ── 紅向框架(工單 20261017 第十六項第 1 件;D 組。2026-10-17 紅向修理:每一條都改成「破壞打在產品上」)──────
#   正向那一輪 = 原樣 serve.py;紅向那一輪 = 同一份庫、同一個埠,改起「被弄壞的服務」(見下方 Srv / _RED_WRAPPER),
#   做跟正向一模一樣的畫面動作,再讀同一個觀測值。被測斷言就是本檔原本那條 ck 的判準(一字未放寬)。
#   ①   破壞 model_leak:database.set_model_mp_eolr 的 UPDATE 拿掉 model_id 條件(改 100-1 會寫到所有 Model 同 EOLR)
#        → 觀測 100-2 六格;被測 = 「改 100-1 → 100-2 六格 0 變動」。
#   ①-b 破壞 eolr_leak:同一句 UPDATE 拿掉 eolr 條件(改 EOLR60 會寫到同 Model 的 EOLR120)→ 觀測 100-1 EOLR120。
#   ③   同 eolr_leak:畫面重存 100-2 EOLR60(值不變)→ 觀測 (100-2@60, 100-2@120);被測 = 「60 與 120 是兩組不同數字」。
#        正向那一輪做同一個重存動作(原本只比兩個庫值、沒有任何動作 = 恆等式)。
#   ②   破壞 shoe_route / art_route:補上產品明文說「不存在」的那條路(app.py:3341「鞋名層與 ART 層沒有對應端點」)
#        → 觀測 HTTP 碼;被測 = 本檔原本那條「端點不存在(404/405)」。原本的設計是拿「Model 層 200」對「鞋名層 405」
#        比(壞輸入只換了網址,沒證明判準在產品長出那條路時會紅),這次改成真的讓產品長出那條路。
#   破壞沒下成功(錨點不中、函式沒換掉)→ 服務 exit 97 → 機制層判無效;中斷 → 框架判無效。
sys.path.insert(0, os.path.join(os.path.dirname(FB), 'tools'))
import redframe as RF   # noqa: E402
OBS = {}   # 名稱 → {'target', 'good': [...], 'bad': [...]}
MECH = {}  # 名稱 → 機制層錯誤(紅向服務起不來的原因)


def obs(name, kind, target, ok, got):
    OBS.setdefault(name, {'target': target, 'good': [], 'bad': []})[kind].append((target, bool(ok), got))


N1 = '紅向① 改 100-1 → 100-2 六格'
N1B = '紅向①-b 改 100-1 EOLR60 → 100-1 EOLR120'
N2S = '紅向② 鞋名層 MP 端點(壞輸入)vs Model 層(好輸入)'
N2A = '紅向② ART 層 MP 端點(壞輸入)vs Model 層(好輸入)'
N3 = '紅向③ 同 Model 的 60 與 120 是兩組不同數字'
EXPECTED = [
    (N1, '100-2 六格'),
    (N1B, '100-1 EOLR120'),
    (N2S, '鞋名層 MP 端點不存在'),
    (N2A, 'ART 層 MP 端點不存在'),
    (N3, '100-2 60 vs 120'),
]
_UPD = '"WHERE model_id=? AND eolr=?" % sets,'
RED_SPEC = {
    'model_leak': [{'kind': 'func', 'mod': 'database', 'name': 'set_model_mp_eolr', 'old': _UPD,
                    'new': '"WHERE (model_id=? OR 1=1) AND eolr=?" % sets,'}],
    'eolr_leak': [{'kind': 'func', 'mod': 'database', 'name': 'set_model_mp_eolr', 'old': _UPD,
                   'new': '"WHERE model_id=? AND (eolr=? OR 1=1)" % sets,'}],
    'shoe_route': [{'kind': 'route', 'path': '/api/shoe_name/<path:shoe>/mp', 'ep': 'red_shoe_mp', 'methods': ['PUT']}],
    'art_route': [{'kind': 'route', 'path': '/api/art/<path:art>/mp', 'ep': 'red_art_mp', 'methods': ['PUT']}],
}


def red_verdicts():
    out = []
    for name, target in EXPECTED:
        p = OBS.get(name) or {'good': [], 'bad': []}
        out.append(RF.judge(name, target, RF.observations(p['good']), p['bad'], MECH.get(name)))
    return out


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % (d,)) if d else ''))
    return bool(ok)


# ── 紅向修理(D 隊 2026-10-17):埠、帳號、行程內破壞的服務 ─────────────────────────────
#   ★埠:固定在 5872-5875(D 隊分支 F 的範圍),用前確認沒人在聽;不碰 5000/5040/5140/5797。
#   ★帳號:2026-10-14 中樞裁示 D-5 之後 admin「看全部資料但不能改」——建鞋型/Model/掛 ART/改 MP 只有 manager、
#     編輯 IE 只有 editor(data_entry,且要派給他)。出處:DC 1_規格/M1_IE/權限總表.md:19(第 6 列)、:31(第 20 列)、
#     :35(第 24 列)、:36(第 25 列);產品實作 ie_interface.html:695-701、ie_list.html:213/267(commit 1f99874 C-1469、
#     bc1b989 C-1466)。本檔原本用 admin 帳號 jim 建資料 → 「＋ 新增鞋型」不長出來、點擊逾時 = 測試落後於合約,不是產品回歸。
#   ★破壞:紅向那一輪改起「被弄壞的服務」——行程內把產品函式的原始碼用 RF.replace_once 改一處後 exec 回模組、
#     或把送出去的頁面用 RF.replace_once 改一處、或補一條產品明文說不該有的路由;錨點不中 → exit 97 → 機制層判無效。
#     產品檔本身一個字都不動(改的是記憶體裡的函式與回應內容)。
PORTS = range(5872, 5876)
TOOLS = os.path.join(os.path.dirname(FB), 'tools')
MGR, MGR_PW = 'red_mgr_t', 'uitest2026'
EDT, EDT_PW = 'red_edt_t', 'uitest2026'


def freeport():
    for p in PORTS:
        c = socket.socket(); c.settimeout(0.3)
        busy = c.connect_ex(('127.0.0.1', p)) == 0
        c.close()
        if busy:
            continue
        s = socket.socket()
        try:
            s.bind(('127.0.0.1', p)); s.close(); return p
        except OSError:
            s.close()
    raise RuntimeError('D 隊分支 F 的埠 5872-5875 全被佔用,不借別人的埠')


_RED_WRAPPER = r'''
import json, os, runpy, sys, inspect, textwrap
FB, TOOLS, SPEC = sys.argv[1], sys.argv[2], json.loads(open(sys.argv[3], encoding='utf-8').read())
os.chdir(FB); sys.path.insert(0, FB); sys.path.insert(0, TOOLS)
import redframe as RF
import database as db
import app as appmod
from flask import Response, jsonify
try:
    html = {}
    for it in SPEC:
        k = it['kind']
        if k == 'func':
            mod = db if it['mod'] == 'database' else appmod
            fn0 = getattr(mod, it['name'])
            src = textwrap.dedent(inspect.getsource(fn0))
            new = RF.replace_once(src, it['old'], it['new'])
            exec(compile(new, '<red:%s>' % it['name'], 'exec'), mod.__dict__)
            if getattr(mod, it['name']) is fn0:
                raise RF.RedInvalid('函式沒換掉:%s' % it['name'])
        elif k == 'html':
            if it['file'] not in html:
                html[it['file']] = open(os.path.join(os.path.dirname(FB), it['file']), encoding='utf-8').read()
            html[it['file']] = RF.replace_once(html[it['file']], it['old'], it['new'])
        elif k == 'route':
            def _mk(ep):
                def f(**kw):
                    return jsonify({'ok': True, 'red_injected': ep})
                f.__name__ = ep
                return f
            appmod.app.add_url_rule(it['path'], it['ep'], _mk(it['ep']), methods=it['methods'])
            if it['ep'] not in appmod.app.view_functions:
                raise RF.RedInvalid('路由沒補上:%s' % it['path'])
        else:
            raise RF.RedInvalid('不認得的破壞種類 %s' % k)
    if html:
        _orig = appmod.send_from_directory

        def _sfd(directory, path, *a, **kw):
            if path in html:
                return Response(html[path], mimetype='text/html')
            return _orig(directory, path, *a, **kw)
        appmod.send_from_directory = _sfd
        if appmod.send_from_directory is _orig:
            raise RF.RedInvalid('頁面沒換掉')
except RF.RedInvalid as ex:
    sys.stderr.write('RedInvalid:%s\n' % ex)
    sys.exit(97)
runpy.run_path(os.path.join(FB, 'serve.py'), run_name='__main__')
'''


class Srv:
    """起/停隔離服務。spec=None → 原樣 serve.py;spec=[...] → 行程內破壞後的 serve.py。"""

    def __init__(self, port, spec=None, tag='good'):
        self.port, self.spec, self.tag = port, spec, tag
        self.base = 'http://127.0.0.1:%d' % port
        self.err = os.path.join(tempfile.gettempdir(), 'redF_%d_%s.err' % (os.getpid(), tag))
        env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
                   SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
        self.files = [self.err]
        if spec is None:
            cmd = [sys.executable, '-u', 'serve.py']
        else:
            wp = os.path.join(tempfile.gettempdir(), 'redF_%d_%s_wrap.py' % (os.getpid(), tag))
            sp = os.path.join(tempfile.gettempdir(), 'redF_%d_%s_spec.json' % (os.getpid(), tag))
            open(wp, 'w', encoding='utf-8').write(_RED_WRAPPER)
            open(sp, 'w', encoding='utf-8').write(json.dumps(spec, ensure_ascii=False))
            self.files += [wp, sp]
            cmd = [sys.executable, '-u', wp, FB, TOOLS, sp]
        self.fe = open(self.err, 'w', encoding='utf-8')
        self.p = subprocess.Popen(cmd, cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=self.fe)
        self.up = wait_health(self.base, proc=self.p)
        self.mech = None
        if not self.up and self.p.poll() == 97:
            self.fe.flush()
            self.mech = open(self.err, encoding='utf-8', errors='replace').read().strip()[-400:]

    def stop(self):
        try:
            self.p.terminate()
            try: self.p.wait(timeout=10)
            except Exception: self.p.kill(); self.p.wait(timeout=10)
        finally:
            self.fe.close()
            for f in self.files:
                try: os.remove(f)
                except OSError: pass


def wait_health(base, t=40, proc=None):
    for _ in range(t * 2):
        if proc is not None and proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(base + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def make_users(db):
    """manager 建資料、editor 編 IE(D-5 之後的合約;見檔頭)。帳號名明顯是假的。"""
    for u, pw, role in ((MGR, MGR_PW, 'manager'), (EDT, EDT_PW, 'data_entry')):
        if not db.verify_login(u, pw):
            r = db.create_user(u, u, role, pw)
            assert r.get('ok'), r


def login(pg, base, user, pw):
    pg.context.clear_cookies()
    pg.goto(base + '/login', wait_until='domcontentloaded')
    pg.fill('#username', user); pg.fill('#password', pw)
    pg.click('button[type=submit]'); pg.wait_for_timeout(1200)


def raw(mid, eolr):
    c = sqlite3.connect(WORK); c.row_factory = sqlite3.Row
    r = c.execute('SELECT %s FROM model_mp WHERE model_id=? AND eolr=?'
                  % ','.join(SEGS), (mid, eolr)).fetchone()
    c.close()
    return tuple(r[s] for s in SEGS) if r else None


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
    db.init_db()                       # 空庫：只有 schema，沒有任何業務資料
    c = sqlite3.connect(WORK)
    import migrate; migrate.apply_all(c, verbose=False); c.commit(); c.close()
    make_users(db)                     # D-5 之後:manager 建資料、editor 編 IE(見檔頭『紅向修理』段)

    port = freeport()
    srv = Srv(port); SERVERS = [srv]; base = srv.base
    errs, bad = [], []
    try:
        print('=' * 78)
        print('★母本驗收：從完全空白手動建（真滑鼠真鍵盤）　port %d' % port)
        print('=' * 78)
        ck('P0 隔離 serve.py 起得來', srv.up, base)
        n0 = sqlite3.connect(WORK).execute('SELECT COUNT(*) FROM model').fetchone()[0]
        ck('P0-前提 ★起點真的是空白（model 表 0 列）', n0 == 0, 'model=%d 列' % n0)

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_page()
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('response', lambda r: bad.append('%s %s' % (r.status, r.url))
                  if r.status >= 500 else None)
            pg.on('dialog', lambda d: d.accept())

            login(pg, base, MGR, MGR_PW)          # manager:建鞋型/Model/掛 ART/改 MP(權限總表 第 24 列)

            # ── 前置：在 IE 畫面用真表單把 6 顆 ART 建出來（母本 e 要掛的東西）──────
            pg.goto(base + '/ie', wait_until='networkidle'); pg.wait_for_timeout(1200)
            for mk, arts in ARTS.items():
                pg.click('#btn-new-model'); pg.wait_for_timeout(400)
                pg.fill('#nm-name', SHOE)
                pg.fill('#nm-art', ', '.join(arts))
                pg.click('text=建立'); pg.wait_for_timeout(1200)
            got_arts = sqlite3.connect(WORK).execute('SELECT COUNT(*) FROM ob_articles').fetchone()[0]
            ck('前置 ★6 顆 ART 用 IE 畫面的真表單建出來（不是後端塞）', got_arts >= 6,
               'ob_articles=%d 列' % got_arts)

            # ── a. 真點「＋ 新增鞋型」建 100 ────────────────────────────────────
            pg.goto(base + '/models', wait_until='networkidle'); pg.wait_for_timeout(900)
            pg.fill('#nShoe', SHOE)
            pg.click('#btn-add-shoe'); pg.wait_for_timeout(500)
            ck('a 真點「＋ 新增鞋型」→ 畫面出現鞋型 %s' % SHOE,
               pg.locator('.shoe[data-shoe="%s"]' % SHOE).count() >= 1)

            # ── b. 真點「＋ 新增 Model」建 100-1、100-2 ────────────────────────
            for mk in MOTHER:
                pg.locator('.shoe[data-shoe="%s"] >> text=＋ 新增 Model' % SHOE).first.click()
                pg.wait_for_timeout(300)
                pg.fill('#nmk-%s' % SHOE, mk)
                pg.locator('text=建立').last.click()
                pg.wait_for_timeout(1000)
            ck('b 真點「＋ 新增 Model」建出兩個 Model',
               pg.locator('.model[data-key="100-1"]').count() == 1 and
               pg.locator('.model[data-key="100-2"]').count() == 1)

            def mid_of(mk):
                return int(pg.locator('.model[data-key="%s"]' % mk).first.get_attribute('data-model'))
            ids = {mk: mid_of(mk) for mk in MOTHER}
            ck('b-前提 兩個 Model 的 id 互不相同（否則下面在測同一顆）',
               len(set(ids.values())) == 2, ids)

            # ── c/d. 真點 Model 上的「✎ 編輯 MP」→ 填 60 與 120 兩組 ──────────
            for mk, per in MOTHER.items():
                mid = ids[mk]
                # ★編輯鈕在 Model 上：不按它，格子是鎖的
                locked = pg.locator('input.mp-e[data-model="%d"]' % mid).first.is_disabled()
                ck('c-鎖 %s 未按編輯鈕前，MP 格子是鎖住的' % mk, locked)
                pg.locator('.btn-edit-mp[data-model="%d"]' % mid).click()
                pg.wait_for_timeout(300)
                for eolr, (cu, st, asm) in per.items():
                    for seg, val in zip(SEGS, (cu, st, asm)):
                        pg.locator('input.mp-e[data-model="%d"][data-eolr="%d"][data-seg="%s"]'
                                   % (mid, eolr, seg)).fill(str(val))
                    pg.locator('.btn-save-mp[data-model="%d"][data-eolr="%d"]' % (mid, eolr)).click()
                    pg.wait_for_timeout(900)
                    pg.locator('.btn-edit-mp[data-model="%d"]' % mid).click()   # 重載後重新解鎖
                    pg.wait_for_timeout(300)
            ck('c/d 兩個 Model × 兩個 EOLR 都填完並按存', True, '（逐格對母本見下）')

            # ── e. 真的掛 ART ────────────────────────────────────────────────
            for mk, arts in ARTS.items():
                mid = ids[mk]
                for a in arts:
                    pg.locator('.model[data-model="%d"] >> text=＋掛 ART' % mid).first.click()
                    pg.wait_for_timeout(400)
                    sel = pg.locator('#asg%d select' % mid)
                    if sel.count():
                        sel.first.select_option(label=a) if a in sel.first.inner_text() else \
                            sel.first.select_option(value=a)
                    pg.locator('#asg%d >> text=掛上' % mid).first.click()
                    # ★等待條件寫對(2026-10-17 紅向修理):原本固定等 700ms,機器忙時 loadAll() 晚於下一次
                    #   「＋掛 ART」才重畫 → 剛長出來的下拉被洗掉 → 找不到「掛上」逾時(實得:同一支兩輪一過一中斷)。
                    #   改成等「掛上之後整頁重畫完」(下拉 #pick<mid> 消失)才進下一顆。
                    pg.wait_for_function('(m) => !document.getElementById("pick" + m)', arg=mid, timeout=20000)
                    pg.wait_for_timeout(200)
            cnt = {mk: sqlite3.connect(WORK).execute(
                'SELECT COUNT(*) FROM ob_articles WHERE model_id=?', (ids[mk],)).fetchone()[0]
                for mk in MOTHER}
            ck('e ★真的掛 ART：兩個 Model 各掛到 3 顆', all(v == 3 for v in cnt.values()), cnt)

            # ── f. 重整 → 從畫面逐格讀回來對母本 ──────────────────────────────
            pg.reload(wait_until='networkidle'); pg.wait_for_timeout(1400)
            screen, bad_cells = {}, []
            for mk, per in MOTHER.items():
                mid = ids[mk]
                for eolr, want in per.items():
                    got = tuple((pg.locator(
                        'input.mp-e[data-model="%d"][data-eolr="%d"][data-seg="%s"]'
                        % (mid, eolr, s)).input_value() or '').strip() for s in SEGS)
                    screen[(mk, eolr)] = got
                    for i, w in enumerate(want):
                        if got[i] == '' or float(got[i]) != float(w):
                            bad_cells.append((mk, eolr, SEGS[i], w, got[i]))
            ck('f ★★重整後【畫面】逐格對母本：2 Model × 2 EOLR × 3 段 ＝ 12 格全部相同',
               not bad_cells, '不符 %d 格%s' % (len(bad_cells), bad_cells[:3] if bad_cells else ''))
            print('\n  ── 從空白手動建出來的成品 vs 母本（逐格）──')
            print('  %-8s %-6s %-22s %-22s %s' % ('Model', 'EOLR', '母本(c/s/A)', '成品畫面(c/s/A)', '判定'))
            for mk, per in MOTHER.items():
                for eolr, want in per.items():
                    g = screen[(mk, eolr)]
                    same = all(g[i] != '' and float(g[i]) == float(want[i]) for i in range(3))
                    print('  %-8s %-6d %-22s %-22s %s'
                          % (mk, eolr, '/'.join(str(x) for x in want), '/'.join(g),
                             '✅ 相同' if same else '❌ 不符'))

            db_bad = [(mk, e) for mk, per in MOTHER.items() for e, want in per.items()
                      if raw(ids[mk], e) != tuple(float(x) for x in want)]
            ck('f-2 ★第二道獨立基準：直查 model_mp 也逐格相同（畫面與 DB 兩邊都對得上）',
               not db_bad, db_bad or '12 格全同')

            def ui_save_mp(mid, eolr, seg_vals):
                """畫面上按「✎ 編輯 MP」→ 改格 → 按存(跟本檔 c/d 步同一套真點)。"""
                pg.goto(base + '/models', wait_until='networkidle'); pg.wait_for_timeout(900)
                pg.locator('.btn-edit-mp[data-model="%d"]' % mid).click(); pg.wait_for_timeout(300)
                for seg, v in seg_vals.items():
                    pg.locator('input.mp-e[data-model="%d"][data-eolr="%d"][data-seg="%s"]'
                               % (mid, eolr, seg)).fill(str(v))
                pg.locator('.btn-save-mp[data-model="%d"][data-eolr="%d"]' % (mid, eolr)).click()
                pg.wait_for_timeout(900)

            # ★被測觀測(正向/紅向兩輪共用,判準一字未改)
            def look_1():          # 紅向①:100-2 六格逐格 0 變動
                b2 = {e: raw(ids['100-2'], e) for e in (60, 120)}
                ui_save_mp(ids['100-1'], 60, {'cutting_mp': PERTURB[0]})
                a2 = {e: raw(ids['100-2'], e) for e in (60, 120)}
                return b2 == a2, a2, b2

            def look_1b():         # 紅向①-b:同 Model 另一個 EOLR(120)沒被動到(看 look_1 那一次擾動的結果)
                v = raw(ids['100-1'], 120)
                return v == (15.0, 16.0, 17.0), v

            def look_3():          # 紅向③:畫面重存 100-2 EOLR60(值不變)後,60 與 120 仍是兩組不同數字
                ui_save_mp(ids['100-2'], 60, dict(zip(SEGS, MOTHER['100-2'][60])))
                v60, v120 = raw(ids['100-2'], 60), raw(ids['100-2'], 120)
                return v60 != v120, (v60, v120)

            # ★一定要**在瀏覽器裡**打（帶著 session）：用 urllib 從外面打會拿到 401，
            #   而 401 分不出「端點不存在」與「沒登入」——那樣的斷言等於沒在測（坑#2）。
            def probe(url):
                return pg.evaluate(
                    """async (u) => { const r = await fetch(u, {method:'PUT',
                         headers:{'Content-Type':'application/json'},
                         body: JSON.stringify({cutting_mp: 1})}); return r.status; }""", url)

            # ── 紅向① 改 100-1 一格 → 100-2 六格 0 變動(正向那一輪)─────────────
            PERTURB = [88]
            ok1, after2, before2 = look_1()
            ck('紅向①-前提 100-1 的 EOLR60 cutting 真的變成 88',
               raw(ids['100-1'], 60)[0] == 88.0, raw(ids['100-1'], 60))
            obs(N1, 'good', '100-2 六格', ok1, after2)
            ck('紅向① ★★改 100-1 → 100-2 的 6 格逐格 0 變動（Model 軸獨立）',
               ok1, '%s → %s' % (before2, after2))
            ok1b, v1b = look_1b()
            obs(N1B, 'good', '100-1 EOLR120', ok1b, v1b)
            ck('紅向①-b ★同 Model 的另一個 EOLR 沒被動到（EOLR 軸獨立）', ok1b, v1b)

            ok3, v3 = look_3()
            obs(N3, 'good', '100-2 60 vs 120', ok3, v3)
            ck('紅向③ ★同 Model 的 60 與 120 是兩組不同數字（畫面重存 100-2 EOLR60 之後）',
               ok3, '60=%s／120=%s' % v3)

            # ── 紅向② 鞋名層／ART 層改 MP：後端根本沒有那條路 ──────────────────
            ok_ep = probe('/api/model/%d/mp_eolr' % ids['100-1'])
            ck('紅向②-前提 ★對照組：Model 層那條路是**通的**（否則下面 404 可能只是伺服器壞了）',
               ok_ep in (200, 400), 'HTTP %s' % ok_ep)
            s1 = probe('/api/shoe_name/%s/mp' % SHOE)
            s2 = probe('/api/art/100-1-1/mp')
            obs(N2S, 'good', '鞋名層 MP 端點不存在', s1 in (404, 405), s1)
            obs(N2A, 'good', 'ART 層 MP 端點不存在', s2 in (404, 405), s2)
            ck('紅向② ★鞋名層改 MP 的端點**不存在**（不是把按鈕藏起來）',
               s1 in (404, 405), 'HTTP %s' % s1)
            ck('紅向② ★ART 層改 MP 的端點**不存在**', s2 in (404, 405), 'HTTP %s' % s2)

            ck('零錯誤 全程零 pageerror', not errs, errs[:2])
            ck('零錯誤 全程零 5xx', not bad, bad[:2])

            # ══ 紅向那幾輪:同一份庫、同一個埠,換起被弄壞的服務,做同樣的動作讀同樣的觀測值 ══════
            def red_round(mode, names, body):
                SERVERS[-1].stop()
                rs = Srv(port, RED_SPEC[mode], tag=mode); SERVERS.append(rs)
                if rs.mech or not rs.up:
                    for nm in names:
                        MECH[nm] = rs.mech or ('紅向服務 %s 起不來' % mode)
                    print('  [紅向 %s] 服務沒起來:%s' % (mode, rs.mech))
                    return
                login(pg, base, MGR, MGR_PW)
                body()
                print('  [紅向 %s] 跑完' % mode)

            def _r1():
                PERTURB[0] = 77
                ok, a2, b2 = look_1()
                obs(N1, 'bad', '100-2 六格', ok, a2)
                print('    ① 100-2 六格 %s → %s' % (b2, a2))

            def _r1b3():
                PERTURB[0] = 66
                look_1()                                  # 同一個擾動動作(改 100-1 EOLR60)
                ok, v = look_1b()
                obs(N1B, 'bad', '100-1 EOLR120', ok, v)
                ok, v = look_3()
                obs(N3, 'bad', '100-2 60 vs 120', ok, v)
                print('    ①-b 100-1@120=%s;③ 100-2 60/120=%s' % (look_1b()[1], v))

            def _r2s():
                s = probe('/api/shoe_name/%s/mp' % SHOE)
                obs(N2S, 'bad', '鞋名層 MP 端點不存在', s in (404, 405), s)
                print('    ② 鞋名層 HTTP %s' % s)

            def _r2a():
                s = probe('/api/art/100-1-1/mp')
                obs(N2A, 'bad', 'ART 層 MP 端點不存在', s in (404, 405), s)
                print('    ② ART 層 HTTP %s' % s)

            print('\n  ── 紅向那幾輪(被弄壞的服務)──')
            for mode, names, body in (('model_leak', [N1], _r1), ('eolr_leak', [N1B, N3], _r1b3),
                                      ('shoe_route', [N2S], _r2s), ('art_route', [N2A], _r2a)):
                try:
                    red_round(mode, names, body)
                except Exception as ex:                   # 紅向那一輪中斷 → 觀測值缺 → 框架判無效(不算紅)
                    print('  [紅向 %s] 中斷:%s: %s' % (mode, type(ex).__name__, str(ex)[:200]))
            br.close()
    except Exception:
        import traceback
        traceback.print_exc()
        R.append(('中斷:測試在中途丟例外(見上方 traceback)', False))
    finally:
        for _s in SERVERS:
            _s.stop()
        for s in ('', '-shm', '-wal'):
            try: os.remove(WORK + s)
            except OSError: pass

    g = sum(1 for _, ok in R if ok); r = len(R) - g
    print('\n' + '=' * 78)
    print('%d 綠 / %d 紅' % (g, r))
    for n, ok in R:
        if not ok: print('  紅 - %s' % n)
    print('=' * 78)
    vs = red_verdicts()
    for v in vs:
        print('  ' + v.line())
    print('紅向框架:' + RF.summary(vs))
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
