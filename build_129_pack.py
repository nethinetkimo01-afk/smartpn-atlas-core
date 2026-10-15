# -*- coding: utf-8 -*-
"""build_129_pack.py — 依**現行核可 release** 重建 ME129 雙擊包（產生式，D-42）。

★為什麼是「產生式」而不是手維一份桌面資料夾（這條是規則不是偏好）：
  D-42／R25「同一個事實只准一份權威表述」。桌面上那包和 repo 裡那包是同一個事實的兩份表述，
  手維必有一份先腐爛——而**先腐爛的那份就是下一個紙上矛盾**（實得：桌面 finish_129 與 repo
  deploy_129 曾同時存在、能力不同、誰新誰舊只能靠記憶）。
  → 桌面包一律**由本腳本產生**，並在 `MANIFEST.json` 裡刻上：目標核可版、來源 commit、
    每個檔案的 sha256、建包時間、建包機器。**包裡的每一句宣稱都可以被機械複核。**

它做什麼（全唯讀，除了寫出輸出目錄）：
  1. 正式出包只驗【三項技術事實】(2026-10-12 工單第零項;中樞 1620 條 5 的簽核檔已作廢,★不需要任何人簽名★):
       一 本次層 leak gate 0 命中(data_leak_gate.py --this-only exit 0;詞庫讀不到=exit 2=不過)
       二 MANIFEST 逐檔 sha256 與 tree/ 相符(建完後從磁碟重算,逐檔比對 MANIFEST.files、tree 總雜湊、MANIFEST.sha256)
       三 指定測試集(PACK_TESTSET)全綠,逐個 timeout、逐個 exit code
     缺任一項 exit 1。不讀任何遠端(沒有 origin)、不無條件放行。
     驗收/預建模式(PACK_RELEASE_REF 已指定)只驗第二項(測試集本身就是靠這個模式建包,不可遞迴)。
  2. **目標版**:正式出包預設 HEAD(可用 --commit 指定),必須在本機解得出來
  3. 驗**目標版真的含這包依賴的東西**（nightly_update.py／me129_first_update.py／…）
  4. 把 `deploy_129/` 的驅動 + `wheels/` 複製到輸出目錄，**把核可版的程式樹逐檔放進 `tree/`**，寫 `MANIFEST.json`
  5. 印出摘要（可貼進 STATUS）

★安裝包不得帶 git 歷史(中樞 20261012_0850 條 1):包內**沒有** git bundle、沒有 `.git`、沒有任何 commit 物件。
  包內自證 = 程式樹逐檔清單 + 每檔 sha256(`MANIFEST.files` 的 `tree/…`)＋總 manifest 的 sha256(`MANIFEST.sha256`)
            ＋ commit 短雜湊(**字串標籤**,不附歷史物件)＋ 建包時間、批次號。

跑法：
  python build_129_pack.py [--commit <ref>]    :: 正式出包(三項技術驗證,不需簽名;預設 HEAD)
  PACK_RELEASE_REF=HEAD python build_129_pack.py :: 驗收/預建模式(只驗 MANIFEST 逐檔雜湊)
  python build_129_pack.py --out <目錄>         :: 建到指定位置
  python build_129_pack.py --allow-unaligned   :: 演練用：閘未對齊也建（正式建包禁用）
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
from datetime import datetime
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, 'deploy_129')
# 包的內容物（白名單；不是「整個資料夾抓下去」——那會把 last_run.log／__pycache__ 一起帶上機）
PACK_FILES = ('deploy_129.bat', '_pack_main.py', '_deploy_129.py',          # _credcheck.py 自 2026-10-15 起不入包(主鏈去 git 化,沒人呼叫它)
              'OPERATIONS_129.md', 'README.md',
              # ★八步化（129_CUTOVER_PLAN 第二部）新增的三支驅動 ＋ 還原入口。
              #   `atlas_129_rollback.bat` 一定要在包裡：它是現場**出事那一刻**唯一要打的那一行，
              #   放 repo 裡等於沒有——包會離開 repo，出事時沒人有 repo。
              '_backup_129.py', '_smoke_129.py', '_rollback_129.py', 'atlas_129_rollback.bat',
              # ★2026-10-15 工單第一項:安裝目標「偵測 + 確認」;路徑設定檔(程式不寫死安裝路徑)。
              '_site_detect.py', 'install_target.json',
              # ★2026-10-15 第九項(Jim 13:21 裁定):安裝全綠後清除舊安裝(先存三地 + 四項驗證才刪,複查不符就還原)。
              '_cleanup_old.py',
              # ★演練輸出隨包出貨（129_CUTOVER_PLAN 第三部「演練紀錄附在包裡」＋第六部第 1／2 項）。
              #   ★副檔名是 `.md` 不是 `.log`：`.gitignore:38` 的 `*.log` 是給**跑出來的執行記錄**用的，
              #   而這兩份是**要出貨的證物**——沒版控的話乾淨 clone 建包會在這裡直接失敗。
              #   用 `git add -f` 繞過那條規則也能過，但那是把「規則不適用」偷偷變成「規則被繞過」。
              'BACKUP_VERIFY.md', 'ROLLBACK_DRILL.md')

# ★隨包出貨的文件（來源在 `00_HANDOFF/`，包內落到 `docs/`）。
#   理由與 OPERATIONS_129.md 同一條：**包會離開 repo，說明必須跟著包走**。
PACK_DOCS = (('00_HANDOFF/129_CUTOVER_PLAN.md', 'docs/129_CUTOVER_PLAN.md'),
             ('00_HANDOFF/IE_操作卡.md',        'docs/IE_操作卡.md'),
             ('00_HANDOFF/IE_使用手冊.md',      'docs/IE_使用手冊.md'),
             ('00_HANDOFF/MODEL_SETUP_GUIDE.md', 'docs/MODEL_SETUP_GUIDE.md'))

# ★已知限制：**零資料分區規格凍結**（四個）。寫成產生式常數而不是散在文件裡——
#   R25 帳本單一表述律：同一個事實只准一份權威表述。
FROZEN_ZONES = ('裁斷手工', 'YINGHUI', '移印', '轉印')
# ★README.md 為什麼**必須**在包裡（PR-114 附帶條件，不是裝飾）：
#   本批依中樞 2026-08-05 明示「I-G 完成後不停下等中樞審，直接執行 I-H 產包」出包，
#   ∴ 包內截圖**未經中樞逐張審查**。收到包的人有權在拆包當下就知道這件事——
#   寫在 repo 的 STATUS 裡沒有用，**包會離開 repo，說明必須跟著包走**（同 OPERATIONS_129.md 的理由）。
#   README 另附 39 張截圖清單，供中樞回來補審時逐張對。
# 目標版**必須**有的東西（缺任何一項＝這包上機會在半路才發現，那時已經動過機器了）
TARGET_MUST_HAVE = ('flask_backend/nightly_update.py', 'flask_backend/nightly_update.bat',
                    'flask_backend/me129_first_update.py', 'flask_backend/release_gate.py',
                    'flask_backend/update_release.py', 'flask_backend/db_identity.py',
                    'flask_backend/atlas_backup_task.bat', 'flask_backend/requirements.txt',
                    'flask_backend/serve.py', 'flask_backend/start.bat', 'selfcheck.html',
                    '00_HANDOFF/RELEASE_GATE.json')


def run(cmd, timeout=300):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, encoding='utf-8',
                          errors='replace', timeout=timeout)


def export_tree(commit, dest, files, git_ids):
    """把 commit 的程式樹逐檔寫到 dest(只取 blob 內容,不取任何 git 物件/歷史)。
    files[ 'tree/<路徑>' ] = sha256(原始 blob 位元組);git_ids[ '<路徑>' ] = git blob id。回檔數。"""
    ls = subprocess.run(['git', 'ls-tree', '-r', '-z', '--full-tree', commit], cwd=ROOT, capture_output=True, timeout=300)
    if ls.returncode != 0:
        raise RuntimeError('git ls-tree 失敗:%s' % (ls.stderr or b'').decode('utf-8', 'replace')[-200:])
    entries = []
    for rec in ls.stdout.split(b'\0'):
        if not rec:
            continue
        meta, path = rec.split(b'\t', 1)
        mode, typ, oid = meta.split(b' ')
        if typ != b'blob' or mode == b'120000':
            raise RuntimeError('程式樹含非一般檔(%s %s):%s' % (mode.decode(), typ.decode(), path.decode('utf-8', 'replace')))
        entries.append((path.decode('utf-8'), oid.decode()))
    cat = subprocess.Popen(['git', 'cat-file', '--batch'], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        for path, oid in entries:
            cat.stdin.write((oid + '\n').encode()); cat.stdin.flush()
            hdr = cat.stdout.readline().decode().split()
            if len(hdr) != 3 or hdr[1] != 'blob':
                raise RuntimeError('git cat-file 回應異常:%r(%s)' % (hdr, path))
            size = int(hdr[2])
            data = b''
            while len(data) < size:
                chunk = cat.stdout.read(size - len(data))
                if not chunk:
                    raise RuntimeError('git cat-file 讀不完:%s' % path)
                data += chunk
            cat.stdout.read(1)                                  # 結尾換行
            dst = os.path.join(dest, *path.split('/'))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, 'wb') as f:
                f.write(data)
            files['tree/' + path] = hashlib.sha256(data).hexdigest()
            git_ids[path] = oid
    finally:
        try:
            cat.stdin.close()
        except Exception:
            pass
        cat.wait(timeout=30)
    return len(entries)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


def desktop():
    """本機桌面（★機器 A 的桌面被 OneDrive 接管；台帳 MACHINES.md 已記）。"""
    for cand in (os.path.join(os.path.expanduser('~'), 'OneDrive', 'Desktop'),
                 os.path.join(os.path.expanduser('~'), 'Desktop')):
        if os.path.isdir(cand):
            return cand
    return os.path.expanduser('~')


# 正式出包的指定測試集(第三項)。★不含會自己呼叫正式出包的測試(test_pack_approval_gate),避免遞迴;
#   本清單內的測試都只用 PACK_RELEASE_REF 驗收模式建包。
PACK_TESTSET = ('test_pack_no_history.py', 'test_pack_naming.py', 'tools/test_run_bounded.py',
                'test_swap_scenarios_abcd.py', 'tools/test_zone_source.py',
                'test_smoke_grant_blank_model.py')
TESTSET_TIMEOUT = 900


def gate_leak(cmd=None):
    """一 本次層 leak gate 0 命中。回 (ok, 說明)。exit 0 才算(詞庫缺=2=不過;fail-closed)。"""
    cmd = cmd or [sys.executable, os.path.join(ROOT, 'data_leak_gate.py'), '--this-only']
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace', timeout=600)
    except Exception as e:                                       # noqa: BLE001
        return False, '執行失敗:%s: %s' % (type(e).__name__, e)
    tail = ((r.stdout or '') + (r.stderr or '')).strip().splitlines()[-1:] or ['']
    return r.returncode == 0, 'exit=%s;%s' % (r.returncode, tail[0][:120])


APPROVAL_NAME = 'approval.json'          # ★工單 20261015 第十項 10-1(Jim 2026-10-15 15:06):核可記錄,出包預設「未核准」


def write_approval(out, msha):
    """10-1:寫核可記錄。欄位 包名 / MANIFEST sha256 / 驗收者 / 驗收日期 / 驗收範圍 / 狀態;出包一律「未核准」。
    Jim 驗過之後才由中樞用 tools/oneclick/approve_pack.py 改成「已核准」並重算雜湊清單(本工具不會寫已核准)。"""
    rec = {'包名': os.path.basename(os.path.normpath(out)), 'MANIFEST sha256': msha, '驗收者': '', '驗收日期': '', '驗收範圍': '',
           '狀態': '未核准'}
    with open(os.path.join(out, APPROVAL_NAME), 'w', encoding='utf-8') as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    return rec


def gate_manifest(out):
    """二 MANIFEST 逐檔 sha256 與磁碟相符(含 tree/);從磁碟重算,不信 build 過程記憶體裡的值。回 (ok, problems)。"""
    probs = []
    mp = os.path.join(out, 'MANIFEST.json')
    try:
        m = json.load(io.open(mp, encoding='utf-8'))
    except Exception as e:                                       # noqa: BLE001
        return False, ['讀不到 MANIFEST.json:%s' % e]
    files = m.get('files') or {}
    if not files:
        probs.append('MANIFEST.files 是空的')
    n_tree = 0
    for k, want in files.items():
        fp = os.path.join(out, *k.split('/'))
        if not os.path.isfile(fp):
            probs.append('清單有、磁碟沒有:%s' % k)
        elif sha256(fp) != want:
            probs.append('雜湊不符:%s' % k)
        if k.startswith('tree/'):
            n_tree += 1
    on_disk = set()
    for dp, _dn, fn in os.walk(out):
        for f_ in fn:
            rel = os.path.relpath(os.path.join(dp, f_), out).replace(os.sep, '/')
            if rel not in ('MANIFEST.json', 'MANIFEST.sha256', APPROVAL_NAME):   # approval.json 記的是 MANIFEST 的 sha256,不能反過來被 MANIFEST 記雜湊
                on_disk.add(rel)
    extra = sorted(on_disk - set(files))
    if extra:
        probs.append('磁碟有、清單沒有(%d 個):%s' % (len(extra), '、'.join(extra[:5])))
    if m.get('tree_files') != n_tree:
        probs.append('tree_files=%s ≠ 清單內 tree/ 項 %d' % (m.get('tree_files'), n_tree))
    tl = ''.join('%s\t%s\n' % (k[5:], files[k]) for k in sorted(files) if k.startswith('tree/'))
    if hashlib.sha256(tl.encode('utf-8')).hexdigest() != m.get('tree_manifest_sha256'):
        probs.append('tree_manifest_sha256 與重算不符')
    sp = os.path.join(out, 'MANIFEST.sha256')
    try:
        got = io.open(sp, encoding='ascii').read().split()[0]
    except Exception as e:                                       # noqa: BLE001
        got = None
        probs.append('讀不到 MANIFEST.sha256:%s' % e)
    if got is not None and got != sha256(mp):
        probs.append('MANIFEST.sha256 與 MANIFEST.json 實際雜湊不符')
    return (not probs), probs


def gate_tests(tests=None, timeout=None):
    """三 指定測試集全綠。逐個循序跑(不並行),各有逾時;逾時=不過。回 (ok, [(name, rc_or_TIMEOUT)])。"""
    res = []
    for t in (tests if tests is not None else PACK_TESTSET):
        try:
            r = subprocess.run([sys.executable, os.path.join(ROOT, t)], cwd=ROOT, capture_output=True,
                               timeout=timeout or TESTSET_TIMEOUT)
            res.append((t, r.returncode))
        except subprocess.TimeoutExpired:
            res.append((t, 'TIMEOUT'))
        except Exception as e:                                   # noqa: BLE001
            res.append((t, 'ERR:%s' % type(e).__name__))
    return all(rc == 0 for _t, rc in res), res


def main():
    ap = argparse.ArgumentParser(description='依現行核可 release 重建 ME129 雙擊包')
    # ★★ 命名規則（Jim 令 2026-07-28，即日生效）：**每個包唯一區別名，絕不同名覆蓋**
    #   格式：deploy_129_<YYYYMMDD>_<HHMM>_<release 短 sha>
    #   例：  deploy_129_20260728_1430_8024299
    #   理由（Jim 實得）：桌面上同時躺著新舊包、能力不同，**誰新誰舊只能靠記憶** →
    #        裝錯的代價落在現場。`deploy_129_FINAL` 這個名字**會被覆蓋，等於沒有區別意義**，
    #        即日起**停用**；舊的那個保留不動（Jim 自己刪），新包一律新名、不碰舊的。
    #   ✅ 已落地（2026-07-28）：default 延後到「三 sha 對帳」之後才組名（見該處），
    #     因為短 sha 要等 fetch＋讀閘門才知道。撞名（同分鐘同 sha 重建）會自動加秒數，
    #     **任何情況都不覆蓋既有包**。驗收見 test_pack_naming.py。
    ap.add_argument('--out', default=None,
                    help='輸出目錄。★命名規則：deploy_129_<YYYYMMDD>_<HHMM>_<短sha>，'
                         '每次重建都是新名、絕不同名覆蓋（deploy_129_FINAL 已停用）')
    ap.add_argument('--no-fetch', action='store_true', help='(相容保留)不 fetch。2026-10-12 起不再有任何遠端讀取,此旗標無作用')
    ap.add_argument('--batch', default=None, help='批次標籤(只寫進 MANIFEST,不影響任何判定)')
    ap.add_argument('--commit', default='HEAD', help='正式出包的目標 commit(本機 ref;預設 HEAD)')
    ap.add_argument('--allow-unaligned', action='store_true',
                    help='演練用：三 sha 未對帳也建包（正式建包禁用，會在 MANIFEST 上標記）')
    a = ap.parse_args()
    # ★ 預設目錄名**延後決定**：短 sha 要等 fetch＋讀閘門之後才知道（見下方 ② 三 sha 對帳）。
    #   給了 --out 就照用；沒給就等 tip 拿到後才組名。
    out = os.path.abspath(a.out) if a.out else None

    print('=' * 74)
    print('build_129_pack — 依現行核可 release 重建 ME129 雙擊包')
    print('=' * 74)

    # 2026-10-12(中樞裁示條 5):不讀任何遠端(GitHub 已停用、沒有 origin)。舊的 fetch + origin 核可閘已移除。

    # ① 目標:正式出包=本機 commit(預設 HEAD),只過三項技術驗證,不需任何人簽名;驗收/預建模式(PACK_RELEASE_REF)沿用
    override = os.environ.get('PACK_RELEASE_REF')
    approval = None
    gate = {}
    gates = {}
    if override:
        print('[注意] 驗收/預建模式(PACK_RELEASE_REF=%s):只驗 MANIFEST 逐檔雜湊(測試集本身用此模式建包,不可遞迴)。' % override)
    else:
        full = (run(['git', 'rev-parse', '--verify', '%s^{commit}' % a.commit]).stdout or '').strip()
        if not full:
            print('[X] 目標 commit %r 在本機解不出來 → 拒絕出包(exit 1)' % a.commit)
            return 1
        gate = {'approved_commit': full, 'approved_branch': 'release'}
        ok1, d1 = gate_leak()
        print('[%s] 一 本次層 leak gate 0 命中:%s' % ('OK' if ok1 else 'X', d1))
        if not ok1:
            print('[X] 三項技術驗證缺項 → 拒絕出包(exit 1)')
            return 1
        ok3, d3 = gate_tests()
        for t, rc in d3:
            print('    測試 %-34s %s' % (t, 'exit=%s' % rc))
        print('[%s] 三 指定測試集全綠(%d 支)' % ('OK' if ok3 else 'X', len(d3)))
        if not ok3:
            print('[X] 三項技術驗證缺項 → 拒絕出包(exit 1)')
            return 1
        gates = {'leak_gate_this_layer': d1, 'testset': dict((t, str(rc)) for t, rc in d3)}
    approved = (gate.get('approved_commit') or '').strip()
    branch = (gate.get('approved_branch') or 'release').strip()
    last_good = (gate.get('last_good_commit') or '').strip()
    print('核可目標：approved_branch=%s　approved_commit=%s' % (branch, approved))

    # ★PACK_RELEASE_REF（驗收/預建用）：改從指定 ref 匯出程式樹並以它為核可目標。
    #   用途：本批（含自包裹 me129_first_update）**尚未進 release** → 正式包若從舊 release 匯出程式樹，
    #   裝進去的 me129_first_update 不認 `--tree-installed`（舊版會 exit 2）。驗收時用 PACK_RELEASE_REF=HEAD
    #   打「將被核可的那份」，證明它可離線安裝；正式出包一律在**中樞把本批推進 release 之後**重建。
    # ② 目標對帳
    if override:
        approved = (run(['git', 'rev-parse', override]).stdout or '').strip()
        tip = (run(['git', 'rev-parse', '--short', override]).stdout or '').strip()
        full_tip = approved
        print('★PACK_RELEASE_REF=%s → 目標核可＝%s（驗收/預建模式，正式出包仍以 release 為準）'
              % (override, tip))
    else:
        # 正式出包:目標就是 --commit 指定、且本機解得出來的 commit(不經任何遠端)
        full_tip = approved
        tip = (run(['git', 'rev-parse', '--short', approved]).stdout or '').strip()
    # ★括號不可省：`and` 比 `or` 緊，寫成 A and B and C or D 會讓 D 單獨成立就判「對齊」。
    aligned = bool(tip) and bool(approved) and (full_tip.startswith(approved) or tip == approved)
    print('目標 %s tip＝%s　→ 目標對帳 %s' % (branch, tip, '一致 ✔' if aligned else '★不一致'))

    # ★★ 命名規則落地（Jim 令 2026-07-28）：deploy_129_<YYYYMMDD>_<HHMM>_<短sha>
    #   每個包唯一區別名，**絕不同名覆蓋**。舊包留在桌面不動（由 Jim 自行刪除）。
    #   之所以放在這裡而不是 argparse：**短 sha 要等 fetch＋讀閘門之後才知道**。
    if out is None:
        from datetime import datetime as _dt
        _stamp = _dt.now().strftime('%Y%m%d_%H%M')
        _name = 'deploy_129_%s_%s' % (_stamp, tip or 'nosha')
        out = os.path.abspath(os.path.join(desktop(), _name))
        print('包名（唯一區別名，不覆蓋舊包）：%s' % _name)
        if os.path.exists(out):
            # 同一分鐘內對同一個 sha 重建才會撞名。不靜默覆蓋——加秒數區分。
            _name = 'deploy_129_%s_%s' % (_dt.now().strftime('%Y%m%d_%H%M%S'), tip or 'nosha')
            out = os.path.abspath(os.path.join(desktop(), _name))
            print('  ↑ 同名已存在 → 改用含秒數的名稱：%s（絕不覆蓋既有包）' % _name)
    if not aligned and not a.allow_unaligned:
        print('[X] 核可目標未對齊（approved=%s ≠ 目標 %s=%s）→ 拒絕建包。' % (approved, branch, tip))
        print('    理由：包會把機器橋到核可的那顆 commit，目標對不上就是建出來的包上機即說謊。')
        return 1

    # ③ 目標版內容驗身
    bref = override or approved   # 程式樹與內容驗身的來源 ref(正式出包=--commit 指定的本機 commit)
    missing = [p for p in TARGET_MUST_HAVE
               if run(['git', 'cat-file', '-e', '%s:%s' % (bref, p)]).returncode != 0]
    if missing:
        print('[X] 目標版 %s 缺這些檔 → 這包上機會在半路才發現：%s' % (bref, '、'.join(missing)))
        return 1
    print('目標版內容驗身：%d 項必備檔全在 ✔' % len(TARGET_MUST_HAVE))

    # ④ 產出
    src_missing = [f for f in PACK_FILES if not os.path.isfile(os.path.join(SRC, f))]
    if src_missing:
        print('[X] 來源缺檔：%s' % '、'.join(src_missing))
        return 1
    wheels_src = os.path.join(SRC, 'wheels')
    if not os.path.isdir(wheels_src) or not os.listdir(wheels_src):
        print('[X] 找不到離線 wheels（%s）→ 拒絕建包（D-36 自包裹：現場不連網也要裝得起來）' % wheels_src)
        return 1

    if os.path.isdir(out):
        shutil.rmtree(out, ignore_errors=True)
    os.makedirs(os.path.join(out, 'wheels'), exist_ok=True)
    files = {}
    for f in PACK_FILES:
        shutil.copyfile(os.path.join(SRC, f), os.path.join(out, f))
        files[f] = sha256(os.path.join(out, f))

    # ── 隨包文件（docs/）＋ 已知限制 ──
    doc_missing = [s for s, _d in PACK_DOCS if not os.path.isfile(os.path.join(ROOT, s))]
    if doc_missing:
        print('[X] 缺隨包文件：%s → 拒絕建包' % '、'.join(doc_missing))
        return 1
    os.makedirs(os.path.join(out, 'docs'), exist_ok=True)
    for s, d in PACK_DOCS:
        shutil.copyfile(os.path.join(ROOT, s), os.path.join(out, d))
        files[d] = sha256(os.path.join(out, d))
    limits = os.path.join(out, 'docs', 'KNOWN_LIMITS.md')
    with open(limits, 'w', encoding='utf-8') as fh:
        fh.write('# 已知限制（本包）\n\n'
                 '## 零資料分區規格凍結（%d 個）\n\n'
                 '下列分區在 129 現場**沒有任何資料**，∴ 其規格**尚未定版、本包不保證其行為**：\n\n'
                 % len(FROZEN_ZONES))
        for z in FROZEN_ZONES:
            fh.write('- **%s**\n' % z)
        fh.write('\n★這不是缺陷，是**據實標示**：沒有真資料就定不出規格，\n'
                 '  硬定一份出來只會變成「看起來有規格、上線才發現對不上」。\n'
                 '  這四區在畫面上仍會顯示（分區標題列＋空白新增列），只是**內容規格待現場有資料後再定**。\n\n'
                 '## 截圖\n\n包內／repo 內的截圖**未經中樞逐張審查**（見 README.md）。\n')
    files['docs/KNOWN_LIMITS.md'] = sha256(limits)

    # ★自包裹碼本體（中樞 20261012_0850 條 1,取代 2026-07-24 的 git bundle 做法）：
    #   核可版的【程式樹逐檔】放進 tree/,**不帶任何 git 歷史/物件**。安裝時零網路、零登入、零憑證即可換碼。
    tree_dir = os.path.join(out, 'tree')
    tree_git = {}
    try:
        n_tree = export_tree(approved, tree_dir, files, tree_git)
    except Exception as e:                                             # noqa: BLE001
        print('[X] 程式樹匯出失敗：%s: %s' % (type(e).__name__, e))
        return 1
    if n_tree < len(TARGET_MUST_HAVE):
        print('[X] 程式樹檔數異常（%d）' % n_tree)
        return 1
    miss_tree = [m for m in TARGET_MUST_HAVE if 'tree/' + m not in files]
    if miss_tree:
        print('[X] 程式樹缺必備檔：%s' % '、'.join(miss_tree))
        return 1
    # 自證:包裡沒有 git 歷史(不得有 .git、*.bundle、*.pack 物件)
    bad_hist = []
    for dp, dn, fn in os.walk(out):
        for d_ in dn:
            if d_.lower() == '.git':
                bad_hist.append(os.path.join(dp, d_))
        for f_ in fn:
            if f_.lower().endswith(('.bundle', '.pack', '.idx')):
                bad_hist.append(os.path.join(dp, f_))
    if bad_hist:
        print('[X] 包內出現 git 歷史物件(不得帶):%s' % '、'.join(bad_hist[:5]))
        return 1
    # 程式樹逐檔清單的總雜湊(路徑\tsha256 逐行,排序)——與 MANIFEST.files 的 tree/ 項一一對應
    tree_lines = ''.join('%s\t%s\n' % (k[5:], files[k]) for k in sorted(files) if k.startswith('tree/'))
    tree_manifest_sha256 = hashlib.sha256(tree_lines.encode('utf-8')).hexdigest()
    print('程式樹：%d 檔,%.1f MB,逐檔 sha256 已記入 MANIFEST;包內無 git 歷史(無 bundle/.git/pack)✔'
          % (n_tree, sum(os.path.getsize(os.path.join(out, k.replace('/', os.sep))) for k in files if k.startswith('tree/')) / 1048576))
    n_wheels = 0
    for w in sorted(os.listdir(wheels_src)):
        if w.lower().endswith('.whl'):
            shutil.copyfile(os.path.join(wheels_src, w), os.path.join(out, 'wheels', w))
            files['wheels/' + w] = sha256(os.path.join(out, 'wheels', w))
            n_wheels += 1

    # ★規格檔隨包(2026-10-15 工單 三之一):安裝鏈把它放到 <安裝目標>\spec\IE_spec_Jim.xlsx 並驗讀得到;沒有就拒絕建包。
    spec_src = os.environ.get('ATLAS_SPEC_XLSX_SRC') or os.path.join(os.path.dirname(ROOT), 'smartpn-datacenter', 'DC', '1_規格', 'IE規格書_Jim版.xlsx')
    if not os.path.isfile(spec_src):
        spec_src = r'D:\smartpn-datacenter\DC\1_規格\IE規格書_Jim版.xlsx'      # 開發機 DC(建包工具在開發機跑)
    if not os.path.isfile(spec_src):
        print('[X] 找不到規格檔 %s → 拒絕建包(包必須帶規格檔)' % spec_src)
        return 1
    os.makedirs(os.path.join(out, 'spec'), exist_ok=True)
    shutil.copyfile(spec_src, os.path.join(out, 'spec', 'IE_spec_Jim.xlsx'))
    files['spec/IE_spec_Jim.xlsx'] = sha256(os.path.join(out, 'spec', 'IE_spec_Jim.xlsx'))
    print('規格檔:%s → spec/IE_spec_Jim.xlsx(sha256 %s)' % (spec_src, files['spec/IE_spec_Jim.xlsx'][:16]))

    head = (run(['git', 'rev-parse', '--short', 'HEAD']).stdout or '').strip()
    hbranch = (run(['git', 'rev-parse', '--abbrev-ref', 'HEAD']).stdout or '').strip()
    built_at = (run(['git', 'log', '-1', '--format=%cI', 'HEAD']).stdout or '').strip()
    manifest = {
        'pack': 'deploy_129',
        'self_contained': True,                     # ★碼本體在包內（tree/ 程式樹逐檔，無 git 歷史），安裝零網路
        'code_carrier': 'tree',
        'git_history_in_pack': False,               # 條 1:包內不含 bundle/.git/commit 歷史
        'build_time': datetime.now().astimezone().isoformat(timespec='seconds'),   # 建包時間(牆鐘;非確定性,不入 files 比對)
        'batch': (a.batch or ''),
        'tree_files': n_tree,
        'tree_manifest_sha256': tree_manifest_sha256,
        'tree_git_ids': tree_git,                   # 路徑 → git blob id(安裝端用 git 自己的雜湊驗『裝進去的樹』,不受 CRLF 轉換影響)
        'built_at': built_at,                       # ★用 git commit 時間，不用系統時鐘（可複核）
        'built_on_machine': os.environ.get('COMPUTERNAME', '?'),
        'built_by_user': os.environ.get('USERNAME', '?'),
        'target_branch': branch,
        'target_commit': approved,                  # ＝中樞核可版（★字串標籤，只當標籤；不附歷史物件）
        'target_tip': tip,
        'target_tree': (run(['git', 'rev-parse', '%s^{tree}' % approved]).stdout or '').strip(),   # git tree oid(內容雜湊,不含歷史):安裝端驗 HEAD^{tree} == 這個
        'gate_aligned': bool(aligned),
        'tech_gates': gates,                        # 正式出包:一 leak gate / 三 測試集的實得結果(二 在建完後驗);無簽核檔

        'source_commit': head,
        'source_branch': hbranch,
        'wheels': n_wheels,
        # ★第十項 10-1:核可記錄 approval.json 與 MANIFEST 同層;它記 MANIFEST 的 sha256,所以不列進 files(否則互記雜湊、解不開);
        #   它的雜湊列在一鍵安裝資料夾的 雜湊清單.txt(核准後由中樞重算)。一鍵安裝第 0 步:狀態 ≠ 已核准 → 停手。
        'approval_file': APPROVAL_NAME,
        'approval_binding': 'approval.json 的「MANIFEST sha256」必須 == 本 MANIFEST.json 的 sha256、「包名」必須 == 安裝包資料夾名',
        'files': files,
    }
    with open(os.path.join(out, 'MANIFEST.json'), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    msha = sha256(os.path.join(out, 'MANIFEST.json'))
    with open(os.path.join(out, 'MANIFEST.sha256'), 'w', encoding='ascii') as f:     # 總 manifest 的 sha256(條 1 第二項)
        f.write('%s *MANIFEST.json\n' % msha)
    print('總 manifest sha256：%s' % msha)
    rec = write_approval(out, msha)
    print('核可記錄:%s 狀態=%s(第十項:出包預設未核准;Jim 驗收後由中樞改已核准)' % (APPROVAL_NAME, rec['狀態']))
    ok2, p2 = gate_manifest(out)
    print('[%s] 二 MANIFEST 逐檔 sha256 與磁碟(含 tree/)相符:%s' % ('OK' if ok2 else 'X', '全數相符' if ok2 else '；'.join(p2[:5])))
    if not ok2:
        print('[X] 三項技術驗證缺項 → 拒絕出包(exit 1);已建出的目錄不可使用:%s' % out)
        return 1

    print('')
    print('輸出目錄：%s' % out)
    print('  驅動 %d 檔 ＋ 離線 wheels %d 個 ＋ MANIFEST.json' % (len(PACK_FILES), n_wheels))
    print('  目標核可版：%s（%s）　來源：%s @ %s' % (approved, branch, hbranch, head))
    print('')
    print('複核方式（機械，不靠人記）：')
    print('  python build_129_pack.py   → 重建後 MANIFEST.files 的 sha256 應逐項相同')
    print('=' * 74)
    print('[OK] 建包完成。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
