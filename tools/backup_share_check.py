# -*- coding: utf-8 -*-
"""備份(本機 + 共享)與還原演練的自檢。只讀正式庫(用 backup API 取快照),所有會寫的動作都在暫存複本/演練埠做,不碰 5140。

  B1 每天備份 = 本機一份 + 共享一份(兩份都 integrity=ok、列數指紋相同)
  B2 共享連不上:本機照備、寫一筆系統記錄、不中斷、不拋例外
  B3 保留規則:改日期的測試檔 → 超過 30 天的被刪、同一天只留最新、最新一份不被刪(先證明沒套規則前它們都在)
  B4 更新鍵更新前備份 = 本機一份 + 共享一份(first_boot.backup)
  B5 還原演練(演練埠):備份 → 還原成站 → 起站 → 健康頁 200 → 登入可用 → 資料指紋與備份當下相同
用法:python tools\\backup_share_check.py
"""
import hashlib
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
from datetime import datetime, timedelta

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.normpath(os.path.join(HERE, '..', 'flask_backend'))
SRC_DB = r'D:\smartpn-station\station.db'
sys.path.insert(0, BACKEND)
sys.path.insert(0, HERE)
RES = []


def ck(fid, name, ok, got=''):
    RES.append((fid, name, bool(ok), str(got)[:300]))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:300]))


def dump_sha(p):
    p, tmpf = _local(p)
    try:
        return _dump_sha(p)
    finally:
        if tmpf:
            os.remove(p)


def _dump_sha(p):
    c = sqlite3.connect('file:' + p.replace(chr(92), '/') + '?mode=ro', uri=True)
    h = hashlib.sha256()
    for l in c.iterdump():
        h.update(l.encode('utf-8'))
    c.close()
    return h.hexdigest()


def key_counts(p):
    p, tmpf = _local(p)
    try:
        return _key_counts(p)
    finally:
        if tmpf:
            os.remove(p)


def _key_counts(p):
    c = sqlite3.connect('file:' + p.replace(chr(92), '/') + '?mode=ro', uri=True)
    out = {}
    for t in ('model', 'model_ie_stage', 'model_ie_process', 'model_post_op', 'ob_header', 'ob_articles', 'model_ie_row_actual'):
        try:
            out[t] = c.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]
        except Exception:
            out[t] = None
    c.close()
    return out


def _local(p):
    """UNC 上的檔不能直接當 sqlite URI 開:先複製到暫存再開(只為了檢查)。"""
    if p.startswith(chr(92) * 2):
        t = os.path.join(tempfile.gettempdir(), 'bkchk_%d_%s' % (os.getpid(), os.path.basename(p)))
        shutil.copy2(p, t)
        return t, True
    return p, False


def integrity(p):
    p, tmpf = _local(p)
    try:
        return _integrity(p)
    finally:
        if tmpf:
            os.remove(p)


def _integrity(p):
    c = sqlite3.connect('file:' + p.replace(chr(92), '/') + '?mode=ro', uri=True)
    r = c.execute('PRAGMA integrity_check').fetchone()[0]
    c.close()
    return r


def snapshot_of_station(dst):
    """把正式庫以 backup API(唯讀來源)拍成一個複本,給需要『庫』的測試用;不寫正式庫。"""
    s = sqlite3.connect('file:' + SRC_DB.replace(chr(92), '/') + '?mode=ro', uri=True)
    d = sqlite3.connect(dst)
    s.backup(d)
    d.close()
    s.close()


def fresh_import(db_path, share_override=None, local_dir=None):
    """在子行程裡跑 db_backup.backup(),避免模組級常數(DB 路徑)互相污染。回 JSON 結果。"""
    env = dict(os.environ, ATLAS_DB=db_path, PYTHONIOENCODING='utf-8')
    if share_override is not None:
        env['ATLAS_BACKUP_SHARE'] = share_override
    code = ("import sys,json;sys.path.insert(0,%r);import db_backup as b;"
            "r=b.backup(dst_dir=%r,offsite=%r);print('@@'+json.dumps(r,ensure_ascii=False,default=str))" % (BACKEND, local_dir, ''))
    p = subprocess.run([sys.executable, '-c', code], capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=300)
    line = [l for l in p.stdout.splitlines() if l.startswith('@@')]
    return p.returncode, (json.loads(line[0][2:]) if line else None), (p.stdout + p.stderr)[-800:]


def main():
    import share_backup as sb
    conf = sb.conf()
    base = conf['unc']
    ck('B0', '共享備份路徑讀得到且是 UNC(不倚賴磁碟代號)', base.startswith('\\\\') and os.path.isdir(os.path.dirname(base)), base)
    tmp = tempfile.mkdtemp(prefix='bkcheck_')
    test_share = os.path.join(base, '_自驗暫存_可刪')            # 測試用子目錄,跑完刪
    try:
        # ── B1 本機 + 共享 ──
        src1 = os.path.join(tmp, 'src1.db')           # 以正式庫的快照當來源(備份流程會在來源庫寫一筆日誌,不能直接對 5140 跑)
        snapshot_of_station(src1)
        pre = dump_sha(src1)
        local_dir = os.path.join(tmp, 'local')
        rc, r, tail = fresh_import(src1, share_override=test_share, local_dir=local_dir)
        ok1 = rc == 0 and r and r.get('ok')
        shared = os.path.join(test_share, conf['daily'], os.path.basename(r['path'])) if ok1 else ''
        ck('B1a', '每天備份:本機那份產生且 integrity=ok', ok1 and os.path.isfile(r['path']) and integrity(r['path']) == 'ok', tail if not ok1 else r['path'])
        ck('B1b', '每天備份:共享那份產生、integrity=ok、與本機那份逐位元同指紋', ok1 and os.path.isfile(shared) and integrity(shared) == 'ok' and dump_sha(shared) == dump_sha(r['path']), (r or {}).get('share'))
        ck('B1c', '備份指紋 = 備份當下來源庫(正式庫的快照)的指紋', ok1 and dump_sha(r['path']) == pre, (dump_sha(r['path'])[:10], pre[:10]))
        local_backup = r['path'] if ok1 else None

        # ── B2 共享連不上 ──
        copy_db = os.path.join(tmp, 'copy.db')
        snapshot_of_station(copy_db)
        n0 = sqlite3.connect(copy_db).execute('SELECT COUNT(*) FROM system_log').fetchone()[0]
        rc, r2, tail = fresh_import(copy_db, share_override='\\\\172.16.1.222\\沒有這個分享_自驗\\x', local_dir=os.path.join(tmp, 'local2'))
        n1 = sqlite3.connect(copy_db).execute('SELECT COUNT(*) FROM system_log').fetchone()[0]
        last = sqlite3.connect(copy_db).execute("SELECT level,source,message FROM system_log ORDER BY id DESC LIMIT 1").fetchone()
        ck('B2a', '共享連不上:備份不中斷(rc=0、本機那份在)', rc == 0 and r2 and os.path.isfile(r2['path']), tail)
        ck('B2b', '共享連不上:寫了一筆系統記錄', n1 == n0 + 1 and last and last[1] == 'share_backup', (n0, n1, last))
        ck('B2c', '共享連不上:結果裡明講共享那份失敗,而不是假裝成功', r2 and '失敗' in r2.get('share', ''), (r2 or {}).get('share'))

        # ── B2d 共享恢復連線後補傳(真的把路徑改成連不到 → 備份 → 再改回連得到 → 備份,看漏掉的有沒有補上) ──
        local3 = os.path.join(tmp, 'local3')
        rcA, rA, tA = fresh_import(copy_db, share_override='\\\\172.16.1.222\\沒有這個分享_自驗\\x', local_dir=local3)
        import time as _t
        _t.sleep(1.2)       # 檔名帶秒,錯開
        rcB, rB, tB = fresh_import(copy_db, share_override=test_share, local_dir=local3)
        shared_dir = os.path.join(test_share, conf['daily'])
        have = set(os.listdir(shared_dir)) if os.path.isdir(shared_dir) else set()
        nameA, nameB = os.path.basename(rA['path']), os.path.basename(rB['path'])
        ck('B2d', '共享斷線時漏掉的那份(%s),恢復連線後的下一次備份把它補傳上去(共享現在有 %s 與 %s)' % (nameA, nameA, nameB),
           nameA in have and nameB in have and '補傳' in rB.get('share', ''), (sorted(have), rB.get('share')))
        ck('B2e', '補傳的那份與本機那份逐位元相同', sb.file_sha(os.path.join(shared_dir, nameA)) == sb.file_sha(rA['path']), '')
        # ── B3d 本機也是 30 天、每天一份(走真的備份流程,不是只測函式) ──
        local4 = os.path.join(tmp, 'local4')
        os.makedirs(local4)
        nowx = datetime.now()
        seeds = {}
        for days, keep in ((45, False), (31, False), (29, True), (10, True)):
            tt = nowx - timedelta(days=days)
            nm = 'atlas_%s_%s.db' % (tt.strftime('%Y%m%d'), '030000')
            shutil.copy2(rA['path'], os.path.join(local4, nm))
            ts_ = tt.timestamp()
            os.utime(os.path.join(local4, nm), (ts_, ts_))
            seeds[nm] = keep
        tt = nowx - timedelta(days=5)
        shutil.copy2(rA['path'], os.path.join(local4, 'atlas_%s_080000.db' % tt.strftime('%Y%m%d')))
        shutil.copy2(rA['path'], os.path.join(local4, 'atlas_%s_200000.db' % tt.strftime('%Y%m%d')))
        seeds['atlas_%s_080000.db' % tt.strftime('%Y%m%d')] = False
        seeds['atlas_%s_200000.db' % tt.strftime('%Y%m%d')] = True
        before4 = set(os.listdir(local4))
        rc4, r4, t4 = fresh_import(copy_db, share_override=test_share, local_dir=local4)
        after4 = set(os.listdir(local4))
        want4 = {n for n, k in seeds.items() if k} | {os.path.basename(r4['path'])}
        ck('B3d', '本機保留規則走真的備份流程:備份前測試檔全在;備份後超過 30 天的(45/31)與同日舊份被刪,29/10/5 天前的與今天這份留', before4 == set(seeds) and after4 == want4, {'多留': sorted(after4 - want4), '被誤刪': sorted(want4 - after4)})
        # ── B3 保留規則(改日期的測試檔) ──
        d = os.path.join(test_share, '保留規則驗證')
        os.makedirs(d, exist_ok=True)
        now = datetime.now()
        spec = {}   # 檔名 → (幾天前, 應該留嗎)
        for days, tag, keep in ((45, 'a', False), (31, 'b', False), (30.5, 'c', False), (29, 'd', True), (10, 'e', True)):
            t = now - timedelta(days=days)
            nm = 'atlas_%s_%s.db' % (t.strftime('%Y%m%d'), t.strftime('%H%M%S'))
            spec[nm] = (days, keep)
        t = now - timedelta(days=5)
        spec['atlas_%s_080000.db' % t.strftime('%Y%m%d')] = (5, False)   # 同一天的舊一份 → 刪
        spec['atlas_%s_200000.db' % t.strftime('%Y%m%d')] = (5, True)    # 同一天最新 → 留
        for hhmmss in ('000001', '000002', '235958'):                                          # 今天的全留(同日不去重)
            spec['atlas_%s_%s.db' % (now.strftime('%Y%m%d'), hhmmss)] = (0, True)
        for nm, (days, _k) in spec.items():
            p = os.path.join(d, nm)
            shutil.copy2(local_backup, p)
            ts = (now - timedelta(days=days)).timestamp()
            os.utime(p, (ts, ts))
        before = set(os.listdir(d))
        ck('B3a', '套規則前:測試檔全都在(證明下面被刪的是規則刪的)', before == set(spec), (len(before), len(spec)))
        removed = sb.prune(d, 30)
        after = set(os.listdir(d))
        want_keep = {n for n, (_d, k) in spec.items() if k}
        ck('B3b', '保留規則:超過 30 天(45/31/30.5 天前)與同日舊份被刪,29/10/5/0 天前的留', after == want_keep, {'刪': sorted(set(spec) - after), '多留': sorted(after - want_keep)})
        # 只改 mtime、檔名沒日期 → 也要照 mtime 算
        p = os.path.join(d, 'noname.db')
        shutil.copy2(local_backup, p)
        ts = (now - timedelta(days=60)).timestamp()
        os.utime(p, (ts, ts))
        sb.prune(d, 30)
        ck('B3c', '檔名沒有日期時改看修改時間:60 天前的被刪', not os.path.exists(p), '')

        # ── B4 更新鍵更新前備份 ──
        import importlib
        os.environ['ATLAS_BACKUP_SHARE'] = test_share
        fb = importlib.import_module('first_boot')
        dest, live_sha, back_sha = fb.backup(copy_db, os.path.join(tmp, 'fb_out'), 'selfcheck')
        upd = os.path.join(test_share, conf['update'])
        got = [f for f in os.listdir(upd)] if os.path.isdir(upd) else []
        ck('B4a', '更新前備份:本機一份', os.path.isfile(dest) and integrity(dest) == 'ok', dest)
        ck('B4b', '更新前備份:共享也有一份(更新前_selfcheck_…db),指紋與本機相同', len(got) == 1 and dump_sha(os.path.join(upd, got[0])) == dump_sha(dest), got)
        del os.environ['ATLAS_BACKUP_SHARE']

        # ── B5 還原演練(演練埠,不碰 5140) ──
        import db_backup
        drill = os.path.join(tmp, 'drill')
        os.makedirs(drill)
        target = os.path.join(drill, 'station.db')
        # 沒有現成的站 → 先放一個空殼當被還原的目標(模擬『壞掉的站』):內容故意不同
        sqlite3.connect(target).execute('CREATE TABLE junk(x)').connection.commit()
        t0 = time.time()
        # 從【共享那份】還原(最能代表『本機整台壞了』的情境)
        src_for_restore = shared
        want = key_counts(src_for_restore)
        want_sha = dump_sha(src_for_restore)
        env_db = os.environ.get('ATLAS_DB')
        res = db_backup.restore(src_for_restore, target=target, backup_dir=os.path.join(drill, 'rescue'))
        got_sha = dump_sha(target)
        ck('B5a', '還原:把備份還原成站的庫檔,integrity=ok', integrity(target) == 'ok', integrity(target))
        ck('B5b', '還原:資料指紋(整庫邏輯雜湊)= 備份檔 = 備份當下的正式庫', got_sha == want_sha == pre, (got_sha[:12], want_sha[:12], pre[:12]))
        ck('B5c', '還原:關鍵表列數與備份相同', key_counts(target) == want, (key_counts(target), want))
        import rehearsal
        port = rehearsal._free_port()
        env = dict(os.environ, PYTHONIOENCODING='utf-8')
        proc = subprocess.Popen([sys.executable, '-c', rehearsal._SERVE % dict(backend=BACKEND, db=target, port=port, extra='')],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
        base_url = 'http://127.0.0.1:%d' % port
        try:
            up = False
            for _ in range(60):
                try:
                    urllib.request.urlopen(base_url + '/login', timeout=2)
                    up = True
                    break
                except Exception:
                    time.sleep(0.5)
            ck('B5d', '起站:演練埠 %d 起來了(登入頁 200)' % port, up, '')
            code = 0
            try:
                code = urllib.request.urlopen(base_url + '/api/health', timeout=5).status
            except Exception as e:
                code = str(e)
            ck('B5e', '健康頁 200', code == 200, code)
            # 登入 + 讀列表:證明站真的可用,且看到的資料量等於備份
            import http.cookiejar
            cj = http.cookiejar.CookieJar()
            op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
            req = urllib.request.Request(base_url + '/api/login', data=json.dumps({'username': 'editor', 'password': 'sim2026'}).encode(), headers={'Content-Type': 'application/json'})
            lg = op.open(req, timeout=10).status
            lst = json.loads(op.open(base_url + '/api/ie_model_list', timeout=20).read().decode('utf-8')) if True else {}
            n_models = len((lst.get('models') or []))
            ck('B5f', '還原後的站可用:editor 登入成功、IE 總表讀得到 Model 數 = 備份裡的 model 數', lg == 200 and n_models == want['model'], (lg, n_models, want['model']))
        finally:
            proc.kill()
            proc.wait(timeout=10)
        ck('B5g', '演練用完:站已關(埠不再回應)', not _alive(port), port)
        print('   還原演練耗時 %.1f 秒' % (time.time() - t0))
        _ = res, env_db
    finally:
        shutil.rmtree(test_share, ignore_errors=True)
        for _ in range(20):
            try:
                shutil.rmtree(tmp)
                break
            except OSError:
                time.sleep(0.5)
        ck('B9', '自驗暫存都清掉了(共享的測試子目錄與暫存資料夾不在)', not os.path.exists(test_share) and not os.path.exists(tmp), '')
    bad = [r for r in RES if not r[2]]
    print('=' * 60)
    print('備份/還原自檢:共 %d 條,通過 %d,沒過 %d' % (len(RES), len(RES) - len(bad), len(bad)))
    sys.exit(1 if bad else 0)


def _alive(port):
    s = socket.socket()
    s.settimeout(0.5)
    r = s.connect_ex(('127.0.0.1', port))
    s.close()
    return r == 0


if __name__ == '__main__':
    main()
