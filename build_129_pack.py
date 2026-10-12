# -*- coding: utf-8 -*-
"""build_129_pack.py — 依**現行核可 release** 重建 ME129 雙擊包（產生式，D-42）。

★為什麼是「產生式」而不是手維一份桌面資料夾（這條是規則不是偏好）：
  D-42／R25「同一個事實只准一份權威表述」。桌面上那包和 repo 裡那包是同一個事實的兩份表述，
  手維必有一份先腐爛——而**先腐爛的那份就是下一個紙上矛盾**（實得：桌面 finish_129 與 repo
  deploy_129 曾同時存在、能力不同、誰新誰舊只能靠記憶）。
  → 桌面包一律**由本腳本產生**，並在 `MANIFEST.json` 裡刻上：目標核可版、來源 commit、
    每個檔案的 sha256、建包時間、建包機器。**包裡的每一句宣稱都可以被機械複核。**

它做什麼（全唯讀，除了寫出輸出目錄）：
  1. 讀**出包核可**(正式出包;2026-10-12 中樞裁示條 5):本機簽核檔 `DC\2_指令\出包核可_<批次>.md`,
     四項齊備才准出包(批次號+commit 短雜湊+建包時間 / 中樞裁示依據 / Jim 核可逐字+日期 / 本次層 leak gate 0 命中證據),
     缺任一項 exit 1。★不讀任何遠端(Jim 已停用 GitHub,沒有 origin;舊的 origin 核可閘永遠過不了=壞的)、★不無條件放行。
     驗收/預建模式(PACK_RELEASE_REF 已指定)不走簽核檔,沿用原行為。
  2. **目標版**:簽核檔的 commit 必須在本機解得出來,包就以它為核可目標
  3. 驗**目標版真的含這包依賴的東西**（nightly_update.py／me129_first_update.py／…）
  4. 把 `deploy_129/` 的驅動 + `wheels/` 複製到輸出目錄，**把核可版的程式樹逐檔放進 `tree/`**，寫 `MANIFEST.json`
  5. 印出摘要（可貼進 STATUS）

★安裝包不得帶 git 歷史(中樞 20261012_0850 條 1):包內**沒有** git bundle、沒有 `.git`、沒有任何 commit 物件。
  包內自證 = 程式樹逐檔清單 + 每檔 sha256(`MANIFEST.files` 的 `tree/…`)＋總 manifest 的 sha256(`MANIFEST.sha256`)
            ＋ commit 短雜湊(**字串標籤**,不附歷史物件)＋ 建包時間、批次號。

跑法：
  python build_129_pack.py --batch <批次>      :: 正式出包(須有 出包核可_<批次>.md,環境變數 PACK_APPROVAL_DIR 可改目錄)
  PACK_RELEASE_REF=HEAD python build_129_pack.py :: 驗收/預建模式(不走簽核檔)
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
PACK_FILES = ('deploy_129.bat', '_pack_main.py', '_deploy_129.py', '_credcheck.py',
              'OPERATIONS_129.md', 'README.md',
              # ★八步化（129_CUTOVER_PLAN 第二部）新增的三支驅動 ＋ 還原入口。
              #   `atlas_129_rollback.bat` 一定要在包裡：它是現場**出事那一刻**唯一要打的那一行，
              #   放 repo 裡等於沒有——包會離開 repo，出事時沒人有 repo。
              '_backup_129.py', '_smoke_129.py', '_rollback_129.py', 'atlas_129_rollback.bat',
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


APPROVAL_DIR_DEFAULT = r'D:\smartpn-datacenter\DC\2_指令'
# 簽核檔四項(逐項必填;缺任一項 → 不准出包)。格式:每項一行「欄名:內容」(半形或全形冒號,欄名前可有 * 或 - 或空白)。
APPROVAL_FIELDS = (('批次號', '批次號'), ('commit', 'commit 短雜湊'), ('建包時間', '建包時間'),
                   ('中樞裁示依據', '中樞裁示依據(哪一份裁示單、哪一條)'),
                   ('Jim核可', 'Jim 的核可記錄(逐字、日期)'),
                   ('leak_gate', '本次層 leak gate 0 命中的證據'))
_PLACEHOLDER = re.compile(r'^\s*$|待填|TODO|<[^>]*>|\.\.\.|…|範例|未填')


def read_approval(batch, approval_dir=None):
    """讀本機簽核檔(不碰任何遠端)。回 (ok, problems[list[str]], info{commit, path, batch})。
    ★四項齊備才 ok:①批次號(須等於 --batch)+commit 短雜湊+建包時間 ②中樞裁示依據 ③Jim 核可(須含日期 YYYY-MM-DD)
     ④本次層 leak gate『0 命中』證據。★內容只做存在/形式檢查,不替人判斷真假——真假靠人簽。"""
    d = approval_dir or os.environ.get('PACK_APPROVAL_DIR') or APPROVAL_DIR_DEFAULT
    path = os.path.join(d, '出包核可_%s.md' % batch)
    if not batch:
        return False, ['未給 --batch:正式出包必須指定批次(對應 出包核可_<批次>.md)'], {'path': path}
    if not os.path.isfile(path):
        return False, ['找不到簽核檔:%s' % path], {'path': path}
    txt = io.open(path, encoding='utf-8-sig', errors='replace').read()
    got = {}
    for line in txt.splitlines():
        line = line.replace('Jim 核可', 'Jim核可').replace('leak gate', 'leak_gate').replace('Leak gate', 'leak_gate')
        m = re.match(r'^[\s>*\-]*\**\s*(批次號|commit|建包時間|中樞裁示依據|Jim核可|leak_gate)\s*\**\s*[:：]\s*(.*)$', line)
        if m and m.group(1) not in got:
            got[m.group(1)] = m.group(2).strip().strip('*').strip()
    problems = []
    for k, label in APPROVAL_FIELDS:
        v = got.get(k, '')
        if not v or _PLACEHOLDER.search(v):
            problems.append('缺或未填:%s' % label)
    if got.get('批次號') and got['批次號'] != batch:
        problems.append('批次號不符:檔內 %r ≠ --batch %r' % (got['批次號'], batch))
    if got.get('Jim核可') and not re.search(r'\d{4}-\d{2}-\d{2}', got['Jim核可']):
        problems.append('Jim 核可記錄缺日期(須含 YYYY-MM-DD)')
    lg = got.get('leak_gate', '')
    if lg and not re.search(r'0\s*命中|0\s*hit', lg, re.I):
        problems.append('leak gate 證據須寫明「0 命中」')
    if got.get('commit') and not re.fullmatch(r'[0-9a-fA-F]{7,40}', got['commit']):
        problems.append('commit 須為 7~40 位十六進位短雜湊(實得 %r)' % got['commit'])
    return (not problems), problems, {'path': path, 'batch': batch, 'commit': got.get('commit', ''), 'fields': got}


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
    ap.add_argument('--batch', default=None, help='正式出包的批次號(對應本機簽核檔 出包核可_<批次>.md)')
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

    # ① 核可來源:正式出包=本機簽核檔(四項齊備才准);驗收/預建模式(PACK_RELEASE_REF 已指定)=不走簽核檔
    override = os.environ.get('PACK_RELEASE_REF')
    approval = None
    gate = {}
    if override:
        print('[注意] 驗收/預建模式(PACK_RELEASE_REF=%s):不走出包簽核檔、不以閘門為準。' % override)
    else:
        ok_a, probs, approval = read_approval(a.batch)
        print('出包核可簽核檔:%s' % approval.get('path'))
        if not ok_a:
            for pr in probs:
                print('[X] %s' % pr)
            print('[X] 簽核不齊備 → 拒絕出包(exit 1)。核可閘不讀遠端、也不無條件放行;四項:批次號+commit+建包時間 / 中樞裁示依據 / Jim 核可(逐字+日期) / 本次層 leak gate 0 命中證據。')
            return 1
        full = (run(['git', 'rev-parse', '--verify', '%s^{commit}' % approval['commit']]).stdout or '').strip()
        if not full:
            print('[X] 簽核檔的 commit %s 在本機解不出來 → 拒絕出包' % approval['commit'])
            return 1
        gate = {'approved_commit': full, 'approved_branch': 'release'}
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
        # 正式出包:目標就是簽核檔指定、且本機解得出來的 commit(不經任何遠端)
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
    bref = override or approved   # 程式樹與內容驗身的來源 ref(正式出包=簽核檔指定的本機 commit)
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

    head = (run(['git', 'rev-parse', '--short', 'HEAD']).stdout or '').strip()
    hbranch = (run(['git', 'rev-parse', '--abbrev-ref', 'HEAD']).stdout or '').strip()
    built_at = (run(['git', 'log', '-1', '--format=%cI', 'HEAD']).stdout or '').strip()
    manifest = {
        'pack': 'deploy_129',
        'self_contained': True,                     # ★碼本體在包內（tree/ 程式樹逐檔，無 git 歷史），安裝零網路
        'code_carrier': 'tree',
        'git_history_in_pack': False,               # 條 1:包內不含 bundle/.git/commit 歷史
        'build_time': datetime.now().astimezone().isoformat(timespec='seconds'),   # 建包時間(牆鐘;非確定性,不入 files 比對)
        'batch': (a.batch or (approval or {}).get('batch') or ''),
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
        'approval_file': (approval or {}).get('path'),        # 正式出包:本機簽核檔(2026-10-12 條 5);驗收/預建模式為 None
        'approval_batch': (approval or {}).get('batch'),
        'source_commit': head,
        'source_branch': hbranch,
        'wheels': n_wheels,
        'files': files,
    }
    with open(os.path.join(out, 'MANIFEST.json'), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    msha = sha256(os.path.join(out, 'MANIFEST.json'))
    with open(os.path.join(out, 'MANIFEST.sha256'), 'w', encoding='ascii') as f:     # 總 manifest 的 sha256(條 1 第二項)
        f.write('%s *MANIFEST.json\n' % msha)
    print('總 manifest sha256：%s' % msha)

    print('')
    print('輸出目錄：%s' % out)
    print('  驅動 %d 檔 ＋ 離線 wheels %d 個 ＋ MANIFEST.json' % (len(PACK_FILES), n_wheels))
    print('  目標核可版：%s（%s）　來源：%s @ %s' % (approved, branch, hbranch, head))
    print('')
    print('複核方式（機械，不靠人記）：')
    print('  python build_129_pack.py --batch <批次>   → 重建後 MANIFEST.files 的 sha256 應逐項相同')
    print('=' * 74)
    print('[OK] 建包完成。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
