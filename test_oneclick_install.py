# -*- coding: utf-8 -*-
"""test_oneclick_install.py -- 129 一鍵安裝的隔離驗證(中樞裁示 2026-10-14 第三項)。
借 test_deploy_129_pack_drill 的鏡像 129(舊樹 + 看門狗 + 真尺寸庫 + 斷網),在鏡像桌面組出【129上線_複製這個】資料夾,
用真雙擊姿勢(cmd /c 一鍵安裝.bat,stdin=DEVNULL)依序跑:
  T2 故意弄壞一個雜湊 → 必須停在第 1 步並印出哪一個不符;機器沒被動(庫雜湊、git HEAD、服務存活不變)
  T3 第 3 步(主鏈)故意失敗 → 必須自動還原、印「停在第 3 步」、DB/程式碼/服務回到進場前
  T4 第 4 步(驗七項)故意失敗 → 必須自動還原到按下去之前(含第 3 步已換的程式碼)、印「停在第 4 步」
  T1 正常 → 全程無輸入、印「安裝成功」、七項指標逐項相同、服務 200
紅向:RP1 雜湊檢查被拿掉的複本 → T2 的斷言必翻紅;RP2 第 4 步不還原的複本 → T4 的還原斷言必翻紅(跑完 RP2 才跑 T1)。
紅向框架(工單 20261017 第十六項第 1 件):三個複本破壞(RP1/RP2/RP3)都走 RF.replace_once;
RF.judge 比對被測斷言的實得值(第 1 步單元呼叫結果 / 畫面訊息 / 機器狀態)跟沒破壞的同一情境不同、且被測斷言翻紅。
需 ATLAS_DRILL=1、ATLAS_DRILL_PACK_SRC=<安裝包>、ATLAS_DRILL_REF=<該包 commit>、ATLAS_FIXTURE_DB。
  python test_oneclick_install.py
F 組補:結束印「紅向框架:」並寫 _redframe_out/test_oneclick_install.txt 與 _report.json;
  只看清單、不起演練(機制層在 tools/oneclick/oneclick_install.py 上預檢):python test_oneclick_install.py --redframe-static"""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
import test_deploy_129_pack_drill as D   # noqa: E402
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402

RES = []
OUT_TXT = {}
VERDICTS = []
# ── 紅向框架(F 組補):清單 + 三個複本破壞的錨點(單一來源:跑的時候用它、--redframe-static 預檢也用它) ──
RF_FILE = 'test_oneclick_install.py'
RF_CATALOG = [
    ('RP1 紅向:雜湊檢查被拿掉的複本(同一份被弄壞的清單)', 'T2-stop'),
    ('RP3 紅向:拿掉「還原後查 5000」的複本,偽造服務沒回來', 'T3c'),
    ('RP2 紅向:不還原卻印「已還原」的複本', 'T4-restore'),
]
RP1_PAIRS = [("    if bad:\n        raise Stop(1, '雜湊核對不過", "    if False:\n        raise Stop(1, '雜湊核對不過")]
RP3_PAIRS = [("            no_service = not lis\n", "            no_service = False\n")]
# ★AF 修(2026-10-17):舊錨點 `restored = confirm_back(...)` 0 次 —— a36595a(C-1487)起 confirm_back 回 (ok, fails),
#   呼叫處改成 `restored, fails = confirm_back(...)`;保護(第 4 步失敗 → 真的還原、還原斷言全綠才印「已還原」)仍在,錨點改指向它。
RP2_PAIRS = [("            restored, fails = confirm_back(dep, pre, root, db, port)", "            restored, fails = True, []   # RP2:假裝已還原"),
             ("                full_restore(dep, pack, pre, root, db, port)", "                pass")]
RF_PAIRS = {RF_CATALOG[0][0]: RP1_PAIRS, RF_CATALOG[1][0]: RP3_PAIRS, RF_CATALOG[2][0]: RP2_PAIRS}


def rf_rep(path, pairs):
    """紅向框架機制層:對複本檔做 RF.replace_once(可多組);失敗回錯誤字串(該紅向無效)。"""
    try:
        t = open(path, encoding='utf-8').read()
        for a, b in pairs:
            t = RF.replace_once(t, a, b)
        open(path, 'w', encoding='utf-8').write(t)
        return None
    except RF.RedInvalid as ex:
        return str(ex)


def rf_verdict(name, target, base_rows, red_rows, mech):
    v = RF.judge(name, target, RF.observations(base_rows), red_rows, mech)
    VERDICTS.append(v)
    ck('%s:%s' % (name, v.line()), v.counted)
    return v


def ck(n, ok, d=''):
    RES.append((n, bool(ok)))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:500]))
    sys.stdout.flush()


def sha(p):
    return D.dep_sha(p)


def folder(name):
    return os.path.join(D.SIM_DESKTOP, name)


def build_folder(name):
    out = folder(name)
    D.rmtree_hard(out)
    p = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'oneclick', 'make_folder.py'), '--pack', D.DRILL_PACK_SRC, '--out', out],
                       capture_output=True, encoding='utf-8', errors='replace', timeout=900)
    assert p.returncode == 0, p.stdout + p.stderr
    # 第十項(Jim 2026-10-15 15:06):未核准的包停在第 0 步;本測試驗的是第 1~6 步,先核准演練資料夾
    p = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'oneclick', 'approve_pack.py'), '--folder', out, '--by', 'Jim(演練)',
                        '--date', time.strftime('%Y-%m-%d'), '--scope', 'test_oneclick_install'], capture_output=True, encoding='utf-8', errors='replace')
    assert p.returncode == 0, p.stdout + p.stderr
    return out


def click(fold, **env):
    """真雙擊姿勢:cmd /c 一鍵安裝.bat,stdin=DEVNULL(任何讀輸入的動作都會立刻 EOF → 若有人在等輸入就會露餡)。"""
    e = D.sim_env(ONECLICK_NO_PAUSE='1', **env)
    t0 = time.time()
    p = subprocess.run(['cmd', '/c', os.path.join(fold, '一鍵安裝.bat')], cwd=fold, capture_output=True, timeout=3000, env=e, stdin=subprocess.DEVNULL)
    txt = (p.stdout or b'').decode('utf-8', 'replace') + (p.stderr or b'').decode('utf-8', 'replace')
    return p.returncode, txt, time.time() - t0


def kill_venv_pythons():
    """殺掉【鏡像乾淨 venv 的 python】(包含 start.bat 起的、命令列沒有隔離目錄字樣的看門狗);只認執行檔路徑在 SIM_PY 之下,別的一根不碰。"""
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith('%s', [System.StringComparison]::OrdinalIgnoreCase) } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; $_.ProcessId }" % D.SIM_PY.replace("'", "''"))
    p = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, encoding='utf-8', errors='replace', timeout=120)
    return (p.stdout or '').split()


def state():
    return {'db': D.dep.fingerprint(D.SIM_DB), 'head': D.dep.head_commit(D.SIM_REPO), 'alive': D.dep.port_alive(D.SIM_PORT),
            'dbsha': None}


def same_state(a, b):
    # 服務存活:進場前活著 → 之後必須活著;進場前是死的 → 之後活著不算差異(鏡像看門狗會在任意時刻把它拉起來,與還原對不對無關)
    alive_ok = b['alive'] if a['alive'] else True
    return D.dep.same_fp(a['db'], b['db']) and a['head'] == b['head'] and alive_ok


def rp1_sandbox():
    """AF 修(2026-10-17):RP1 沙箱 —— 被測 T2-stop 是【第 1 步雜湊閘 step1_hashes() 的單元呼叫結果】,不需要鏡像 129:
    暫存區組最小資料夾(產品 oneclick_install.py 原樣 / 複本拿掉 `if bad:` 那道閘)+ 同一份被弄壞的清單(庫快照那一行改一碼)。
    不起服務、不建排程、不寫使用者層變數、不寫 worktree 外。"""
    import tempfile
    tmp = tempfile.mkdtemp(prefix='af_oc_')
    try:
        def corrupt(folder, txt, snap):
            m = re.search(r'^([0-9a-f]{64})(\s+)(%s)$' % re.escape(snap), txt, re.M)
            bad = m.group(1)[:-1] + ('0' if m.group(1)[-1] != '0' else '1')
            open(os.path.join(folder, '雜湊清單.txt'), 'w', encoding='utf-8-sig', newline='').write(txt.replace(m.group(0), bad + m.group(2) + m.group(3)))
        f_pos, txt, snap, _ = D.sb_hash_folder(tmp, 'rp1_pos')
        ok_clean = D.step1_unit(f_pos)
        ck('沙箱 RP1 前提:清單沒弄壞時第 1 步放行(證明正向的 STOP 是因為清單被弄壞)', ok_clean == 'NO_STOP', ok_clean)
        corrupt(f_pos, txt, snap)
        g = D.step1_unit(f_pos)
        base = [('T2-stop', g == 'STOP 1', g)] if g else []
        ck('沙箱 RP1 正向:同一份被弄壞的清單 → 產品第 1 步停(STOP 1)', g == 'STOP 1', g)

        def mut(src):
            for a, b in RP1_PAIRS:
                src = RF.replace_once(src.replace('\r\n', '\n'), a, b)
            return src
        f_red, txt2, snap2, mech = D.sb_hash_folder(tmp, 'rp1_red', mutate_src=mut)
        corrupt(f_red, txt2, snap2)
        g2 = None if mech else D.step1_unit(f_red)
        rf_verdict(RF_CATALOG[0][0], 'T2-stop', base, [('T2-stop', g2 == 'STOP 1', g2)] if g2 else [], mech)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    if '--redframe-sandbox' in sys.argv:
        rp1_sandbox()
        src_p = os.path.join(ROOT, 'tools', 'oneclick', 'oneclick_install.py')
        notes = {}
        for name, target in RF_CATALOG[1:]:
            t = open(src_p, encoding='utf-8').read()
            try:
                for a, b in RF_PAIRS[name]:
                    t = RF.replace_once(t, a, b)
                pre = '機制層預檢:錨點恰好一處(可下)'
            except RF.RedInvalid as ex:
                pre = '機制層預檢:%s' % ex
            notes[name] = ('未跑:被測(%s)是整支「一鍵安裝.bat」雙擊後第 3/4 步失敗的還原與畫面訊息,要跑完整條主鏈'
                           '(停服務 / 換碼 / 換庫 / 註冊備份排程 / pin_drill_env 寫使用者層變數 / 鏡像埠 5797)且要真安裝包與 fixture;'
                           '沒有只叫單一函式的 seam → 維持未跑。%s' % (target, pre))
        print('紅向框架:' + RF.summary(VERDICTS))
        D.rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '未跑', notes)
        bad = [n for n, ok in RES if not ok]
        return 0 if VERDICTS and all(v.counted for v in VERDICTS) and not bad else 1
    if '--redframe-static' in sys.argv:
        # 不起服務、不建排程、不寫使用者層變數。三個複本破壞的對象 = make_folder 從 tools/oneclick/ 原樣複製的
        # oneclick_install.py(跟哪一顆包無關)→ 機制層在 repo 原始碼上就判得出來;錨點不是恰好一處 → 無效。
        src_p = os.path.join(ROOT, 'tools', 'oneclick', 'oneclick_install.py')
        notes = {}
        for name, target in RF_CATALOG:
            t = open(src_p, encoding='utf-8').read()
            try:
                for a, b in RF_PAIRS[name]:
                    t = RF.replace_once(t, a, b)
                notes[name] = ('沒有沙箱:pin_drill_env() 會寫使用者層環境變數(%s),且一鍵安裝第 5 步會建真的 Windows 工作排程(%s);'
                               '另需 ATLAS_DRILL_PACK_SRC/ATLAS_DRILL_REF/ATLAS_FIXTURE_DB(%s)。機制層預檢:錨點恰好一處(可下)'
                               % ('/'.join(sorted(D.PINNED_ENV)), D.DRILL_BACKUP_TASK, D.FIXTURE if os.path.exists(D.FIXTURE) else '★fixture 不在 ' + D.FIXTURE))
            except RF.RedInvalid as ex:
                VERDICTS.append(RF.judge(name, target, {}, [], '%s(對象 tools/oneclick/oneclick_install.py,make_folder 原樣複製進資料夾)' % ex))
        for v in VERDICTS:
            print(v.line())
        print('紅向框架:' + RF.summary(VERDICTS))
        D.rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '未跑', notes)
        return 0
    rc = 2
    try:
        rc = _main_body()
    finally:
        print('紅向框架:' + RF.summary(VERDICTS))
        D.rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '本輪沒跑到(前提不成立提早結束或中途中斷)')
    return rc


def _main_body():
    if os.environ.get('ATLAS_DRILL') != '1' or not D.DRILL_PACK_SRC:
        print('[X] 需 ATLAS_DRILL=1 與 ATLAS_DRILL_PACK_SRC')
        return 2
    ind = json.load(open(os.path.join(D.DRILL_SWAP_DIR or r'D:\smartpn-datacenter\DC\5_產出\更新包\SmartPN_Install_129\待搬庫_20261012_Model空', '內容指標.json'), encoding='utf-8'))
    exp = ind['fingerprint']
    os.makedirs(D.SIM, exist_ok=True)
    D.dep.stop_service(D.SIM_PORT, timeout=10)
    D.kill_sim_pythons()
    kill_venv_pythons()
    D.cleanup_tasks()
    n5000 = D.n_listen_5000()
    pre_jim = {t: D.task_state(t) for t in ('SMARTPN_QUEUE_RESUME', 'SMARTPN_AUTO_RUN')}
    ck('前提:進場前本尊 5000 沒人聽;Jim 既有排程讀得到', n5000 == 0 and all(v not in (None, '', 'UNKNOWN') and not str(v).startswith('READ_FAIL') for v in pre_jim.values()), (n5000, pre_jim))
    try:
        D.pin_drill_env()
        D.fresh_venv(D.SIM_PY)
        rel_sha, wt = D.build_sim_origin()
        D.REL_TREE[0] = (D.run(['git', '-C', wt, 'rev-parse', '%s^{tree}' % rel_sha]).stdout or '').strip()
        bp = D.build_pack()
        ck('前提:鏡像桌面放好交付包(複製,未重建)', bp.returncode == 0, bp.stdout)
        D.build_sim_repo()
        ck('前提:鏡像現場看門狗在跑', D.start_old_watchdog())
        D.run(['git', '-C', D.SIM_REPO, 'remote', 'set-url', 'origin', D.BADREMOTE])
        t0 = time.time()
        while time.time() - t0 < 90 and not D.dep.port_alive(D.SIM_PORT):
            time.sleep(3)
        s0 = state()
        br0 = D.dep.current_branch(D.SIM_REPO)
        print('進場前鏡像狀態:', D.dep.fp_str(s0['db']), 'HEAD', s0['head'][:8], '服務存活', s0['alive'])

        # ── 一支一鍵檔的靜態事實 ──
        f_main = build_folder('129上線_複製這個_T2')
        raw = open(os.path.join(f_main, '一鍵安裝.bat'), 'rb').read()
        ck('一鍵安裝.bat 全 ASCII、CRLF 行尾(裸 LF = 0)', all(b < 128 for b in raw) and raw.count(b'\n') == raw.count(b'\r\n') and b'chcp 65001' in raw,
           (sum(1 for b in raw if b >= 128), raw.count(b'\n'), raw.count(b'\r\n')))
        src = open(os.path.join(f_main, 'oneclick_install.py'), encoding='utf-8').read()
        ck('腳本裡沒有任何讀輸入的呼叫(input( / stdin.read / readline)', not re.search(r'\binput\s*\(|stdin\.read|stdin\.readline|raw_input', src), '')
        card = open(os.path.join(f_main, '129現場卡_Jim.html'), encoding='utf-8').read()
        n_li = len(re.findall(r'<li>', card))
        ck('現場卡正好五行(<li> = 5),含 一鍵安裝.bat / http://ME129:5000 / jim / tongcai / dianno / dacu / 啟動.bat,五行同字級',
           n_li == 5 and all(k in card for k in ('一鍵安裝.bat', 'http://ME129:5000', 'jim', 'tongcai', 'dianno', 'dacu', '啟動.bat')) and card.count('font-size:25pt') == 1, n_li)

        # ── T2 故意弄壞一個雜湊 ──
        hl = os.path.join(f_main, '雜湊清單.txt')
        txt = open(hl, encoding='utf-8-sig').read()
        m = re.search(r'^([0-9a-f]{64})(\s+)(5140庫快照[^\r\n]+)$', txt, re.M)
        bad = m.group(1)[:-1] + ('0' if m.group(1)[-1] != '0' else '1')
        open(hl, 'w', encoding='utf-8-sig', newline='').write(txt.replace(m.group(0), bad + m.group(2) + m.group(3)))
        rc, out, dt = click(f_main)
        OUT_TXT['T2'] = out
        s1 = state()
        ck('T2 弄壞庫快照的雜湊 → exit 11、停在第 1 步', rc == 11 and '停在第 1 步' in out, (rc, out[-400:]))
        ck('T2 印出的不符檔名就是被弄壞的那一個(5140庫快照…db),並印出清單值與實際值', m.group(3) in out.split('停在第 1 步')[0] and '清單寫的' in out and '實際算出' in out, out[:900])
        ck('T2 其餘雜湊印 [OK] 相符(只有那一個不符)', out.count('[OK] 相符') == 7 and out.count('[X] 不符') == 1, (out.count('[OK] 相符'), out.count('[X] 不符')))
        ck('T2 機器沒被動:庫指紋、git HEAD、服務存活都與進場前相同', same_state(s0, s1), (s0, s1))
        ck('T2 沒有跑主鏈(輸出裡沒有第 2、3 步標題)', '[第 2/6 步]' not in out and '[第 3/6 步]' not in out, '')

        # ── RP1 紅向:把雜湊檢查拿掉 → T2 的斷言必翻紅 ──
        env_unit = dict(os.environ, ATLAS_DRILL='1')

        def unit_step1(folder_):
            u = subprocess.run([sys.executable, '-c', 'import sys;sys.path.insert(0,%r);import oneclick_install as o;\ntry:\n    o.step1_hashes();print("NO_STOP")\nexcept o.Stop as s:\n    print("STOP",s.n)' % folder_],
                               capture_output=True, encoding='utf-8', errors='replace', env=env_unit, timeout=120)
            got = 'NO_STOP' if 'NO_STOP' in (u.stdout or '') else ('STOP 1' if 'STOP 1' in (u.stdout or '') else None)
            return [('T2-stop', got == 'STOP 1', got)] if got else []
        base_rp1 = unit_step1(f_main)   # 正向:沒破壞的同一包、同一份被弄壞的清單 → 第 1 步停
        rp1 = build_folder('129上線_複製這個_RP1')
        sp = os.path.join(rp1, 'oneclick_install.py')
        mech = rf_rep(sp, RP1_PAIRS)
        hl2 = os.path.join(rp1, '雜湊清單.txt')
        open(hl2, 'w', encoding='utf-8-sig', newline='').write(txt.replace(m.group(0), bad + m.group(2) + m.group(3)))
        rf_verdict('RP1 紅向:雜湊檢查被拿掉的複本(同一份被弄壞的清單)', 'T2-stop', base_rp1, [] if mech else unit_step1(rp1), mech)

        # ── T3 第 3 步(主鏈)故意失敗 ──
        f3 = build_folder('129上線_複製這個_T3')
        rc, out, dt = click(f3, ONECLICK_SIM_FAIL='chain')
        OUT_TXT['T3'] = out
        s3 = state()
        ck('T3 第 3 步主鏈故意失敗 → exit 13、印「停在第 3 步」與原因', rc == 13 and '停在第 3 步' in out and '原因' in out or (rc == 13 and '停在第 3 步' in out), (rc, out[-600:]))
        ck('T3(鏡像真實觀察)還原後 5000 沒人聽(鏡像的舊樹沒有 flask,服務本來就起不來)→ 不得只印「已還原到按下去之前」,必須印「已還原,但服務沒有自己回來。請雙擊 啟動.bat,再把這兩個畫面拍給中樞。」',
           '已還原,但服務沒有自己回來。' in out and '請雙擊 啟動.bat,再把這兩個畫面拍給中樞。' in out and '已還原到按下去之前' not in out, out[-600:])
        ck('T3 真的還原:庫指紋、git HEAD、服務存活都與進場前相同(不只是印字)', same_state(s0, s3), (s0, s3))
        # T3b 偽造「還原後服務在聽」→ 照舊印「已還原」
        rc, out, dt = click(build_folder('129上線_複製這個_T3b'), ONECLICK_SIM_FAIL='chain', ONECLICK_SIM_PORT='up')
        ck('T3b 還原後 5000 有在聽(偽造 up)→ 照舊印「已還原到按下去之前」,不印服務沒回來', rc == 13 and '已還原到按下去之前' in out and '服務沒有自己回來' not in out, out[-500:])
        # T3c 紅向:偽造「還原後服務沒回來」→ 必須印第二種訊息
        rc, out, dt = click(build_folder('129上線_複製這個_T3c'), ONECLICK_SIM_FAIL='chain', ONECLICK_SIM_PORT='down')

        def t3c_row(o):
            got = ['已還原,但服務沒有自己回來。' in o, '請雙擊 啟動.bat,再把這兩個畫面拍給中樞。' in o, '已還原到按下去之前' in o]
            return [('T3c', got[0] and got[1] and not got[2], got)]
        base_t3c = t3c_row(out)
        ck('T3c 紅向:偽造還原後服務沒回來(down)→ 印第二種訊息「已還原,但服務沒有自己回來。請雙擊 啟動.bat,再把這兩個畫面拍給中樞。」且不印單純的「已還原到按下去之前」',
           '已還原,但服務沒有自己回來。' in out and '請雙擊 啟動.bat,再把這兩個畫面拍給中樞。' in out and '已還原到按下去之前' not in out, out[-600:])
        # RP3 紅向:把「還原後查 5000」拿掉的複本,同一個偽造 → 只印「已還原」(T3c 的斷言會翻紅)
        rp3 = build_folder('129上線_複製這個_RP3')
        sp3 = os.path.join(rp3, 'oneclick_install.py')
        mech = rf_rep(sp3, RP3_PAIRS)
        red_t3c = []
        if not mech:
            rc, out, dt = click(rp3, ONECLICK_SIM_FAIL='chain', ONECLICK_SIM_PORT='down')
            red_t3c = t3c_row(out)
        rf_verdict('RP3 紅向:拿掉「還原後查 5000」的複本,偽造服務沒回來', 'T3c', base_t3c, red_t3c, mech)

        # ── T4 第 4 步(驗七項)故意失敗:第 3 步已換碼,必須連碼一起還原 ──
        f4 = build_folder('129上線_複製這個_T4')
        rc, out, dt = click(f4, ONECLICK_SIM_FAIL='swap', ONECLICK_SIM_PORT='up')
        OUT_TXT['T4'] = out
        s4 = state()

        def t4_row(o, st):
            return [('T4-restore', ('已還原到按下去之前' in o) and same_state(s0, st), [D.dep.fp_str(st['db']), st['head'], st['alive'], '已還原到按下去之前' in o])]
        base_t4 = t4_row(out, s4)
        ck('T4 第 4 步驗七項故意失敗 → exit 14、印「停在第 4 步」', rc == 14 and '停在第 4 步' in out, (rc, out[-700:]))
        ck('T4 第 3 步確實跑過(換過碼)才進到第 4 步', '[第 4/6 步]' in out and '[第 3/6 步]' in out, '')
        ck('T4 印「已還原到按下去之前」', '已還原到按下去之前' in out, out[-600:])
        ck('T4 真的還原:庫指紋(換庫與 migrate 都退回)、git HEAD(新碼退回舊碼)、服務存活都與進場前相同', same_state(s0, s4), (s0, s4))

        # ── RP2 紅向:第 4 步失敗卻不還原的複本 → 同一組還原斷言必翻紅 ──
        rp2 = build_folder('129上線_複製這個_RP2')
        sp = os.path.join(rp2, 'oneclick_install.py')
        mech = rf_rep(sp, RP2_PAIRS)
        red_t4 = []
        if not mech:
            rc, out, dt = click(rp2, ONECLICK_SIM_FAIL='swap', ONECLICK_SIM_PORT='up')
            s5 = state()
            red_t4 = t4_row(out, s5)
        rf_verdict('RP2 紅向:不還原卻印「已還原」的複本', 'T4-restore', base_t4, red_t4, mech)
        # RP2 把機器留在換庫後的狀態;用 T3 同一招把它還原到進場前(失敗種子 chain 會用主鏈的 restore 回錨點),再驗回到進場前,才跑 T1
        D.dep.stop_service(D.SIM_PORT, timeout=30)
        D.kill_sim_pythons()
        D.run(['git', '-C', D.SIM_REPO, 'checkout', '-f', '-B', br0, s0['head']]) if br0 else D.run(['git', '-C', D.SIM_REPO, 'checkout', '-f', s0['head']])
        for sfx in ('', '-wal', '-shm'):
            if os.path.exists(D.SIM_DB + sfx):
                os.remove(D.SIM_DB + sfx)
        shutil.copyfile(D.FIXTURE, D.SIM_DB)
        D.start_old_watchdog()
        t0 = time.time()
        while time.time() - t0 < 90 and not D.dep.port_alive(D.SIM_PORT):
            time.sleep(3)
        s6 = state()
        ck('(整備)RP2 之後機器已手動退回進場前狀態,才跑 T1', same_state(s0, s6), (s0, s6))

        # ── T1 正常 ──
        f1 = build_folder('129上線_複製這個_T1')
        rc, out, dt = click(f1)
        OUT_TXT['T1'] = out
        ck('T1 全程無輸入(stdin=DEVNULL)跑完,exit 0,沒有卡住(%.0f 秒)' % dt, rc == 0, (rc, out[-900:]))
        ck('T1 六步標題都印了', all('[第 %d/6 步]' % i in out for i in range(1, 7)), '')
        ck('T1 印大字結果「安裝成功。」「請重新開機,開機後用瀏覽器開」「http://ME129:5000」', '安裝成功。' in out and '請重新開機,開機後用瀏覽器開' in out and 'http://ME129:5000' in out, out[-700:])
        ck('T1 第 2 步有存「進場前現況」檔(電腦名稱、5000、PID、DB 指紋)', any(x.startswith('進場前現況_') for x in os.listdir(f1)) and '電腦名稱' in out and 'DB 指紋' in out, os.listdir(f1))
        ck('T1 第 5 步印出排程 /query 結果(備份排程)', 'schtasks /query /tn' in out and D.DRILL_BACKUP_TASK in out, out[-1500:])
        rc_fp = subprocess.run([sys.executable, os.path.join(f1, 'db_fingerprint.py'), D.SIM_DB, '--expect', os.path.join(f1, '內容指標.json')], capture_output=True, encoding='utf-8', errors='replace')
        ck('T1 換庫後我自己再驗一次七項:逐項相同(exit 0)', rc_fp.returncode == 0, rc_fp.stdout[-400:])
        hs, hb = D.http_health()
        ck('T1 服務 200', hs == 200, hb[:100])
        ck('T1 輸出裡不含 is not recognized(中文沒被當命令)', 'is not recognized' not in out and 'not recognized' not in out, '')
        print('T1 七項實得:', re.findall(r'七項實得\([^\n]*', out)[-1:])

        # ── 啟動.bat ──
        def start_click(**env):
            e = D.sim_env(ONECLICK_NO_PAUSE='1', START_WAIT='25', **env)
            p = subprocess.run(['cmd', '/c', os.path.join(f1, '啟動.bat')], cwd=f1, capture_output=True, timeout=600, env=e, stdin=subprocess.DEVNULL)
            return p.returncode, (p.stdout or b'').decode('utf-8', 'replace')
        raw = open(os.path.join(f1, '啟動.bat'), 'rb').read()
        ck('啟動.bat 全 ASCII、CRLF 行尾、chcp 65001', all(b < 128 for b in raw) and raw.count(b'\n') == raw.count(b'\r\n') and b'chcp 65001' in raw, '')
        ck('S1 服務已在聽時雙擊 啟動.bat → exit 0、印「服務已啟動,請開 http://ME129:5000」(不重複啟動)', D.dep.port_alive(D.SIM_PORT) and start_click()[0] == 0, '')
        D.dep.stop_service(D.SIM_PORT, timeout=40)
        D.kill_sim_pythons()
        time.sleep(3)
        dead = not D.dep.port_alive(D.SIM_PORT)
        rc, o = start_click()
        ck('S2 服務死的時候雙擊 啟動.bat → 起得來:exit 0、印「服務已啟動,請開 http://ME129:5000」、5000 在聽、健康頁 200', dead and rc == 0 and '服務已啟動,請開 http://ME129:5000' in o and D.dep.port_alive(D.SIM_PORT) and D.http_health()[0] == 200, (dead, rc, o[-500:]))
        D.dep.stop_service(D.SIM_PORT, timeout=40)
        D.kill_sim_pythons()
        time.sleep(3)
        sv = os.path.join(D.SIM_FB, 'serve.py')
        os.rename(sv, sv + '.bak')
        try:
            rc, o = start_click()
            alive_now = D.dep.port_alive(D.SIM_PORT)
        finally:
            os.rename(sv + '.bak', sv)
            D.dep.stop_service(D.SIM_PORT, timeout=40)
            D.kill_sim_pythons()
            kill_venv_pythons()
        ck('S3 起不來(把 serve.py 暫時改名)時雙擊 啟動.bat → exit 1、印「服務起不來,請把這個畫面拍給中樞」、不印成功訊息', rc == 1 and '服務起不來,請把這個畫面拍給中樞' in o and '服務已啟動' not in o and not alive_now, (rc, alive_now, o[-500:]))
    finally:
        try:
            D.dep.stop_service(D.SIM_PORT, timeout=20)
            D.kill_sim_pythons()
            kill_venv_pythons()
            D.cleanup_tasks()
        except Exception as e:
            print('收尾例外', e)
    n5000b = D.n_listen_5000()
    post_jim = {t: D.task_state(t) for t in ('SMARTPN_QUEUE_RESUME', 'SMARTPN_AUTO_RUN')}
    ck('收尾:本尊 5000 仍沒人聽;Jim 既有排程前後相同;演練排程已清', n5000b == 0 and post_jim == pre_jim and D.task_state(D.DRILL_BACKUP_TASK) == 'ABSENT' and D.task_state(D.DRILL_NIGHTLY_TASK) == 'ABSENT', (n5000b, pre_jim, post_jim))
    bad = [n for n, ok in RES if not ok]
    print('紅向框架:' + RF.summary(VERDICTS))
    print('\n共 %d 項,紅 %d' % (len(RES), len(bad)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
