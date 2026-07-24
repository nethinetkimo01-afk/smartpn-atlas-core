# -*- coding: utf-8 -*-
"""test_d48_nightly_drill.py — D-48 每晚自動更新的驗收閘門：鏡像 129、四場景真跑（D-46 姿勢）。

★延用既有安全鏈，不重建：本 drill 只是「把 nightly_update.py 放到鏡像 129 上真跑四種現場情境」。
  安全邏輯（發佈閘/備份/回滾/健康頁）全部由 nightly_update 呼叫既有模組完成，本 drill 只斷言結果。

四場景（D-46 鏡像真模擬、隔離 port、前景獨佔）：
  ① 排程觸發更新   ：鏡像現場在**核可版前一顆** → nightly 走安全鏈 → 部署到已核可 release
                     → 健康頁 200 + 自檢頁記 success + 資料零損失 +（員工帳號經 HTTP）看得到自檢頁。
  ② 更新中斷電     ：a) migrate 強制失敗 → reversible_update 自動回滾 → DB 完好、服務起回舊版、自檢記 failed。
                     b) **migrate 途中硬砍**（literal 斷電）→ 冪等重跑（already_current 自癒）→ DB 完好、服務起得來、自檢記結果。
  ③ 憑證缺席       ：origin 指向取不到的私有 repo → check_release fetch 失敗 → **乾淨非 0、零彈窗、<60s**、
                     自檢記 failed、**現場服務不受影響**（仍 200）。
  ④ 已最新 no-op   ：現場已在核可版 → already_current → 排程不動（服務/HEAD 未觸碰）+ 自檢記 no-op。

跑法：set ATLAS_DRILL=1 & python test_d48_nightly_drill.py　（前景獨佔；背景會被殺、兩輪並跑互殺）
★環境（R21）：本 drill 用**合成 DB**（schema.sql+migrate+烙印 production+種列），跨機可攜、零真資料。
  隔離 port 5790（≠5000／≠5788 finish／≠5799 deploy）。fixture／sim repo 全在 repo 外的 D:\atlas_nsim129。
"""
import json
import os
import shutil
import socket
import sqlite3
import stat
import subprocess
import sys
import time
import urllib.request
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))       # 工作區（含未部署的 D-48 碼＝FIX_SHA 的來源）
WT_FB = os.path.join(ROOT, 'flask_backend')
sys.path.insert(0, os.path.join(ROOT, 'deploy_129'))   # finish_129 已退役（中樞裁定 2026-07-24#2）
import _deploy_129 as dep  # noqa: E402  借用 fingerprint/port/stop_service 等助手

SIM_PORT = int(os.environ.get('ATLAS_ND_PORT') or '5790')
assert SIM_PORT not in (5000, 5788, 5799), '演練禁用這些 port'
SIM = os.environ.get('ATLAS_ND_DIR') or ('D:' + os.sep + 'atlas_nsim129')
SIM_ORIGIN = os.path.join(SIM, 'origin.git')
SIM_REPO = os.path.join(SIM, 'smartpn-core')
SIM_FB = os.path.join(SIM_REPO, 'flask_backend')
SIM_DB = os.path.join(SIM_FB, 'data', 'atlas.db')
SIM_SELFCHECK = os.path.join(SIM_FB, 'data', 'nightly_selfcheck.json')
FIXTURE = os.path.join(SIM, 'fixture.db')
HEALTH = 'http://127.0.0.1:%d/api/health' % SIM_PORT
BADREMOTE = 'https://github.com/Jimforsmartpn/DOES_NOT_EXIST_d48.git'

RESULTS = []


def emit(m=''):
    dep._emit(m)


def check(name, ok, detail=''):
    RESULTS.append((name, bool(ok), detail))
    emit('  %s %s%s' % ('[OK]' if ok else '[RED]', name, ('　— %s' % detail) if detail else ''))
    return bool(ok)


def run(cmd, cwd=None, timeout=900, env=None):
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


def stamp():
    return datetime.now().strftime('%Y%m%d_%H%M%S_%f')


def sim_env(**extra):
    e = dict(os.environ)
    e['ATLAS_DRILL'] = '1'
    e.pop('ATLAS_DB', None)
    e.pop('SKIP_SCHEMA_GUARD', None)
    e.update(extra)
    return e


def fix_sha():
    return (run(['git', '-C', ROOT, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()


# ── 合成 fixture（schema.sql + migrate + 烙印 production + 種 ie_process 列）──────

def build_fixture():
    os.makedirs(os.path.dirname(FIXTURE), exist_ok=True)
    for p in (FIXTURE, FIXTURE + '-shm', FIXTURE + '-wal'):
        try:
            os.remove(p)
        except OSError:
            pass
    # 用**工作區的** schema.sql + migrate 建（＝FIX_SHA 期望 schema），確保開機守門會過。
    build = (
        'import os,sqlite3,importlib.util,sys;'
        'base=r"%s";sys.path.insert(0,base);'
        'c=sqlite3.connect(r"%s");'
        'c.executescript(open(os.path.join(base,"schema.sql"),encoding="utf-8").read());c.commit();'
        'import migrate as m;m.apply_all(c,verbose=False);c.commit();'
        # 種 3 列 ie_process（NOT NULL：header_id/art/segment/zone；actual_operators 給實數）
        'c.executemany("INSERT INTO ie_process(header_id,art,segment,zone,actual_operators)'
        ' VALUES(?,?,?,?,?)",[(1,"ARTX","S1","Z1",4.0),(1,"ARTX","S1","Z1",3.5),(2,"ARTY","S2","Z2",2.0)]);'
        'c.commit();'
        'import db_identity as di;c.close();'
        'ok,msg=di.brand(r"%s","production");print("BRAND",ok,msg)'
        % (WT_FB, FIXTURE, FIXTURE))
    p = run([sys.executable, '-c', build], timeout=300)
    out = (p.stdout or '') + (p.stderr or '')
    assert 'BRAND True' in out, '合成 fixture 建置/烙印失敗：%s' % out.strip()[-400:]
    return dep.fingerprint(FIXTURE)


# ── 鏡像 origin（release=FIX_SHA；main 是一顆核可 FIX_SHA 的 commit，P-16）──────

def build_sim_origin(fixsha):
    rmtree_hard(SIM_ORIGIN)
    assert run(['git', 'clone', '--bare', ROOT, SIM_ORIGIN], timeout=900).returncode == 0, 'bare clone 失敗'
    wt = os.path.join(SIM, 'authoring')
    rmtree_hard(wt)
    assert run(['git', 'clone', SIM_ORIGIN, wt], timeout=900).returncode == 0, 'clone authoring 失敗'
    run(['git', '-C', wt, 'config', 'user.email', 'drill@local'])
    run(['git', '-C', wt, 'config', 'user.name', 'drill'])
    run(['git', '-C', wt, 'branch', '-f', 'release', fixsha])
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


def build_sim_repo(at_rev, origin_url=None):
    """鏡像現場：clone sim origin、checkout release、reset --hard 到 at_rev（＝現場當前版）。放合成 DB。"""
    dep.stop_service(SIM_PORT, timeout=10)
    rmtree_hard(SIM_REPO)
    assert run(['git', 'clone', SIM_ORIGIN, SIM_REPO], timeout=900).returncode == 0, 'clone sim repo 失敗'
    run(['git', '-C', SIM_REPO, 'config', 'user.email', 'd@l'])
    run(['git', '-C', SIM_REPO, 'config', 'user.name', 'd'])
    assert run(['git', '-C', SIM_REPO, 'checkout', '-B', 'release', 'origin/release']).returncode == 0
    assert run(['git', '-C', SIM_REPO, 'reset', '--hard', at_rev]).returncode == 0, 'reset 到 %s 失敗' % at_rev
    if origin_url:
        run(['git', '-C', SIM_REPO, 'remote', 'set-url', 'origin', origin_url])
    os.makedirs(os.path.dirname(SIM_DB), exist_ok=True)
    for p in (SIM_DB, SIM_DB + '-shm', SIM_DB + '-wal', SIM_SELFCHECK, SIM_SELFCHECK + '.hang'):
        try:
            os.remove(p)
        except OSError:
            pass
    shutil.copyfile(FIXTURE, SIM_DB)
    return (run(['git', '-C', SIM_REPO, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()


def sim_head():
    return (run(['git', '-C', SIM_REPO, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()


# ── 服務：起鏡像 serve.py（供「現場有服務在跑」的場景）────────────────────────

def start_sim_service(timeout=60):
    env = sim_env(ATLAS_DB=SIM_DB, ATLAS_PORT=str(SIM_PORT))
    logf = open(os.path.join(SIM, 'sim_serve.log'), 'a', encoding='utf-8', errors='replace')
    subprocess.Popen([sys.executable, os.path.join(SIM_FB, 'serve.py')], cwd=SIM_FB,
                     stdout=logf, stderr=subprocess.STDOUT, env=env)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if http_health()[0] == 200:
            return True
        time.sleep(1)
    return False


def http_health():
    try:
        with urllib.request.urlopen(HEALTH, timeout=8) as r:
            return r.status, r.read().decode('utf-8', 'replace')[:120]
    except Exception as e:
        return None, repr(e)


# ── 執行 nightly（從**工作區**跑，--root 指鏡像 repo；服務/git 皆指鏡像）────────

def run_nightly(extra=None, timeout=600):
    cmd = [sys.executable, os.path.join(WT_FB, 'nightly_update.py'), '--run',
           '--root', SIM_REPO, '--db', SIM_DB, '--branch', 'release',
           '--port', str(SIM_PORT), '--health-url', HEALTH,
           '--selfcheck', SIM_SELFCHECK, '--stamp', stamp()] + (extra or [])
    return run(cmd, cwd=WT_FB, timeout=timeout, env=sim_env())


def read_selfcheck():
    try:
        with open(SIM_SELFCHECK, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def latest_result():
    d = read_selfcheck() or {}
    return (d.get('latest') or {})


# ── 員工帳號經 HTTP 看自檢頁（證「員工/manager 可見」）──────────────────────────

def employee_can_see_selfcheck():
    """建一個最低權限（read_only＝員工）帳號 → HTTP 登入 → GET /api/system/selfcheck 200。
    read_only 看得到 → 更高權限（manager）必然看得到。用完刪帳號。回傳 (ok, detail)。"""
    import http.cookiejar
    import secrets
    user = 'd48_emp_probe'
    pw = secrets.token_urlsafe(18)
    mk = ('import sys;sys.path.insert(0,r"%s");import database as d;'
          'print("R:%%r" %% (d.create_user(%r,"D-48 自檢頁可見性探針","read_only",%r),))'
          % (SIM_FB, user, pw))
    c = run([sys.executable, '-c', mk], cwd=SIM_FB, timeout=120, env=sim_env(ATLAS_DB=SIM_DB))
    if "'ok': True" not in (c.stdout or ''):
        return False, '建員工帳號失敗：%s' % ((c.stdout or '') + (c.stderr or '')).strip()[-160:]
    try:
        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        req = urllib.request.Request('http://127.0.0.1:%d/api/login' % SIM_PORT,
                                     data=json.dumps({'username': user, 'password': pw}).encode(),
                                     headers={'Content-Type': 'application/json'}, method='POST')
        with opener.open(req, timeout=30) as r:
            if r.status != 200:
                return False, '員工登入非 200：%s' % r.status
        with opener.open('http://127.0.0.1:%d/api/system/selfcheck' % SIM_PORT, timeout=30) as r:
            body = json.loads(r.read().decode('utf-8', 'replace'))
            ok = r.status == 200 and body.get('ok') and (body.get('latest') or {}).get('result')
            return bool(ok), 'HTTP %s result=%s' % (r.status, (body.get('latest') or {}).get('result'))
    finally:
        rm = ('import sys;sys.path.insert(0,r"%s");import database as d;'
              'us=[u for u in d.list_users() if u["username"]==%r];'
              '[d.delete_user(u["id"]) for u in us]' % (SIM_FB, user))
        run([sys.executable, '-c', rm], cwd=SIM_FB, timeout=120, env=sim_env(ATLAS_DB=SIM_DB))


# ── 主 ───────────────────────────────────────────────────────────────────────

def main():
    emit('=' * 78)
    emit('test_d48_nightly_drill — D-48 每晚自動更新驗收（鏡像 129，四場景真跑）')
    emit('=' * 78)
    if run(['git', '--version']).returncode != 0:
        emit('[X] 無 git'); return 1
    dep.stop_service(SIM_PORT, timeout=10)

    fixsha = fix_sha()
    prev = (run(['git', '-C', ROOT, 'rev-parse', '--short', 'HEAD~1']).stdout or '').strip()
    emit('FIX_SHA（本分支 tip，含 D-48）＝ %s　前一顆（現場當前版）＝ %s　隔離 port ＝ %d'
         % (fixsha, prev, SIM_PORT))
    fp0 = build_fixture()
    emit('合成 fixture 指紋：%s' % dep.fp_str(fp0))
    build_sim_origin(fixsha)

    try:
        # ── 場景 ①：排程觸發更新 ────────────────────────────────────────────
        emit(''); emit('── 場景① 排程觸發更新（現場 %s → 核可版 %s）' % (prev, fixsha) + '─' * 12)
        anchor = build_sim_repo(prev)
        check('①前提：鏡像現場在核可版前一顆（HEAD=%s ≠ FIX_SHA=%s）' % (anchor, fixsha),
              anchor == prev and anchor != fixsha, 'HEAD=%s' % anchor)
        started = start_sim_service()
        check('①前提：現場舊版服務起得來（健康頁 200）', started, http_health()[1])
        pre = dep.fingerprint(SIM_DB)
        p = run_nightly()
        emit((p.stdout or '')[-1400:])
        check('①nightly 退出碼 0（更新成功）', p.returncode == 0, 'exit %s' % p.returncode)
        check('①程式碼已橋到核可版 FIX_SHA', sim_head() == fixsha, 'HEAD=%s' % sim_head())
        st, body = http_health()
        check('①健康頁真 HTTP 200（隔離 port %d）' % SIM_PORT, st == 200, 'status=%s' % st)
        lr = latest_result()
        check('①自檢頁記 success（版本/時間/結果齊）', lr.get('result') == 'success'
              and lr.get('time') and lr.get('local_commit'),
              'result=%s time=%s local=%s' % (lr.get('result'), lr.get('time'), lr.get('local_commit')))
        check('①自檢頁 local_commit == FIX_SHA', (lr.get('local_commit') or '') == fixsha,
              'local=%s' % lr.get('local_commit'))
        post = dep.fingerprint(SIM_DB)
        check('①資料零損失（更新前後指紋相同）', dep.same_fp(pre, post), dep.fp_str(post))
        eok, edet = employee_can_see_selfcheck()
        check('①員工帳號（read_only）經 HTTP 看得到自檢頁（→ manager 亦可見）', eok, edet)

        # ── 場景 ②a：更新中「migrate 失敗」→ reversible_update 自動回滾 ────────
        emit(''); emit('── 場景②a 更新中 migrate 失敗 → 自動回滾（DB 完好、起回舊版）' + '─' * 12)
        dep.stop_service(SIM_PORT, timeout=10)
        anchor = build_sim_repo(prev)
        start_sim_service()
        pre = dep.fingerprint(SIM_DB)
        p = run_nightly(extra=['--simulate', 'migratefail'])
        emit((p.stdout or '')[-1200:])
        check('②a nightly 退出碼 1（更新失敗、已回滾）', p.returncode == 1, 'exit %s' % p.returncode)
        check('②a 程式碼已回滾到現場當前版 %s' % prev, sim_head() == prev, 'HEAD=%s' % sim_head())
        post = dep.fingerprint(SIM_DB)
        check('②a DB 完好（回滾後指紋 == 更新前）', dep.same_fp(pre, post), dep.fp_str(post))
        check('②a 服務起得來（起回舊版，健康頁 200）', http_health()[0] == 200, http_health()[1])
        lr = latest_result()
        check('②a 自檢頁記 failed + rolled_back', lr.get('result') == 'failed' and lr.get('rolled_back'),
              'result=%s rolled_back=%s' % (lr.get('result'), lr.get('rolled_back')))

        # ── 場景 ②b：literal「migrate 途中斷電」→ 冪等重跑自癒 ─────────────────
        emit(''); emit('── 場景②b migrate 途中硬砍（斷電）→ 冪等重跑自癒' + '─' * 20)
        dep.stop_service(SIM_PORT, timeout=10)
        anchor = build_sim_repo(prev)
        start_sim_service()
        pre = dep.fingerprint(SIM_DB)
        try:
            os.remove(SIM_SELFCHECK + '.hang')
        except OSError:
            pass
        cmd = [sys.executable, os.path.join(WT_FB, 'nightly_update.py'), '--run',
               '--root', SIM_REPO, '--db', SIM_DB, '--branch', 'release',
               '--port', str(SIM_PORT), '--health-url', HEALTH,
               '--selfcheck', SIM_SELFCHECK, '--stamp', stamp(), '--simulate', 'hangmigrate:30']
        proc = subprocess.Popen(cmd, cwd=WT_FB, env=sim_env(),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # 等它真的進到 migrate 途中（hang marker 出現）才砍——保證砍在 migrate「途中」。
        hung = False
        deadline = time.time() + 40
        while time.time() < deadline:
            if os.path.isfile(SIM_SELFCHECK + '.hang'):
                hung = True
                break
            if proc.poll() is not None:
                break
            time.sleep(0.3)
        check('②b 真的進到 migrate 途中（hang marker 出現）才動手砍', hung, 'hung=%s' % hung)
        # 硬砍整棵進程樹（模擬斷電：不給它任何清理機會）。
        subprocess.run(['taskkill', '/PID', str(proc.pid), '/F', '/T'],
                       capture_output=True, encoding='utf-8', errors='replace')
        try:
            proc.wait(timeout=15)
        except Exception:
            pass
        killed_head = sim_head()
        killed_fp = dep.fingerprint(SIM_DB)
        check('②b 硬砍後 DB 內容未變（SQLite 未 commit 的交易整筆回滾）',
              dep.same_fp(pre, killed_fp), dep.fp_str(killed_fp))
        check('②b 硬砍後服務是停的（被 nightly 停在維護中＝斷電態）', not dep.port_alive(SIM_PORT))
        # 冪等重跑（＝隔天排程再觸發一次）。
        emit('  → 冪等重跑（隔天排程再觸發）…')
        p2 = run_nightly()
        emit((p2.stdout or '')[-1000:])
        check('②b 冪等重跑退出碼 0', p2.returncode == 0, 'exit %s' % p2.returncode)
        check('②b 重跑後服務起得來（健康頁 200）', http_health()[0] == 200, http_health()[1])
        check('②b 重跑後 DB 完好（指紋 == 斷電前）', dep.same_fp(pre, dep.fingerprint(SIM_DB)),
              dep.fp_str(dep.fingerprint(SIM_DB)))
        lr = latest_result()
        check('②b 自檢頁記結果（success/no-op 皆可，代表自癒收尾）',
              lr.get('result') in ('success', 'no-op'), 'result=%s' % lr.get('result'))

        # ── 場景 ③：憑證缺席 → 乾淨非 0、零彈窗、服務不受影響 ─────────────────
        emit(''); emit('── 場景③ 憑證缺席（origin 取不到）→ 乾淨失敗零彈窗' + '─' * 20)
        dep.stop_service(SIM_PORT, timeout=10)
        anchor = build_sim_repo(prev, origin_url=BADREMOTE)
        started = start_sim_service()
        check('③前提：現場服務在跑（健康頁 200）', started, http_health()[1])
        pre_head = sim_head()
        t0 = time.time()
        p = run_nightly(timeout=120)
        secs = time.time() - t0
        emit((p.stdout or '')[-900:])
        check('③退出碼非 0（乾淨失敗 fail-closed）', p.returncode != 0, 'exit %s' % p.returncode)
        check('③在合理時間內返回（<60s，證明沒掛在 GCM 彈窗上）', secs < 60, 'secs=%.1f' % secs)
        check('③現場服務不受影響（仍 200）', http_health()[0] == 200, http_health()[1])
        check('③HEAD 未被觸碰（一根手指都沒動）', sim_head() == pre_head, 'HEAD=%s' % sim_head())
        lr = latest_result()
        check('③自檢頁記 failed（reason 屬 fetch/gate 類）', lr.get('result') == 'failed'
              and ('fetch' in (lr.get('reason') or '') or 'gate' in (lr.get('reason') or '')
                   or 'branch' in (lr.get('reason') or '')),
              'result=%s reason=%s' % (lr.get('result'), lr.get('reason')))

        # ── 場景 ④：已最新 no-op ──────────────────────────────────────────────
        emit(''); emit('── 場景④ 已最新 no-op（現場＝核可版）→ 排程不動' + '─' * 22)
        dep.stop_service(SIM_PORT, timeout=10)
        anchor = build_sim_repo(fixsha)          # 現場已在 FIX_SHA＝核可版＝release
        check('④前提：現場已在核可版（HEAD=FIX_SHA=%s）' % fixsha, anchor == fixsha, 'HEAD=%s' % anchor)
        started = start_sim_service()
        check('④前提：現場服務在跑（健康頁 200）', started, http_health()[1])
        pre_head = sim_head()
        pre = dep.fingerprint(SIM_DB)
        p = run_nightly()
        emit((p.stdout or '')[-900:])
        check('④退出碼 0（no-op＝健康、無事）', p.returncode == 0, 'exit %s' % p.returncode)
        lr = latest_result()
        check('④check_release 判 already_current → 自檢頁記 no-op', lr.get('result') == 'no-op',
              'result=%s reason=%s' % (lr.get('result'), lr.get('reason')))
        check('④排程不動：HEAD 未變', sim_head() == pre_head, 'HEAD=%s' % sim_head())
        check('④排程不動：服務仍 200、資料指紋不變', http_health()[0] == 200
              and dep.same_fp(pre, dep.fingerprint(SIM_DB)), dep.fp_str(dep.fingerprint(SIM_DB)))

    finally:
        dep.stop_service(SIM_PORT, timeout=10)

    reds = [n for n, ok, _ in RESULTS if not ok]
    emit('=' * 78)
    emit('%d 綠 / %d 紅' % (sum(1 for _, ok, _ in RESULTS if ok), len(reds)))
    for n in reds:
        emit('  [RED] ' + n)
    emit('=' * 78)
    return 0 if not reds else 1


if __name__ == '__main__':
    sys.exit(main())
