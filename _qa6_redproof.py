# -*- coding: utf-8 -*-
r"""Q-A 第 6 項 紅向實證：把每一條修復**實體抽掉**，證明斷言真的會轉紅。

為什麼要有這個檔（R6／CLAUDE.md 坑 2、坑 3）：
  · 「斷言若從未紅過，它可能根本沒在測東西」——綠燈不構成證據。
  · 「假紅同樣有害」——所以每一輪抽掉之後都要**還原並 sha256 複驗**，
    證明我不是把斷言調成永遠綠燈、也不是把檔案改壞了留在現場。

跑法：`python _qa6_redproof.py`（唯讀於 git：改完一定還原）
每一輪：備份 → 抽掉修復 → 跑 test_qa6_three_fixes.py → 斷言**指定的那幾條**轉紅
        → 從備份還原 → sha256 與抽掉前逐位元相同。
"""
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF            # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []
BASE = {}
FB = os.path.join(ROOT, 'flask_backend')
APP = os.path.join(FB, 'app.py')
DBF = os.path.join(FB, 'database.py')
TEST = os.path.join(FB, 'tests', 'test_qa6_three_fixes.py')
R = []


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest().upper()


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def run_test():
    """跑驗收檔，回 (exit_code, 轉紅的斷言代號集合)。"""
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    p = subprocess.run([sys.executable, TEST], cwd=ROOT, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.stdout.decode('utf-8', 'replace')
    reds = set(re.findall(r'\[紅\]\s+([A-Z]+-\d+[a-z]?)', out))
    return p.returncode, reds, out


def rows_of(out, ids):
    """紅向框架行為層:被測斷言 id 的 [(id, ok, 該斷言印出的實得)](got = 驗收檔印出的產品實得值)。"""
    res = []
    for ln in (out or '').splitlines():
        m = re.match(r'\s*\[(綠|紅)\]\s+([A-Z]+-\d+[a-z]?)\s+(.*)$', ln)
        if m and m.group(2) in ids:
            res.append((m.group(2), m.group(1) == '綠', m.group(3).split('<-', 1)[-1].strip()))
    return res


MECH = {}


def mutate(path, old, new, label):
    src = io.open(path, encoding='utf-8').read()
    try:
        broken = RF.replace_once(src, old, new)          # 機制層:錨點恰好一處、換了要變
    except RF.RedInvalid as ex:
        print('  [X] 抽不掉：`%s` 在 %s 命中 %d 次（期望剛好 1 次）'
              % (label, os.path.basename(path), src.count(old)))
        MECH[label] = str(ex)
        return False
    io.open(path, 'w', encoding='utf-8', newline='').write(broken)
    return True


def round_(name, path, old, new, want_red):
    """一輪紅向：抽掉 → 必紅（且紅在指定的斷言上）→ 還原 → sha256 相同。"""
    print('\n' + '─' * 92)
    print('紅向 %s' % name)
    print('─' * 92)
    before = sha(path)
    bak = path + '.redproof.bak'
    shutil.copy2(path, bak)
    try:
        if not mutate(path, old, new, name):
            ck('%s 抽得掉（前提）' % name, False)
            VERDICTS.append(RF.judge(name, sorted(want_red), BASE, [], MECH.get(name)))
            return
        ck('%s 抽得掉（前提：命中剛好 1 處）' % name, True)
        code, reds, out = run_test()
        VERDICTS.append(RF.judge(name, sorted(want_red), BASE, rows_of(out, want_red)))
        ck('%s ★抽掉後整檔轉紅（exit != 0）' % name, code != 0, 'exit=%d' % code)
        hit = want_red & reds
        ck('%s ★紅在該紅的地方：%s' % (name, '／'.join(sorted(want_red))),
           want_red <= reds,
           '實得轉紅 %s；缺 %s' % (sorted(reds) or '無',
                                 sorted(want_red - reds) or '無'))
    finally:
        shutil.copy2(bak, path)
        os.remove(bak)
    after = sha(path)
    ck('%s 還原後 sha256 逐位元相同（不是把斷言調成永遠綠、也沒把檔案留壞）' % name,
       before == after, '%s → %s' % (before[:16], after[:16]))


def main():
    print('=' * 92)
    print('Q-A 第 6 項 紅向實證（抽掉修復 → 必紅 → 還原 → sha256 複驗）')
    print('=' * 92)

    # 前提：沒動任何東西時本來就是全綠，否則以下每一輪都是空測
    code, reds, out = run_test()
    ck('前提 未抽任何東西時 test_qa6_three_fixes 全綠',
       code == 0 and not reds, 'exit=%d 紅=%s' % (code, sorted(reds) or '無'))
    BASE.update(RF.observations(rows_of(out, {'P-2', 'P-2b', 'P-3', 'P-7', 'P-7b', 'T-1', 'T-2', 'T-3', 'U-3'})))
    if code != 0:
        # 紅向框架:原本前提不全綠就整批不跑;改成照跑,由 judge 逐條比對觀測值判(前提紅照樣記紅、exit 照樣非 0)
        print('\n★前提不成立(照記紅);紅向框架照跑,逐條由觀測值判。')

    # ① 抽掉 PUT 的分派閘 → editor 又存得進別人的 Model
    round_('①-a 抽掉 ie_row PUT 的分派閘', APP,
           """    # ★F-032：角色對了還不夠，還要**這個 Model 有派給你**（見 `_require_model_assigned`）。
    err = _require_model_assigned(model_id)
    if err: return err
""", '', {'P-2', 'P-2b'})

    # ①-b 抽掉 DELETE 的分派閘 → 刪別人的道
    round_('①-b 抽掉 ie_row DELETE 的分派閘', APP,
           """    # ★F-032：刪道比改格更嚴重，同樣要驗分派（見 `_require_model_assigned`）。
    err = _require_model_assigned(model_id)
    if err: return err
""", '', {'P-3'})

    # ①-c 把 fail-closed 改成 fail-open（最陰險的那種：看起來還有閘，其實查不到就放行）
    round_('①-c 把 user_is_assigned_model 的 fail-closed 改成 fail-open', DBF,
           """        if not hids:
            return False""",
           """        if not hids:
            return True""", {'P-7', 'P-7b'})

    # ② 抽掉 zone_rollup 裡 post 欄群進理論人數那一段（F-047 的病）
    round_('② 抽掉 post 欄群進理論人數（F-047）', DBF,
           """            if sv is not None:
                ie_sec += float(sv)
                theory += float(sv) / div
                has_theory = True""",
           """            if sv is not None:
                ie_sec += float(sv)""", {'T-1', 'T-2'})

    # ③ 讓 list_ie_models 退回「不帶 segment/zone」的舊算法（本輪抓到的那個病）
    round_('③ list_ie_models 退回不帶 segment/zone 的舊算法', DBF,
           # E2 修理(2026-10-17):錨點跟著產品碼走 —— C-918 之後這一行多帶 groups=(換行接續),舊錨點 0 次
           """                roll = zone_rollup(zrows, k[1], k[2], z,
                                   groups=_gmap.get((k[0], k[1], k[2], z)))""",
           """                roll = zone_rollup(zrows, k[1], k[2], '__NO_SUCH_ZONE__',
                                   groups=_gmap.get((k[0], k[1], k[2], z)))""",
           {'T-2', 'T-3'})

    # ④ 故意種一條反斜線路由 → U-3 機械守衛必須抓到
    round_('④ 故意種一條反斜線路由（守衛 U-3 必須抓到）', APP,
           """@app.route('/api/health', methods=['GET'])""",
           """@app.route('\\\\api\\\\qa6_redproof_bad', methods=['GET'])
def _qa6_redproof_bad():
    return jsonify({'ok': True})

@app.route('/api/health', methods=['GET'])""", {'U-3'})

    g = sum(1 for _, o in R if o); b = len(R) - g
    print('\n' + '=' * 92)
    print('紅向實證結果： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 92)
    for v in VERDICTS:
        print(v.line())
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if (b == 0 and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
