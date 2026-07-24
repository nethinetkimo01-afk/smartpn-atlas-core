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
              'OPERATIONS_129.md')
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
    ap.add_argument('--out', default=None, help='輸出目錄（預設：桌面\\deploy_129）')
    ap.add_argument('--no-fetch', action='store_true', help='不 fetch（離線複核用；預設會先 fetch）')
    ap.add_argument('--allow-unaligned', action='store_true',
                    help='演練用：三 sha 未對帳也建包（正式建包禁用，會在 MANIFEST 上標記）')
    a = ap.parse_args()
    out = os.path.abspath(a.out or os.path.join(desktop(), 'deploy_129'))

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
    if g.returncode != 0:
        print('[X] 讀不到 origin/main:00_HANDOFF/RELEASE_GATE.json')
        return 1
    gate = json.loads(g.stdout)
    approved = (gate.get('approved_commit') or '').strip()
    branch = (gate.get('approved_branch') or 'release').strip()
    last_good = (gate.get('last_good_commit') or '').strip()
    print('中樞閘：approved_branch=%s　approved_commit=%s　last_good=%s' % (branch, approved, last_good))

    # ② 三 sha 對帳
    tip = (run(['git', 'rev-parse', '--short', 'origin/%s' % branch]).stdout or '').strip()
    full_tip = (run(['git', 'rev-parse', 'origin/%s' % branch]).stdout or '').strip()
    # ★括號不可省：`and` 比 `or` 緊，寫成 A and B and C or D 會讓 D 單獨成立就判「對齊」。
    aligned = bool(tip) and bool(approved) and (full_tip.startswith(approved) or tip == approved)
    print('origin/%s tip＝%s　→ 三 sha %s' % (branch, tip, '一致 ✔' if aligned else '★不一致'))
    if not aligned and not a.allow_unaligned:
        print('[X] 閘未對齊（approved=%s ≠ origin/%s=%s）→ 拒絕建包。' % (approved, branch, tip))
        print('    理由：包會把機器橋到 origin/%s，而閘說核可的是別顆——建出來的包上機即說謊。' % branch)
        return 1

    # ③ 目標版內容驗身
    missing = [p for p in TARGET_MUST_HAVE
               if run(['git', 'cat-file', '-e', 'origin/%s:%s' % (branch, p)]).returncode != 0]
    if missing:
        print('[X] 目標版 origin/%s 缺這些檔 → 這包上機會在半路才發現：%s' % (branch, '、'.join(missing)))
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
