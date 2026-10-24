# -*- coding: utf-8 -*-
"""更新流程加固預演(規格 20261009 更新流程驗收與逾時 + 5140 事故 2026-10-09 11:10 的修法)。
  在【臨時樹】(複製目前程式、臨時庫、臨時埠)跑真的 update_key.apply → first_boot,不碰 5140、不碰 129、不碰正式庫。
  更新來源用共享上的演練子資料夾(程式規定來源必須是 UNC),結束刪掉。
  H1  成功路徑:結果檔 ok、有 pid 與步驟與每步耗時、健康頁批次=新批次、筆數核對、標記已清
  H2  獨立行程:更新行程的父行程不是服務、不在服務的行程樹裡
  H3  更新中途把【服務整棵樹】殺掉(= 舊事故的 /T)→ 更新行程仍活著、仍完成、服務由更新流程自己起回來(沒有看門狗)
  H4  更新行程被殺(= 停電/當機)→ 標記還在;下次服務啟動自動回滾:程式退回、庫還原、批次不變、結果檔 E-UPD-14、標記清掉
  H5  逾時:步驟逾時 → E-UPD-30,已回滾,服務回來;訊息有「已回滾,系統維持原版本」
  H6  running 但 pid 已不在 → status 立刻判失敗 E-UPD-97
  H7  升級庫失敗 → 回滾(庫還原)、服務回來
  H8  更新後資料筆數與更新前不同 → E-UPD-19,回滾,資料列還在(紅向:證明筆數核對真的會紅)
  H10 版本標示由程式自己算:手寫 update_state.json 寫 99 不影響健康頁;更新後 build = 程式檔指紋、batch_verified
  H11 取包雜湊不符(包內容.json 記載與實際不同)→ E-UPD-05、不執行、版本沒換、暫存保留
  H12 本機空間不足(tmp_reserve_mb 設到天價)→ 複製前就停 E-UPD-04「空間不足,需要 N MB」、版本沒換
  H13 暫存:成功後刪乾淨;失敗(H11/H12/H5)保留,結果檔 stage_kept 寫明位置
  用法:python tools\\drill_hardening.py            (--keep 保留臨時樹)"""
import os, sys, json, time, shutil, tempfile, sqlite3, subprocess, socket, urllib.request, http.cookiejar, glob, hashlib

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHARE = r'\\172.16.1.222\ME_Storage\ME Library\IE系統備份\_預演_可刪'
RES = []


def ck(fid, name, ok, got=''):
    RES.append((fid, name, bool(ok)))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:600]))
    sys.stdout.flush()


def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def listening(port):
    s = socket.socket(); s.settimeout(0.8)
    try:
        return s.connect_ex(('127.0.0.1', port)) == 0
    finally:
        s.close()


class Sess:
    def __init__(self, base):
        self.base = base
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(self, path, body=None, timeout=30):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, headers={'Content-Type': 'application/json'},
                                     method='POST' if body is not None else 'GET')
        try:
            with self.op.open(req, timeout=timeout) as r:
                t = r.read().decode('utf-8', 'replace')
                return r.status, (json.loads(t) if t[:1] in '{[' else t)
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode('utf-8', 'replace')
        except Exception as e:
            return None, str(e)


def health(port):
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/api/health' % port, timeout=10) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None


def wait_health(port, budget=90):
    t0 = time.time()
    while time.time() - t0 < budget:
        h = health(port)
        if h and h.get('ok'):
            return h
        time.sleep(1)
    return None


def cim(query_pid_fields):
    out = subprocess.run(['powershell', '-NoProfile', '-Command',
                          "Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId | ConvertTo-Json -Compress"],
                         capture_output=True, creationflags=0x08000000, timeout=60).stdout.decode('utf-8', 'replace')
    rows = json.loads(out)
    return {r['ProcessId']: r['ParentProcessId'] for r in rows}


def descendants(root):
    par = cim(None)
    got, todo = set(), [root]
    while todo:
        x = todo.pop()
        for pid, pp in par.items():
            if pp == x and pid not in got:
                got.add(pid); todo.append(pid)
    return got


def counts(dbp):
    c = sqlite3.connect(dbp, timeout=30)
    try:
        return {t: c.execute('select count(*) from "%s"' % t).fetchone()[0]
                for (t,) in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'").fetchall()
                if t not in ('activity_log', 'system_log', 'sessions', 'login_attempts')}
    finally:
        c.close()


def main():
    keep = '--keep' in sys.argv
    tmp = tempfile.mkdtemp(prefix='drillhard_')
    tree = os.path.join(tmp, 'tree'); be = os.path.join(tree, 'flask_backend'); data = os.path.join(be, 'data')
    os.makedirs(data)
    src_be = os.path.join(ROOT, 'flask_backend')
    for f in os.listdir(src_be):
        p = os.path.join(src_be, f)
        if os.path.isfile(p) and os.path.splitext(f)[1] in ('.py', '.json', '.sql', '.txt'):
            shutil.copy2(p, be)
    for f in os.listdir(ROOT):
        p = os.path.join(ROOT, f)
        if os.path.isfile(p) and os.path.splitext(f)[1] in ('.html', '.js', '.py') and not f.startswith(('_', 'test_', 'sim', 's14', 'uat')):
            shutil.copy2(p, tree)
    dbp = os.path.join(data, 'h.db'); port = free_port(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=dbp, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8',
               ATLAS_UPDATE_MODE='serve', ATLAS_BACKUP_SHARE=os.path.join(tmp, 'fake_share'))
    env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
    seed = ("import os,sys,sqlite3\nsys.path.insert(0,%r)\nimport database as db, migrate\ndb.init_db()\n"
            "c=sqlite3.connect(%r); migrate.apply_all(c, verbose=False); c.commit(); c.close()\n"
            "db.create_user('mgr','經理','manager','Mgr-Drill-2026x')\nprint('SEED_OK')\n") % (be, dbp)
    r = subprocess.run([sys.executable, '-c', seed], cwd=be, env=env, capture_output=True, timeout=300)
    seed_ok = b'SEED_OK' in r.stdout
    ck('H0', '臨時樹與臨時庫建好', seed_ok, (r.stdout + r.stderr)[-400:])
    if not seed_ok:
        return
    upd = os.path.join(SHARE, '更新來源_hard_%d' % os.getpid()); os.makedirs(upd, exist_ok=True)
    json.dump({'unc': upd}, open(os.path.join(be, 'update_source.json'), 'w', encoding='utf-8'))
    svc = {'p': None}
    logf = open(os.path.join(tmp, 'svc.log'), 'ab')

    def start_service():
        svc['p'] = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=be, env=env, stdout=logf, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, creationflags=0x08000000)
        return wait_health(port, 90)

    def login():
        s = Sess(base)
        st, j = s.call('/api/login', {'username': 'mgr', 'password': 'Mgr-Drill-2026x'})
        if st != 200:                       # 第一次登入要改密碼
            pass
        return s

    sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
    import version_info as vi

    def _sha(p):
        return hashlib.sha256(open(p, 'rb').read()).hexdigest()

    def make_pack(n, name, extra_files=None, migrate_src=None, bad_declared=False):
        d = os.path.join(upd, '第%d批_%s' % (n, name)); pg = os.path.join(d, 'program', 'flask_backend'); os.makedirs(pg, exist_ok=True)
        open(os.path.join(pg, '_drill_batch_%d.txt' % n), 'w').write('drill %d' % n)
        for k, v in (extra_files or {}).items():
            open(os.path.join(pg, k), 'w', encoding='utf-8').write(v)
        if migrate_src is not None:
            open(os.path.join(pg, 'migrate.py'), 'w', encoding='utf-8').write(migrate_src)
        # BUILD.json = 批次號 + 換版之後那棵樹的程式檔指紋(臨時樹現況 ∪ 本包檔),與打包工具同一套規則
        tree_pairs = {rel: _sha(p) for rel, p in vi._files(tree)}
        for dp, dn, fn in os.walk(os.path.join(d, 'program')):
            for f in fn:
                p = os.path.join(dp, f); tree_pairs[os.path.relpath(p, os.path.join(d, 'program')).replace('\\', '/')] = _sha(p)
        json.dump({'batch': n, 'fingerprint': vi.fingerprint_of(tree_pairs)}, open(os.path.join(pg, 'BUILD.json'), 'w'))
        decl = {}
        for dp, dn, fn in os.walk(os.path.join(d, 'program')):
            for f in fn:
                p = os.path.join(dp, f); decl[os.path.relpath(p, os.path.join(d, 'program')).replace('\\', '/')] = _sha(p)
        if bad_declared:
            decl['flask_backend/_drill_batch_%d.txt' % n] = '0' * 64
        json.dump({'batch': n, 'files': decl}, open(os.path.join(d, '包內容.json'), 'w'))
        open(os.path.join(d, '驗收範圍.md'), 'w', encoding='utf-8').write('# 演練\n\n## 範圍\n\n演練第 %d 批\n' % n)
        return d

    _sj0 = os.path.join(be, 'update_settings.json'); _c0 = json.load(open(_sj0, encoding='utf-8')); _c0['countdown_s'] = 4; _c0['est_minutes'] = 2
    json.dump(_c0, open(_sj0, 'w', encoding='utf-8'))
    orig_migrate = open(os.path.join(be, 'migrate.py'), encoding='utf-8').read()
    sleepy = orig_migrate + '\n\nif __name__ == "__main__":\n    import time as _t; _t.sleep(600)\n'
    slow = orig_migrate + ('\n\nif __name__ == "__main__":\n    import time as _t, os as _o\n    _t.sleep(14)\n'
                           '    open(_o.path.join(_o.path.dirname(_o.environ["ATLAS_DB"]), "_slow_done.txt"), "w").write("done")\n')
    broken = 'import sys\nsys.exit(7)\n'
    # 會刪資料的升級庫:讓「筆數核對」真的有東西可紅
    deleter = ("import sqlite3 as _s3, os as _os\n_c = _s3.connect(_os.environ['ATLAS_DB'])\n"
               "_c.execute(\"delete from sys_users where username='mgr'\")\n_c.commit(); _c.close()\n") + orig_migrate

    try:
        h0 = start_service()
        ck('H0b', '臨時服務起來', h0 is not None, h0)
        # 管理者先登入拿 session(第一次登入可能要求改密碼)
        mg = Sess(base)
        st, j = mg.call('/api/login', {'username': 'mgr', 'password': 'Mgr-Drill-2026x'})
        if isinstance(j, dict) and j.get('must_change_password'):
            mg.call('/api/me/password', {'old_password': 'Mgr-Drill-2026x', 'new_password': 'Mgr-Drill-2026y'})
            mg = Sess(base); mg.call('/api/login', {'username': 'mgr', 'password': 'Mgr-Drill-2026y'})
        pwd = 'Mgr-Drill-2026y' if (isinstance(j, dict) and j.get('must_change_password')) else 'Mgr-Drill-2026x'

        def relogin():
            s = Sess(base); s.call('/api/login', {'username': 'mgr', 'password': pwd}); return s

        def wait_done(s, since, budget=300):
            t0 = time.time(); last = None
            while time.time() - t0 < budget:
                time.sleep(2)
                try:
                    res = json.load(open(os.path.join(data, 'update_result.json'), encoding='utf-8'))
                except Exception:
                    continue
                last = res
                if not res.get('running') and float(res.get('ts', 0)) > since:
                    return res
            return last

        before = counts(dbp)
        h_pre = health(port)
        ck('H10a', '還沒有 BUILD.json 時:健康頁有 12 碼版本碼 build、batch_verified=False、batch 不是手寫檔的值', h_pre and len(h_pre.get('build') or '') == 12
           and h_pre.get('batch_verified') is False and h_pre.get('batch') is None, h_pre)
        # ── H1 + H2 ──
        make_pack(1, '成功')
        t_apply = time.time(); st, j = mg.call('/api/update/apply', {})
        ck('H1a', '按更新 → 已開始,spawn=wmi(獨立行程)', st == 200 and j.get('ok') and j.get('spawn') == 'wmi', (st, j))
        # 倒數期間:任何人(不必登入)問 /api/update/notice 看得到「N 分鐘/秒後更新」
        seen_cd = None; t0 = time.time()
        while time.time() - t0 < 12:
            try:
                with urllib.request.urlopen(base + '/api/update/notice', timeout=5) as r:
                    nj = json.loads(r.read().decode())
                if nj.get('mode') == 'countdown':
                    seen_cd = nj; break
            except Exception:
                pass
            time.sleep(0.5)
        ck('H1e', '更新前倒數:未登入問 /api/update/notice 得到 mode=countdown 與剩餘秒數(畫面據此顯示「請先存檔」)', seen_cd and seen_cd.get('seconds_left', 0) > 0, seen_cd)
        # 更新行程剛起來時抓它的父行程
        upid = None; t0 = time.time(); par_ok = None
        while time.time() - t0 < 60:
            try:
                rj = json.load(open(os.path.join(data, 'update_result.json'), encoding='utf-8'))
            except Exception:
                rj = {}
            if rj.get('running') and rj.get('pid'):
                upid = rj['pid']; break
            if not rj.get('running') and rj.get('ts', 0) > t_apply: break
            time.sleep(0.3)
        if upid:
            tree_pids = descendants(svc['p'].pid)
            ck('H2', '更新行程(pid %s)不在服務(pid %s)的行程樹裡' % (upid, svc['p'].pid), upid not in tree_pids, (upid, sorted(tree_pids)[:10]))
        else:
            ck('H2', '抓得到更新行程 pid', False, rj)
        res = wait_done(mg, t_apply - 5)
        h1 = wait_health(port, 60)
        print('   H1 結果:', {k: (res or {}).get(k) for k in ('ok', 'batch', 'code', 'reason', 'elapsed_s', 'durations', 'pid')})
        ck('H1b', '成功:ok、批次 1、結果檔有 pid、每步耗時、核對筆數步驟有跑', res and res.get('ok') and res.get('batch') == 1 and res.get('pid') and
           'verify' in (res.get('durations') or {}) and 'health' in (res.get('durations') or {}), res)
        ck('H1c', '健康頁批次 = 1、標記已清、新增的檔真的換進來了', h1 and h1.get('batch') == 1 and not os.path.exists(os.path.join(data, 'update_in_progress.json'))
           and os.path.exists(os.path.join(be, '_drill_batch_1.txt')), (h1, ))
        _c = counts(dbp); _ig = ('activity_log', 'system_log', 'sessions', 'login_attempts')
        ck('H1d', '資料筆數與更新前相同(%d 張表,略過 log 類)' % len(before), {k: v for k, v in _c.items() if k not in _ig} == {k: v for k, v in before.items() if k not in _ig}, {k: (before.get(k), v) for k, v in _c.items() if before.get(k) != v})
        stg = os.path.join(data, 'update_stage')
        ck('H13a', '成功後本機暫存被刪乾淨(update_stage 不存在)、結果檔 stage_kept 為空', not os.path.exists(stg) and not (res or {}).get('stage_kept'), (os.path.exists(stg), (res or {}).get('stage_kept')))
        ck('H10b', '更新後健康頁 build = 更新行程在樹上算的程式檔指紋,且 batch_verified', h1 and h1.get('build') == vi.compute(tree)['fingerprint'] and h1.get('batch_verified') is True, (h1, vi.compute(tree)))
        json.dump({'batch': 99, 'at': 'x'}, open(os.path.join(data, 'update_state.json'), 'w'))
        h99 = health(port)
        ck('H10c', '手寫 update_state.json 寫成第 99 批 → 健康頁仍是第 1 批(版本不讀手寫檔)', h99 and h99.get('batch') == 1, h99)
        json.dump({'batch': 1, 'at': 'x'}, open(os.path.join(data, 'update_state.json'), 'w'))
        mg = relogin()
        # ── H3:更新中途把服務整棵樹殺掉 ──
        make_pack(2, '殺服務樹')
        before = counts(dbp)
        t_apply = time.time(); st, j = mg.call('/api/update/apply', {})
        time.sleep(0.5)
        spid = svc['p'].pid
        subprocess.run(['taskkill', '/PID', str(spid), '/F', '/T'], capture_output=True, creationflags=0x08000000)     # 舊事故的那一刀
        res = wait_done(mg, t_apply - 5, 360)
        h = wait_health(port, 90)
        print('   H3 結果:', {k: (res or {}).get(k) for k in ('ok', 'batch', 'code', 'reason', 'elapsed_s', 'pid')})
        ck('H3', '更新中途服務整棵樹被 /T 殺掉 → 更新行程仍活著並完成(ok、批次 2),服務由更新流程自己起回來(沒有看門狗)',
           res and res.get('ok') and res.get('batch') == 2 and h and h.get('batch') == 2 and listening(port), (res, h))
        svc['p'] = None
        mg = relogin()
        # ── H5:逾時 ──
        sj = os.path.join(be, 'update_settings.json'); old_set = open(sj, encoding='utf-8').read()
        cfg = json.loads(old_set); cfg['steps_s']['migrate'] = 6
        open(sj, 'w', encoding='utf-8').write(json.dumps(cfg))
        make_pack(3, '逾時', migrate_src=slow)
        before = counts(dbp); batch_before = h.get('batch')
        t_apply = time.time(); st, j = mg.call('/api/update/apply', {})
        sb = None; t0 = time.time()
        while time.time() - t0 < 90:
            try:
                m = json.load(open(os.path.join(data, 'update_in_progress.json'), encoding='utf-8'))
                if m.get('phase') == 'migrate':
                    time.sleep(1)
                    try:
                        urllib.request.urlopen(base + '/', timeout=5)
                    except urllib.error.HTTPError as e:
                        sb = (e.code, e.read().decode('utf-8', 'replace'))
                    try:
                        urllib.request.urlopen(base + '/api/health', timeout=5)
                        hc = 200
                    except urllib.error.HTTPError as e:
                        hc = e.code
                    break
            except Exception:
                pass
            time.sleep(0.3)
        ck('H5b', '服務停掉的那段時間:連進來看到 503 的「系統更新中,約 2 分鐘」(三語頁,不是連線被拒);/api/health 回 503;頁面沒有路徑/行程編號/英文錯誤',
           sb and sb[0] == 503 and '系統更新中,約 2 分鐘' in sb[1] and 'Hệ thống đang cập nhật' in sb[1] and 'being updated' in sb[1]
           and 'Traceback' not in sb[1] and 'pid' not in sb[1].lower() and (':' + chr(92)) not in sb[1] and hc == 503, sb)
        res = wait_done(mg, t_apply - 5, 360)
        h = wait_health(port, 90)
        print('   H5 結果:', {k: (res or {}).get(k) for k in ('ok', 'batch', 'code', 'reason', 'elapsed_s', 'durations')})
        ck('H5', '升級庫跑 14 秒、時限 6 秒 → ★不被中途砍斷(它自己跑完、留下完成標記),在步驟邊界判 E-UPD-30、訊息含「已回滾,系統維持原版本」、服務回來、批次不變、筆數不變、程式檔退回(新增檔已刪)',
           res and res.get('ok') is False and res.get('code') == 'E-UPD-30' and os.path.exists(os.path.join(data, '_slow_done.txt')) and '已回滾,系統維持原版本' in (res.get('reason') or '') and h and h.get('batch') == batch_before
           and counts(dbp) == before and not os.path.exists(os.path.join(be, '_drill_batch_3.txt')), (res, h))
        open(sj, 'w', encoding='utf-8').write(old_set)
        shutil.rmtree(os.path.join(upd, '第3批_逾時'), ignore_errors=True)
        mg = relogin()
        # ── H7:升級庫失敗 ──
        make_pack(3, '升級庫壞', migrate_src=broken)
        t_apply = time.time(); st, j = mg.call('/api/update/apply', {})
        res = wait_done(mg, t_apply - 5, 360)
        h = wait_health(port, 90)
        ck('H7', '升級庫失敗 → E-UPD-12、已回滾、服務回來、批次不變、筆數不變',
           res and res.get('ok') is False and res.get('code') == 'E-UPD-12' and '已回滾' in (res.get('reason') or '') and h and h.get('batch') == batch_before and counts(dbp) == before, (res, h))
        shutil.rmtree(os.path.join(upd, '第3批_升級庫壞'), ignore_errors=True)
        mg = relogin()
        # ── H8:筆數核對(紅向)──
        make_pack(3, '會刪資料', migrate_src=deleter)
        t_apply = time.time(); st, j = mg.call('/api/update/apply', {})
        res = wait_done(mg, t_apply - 5, 360)
        h = wait_health(port, 90)
        print('   H8 結果:', {k: (res or {}).get(k) for k in ('ok', 'code', 'reason')})
        ck('H8', '升級庫刪了一筆使用者 → 筆數核對抓到 E-UPD-19、已回滾、被刪的列還原(筆數回到更新前)',
           res and res.get('ok') is False and res.get('code') == 'E-UPD-19' and h and h.get('batch') == batch_before and counts(dbp) == before, (res, counts(dbp) == before))
        shutil.rmtree(os.path.join(upd, '第3批_會刪資料'), ignore_errors=True)
        mg = relogin()
        # ── H9:現場鎖(規格條 16)── 【作廢 · 往來 045 第一項】field_lock 分支已拿掉(查不到條文),這一項沒有東西可測;
        #   原文留成註解不刪。取代它的驗收 = test_045_field_lock.py(RF-7 / RF-8 / RF-9)。
        # _cfg = json.loads(open(sj, encoding='utf-8').read()); _cfg['field_lock'] = True
        # open(sj, 'w', encoding='utf-8').write(json.dumps(_cfg))
        # make_pack(9, '鎖測試')
        # st, j = mg.call('/api/update/apply', {})
        # j = json.loads(j) if isinstance(j, str) and j[:1] == '{' else j
        # ck('H9', '現場鎖開著:manager 按更新 → 403、E-UPD-LOCK、沒有開始更新(結果檔不是 running)', st == 403 and j.get('code') == 'E-UPD-LOCK'
        #    and not (json.load(open(os.path.join(data, 'update_result.json'), encoding='utf-8')).get('running')), (st, j))
        # _cfg['field_lock'] = False
        # open(sj, 'w', encoding='utf-8').write(json.dumps(_cfg))
        # shutil.rmtree(os.path.join(upd, '第9批_鎖測試'), ignore_errors=True)
        # ── H11:雜湊不符 ──
        make_pack(3, '雜湊壞', bad_declared=True)
        before = counts(dbp); batch_before = health(port).get('batch')
        t_apply = time.time(); st, j = mg.call('/api/update/apply', {})
        res = wait_done(mg, t_apply - 5, 240)
        h = wait_health(port, 60)
        print('   H11 結果:', {k: (res or {}).get(k) for k in ('ok', 'code', 'reason', 'stage_kept')})
        ck('H11', '包內容.json 記載的雜湊與實際不同 → E-UPD-05、不執行(第3批的檔沒進樹)、版本沒換、服務照跑、暫存保留並寫明位置',
           res and res.get('ok') is False and res.get('code') == 'E-UPD-05' and h and h.get('batch') == batch_before
           and not os.path.exists(os.path.join(be, '_drill_batch_3.txt')) and (res.get('stage_kept') or '') == stg and os.path.isdir(stg) and counts(dbp) == before, (res, h))
        shutil.rmtree(os.path.join(upd, '第3批_雜湊壞'), ignore_errors=True)
        mg = relogin()
        # ── H12:空間不足 ──
        cfg2 = json.loads(open(sj, encoding='utf-8').read()); cfg2['tmp_reserve_mb'] = 99999999
        open(sj, 'w', encoding='utf-8').write(json.dumps(cfg2))
        make_pack(3, '空間不足')
        t_apply = time.time(); st, j = mg.call('/api/update/apply', {})
        res = wait_done(mg, t_apply - 5, 240)
        h = wait_health(port, 60)
        print('   H12 結果:', {k: (res or {}).get(k) for k in ('ok', 'code', 'reason', 'stage_kept')})
        ck('H12', '本機空間不足 → 複製前就停 E-UPD-04,訊息「空間不足,需要 N MB」、版本沒換、沒有複製任何檔到暫存',
           res and res.get('ok') is False and res.get('code') == 'E-UPD-04' and '空間不足,需要 ' in (res.get('reason') or '') and h and h.get('batch') == batch_before
           and not os.path.exists(os.path.join(be, '_drill_batch_3.txt')) and not os.path.exists(os.path.join(stg, 'program')), (res, h))
        cfg2['tmp_reserve_mb'] = 200
        open(sj, 'w', encoding='utf-8').write(json.dumps(cfg2))
        shutil.rmtree(os.path.join(upd, '第3批_空間不足'), ignore_errors=True)
        mg = relogin()
        # ── H6:running 但 pid 已不在 ──
        dead = subprocess.Popen([sys.executable, '-c', 'pass']); dead.wait()
        json.dump({'running': True, 'target': 9, 'from': batch_before, 'ts': time.time(), 'pid': dead.pid, 'step': 'swap', 'step_label': '換程式'},
                  open(os.path.join(data, 'update_result.json'), 'w', encoding='utf-8'))
        st, j = mg.call('/api/update/status')
        ck('H6', 'running 但更新行程已不在 → 立刻判失敗 E-UPD-97(不等逾時)', st == 200 and j.get('running') is False and (j.get('latest') or {}).get('code') == 'E-UPD-97', j)
        # ── H4:更新行程被殺(停電)→ 下次啟動自動回滾 ──
        make_pack(3, '卡住', migrate_src=sleepy)
        before = counts(dbp)
        t_apply = time.time(); st, j = mg.call('/api/update/apply', {})
        upid = None; t0 = time.time()
        while time.time() - t0 < 120:
            try:
                m = json.load(open(os.path.join(data, 'update_in_progress.json'), encoding='utf-8'))
                if m.get('phase') == 'migrate':
                    upid = m['pid']; break
            except Exception:
                pass
            time.sleep(0.5)
        ck('H4a', '更新進行到「升級資料庫」時,未完成標記存在(pid %s)' % upid, upid is not None)
        if upid:
            subprocess.run(['taskkill', '/PID', str(upid), '/F', '/T'], capture_output=True, creationflags=0x08000000)     # 停電
            subprocess.run(['taskkill', '/F', '/IM', 'python.exe', '/FI', 'WINDOWTITLE eq nothing'], capture_output=True, creationflags=0x08000000)
            time.sleep(2)
            ck('H4b', '更新行程死了以後:標記還在、服務是停的、新增的檔已經換進來(= 死在半路)', os.path.exists(os.path.join(data, 'update_in_progress.json'))
               and not listening(port) and os.path.exists(os.path.join(be, '_drill_batch_3.txt')))
            # 殺掉殘留的 sleepy migrate(它是更新行程的孫行程,/T 已殺;保險)
            h = start_service()           # = 開機 / 人手重啟:serve.py 一開始就會先收尾
            res = json.load(open(os.path.join(data, 'update_result.json'), encoding='utf-8'))
            print('   H4 結果:', {k: res.get(k) for k in ('ok', 'code', 'reason', 'recovered')})
            ck('H4c', '下次服務啟動 → 自動回滾:服務起來、批次不變、新增檔已刪、migrate.py 退回原版、標記清掉、結果檔 E-UPD-14',
               h and h.get('batch') == batch_before and not os.path.exists(os.path.join(be, '_drill_batch_3.txt'))
               and open(os.path.join(be, 'migrate.py'), encoding='utf-8').read() == orig_migrate and not os.path.exists(os.path.join(data, 'update_in_progress.json'))
               and res.get('code') == 'E-UPD-14' and res.get('recovered'), (h, res))
            ck('H4d', '回滾後資料筆數與更新前相同', counts(dbp) == before, counts(dbp))
    finally:
        try:
            if svc['p']:
                subprocess.run(['taskkill', '/PID', str(svc['p'].pid), '/F', '/T'], capture_output=True, creationflags=0x08000000)
        except Exception:
            pass
        # 殺掉還聽在臨時埠的任何東西
        try:
            out = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, creationflags=0x08000000).stdout.decode('utf-8', 'replace')
            import re
            for l in out.splitlines():
                m = re.search(r':%d\s+\S+\s+LISTENING\s+(\d+)' % port, l)
                if m:
                    subprocess.run(['taskkill', '/PID', m.group(1), '/F', '/T'], capture_output=True, creationflags=0x08000000)
        except Exception:
            pass
        shutil.rmtree(upd, ignore_errors=True)
        time.sleep(2)
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            print('臨時樹保留:', tmp)
    bad = [r for r in RES if not r[2]]
    print('=' * 60)
    print('加固預演:共 %d 條,通過 %d,沒過 %d' % (len(RES), len(RES) - len(bad), len(bad)))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
