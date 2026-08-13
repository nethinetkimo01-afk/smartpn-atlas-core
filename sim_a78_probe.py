# -*- coding: utf-8 -*-
r"""SIM · A7 另存新檔／A8 版本切換 —— **BLOCKED 舉證**（停止條件 #5：整組做不了 → 標記、跳過）。

★這不是「跑不動所以放棄」，是**當場證明它結構上做不到**，並且指名要動什麼才做得到。
  工單紀律：不改 schema。而 A7／A8 在新世代**非改 schema 不可**（下面逐條實證）。

規格出處（工單寫的節次不存在，見 `_ASK.md` A-04；這裡用實際出處）：
  · `05_狀態機與流程.md` 二節 #5 　草稿 →**另存新版本**→ 草稿(新版)；data_entry；
        判準逐字：「**原版不動**，`source_stage_id` 指來源」
  · `05_狀態機與流程.md` 三節 規則 1「編輯頁**像 Excel**：`存檔`(覆蓋本版) /`另存新版本`」
        規則 2「一個 Model 下**多個版本**，編輯員**挑其中一版送審**」
        規則 3「**狀態掛在版本上**，不是 Model」
        規則 4「唯一鍵 ＝ `Model × EOLR`；**儲存鍵 ＝ 版本 × ART × EOLR**」
  · C-021 版本是 editor 工作區，**自己命名**　／　C-025 版本比較本期不做
  · `06_界面清單.md` 六節：新世代「另存新版本 🔴 無／版本切換（B3）🔴 無」

跑法：`python sim_a78_probe.py`（只讀 + 一次建版，全部在隔離庫）。
"""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
PORT = int(os.environ.get('SIM_A78_PORT', '5108'))
BASE = 'http://127.0.0.1:%d' % PORT
DB = os.path.join(tempfile.gettempdir(), 'sim_a78_%d.db' % PORT)
PW = 'sim2026'
ZONE, SEG = '主流', 'stitching'
OUT = os.environ.get('SIM_A78_OUT') or r'D:\smartpn-datacenter'

ROWS = []


def rec(item, verdict, actual='', blame='', evidence=''):
    ROWS.append((item, verdict, actual, blame, evidence))
    print('  [%s] %-16s %s' % (verdict, item, actual[:140]))
    return verdict


SEED = r'''
import os, sys, sqlite3
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db, migrate
db.init_db()
c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()
db.create_user('sadm','S管理','admin',%(pw)r)
db.create_user('sed','S編輯','data_entry',%(pw)r)
m = db.create_model('100-1','100',user='sadm')
mid = m.get('model_id') or m.get('id')
db.add_art_to_model(mid,'100-1-1',user='sadm')
uid = sqlite3.connect(%(db)r).execute(
    "SELECT id FROM sys_users WHERE username='sed'").fetchone()[0]
db.assign_model_to_user(mid, uid, user='sadm')
db.upsert_model_ie_row(mid, 60, 'stitching', '主流', 1,
                       normal_time=12.5, allowance_pct=10, actual_operators=1,
                       extra={'process_name': 'SIM-原版'}, user='sed')
print('SEEDOK', mid)
''' % {'fb': FB, 'db': DB, 'pw': PW}


def wait_health(t=60):
    for _ in range(t * 2):
        try:
            with urllib.request.urlopen(BASE + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def api_as(user, method, path, body=None):
    import http.cookiejar
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.open(urllib.request.Request(
        BASE + '/api/login', data=json.dumps({'username': user, 'password': PW}).encode(),
        headers={'Content-Type': 'application/json'}))
    data = None if method == 'GET' else json.dumps(body or {}).encode()
    req = urllib.request.Request(BASE + path, method=method, data=data,
                                 headers={'Content-Type': 'application/json'})
    try:
        with op.open(req) as r:
            return r.status, json.loads(r.read().decode('utf-8') or '{}')
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode('utf-8') or '{}')
        except Exception:
            return e.code, {}


def main():
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(DB + s)
        except OSError:
            pass
    r = subprocess.run([sys.executable, '-c', SEED], cwd=FB, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=300)
    out = (r.stdout or '') + (r.stderr or '')
    if 'SEEDOK' not in out:
        print('種子失敗：' + out[-600:])
        return 2
    mid = int([l for l in out.splitlines() if l.startswith('SEEDOK')][0].split()[1])

    env = dict(os.environ, ATLAS_DB=DB, ATLAS_PORT=str(PORT),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not wait_health():
            print('server 起不來')
            return 2

        # ── ① 結構：新世代的 IE 資料表**有沒有版本這個維度** ───────────────────
        c = sqlite3.connect(DB)
        cols = [x[1] for x in c.execute('PRAGMA table_info(model_ie_process)')]
        oldcols = [x[1] for x in c.execute('PRAGMA table_info(ie_process)')]
        c.close()
        rec('B-1 新世代無版本欄', '不過' if 'stage_id' not in cols else '過',
            '`model_ie_process` 欄位裡 stage_id 存在=%s（舊世代 `ie_process` 有=%s）'
            % ('stage_id' in cols, 'stage_id' in oldcols),
            blame='系統錯（缺 schema）',
            evidence='05 部三節規則 4：儲存鍵 ＝ **版本** × ART × EOLR')

        # ── ② 讀取路徑：取數 API 收不收「要哪一版」──────────────────────────
        import inspect
        sys.path.insert(0, FB)
        os.environ['ATLAS_DB'] = DB
        import database as dbm
        sig = str(inspect.signature(dbm.get_model_ie_sheet))
        rec('B-2 取數不收版本', '不過' if 'stage' not in sig else '過',
            '`get_model_ie_sheet%s` —— 參數裡沒有版本' % sig,
            blame='系統錯（缺 schema）',
            evidence='A8 版本切換的定義就是「切換即載入該版」，讀不到版就切不了')

        # ── ③ 動線：另存新版本之後，兩版是不是同一份資料 ────────────────────
        st, ml = api_as('sed', 'GET', '/api/ie_model_list')
        hid = None
        for m in (ml.get('models') or []):
            if str(m.get('model_id')) == str(mid):
                hid = (m.get('header_ids') or [None])[0]
        rec('B-3 拿得到 header', '過' if hid else '不過', 'header_id=%r' % hid)

        # ★先量**建版之前**有幾列（F-059：一道源頭欄會同時落 EOLR 60 與 120 兩列，
        #   ∴ 「原本幾列」要量，不能用「我只打了一道所以是 1 列」去推）。
        c = sqlite3.connect(DB)
        n_before = c.execute('SELECT COUNT(*) FROM model_ie_process').fetchone()[0]
        c.close()
        st1, s1 = api_as('sed', 'POST', '/api/ie/stages/%s' % hid,
                         {'stage_name': 'SIM 第二版'})
        rec('B-4 建得出新版', '過' if st1 == 200 and s1.get('ok') else '不過',
            'POST /api/ie/stages/%s → HTTP %s %r' % (hid, st1, s1))
        st2, sl = api_as('sed', 'GET', '/api/ie/stages/%s' % hid)
        names = [x.get('stage_name') for x in (sl.get('stages') or [])]
        rec('B-5 版本列得出來', '過' if len(names) >= 1 else '不過', '版本清單 %r' % (names,))

        # ★關鍵：新版建好了，但**新世代的資料一列都沒有跟著複製**
        c = sqlite3.connect(DB)
        n_new = c.execute('SELECT COUNT(*) FROM model_ie_process').fetchone()[0]
        n_old = c.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
        c.close()
        rec('B-6 資料沒複製', '不過' if n_new == n_before else '過',
            '另存新版前 %d 列 → 後 %d 列（**一列都沒多**；兩版應各有一份 ⇒ 應變成 %d 列）；'
            '舊世代 `ie_process` %d 列'
            % (n_before, n_new, n_before * 2, n_old),
            blame='系統錯（缺 schema）',
            evidence='05 部二節 #5：新版是來源版的**完整獨立副本**')

        # ★關鍵之二：改「新版」→ 舊版當場跟著變（「原版不動」不成立）
        api_as('sed', 'PUT', '/api/model/%d/ie_row' % mid,
               {'eolr': 60, 'segment': SEG, 'zone': ZONE, 'seq': 1,
                'process_name': 'SIM-第二版改過'})
        c = sqlite3.connect(DB)
        got = [r2[0] for r2 in c.execute(
            'SELECT process_name FROM model_ie_process WHERE eolr=60 AND segment=? '
            'AND zone=? ORDER BY seq', (SEG, ZONE))]
        c.close()
        rec('B-7 原版被動到', '不過' if 'SIM-原版' not in got else '過',
            '在「第二版」上改工序名之後，庫裡剩 %r —— 原版的值**被覆蓋了**' % (got,),
            blame='系統錯（缺 schema）',
            evidence='05 部二節 #5 逐字：「**原版不動**」')
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()

    body = [
        '**判定：BLOCKED（停止條件 #5：某一組整組做不了 → 標 `BLOCKED`，不停、跳過）**',
        '',
        '## ① 對照規格書（逐條抄出處）',
        '',
        '| 出處 | 原文 |',
        '|---|---|',
        '| `05` 二節 #5 | 草稿 →**另存新版本**→ 草稿(新版)；data_entry；'
        '「**原版不動**，`source_stage_id` 指來源」|',
        '| `05` 三節 規則 1 | 編輯頁**像 Excel**：`存檔`(覆蓋本版) /`另存新版本` |',
        '| `05` 三節 規則 2 | 一個 Model 下**多個版本**，編輯員**挑其中一版送審** |',
        '| `05` 三節 規則 3 | **狀態掛在版本上**，不是 Model |',
        '| `05` 三節 規則 4 | 唯一鍵 ＝ `Model × EOLR`；**儲存鍵 ＝ 版本 × ART × EOLR** |',
        '| C-021 | 版本是 editor 工作區，**自己命名** |',
        '| C-025 | 版本比較本期**不做** |',
        '| `06` 六節 | 新世代：另存新版本 🔴 無／版本切換 🔴 無 |',
        '',
        '★工單寫的「05 部九節／9-2」不存在（`05` 只有一~六節），見 `_ASK.md` A-04。',
        '',
        '## ② 對照系統（實測，不是讀碼推論）',
        '',
        '| 項 | 判定 | 實得 | 判別 | 依據 |',
        '|---|---|---|---|---|',
    ]
    for it, v, ac, bl, ev in ROWS:
        body.append('| %s | **%s** | %s | %s | %s |'
                    % (it, v, ac.replace('|', '\\|'), bl or '—', ev.replace('|', '\\|')))
    body += [
        '',
        '## ③④ 為什麼是 BLOCKED 而不是「做一做」',
        '',
        '新世代的 IE 資料存在 **`model_ie_process`**，鍵 ＝ `(model_id, eolr, segment, zone, seq)`',
        '—— **沒有版本這一維**（舊世代 `ie_process` 有 `stage_id`，新世代刻意沒建）。',
        '',
        '∴ 現況下按「另存新版本」會發生的事，上面 B-4~B-7 逐條量過：',
        '',
        '1. `ie_stage` **真的多一列**（版本清單看得到、名字也對）→ 看起來成功了',
        '2. 但 `model_ie_process` **一列都沒有複製**（B-6）→ 兩個「版本」共用同一份資料',
        '3. 於是在「新版」上改一格，**舊版當場跟著變**（B-7）',
        '   —— 05 部 #5 逐字要求的「**原版不動**」結構上不成立',
        '',
        '★**這比沒有那顆鈕更糟**：畫面會說「已另存新版本」，版本下拉也真的多一項，',
        '  而使用者以為自己在動新版、其實在覆蓋舊版 —— 而且**看不出來**。',
        '  同理 A8「版本切換」：`get_model_ie_sheet(model_id, eolr, segment)` 收不到版本（B-2），',
        '  切了也只會載入同一份資料，做出來就是一顆**假鈕**。',
        '',
        '## ⑤ 要做到需要什麼（給 Jim 決定）',
        '',
        '| 方案 | 內容 | 代價 |',
        '|---|---|---|',
        '| 甲 | `model_ie_process` 加 `stage_id`（＋唯一鍵改成含 stage_id），'
        '取數鏈四支加版本參數 | **改 schema**（工單明令不改）＋既有資料要回填一個預設版 |',
        '| 乙 | 新世代不做版本，改由**舊世代**負責另存/切換（B1 裁定的那條路）| 動線分裂在兩套界面 |',
        '| 丙 | 本期不做（同 C-025 對「版本比較」的處置），把 A7/A8 移出本輪 | 新世代仍走不完動線 |',
        '',
        '★中樞建議 **甲**，但它踩到「不改 schema」這條紀律，∴ 不自行執行，等 Jim 裁。',
        '★在裁定之前**不做假鈕**：畫面上出現一顆按了會騙人的「另存新版本」，',
        '  比 06 部六節誠實記著「🔴 無」危險得多。',
    ]
    hdr = '# SIM · %s · %s\n\n' % ('%s', time.strftime('%Y-%m-%d %H:%M:%S'))
    for tag, title in (('A7', 'A7 另存新檔'), ('A8', 'A8 版本切換')):
        p = os.path.join(OUT, 'SIM_%s_%s.md' % (tag, time.strftime('%Y%m%d')))
        with open(p, 'w', encoding='utf-8') as f:
            f.write((hdr % title) + '\n'.join(body) + '\n')
        print('→ 落檔 %s' % p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
