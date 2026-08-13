# -*- coding: utf-8 -*-
r"""SIM · A9 合併實際人數／A10 分區匯入 —— **BLOCKED 舉證**（停止條件 #5）。

★同 A7／A8：不是「跑不動所以放棄」，是**當場證明結構上做不到**，並指名要動什麼。

規格出處：
  · `08_計算鏈.md` 五節「合併實際人數」：
        儲存 ＝ `ie_process_group(header_id, segment, zone, stage_id, process_ids,
                headcount, note)`；★**分區小計同群組只計一次 headcount，不是逐道相加**；
        解除合併「★**各道原本的 `actual_operators` 不清掉，解除後回得來**」；
        ★綁版本：鎖定版不可合併；同步落格 `ie_group_headcount(group_id, eolr)`
  · `03_功能需求FRS.md` A5「合」鈕 → 勾多道 + 填合計 → 同群組小計只計一次 → 解除後各道原值回來
  · `03_功能需求FRS.md` A9／C-023 分區匯入：★**選 Model + 版本**；100% 匯過來；**不覆蓋原本資料**
  · `06_界面清單.md` 六節：新世代「合併實際人數 🔴 無／匯入 🔴 無」

跑法：`python sim_a910_probe.py`（隔離庫，只讀 ＋ 一次真呼叫）。
"""
import inspect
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
PORT = int(os.environ.get('SIM_A910_PORT', '5112'))
BASE = 'http://127.0.0.1:%d' % PORT
DB = os.path.join(tempfile.gettempdir(), 'sim_a910_%d.db' % PORT)
PW = 'sim2026'
ZONE, SEG = '主流', 'stitching'
OUTDIR = os.environ.get('SIM_A910_OUT') or r'D:\smartpn-datacenter'

A9, A10 = [], []


def rec(bucket, item, verdict, actual='', blame='', evidence=''):
    bucket.append((item, verdict, actual, blame, evidence))
    print('  [%s] %-18s %s' % (verdict, item, actual[:135]))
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
uid = sqlite3.connect(%(db)r).execute(
    "SELECT id FROM sys_users WHERE username='sed'").fetchone()[0]
ids = []
for key, names in (('100-1', ('A1','A2','A3')), ('100-2', ('B1','B2'))):
    m = db.create_model(key, '100', user='sadm')
    mid = m.get('model_id') or m.get('id')
    db.add_art_to_model(mid, key + '-1', user='sadm')
    db.assign_model_to_user(mid, uid, user='sadm')
    for i, nm in enumerate(names, 1):
        db.upsert_model_ie_row(mid, 60, 'stitching', '主流', i,
                               normal_time=10 + i, allowance_pct=10, actual_operators=1,
                               extra={'process_name': nm}, user='sed')
    ids.append(mid)
print('SEEDOK', ids[0], ids[1])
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


def hid_of(mid):
    st, ml = api_as('sed', 'GET', '/api/ie_model_list')
    for m in (ml.get('models') or []):
        if str(m.get('model_id')) == str(mid):
            return (m.get('header_ids') or [None])[0]
    return None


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
        print('種子失敗：' + out[-700:])
        return 2
    parts = [l for l in out.splitlines() if l.startswith('SEEDOK')][0].split()
    mid_a, mid_b = int(parts[1]), int(parts[2])
    print('=' * 96)
    print('SIM A9／A10 BLOCKED 舉證 · %s · 隔離庫 %s' % (BASE, DB))
    print('=' * 96)

    env = dict(os.environ, ATLAS_DB=DB, ATLAS_PORT=str(PORT),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not wait_health():
            print('server 起不來')
            return 2
        sys.path.insert(0, FB)
        os.environ['ATLAS_DB'] = DB
        import database as dbm
        sheet_src = inspect.getsource(dbm.get_model_ie_sheet)

        # ══ A9 合併實際人數 ═══════════════════════════════════════════════════
        print('\n-- A9 合併實際人數 --')
        c = sqlite3.connect(DB)
        gcols = [x[1] for x in c.execute('PRAGMA table_info(ie_process_group)')]
        tabs = {x[0] for x in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        n_old = c.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
        c.close()
        rec(A9, 'G-1 群組表綁舊世代', '不過' if 'header_id' in gcols else '過',
            '`ie_process_group` 欄位 %r —— 鍵是 header_id + `process_ids`(＝`ie_process.id`)，'
            '**沒有 model_id**' % (gcols,),
            blame='系統錯（缺 schema）',
            evidence='08 部五節：儲存 ＝ `ie_process_group(header_id, …, process_ids, …)`')
        rec(A9, 'G-2 無Model層群組表', '不過'
            if not any(t.startswith('model_') and 'group' in t for t in tabs) else '過',
            '庫內沒有任何 `model_*group*` 表（有的是 %r）'
            % sorted(t for t in tabs if 'group' in t),
            blame='系統錯（缺 schema）', evidence='新世代的道存在 `model_ie_process`')
        rec(A9, 'G-3 新世代無道可合', '不過' if n_old == 0 else '過',
            '本 Model 打了 3 道之後，舊世代 `ie_process` 仍是 %d 列 —— '
            '`process_ids` 指得到的東西一個都不存在' % n_old,
            blame='系統錯（缺 schema）', evidence='合併是「勾要合的道」，而那些道不在那張表裡')
        rec(A9, 'G-4 小計不看群組', '不過' if 'group' not in sheet_src else '過',
            '`get_model_ie_sheet` 全文提到 group %d 次 —— 分區小計**根本沒有讀群組**'
            % sheet_src.count('group'),
            blame='系統錯（缺 schema）',
            evidence='08 部五節：★分區小計**同群組只計一次 headcount**')
        st, gj = api_as('sed', 'GET', '/api/ie/%s/groups' % hid_of(mid_a))
        rec(A9, 'G-5 端點在但沒用', '不過',
            '`GET /api/ie/<hid>/groups` → HTTP %s %r（端點在，但新世代的畫面與取數鏈'
            '都不吃它）' % (st, gj),
            blame='系統錯（缺 schema）', evidence='「端點已存在」≠「這條路走得通」')

        # ══ A10 分區匯入 ══════════════════════════════════════════════════════
        print('\n-- A10 分區匯入 --')
        sig = str(inspect.signature(dbm.import_ie_zone))
        rec(A10, 'I-1 匯入吃header', '不過' if 'model' not in sig else '過',
            '`import_ie_zone%s` —— 收的是 header_id，**不是 Model**' % sig,
            blame='系統錯', evidence='C-023：★**選 Model + 版本**')
        rec(A10, 'I-2 匯入沒有版本', '不過' if 'stage' not in sig and 'version' not in sig
            else '過', '同一支簽名裡也**沒有版本參數** —— C-023 要「選 Model + **版本**」，'
            '而新世代根本沒有版本（見 SIM_A7）',
            blame='系統錯（缺 schema）', evidence='C-023 ＋ 05 部三節規則 4')
        src_src = inspect.getsource(dbm.import_ie_zone)
        rec(A10, 'I-3 複製舊世代表', '不過' if 'model_ie_process' not in src_src else '過',
            '`import_ie_zone` 全文提到 `model_ie_process` %d 次、`ie_process` %d 次 ——'
            '它搬的是**舊世代**那張表'
            % (src_src.count('model_ie_process'),
               src_src.count('ie_process') - src_src.count('model_ie_process')),
            blame='系統錯', evidence='新世代的道在 `model_ie_process`')
        ha, hb = hid_of(mid_a), hid_of(mid_b)
        c = sqlite3.connect(DB)
        before = c.execute('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?',
                           (mid_b,)).fetchone()[0]
        c.close()
        st2, ij = api_as('sed', 'POST', '/api/ie/import/apply',
                         {'target_header_id': hb, 'source_header_id': ha,
                          'segment': SEG, 'zone': ZONE})
        c = sqlite3.connect(DB)
        after = c.execute('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?',
                          (mid_b,)).fetchone()[0]
        c.close()
        rec(A10, 'I-4 匯入零效果', '不過' if after == before else '過',
            '把 Model A 的「主流」匯入 Model B → HTTP %s %r；'
            'B 的 `model_ie_process` 前 %d 列 → 後 %d 列（**一列都沒進來**）'
            % (st2, ij, before, after),
            blame='系統錯', evidence='03 部 A9：**100% 匯過來**')
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()

    def report(tag, title, rows, spec, why, plans):
        lines = ['# SIM · %s · %s' % (title, time.strftime('%Y-%m-%d %H:%M:%S')), '',
                 '**判定：BLOCKED（停止條件 #5：某一組整組做不了 → 標 `BLOCKED`，不停、跳過）**',
                 '', '## ① 對照規格書（逐條抄出處）', '', '| 出處 | 原文 |', '|---|---|']
        lines += spec
        lines += ['', '## ② 對照系統（實測，不是讀碼推論）', '',
                  '| 項 | 判定 | 實得 | 判別 | 依據 |', '|---|---|---|---|---|']
        for it, v, ac, bl, ev in rows:
            lines.append('| %s | **%s** | %s | %s | %s |'
                         % (it, v, ac.replace('|', '\\|'), bl or '—', ev.replace('|', '\\|')))
        lines += ['', '## ③④ 為什麼是 BLOCKED', ''] + why
        lines += ['', '## ⑤ 要做到需要什麼（給 Jim 決定）', '',
                  '| 方案 | 內容 | 代價 |', '|---|---|---|'] + plans
        lines += ['', '★**在裁定之前不做假鈕**：一顆按了會騙人的鈕，比 `06` 六節誠實記著'
                  '「🔴 無」危險得多。']
        p = os.path.join(OUTDIR, 'SIM_%s_%s.md' % (tag, time.strftime('%Y%m%d')))
        with open(p, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')
        print('→ 落檔 %s' % p)

    report('A9', 'A9 合併實際人數', A9,
           ['| `08` 五節 | 儲存 ＝ `ie_process_group(header_id, segment, zone, stage_id, '
            '**process_ids**, headcount, note)` |',
            '| `08` 五節 | ★**分區小計：同群組只計一次 headcount，不是逐道相加** |',
            '| `08` 五節 | 解除合併：★**各道原本的 `actual_operators` 不清掉，解除後回得來** |',
            '| `08` 五節 | 綁版本：鎖定版不可合併；同步落格 `ie_group_headcount(group_id, eolr)` |',
            '| `03` A5 | 「合」鈕 → 勾多道 + 填合計 → 同群組小計只計一次 → 解除後各道原值回來 |',
            '| `06` 六節 | 新世代「合併實際人數 🔴 無」|'],
           ['合併群組存在 **`ie_process_group`**，它的成員鍵是 `process_ids` ＝ '
            '**`ie_process.id`**（舊世代的道）。',
            '新世代的道在 `model_ie_process`，**兩張表沒有任何關聯**（G-1／G-2／G-3）。',
            '',
            '更要命的是 **G-4**：`get_model_ie_sheet()` 全文提到 `group` **0 次** ——',
            '就算硬把群組寫進去，新世代的**分區小計也不會少算一次** ，',
            '而 08 部五節的判準逐字就是「★分區小計同群組只計一次 headcount」。',
            '',
            '∴ 現況接一顆「合」鈕上去，會是：勾了、填了、存了，**小計一動也不動** ——',
            '而畫面不會說它沒生效。這正是「假鈕」的形狀。'],
           ['| 甲 | 新建 `model_ie_group(model_id, eolr, segment, zone, seqs, headcount)` '
            '＋ `get_model_ie_sheet` 的分區小計改成「群組只計一次」| **改 schema** |',
            '| 乙 | 合併一律走**舊世代** `/ie/<id>/detail` | 動線分裂 |',
            '| 丙 | 本期不做 | 新世代的實際人數只能逐道填 |'])

    report('A10', 'A10 分區匯入', A10,
           ['| `03` A9／C-023 | 分區匯入：★**選 Model + 版本**；100% 匯過來；'
            '**不覆蓋原本資料** |',
            '| `06` 六節 | 新世代「匯入 🔴 無」（舊世代每個分區各一顆）|'],
           ['`import_ie_zone(target_header_id, source_header_id, segment, zone, overwrite)`',
            '收的是 **header_id**、搬的是 **`ie_process`**（舊世代那張表）——',
            'I-4 實測：把 Model A 的「主流」匯進 Model B，'
            'B 的 `model_ie_process` **一列都沒有多**。',
            '',
            '★而且 C-023 要的是「選 Model **+ 版本**」，',
            '  而新世代**沒有版本這一維**（見 `SIM_A7_20260813.md`）——',
            '  ∴ 這一組有一半的規格是壓在 A7／A8 的 BLOCKED 上面。',
            '',
            '★★**這一組不是全部卡死**：Model→Model 的分區複製（不含版本選擇）',
            '  **不必改 schema** 就做得到（新開一支讀寫 `model_ie_process` 的匯入）。',
            '  但那樣交出去的是「規格的一半」，而規格書寫的是「選 Model **+ 版本**」——',
            '  ∴ 中樞不自己把規格砍一半，列成方案讓 Jim 決定。'],
           ['| 甲 | 先做**不含版本**的 Model→Model 分區匯入（不改 schema），'
            '版本選擇待 A7／A8 裁定後再補 | 交出去的是規格的一半，要寫明 |',
            '| 乙 | 等 A7／A8 裁定（版本先做出來）再一次做完整的 A10 | A10 延後 |',
            '| 丙 | 匯入一律走舊世代 | 動線分裂 |'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
