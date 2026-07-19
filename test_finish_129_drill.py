# -*- coding: utf-8 -*-
"""test_finish_129_drill.py — finish_129 收官包的驗收閘門：鏡像 129 照卡姿勢整包真跑。

★與 deploy 演練的差別（口徑，別混）：deploy 演練從**更新前的舊樹 16ccdff** 起跑；本演練從
  **已部署成功的 9c1e8e6** 起跑（＝收官包的真實起點），把它橋到**已修的 release（FIX_SHA）**，
  再證三殘項收乾淨：①更新鍵真 HTTP 回「已是最新／200」（cp950 治理 gate 讀得動）
  ②git 非互動（無憑證→乾淨失敗零彈窗）③每日備份 schtask 註冊且驗過（單型冪等）。

★口徑（R21，這段最重要）：本機不是 cp950 主控台 → 這裡的「更新鍵 200」證的是**整合**
  （橋到 FIX_SHA、服務重啟、端點/登入/發佈閘/git show 全鏈通、閘對齊）。cp950 **解碼那一爆**
  的真根因與修復，由 `test_release_gate_cp950.py`（不 monkeypatch _git、真 non-ASCII gate、
  對 blob 以 cp950 解斷言會爆 vs 修後 utf-8 不爆）決定性地證明——console-independent。兩支合看才完整。

★fixture／舊樹路徑同 deploy 演練（真尺寸真形狀，唯讀複製到隔離區）。schtask 用 drill 名跑完自刪，
  絕不碰真機的「Atlas 每日備份」。隔離 port 5788（≠5000、≠deploy 演練的 5799）。

跑法：set ATLAS_DRILL=1 & python test_finish_129_drill.py
"""
import json
import os
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import time
import urllib.request

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.join(ROOT, 'finish_129')
sys.path.insert(0, PACK)
import _deploy_129 as dep  # noqa: E402  ← finish_129 自帶的驅動助手（fingerprint/port/…）

OLD_TREE_REPO = os.environ.get('ATLAS_OLD_TREE_REPO') or r'C:\smartpn-atlas-core'
DEPLOYED_COMMIT = '9c1e8e6'          # 收官包的起點＝已部署成功的那顆（origin/release，本機解得出）
FIXTURE = (os.environ.get('ATLAS_FIXTURE_DB') or
           r'D:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db')
SIM_PORT = int(os.environ.get('ATLAS_FIN_PORT') or '5788')
assert SIM_PORT != 5000, '演練禁用 port 5000'

SIM = os.environ.get('ATLAS_FIN_DIR') or ('D:' + os.sep + 'atlas_finsim129')
SIM_REPO = os.path.join(SIM, 'smartpn-atlas-core')
SIM_ORIGIN = os.path.join(SIM, 'origin.git')
SIM_DB = os.path.join(SIM_REPO, 'flask_backend', 'data', 'atlas.db')
DRILL_TASK = 'atlas_finish_drill_backup'          # ★drill 名；跑完自刪，不碰真機的「Atlas 每日備份」
DRILL_NIGHTLY_TASK = 'atlas_finish_nightly_drill'  # ★D-48 每晚更新 schtask 的 drill 名（同理跑完自刪）
DRILL_RUNAS = os.environ.get('USERNAME') or 'drilluser'  # 演練用現用戶（/ru ie5 在非 ie5 機上建不了）

RESULTS = []


def emit(m=''):
    dep._emit(m)


def check(name, ok, detail=''):
    RESULTS.append((name, bool(ok), detail))
    emit('  %s %s%s' % ('[OK]' if ok else '[RED]', name, ('　— %s' % detail) if detail else ''))
    return bool(ok)


def run(cmd, cwd=None, timeout=1800, env=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, encoding='utf-8',
                          errors='replace', timeout=timeout, env=env)


def _chmod_retry(func, path, exc):
    try:
        os.chmod(path, stat.S_IWRITE); func(path)
    except Exception:
        pass


def rmtree_hard(path, tries=5):
    for i in range(tries):
        if not os.path.exists(path):
            return True
        shutil.rmtree(path, onerror=_chmod_retry)
        if not os.path.exists(path):
            return True
        dep.stop_service(SIM_PORT, timeout=10)
        time.sleep(1 + i)
    raise RuntimeError('刪不掉 %s（有進程抓著）→ 拒絕在不乾淨環境演練' % path)


def sim_env(**extra):
    """用**本機 python（已有 flask）**跑：收官機的 129 已裝好依賴，deps 步驟本就 no-op → 免建 venv。"""
    e = dict(os.environ)
    e['ATLAS_DRILL'] = '1'
    e['ATLAS_BACKUP_TASK_NAME'] = DRILL_TASK       # schtask seam：drill 名
    e['ATLAS_NIGHTLY_TASK_NAME'] = DRILL_NIGHTLY_TASK  # D-48 每晚更新 schtask seam：drill 名
    e['ATLAS_NIGHTLY_RUNAS'] = DRILL_RUNAS         # 演練用現用戶（正式為 ie5）
    e.pop('ATLAS_DB', None)
    e.update(extra)
    return e


def fix_sha():
    """FIX_SHA ＝ 本 worktree 目前分支 tip（含 cp950 根修 + finish_129 包 + 已整合的 ③④）。"""
    return (run(['git', '-C', ROOT, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()


# ── 搭模擬 origin（release=FIX_SHA、main 的 gate approved=FIX_SHA）──────────────

def build_sim_origin(fixsha):
    """bare origin：release 指到 FIX_SHA；main 是一顆「核可 FIX_SHA」的 commit（P-16：main 樹含 release sha）。"""
    rmtree_hard(SIM_ORIGIN)
    # 從本 worktree bare clone（帶目前分支的全部歷史，含 FIX_SHA）。
    c = run(['git', 'clone', '--bare', ROOT, SIM_ORIGIN], timeout=900)
    assert c.returncode == 0, 'bare clone 失敗：%s' % (c.stderr or c.stdout)
    # 造 release = FIX_SHA、main = 核可 FIX_SHA 的 commit（在一個 authoring 工作副本裡做，再 push）。
    wt = os.path.join(SIM, 'authoring')
    rmtree_hard(wt)
    assert run(['git', 'clone', SIM_ORIGIN, wt], timeout=900).returncode == 0, 'clone authoring 失敗'
    run(['git', '-C', wt, 'config', 'user.email', 'drill@local'])
    run(['git', '-C', wt, 'config', 'user.name', 'drill'])
    # release 分支 → FIX_SHA
    run(['git', '-C', wt, 'branch', '-f', 'release', fixsha])
    # main 分支：checkout FIX_SHA，把 gate 的 approved_commit 填成 FIX_SHA，commit（＝在 FIX_SHA 之後的一顆）。
    run(['git', '-C', wt, 'checkout', '-B', 'main', fixsha])
    gf = os.path.join(wt, '00_HANDOFF', 'RELEASE_GATE.json')
    with open(gf, encoding='utf-8') as f:
        g = json.load(f)
    g['approved_commit'] = fixsha
    g['approved_branch'] = 'release'
    with open(gf, 'w', encoding='utf-8') as f:
        json.dump(g, f, ensure_ascii=False, indent=2)
    run(['git', '-C', wt, 'add', '00_HANDOFF/RELEASE_GATE.json'])
    run(['git', '-C', wt, 'commit', '-m', 'drill gov: approve %s' % fixsha, '--no-verify'])
    pu = run(['git', '-C', wt, 'push', '--force', 'origin', 'main', 'release'], timeout=600)
    assert pu.returncode == 0, 'push sim origin 失敗：%s' % (pu.stderr or pu.stdout)
    rel = (run(['git', '--git-dir', SIM_ORIGIN, 'rev-parse', '--short', 'release']).stdout or '').strip()
    assert rel == fixsha, 'sim origin/release=%s ≠ FIX_SHA=%s' % (rel, fixsha)
    return fixsha


def build_sim_repo():
    """鏡像 129：內容＝已部署的 9c1e8e6 + 真尺寸 fixture + 裸 python 的 start.bat（＝收官起點）。"""
    dep.stop_service(SIM_PORT, timeout=10)
    rmtree_hard(SIM_REPO)
    os.makedirs(SIM_REPO)
    tar = os.path.join(SIM, 'deployed.tar')
    # 9c1e8e6 在本 worktree 解得出（origin/release）。archive 它＝鏡像「已部署」的樹。
    p = run(['git', '-C', ROOT, 'archive', '-o', tar, DEPLOYED_COMMIT], timeout=600)
    assert p.returncode == 0, 'archive %s 失敗：%s' % (DEPLOYED_COMMIT, p.stderr)
    import tarfile
    skip = ('data/source_files/',)
    with tarfile.open(tar, 'r', encoding='utf-8') as tf:
        members = [m for m in tf.getmembers() if not m.name.startswith(skip)]
        tf.extractall(SIM_REPO, members=members, filter='data')
    os.remove(tar)
    # start.bat：保留「裸 python 起 serve.py」形態，cd 指到模擬機自己的路徑。
    bat = os.path.join(SIM_REPO, 'flask_backend', 'start.bat')
    if os.path.isfile(bat):
        txt = open(bat, encoding='utf-8', errors='replace').read()
        # ★函式型 replacement：避免 re.sub 把 SIM_REPO 裡的反斜線（\a \s…）當成跳脫序列（實測踩過）。
        txt = re.sub(r'cd /d \S+', lambda m: 'cd /d "%s"' % SIM_REPO, txt, count=1)
        open(bat, 'w', encoding='utf-8').write(txt)
    for a in (['init', '-b', 'release'], ['config', 'user.email', 'd@l'], ['config', 'user.name', 'd'],
              ['add', '-A'], ['commit', '-m', 'sim deployed @%s' % DEPLOYED_COMMIT, '--no-verify']):
        assert run(['git', '-C', SIM_REPO] + a).returncode == 0, 'git %s 失敗' % a[0]
    os.makedirs(os.path.dirname(SIM_DB), exist_ok=True)
    shutil.copyfile(FIXTURE, SIM_DB)
    for suf in ('-shm', '-wal'):
        try:
            os.remove(SIM_DB + suf)
        except OSError:
            pass
    return (run(['git', '-C', SIM_REPO, 'rev-parse', 'HEAD']).stdout or '').strip()


def finish(*extra, **kw):
    cmd = [sys.executable, os.path.join(PACK, '_finish_129.py'),
           '--root', SIM_REPO, '--db', SIM_DB, '--remote', SIM_ORIGIN,
           '--branch', 'release', '--port', str(SIM_PORT),
           '--log', os.path.join(SIM, 'finrun.log')] + list(extra)
    return run(cmd, cwd=SIM, timeout=2400, env=sim_env(**kw.get('env', {})))


def http_health():
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/api/health' % SIM_PORT, timeout=15) as r:
            return r.status, r.read().decode('utf-8', 'replace')[:150]
    except Exception as e:
        return None, repr(e)


def cleanup_task():
    for tn in (DRILL_TASK, DRILL_NIGHTLY_TASK):
        subprocess.run(['schtasks', '/delete', '/tn', tn, '/f'],
                       capture_output=True, encoding='utf-8', errors='replace')


def main():
    emit('=' * 74)
    emit('test_finish_129_drill — 收官包驗收（鏡像 129：9c1e8e6 → FIX_SHA + 備份排程 + 更新鍵 200）')
    emit('=' * 74)
    if run(['git', '--version']).returncode != 0:
        emit('[X] 無 git'); return 1
    if not os.path.isfile(FIXTURE):
        emit('[X] 找不到 fixture：%s（本機才有；R21 換機視同未測）' % FIXTURE); return 1
    dep.stop_service(SIM_PORT, timeout=10)
    cleanup_task()

    fixsha = fix_sha()
    emit('FIX_SHA（本分支 tip）＝ %s　　隔離 port ＝ %d' % (fixsha, SIM_PORT))
    build_sim_origin(fixsha)
    anchor = build_sim_repo()

    try:
        # ── 演練 1：整包真跑（雙擊姿勢＝直接跑 _finish_129，一條命令全自動）──
        emit(''); emit('── 演練 1：整包真跑（起點 9c1e8e6 → 橋到 FIX_SHA）' + '─' * 18)
        pre = dep.fingerprint(SIM_DB)
        dep_blob = (run(['git', '-C', ROOT, 'rev-parse', '%s:flask_backend/app.py' % DEPLOYED_COMMIT]).stdout or '').strip()
        sim_blob = (run(['git', '-C', SIM_REPO, 'rev-parse', 'HEAD:flask_backend/app.py']).stdout or '').strip()
        check('演練1 前提：起點內容真的是已部署的 9c1e8e6（比 blob 指紋，非 commit sha）',
              bool(dep_blob) and dep_blob == sim_blob, 'app.py blob=%s' % sim_blob[:10])
        check('演練1 前提：進場前 port %d 沒人聽' % SIM_PORT, not dep.port_alive(SIM_PORT))

        p = finish()
        emit((p.stdout or '')[-3200:])
        deployed = p.returncode in (0, 3)
        check('演練1 收官本身成功（三態 0/3；1 才是失敗）', deployed, 'exit %s' % p.returncode)
        head = (run(['git', '-C', SIM_REPO, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()
        check('演練1 程式碼已橋到 FIX_SHA（已修版）', head == fixsha, 'HEAD=%s FIX_SHA=%s' % (head, fixsha))
        st, body = http_health()
        check('演練1 健康頁真 HTTP 200（隔離 port %d）' % SIM_PORT, st == 200, 'status=%s' % st)
        check('演練1 零損失：跑完前後指紋相同', dep.same_fp(pre, dep.fingerprint(SIM_DB)),
              dep.fp_str(dep.fingerprint(SIM_DB)))

        # ── 殘項③① 實證：更新鍵真 HTTP → 已是最新／200 ──
        out = p.stdout or ''
        check('演練1 殘項① 更新鍵路徑：真 HTTP 打 /api/system/update → 已是最新／200',
              'reason=already_current' in out or '已是最新' in out,
              [ln.strip()[:100] for ln in out.splitlines() if 'reason=' in ln or '已是最新' in ln][:1])

        # ── 殘項③ 每日備份 schtask 註冊+驗證（drill 名）──
        q = subprocess.run(['schtasks', '/query', '/tn', DRILL_TASK, '/fo', 'list', '/v'],
                           capture_output=True, encoding='utf-8', errors='replace')
        check('演練1 殘項③ 備份 schtask 真的註冊上去（schtasks /query rc=0）', q.returncode == 0,
              'rc=%s' % q.returncode)
        check('演練1 殘項③ schtask 指向 atlas_backup_task.bat', 'atlas_backup_task.bat' in (q.stdout or ''))

        # ── D-48：每晚自動更新 schtask 註冊+驗證（drill 名；/ru 現用戶、非 SYSTEM）──
        # 用 /xml（locale-independent；繁中 Windows 的 /fo list 標籤會是 cp950 中文）驗 UserId/LogonType。
        qn = subprocess.run(['schtasks', '/query', '/tn', DRILL_NIGHTLY_TASK, '/xml', 'ONE'],
                            capture_output=True, encoding='utf-8', errors='replace')
        qx = qn.stdout or ''
        import re as _re48
        uid48 = (_re48.search(r'<UserId>\s*(.*?)\s*</UserId>', qx, _re48.I | _re48.S) or [None, ''])
        uid48 = uid48.group(1).strip() if hasattr(uid48, 'group') else ''
        check('演練1 D-48 每晚更新 schtask 真的註冊上去（schtasks /query rc=0）', qn.returncode == 0,
              'rc=%s' % qn.returncode)
        check('演練1 D-48 schtask 指向 nightly_update.bat', 'nightly_update.bat' in qx)
        check('演練1 D-48 schtask 執行身分非 SYSTEM（認證根治：以現場使用者跑）',
              bool(uid48) and 'S-1-5-18' not in uid48.upper() and 'SYSTEM' not in uid48.upper(),
              'UserId=%s' % (uid48 or '(空)'))
        check('演練1 D-48 schtask LogonType=InteractiveToken（/it：免存密碼、用現場使用者權杖取 GCM 憑證）',
              'InteractiveToken' in qx)
        check('演練1 收官畫面出現 [OK]', '[OK]' in out)

        # ── 演練 2：單型性 —— 再跑一次整包 ──
        emit(''); emit('── 演練 2：單型性（同一台再跑一次整包）' + '─' * 26)
        pre2 = dep.fingerprint(SIM_DB)
        p2 = finish()
        out2 = p2.stdout or ''
        if p2.returncode not in (0, 3):
            emit(out2[-2000:])
        check('演練2 第二次收官仍成功（三態 0/3）', p2.returncode in (0, 3), 'exit %s' % p2.returncode)
        head2 = (run(['git', '-C', SIM_REPO, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()
        check('演練2 HEAD 不變（仍 FIX_SHA → 單型冪等）', head2 == fixsha, 'HEAD=%s' % head2)
        check('演練2 分支橋 no-op', '已在目標狀態 → no-op' in out2 or 'no-op' in out2)
        check('演練2 schtask 單型 /f 重註冊仍成功（無重複、無錯）', 'S-1 註冊 schtask' in out2)
        check('演練2 重跑零損失', dep.same_fp(pre2, dep.fingerprint(SIM_DB)))
        check('演練2 重跑後健康頁仍 200', http_health()[0] == 200)

        # ── 演練 3：殘項② 無憑證 → 乾淨失敗零彈窗（不掛起）──
        emit(''); emit('── 演練 3：殘項② git 非互動（origin 指到取不到的遠端 → 乾淨非 0、不彈窗、不掛起）' + '─' * 2)
        # 直接對已修的 release_gate._git 打一個取不到的遠端，斷言乾淨非 0 且**在合理時間內**返回（沒掛在彈窗上）。
        probe = ('import sys,time; sys.path.insert(0, r"%s");'
                 'import release_gate as rg; rg.ROOT=r"%s";'
                 't=time.time();'
                 'rc,_,err=rg._git(["ls-remote","https://github.com/Jimforsmartpn/DOES_NOT_EXIST_pn.git"]);'
                 'print("RC",rc);print("SECS",round(time.time()-t,1));print("ERR",err[:80])'
                 % (os.path.join(SIM_REPO, 'flask_backend'), SIM_REPO))
        pr = subprocess.run([sys.executable, '-c', probe], capture_output=True, encoding='utf-8',
                            errors='replace', timeout=90, env=sim_env())
        po = (pr.stdout or '') + (pr.stderr or '')
        m_rc = re.search(r'RC (\S+)', po)
        m_s = re.search(r'SECS (\S+)', po)
        check('演練3 殘項② 無憑證/取不到遠端 → _git 乾淨回非 0（fail-closed；不掛起彈窗）',
              bool(m_rc) and m_rc.group(1) not in ('0',), po.strip()[-160:])
        check('演練3 殘項② 在合理時間內返回（<60s，證明沒掛在 GCM 彈窗上）',
              bool(m_s) and float(m_s.group(1)) < 60, 'secs=%s' % (m_s.group(1) if m_s else '?'))

    finally:
        dep.stop_service(SIM_PORT, timeout=10)
        cleanup_task()

    reds = [n for n, ok, _ in RESULTS if not ok]
    emit('=' * 74)
    emit('%d 綠 / %d 紅' % (sum(1 for _, ok, _ in RESULTS if ok), len(reds)))
    for n in reds:
        emit('  [RED] ' + n)
    emit('=' * 74)
    return 0 if not reds else 1


if __name__ == '__main__':
    sys.exit(main())
