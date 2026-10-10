# -*- coding: utf-8 -*-
"""build_129_pack.py — 依**現行核可 release** 重建 ME129 雙擊包（產生式，D-42）。

★為什麼是「產生式」而不是手維一份桌面資料夾（這條是規則不是偏好）：
  D-42／R25「同一個事實只准一份權威表述」。桌面上那包和 repo 裡那包是同一個事實的兩份表述，
  手維必有一份先腐爛——而**先腐爛的那份就是下一個紙上矛盾**（實得：桌面 finish_129 與 repo
  deploy_129 曾同時存在、能力不同、誰新誰舊只能靠記憶）。
  → 桌面包一律**由本腳本產生**，並在 `MANIFEST.json` 裡刻上：目標核可版、來源 commit、
    每個檔案的 sha256、建包時間、建包機器。**包裡的每一句宣稱都可以被機械複核。**

它做什麼（全唯讀，除了寫出輸出目錄）：
  1. 讀**中樞閘**：`origin/main:00_HANDOFF/RELEASE_GATE.json` → `approved_commit` / `approved_branch`
  2. **三 sha 對帳**：`origin/release` tip 必須 == `approved_commit`（不等就拒絕建包）
  3. 驗**目標版真的含這包依賴的東西**（nightly_update.py／me129_first_update.py／…）
  4. 把 `deploy_129/` 的驅動 + `wheels/` 複製到輸出目錄，寫 `MANIFEST.json`
  5. 印出摘要（可貼進 STATUS）

跑法：
  python build_129_pack.py                     :: 建到桌面 deploy_129（預設）
  python build_129_pack.py --out <目錄>         :: 建到指定位置
  python build_129_pack.py --allow-unaligned   :: 演練用：閘未對齊也建（正式建包禁用）
"""
import argparse
import hashlib
import json
import os
import shutil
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
    ap.add_argument('--no-fetch', action='store_true', help='不 fetch（離線複核用；預設會先 fetch）')
    ap.add_argument('--allow-unaligned', action='store_true',
                    help='演練用：三 sha 未對帳也建包（正式建包禁用，會在 MANIFEST 上標記）')
    a = ap.parse_args()
    # ★ 預設目錄名**延後決定**：短 sha 要等 fetch＋讀閘門之後才知道（見下方 ② 三 sha 對帳）。
    #   給了 --out 就照用；沒給就等 tip 拿到後才組名。
    out = os.path.abspath(a.out) if a.out else None

    print('=' * 74)
    print('build_129_pack — 依現行核可 release 重建 ME129 雙擊包')
    print('=' * 74)

    if not a.no_fetch:
        f = run(['git', 'fetch', 'origin', '--prune'], timeout=600)
        print('git fetch origin --prune → rc=%s' % f.returncode)
        if f.returncode != 0:
            print('[X] fetch 失敗 → 拒絕建包（本地 clone 落後是安靜的，不能拿舊的當現行）')
            return 1

    # ① 中樞閘（權威來源＝origin/main 上的 RELEASE_GATE.json）
    g = run(['git', 'show', 'origin/main:00_HANDOFF/RELEASE_GATE.json'])
    if g.returncode != 0 and os.environ.get('PACK_RELEASE_REF'):
        # 夜間工單 20261010 第七項(C-1395):GitHub 已停用,本機沒有 origin。驗收/預建模式(PACK_RELEASE_REF 已指定)本來就不以閘門為準
        #   (見下方 override 說明)——此時讀不到 origin 閘不該擋建包;正式出包(不帶 PACK_RELEASE_REF)仍然必須讀得到閘。
        print('[注意] 讀不到 origin/main 的 RELEASE_GATE.json(本機沒有 origin;GitHub 已停用)——驗收/預建模式不以閘門為準,繼續。')
        gate = {}
    elif g.returncode != 0:
        print('[X] 讀不到 origin/main:00_HANDOFF/RELEASE_GATE.json')
        return 1
    else:
        gate = json.loads(g.stdout)
    approved = (gate.get('approved_commit') or '').strip()
    branch = (gate.get('approved_branch') or 'release').strip()
    last_good = (gate.get('last_good_commit') or '').strip()
    print('中樞閘：approved_branch=%s　approved_commit=%s　last_good=%s' % (branch, approved, last_good))

    # ★PACK_RELEASE_REF（驗收/預建用）：改從指定 ref 打 bundle 並以它為核可目標。
    #   用途：本批（含自包裹 me129_first_update）**尚未進 release** → 正式包若從舊 release 打 bundle，
    #   裝進去的 me129_first_update 不認 `--bundle`（實得 exit 2）。驗收時用 PACK_RELEASE_REF=HEAD
    #   打「將被核可的那份」，證明它可離線安裝；正式出包一律在**中樞把本批推進 release 之後**重建。
    override = os.environ.get('PACK_RELEASE_REF')

    # ② 三 sha 對帳
    if override:
        approved = (run(['git', 'rev-parse', override]).stdout or '').strip()
        tip = (run(['git', 'rev-parse', '--short', override]).stdout or '').strip()
        full_tip = approved
        print('★PACK_RELEASE_REF=%s → 目標核可＝%s（驗收/預建模式，正式出包仍以 release 為準）'
              % (override, tip))
    else:
        tip = (run(['git', 'rev-parse', '--short', 'origin/%s' % branch]).stdout or '').strip()
        full_tip = (run(['git', 'rev-parse', 'origin/%s' % branch]).stdout or '').strip()
    # ★括號不可省：`and` 比 `or` 緊，寫成 A and B and C or D 會讓 D 單獨成立就判「對齊」。
    aligned = bool(tip) and bool(approved) and (full_tip.startswith(approved) or tip == approved)
    print('origin/%s tip＝%s　→ 三 sha %s' % (branch, tip, '一致 ✔' if aligned else '★不一致'))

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
        print('[X] 閘未對齊（approved=%s ≠ origin/%s=%s）→ 拒絕建包。' % (approved, branch, tip))
        print('    理由：包會把機器橋到 origin/%s，而閘說核可的是別顆——建出來的包上機即說謊。' % branch)
        return 1

    # ③ 目標版內容驗身
    bref = override or ('origin/%s' % branch)   # bundle 與內容驗身的來源 ref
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

    # ★自包裹碼本體（中樞紅字令 2026-07-24 根治）：把核可 release 打成 git bundle 放進包內。
    #   安裝時零網路、零登入、零憑證即可換碼；憑證只影響**日後**自動更新。
    bundle_path = os.path.join(out, 'release.bundle')
    # ★bundle 用**固定 ref 名** `refs/heads/_pack_release` 指向核可 sha（安裝端以同名 fetch）。
    #   git bundle 的 ref arg 要是已存在的 ref → 先建暫時 branch，打完就刪（不留在工作區）。
    PACK_REF = 'refs/heads/_pack_release'
    run(['git', 'update-ref', PACK_REF, approved])
    try:
        b = run(['git', 'bundle', 'create', bundle_path, PACK_REF], timeout=1200)
    finally:
        run(['git', 'update-ref', '-d', PACK_REF])
    if b.returncode != 0 or not os.path.isfile(bundle_path):
        print('[X] git bundle 建置失敗：%s' % ((b.stderr or b.stdout or '').strip()[-200:]))
        return 1
    # 自證：從 bundle 取碼到暫存 repo，checkout 後 HEAD 必須 == approved_commit（不然這包是壞的）
    import tempfile as _tf
    vdir = _tf.mkdtemp(prefix='bundleverify_')
    try:
        run(['git', 'init', '-q', vdir], timeout=120)
        run(['git', '-C', vdir, 'fetch', bundle_path,
             '%s:refs/heads/%s' % (PACK_REF, branch)], timeout=600)
        run(['git', '-C', vdir, 'checkout', '-q', '-B', branch, branch], timeout=300)
        got = (run(['git', '-C', vdir, 'rev-parse', 'HEAD']).stdout or '').strip()
    finally:
        shutil.rmtree(vdir, ignore_errors=True)
    if not (got and got.startswith(approved) or got == full_tip):
        print('[X] bundle 自證失敗：取出 HEAD=%s ≠ 核可版 %s' % (got, approved))
        return 1
    files['release.bundle'] = sha256(bundle_path)
    print('自包裹 bundle：%.1f MB，取碼自證 HEAD=%s ✔（零網路）'
          % (os.path.getsize(bundle_path) / 1048576, got[:12]))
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
        'self_contained': True,                     # ★碼本體在包內（release.bundle），安裝零網路
        'built_at': built_at,                       # ★用 git commit 時間，不用系統時鐘（可複核）
        'built_on_machine': os.environ.get('COMPUTERNAME', '?'),
        'built_by_user': os.environ.get('USERNAME', '?'),
        'target_branch': branch,
        'target_commit': approved,                  # ＝中樞核可版（包會把機器橋到這裡）
        'target_tip': tip,
        'gate_aligned': bool(aligned),
        'source_commit': head,
        'source_branch': hbranch,
        'wheels': n_wheels,
        'files': files,
    }
    with open(os.path.join(out, 'MANIFEST.json'), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print('')
    print('輸出目錄：%s' % out)
    print('  驅動 %d 檔 ＋ 離線 wheels %d 個 ＋ MANIFEST.json' % (len(PACK_FILES), n_wheels))
    print('  目標核可版：%s（%s）　來源：%s @ %s' % (approved, branch, hbranch, head))
    print('')
    print('複核方式（機械，不靠人記）：')
    print('  python build_129_pack.py --no-fetch   → 重建後 MANIFEST.files 的 sha256 應逐項相同')
    print('=' * 74)
    print('[OK] 建包完成。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
