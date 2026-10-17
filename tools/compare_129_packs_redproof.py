# -*- coding: utf-8 -*-
"""compare_129_packs_redproof.py — 對「刪包前的逐項對照器」做**紅向實證**。

★為什麼一定要有這一支（稽核 2026-07-24 判 A3 紅，判得對）：
  `compare_129_packs.py` 說「10/10 綠 → 可以刪 finish_129」。但**沒有人證明過它會紅**——
  一個從未紅過的比對器，可能根本沒在比對東西，而它的結論是「可以刪掉一個包」。
  **綠燈不等於證據**（R6）。本檔用**真的把能力拿掉**的方式證明它有牙。

做什麼（全在**拋棄式副本**上；repo 內兩個包一個位元都不碰）：
  1. 從 git 歷史把**已刪除的 `finish_129/`** 取回到暫存 OLD（`git show <sha>:finish_129/...`）
  2. 把現行 `deploy_129/` 複製到暫存 NEW，然後**動手拿掉一項能力**（四種破壞，逐一驗）：
       D1 移除 `Pack.register_nightly_schtask`（主鏈少一步）      → F2 必紅
       D2 把 `deploy_129.bat` 的 `exit /b 4` 拿掉（少一個退出碼）  → F3-1 必紅
       D3 刪掉一個 wheel                                          → F4 必紅
       D4 把 .bat 換成裸 LF                                       → F3-3 必紅
  3. 每一種破壞都必須讓比對器**判紅**；全部還原後再跑一次必須**回綠**（證明不是永遠紅）。

跑法：python tools/compare_129_packs_redproof.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CMP = os.path.join(ROOT, 'tools', 'compare_129_packs.py')
R = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []


def rows_of(out, prefix):
    """紅向框架行為層(壞輸入式):比對器對被測項(id 以 prefix 開頭)印出的整行 = 觀測值。"""
    res = []
    for ln in (out or '').splitlines():
        m = re.match(r'\s*\[(OK|RED)\] (\S+)', ln)
        if m and m.group(2).startswith(prefix):
            res.append((prefix, m.group(1) == 'OK', ln.strip()))
    return res


def judge(name, prefix, base_out, red_out, mech=None):
    VERDICTS.append(RF.judge(name, prefix, RF.observations(rows_of(base_out, prefix)),
                             rows_of(red_out, prefix) if mech is None else [], mech))


def bswap(raw, old, new):
    """位元組版 replace_once(機制層):錨點恰好一處、換了要變;否則丟 RedInvalid。"""
    n = raw.count(old)
    if n != 1:
        raise RF.RedInvalid('破壞沒下成功:錨點出現 %d 次(要恰好 1 次)「%r」' % (n, old[:60]))
    return raw.replace(old, new)


def check(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[OK]' if ok else '[RED]', name, ('　— %s' % detail) if detail else ''))
    return bool(ok)


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace',
                          timeout=600, cwd=ROOT, **kw)


def last_sha_with_finish():
    """找**最後一顆還有 finish_129/ 的 commit**（機械找，不寫死 sha）。"""
    p = run(['git', 'log', '--format=%H', '--', 'finish_129/_finish_129.py'])
    for sha in (p.stdout or '').split():
        if run(['git', 'cat-file', '-e', '%s:finish_129/_finish_129.py' % sha]).returncode == 0:
            return sha
    return None


def restore_old(sha, dest):
    """從 git 歷史把 finish_129/ 還原到 dest（唯讀取出，不動工作樹）。"""
    os.makedirs(os.path.join(dest, 'wheels'), exist_ok=True)
    files = [x for x in (run(['git', 'ls-tree', '-r', '--name-only', sha, '--',
                              'finish_129']).stdout or '').splitlines() if x.strip()]
    for f in files:
        out = os.path.join(dest, os.path.relpath(f, 'finish_129'))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        p = subprocess.run(['git', 'show', '%s:%s' % (sha, f)], cwd=ROOT,
                           capture_output=True, timeout=600)
        with open(out, 'wb') as fh:
            fh.write(p.stdout)
    return len(files)


def run_cmp(old, new, old_drill=None, new_drill=None):
    env = dict(os.environ)
    env['PACKCMP_OLD'] = old
    env['PACKCMP_NEW'] = new
    if old_drill:
        env['PACKCMP_OLDDRILL'] = old_drill
    if new_drill:
        env['PACKCMP_NEWDRILL'] = new_drill
    env['PYTHONIOENCODING'] = 'utf-8'
    p = run([sys.executable, CMP], env=env)
    out = (p.stdout or '') + (p.stderr or '')
    reds = re.findall(r'\[RED\] (\S+)', out)
    return p.returncode, reds, out


def main():
    print('=' * 74)
    print('compare_129_packs_redproof — 證明「刪包前的比對器」真的會紅（稽核 A3）')
    print('=' * 74)
    sha = last_sha_with_finish()
    check('前提：從 git 歷史找得到最後一顆帶 finish_129/ 的 commit（不寫死 sha）', bool(sha),
          'sha=%s' % (sha[:12] if sha else '(無)'))
    if not sha:
        return 1
    tmp = tempfile.mkdtemp(prefix='packcmp_')
    old, new = os.path.join(tmp, 'old'), os.path.join(tmp, 'new')
    try:
        n = restore_old(sha, old)
        check('前提：舊包已從歷史還原到拋棄式副本（%d 檔）' % n, n >= 20, old)
        shutil.copytree(os.path.join(ROOT, 'deploy_129'), new,
                        ignore=shutil.ignore_patterns('__pycache__', '*.log', 'MANIFEST.json'))
        rc, reds, out = run_cmp(old, new)
        BASE_OUT = out
        check('基準：未破壞時比對器全綠（否則後面的紅分不出是誰造成的）', rc == 0 and not reds,
              'rc=%s reds=%s' % (rc, reds))

        # ── D1 主鏈少一步 → F2 必紅 ──────────────────────────────────────
        pm = os.path.join(new, '_pack_main.py')
        src = open(pm, encoding='utf-8').read()
        try:
            broke = RF.replace_once(src, '    def register_nightly_schtask(self):',
                                    '    def _removed_register_nightly_schtask(self):')
            mech = None
        except RF.RedInvalid as ex:
            broke, mech = src, str(ex)
        open(pm, 'w', encoding='utf-8').write(broke)
        rc, reds, out = run_cmp(old, new)
        judge('D1 主鏈拿掉 register_nightly_schtask', 'F2', BASE_OUT, out, mech)
        check('★紅向 D1：把 `register_nightly_schtask` 從主鏈拿掉 → **F2 必紅**',
              rc != 0 and any(x.startswith('F2') for x in reds), 'reds=%s' % reds)
        open(pm, 'w', encoding='utf-8').write(src)

        # ── D2 少一個退出碼 → F3-1 必紅 ─────────────────────────────────
        bat = os.path.join(new, 'deploy_129.bat')
        braw = open(bat, 'rb').read()
        try:
            open(bat, 'wb').write(bswap(braw, b'exit /b 4', b'exit /b 3'))
            mech = None
        except RF.RedInvalid as ex:
            mech = str(ex)
        rc, reds, out = run_cmp(old, new)
        judge('D2 拿掉退出碼 4', 'F3-4', BASE_OUT, out, mech)
        # ★這一條的第一版期望寫成「F3-1 必紅」——**跑出來是綠的**，而那不是紅向失敗，
        #   是它**抓到了比對器真正的缺口**：F3-1 只驗「舊包有的新包都有」，
        #   而退出碼 4 是**新包自己新增的**，拿掉它舊包不會少任何東西 → 一聲不吭。
        #   → 因此新增 F3-4（新增能力的存在性斷言），本條改驗 F3-4。**紅向逼出了一條真斷言。**
        check('★紅向 D2：拿掉退出碼 4（憑證缺席專用）→ **F3-4 必紅**（新增能力的存在性）',
              rc != 0 and any(x.startswith('F3-4') for x in reds), 'reds=%s' % reds)
        open(bat, 'wb').write(braw)

        # ── D3 少一個 wheel → F4 必紅 ───────────────────────────────────
        wdir = os.path.join(new, 'wheels')
        victim = sorted(x for x in os.listdir(wdir) if x.endswith('.whl'))[0]
        vbytes = open(os.path.join(wdir, victim), 'rb').read()
        os.remove(os.path.join(wdir, victim))
        rc, reds, out = run_cmp(old, new)
        judge('D3 刪掉一個 wheel', 'F4', BASE_OUT, out,
              None if not os.path.exists(os.path.join(wdir, victim)) else 'wheel 沒刪掉')
        check('★紅向 D3：刪掉一個離線 wheel → **F4 必紅**（現場離線裝得起來靠的就是這些位元）',
              rc != 0 and any(x.startswith('F4') for x in reds), 'reds=%s' % reds)
        open(os.path.join(wdir, victim), 'wb').write(vbytes)

        # ── D4 .bat 變成裸 LF → F3-3 必紅 ───────────────────────────────
        lf = braw.replace(b'\r\n', b'\n')
        open(bat, 'wb').write(lf)
        rc, reds, out = run_cmp(old, new)
        judge('D4 .bat 換成裸 LF', 'F3-3', BASE_OUT, out, None if lf != braw else '換完位元組沒變(本來就沒有 CRLF)')
        check('★紅向 D4：把 .bat 換成裸 LF（cmd 會把 goto 吃壞）→ **F3-3 必紅**',
              rc != 0 and any(x.startswith('F3-3') for x in reds), 'reds=%s' % reds)
        open(bat, 'wb').write(braw)

        # ── D5 F6：**刪掉 22 條閘門斷言的唯一憑據**，它自己必須會紅 ─────────
        #   ★稽核 2026-07-24 第三輪判紅（判得對）：F6 說「舊閘門 22 條斷言逐條涵蓋、未涵蓋 0 條」，
        #     而**它從未紅過**——那正是 R6 說的「斷言若從未紅過，它可能根本沒在測東西」，
        #     何況本檔 D2 才剛證明過這個比對器會對某些缺口一聲不吭。
        #   做法：把**新閘門的拋棄式副本**裡某一條被涵蓋的斷言字樣改掉（模擬「涵蓋不見了」），
        #     F6 必須判紅**並指名未涵蓋條目**；還原後回綠。
        old_drill_src = os.path.join(ROOT, 'test_deploy_129_pack_drill.py')
        od = os.path.join(tmp, 'old_drill.py')
        nd = os.path.join(tmp, 'new_drill.py')
        # 舊閘門檔同樣從歷史取回（它已被刪除）
        p = subprocess.run(['git', 'show', '%s:test_finish_129_drill.py' % sha], cwd=ROOT,
                           capture_output=True, timeout=600)
        open(od, 'wb').write(p.stdout)
        shutil.copyfile(old_drill_src, nd)
        rc, reds, out = run_cmp(old, new, od, nd)
        F6_BASE = out
        check('★F6 基準：拋棄式副本上，F6 應為綠（22 條逐條涵蓋）', rc == 0 and not reds,
              'rc=%s reds=%s' % (rc, reds))
        nsrc = open(nd, encoding='utf-8').read()
        victim = '每日備份排程真的註冊上'
        check('★D5 前提：新閘門副本裡確實有那條被涵蓋的斷言（否則這條紅向測了個空）',
              victim in nsrc, '目標字樣=%s' % victim)
        try:
            open(nd, 'w', encoding='utf-8').write(RF.replace_once(nsrc, victim, '（本條已被移除，模擬涵蓋消失）'))
            mech = None
        except RF.RedInvalid as ex:
            mech = str(ex)
        rc, reds, out = run_cmp(old, new, od, nd)
        judge('D5 新閘門拿掉一條涵蓋斷言', 'F6', F6_BASE, out, mech)
        named = ('備份 schtask' in out) or ('未涵蓋' in out)
        check('★紅向 D5：把新閘門的一條涵蓋斷言拿掉 → **F6 必紅且指名未涵蓋條目**',
              rc != 0 and any(x.startswith('F6') for x in reds) and named,
              'reds=%s　有指名=%s' % (reds, named))
        open(nd, 'w', encoding='utf-8').write(nsrc)
        rc, reds, out = run_cmp(old, new, od, nd)
        check('★D5 還原後 F6 回綠（證明 F6 不是「調成永遠紅」）', rc == 0 and not reds,
              'rc=%s reds=%s' % (rc, reds))

        # ── 全部還原 → 必須回綠（證明不是永遠紅）──────────────────────
        rc, reds, out = run_cmp(old, new)
        check('★還原後回綠（證明比對器不是「調成永遠紅」）', rc == 0 and not reds,
              'rc=%s reds=%s' % (rc, reds))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    reds = [n for n, ok in R if not ok]
    print('')
    print('=' * 74)
    for n in reds:
        print('  [RED] ' + n)
    print('%d 綠 / %d 紅' % (len(R) - len(reds), len(reds)))
    print('=' * 74)
    for v in VERDICTS:
        print(v.line())
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if (not reds and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
