# -*- coding: utf-8 -*-
"""test_b3_impfix_ds04.py — B3-8 IMP-FIX 驗證：DS-04 匯入「時好時壞」是否真的根治。

主檔 B3-8 要的四件事 + 決策①：
  a. 唯一暫存檔名（mkstemp/uuid）——固定檔名＝併發/重試互相蓋，就是「時好時壞」的根因
  b. 標頭容錯（strip / 全形 / 別名）
  c. read_only 載入 + 原子匯入（任一列有問題 → DB 一列都不動）
  d. 併發排隊（第二個請求明確回覆，不是撞檔失敗）
  e. 決策①：覆蓋 + **變更記錄表真的有寫入**（主檔第 12 項：「真的有寫嗎？」）

★真測不搜字串：真的起 server、真的用 HTTP 上傳 xlsx、真的同時發兩個請求、
  真的重複點 8 次、真的去 DB 裡把變更記錄撈出來看。
★全程隔離副本 + 合成資料，不碰真庫、不碰 129。

用法：python test_b3_impfix_ds04.py
"""
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))
BE = os.path.join(ROOT, 'flask_backend')
sys.path.insert(0, BE)

PORT = 5096
BASE_URL = f'http://127.0.0.1:{PORT}'
R = []


def rec(name, ok, detail=''):
    R.append((name, ok))
    print(f'  {"✅ PASS" if ok else "❌ FAIL"} — {name}' + (f'（{detail}）' if detail else ''), flush=True)


def head(t):
    print(f'\n### {t}', flush=True)


def make_xlsx(path, header, rows):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(header)
    for r in rows:
        ws.append(r)
    wb.save(path)
    return path


def post_file(url, path, cookie, field='file'):
    """真 multipart 上傳（不借測試框架，就是瀏覽器在做的事）。"""
    boundary = '----b3impfix'
    with open(path, 'rb') as f:
        payload = f.read()
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="{field}";'
            f' filename="{os.path.basename(path)}"\r\n'
            f'Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n'
            ).encode() + payload + f'\r\n--{boundary}--\r\n'.encode()
    req = urllib.request.Request(url, data=body, method='POST')
    req.add_header('Content-Type', f'multipart/form-data; boundary={boundary}')
    if cookie:
        req.add_header('Cookie', cookie)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')
    except Exception as e:
        return 0, str(e)


def login(user, pw):
    import json as _j
    data = _j.dumps({'username': user, 'password': pw}).encode()
    req = urllib.request.Request(f'{BASE_URL}/api/login', data=data, method='POST')
    req.add_header('Content-Type', 'application/json')
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            sc = r.headers.get('Set-Cookie', '')
            return sc.split(';')[0] if sc else '', r.status
    except urllib.error.HTTPError as e:
        return '', e.code


def wait_health(timeout=40):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(f'{BASE_URL}/api/health', timeout=3) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(1)
    return False


def kill_port(port):
    out = subprocess.run(['netstat', '-ano'], capture_output=True,
                         encoding='utf-8', errors='replace').stdout or ''
    for line in out.splitlines():
        p = line.split()
        if len(p) >= 5 and 'LISTENING' in line and p[1].endswith(':%d' % port):
            subprocess.run(['taskkill', '/PID', p[-1], '/F', '/T'],
                           capture_output=True, encoding='utf-8', errors='replace')


def main():
    tmp = tempfile.mkdtemp(prefix='b3imp_')
    db = os.path.join(tmp, 'atlas.db')

    print('=' * 70)
    print('B3-8 IMP-FIX：DS-04 匯入「時好時壞」根治驗證（真跑真斷言）')
    print('=' * 70)
    print(f'隔離工作區：{tmp}')

    # 建庫（走正式建庫路徑，含 schema.sql + MIGRATIONS）
    os.environ['ATLAS_DB'] = db
    import database as D
    D.DB_PATH = db
    D.init_db()

    # 建一個 manager 帳號（匯入端點限 manager）
    conn = sqlite3.connect(db)
    cols = [r[1] for r in conn.execute('PRAGMA table_info(sys_users)')]
    conn.close()
    made_user = False
    try:
        D.create_user('b3mgr', 'b3pw!', role='manager')
        made_user = True
    except Exception as e:
        try:
            import hashlib
            conn = sqlite3.connect(db)
            conn.execute('INSERT INTO sys_users (username, password_hash, role, created_at)'
                         ' VALUES (?,?,?,?)',
                         ('b3mgr', hashlib.sha256(b'b3pw!').hexdigest(), 'manager',
                          datetime.now().isoformat()))
            conn.commit()
            conn.close()
            made_user = True
        except Exception as e2:
            print(f'  （建 manager 帳號失敗：{e} / {e2}）')

    kill_port(PORT)
    env = dict(os.environ, ATLAS_DB=db, ATLAS_PORT=str(PORT), SKIP_SCHEMA_GUARD='1')
    srv = subprocess.Popen([sys.executable, os.path.join(BE, 'serve.py')], cwd=BE, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not wait_health():
        print('❌ 服務起不來，測試中止')
        return 2
    cookie, sc = login('b3mgr', 'b3pw!')
    print(f'manager 登入：HTTP {sc} cookie={"有" if cookie else "無"}')

    HDR = ['部門', 'LEAN', '鞋型名稱', 'ART', '訂單號', '數量', '交期', '外包鞋面']
    rows1 = [['A', 'L1', 'SIM SHOE', 'ART-1', 'PO-1', 100, '2026-08-01', 'N'],
             ['A', 'L1', 'SIM SHOE', 'ART-2', 'PO-2', 200, '2026-08-02', 'N']]
    f1 = make_xlsx(os.path.join(tmp, 'ds04_1.xlsx'), HDR, rows1)

    # ── a. 唯一暫存檔名 ────────────────────────────────────────────────────
    head('a. 唯一暫存檔名（併發/重試不撞檔）')
    st, body = post_file(f'{BASE_URL}/api/ds04/import', f1, cookie)
    rec('a-0 前提：manager 能成功匯入（對照組）', st == 200 and '"ok": true' in body.replace('":t', '": t').lower().replace('true', 'true'),
        f'HTTP {st} {body[:60]}')

    # ── d. 併發排隊：同時發 N 個請求 ─────────────────────────────────────
    head('d. 併發排隊（同時上傳，不撞檔失敗）')
    results = []
    lock = threading.Lock()

    def worker(i):
        fx = make_xlsx(os.path.join(tmp, f'ds04_c{i}.xlsx'), HDR, rows1)
        s, b = post_file(f'{BASE_URL}/api/ds04/import', fx, cookie)
        with lock:
            results.append((s, b))   # 存完整 body：截斷過的字串 json.loads 會失敗

    ths = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    codes = [s for s, _ in results]
    ok_n = sum(1 for s in codes if s == 200)
    queued_n = sum(1 for s in codes if s == 409)
    crashed = [(s, b) for s, b in results if s not in (200, 409)]
    rec('d-1 併發 6 個請求：全部得到明確回覆（無 500/無撞檔錯）', not crashed,
        f'狀態碼={codes}')
    rec('d-2 至少一個成功', ok_n >= 1, f'{ok_n} 成功 / {queued_n} 排隊(409)')
    # ★比對前一定要先 json.loads：Flask 預設把中文輸出成 \uXXXX 逸出，
    #   拿原始 body 去找「匯入進行中」永遠找不到 → 會誤判成產品壞掉（第一版就這樣假紅）。
    def jmsg(b):
        try:
            return json.dumps(json.loads(b), ensure_ascii=False)
        except Exception:
            return b
    rec('d-3 被擋的是「請稍候再試」而非崩潰',
        all('匯入進行中' in jmsg(b) or s == 200 for s, b in results),
        '409 回覆：' + next((jmsg(b)[:40] for s, b in results if s == 409), '無'))

    # ── b. 標頭容錯 ───────────────────────────────────────────────────────
    head('b. 標頭容錯（空白 / 全形 / 別名）')
    variants = {
        '前後空白': ['  部門 ', ' LEAN  ', '鞋型名稱', ' ART ', '訂單號 ', ' 數量', '交期', '外包鞋面'],
        '全形英數': ['部門', 'ＬＥＡＮ', '鞋型名稱', 'ＡＲＴ', '訂單號', '數量', '交期', '外包鞋面'],
        '大小寫': ['部門', 'lean', '鞋型名稱', 'art', '訂單號', '數量', '交期', '外包鞋面'],
    }
    for label, hv in variants.items():
        fv = make_xlsx(os.path.join(tmp, f'ds04_{label}.xlsx'), hv, rows1)
        s, b = post_file(f'{BASE_URL}/api/ds04/import', fv, cookie)
        rec(f'b-{label} 表頭仍認得出來', s == 200, f'HTTP {s} {b[:50]}')

    # ── c. 原子匯入：壞列 → DB 一列都不動 ────────────────────────────────
    head('c. 原子匯入（壞資料不壞庫）')
    conn = sqlite3.connect(db)
    before_n = conn.execute('SELECT COUNT(*) FROM ds04_orders').fetchone()[0]
    before_rows = conn.execute('SELECT dept,lean,art,order_no,qty FROM ds04_orders ORDER BY art').fetchall()
    conn.close()
    bad_rows = [['A', 'L1', 'SIM SHOE', 'ART-9', 'PO-9', 999, '2026-08-01', 'N'],
                ['A', 'L1', 'SIM SHOE', 'ART-X', 'PO-X', '不是數字', '2026-08-02', 'N']]
    fb = make_xlsx(os.path.join(tmp, 'ds04_bad.xlsx'), HDR, bad_rows)
    s, b = post_file(f'{BASE_URL}/api/ds04/import', fb, cookie)
    conn = sqlite3.connect(db)
    after_n = conn.execute('SELECT COUNT(*) FROM ds04_orders').fetchone()[0]
    after_rows = conn.execute('SELECT dept,lean,art,order_no,qty FROM ds04_orders ORDER BY art').fetchall()
    conn.close()
    msg = jmsg(b)
    rec('c-1 壞列被擋下且錯誤訊息含行號（看得出是哪一列壞）',
        s != 200 and '第 3 列' in msg and '數量' in msg, f'HTTP {s} {msg[:70]}')
    rec('c-2 原子性：DB 一列都沒動（不是刪光才發現壞）', before_rows == after_rows,
        f'{before_n} 列 → {after_n} 列，內容相同={before_rows == after_rows}')

    # ── e. 決策①：變更記錄表真的有寫入 ──────────────────────────────────
    head('e. 決策①：覆蓋 + 變更記錄表「真的有寫」（主檔第 12 項）')
    conn = sqlite3.connect(db)
    log_before = conn.execute('SELECT COUNT(*) FROM ds04_edit_log').fetchone()[0]
    conn.close()
    # 改量 + 新增 + 消失 三種變化各一
    rows2 = [['A', 'L1', 'SIM SHOE', 'ART-1', 'PO-1', 150, '2026-08-01', 'N'],   # 100 → 150 改量
             ['A', 'L1', 'SIM SHOE', 'ART-3', 'PO-3', 300, '2026-08-03', 'N']]  # 新增；ART-2 消失
    f2 = make_xlsx(os.path.join(tmp, 'ds04_2.xlsx'), HDR, rows2)
    s, b = post_file(f'{BASE_URL}/api/ds04/import', f2, cookie)
    conn = sqlite3.connect(db)
    logs = conn.execute('SELECT action, field_name, old_value, new_value, user_name'
                        ' FROM ds04_edit_log ORDER BY id').fetchall()
    log_after = len(logs)
    cur = conn.execute('SELECT art, qty FROM ds04_orders ORDER BY art').fetchall()
    conn.close()
    rec('e-1 覆蓋生效（新內容取代舊內容）', {a: q for a, q in cur} == {'ART-1': 150, 'ART-3': 300},
        f'{dict(cur)}')
    rec('e-2 變更記錄真的有寫進 ds04_edit_log（不是只有註解說會寫）', log_after > log_before,
        f'{log_before} → {log_after} 筆')
    acts = [l[0] for l in logs]
    rec('e-3 三種變化都記到：改量 / 新增 / 消失',
        'reimport' in acts and 'reimport_add' in acts and 'reimport_remove' in acts,
        f'actions={sorted(set(acts))}')
    changed = [l for l in logs if l[0] == 'reimport']
    rec('e-4 改量記錄有舊值→新值（查得出改了什麼）',
        any(str(l[2]) == '100' and str(l[3]) == '150' for l in changed),
        f'{[(l[2], l[3]) for l in changed][:3]}')
    rec('e-5 記錄有記下是誰做的', any((l[4] or '') for l in logs),
        f'user={[l[4] for l in logs][:2]}')

    # ── 重複點擊（「時好時壞」的實況重現）───────────────────────────────
    head('★ 重複點擊 8 次（「時好時壞」的實況）')
    seq = []
    for i in range(8):
        s, b = post_file(f'{BASE_URL}/api/ds04/import', f1, cookie)
        seq.append(s)
    rec('連點 8 次全部成功（不再時好時壞）', all(s == 200 for s in seq), f'狀態碼={seq}')

    try:
        srv.terminate()
    except Exception:
        pass
    kill_port(PORT)
    shutil.rmtree(tmp, ignore_errors=True)

    npass = sum(1 for _, ok in R if ok)
    print('\n' + '=' * 70)
    print(f'  B3-8 IMP-FIX：{npass} PASS / {len(R) - npass} FAIL / {len(R)} 項')
    print('=' * 70)
    return 0 if npass == len(R) else 1


if __name__ == '__main__':
    sys.exit(main())
