# -*- coding: utf-8 -*-
"""更新包預演:在這台「假裝 129」把【真的更新包】從頭跑一遍(★不是鏡像驗收;沒有 SYSTEM / 排程 / 重開機)。
  先用安裝包(第 11 批)裝一套假 129(演練用的臨時資料夾與埠,5140 與真共享都不碰),
  再把真的第 12 批放進「更新來源」,用 manager 帳號按真的更新鍵 API,逐環節驗:
    ① 備份(整庫備份、整庫還原驗證、integrity) ② 換版(每個檔 sha256 與包內相同) ③ 重啟(健康頁回來、啟動時間變了、批次=12) ④ 健檢(結果檔 ok、資料筆數沒少)
    ⑤ 失敗自動回滾(壞包 → 退回:檔案與原版逐檔相同、服務回來、批次不變、錯誤編號) ⑥ 取包中途失敗 → 整個更新中止、一個檔都沒換、服務沒被停過
    ⑦ 共享連不到 → status 反灰條件成立(reachable=False)
  用法:python tools\\drill_update.py --update-pack <第12批資料夾> [--pack-install <安裝包資料夾>]"""
import os, sys, json, time, shutil, tempfile, hashlib, sqlite3, subprocess, re, argparse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import drill_install as D   # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--update-pack', required=True)
ap.add_argument('--pack-install', default=D.PACK_SRC)
a = ap.parse_args()
ck = D.ck


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def wait_result(rpath, since, budget=420):
    t0 = time.time(); res = None
    while time.time() - t0 < budget:
        time.sleep(3)
        try:
            res = json.load(open(rpath, encoding='utf-8'))
            if not res.get('running') and float(res.get('ts', 0)) > since:
                return res
        except Exception:
            pass
    return res


def main():
    tmp = tempfile.mkdtemp(prefix='drillupd_')
    py = sys.executable
    for nm, tool in (('fake_schtasks.cmd', 'schtasks'), ('fake_netsh.cmd', 'netsh')):
        open(os.path.join(tmp, nm), 'w').write('@"%s" "%s" %s %%*\r\n' % (py, os.path.join(HERE, 'drill', 'fake_tool.py'), tool))
    inst = os.path.join(tmp, 'copied_from_share', 'SmartPN_Install_129')
    shutil.copytree(a.pack_install, inst)
    port = D.free_port(); D.A_PORT[0] = port
    root = os.path.join(tmp, 'C_drive', 'SmartPN'); ledger = os.path.join(tmp, 'ledger_A')
    env = D.clean_env(tmp, ledger, {'SMARTPN_ROOT': root, 'SMARTPN_PORT': str(port)})
    # 本演練的「共享」一律用本機資料夾,不碰真共享
    local_share = os.path.join(tmp, 'fake_share'); os.makedirs(local_share, exist_ok=True)
    env['ATLAS_BACKUP_SHARE'] = local_share
    try:
        t0 = time.time()
        rc, out = D.run_install(inst, env, [])
        txt = out.decode('ascii', 'replace')
        ck('U0', '安裝包(第 11 批)在假 129 裝起來(%d 秒):[OK]' % (time.time() - t0), rc == 0 and '[OK] SmartPN IE system is installed and running.' in txt, txt[-300:])
        if rc != 0:
            print(txt[-1500:]); return
        base = 'http://127.0.0.1:%d' % port
        app = os.path.join(root, 'app'); be = os.path.join(app, 'flask_backend')
        dbp = os.path.join(be, 'data', 'atlas.db'); rpath = os.path.join(be, 'data', 'update_result.json')
        pw = 'abcd.1234'; NEW = 'Plant-Admin-2026x'
        adm = D.Sess(base); st, j = adm.call('/api/login', {'username': 'admin', 'password': pw})
        adm.call('/api/me/password', {'old_password': pw, 'new_password': NEW})
        adm = D.Sess(base); adm.call('/api/login', {'username': 'admin', 'password': NEW})
        adm.call('/api/users', {'username': 'mgr_drill', 'display_name': '預演主管', 'role': 'manager', 'password': 'Mgr-Tmp-4455x'})
        mg = D.Sess(base); mg.call('/api/login', {'username': 'mgr_drill', 'password': 'Mgr-Tmp-4455x'})
        mg.call('/api/me/password', {'old_password': 'Mgr-Tmp-4455x', 'new_password': 'Mgr-Own-4455x'})
        mg = D.Sess(base); st, j = mg.call('/api/login', {'username': 'mgr_drill', 'password': 'Mgr-Own-4455x'})
        ck('U0b', 'admin 改密碼、建 manager、manager 登入', st == 200 and j.get('ok'), (st, j))
        upd = os.path.join(D.SHARE_TEST, '更新來源_drill_' + str(os.getpid())); os.makedirs(upd, exist_ok=True)     # 更新來源一定要是 UNC(程式規定);用共享上的演練子資料夾,結束時刪掉
        cfg = os.path.join(be, 'update_source.json')
        json.dump({'unc': upd}, open(cfg, 'w', encoding='utf-8'))
        st, h0 = D.http(base + '/api/health'); h0 = json.loads(h0) if isinstance(h0, str) else h0
        print('   更新前健康頁:', h0)
        before_counts = D.counts(dbp)
        # 沒有包 → 灰
        st, j = mg.call('/api/update/status')
        ck('U1a', '共享裡沒有包:available=None(第 11 批的舊程式還沒有 reachable 欄,所以只驗 available)', st == 200 and j.get('available') is None, j)
        # 放真的第 12 批
        name = os.path.basename(a.update_pack.rstrip('\\/'))
        shutil.copytree(a.update_pack, os.path.join(upd, name))
        pc = json.load(open(os.path.join(a.update_pack, '包內容.json'), encoding='utf-8'))
        expect = pc['files']; nfiles = len(expect)
        old_hash = {k: (sha(os.path.join(app, *k.split('/'))) if os.path.exists(os.path.join(app, *k.split('/'))) else None) for k in expect}
        st, j = mg.call('/api/update/status')
        ck('U1b', '放進第 12 批:manager 看到「可更新:第 12 批」(目前第 11 批)', st == 200 and (j.get('available') or {}).get('batch') == 12 and j.get('current') == 11, j)
        t_apply = time.time()
        st, j = mg.call('/api/update/apply', {})
        ck('U2a', '按更新 → 後端回「已開始」', st == 200 and j.get('ok') and j.get('started'), (st, j))
        res = wait_result(rpath, t_apply - 5)
        up = D.wait_health(port, 180)
        print('   結果檔:', {k: res.get(k) for k in ('ok', 'batch', 'from', 'code', 'reason', 'last_line')} if res else res)
        log = '\n'.join(res.get('log') or []) if res else ''
        bk = [f for f in os.listdir(os.path.join(be, 'data', 'auto_backup')) if f.startswith('first_boot_')] if os.path.isdir(os.path.join(be, 'data', 'auto_backup')) else []
        ok_bk = False
        if bk:
            c = sqlite3.connect(os.path.join(be, 'data', 'auto_backup', sorted(bk)[-1])); ok_bk = c.execute('pragma integrity_check').fetchone()[0] == 'ok'; c.close()
        ck('U2-① 備份', '①備份:更新前整庫備份存在(%d 份)、integrity=ok、還原出來與備份前相同(結果記錄有「相同」)' % len(bk), bool(bk) and ok_bk and '相同' in log, (bk, ok_bk, log[:300]))
        mism = [k for k, h in expect.items() if not os.path.exists(os.path.join(app, *k.split('/'))) or sha(os.path.join(app, *k.split('/'))) != h]
        ck('U2-② 換版', '②換版:包裡 %d 個檔,每個在安裝目錄裡的 sha256 都與包內相同(不同:%s)' % (nfiles, mism[:3]), not mism and res and res.get('ok'), mism[:5])
        st, h1 = D.http(base + '/api/health'); h1 = json.loads(h1) if isinstance(h1, str) else h1
        ck('U2-③ 重啟', '③重啟:服務回來(健康頁 200)、啟動時間變了(%s → %s)、批次 = 12' % (h0.get('started_at'), (h1 or {}).get('started_at')),
           up and isinstance(h1, dict) and h1.get('started_at') != h0.get('started_at') and h1.get('batch') == 12, h1)
        st5, _ = D.Sess(base).call('/api/login', {'username': 'admin', 'password': NEW})
        ck('U2-④ 健檢', '④健檢:結果檔 ok、批次 12、admin 還登得進去、資料筆數沒少(%s)' % before_counts, res and res.get('ok') and res.get('batch') == 12 and st5 == 200 and D.counts(dbp) == before_counts, (res and res.get('ok'), D.counts(dbp)))
        st, j = mg.call('/api/update/status')
        ck('U2e', '更新完 manager 的 status:已是最新(鈕反灰)、current=12、latest.ok、reachable=True(新程式才有這欄)', st == 200 and j.get('current') == 12 and j.get('available') is None and (j.get('latest') or {}).get('ok') and j.get('reachable') is True, j)
        # ⑤ 壞包 → 回滾
        files_before = {k: sha(os.path.join(app, 'flask_backend', k)) for k in ('serve.py', 'app.py', 'database.py')}
        bad = os.path.join(upd, '第13批_壞包', 'program', 'flask_backend'); os.makedirs(bad, exist_ok=True)
        open(os.path.join(bad, 'serve.py'), 'w', encoding='utf-8').write('this is not python (((\n')
        open(os.path.join(upd, '第13批_壞包', '驗收範圍.md'), 'w', encoding='utf-8').write('# 壞包\n\n## 範圍\n\n故意弄壞\n')
        t_apply = time.time(); st, j = mg.call('/api/update/apply', {})
        res2 = wait_result(rpath, t_apply - 5, 480)
        up2 = D.wait_health(port, 180)
        files_after = {k: sha(os.path.join(app, 'flask_backend', k)) for k in ('serve.py', 'app.py', 'database.py')}
        state = json.load(open(os.path.join(be, 'data', 'update_state.json'), encoding='utf-8'))
        print('   壞包結果:', {k: res2.get(k) for k in ('ok', 'code', 'reason', 'last_line')} if res2 else res2)
        ck('U3 回滾', '⑤壞包 → 自動退回:結果 ok=False 且有錯誤編號(%s);serve.py 等檔與原版逐檔相同;服務回來;批次仍 12;資料筆數沒少' % ((res2 or {}).get('code')),
           res2 and res2.get('ok') is False and (res2.get('code') or '').startswith('E-UPD') and files_before == files_after and up2 and state.get('batch') == 12 and D.counts(dbp) == before_counts, (res2, state))
        # ⑥ 取包中途失敗:一個檔被鎖住讀不了 → 整個更新中止、一個檔都不換、服務沒被停
        st, h2 = D.http(base + '/api/health'); h2 = json.loads(h2) if isinstance(h2, str) else h2
        shutil.rmtree(os.path.join(upd, '第13批_壞包'), ignore_errors=True)
        pd = os.path.join(upd, '第14批_取包中斷', 'program'); os.makedirs(os.path.join(pd, 'flask_backend'), exist_ok=True)
        open(os.path.join(pd, 'flask_backend', 'aaa_first.txt'), 'w').write('first')
        lockf = os.path.join(pd, 'flask_backend', 'zzz_locked.txt'); open(lockf, 'w').write('locked')
        open(os.path.join(upd, '第14批_取包中斷', '驗收範圍.md'), 'w', encoding='utf-8').write('# 取包中斷\n\n## 範圍\n\n演練\n')
        import msvcrt
        fh = open(lockf, 'r+b'); msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)       # 鎖住:別的行程讀這個檔會失敗(模擬取包中途讀不到)
        files_before = {k: sha(os.path.join(app, 'flask_backend', k)) for k in ('serve.py', 'app.py', 'database.py')}
        t_apply = time.time(); st, j = mg.call('/api/update/apply', {})
        res3 = wait_result(rpath, t_apply - 5, 240)
        try:
            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        except Exception:
            pass
        fh.close()
        st, h3 = D.http(base + '/api/health'); h3 = json.loads(h3) if isinstance(h3, str) else h3
        files_after = {k: sha(os.path.join(app, 'flask_backend', k)) for k in ('serve.py', 'app.py', 'database.py')}
        state = json.load(open(os.path.join(be, 'data', 'update_state.json'), encoding='utf-8'))
        print('   取包中斷結果:', {k: res3.get(k) for k in ('ok', 'code', 'reason', 'last_line')} if res3 else res3)
        ck('U4 取包中斷', '⑥取包中途讀不到檔 → 整個更新中止(錯誤編號 %s、%s):一個檔都沒換、批次仍 12、服務沒被停過(啟動時間不變 %s)' % ((res3 or {}).get('code'), (res3 or {}).get('reason'), (h3 or {}).get('started_at')),
           res3 and res3.get('ok') is False and (res3.get('code') or '') in ('E-UPD-02', 'E-UPD-03') and files_before == files_after and state.get('batch') == 12 and (h3 or {}).get('started_at') == (h2 or {}).get('started_at') and not os.path.exists(os.path.join(app, 'flask_backend', 'aaa_first.txt')), (res3, state))
        # ⑦ 共享連不到
        json.dump({'unc': '\\\\127.0.0.1\\no_such_share_xyz\\更新'}, open(cfg, 'w', encoding='utf-8'))
        st, j = mg.call('/api/update/status')
        ck('U5 連不到', '⑦共享連不到:reachable=False、reach_code 是 E-UPD-01 或 E-UPD-02、available=None(鈕反灰,提示「連不到更新路徑」)', st == 200 and j.get('reachable') is False and j.get('reach_code') in ('E-UPD-01', 'E-UPD-02') and j.get('available') is None, j)
        st, j = mg.call('/api/update/apply', {})
        ck('U5b', '連不到時硬打 apply:回 ok=False 與 code,不會開始更新', j.get('ok') is False and j.get('code') in ('E-UPD-01', 'E-UPD-02'), j)
        # 身分:安裝程式建的排程是誰的身分跑
        tdir = os.path.join(ledger, 'tasks'); who = {}
        if os.path.isdir(tdir):
            for f in os.listdir(tdir):
                try:
                    x = open(os.path.join(tdir, f), encoding='utf-16' if open(os.path.join(tdir, f), 'rb').read(2) in (b'\xff\xfe', b'\xfe\xff') else 'utf-8', errors='replace').read()
                except Exception:
                    x = ''
                m = re.search(r'<UserId>(.*?)</UserId>', x); who[f] = m.group(1) if m else None
        print('   安裝程式建的排程身分(UserId):', who)
        ck('U6 身分', '更新流程跑的身分 = 服務的身分 = 開機排程的身分:排程 XML 的 UserId 全是 S-1-5-18(SYSTEM)', bool(who) and all(v == 'S-1-5-18' for v in who.values()), who)
    finally:
        try:
            shutil.rmtree(upd, ignore_errors=True)
        except Exception:
            pass
        for pid in D.ALL_PIDS:
            D.kill_tree(pid)
        if D.A_PORT[0]:
            D.kill_port(D.A_PORT[0])
        time.sleep(2)
        shutil.rmtree(tmp, ignore_errors=True)
    bad = [r for r in D.RES if not r[2]]
    print('=' * 60)
    print('更新包預演:共 %d 條,通過 %d,沒過 %d(★這是預演,不是鏡像驗收:沒有 SYSTEM、排程、重開機)' % (len(D.RES), len(D.RES) - len(bad), len(bad)))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
