# -*- coding: utf-8 -*-
r"""2026-08-12 四項修正的斷言 ＋ 逐項紅向實證。

被驗的四項：
  F1  `/api/bianche/import_manual` 補 `_require_manager`（app.py）
  F2  `ds04.html` 群組表頭 `源頭欄` colspan 3→4（D-25 欄分類對齊）
  F3  `admin_users.html` 權限判定改 fail-closed（`_MY_ROLE` 預設最小權限、catch 不靜默）
  F4  死碼移除（`selfcheck.html` doUpdate 子樹、`ds03_ob_interface.html` 重複 return）

## 紅向的形狀（為什麼這樣寫才算數）

每一條斷言都配一組**突變**：把修正抽掉 → 該條**必須轉紅**；還原 → 必須轉綠。
不做這件事的話，「全綠」可能只是因為斷言根本沒在測東西
（本 repo 實得：「寫入中備份」曾在寫入 0 列時綠燈通過）。

★F1 額外配**對照組**：`read_only` 要 403、`manager` 要**不是** 403。
  只驗前者的話，一支「無論誰來都 403」的壞閘也會全綠 —— 那不是安全，是壞掉。

★F2 的斷言不是「colspan 加起來等於 10」這種算術，而是**逐欄比對語意**：
  每一欄被哪個群組表頭蓋到，必須與 tbody 那一格的 `cell-src`／`cell-drv` 分類一致。
  只驗總和的話，把 `其他` 改 4、`源頭` 留 3 也會綠，但「小時排量」照樣標成衍生欄。

用法：
    python test_fix0812_four.py            # 綠向 + 紅向全跑
    python test_fix0812_four.py --green    # 只跑綠向（不動任何檔案）
"""
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
APP = os.path.join(FB, 'app.py')
DS04 = os.path.join(ROOT, 'ds04.html')
ADMINU = os.path.join(ROOT, 'admin_users.html')
SELFCHK = os.path.join(ROOT, 'selfcheck.html')
DS03 = os.path.join(ROOT, 'ds03_ob_interface.html')
PW_ = 'fix0812pass'
R = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []


def tagless(d):
    """觀測值 = 探測函式回的實測說明(HTTP 碼/回應/解析結果),去掉開頭的「[綠]/[紅…]」標籤。"""
    return re.sub(r'^\[[^\]]*\]\s*', '', d or '')


def rf_red(name, target, base_obs, mutate_fn, run_fn, ckf, verdicts):
    """紅向框架共用:mutate_fn() → (原檔, 路徑) 或丟 RF.RedInvalid;run_fn() → [(fid, ok, got)];
    跑完一定還原;用 RF.judge 判,ckf(判定行, 是否有效)。中斷 = 觀測值取不到 = 無效。"""
    rows, mech, orig, path = [], None, None, None
    try:
        orig, path = mutate_fn()
    except RF.RedInvalid as ex:
        mech = str(ex)
    if orig is not None:
        try:
            rows = run_fn()
        except Exception as ex:   # noqa: BLE001
            print('  (紅向中斷:%s: %s)' % (ex.__class__.__name__, str(ex)[:200]))
        finally:
            wr(path, orig)
    v = RF.judge(name, target, base_obs, rows, mech)
    verdicts.append(v)
    ckf(v.line(), v.counted)
    return v


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name, ('\n        └─ %s' % detail) if detail else ''))
    return bool(ok)


def rd(p):
    return open(p, encoding='utf-8', newline='').read()


def wr(p, s):
    open(p, 'w', encoding='utf-8', newline='').write(s)


def freeport():
    """★AF 修(2026-10-17):原本 bind 0 拿隨機埠;多隊並行時埠段要分開 —— 改在 ATLAS_RF_PORTS(預設 5801-5819)
    裡挑一個沒人在聽的。整段都被佔 → 擲例外(不靜默退回隨機埠)。"""
    lo, hi = (int(x) for x in (os.environ.get('ATLAS_RF_PORTS') or '5801-5819').split('-'))
    for p in range(lo, hi + 1):
        s = socket.socket()
        try:
            s.bind(('127.0.0.1', p))
        except OSError:
            continue
        finally:
            s.close()
        c = socket.socket(); c.settimeout(0.2)
        try:
            if c.connect_ex(('127.0.0.1', p)) == 0:
                continue
        finally:
            c.close()
        return p
    raise RuntimeError('埠段 %d-%d 全被佔' % (lo, hi))


# ══════════════════════════════════════════════════════════════════════════
# 伺服器（隔離 DB，絕不碰真庫）
# ══════════════════════════════════════════════════════════════════════════
class Server:
    def __init__(self, dbpath):
        self.db = dbpath
        self.port = freeport()
        self.base = 'http://127.0.0.1:%d' % self.port
        self.p = None

    def start(self):
        env = dict(os.environ, ATLAS_DB=self.db, ATLAS_PORT=str(self.port),
                   SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
        self.p = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                with urllib.request.urlopen(self.base + '/api/health', timeout=2) as r:
                    if r.status == 200:
                        return True
            except Exception:
                time.sleep(0.5)
        return False

    def stop(self):
        if self.p:
            self.p.terminate()
            try:
                self.p.wait(timeout=10)
            except Exception:
                self.p.kill()
            self.p = None


def seed_db(dbpath):
    """建隔離庫 + 三種角色帳號。★不碰 D:\\smartpn-secrets 也不碰現場庫。"""
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(dbpath + s)
        except OSError:
            pass
    code = (
        'import os,sqlite3,sys\n'
        'sys.path.insert(0,%r)\n'
        'os.environ["ATLAS_DB"]=%r\n'
        'import database as db, migrate\n'
        'db.init_db()\n'
        'c=sqlite3.connect(%r); migrate.apply_all(c,verbose=False); c.commit(); c.close()\n'
        'print(db.create_user("f8mgr","王經理","manager",%r))\n'
        'print(db.create_user("f8ro","林唯讀","read_only",%r))\n'
        'print(db.create_user("f8adm","陳管理","admin",%r))\n'
        % (FB, dbpath, dbpath, PW_, PW_, PW_)
    )
    r = subprocess.run([sys.executable, '-c', code], cwd=FB, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=180)
    return r.returncode == 0, (r.stdout or '') + (r.stderr or '')


# ══════════════════════════════════════════════════════════════════════════
# 最小 HTTP 客戶端（帶 cookie）
# ══════════════════════════════════════════════════════════════════════════
class Cli:
    def __init__(self, base):
        self.base = base
        import http.cookiejar
        self.cj = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cj))

    def _do(self, req):
        try:
            with self.op.open(req, timeout=30) as r:
                return r.status, r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode('utf-8', 'replace')

    def login(self, u, p):
        body = json.dumps({'username': u, 'password': p}).encode()
        req = urllib.request.Request(self.base + '/api/login', data=body,
                                     headers={'Content-Type': 'application/json'}, method='POST')
        return self._do(req)

    def post_xlsx(self, path, month='2026-06'):
        """multipart/form-data 上傳一顆真的 xlsx（不是空 body）——
        ★前提很重要：如果送空 body，端點會在 400『file required』就返回，
          那麼「沒拿到 403」可能只是因為根本沒走到閘，不是閘不存在。"""
        try:
            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = 'CSA'
            ws.append(['LEAN', 'model', 'ART', 'qty', '裁斷', '針', '成型', '協理給', 'LEAN編制'])
            ws.append(['L1', 'M1', 'A1', 100, 1, 1, 1, 99, 88])
            bio = io.BytesIO()
            wb.save(bio)
            blob = bio.getvalue()
        except Exception:
            blob = b'PK\x03\x04dummy'
        b = '----f8bound'
        parts = []
        parts.append(('--%s\r\nContent-Disposition: form-data; name="month"\r\n\r\n%s\r\n' % (b, month)).encode())
        parts.append(('--%s\r\nContent-Disposition: form-data; name="file"; filename="x.xlsx"\r\n'
                      'Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n' % b).encode())
        parts.append(blob)
        parts.append(('\r\n--%s--\r\n' % b).encode())
        body = b''.join(parts)
        req = urllib.request.Request(self.base + path, data=body,
                                     headers={'Content-Type': 'multipart/form-data; boundary=%s' % b},
                                     method='POST')
        return self._do(req)


# ══════════════════════════════════════════════════════════════════════════
# F1：/api/bianche/import_manual 必須擋 read_only
# ══════════════════════════════════════════════════════════════════════════
def assert_F1(base, tag):
    """回傳 (前提ok, ro_403, mgr_not403, 說明)"""
    ro = Cli(base)
    st, _ = ro.login('f8ro', PW_)
    pre_ro = (st == 200)
    mgr = Cli(base)
    st2, _ = mgr.login('f8mgr', PW_)
    pre_mgr = (st2 == 200)
    s_ro, b_ro = ro.post_xlsx('/api/bianche/import_manual')
    s_mg, b_mg = mgr.post_xlsx('/api/bianche/import_manual')
    d = ('[%s] 前提 login(ro)=%s login(mgr)=%s ｜ read_only→HTTP %s %s ｜ manager→HTTP %s %s'
         % (tag, st, st2, s_ro, b_ro.strip()[:70], s_mg, b_mg.strip()[:70]))
    return (pre_ro and pre_mgr), (s_ro == 403), (s_mg != 403), d


# ══════════════════════════════════════════════════════════════════════════
# F2：ds04.html 群組表頭逐欄語意對齊
# ══════════════════════════════════════════════════════════════════════════
def parse_ds04(html):
    """回傳 (群組清單, 第二列欄名, tbody 每格的 D-25 class)。任何一段抓不到 → None。"""
    m = re.search(r'<tr class="grp-hdr">(.*?)</tr>\s*<tr>(.*?)</tr>', html, re.S)
    if not m:
        return None
    groups = []
    for gm in re.finditer(r'<th([^>]*)>(.*?)</th>', m.group(1), re.S):
        attrs, txt = gm.group(1), re.sub(r'<[^>]+>', '', gm.group(2)).strip()
        cs = re.search(r'colspan="(\d+)"', attrs)
        cls = re.search(r'class="([^"]+)"', attrs)
        groups.append({'span': int(cs.group(1)) if cs else 1,
                       'cls': cls.group(1) if cls else '', 'txt': txt})
    cols = [re.sub(r'<[^>]+>', '', x).strip() for x in re.findall(r'<th[^>]*>(.*?)</th>', m.group(2), re.S)]
    body = re.search(r'// Layer 4.*?html \+= `<tr>(.*?)</tr>`', html, re.S)
    if not body:
        return None
    cells = []
    for cm in re.finditer(r'<td([^>]*)>', body.group(1)):
        cl = re.search(r'class="(cell-src|cell-drv)"', cm.group(1))
        cells.append(cl.group(1) if cl else '')
    return groups, cols, cells


def assert_F2(html, tag):
    p = parse_ds04(html)
    if not p:
        return False, False, False, '[%s] 解析失敗（抓不到 grp-hdr / 欄名列 / tbody 樣板）' % tag
    groups, cols, cells = p
    total = sum(g['span'] for g in groups)
    pre = (len(cols) == 10 and len(cells) == 10)          # 前提：真的抓到 10 欄
    arith = (total == len(cols))                           # ① 覆蓋完整
    # ② 逐欄語意：cell-src 那一欄必須落在 grp-src 底下；cell-drv 必須落在 grp-drv 底下
    cover = []
    for g in groups:
        cover += [g] * g['span']
    sem_bad = []
    for i, c in enumerate(cells):
        if not c:
            continue
        if i >= len(cover):
            sem_bad.append('%s(第%d欄 %s) 沒有任何群組表頭蓋到' % (cols[i] if i < len(cols) else '?', i + 1, c))
            continue
        want = 'grp-src' if c == 'cell-src' else 'grp-drv'
        if want not in cover[i]['cls']:
            sem_bad.append('%s(第%d欄) tbody=%s 但表頭群組=「%s」(%s)'
                           % (cols[i], i + 1, c, cover[i]['txt'], cover[i]['cls'] or '無class'))
    sem = not sem_bad
    d = ('[%s] colspan 總和=%d 欄名列=%d 欄 tbody=%d 格 ｜ 群組=%s ｜ 語意違規=%s'
         % (tag, total, len(cols), len(cells),
            ' '.join('%s×%d' % (g['txt'] or '(空)', g['span']) for g in groups),
            ('；'.join(sem_bad) if sem_bad else '無')))
    return pre, arith, sem, d


# ══════════════════════════════════════════════════════════════════════════
# F3：admin_users.html fail-closed（Playwright 真渲染）
# ══════════════════════════════════════════════════════════════════════════
def assert_F3(base, tag):
    """回傳 (前提ok, me掛掉時無admin選項, admin登入時有admin選項且在第一位, 說明)"""
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        try:
            # ── 情境 A：manager 正常登入，/api/me 被攔掉（模擬伺服器掛/回非 JSON）──
            ctx = br.new_context(viewport={'width': 1280, 'height': 900})
            pg = ctx.new_page()
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.evaluate("""async () => { await fetch('/api/login',{method:'POST',
                headers:{'Content-Type':'application/json'},
                body:JSON.stringify({username:'f8mgr',password:'%s'})}); }""" % PW_)
            pg.route('**/api/me', lambda r: r.abort())
            pg.goto(base + '/admin/users', wait_until='networkidle')
            pg.wait_for_timeout(700)
            out['n_opt_degraded'] = pg.evaluate(
                "() => document.querySelectorAll('#f-role option[value=\"admin\"]').length")
            out['n_opt_total'] = pg.evaluate(
                "() => document.querySelectorAll('#f-role option').length")
            out['msg'] = pg.evaluate(
                "() => { const e=document.getElementById('msg'); return e? (e.textContent||'').trim() : '(無#msg)'; }")
            ctx.close()

            # ── 情境 B：admin 正常登入、/api/me 正常 → admin 選項必須在，且在第一位 ──
            ctx2 = br.new_context(viewport={'width': 1280, 'height': 900})
            pg2 = ctx2.new_page()
            pg2.goto(base + '/login', wait_until='domcontentloaded')
            pg2.evaluate("""async () => { await fetch('/api/login',{method:'POST',
                headers:{'Content-Type':'application/json'},
                body:JSON.stringify({username:'f8adm',password:'%s'})}); }""" % PW_)
            pg2.goto(base + '/admin/users', wait_until='networkidle')
            pg2.wait_for_timeout(700)
            out['admin_first'] = pg2.evaluate(
                "() => { const s=document.getElementById('f-role'); "
                "return s && s.options.length ? s.options[0].value : '(無)'; }")
            out['n_opt_admin'] = pg2.evaluate(
                "() => document.querySelectorAll('#f-role option[value=\"admin\"]').length")
            ctx2.close()
        finally:
            br.close()
    # 前提：選單本身要抓得到（不然「0 個 admin 選項」是因為整個選單都不在）
    pre = (out.get('n_opt_total', 0) >= 3 and out.get('n_opt_admin', 0) is not None)
    degraded_ok = (out.get('n_opt_degraded') == 0) and ('無法確認' in (out.get('msg') or ''))
    admin_ok = (out.get('n_opt_admin') == 1 and out.get('admin_first') == 'admin')
    d = ('[%s] /api/me 掛掉時：admin選項=%s 個、選單共 %s 個、#msg=「%s」｜ '
         'admin 登入時：admin選項=%s 個、第一個選項=%s'
         % (tag, out.get('n_opt_degraded'), out.get('n_opt_total'),
            (out.get('msg') or '')[:60], out.get('n_opt_admin'), out.get('admin_first')))
    return pre, degraded_ok, admin_ok, d


# ══════════════════════════════════════════════════════════════════════════
# F4：死碼
# ══════════════════════════════════════════════════════════════════════════
def strip_comments(src):
    r"""把 HTML 註解與 JS 行註解整段拿掉，只留**會執行的碼**。

    ★為什麼一定要這樣做（本檔第一版的假紅實得）：
      死碼移除時會**在原地留一段註解說明為什麼刪**（那是刻意的，不刪掉就沒人知道理由）。
      第一版的過濾只跳過「以 // 或 <!-- 開頭的行」，於是 HTML 註解的**續行**
      （`#updStatus 的唯一寫入者是…`）被當成殘留的死碼 → 判紅。
      那是**假紅**：它抓到的是刪除理由，不是死碼。
      ★假紅比沒有斷言更糟 —— 它會逼人去把斷言關掉。
      ∴ 正解是「掃碼不掃註解」，不是把 token 從清單裡拿掉。
    """
    s = re.sub(r'<!--.*?-->', '', src, flags=re.S)          # HTML 註解（含多行）
    out = []
    for ln in s.split('\n'):
        t = ln.strip()
        if t.startswith('//') or t.startswith('*') or t.startswith('/*'):
            continue
        ln = re.sub(r'(?<!:)//.*$', '', ln)                  # 行尾 // 註解（不誤砍 https://）
        out.append(ln)
    return '\n'.join(out)


def assert_F4(sc_html, ds03_html, tag):
    dead = []
    sc_code = strip_comments(sc_html)
    for tok in ('function doUpdate', 'btnUpd', 'updStatus', 'updHint', 'function setStatus',
                'function renderResult', 'function stopPoll'):
        for ln in sc_code.split('\n'):
            if tok in ln:
                dead.append('selfcheck.html: %s ← %s' % (tok, ln.strip()[:60]))
                break
    dup = len(re.findall(r'if\(!btn\) return;', strip_comments(ds03_html)))
    # 前提：checkVersionStatus 本體還在（不是整支被刪掉才「沒有重複」）
    pre = ('function checkVersionStatus' in ds03_html) and ('function load' in sc_html)
    sc_ok = not dead
    ds03_ok = (dup == 1)
    d = ('[%s] selfcheck 殘留=%s ｜ ds03 `if(!btn) return;` 出現 %d 次（應為 1）'
         % (tag, (dead or '無'), dup))
    return pre, sc_ok, ds03_ok, d


# ══════════════════════════════════════════════════════════════════════════
# 突變（紅向用）
# ══════════════════════════════════════════════════════════════════════════
MUT = {
    # ★F1 的錨點必須含**本端點獨有**的那行註解。
    #   實得（本檔第一版真的踩到）：原本用
    #     `err = _require_manager()\n    if err: return err\n    if not HAS_XLSX:`
    #   當錨點 —— 這串在 app.py 裡出現 **2 次**（另一次是 /api/ds04/import），
    #   `replace(...,1)` 換掉的是**前面那一支**，import_manual 的閘原封不動 →
    #   紅向跑出「read_only 仍得 403」而判紅。
    #   ★那一次的紅是**真的紅，但紅錯地方**：它抓到的是我的突變器打錯位置，不是修正失效。
    #     這正是「假紅同樣有害」的形狀 —— 若當時把它當成修正沒生效去改 app.py，就會改壞。
    #   ∴ 錨點改成唯一，並在 mutate() 加**唯一性斷言**（見該函式）。
    # ★AF 修(2026-10-17):閘已由 `_require_manager()` 收緊成 `_require_manager_only()`(權限總表第 36a 列:
    #   各匯入端點只有 manager),舊錨點 0 次;錨點改指向現行那道閘(仍含本端點獨有註解,唯一)。
    'F1': (APP,
           '    #   不受該頁 _CAN_EDIT 管，唯讀帳號用滑鼠就做得到。\n'
           '    err = _require_manager_only()\n    if err: return err\n',
           '    #   不受該頁 _CAN_EDIT 管，唯讀帳號用滑鼠就做得到。\n'),
    'F2': (DS04,
           '<th colspan="4" class="grp-src">源頭欄（人填／匯入）</th>',
           '<th colspan="3" class="grp-src">源頭欄（人填／匯入）</th>'),
    'F3': (ADMINU, None, None),          # 整段換回舊版，見 mutate()
    'F4a': (SELFCHK, None, None),        # 把 doUpdate 貼回去
    'F4b': (DS03,
            '  if(!btn) return;   // A包已移除更新鈕（Jim 令）——元素不在就什麼都不做\n  try{',
            '  if(!btn) return;   // A包已移除更新鈕（Jim 令）——元素不在就什麼都不做\n  if(!btn) return;\n  try{'),
}

OLD_F3 = """let _MY_ROLE = 'admin';

async function initAdminAuth() {
  try {
    const r = await fetch('/api/me');
    const d = await r.json();
    if (d.ok && d.user) {
      _MY_ROLE = d.user.role;
      if (_MY_ROLE === 'manager') {
        const adminOpt = document.querySelector('#f-role option[value="admin"]');
        if (adminOpt) adminOpt.remove();
      }
    }
  } catch {}
}
"""

OLD_F4A = """let POLL = null;
function setStatus(html){ document.getElementById('updStatus').innerHTML = html; }
function stopPoll(){ if(POLL){ clearInterval(POLL); POLL=null; } }

async function doUpdate(){
  const btn = document.getElementById('btnUpd');
  stopPoll();
  btn.disabled = true;
  setStatus('觸發更新中…');
}

async function load(){"""


def nl(s, ref):
    """把錨點/替換字串的換行對齊目標檔的換行。

    ★實得（本檔第一版當場炸出來的）：`app.py` 是 **CRLF**，而原始碼裡寫的錨點是 `\\n`。
      用 `newline=''` 讀進來的內容保留 `\\r\\n` → 錨點永遠對不上 → 突變套不上去。
      這裡刻意讓它**擲例外而不是靜默略過** —— 突變沒套上卻繼續跑，紅向會「沒有紅」，
      而「沒有紅」在報告上看起來跟「通過」一模一樣。
    """
    return s.replace('\n', '\r\n') if '\r\n' in ref else s


def mutate(key):
    """套上突變,回傳 (原檔內容, 檔案路徑)。錨點不唯一/找不到/換了沒變 → RF.RedInvalid(紅向框架機制層)。"""
    def one(text, mark):
        n = text.count(mark)
        if n != 1:
            raise RF.RedInvalid('破壞沒下成功:%s 定位錨點出現 %d 次(要恰好 1 次)「%s」' % (key, n, mark[:60]))
        return text.index(mark)
    if key == 'F3':
        p = ADMINU
        orig = rd(p)
        try:
            i = one(orig, '// ★fail-closed（2026-08-12）')
            j = one(orig, '// 權限判定失敗 → 明講')
            j = orig.index(nl('}\n', orig), orig.index('console.error', j)) + len(nl('}\n', orig))
        except ValueError as ex:
            raise RF.RedInvalid('破壞沒下成功:%s 定位失敗 %s' % (key, ex))
        out = orig[:i] + nl(OLD_F3, orig) + orig[j:]
        if out == orig:
            raise RF.RedInvalid('破壞沒下成功:%s 替換後文字沒變' % key)
        wr(p, out)
        return orig, p
    if key == 'F4a':
        p = SELFCHK
        orig = rd(p)
        i = one(orig, '// ★死碼移除（2026-08-12）')
        j = one(orig, 'async function load(){')
        out = orig[:i] + nl(OLD_F4A, orig) + orig[j + len('async function load(){'):]
        if out == orig:
            raise RF.RedInvalid('破壞沒下成功:%s 替換後文字沒變' % key)
        wr(p, out)
        return orig, p
    p, new, old = MUT[key]
    orig = rd(p)
    new, old = nl(new, orig), nl(old, orig)
    wr(p, RF.replace_once(orig, new, old))
    return orig, p


# ══════════════════════════════════════════════════════════════════════════
def main():
    green_only = '--green' in sys.argv
    dbp = os.path.join(tempfile.gettempdir(), 'fix0812_%d.db' % os.getpid())
    print('=' * 100)
    print('2026-08-12 四項修正：綠向斷言 + 逐項紅向實證')
    print('隔離庫：%s' % dbp)
    print('=' * 100)

    ok, log = seed_db(dbp)
    ck('P-0 前提：隔離庫建得起來、三種角色帳號建得出來', ok, log.strip().replace('\n', ' ')[:200])
    if not ok:
        return 2

    srv = Server(dbp)
    try:
        print('\n── 綠向（修正已套上） ──────────────────────────────────────────')
        ck('P-1 前提：隔離 serve.py 起得來', srv.start(), srv.base)

        BASE = []   # 紅向框架:正向觀測值 (fid, ok, got)
        pre, a, b, d = assert_F1(srv.base, '綠')
        BASE += [('F1-a', a, tagless(d)), ('F1-b', b, tagless(d))]
        ck('F1 前提：兩個角色都登得進去（否則 403 可能只是沒登入）', pre, d)
        ck('F1-a  read_only 打 /api/bianche/import_manual → 403', a)
        ck('F1-b  對照組：manager 打同一支 → 不是 403（證閘不是「擋所有人」）', b)

        pre, a, b, d = assert_F2(rd(DS04), '綠')
        BASE += [('F2-a', a, tagless(d)), ('F2-b', b, tagless(d))]
        ck('F2 前提：ds04.html 解析得到 10 欄表頭 + 10 格 tbody 樣板', pre, d)
        ck('F2-a  群組表頭 colspan 總和 == 欄數（覆蓋完整、無漏欄）', a)
        ck('F2-b  逐欄語意：cell-src 落在 grp-src、cell-drv 落在 grp-drv', b)

        pre, a, b, d = assert_F3(srv.base, '綠')
        BASE += [('F3-a', a, tagless(d)), ('F3-b', b, tagless(d))]
        ck('F3 前提：#f-role 選單抓得到（否則「0 個 admin 選項」沒有意義）', pre, d)
        ck('F3-a  /api/me 掛掉 → 無 admin 選項 且 #msg 明講失敗（fail-closed 且不靜默）', a)
        ck('F3-b  admin 正常登入 → admin 選項在，且仍在第一位（沒被 append 到最後）', b)

        pre, a, b, d = assert_F4(rd(SELFCHK), rd(DS03), '綠')
        BASE += [('F4-a', a, tagless(d)), ('F4-b', b, tagless(d))]
        base_obs = RF.observations(BASE)
        ck('F4 前提：兩支的活函式都還在（不是整支被刪光才「沒有死碼」）', pre, d)
        ck('F4-a  selfcheck.html 死碼子樹已清空（含 #updStatus/#updHint）', a)
        ck('F4-b  ds03_ob_interface.html 重複 return 只剩 1 次', b)
        srv.stop()

        if green_only:
            return report()

        # ══ 紅向 ══════════════════════════════════════════════════════════
        print('\n── 紅向：逐項抽掉修正，該條必須轉紅 ────────────────────────────')

        # F1（要重啟 server）
        def run_f1():
            srv2 = Server(dbp)
            try:
                ck('R-F1 前提：抽掉閘之後 server 仍起得來', srv2.start(), srv2.base)
                _pre, a2, b2, d2 = assert_F1(srv2.base, '紅')
                ck('R-F1 對照 manager 仍不是 403（證這條紅是因為閘沒了，不是 server 壞了）', b2)
                return [('F1-a', a2, tagless(d2)), ('F1-b', b2, tagless(d2))]
            finally:
                srv2.stop()
        rf_red('R-F1 抽掉 _require_manager', 'F1-a', base_obs, lambda: mutate('F1'), run_f1, ck, VERDICTS)

        # F2
        def run_f2():
            _pre, a2, b2, d2 = assert_F2(rd(DS04), '紅')
            return [('F2-a', a2, tagless(d2)), ('F2-b', b2, tagless(d2))]
        rf_red('R-F2 colspan 改回 3', ['F2-a', 'F2-b'], base_obs, lambda: mutate('F2'), run_f2, ck, VERDICTS)

        # F3（不用重啟：HTML 是靜態直送）
        def run_f3():
            srv3 = Server(dbp)
            try:
                ck('R-F3 前提：server 起得來', srv3.start())
                _pre, a2, b2, d2 = assert_F3(srv3.base, '紅')
                return [('F3-a', a2, tagless(d2)), ('F3-b', b2, tagless(d2))]
            finally:
                srv3.stop()
        rf_red('R-F3 改回 fail-open（預設 admin + catch{}）', 'F3-a', base_obs, lambda: mutate('F3'), run_f3, ck, VERDICTS)

        # F4a / F4b
        def run_f4():
            _pre, a2, b2, d2 = assert_F4(rd(SELFCHK), rd(DS03), '紅')
            return [('F4-a', a2, tagless(d2)), ('F4-b', b2, tagless(d2))]
        rf_red('R-F4a 把 doUpdate 貼回去', 'F4-a', base_obs, lambda: mutate('F4a'), run_f4, ck, VERDICTS)
        rf_red('R-F4b 把重複 return 貼回去', 'F4-b', base_obs, lambda: mutate('F4b'), run_f4, ck, VERDICTS)

        # 還原後必須全綠（證明紅向沒有把檔案改壞）
        print('\n── 還原後複驗 ──────────────────────────────────────────────────')
        srv4 = Server(dbp)
        ck('P-2 前提：還原後 server 起得來', srv4.start())
        pre, a, b, d = assert_F1(srv4.base, '還原')
        ck('F1 還原後  read_only → 403', a, d)
        _p, a, b, d = assert_F2(rd(DS04), '還原')
        ck('F2 還原後  覆蓋完整 + 逐欄語意', a and b, d)
        _p, a, b, d = assert_F3(srv4.base, '還原')
        ck('F3 還原後  fail-closed 生效', a and b, d)
        _p, a, b, d = assert_F4(rd(SELFCHK), rd(DS03), '還原')
        ck('F4 還原後  死碼仍清空', a and b, d)
        srv4.stop()
    finally:
        srv.stop()
        for s in ('', '-shm', '-wal'):
            try:
                os.remove(dbp + s)
            except OSError:
                pass
    return report()


def rf_dump(path, verdicts):
    import json as _j
    if path:
        _j.dump({'reds': [{'name': v.name, 'target': v.target, 'state': v.state, 'why': v.why} for v in verdicts]},
                open(path, 'w', encoding='utf-8'), ensure_ascii=False)


def report():
    g = sum(1 for _, ok in R if ok)
    r = len(R) - g
    print('\n' + '=' * 100)
    if VERDICTS:
        print('紅向框架:' + RF.summary(VERDICTS))
    print('%d 綠 / %d 紅   （共 %d 條）' % (g, r, len(R)))
    for n, ok in R:
        if not ok:
            print('  紅 - %s' % n)
    print('=' * 100)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    _rc = main()
    rf_dump(os.environ.get('RF_REPORT'), VERDICTS)
    sys.exit(_rc)
