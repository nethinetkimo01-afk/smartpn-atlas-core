# -*- coding: utf-8 -*-
r"""★階段一唯一驗收：員工能正確輸入一份完整的 IE 表（母本 a→h，真畫面真鍵盤）。

**驗收鐵律（Jim 2026-08-01）**：中樞已用真實數據模擬過的整條數據流，
必須**在真實介面上被正確操作與執行**——建鞋名 → Model → 填 IE 秒 → MP 算出 →
掛 ART → 查詢顯示，每個數字流到對的位置、與中樞模擬值**逐格相同**才算過。
**禁搜字串、禁後端塞值。**

**中樞模擬值（母本，一格不可改）**
    100-1  EOLR60 → 10/11/12   EOLR120 → 15/16/17
    100-2  EOLR60 →  5/ 6/ 7   EOLR120 →  9/10/11
**要打的 IE 秒**＝ MP × (3600÷EOLR)，每段拆 4 道（權重 1:2:3:4，故各道 MP 互不相同）。

**側算基準**：畫面上讀回來的值 ＋ `sqlite3` 直查 `model_ie_process` 兩道獨立基準。
**紅向**：MP 欄不可手改（readonly/disabled）；改 IE 秒 → MP 當場重算；
         改 100-1 → 100-2 逐格 0 變動；鞋名層/ART 層無 MP 端點。

跑法：python flask_backend/tests/test_ie_input_mother_flow.py
"""
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

import _atlas_dlg_helper as _dlg   # ★頁面內對話框的測試側回應器（見該檔檔頭）

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(tempfile.gettempdir(), 'ieflow_%d.db' % os.getpid())
SEGS = [('cutting', '裁斷'), ('stitching', '針車'), ('assembly', '成型')]
SHOE = '100'
MOTHER = {'100-1': {60: (10, 11, 12), 120: (15, 16, 17)},
          '100-2': {60: (5, 6, 7),    120: (9, 10, 11)}}
ARTS = {'100-1': ['100-1-1', '100-1-2', '100-1-3'],
        '100-2': ['100-2-1', '100-2-2', '100-2-3']}
W = [1, 2, 3, 4]
R = []
# ── 紅向框架(工單 20261017 第十六項第 1 件;D 組。2026-10-17 紅向修理:每一條都改成「破壞打在產品上」)──────
#   正向那一輪 = 原樣 serve.py;紅向那一輪 = 同一份庫、同一個埠,改起「被弄壞的服務」(見 Srv / _RED_WRAPPER),
#   做跟正向一模一樣的畫面動作,讀同一個觀測值;被測斷言就是本檔原本那條 ck 的判準(一字未放寬)。
#   ①   破壞 ie_model_leak:database.save_model_ie_rows 存檔時把正常時間順手寫到「別的 Model 同段同分區同序」那一道
#        → 觀測 100-2 六格 MP(直查庫逐筆重算);被測 = 「改 100-1 → 100-2 六格 0 變動」。
#   ①-b 作廢待裁(不計入):被測「改 EOLR60 → EOLR120 不動」的那道保護,已被 C-505~C-516「EOLR 兩版同源」
#        (commit 4ae4068,Jim 2026-08-18;database.py:6159-6170)刻意拿掉 —— 源頭欄只存一份,改 60 頁的 IE 秒
#        EOLR120 的 MP 依合約【就該】跟著變。ck 照留(會照實紅),交中樞裁。
#   ②×3 破壞 shoe_route / art_route / derived_put:補上產品明文說不存在的那條路(app.py:3341、mp_derived 只有 GET)
#        → 觀測 HTTP 碼;被測 = 本檔原本那條「端點不存在 / 只有 GET(404/405)」。
#   c-鎖 破壞 th_enabled:送出去的 ie_model_edit.html 裡 derInput() 對 th-out 不再帶 readonly disabled
#        → 觀測 input.th-out 的 disabled;被測 = 「MP 欄鎖死」。
#   h   破壞 segmp_frozen:送出去的頁面裡 recalc() 只在 #seg-mp 還不是數字時才寫它(載入後就不再即時重算)
#        → 觀測「改一道 IE 秒 +600(不存)後 #seg-mp 的即時增量」;被測 = 「當場算出來(+10)」。
#   破壞沒下成功(錨點不中、函式沒換掉)→ 服務 exit 97 → 機制層判無效;中斷 → 框架判無效。
sys.path.insert(0, os.path.join(os.path.dirname(FB), 'tools'))
import redframe as RF   # noqa: E402
OBS = {}
MECH = {}


def obs(name, kind, target, ok, got):
    OBS.setdefault(name, {'target': target, 'good': [], 'bad': []})[kind].append((target, bool(ok), got))


N1 = '紅向① 改 100-1 → 100-2 六格'
N1B = '紅向①-b 改 100-1 EOLR60 → 100-1 EOLR120 裁斷 MP'
N2S = '紅向② 鞋名層 MP 端點(壞輸入)vs IE 秒端點(好輸入)'
N2A = '紅向② ART 層 MP 端點(壞輸入)vs IE 秒端點(好輸入)'
N2D = '紅向② mp_derived PUT(壞輸入)vs IE 秒端點(好輸入)'
NL = 'docstring 紅向:MP 欄不可手改(c-鎖)'
NH = 'docstring 紅向:改 IE 秒 → MP 當場重算(h)'
T2 = {N2S: '鞋名層 MP 端點不存在', N2A: 'ART 層 MP 端點不存在', N2D: 'mp_derived 沒有 PUT'}
EXPECTED = [
    (N1, '100-2 六格 MP'),
    (N2S, T2[N2S]), (N2A, T2[N2A]), (N2D, T2[N2D]),
    (NL, 'MP 欄 disabled'),
    (NH, '#seg-mp 即時值'),
]
RED_SPEC = {
    'ie_model_leak': [{'kind': 'func', 'mod': 'database', 'name': 'save_model_ie_rows',
                       'old': "        conn.commit()\n        return {'ok': True, 'model_id': model_id, 'saved': len(prepared), 'stage_id': sid}",
                       'new': "        for _e, _seg, _z, _r, _vals, _pv in prepared:   # 紅向:正常時間順手寫到別的 Model 同段同分區同序\n"
                              "            if (_vals or {}).get('normal_time') is not None:\n"
                              "                conn.execute('UPDATE model_ie_process SET normal_time=? WHERE segment=? AND zone=? AND seq=? AND model_id<>?',\n"
                              "                             (_vals['normal_time'], _seg, _z, _r.get('seq', 1), model_id))\n"
                              "        conn.commit()\n        return {'ok': True, 'model_id': model_id, 'saved': len(prepared), 'stage_id': sid}"}],
    'th_enabled': [{'kind': 'html', 'file': 'ie_model_edit.html',
                    'old': """'readonly disabled tabindex="-1" title="'+esc(tip||AtlasI18n.t('tip.derived'))+'" '+""",
                    'new': """(cls==='th-out'?'':'readonly disabled ')+'tabindex="-1" title="'+esc(tip||AtlasI18n.t('tip.derived'))+'" '+"""}],
    'segmp_frozen': [{'kind': 'html', 'file': 'ie_model_edit.html',
                      'old': "$('seg-mp').textContent   = segTh? dec1(segTh) : '—';",
                      'new': "if(isNaN(parseFloat($('seg-mp').textContent))) $('seg-mp').textContent = segTh? dec1(segTh) : '—';"}],
    'shoe_route': [{'kind': 'route', 'path': '/api/shoe_name/<path:shoe>/mp', 'ep': 'red_shoe_mp', 'methods': ['PUT']}],
    'art_route': [{'kind': 'route', 'path': '/api/art/<path:art>/mp', 'ep': 'red_art_mp', 'methods': ['PUT']}],
    'derived_put': [{'kind': 'route', 'path': '/api/model/<int:model_id>/mp_derived', 'ep': 'red_mp_derived_put',
                     'methods': ['PUT']}],
}


def red_verdicts():
    out = []
    for name, target in EXPECTED:
        p = OBS.get(name) or {'good': [], 'bad': []}
        out.append(RF.judge(name, target, RF.observations(p['good']), p['bad'], MECH.get(name)))
    return out


VOID_PENDING = [(N1B, '作廢待裁:被測保護(改 EOLR60 不動 EOLR120)已被 C-505~C-516「EOLR 兩版同源」刻意拿掉'
                      '(commit 4ae4068,Jim 2026-08-18;database.py:6159-6170;DC 1_規格/M1_IE/10_SPEC.md:16575「model_ie_process 的 eolr 是 CANON_EOLR = 0(C-511)」),依合約改 60 頁 IE 秒 EOLR120 就該跟著變;不計入')]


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


def secs_for(mp, eolr):
    """該段要打的各道 IE 秒（加總 = mp × 除數；各道不等，故各道 MP 互不相同）。"""
    total = mp * (3600.0 / eolr)
    return [round(total * w / sum(W), 6) for w in W]


def db_seg_mp(mid, eolr, seg):
    """第二道獨立基準：直查明細**逐筆重算再加總**（不呼叫產品程式）。

    ★不能 SUM(standard_time) 再除一次——源頭已是「正常時間+寬放%」，
      且每筆寬放率可能不同，先加總再除會算錯。
    """
    # ★2026-10-17 紅向修理:C-505~C-516「EOLR 兩版同源」之後源頭欄一道一列、`eolr = CANON_EOLR(0)`
    #   (database.py:6159-6170),理論人數不落庫、依版本 EOLR 算。舊查法 `eolr=60/120` 在現行 schema 一律查無 → None,
    #   兩道基準與紅向①的觀測值都會變成「全 None = 全 None」(看起來不變,其實沒在量)。改查 CANON 列、依參數 eolr 算除數。
    c = sqlite3.connect(WORK)
    rows = c.execute('SELECT normal_time, allowance_pct, standard_time FROM model_ie_process '
                     'WHERE model_id=? AND eolr=0 AND segment=?', (mid, seg)).fetchall()
    c.close()
    div = 3600.0 / eolr
    tot, n = 0.0, 0
    for nt, ap, st in rows:
        if nt is not None:
            st = nt * (1.0 + (10.0 if ap is None else float(ap)) / 100.0)
        if st is None:
            continue
        tot += st / div; n += 1
    return tot if n else None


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
    make_users(db)                     # D-5 之後:manager 建資料、editor 編 IE(見檔頭『紅向修理』段)

    port = freeport()
    srv = Srv(port); SERVERS = [srv]; base = srv.base
    errs, bad = [], []
    try:
        print('=' * 80)
        print('★階段一驗收：員工輸入一份完整 IE 表（真畫面真鍵盤，從完全空白）　port %d' % port)
        print('=' * 80)
        ck('P0 隔離 serve.py 起得來', srv.up, base)
        n0 = sqlite3.connect(WORK).execute('SELECT COUNT(*) FROM model').fetchone()[0]
        n1 = sqlite3.connect(WORK).execute(
            'SELECT COUNT(*) FROM model_ie_process').fetchone()[0]
        ck('P0-前提 ★起點真的空白（model 0 列、IE 秒 0 列）', n0 == 0 and n1 == 0,
           'model=%d／ie=%d' % (n0, n1))

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_page()
            _dlg.install(pg)      # ★頁面內對話框回應器（中樞 2026-08-05 換掉 window.prompt）
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('response', lambda r: bad.append('%s %s' % (r.status, r.url))
                  if r.status >= 500 else None)
            PROMPT = _dlg.Answer(pg)
            pg.on('dialog', lambda d: d.accept(PROMPT['v']) if d.type == 'prompt' else d.accept())

            login(pg, base, MGR, MGR_PW)          # manager:建鞋型/Model/掛 ART/改 MP(權限總表 第 24 列)

            # 前置：用 IE 畫面的真表單把 6 顆 ART 建出來（母本 e 要掛的東西）
            pg.goto(base + '/ie', wait_until='networkidle'); pg.wait_for_timeout(1000)
            for mk, arts in ARTS.items():
                pg.click('#btn-new-model'); pg.wait_for_timeout(400)
                pg.fill('#nm-name', SHOE); pg.fill('#nm-art', ', '.join(arts))
                pg.click('text=建立'); pg.wait_for_timeout(1100)
            na = sqlite3.connect(WORK).execute('SELECT COUNT(*) FROM ob_articles').fetchone()[0]
            ck('前置 6 顆 ART 用真表單建出來（不是後端塞）', na >= 6, 'ob_articles=%d' % na)

            # ── a. 畫面 A 真點「＋ 新增鞋型」建 100 ──────────────────────────
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(800)
            PROMPT['v'] = SHOE
            pg.click('#btn-new-shoe'); pg.wait_for_timeout(600)
            ck('a ★畫面A 真點「＋ 新增鞋型」→ 列表出現鞋型 %s' % SHOE,
               SHOE in pg.locator('#grid').inner_text())

            # ── b. 右鍵選單「在此鞋型新增 Model」建 100-1 / 100-2 ───────────
            for mk in MOTHER:
                pg.locator('tr.mrow').first.click(button='right'); pg.wait_for_timeout(350)
                ck('b-選單 右鍵開得出選單且有「在此鞋型新增 Model」',
                   pg.locator('#ctx-newmodel').count() == 1) if mk == '100-1' else None
                PROMPT['v'] = mk
                pg.locator('#ctx-newmodel').click(); pg.wait_for_timeout(1100)
            ck('b ★右鍵選單真的建出兩個 Model',
               pg.locator('tr.mrow[data-key="100-1"]').count() >= 1 and
               pg.locator('tr.mrow[data-key="100-2"]').count() >= 1)
            mids = {}
            for mk in MOTHER:
                mids[mk] = int(pg.locator('tr.mrow[data-key="%s"]' % mk).first
                               .get_attribute('data-model'))
            ck('b-前提 兩個 Model 的 id 互不相同', len(set(mids.values())) == 2, mids)

            # ── e. 真的掛 ART（在 /models 畫面真點）────────────────────────
            pg.goto(base + '/models', wait_until='networkidle'); pg.wait_for_timeout(1000)
            for mk, arts in ARTS.items():
                mid = mids[mk]
                for a in arts:
                    pg.locator('.model[data-model="%d"] >> text=＋掛 ART' % mid).first.click()
                    pg.wait_for_timeout(400)
                    sel = pg.locator('#asg%d select' % mid)
                    if sel.count():
                        try: sel.first.select_option(value=a)
                        except Exception: sel.first.select_option(label=a)
                    pg.locator('#asg%d >> text=掛上' % mid).first.click()
                    # ★等待條件寫對(2026-10-17 紅向修理):原本固定等 700ms,機器忙時 loadAll() 晚於下一次
                    #   「＋掛 ART」才重畫 → 剛長出來的下拉被洗掉 → 找不到「掛上」逾時(實得:同一支兩輪一過一中斷)。
                    #   改成等「掛上之後整頁重畫完」(下拉 #pick<mid> 消失)才進下一顆。
                    pg.wait_for_function('(m) => !document.getElementById("pick" + m)', arg=mid, timeout=20000)
                    pg.wait_for_timeout(200)
            cnt = {mk: sqlite3.connect(WORK).execute(
                'SELECT COUNT(*) FROM ob_articles WHERE model_id=?', (mids[mk],)).fetchone()[0]
                for mk in MOTHER}
            ck('e ★真的掛 ART：兩個 Model 各 3 顆', all(v == 3 for v in cnt.values()), cnt)

            # ── e2. 分派給編輯者(manager 在列表右鍵「分派」;D-5/F-032 之後只有被派到的 editor 能編 IE)──
            #   ★順序改動的理由(2026-10-17 紅向修理):分派前置條件「Model 底下要先有 ART」
            #     (database.py assign_model_to_user「Model 底下一個 ART 都還沒掛 → fail-loud」),
            #     而編 IE 只能是被派到的 editor(權限總表.md:31 第 20 列、:36 第 25 列)
            #     ⇒ 掛 ART 必須在編 IE 之前。母本的數字與每一步的真點都沒變,只是 e 提前。
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(900)
            for mk in MOTHER:
                pg.locator('tr.mrow[data-key="%s"] td.mk' % mk).first.click(button='right')
                pg.wait_for_timeout(350)
                PROMPT['v'] = EDT
                pg.locator('#ctx-assign').click(); pg.wait_for_timeout(1200)
            na = sqlite3.connect(WORK).execute(
                'SELECT COUNT(DISTINCT m.id) FROM model m JOIN ob_articles a ON a.model_id=m.id '
                'JOIN ie_assignments s ON s.header_id=a.header_id '
                'JOIN sys_users u ON u.id=s.user_id WHERE u.username=?', (EDT,)).fetchone()[0]
            ck('e2 ★兩個 Model 都分派給編輯者（真點右鍵選單）', na == 2, '分派到的 Model %d 個' % na)

            # ── 換編輯者登入:編 IE(權限總表 第 20 列:只有被派到的 editor)──────────
            login(pg, base, EDT, EDT_PW)
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(900)

            # ── c/d. 雙擊進編輯頁，在黃底 IE 秒框真鍵入 ─────────────────────
            #   ★2026-10-17 紅向修理(測試落後於合約,附出處):
            #     ① C-505~C-516(commit 4ae4068,Jim 2026-08-18)「EOLR 兩版同源」:一道工序【一列】、源頭欄只存一份
            #        (database.py:6159-6170 `CANON_EOLR = 0`;Jim 逐字「同步漏一次就永遠不一樣,而且不會報錯」)。
            #        ⇒ IE 秒只能打一次(在 EOLR60 頁打),EOLR120 讀的是同一列、理論人數 = 標時 ÷ (3600/120)。
            #        原本「60 與 120 各打一套 IE 秒」在現行合約下不可能成立(打第二次 = 多長 4 道新列),所以只打 60。
            #        母本的 EOLR120 那 6 格(15/16/17、9/10/11)與 60 不成 2 倍 → 下面 f 那幾條 120 的格會照實紅;
            #        判準一字未改,留給中樞裁母本(見 _fix_report)。
            #     ② 裁斷段現行分區(畫面實得):裁斷機走層/件/刀數、ATOM/EMMA/Laser/YINGHUI 走機速/刀時,
            #        有「正常時間」欄的是 裁斷手工/移印/轉印 —— `input.s-standard_time` 已不存在。三段一律打 `input.nt`(寬放 0)。
            for mk, per in MOTHER.items():
                pg.locator('tr.mrow[data-key="%s"] td.mk' % mk).first.dblclick()  # ★入口只在 model 那一格（Jim 鐵則）
                pg.wait_for_url('**/ie-edit*', timeout=15000); pg.wait_for_timeout(1200)
                if mk == '100-1':
                    ck('c-頂部 編輯頁有 返回／鞋名·Model／EOLR 60·120／儲存',
                       pg.locator('#btn-back').count() == 1 and
                       pg.locator('#eolr-60').count() == 1 and
                       pg.locator('#eolr-120').count() == 1 and
                       pg.locator('#btn-save').count() == 1,
                       pg.locator('#ttl').inner_text())
                    ck('c-頁籤 段頁籤 裁斷／針車／成型／STF 都在',
                       all(pg.locator('#tab-%s' % s).count() == 1
                           for s in ('cutting', 'stitching', 'assembly', 'stf')))
                    ck('c-鎖 ★MP 欄是鎖死的（readonly＋disabled，員工改不了）',
                       pg.locator('input.th-out').first.is_disabled())
                for eolr in (60,):
                    want = per[eolr]
                    pg.locator('#eolr-%d' % eolr).click(); pg.wait_for_timeout(900)
                    for i, (segk, seglab) in enumerate(SEGS):
                        pg.locator('#tab-%s' % segk).click(); pg.wait_for_timeout(900)
                        secs = secs_for(want[i], eolr)
                        cls = 'nt'
                        remain = list(secs)
                        for _round in range(6):
                            if not remain:
                                break
                            news = pg.locator('tr[data-newrow="1"]')
                            placed = 0
                            for k in range(news.count()):
                                if not remain:
                                    break
                                tr = news.nth(k)
                                inp = tr.locator('input.%s' % cls)
                                if inp.count() == 0:      # 該分區沒有這個源頭欄（如裁斷機走刀數公式）
                                    continue
                                inp.first.fill(str(remain.pop(0)))
                                ap = tr.locator('input.ap')
                                if ap.count():
                                    ap.first.fill('0')
                                placed += 1
                            if remain:
                                if not placed:
                                    break
                                pg.locator('#btn-save').click(); pg.wait_for_timeout(1400)
                        ck('g-%s-%s-%d 四道全部填得進去（空白新增列夠用）'
                           % (mk, segk, eolr), not remain,
                           '還沒填完的：%s' % remain if remain else '4/4 填完')
                        pg.wait_for_timeout(350)
                        if mk == '100-1' and eolr == 60 and segk == 'cutting':
                            live = pg.locator('#seg-mp').inner_text()
                            ck('h ★IE 秒一打進去，段 MP 當場算出來（還沒按儲存）',
                               abs(float(live) - want[i]) < 1e-6,
                               '畫面即時顯示 %s（母本 %s）' % (live, want[i]))
                        pg.locator('#btn-save').click(); pg.wait_for_timeout(1400)
                pg.locator('#btn-back').click()
                pg.wait_for_url('**/ie-list*', timeout=15000); pg.wait_for_timeout(900)

            # ── f. 回列表重整 → 從畫面逐格讀回來對中樞模擬值 ────────────────
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(1400)
            screen, bad_cells = {}, []
            for mk, per in MOTHER.items():
                for eolr, want in per.items():
                    tr = pg.locator('tr.mrow[data-model="%d"][data-eolr="%d"]'
                                    % (mids[mk], eolr)).first
                    tds = tr.locator('td.mp')
                    # ★畫面上沒有這一列/這一格 → 記成空格(該格判不符、照實紅),不讓 30 秒逾時把後面全部斷掉
                    #   (2026-10-17 實得:列表現行一個 Model 只畫一列,EOLR120 那列不存在 → 原本整支中斷)
                    got = tuple(((tds.nth(i).inner_text() or '').strip() if tds.count() > i else '')
                                for i in range(3))
                    screen[(mk, eolr)] = got
                    for i, w in enumerate(want):
                        if got[i] in ('', '—') or abs(float(got[i]) - w) > 1e-6:
                            bad_cells.append((mk, eolr, SEGS[i][0], w, got[i]))
            ck('f ★★列表畫面逐格對中樞模擬值：2 Model × 2 EOLR × 3 段 ＝ 12 格全同',
               not bad_cells, '不符 %d 格%s' % (len(bad_cells), bad_cells[:3] if bad_cells else ''))
            ck('f-ART ★列表同時查得到 ART（存得住、查得到）',
               all(a in pg.locator('#grid').inner_text() for mk in ARTS for a in ARTS[mk]))

            print('\n  ── 畫面實際跑出的數據流 vs 中樞模擬值（逐格）──')
            print('  %-8s %-6s %-26s %-26s %s'
                  % ('Model', 'EOLR', '中樞模擬(c/s/A)', '畫面實跑(c/s/A)', '判定'))
            for mk, per in MOTHER.items():
                for eolr, want in per.items():
                    g = screen[(mk, eolr)]
                    same = all(g[i] not in ('', '—') and abs(float(g[i]) - want[i]) < 1e-6
                               for i in range(3))
                    print('  %-8s %-6d %-26s %-26s %s'
                          % (mk, eolr, '/'.join(str(x) for x in want), '/'.join(g),
                             '✅ 相同' if same else '❌ 不符'))

            db_bad = [(mk, e, s) for mk, per in MOTHER.items() for e, want in per.items()
                      for i, s in enumerate([x[0] for x in SEGS])
                      if db_seg_mp(mids[mk], e, s) is None
                      or abs(db_seg_mp(mids[mk], e, s) - want[i]) > 1e-6]
            ck('f-2 ★第二道獨立基準：直查 model_ie_process 算出來也 12 格全同',
               not db_bad, db_bad or '12 格全同')

            # ── f-3 ★取數路徑也要逐格對 ────────────────────────────────────
            #   列表畫面走 list_ie_models()，**編製表取數走 get_model_mp_derived()**——
            #   那是兩條不同的程式路徑。只驗列表的話，取數那條壞掉測試不會紅
            #   （實得：突變「各 Model 各存改成共用」時本測試仍全綠 ＝ 沒測到那條路）。
            api_bad = []
            for mk, per in MOTHER.items():
                for eolr, want in per.items():
                    d = pg.evaluate(
                        """async (u) => (await fetch(u,{credentials:'same-origin'})).json()""",
                        '/api/model/%d/mp_derived?eolr=%d' % (mids[mk], eolr))
                    for i, (segk, _) in enumerate(SEGS):
                        v = d.get(segk)
                        if v is None or abs(float(v) - want[i]) > 1e-6:
                            api_bad.append((mk, eolr, segk, want[i], v))
            ck('f-3 ★★取數路徑（編製表用的 mp_derived）也 12 格逐格對中樞模擬值',
               not api_bad, '不符 %d 格%s' % (len(api_bad), api_bad[:3] if api_bad else ''))

            # ══ 紅向(2026-10-17 紅向修理):被測觀測值的取法,正向/紅向兩輪共用;判準 = 本檔原本那幾條 ck,一字未放寬 ══
            def edit_url(mid, seg):
                return base + '/ie-edit?model_id=%d&eolr=60&segment=%s' % (mid, seg)

            def look_1(val):       # 紅向①:改 100-1 一道裁斷 IE 秒並存 → 100-2 六格(60/120 × 三段)MP 逐格 0 變動
                b2 = {e: tuple(db_seg_mp(mids['100-2'], e, s) for s, _ in SEGS) for e in (60, 120)}
                pg.goto(edit_url(mids['100-1'], 'cutting'), wait_until='networkidle'); pg.wait_for_timeout(1200)
                pg.locator('tr:not([data-newrow="1"]) input.nt').first.fill(str(val))
                pg.locator('#btn-save').click(); pg.wait_for_timeout(1500)
                a2 = {e: tuple(db_seg_mp(mids['100-2'], e, s) for s, _ in SEGS) for e in (60, 120)}
                return b2 == a2, a2, b2

            def look_lock():       # c-鎖:MP(理論人數)欄 disabled
                pg.goto(edit_url(mids['100-1'], 'cutting'), wait_until='networkidle'); pg.wait_for_timeout(1200)
                v = pg.locator('input.th-out').first.is_disabled()
                return v, v

            def look_h():          # h:改一道 IE 秒(+600 秒,寬放 0)不按存 → 段 MP 當場 +600/(3600/60) = +10
                mid = mids['100-2']
                pg.goto(edit_url(mid, 'cutting'), wait_until='networkidle'); pg.wait_for_timeout(1200)
                base_mp = db_seg_mp(mid, 60, 'cutting')
                inp = pg.locator('tr:not([data-newrow="1"]) input.nt').first
                inp.fill(str(float(inp.input_value()) + 600)); pg.wait_for_timeout(500)
                live = pg.locator('#seg-mp').inner_text()
                try:
                    delta = round(float(live) - base_mp, 4)
                except Exception:
                    delta = live
                pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(600)   # 不存,離開
                return isinstance(delta, float) and abs(delta - 10.0) < 1e-6, delta

            def probe(url, method='PUT'):
                return pg.evaluate(
                    """async ([u,m]) => { const r = await fetch(u,{method:m,
                        headers:{'Content-Type':'application/json'},
                        body: JSON.stringify({cutting_mp:1, mp:1})}); return r.status; }""",
                    [url, method])

            def look_2(which):
                u = {N2S: '/api/shoe_name/%s/mp' % SHOE, N2A: '/api/art/100-1-1/mp',
                     N2D: '/api/model/%d/mp_derived' % mids['100-1']}[which]
                s = probe(u)
                return s in (404, 405), s

            # ── 正向那一輪 ─────────────────────────────────────────────────
            ok1, a2, b2 = look_1(1200)
            obs(N1, 'good', '100-2 六格 MP', ok1, a2)
            ck('紅向-前提 100-1 的 EOLR60 裁斷 MP 真的變了',
               abs((db_seg_mp(mids['100-1'], 60, 'cutting') or 0) - 10) > 1e-6,
               db_seg_mp(mids['100-1'], 60, 'cutting'))
            ck('紅向① ★★改 100-1 → 100-2 的 6 格逐格 0 變動（各 Model 各存各的）',
               ok1, '%s → %s' % (b2, a2))
            v = db_seg_mp(mids['100-1'], 120, 'cutting')
            ck('紅向①-b ★同 Model 的 EOLR120 沒被動到（EOLR 軸獨立）',
               v is not None and abs(v - 15) < 1e-6, v)
            okl, vl = look_lock()
            obs(NL, 'good', 'MP 欄 disabled', okl, vl)
            ck('c-鎖(紅向用) ★MP 欄是鎖死的', okl, vl)
            okh, vh = look_h()
            obs(NH, 'good', '#seg-mp 即時值', okh, vh)
            ck('h(紅向用) ★改一道 IE 秒(+600)不按存 → 段 MP 當場 +10', okh, vh)

            okp = probe('/api/model/%d/ie_row' % mids['100-1'])
            ck('紅向②-前提 對照組：IE 秒那條路是通的（否則 404 只是伺服器壞了）',
               okp in (200, 400), 'HTTP %s' % okp)
            r2 = {nm: look_2(nm) for nm in (N2S, N2A, N2D)}
            for nm in (N2S, N2A, N2D):
                obs(nm, 'good', T2[nm], r2[nm][0], r2[nm][1])
            ck('紅向② ★鞋名層改 MP 端點不存在', r2[N2S][0], 'HTTP %s' % r2[N2S][1])
            ck('紅向② ★ART 層改 MP 端點不存在', r2[N2A][0], 'HTTP %s' % r2[N2A][1])
            ck('紅向② ★MP（衍生）只有 GET，沒有 PUT', r2[N2D][0], 'HTTP %s' % r2[N2D][1])

            ck('零錯誤 全程零 pageerror', not errs, errs[:2])
            ck('零錯誤 全程零 5xx', not bad, bad[:2])

            # ── 紅向那幾輪:同一份庫、同一個埠,換起被弄壞的服務,做一樣的動作讀一樣的觀測值 ──
            def red_round(mode, names, body):
                SERVERS[-1].stop()
                rs = Srv(port, RED_SPEC[mode], tag=mode); SERVERS.append(rs)
                if rs.mech or not rs.up:
                    for nm in names:
                        MECH[nm] = rs.mech or ('紅向服務 %s 起不來' % mode)
                    print('  [紅向 %s] 服務沒起來:%s' % (mode, rs.mech))
                    return
                login(pg, base, EDT, EDT_PW)
                body()
                print('  [紅向 %s] 跑完' % mode)

            def _r1():
                ok, a, b = look_1(1500)
                obs(N1, 'bad', '100-2 六格 MP', ok, a)
                print('    ① 100-2 六格 %s → %s' % (b, a))

            def _rl():
                ok, v = look_lock()
                obs(NL, 'bad', 'MP 欄 disabled', ok, v)
                print('    c-鎖 th-out disabled=%s' % v)

            def _rh():
                ok, v = look_h()
                obs(NH, 'bad', '#seg-mp 即時值', ok, v)
                print('    h 段 MP 即時差 %s' % v)

            def _r2(nm):
                def f():
                    ok, s = look_2(nm)
                    obs(nm, 'bad', T2[nm], ok, s)
                    print('    ② %s HTTP %s' % (T2[nm], s))
                return f

            print('\n  ── 紅向那幾輪(被弄壞的服務)──')
            for mode, names, body in (('ie_model_leak', [N1], _r1), ('th_enabled', [NL], _rl),
                                      ('segmp_frozen', [NH], _rh),
                                      ('shoe_route', [N2S], _r2(N2S)), ('art_route', [N2A], _r2(N2A)),
                                      ('derived_put', [N2D], _r2(N2D))):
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
    print('\n' + '=' * 80)
    print('%d 綠 / %d 紅' % (g, r))
    for n, ok in R:
        if not ok: print('  紅 - %s' % n)
    print('=' * 80)
    vs = red_verdicts()
    for v in vs:
        print('  ' + v.line())
    for nm, why in VOID_PENDING:
        print('  [作廢待裁] %s:%s' % (nm, why))
    print('紅向框架:' + RF.summary(vs))
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
