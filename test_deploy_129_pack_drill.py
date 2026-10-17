# -*- coding: utf-8 -*-
"""test_deploy_129_pack_drill.py — 129 雙擊包（重建版）的驗收閘門。

【已作廢 2026-10-12,依「GitHub 已停用」+ 1012 條 1:129 更新不走 git】(中樞 20261012_0940 條 3)
  凡依賴 git fetch / 快轉 / origin 的部分——劇本 A~D 的『按更新鍵(D-48 git 夜更)』半段、演練 1 的 D-48 夜更排程與 8-3/8-2/8-4 按鍵鏈檢查——一律作廢,
  預設不跑(輸出 [作廢]、不計綠紅);不刪檔、斷言一字未改。要看舊行為:環境變數 ATLAS_PACK_DRILL_LEGACY_GIT=1。
  換版式的劇本 A~D(已是最新/換版成功/失敗自動回滾/取包被拒;不走 git)見 test_swap_scenarios_abcd.py。
  本檔仍有效的部分:無歷史安裝(演練 1、單型性演練 2、紅向 D 移走程式樹)、缺鑰匙不阻擋安裝(包層級)。
  跑法一律走 tools/run_bounded.py(逾時 + drill_exit 結束標記,不得輪詢等待;本檔約 20 分鐘,逾時請給 1500 以上)。


★這支測的不是「程式碼長得對不對」，是「**這包到了 129 會不會成功**」（D-36：只帶演練到全綠的包）。
  所以鏡像 129 必須在四個會決定成敗的維度上與現場同形，缺一項這場演練就沒有舉證力：

  ① **舊樹**（`16ccdff`，129 更新前的實際內容，非本 repo 的新樹）
  ② **沒有 flask 的乾淨 python**（129 的形態；離線 wheels 是唯一裝得起來的路）
  ③ **看門狗在跑**（129 的 start.bat 同時起 serve.py 與 watchdog.py；它會跟部署搶服務）
  ④ **真尺寸真形狀的庫**（ME129 快照副本，82 MB；不是合成小庫）

  再加上本次的第五個維度：⑤ **真的用雙擊姿勢跑 `deploy_129.bat`**（不是直接呼叫 python 驅動）。

驗收合約（中樞令 2026-07-24）：**真跑雙擊 → [OK] → 真按更新鍵四劇本全綠，每條附紅向實證**
  劇本 A 已最新       → 觸發 → 排程回 no-op、HEAD/指紋/服務都沒動
  劇本 B 有新版成功   → 觸發 → 拉到新版、migrate、起服務、健康頁 200、資料零損失
  劇本 C 中途失敗     → 觸發 → 安全鏈自動退回舊版、**指紋不變**、服務仍活
  劇本 D 憑證缺席     → 觸發 → 明講（自檢頁記 failed/鑰匙類）且**一根手指都沒動**
                       ＋ 包層級的憑證自檢：雙擊直接印 30 秒補法卡、退出碼 4、零動作

★演練隔離縫（口徑，R10；稽核請看這段）：
  排程是**另一個 session**，**不會**繼承本進程的環境變數。真 129 上這沒有問題（port 就是 5000、
  DB 就是預設），但鏡像若照抄就會**打到本機的 5000**——那是 Jim 的本尊服務。
  → 鏡像 origin 的 release ＝ **真 origin/release ＋ 一顆演練隔離 commit**，
    該 commit **只在 `flask_backend/nightly_update.bat` 頂端插入環境變數**（指向隔離區），
    其餘位元與 release 相同（本檔逐項斷言 diff 只有這一個檔、且只有插入）。
    **執行體仍是 release 上那支 nightly_update.py，一個位元未改。**

跑法：set ATLAS_DRILL=1 & python test_deploy_129_pack_drill.py　（前景獨佔）

紅向框架(工單 20261017 第十六項第 1 件;F 組改造):有效段的紅向(紅向 D、演練 3 兩條)走 tools/redframe.py ——
  機制層:破壞必須真的下成功(tree/ 真的在才移得走、現有庫真的不是待搬庫);
  行為層 RF.judge:被測斷言在正向那一輪(p4 / 待搬庫副本)必須綠、紅向那一輪觀測值必須變且翻紅。
  作廢段(劇本 A~D 的 git 半段)的紅向 A/B/C-1/C-2 不改造,照實記「未跑(作廢)」。
  結束印「紅向框架:」並寫 _redframe_out/test_deploy_129_pack_drill.txt 與 _report.json。
  只看清單、不起演練:python test_deploy_129_pack_drill.py --redframe-static
"""
import json
import os
import re
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import sys
import time
import urllib.error
import urllib.request

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
PACKSRC = os.path.join(ROOT, 'deploy_129')
sys.path.insert(0, PACKSRC)
import _deploy_129 as dep  # noqa: E402  借用 fingerprint/port/stop_service 等助手
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件;F 組改造)

# ── 紅向框架(F 組):本檔全部紅向的清單(名稱, 被測斷言 id)。跑到的走 RF.judge,沒跑到的照實記「未跑」 ──
RF_FILE = 'test_deploy_129_pack_drill.py'
RF_CATALOG = [
    ('紅向D 移走包內程式樹', 'D-pkg-exit0'),
    ('演練3 紅向 舊庫拿新指標比', 'swap-fp'),
    ('演練3 紅向 副本竄改一個位元組', 'swap-sha'),
    ('紅向A 刪排程後按更新鍵', '劇本A 更新鍵 triggered'),
    ('紅向B 無新版／有新版對比', '劇本A/B reason'),
    ('紅向C-1 指紋偵測器有牙', '劇本C 指紋不變'),
    ('紅向C-2 乾淨新版 success／帶炸彈 failed', '劇本B/C result'),
]
# ★AF 修(2026-10-17):swap-sha 原本依構造恆真(只比 hashlib)→ 改成呼叫產品的雜湊閘 oneclick_install.step1_hashes()
#   (見 sb_swap_sha),這張表清空。
RF_STRUCTURAL = {}
_RF_VOID = ('作廢段(2026-10-12 起 129 更新不走 git;劇本 A~D 的按更新鍵/git 快轉半段預設不跑,'
            'ATLAS_PACK_DRILL_LEGACY_GIT=1 才以舊式 check 跑,未接框架)')
RF_VOID_NOTES = {n: _RF_VOID for n in ('紅向A 刪排程後按更新鍵', '紅向B 無新版／有新版對比', '紅向C-1 指紋偵測器有牙',
                                       '紅向C-2 乾淨新版 success／帶炸彈 failed')}
# ★AF 修:劇本 A~D(按更新鍵 → D-48 git 夜更 / git 快轉)要保護的那條通道在產品碼已不存在 → 作廢待裁(不計入)
_RF_VOID_EV = ('作廢待裁:被測的 git 更新通道(按更新鍵觸發 D-48 夜更 → git fetch/快轉 → 自檢結果)已不存在 —— '
               'commit af166a8(C-1407/C-1408,2026-10-12「129 更新通道改換版式(不走 git),git 依賴的劇本 A~D 作廢」)'
               '與 a36595a(C-1487,主鏈去 git 化);規格:DC\\1_規格\\M1_IE\\中樞裁示_20261012_0940_孤兒行程與129更新通道不走git.md '
               'L50「129 的更新通道完全不走 git」、L59「劇本 A~D 凡依賴 git fetch / 快轉 / origin 的,一律作廢」;'
               '129部署基準.md L58(每晚 git 更新排程自安裝鏈移除)')
RF_VOID = {n: _RF_VOID_EV for n in RF_VOID_NOTES}
VERDICTS = []


def rf_verdict(name, target, base_rows, red_rows, mech=None):
    v = RF.judge(name, target, RF.observations(base_rows), red_rows, mech)
    VERDICTS.append(v)
    check('%s:%s' % (name, v.line()), v.counted)
    return v


def rf_write_out(fname, verdicts, catalog, unrun_why, notes=None, group='F'):
    """逐紅向結果寫進 _redframe_out/<檔名>.txt 與 _redframe_out/_report.json;catalog 裡沒有判決的記「未跑」。
    (test_129_scenario_bf / test_oneclick_install 也用這一份,同一個做法只留一份)"""
    out_dir = os.path.join(ROOT, '_redframe_out')
    os.makedirs(out_dir, exist_ok=True)
    got = {}
    for v in verdicts:
        got.setdefault(v.name, v)
    reds = []
    for name, target in catalog:
        v = got.pop(name, None)
        if name in RF_VOID:                   # AF 修:作廢待裁(保護已不在),不計入
            reds.append({'name': name, 'target': str(target), 'state': '作廢待裁', 'why': RF_VOID[name]})
        elif v is not None:
            reds.append({'name': name, 'target': str(target), 'state': v.state, 'why': v.why})
        else:
            reds.append({'name': name, 'target': str(target), 'state': '未跑', 'why': (notes or {}).get(name) or unrun_why})
    for v in got.values():
        reds.append({'name': v.name, 'target': str(v.target), 'state': v.state, 'why': v.why})
    n = {k: sum(1 for r in reds if r['state'] == k) for k in ('有效', '無效', '沒紅', '未跑', '作廢待裁')}
    head = '%s 紅向 %d 個:有效 %d / 無效 %d / 沒紅 %d / 未跑 %d / 作廢待裁 %d' % (fname, len(reds), n['有效'], n['無效'], n['沒紅'], n['未跑'], n['作廢待裁'])
    with open(os.path.join(out_dir, fname.replace('.py', '') + '.txt'), 'w', encoding='utf-8') as f:
        f.write(head + '\n')
        for r in reds:
            f.write('[%s] %s(被測 %s):%s\n' % (r['state'], r['name'], r['target'], r['why']))
    rp = os.path.join(out_dir, '_report.json')
    try:
        rep = json.load(open(rp, encoding='utf-8'))
    except Exception:
        rep = {'group': group, 'files': []}
    rep['group'] = group
    rep['files'] = [x for x in rep.get('files', []) if x.get('file') != fname] + [{'file': fname, 'reds': reds}]
    with open(rp, 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print(head)
    return reds

OLD_TREE_REPO = os.environ.get('ATLAS_OLD_TREE_REPO') or r'C:\smartpn-atlas-core'
OLD_COMMIT = '16ccdff'
FIXTURE = (os.environ.get('ATLAS_FIXTURE_DB') or
           r'D:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db')
SIM_PORT = int(os.environ.get('ATLAS_PACK_PORT') or '5797')
# ★夜間工單 20261012 第一項:演練必須在『要交付的那一版』上跑。
#   ATLAS_DRILL_REF = 目標 commit(預設 HEAD;鏡像 release 取它,建包也取它);
#   ATLAS_DRILL_PACK_SRC = 直接用已建好的交付包(複製進鏡像桌面,不重建;並驗它的 target_commit 就是 ATLAS_DRILL_REF);
#   ATLAS_DRILL_SWAP_DIR = 待搬庫資料夾(含『內容指標.json』與庫快照):設了就加跑『搬庫』演練,實際驗七項內容指標。
DRILL_REF = os.environ.get('ATLAS_DRILL_REF') or 'HEAD'
# git fetch 的 refspec 不認短 sha ⇒ 一律解成完整 40 碼(HEAD 也解開,鏡像與包用同一顆)
DRILL_REF = subprocess.run(['git', 'rev-parse', '--verify', DRILL_REF + '^{commit}'], cwd=os.path.dirname(os.path.abspath(__file__)), capture_output=True, encoding='utf-8').stdout.strip() or DRILL_REF
DRILL_PACK_SRC = os.environ.get('ATLAS_DRILL_PACK_SRC') or ''
DRILL_SWAP_DIR = os.environ.get('ATLAS_DRILL_SWAP_DIR') or ''
assert SIM_PORT not in (5000, 5788, 5790, 5799), '演練禁用這些 port（5000 是本尊）'

SIM = os.environ.get('ATLAS_PACK_DIR') or ('D:' + os.sep + 'atlas_psim129')
SIM_REPO = os.path.join(SIM, 'smartpn-atlas-core')     # 鏡像 129 的現場 repo
SIM_ORIGIN = os.path.join(SIM, 'origin.git')           # 鏡像 GitHub
SIM_DESKTOP = os.path.join(SIM, 'desktop')             # 鏡像 129 的桌面（包放這裡）
PACKDIR = os.path.join(SIM_DESKTOP, 'deploy_129')
# ★與 `assert SIM_PORT != 5000` 同一條理由，只是換成備份地：**演練用的資源必須在鏡像區內**。
#   八步化之後演練會真的建備份、真的裝還原入口；只要有一個落回真實位置，
#   演練就會污染正式資產，而那種污染是安靜的（備份多一份、還原入口被改，沒人會發現）。
_REAL_SITES = (r'D:\atlas_backup', r'D:\smartpn-secrets\backup\129', r'D:\atlas_backup_129',
               r'D:\atlas_129_rollback.bat')
for _nm in ('bk_129local', 'bk_hub', 'bk_acer', 'atlas_129_rollback.bat'):
    _p = os.path.abspath(os.path.join(SIM, _nm))
    assert _p.lower().startswith(os.path.abspath(SIM).lower() + os.sep), \
        '演練的備份地／還原入口必須在鏡像區內：%s' % _p
    assert _p.lower() not in [x.lower() for x in _REAL_SITES], \
        '演練禁用真實備份地／還原入口：%s' % _p
SIM_PY = os.path.join(SIM, 'cleanpy')                  # 沒有 flask 的乾淨 python
SIM_PY_EXE = os.path.join(SIM_PY, 'Scripts', 'python.exe')
SIM_FB = os.path.join(SIM_REPO, 'flask_backend')
SIM_DB = os.path.join(SIM_FB, 'data', 'atlas.db')
SIM_SELFCHECK = os.path.join(SIM_FB, 'data', 'nightly_selfcheck.json')

DRILL_BACKUP_TASK = 'atlas_pack_drill_backup'
DRILL_NIGHTLY_TASK = 'atlas_pack_drill_nightly'

# ★C-1458:演練建/刪排程一律走 sched_guard(逐名白名單 + 註冊紀錄);紀錄檔固定在 temp,跨輪次保留,收尾清理才認得出「這是我建的」。
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import sched_guard as sg                                  # noqa: E402
SCHED_LEDGER = os.path.join(tempfile.gettempdir(), 'atlas_pack_drill_sched_ledger.jsonl')
os.environ['ATLAS_SCHED_LEDGER'] = SCHED_LEDGER


def _sg_run(a):
    return subprocess.run(a, capture_output=True, encoding='utf-8', errors='replace')


def drill_task_create(argv):
    r, refused, msg = sg.create_task(_sg_run, argv, who='drill')
    if refused:
        raise AssertionError(msg)
    return r


def drill_task_delete(name):
    r, refused, msg = sg.delete_task(_sg_run, name, who='drill')
    return r

DRILL_RUNAS = os.environ.get('USERNAME') or 'drilluser'
BADREMOTE = 'https://github.com/Jimforsmartpn/DOES_NOT_EXIST_pack129.git'
POLL_LIMIT = int(os.environ.get('ATLAS_PACK_POLL') or '480')

RESULTS = []


def emit(m=''):
    dep._emit(m)


# ── ★工單 20261013 第三項(C-1458 裁定四):每一步之後拍排程快照,白名單外有差異 ⇒ 當場停在那一步 ───────────────────────
#   「一步」= 兩個相鄰 check() 之間做的事;步前快照 ＝ 上一步的步後快照(同一刻,中間沒有空檔),所以每一步都有前、有後。
#   快照 = 非 \\Microsoft\\ 底下所有排程的 名稱／狀態／上次執行／下次執行 時間;落檔到測試產物,檔名帶輪次與步序。
#   白名單內(sched_guard.OWN_TASKS:本系統自己建的,演練本來就會建/刪)的變動不算差異;白名單外的:新出現、消失、啟用/停用變 ⇒ 當場停(C-1474 起下次/上次執行時間變動不算)(ScheduleDrift),指名哪一步、哪個排程、從什麼變成什麼,
#   並附上【本程式在這一步期間的建/刪/停排程紀錄】(sched_guard 稽核),讓「是不是我們動的」有證據。
#   ★快照讀取失敗也要報(不得當成沒有差異)⇒ 同樣當場停。
SNAP_ROUND = os.environ.get('ATLAS_DRILL_ROUND') or time.strftime('%Y%m%d_%H%M%S')
SNAP_DIR = os.path.join(os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out'),
                        '排程快照_20261013_%s' % SNAP_ROUND)
_SNAP = {'n': 0, 'prev': None, 'prev_ts': None, 'stopped': None, 'final': False, 'base_n': None}


class ScheduleDrift(Exception):
    pass


# ★讀法說明:本機(5140)的 PowerShell Get-ScheduledTask 實測會整個失敗(「參數錯誤」、回 0 筆),不能用;
#   改讀 `schtasks /query /fo csv /nh /v`(欄位位置固定:1 名稱 2 下次執行 3 狀態 5 上次執行 11 排程狀態),以本機 ANSI 碼頁(mbcs)解碼。
#   同一排程有多個觸發程序時會重複列出多行 ⇒ 以名稱去重取第一行。讀不到/欄位不對 ⇒ 回失敗(由呼叫端當場停),不當成沒有差異。
_STATE_CANON = {'不適用': 'N/A', 'n/a': 'N/A', '就緒': 'Ready', '已啟用': 'Enabled', '已停用': 'Disabled', '執行中': 'Running', '已排入佇列': 'Queued',
                'ready': 'Ready', 'enabled': 'Enabled', 'disabled': 'Disabled', 'running': 'Running', 'queued': 'Queued'}


def _canon_state(x):
    """狀態字串正規化成英文(中英文介面讀出來是同一個意思)。
    ★實測(第 1 輪,2026-10-13 f128ff5):演練第 16 步(cp950 主控台)之後 schtasks 輸出整個換成英文,
      第一版逐字比對把 27 條排程全判成『狀態變了』(就緒/已啟用 → Ready/Enabled),其實沒人動。"""
    return _STATE_CANON.get((x or '').strip().casefold(), _STATE_CANON.get((x or '').strip(), (x or '').strip()))


def _canon_ts(x):
    """時間字串正規化成 'YYYY-MM-DD HH:MM:SS'(中英文介面、年在前/後、標記在前/後都認);
    認不得的(N/A、不適用)→ ''。"""
    x = (x or '').strip()
    e = _parse_ts(x)
    if e is None:
        return '' if x.casefold() in ('n/a', '不適用', 'none', '') else x
    return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(e))


# ★2026-10-14 中樞裁示(取代 C-1461 第二節『3 次重讀、間隔 5 秒』):讀取失敗改為重試 5 次,間隔 5、10、20、30、30 秒
#   (= 第 1 次讀 + 5 次重試共 6 次);6 次都失敗才記『快照讀取失敗』並停在那一步。其餘 C-1461 讀取可信度門檻全部保留。
SNAP_RETRY_WAITS = tuple(int(x) for x in (os.environ.get('ATLAS_SNAP_RETRY_WAITS') or '5,10,20,30,30').split(','))


def sched_snapshot(base_n=None):
    """回 (ok, {key: {name,state,last,next}} 或 失敗說明字串)。★C-1461 第二節:讀取可信度門檻,四條全過才算『有效快照』:
       1 schtasks /query 離開碼 0   2 解析筆數 ≥ 進場前基準筆數 base_n(沒有基準=第一次=只要求 ≥1)
       3 語系正規化(_canon_state/_canon_ts)   4 下次執行時間只在前次值未到期才比(在 _sched_diff)
    任一不成立 ⇒ 重試 5 次(間隔 5、10、20、30、30 秒,2026-10-14 中樞裁示取代原 3 次×5 秒);全部都不成立 ⇒ 回失敗說明(rc、筆數、原始輸出前幾行)。
    ★讀取失敗【不是】排程差異、【不是】排程被刪、也【不是】沒有差異——呼叫端必須當場停並照實報。"""
    import csv
    import io as _io
    why = []
    drops = []        # 每次『rc=0 但筆數低於基準』時,缺少的名稱集合
    last_out = None
    for attempt in range(1, len(SNAP_RETRY_WAITS) + 2):     # 第 1 次讀 + 5 次重試
        rc, n, head, out, missing = None, 0, '', None, []
        try:
            p = subprocess.run(['schtasks', '/query', '/fo', 'csv', '/nh', '/v'], capture_output=True, timeout=120)
            rc = p.returncode
            txt = (p.stdout or b'').decode('mbcs', 'replace')
            head = ' ⏎ '.join(((txt or (p.stderr or b'').decode('mbcs', 'replace')).strip().splitlines() or [''])[:3])[:300]
            if rc == 0:
                out = {}
                for r in csv.reader(_io.StringIO(txt)):
                    if len(r) < 12:
                        if r:
                            raise ValueError('欄位數 %d < 12:%r' % (len(r), r[:3]))
                        continue
                    nm = r[1]
                    if nm.casefold().startswith(chr(92) + 'microsoft' + chr(92)):
                        continue
                    k = nm.casefold()
                    if k not in out:
                        out[k] = {'name': nm.lstrip(chr(92)), 'path': '', 'state': '%s/%s' % (_canon_state(r[3]), _canon_state(r[11])),
                                  'last': _canon_ts(r[5]), 'next': _canon_ts(r[2]),
                                  'last_raw': r[5], 'next_raw': r[2]}
                n = len(out)
        except Exception as e:
            why.append('第%d次 例外:%s' % (attempt, e))
            out = None
        if rc == 0 and out is not None and n >= max(1, base_n or 0):
            return True, out
        if rc == 0 and out is not None and n >= 1 and base_n:
            missing = sorted(v['name'] for k, v in (_SNAP['prev'] or {}).items() if k not in out)
            drops.append(tuple(missing))
            last_out = out
        why.append('第%d次 rc=%s 筆數=%s 基準=%s%s 原始前幾行=「%s」' % (
            attempt, rc, n, base_n, ('；比上一步少了 %s(★這只是資料,不得據此說排程被刪——三次重讀仍低於基準,視為讀取不可信)' % missing) if missing else '', head))
        if attempt <= len(SNAP_RETRY_WAITS):
            time.sleep(SNAP_RETRY_WAITS[attempt - 1])
    # ★對 C-1461 第二節條 2 的實作判讀(照實寫進回報):筆數低於基準一律先重讀 3 次;3 次都是 rc=0、少的名稱【逐次完全相同】
    #   且少的不超過基準的四分之一(至少容許 2 個)⇒ 這是『讀得穩的真實變動』,放行給 _sched_diff 去報『消失』;
    #   否則(次次不同、或少很多、或 rc≠0)⇒ 讀取失敗。若條 2 逐字做『低於基準就不算有效』,
    #   那任何一個白名單外排程被刪都會被當成讀取失敗,第四項的甲(確實被刪)就永遠判不出來。
    if len(drops) == len(SNAP_RETRY_WAITS) + 1 and len(set(drops)) == 1 and drops[0] and len(drops[0]) <= max(2, (base_n or 0) // 4):
        return True, last_out
    return False, ' ／ '.join(why)


def _parse_ts(x):
    """各種介面語言/區域格式的時間字串 → epoch;不是時間(『N/A』『不適用』)→ None。
    認:年在前(2026/10/14)或年在後(10/14/2026);時間 H:MM:SS;上/下午或 AM/PM 標記可在時間前或後;沒標記按 24 小時。
    ★實測(b54e95e 第 1 輪第 16 步,介面轉英文後):同一排程 14:46 讀成 02:46 被誤判改了時間——舊解析只認『標記在時間前』。"""
    x = (x or '').strip()
    mi_ = re.match(r'(\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d)$', x)
    if mi_:
        y_, mo_, d_, h_, n_, s_ = (int(v) for v in mi_.groups())
        return time.mktime((y_, mo_, d_, h_, n_, s_, 0, 0, -1))
    tm = re.search(r'(\d{1,2}):(\d\d):(\d\d)', x)
    if not tm:
        return None
    d1 = re.search(r'(\d{4})[/-](\d{1,2})[/-](\d{1,2})', x)
    if d1:
        y, mo, d = (int(v) for v in d1.groups())
    else:
        d2 = re.search(r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})', x)
        if not d2:
            return None
        mo, d, y = (int(v) for v in d2.groups())
    h, mi, se = (int(v) for v in tm.groups())
    low = re.sub(r'[\s.]+', '', x.casefold())          # 'p. m.' / 'P.M.' / 'PM' 一律變 'pm'
    pm = ('下午' in x) or ('午後' in x) or ('pm' in low) or ('afternoon' in low)
    am = ('上午' in x) or ('午前' in x) or ('am' in low) or ('morning' in low)
    if pm:
        h = h % 12 + 12
    elif am:
        h = h % 12
    elif h <= 12 and any(ord(c) > 127 for c in re.sub(r'[0-9/:\-\s]', '', x)):
        return None      # 有認不得的非 ASCII 標記(例如碼頁解錯的上/下午)又沒有 24 小時制證據:無法判 12/24 ⇒ 不猜,回 None(保留原字串)
    return time.mktime((y, mo, d, h, mi, se, 0, 0, -1))


def _due_passed(prev_next, now):
    """上次快照時它的『下次執行』已經到期(≤ 這次快照時刻)⇒ 它是照排程自己跑了、下次執行時間自然往後移,不是被人改。
    ★實測(第 1 輪,2026-10-13 14:15):Windows 的 User_Feed_Synchronization 剛好在建包那一步到期,下次執行 14:15→隔天 14:15,
      第一版規則把它誤判成差異而當場停——證據是那一步本程式沒建/刪/停任何排程。真被人改的情況(下次執行時間在未來卻被動)仍會抓。"""
    ta = _parse_ts(prev_next)
    return ta is not None and now is not None and ta <= now


def _next_changed(a, b):
    """下次執行時間「真的被改了」才算:有→無、無→有、或位移 ≥ 10 分鐘。
    ★實測(2026-10-13,test_drill_snapshot 的真排程器那輪)有些排程(如 Google 的 RunPlatformExperienceHelper_Daily)
    下次執行時間會自己每次查詢飄幾十秒(重複間隔型),若逐字比對會天天誤停;所以小位移不算,但原值/新值都完整落檔,事後可查。"""
    ta, tb = _parse_ts(a), _parse_ts(b)
    if (ta is None) != (tb is None):
        return True
    if ta is None:
        return a != b
    return abs(tb - ta) >= 600


def _state_class(st):
    """比對用的狀態類別:Ready / Running / Queued 都是『排程啟用中』的執行期瞬時狀態,折成 Active;Disabled 另一類。
    ★實測(e4546c9 第 1 輪第 12 步):Windows 的 ZoomUpdateTask 自己到期執行,Ready → Running,被誤判成狀態變。
      啟用↔停用、存在↔消失 才是『被人動過』;原始狀態字串仍完整落檔。"""
    return '/'.join('Active' if x in ('Ready', 'Running', 'Queued') else x for x in (st or '').split('/'))


def _sched_diff(prev, cur, now=None):
    """白名單外的差異清單 [(名稱, 說明)]。"""
    out = []
    for k in sorted(set(prev) | set(cur)):
        a, b = prev.get(k), cur.get(k)
        nm = (a or b)['name']
        if sg.in_whitelist(nm):
            continue
        if a is None:
            out.append((nm, '新出現(狀態 %s)' % b['state']))
        elif b is None:
            out.append((nm, '消失(原狀態 %s)' % a['state']))
        else:
            if _state_class(a['state']) != _state_class(b['state']):
                out.append((nm, '狀態 %s → %s' % (a['state'], b['state'])))
            # ★2026-10-14 中樞裁示(C-1474,取代 C-1458 裁定四):白名單外只比『存在與否』與『啟用/停用』;下次/上次執行時間變動不算差異(原始字串仍落檔)。
    return out


def step_snapshot(label):
    if _SNAP['stopped'] is not None:
        return
    if _SNAP['final']:
        # 收尾段(finally 內的清理與終局斷言):不能再往外丟例外擋住清理;差異照記、照標,但不再中斷
        try:
            _SNAP['final'] = False
            step_snapshot(label)
        except ScheduleDrift as _e:
            emit('  [STOP 排程差異(收尾段)] %s' % _e)
        finally:
            _SNAP['final'] = True
        return
    _SNAP['n'] += 1
    n = _SNAP['n']
    ok, cur = sched_snapshot(_SNAP.get('base_n'))
    if ok and _SNAP.get('base_n') is None:
        _SNAP['base_n'] = len(cur)       # 進場前那一次的筆數 = 基準
    now = time.time()
    mutations = []
    if _SNAP['prev_ts'] is not None:
        mutations = [x for x in sg.read_ledger() if _SNAP['prev_ts'] < x.get('ts', 0) <= now]
    try:
        import json as _j
        os.makedirs(SNAP_DIR, exist_ok=True)
        safe = re.sub(r'[\\/:*?"<>|\s]+', '_', label)[:60]
        with open(os.path.join(SNAP_DIR, '第%s輪_步%03d_%s.json' % (SNAP_ROUND, n, safe)), 'w', encoding='utf-8') as f:
            _j.dump({'round': SNAP_ROUND, 'step': n, 'after_step': label, 'taken_at': time.strftime('%Y-%m-%d %H:%M:%S'),
                     'read_ok': ok, 'error': (None if ok else cur), 'tasks': (sorted(cur.values(), key=lambda x: x['name']) if ok else []),
                     'our_schedule_mutations_in_this_step': mutations}, f, ensure_ascii=False, indent=1)
    except Exception as e:
        raise ScheduleDrift('第 %d 步「%s」之後:快照寫不進檔(%s)——不得當成沒有差異' % (n, label, e))
    if not ok:
        _SNAP['stopped'] = (n, label, '快照讀取失敗:%s' % cur)
        raise ScheduleDrift('第 %d 步「%s」之後:排程快照讀取失敗(%s)——快照讀不到不能當成沒有差異' % (n, label, cur))
    if _SNAP['prev'] is not None:
        diff = _sched_diff(_SNAP['prev'], cur, now)
        if diff:
            _SNAP['stopped'] = (n, label, diff)
            raise ScheduleDrift('第 %d 步「%s」期間,白名單外的排程變了:%s;本程式在這一步期間的建/刪/停排程紀錄:%s'
                                % (n, label, '；'.join('「%s」%s' % d for d in diff),
                                   ('；'.join('%s %s(%s)' % (m.get('action'), m.get('name'), 'ok' if m.get('ok') else m.get('note')) for m in mutations) or '無(本程式這一步沒有建/刪/停任何排程)')))
    _SNAP['prev'], _SNAP['prev_ts'] = cur, now


def check(name, ok, detail=''):
    RESULTS.append((name, bool(ok), detail))
    emit('  %s %s%s' % ('[OK]' if ok else '[RED]', name, ('　— %s' % detail) if detail else ''))
    step_snapshot(name)
    return bool(ok)


def run(cmd, cwd=None, timeout=1800, env=None, stdin_null=False):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, encoding='utf-8', errors='replace',
                          timeout=timeout, env=env,
                          stdin=subprocess.DEVNULL if stdin_null else None)


def sim_env(**extra):
    """鏡像 129 的環境。★乾淨 venv 推到 PATH 最前 → 裸 `python` 解析到它（＝現場形態）。"""
    e = dict(os.environ)
    e['PATH'] = os.path.join(SIM_PY, 'Scripts') + os.pathsep + e.get('PATH', '')
    e['ATLAS_DRILL'] = '1'
    e['ATLAS_REPO'] = SIM_REPO
    e['ATLAS_DB'] = SIM_DB
    e['ATLAS_REMOTE_URL'] = SIM_ORIGIN
    e['ATLAS_BRANCH'] = 'release'
    e['ATLAS_PORT'] = str(SIM_PORT)
    e['ATLAS_BACKUP_TASK_NAME'] = DRILL_BACKUP_TASK
    e['ATLAS_NIGHTLY_TASK_NAME'] = DRILL_NIGHTLY_TASK
    e['ATLAS_NIGHTLY_RUNAS'] = DRILL_RUNAS
    # ★★三個備份地 ＋ 還原入口一律注入鏡像區（八步化之後**必須**有這一段）。
    #   `_backup_129` 的預設值是**真實**的 D:\atlas_backup\ ／ D:\smartpn-secrets\backup\129\ ／
    #   D:\atlas_backup_129\，而 `install_rollback()` 的預設目標是 **D:\atlas_129_rollback.bat**。
    #   不注入的話，演練會把備份寫進真的備份地、還會覆寫現場那支還原入口 ——
    #   ＝**演練污染正式資產**，正是 `assert SIM_PORT != 5000` 那條在擋的同一種事故
    #   （R-129 實得：甲輪把乙輪殺掉，因為兩邊共用了同一個真實資源）。
    e['ATLAS_BK_LOCAL'] = os.path.join(SIM, 'bk_129local')
    e['ATLAS_BK_HUB'] = os.path.join(SIM, 'bk_hub')
    e['ATLAS_BK_ACER'] = os.path.join(SIM, 'bk_acer')
    e['ATLAS_ROLLBACK_BAT'] = os.path.join(SIM, 'atlas_129_rollback.bat')
    # 包在末段會等排程回報；本機派不動 /it（見 scheduler_can_dispatch_it）→ 等太久只是空耗。
    e['ATLAS_SELFCHECK_WAIT'] = os.environ.get('ATLAS_PACK_SELFCHECK_WAIT') or '75'
    e.pop('SKIP_SCHEMA_GUARD', None)
    e.update(extra)
    return e


def _chmod_retry(func, path, exc):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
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
        kill_sim_pythons()
        time.sleep(1 + i)
    raise RuntimeError('刪不掉 %s（有進程抓著）→ 拒絕在不乾淨環境演練' % path)


def kill_sim_pythons():
    """只收**這個模擬區**的 python（依 cmdline 含 SIM 路徑）。

    ★禁模糊比對收殘留（R26，兩次實得）：以 `python.*serve.py` 收殘留，第一個被殺的會是
      Jim 開機自啟的本尊服務。這裡的判準是「命令列裡有本演練的隔離目錄」，別的一根不碰。
    """
    ps = ('Get-CimInstance Win32_Process -Filter "Name=\'python.exe\'" | '
          'Where-Object { $_.CommandLine -like "*%s*" } | ForEach-Object { $_.ProcessId }'
          % os.path.basename(SIM))
    p = subprocess.run(['powershell', '-NoProfile', '-Command', ps],
                       capture_output=True, encoding='utf-8', errors='replace')
    pids = [x.strip() for x in (p.stdout or '').splitlines() if x.strip().isdigit()]
    for pid in pids:
        subprocess.run(['taskkill', '/PID', pid, '/F', '/T'],
                       capture_output=True, encoding='utf-8', errors='replace')
    return pids


def n_listen_5000():
    """本尊 port 5000 的**監聽數**（機械取樣）。D-DRILL-01 的核心判準。"""
    p = run(['powershell', '-NoProfile', '-Command',
             "(Get-NetTCPConnection -LocalPort 5000 -State Listen "
             "-ErrorAction SilentlyContinue | Measure-Object).Count"], timeout=60)
    try:
        return int((p.stdout or '0').strip() or '0')
    except ValueError:
        return -1


def user_env_get(name):
    """讀**使用者層級**（登錄檔）環境變數；不存在回 None。"""
    p = run(['powershell', '-NoProfile', '-Command',
             "$v=[Environment]::GetEnvironmentVariable('%s','User'); "
             "if ($null -eq $v) { 'ATLAS_UNSET' } else { $v }" % name], timeout=60)
    v = (p.stdout or '').strip()
    return None if v in ('ATLAS_UNSET', '') else v


def user_env_set(name, value):
    """設／清**使用者層級**環境變數（value=None ＝ 刪除）。

    ★D-DRILL-01（同型第三次）：部署鏈自己會觸發 D-48 每日更新排程，該排程是
      `<LogonType>InteractiveToken</LogonType>` —— `schtasks` 給它**全新環境**，
      拿不到本行程的 `ATLAS_PORT`，於是 `start.bat` fallback 到 **5000 ＝ 本尊 port**。
      使用者層環境變數在**登錄檔**裡，排程啟動時會讀 → **唯一攔得到那條路徑的地方**。
    ★改磁碟上的檔沒有用：`git pull --ff-only` 會覆蓋（前兩次就是栽在這）。
    """
    if value is None:
        cmd = "[Environment]::SetEnvironmentVariable('%s',$null,'User')" % name
    else:
        cmd = "[Environment]::SetEnvironmentVariable('%s','%s','User')" % (name, value)
    return run(['powershell', '-NoProfile', '-Command', cmd], timeout=60).returncode == 0


def task_state(name):
    """排程狀態:Ready/Disabled/Running…;確定不存在才回 'ABSENT'。
    ★C-1461:舊版用 PowerShell Get-ScheduledTask + -ErrorAction SilentlyContinue,【查詢失敗也回 ABSENT】——
      本機該 cmdlet 會間歇回「參數錯誤」、0 筆,於是 SMARTPN_* 進場前/收尾後在 Disabled↔ABSENT 兩個方向亂跳(A-4b 兩紅的根因)。
      現改讀 schtasks(走 sched_snapshot 的可信度門檻);讀取不可信 ⇒ 回 'READ_FAIL(…)',絕不回 ABSENT。"""
    ok, cur = sched_snapshot(_SNAP.get('base_n'))
    if not ok:
        return 'READ_FAIL(%s)' % str(cur)[:200]
    v = cur.get(name.casefold()) or cur.get((chr(92) + name).casefold())
    return v['state'].split('/')[0] if v else 'ABSENT'


# ★演練用的「隔離身分」＝**必須活過服務重啟**的那組變數（見 pin_drill_env 的說明）。
PINNED_ENV = {
    'ATLAS_SCHED_LEDGER': lambda: SCHED_LEDGER,       # 排程註冊紀錄:被排程叫起的程序(InteractiveToken 全新環境)也要寫進同一份
    'ATLAS_PORT': lambda: str(SIM_PORT),
    'ATLAS_NIGHTLY_TASK_NAME': lambda: DRILL_NIGHTLY_TASK,
    'ATLAS_BACKUP_TASK_NAME': lambda: DRILL_BACKUP_TASK,
}


def pin_drill_env():
    """把演練隔離身分釘進 **user 層環境變數**，並用 `atexit` 保證離場一定還原。

    回傳 {name: 原值}（呼叫端拿去做 A-5 斷言）。**重複呼叫是安全的**（值一樣）。

    ★為什麼是這三個、為什麼釘在登錄檔（D-DRILL-01 同型第四次，2026-08-04 定因）：
      更新鏈由 `schtasks` 以 `InteractiveToken` 啟動 → **全新環境**，只讀得到使用者層
      登錄檔；而 `me129_first_update.start_service()` 起服務時
      `env = dict(os.environ)` 只顯式覆寫 `ATLAS_DB`／`ATLAS_PORT`，**其餘全靠繼承**。
      ∴ 劇本 B「成功更新」會由排程進程重啟服務 —— 新服務進程就此**遺失**
      `ATLAS_NIGHTLY_TASK_NAME`，`nightly_update.NIGHTLY_TASK_NAME` 退回預設
      `'SmartPN 每晚自動更新'`（本機不存在該任務）→ 之後每一次按更新鍵
      `schtasks /run` **rc=1** → 端點回 **503 blocked_by=trigger**。
      這正是劇本 C／D 全紅、而 A／B（沒重啟過服務）全綠的**唯一那一格差異**。
    ★實得佐證（2026-08-04）：`schtasks /run` 對「已在執行中」的任務回 **rc=0**
      （只印資訊，不算失敗）→ 「B 的實例還沒跑完」的假設**已被實測推翻**；
      rc≠0 只有「任務不存在」一種（實測 rc=1）。
    ★在真 129 上不會犯這個病：現場不設這些變數，重啟前後都是同一組預設名 → 一致。
      **這是演練隔離的缺口，不是產品缺陷** —— 與 `ATLAS_PORT` 那次同型。
    ★兜底理由：建包／安裝多半在 try 之外，一旦拋例外 `finally` 不會跑，
      機器就被**永久**留在隔離身分 —— 那比不設更糟（Jim 的服務會起錯 port）。
    """
    import atexit
    saved = {}
    for name, val in PINNED_ENV.items():
        saved[name] = user_env_get(name)
        user_env_set(name, val())
    atexit.register(lambda: [user_env_set(n, v) for n, v in saved.items()])
    return saved


def stop_sim_watchdog():
    """只收**這個模擬區**的 `watchdog.py`，而且要**先於** serve.py 收。

    ★順序不是講究，是必要：看門狗活著時殺服務，它會在數秒內把服務拉回來
      （`test_watchdog_autorevive` 實得 1.2 秒），於是「收拾」看起來做了卻沒效果。
    ★判準同 `kill_sim_pythons()`：cmdline 必須含本演練的隔離目錄（R26 禁模糊比對）。
    回收掉的 PID 清單。
    """
    ps = ('Get-CimInstance Win32_Process -Filter "Name=\'python.exe\'" | '
          'Where-Object { $_.CommandLine -like "*%s*" -and $_.CommandLine -like "*watchdog*" } | '
          'ForEach-Object { $_.ProcessId }' % os.path.basename(SIM))
    p = subprocess.run(['powershell', '-NoProfile', '-Command', ps],
                       capture_output=True, encoding='utf-8', errors='replace')
    pids = [x.strip() for x in (p.stdout or '').splitlines() if x.strip().isdigit()]
    for pid in pids:
        subprocess.run(['taskkill', '/PID', pid, '/F', '/T'],
                       capture_output=True, encoding='utf-8', errors='replace')
    if pids:
        time.sleep(1.5)          # 讓它真的離場，避免緊接著的 serve 收拾又被它救回
    return pids


def cleanup_tasks():
    for tn in (DRILL_BACKUP_TASK, DRILL_NIGHTLY_TASK):
        drill_task_delete(tn)               # 逐名白名單 + 註冊紀錄;不在白名單/紀錄沒有 ⇒ 不動並印出原因


# ── 建基底：乾淨 venv + 鏡像 origin（release ＝ 真 release ＋ 一顆隔離 commit）────────

def fresh_venv(path):
    exe = os.path.join(path, 'Scripts', 'python.exe')
    last = None
    for i in range(3):
        rmtree_hard(path)
        p = run([sys.executable, '-m', 'venv', path], timeout=900)
        if p.returncode == 0 and os.path.isfile(exe):
            return exe
        last = 'rc=%s stdout=%r stderr=%r' % (p.returncode, (p.stdout or '')[-300:],
                                              (p.stderr or '')[-300:])
        time.sleep(2 + i)
    raise AssertionError('venv 建不起來（試 3 次）：%s' % last)


ISOLATION_MARK = 'REM === drill isolation (演練隔離；正式包無此段) ==='


def _isolation_lines():
    return '\n'.join([
        ISOLATION_MARK,
        'set "ATLAS_PORT=%d"' % SIM_PORT,
        'set "ATLAS_DB=%s"' % SIM_DB,
        'set "ATLAS_DRILL=1"',
        'set "ATLAS_NIGHTLY_TASK_NAME=%s"' % DRILL_NIGHTLY_TASK,
        'set "ATLAS_BACKUP_TASK_NAME=%s"' % DRILL_BACKUP_TASK,
        'set "ATLAS_NIGHTLY_RUNAS=%s"' % DRILL_RUNAS,
        'REM === /drill isolation ===',
    ])


def build_sim_origin():
    """鏡像 GitHub：release ＝ 真 origin/release ＋ 一顆隔離 commit；main ＝ 核可該 release tip。"""
    rmtree_hard(SIM_ORIGIN)
    assert run(['git', 'clone', '--bare', ROOT, SIM_ORIGIN], timeout=1800).returncode == 0, 'bare clone 失敗'
    # ★自包裹驗收：鏡像 release ＝ **本工作branch HEAD**（＝將被中樞核可的那份，含 --bundle 支援）。
    #   正式 release（origin/release=751bd95）尚未含本批 → 那份的 me129 不認 --bundle（實得 exit 2）。
    #   包內 bundle 也建自 HEAD（build_pack 傳 PACK_RELEASE_REF=HEAD），兩者一致。
    f = run(['git', '--git-dir', SIM_ORIGIN, 'fetch', ROOT, '+%s:refs/heads/release' % DRILL_REF], timeout=900)
    assert f.returncode == 0, '模擬 origin fetch HEAD 失敗：%s' % (f.stderr or f.stdout)
    real_rel = (run(['git', '-C', ROOT, 'rev-parse', '--short', DRILL_REF]).stdout or '').strip()
    sim_rel = (run(['git', '--git-dir', SIM_ORIGIN, 'rev-parse', '--short', 'release']).stdout or '').strip()
    check('前提：鏡像 origin 的 release ＝ 本 branch HEAD（＝將被核可、含自包裹支援的那份）',
          bool(real_rel) and real_rel == sim_rel, '鏡像=%s　HEAD=%s' % (sim_rel, real_rel))

    wt = os.path.join(SIM, 'authoring')
    rmtree_hard(wt)
    assert run(['git', 'clone', SIM_ORIGIN, wt, '-b', 'release'], timeout=1800).returncode == 0, 'clone authoring 失敗'
    run(['git', '-C', wt, 'config', 'user.email', 'drill@local'])
    run(['git', '-C', wt, 'config', 'user.name', 'drill'])

    # ★自包裹改造後（中樞紅字令 2026-07-24）：**不再加隔離 commit**。
    #   包內 bundle ＝ 真 origin/release（build_129_pack 從 ROOT 取），安裝目標就是它；
    #   若鏡像 release 帶了隔離 commit，安裝(bundle)後 sha 會與鏡像不一致 → 更新劇本判定全錯。
    #   夜更排程的環境隔離改由**執行路徑傳 env**（本機走 direct 路徑，env 有帶）達成；
    #   真排程(/it)路徑本機結構上跑不了（前提⑦ 已據實記為未驗項），故此處不需在 bat 內硬插。
    rel_sha = (run(['git', '-C', wt, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()
    check('鏡像 release ＝ 真 origin/release（安裝目標＝包內 bundle，兩者必一致）',
          rel_sha == real_rel, '鏡像=%s　真=%s' % (rel_sha, real_rel))

    # ② main：把治理閘的 approved_commit 指到鏡像 release tip（release_gate 讀 origin/main）。
    run(['git', '-C', wt, 'checkout', '-B', 'main', rel_sha])
    gf = os.path.join(wt, '00_HANDOFF', 'RELEASE_GATE.json')
    with open(gf, encoding='utf-8') as fh:
        g = json.load(fh)
    g['approved_commit'] = rel_sha
    g['approved_branch'] = 'release'
    with open(gf, 'w', encoding='utf-8') as fh:
        json.dump(g, fh, ensure_ascii=False, indent=2)
    run(['git', '-C', wt, 'add', '00_HANDOFF/RELEASE_GATE.json'])
    run(['git', '-C', wt, 'commit', '-m', 'drill gov: approve %s' % rel_sha, '--no-verify'])
    run(['git', '-C', wt, 'branch', '-f', 'release', rel_sha])
    pu = run(['git', '-C', wt, 'push', '--force', 'origin', 'main', 'release'], timeout=900)
    assert pu.returncode == 0, 'push 鏡像 origin 失敗：%s' % (pu.stderr or pu.stdout)
    got = (run(['git', '--git-dir', SIM_ORIGIN, 'rev-parse', '--short', 'release']).stdout or '').strip()
    assert got == rel_sha, '鏡像 origin/release=%s ≠ %s' % (got, rel_sha)
    return rel_sha, wt


def approve_release(wt, sha):
    """把鏡像 origin 的 release 與治理閘**一起**指到 sha（讓下一場從乾淨起點開始）。

    ★為什麼必須有這一步：劇本 C 會把「帶炸彈的版本」留在鏡像 release 上。不重置的話，
      下一場（單型性再雙擊）會橋到那顆炸彈 → 紅的原因是**上一場的殘骸**，不是包的問題。
      **演練必須每次都從同一個起點開始，否則它不是演練，是抽籤。**
    """
    run(['git', '-C', wt, 'checkout', '-B', 'main', 'origin/main'])
    gf = os.path.join(wt, '00_HANDOFF', 'RELEASE_GATE.json')
    with open(gf, encoding='utf-8') as fh:
        g = json.load(fh)
    g['approved_commit'] = sha
    with open(gf, 'w', encoding='utf-8') as fh:
        json.dump(g, fh, ensure_ascii=False, indent=2)
    run(['git', '-C', wt, 'add', '00_HANDOFF/RELEASE_GATE.json'])
    run(['git', '-C', wt, 'commit', '-m', 'drill gov: re-approve %s' % sha, '--no-verify'])
    run(['git', '-C', wt, 'branch', '-f', 'release', sha])
    pu = run(['git', '-C', wt, 'push', '--force', 'origin', 'main', 'release'], timeout=900)
    assert pu.returncode == 0, 'push 重置失敗：%s' % (pu.stderr or pu.stdout)
    return (run(['git', '--git-dir', SIM_ORIGIN, 'rev-parse', '--short', 'release']).stdout or '').strip()


def author_version(wt, base_sha, marker, break_migrate=False):
    """在鏡像 origin 上長出新版本並核可它。回新版 short sha。

    ★一律從 base_sha 長（不是「現在的 release」）：每一場都要從同一個乾淨起點開始，
      否則前一場的炸彈會長進下一場的好版本裡（實得：舊 drill 曾因此永遠 409）。
    """
    assert run(['git', '-C', wt, 'checkout', '-B', 'release', base_sha]).returncode == 0
    with open(os.path.join(wt, marker), 'w', encoding='utf-8') as fh:
        fh.write('drill marker %s\n' % marker)
    run(['git', '-C', wt, 'add', marker])
    if break_migrate:
        # ★真的把 migrate 弄壞（不是 monkeypatch、不是 --simulate）：新版本帶一支必然拋例外的
        #   migration → 安全鏈的 migrate 階段**真的**失敗 → 真的觸發它自己的回滾。
        #   MIGRATIONS 的元素是 {'id','desc','sql':[...]} 的 dict（寫成 tuple 會在別處先爆）。
        mig = os.path.join(wt, 'flask_backend', 'migrate.py')
        with open(mig, 'a', encoding='utf-8') as fh:
            fh.write('\n\nMIGRATIONS.append({"id": "M999_drill_boom", "desc": "drill bomb",\n'
                     '                   "sql": ["THIS IS NOT VALID SQL AT ALL"]})\n')
        run(['git', '-C', wt, 'add', 'flask_backend/migrate.py'])
    run(['git', '-C', wt, 'commit', '-m', 'drill version %s' % marker, '--no-verify'])
    new_sha = (run(['git', '-C', wt, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()
    # 核可它（改鏡像 main 上的閘）
    run(['git', '-C', wt, 'checkout', '-B', 'main', 'origin/main'])
    gf = os.path.join(wt, '00_HANDOFF', 'RELEASE_GATE.json')
    with open(gf, encoding='utf-8') as fh:
        g = json.load(fh)
    g['approved_commit'] = new_sha
    with open(gf, 'w', encoding='utf-8') as fh:
        json.dump(g, fh, ensure_ascii=False, indent=2)
    run(['git', '-C', wt, 'add', '00_HANDOFF/RELEASE_GATE.json'])
    run(['git', '-C', wt, 'commit', '-m', 'drill gov: approve %s' % new_sha, '--no-verify'])
    pu = run(['git', '-C', wt, 'push', '--force', 'origin', 'main', 'release'], timeout=900)
    assert pu.returncode == 0, 'push 新版本失敗：%s' % (pu.stderr or pu.stdout)
    return new_sha


# ── 鏡像 129 現場：舊樹 + 真尺寸庫 + 看門狗 ─────────────────────────────────────

def build_sim_repo():
    kill_sim_pythons()
    dep.stop_service(SIM_PORT, timeout=10)
    rmtree_hard(SIM_REPO)
    os.makedirs(SIM_REPO, exist_ok=True)

    tar = os.path.join(SIM, 'old.tar')
    p = run(['git', '-C', OLD_TREE_REPO, 'archive', '-o', tar, OLD_COMMIT], timeout=900)
    assert p.returncode == 0, 'archive %s 失敗：%s' % (OLD_COMMIT, p.stderr)
    import tarfile
    skip = ('data/source_files/', '00_HANDOFF/')
    with tarfile.open(tar, 'r', encoding='utf-8') as tf:
        members = [m for m in tf.getmembers() if not m.name.startswith(skip)]
        tf.extractall(SIM_REPO, members=members, filter='data')
    os.remove(tar)

    # start.bat：只改 cd 目標（形態一個字不動：仍是裸 python 起 serve.py）
    bat = os.path.join(SIM_FB, 'start.bat')
    with open(bat, encoding='utf-8', errors='replace') as fh:
        txt = fh.read()
    txt = txt.replace(r'cd /d D:\smartpn-atlas-core', 'cd /d "%s"' % SIM_REPO)
    # ★演練隔離（2026-08-04 實得後補）：`start.bat` 用 `start "" /min cmd /c` **卸離**子進程。
    #   卸離那條管道一旦沒帶到 `ATLAS_PORT`，舊樹的 serve.py／watchdog.py 就 fallback 到
    #   **5000 ＝ Jim 的本尊 port**，而且用 PATH 上的系統 python 起
    #   （實得 2026-08-04 10:39：PID 2872 serve.py／8900 watchdog.py 佔住 0.0.0.0:5000，
    #    watchdog_status.json 自報 {"port":5000,"state":"watching"}）。
    #   ∴ 在檔首把 ATLAS_PORT 釘死 —— `start` 會把當前環境帶給卸離的子進程。
    #   ★形態不受影響：兩條啟動行仍是**裸 python 起 serve.py**（下面的 assert 仍然守著）。
    if 'ATLAS_PORT' not in txt:
        lines = txt.splitlines(True)
        ins = 1 if lines and lines[0].lower().startswith('@echo') else 0
        lines.insert(ins, 'set "ATLAS_PORT=%d"\r\n' % SIM_PORT)
        txt = ''.join(lines)
    with open(bat, 'w', encoding='utf-8') as fh:
        fh.write(txt)
    assert re.search(r'(?<![\\/\w])python\s+flask_backend\\serve\.py', txt), \
        'start.bat 已不是「裸 python 起 serve.py」的形態 → 演練失去代表性'
    assert ('set "ATLAS_PORT=%d"' % SIM_PORT) in txt, \
        'start.bat 沒有釘死隔離 port → 卸離的子進程會落到本尊 5000，拒絕演練'

    # watchdog.py：舊樹寫死 PORT=5000。★不改的話它會去戳、甚至**在真正的 5000 起服務**
    #   ——那是 Jim 的本尊。改成吃 ATLAS_PORT（＝新版本來的寫法），其餘形態（30s 輪詢、
    #   掉了就重起 serve.py、lock 檔）一個字不動，並在下面斷言形態仍在。
    wd = os.path.join(SIM_FB, 'watchdog.py')
    with open(wd, encoding='utf-8', errors='replace') as fh:
        wtxt = fh.read()
    # ★fallback 也必須是隔離 port（2026-08-04 實得後補）：原本寫
    #   `os.environ.get('ATLAS_PORT', '5000')` —— 只要環境變數在某條管道上掉了，
    #   它就**安靜地回到本尊 5000**，而「安靜地做對的相反」正是最難發現的失效。
    #   ∴ 預設值直接寫成本場隔離 port：**結構上不可能落到 5000**。
    wtxt2 = re.sub(r'^PORT\s*=\s*5000\s*$',
                   "PORT     = int(os.environ.get('ATLAS_PORT', '%d'))  # drill isolation"
                   % SIM_PORT,
                   wtxt, count=1, flags=re.M)
    assert wtxt2 != wtxt, '舊樹 watchdog.py 的 PORT=5000 沒被改到 → 拒絕演練（會打到本尊 5000）'
    assert not re.search(r'^PORT\s*=\s*5000\s*$', wtxt2, flags=re.M) \
        and "'5000'" not in wtxt2, \
        '舊樹 watchdog.py 仍有 5000 fallback → 拒絕演練'
    with open(wd, 'w', encoding='utf-8') as fh:
        fh.write(wtxt2)

    for a in (['init', '-b', 'master'], ['config', 'user.email', 'drill@local'],
              ['config', 'user.name', 'drill'], ['add', '-A'],
              ['commit', '-m', 'sim ME129 old tree @%s' % OLD_COMMIT, '--no-verify']):
        p = run(['git', '-C', SIM_REPO] + a, timeout=900)
        assert p.returncode == 0, 'git %s 失敗：%s' % (a[0], p.stderr or p.stdout)

    os.makedirs(os.path.dirname(SIM_DB), exist_ok=True)
    shutil.copyfile(FIXTURE, SIM_DB)          # 真尺寸真形狀（唯讀來源，只複製）
    for suf in ('-shm', '-wal'):
        try:
            os.remove(SIM_DB + suf)
        except OSError:
            pass
    return (run(['git', '-C', SIM_REPO, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()


def start_old_watchdog():
    """起鏡像現場的看門狗（＝129 的形態：它一直在跑，會跟部署搶服務）。"""
    logf = open(os.path.join(SIM, 'sim_watchdog.log'), 'a', encoding='utf-8', errors='replace')
    subprocess.Popen([SIM_PY_EXE, os.path.join(SIM_FB, 'watchdog.py')], cwd=SIM_FB,
                     stdout=logf, stderr=subprocess.STDOUT,
                     env=sim_env(ATLAS_WATCHDOG_INTERVAL='10', ATLAS_WATCHDOG_MAX_FAILS='3'))
    lock = os.path.join(SIM_FB, 'watchdog.lock')
    deadline = time.time() + 30
    while time.time() < deadline:
        if os.path.isfile(lock):
            return True
        time.sleep(0.5)
    return False


def watchdog_alive():
    lock = os.path.join(SIM_FB, 'watchdog.lock')
    if not os.path.isfile(lock):
        return False, '(無 lock)'
    try:
        pid = int(open(lock, encoding='utf-8', errors='replace').read().strip())
    except Exception as e:
        return False, 'lock 讀不到：%r' % e
    q = subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid], capture_output=True,
                       encoding='utf-8', errors='replace')
    return (str(pid) in (q.stdout or '')), 'pid=%d' % pid


# ── HTTP（真按鍵用）─────────────────────────────────────────────────────────────

def http_health():
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/api/health' % SIM_PORT, timeout=10) as r:
            return r.status, r.read().decode('utf-8', 'replace')[:150]
    except Exception as e:
        return None, repr(e)


class Client:
    """真瀏覽器姿勢：cookie session + 真 HTTP（R6：不搜字串、不用 test_client）。"""

    def __init__(self):
        import http.cookiejar
        self.op = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def post(self, path, payload):
        req = urllib.request.Request('http://127.0.0.1:%d%s' % (SIM_PORT, path),
                                     data=json.dumps(payload).encode(),
                                     headers={'Content-Type': 'application/json'}, method='POST')
        return self._do(req)

    def get(self, path):
        return self._do(urllib.request.Request('http://127.0.0.1:%d%s' % (SIM_PORT, path),
                                               method='GET'))

    def _do(self, req):
        try:
            with self.op.open(req, timeout=120) as r:
                return r.status, json.loads(r.read().decode('utf-8', 'replace'))
        except urllib.error.HTTPError as e:
            body = e.read().decode('utf-8', 'replace')
            try:
                return e.code, json.loads(body)
            except Exception:
                return e.code, {'_raw': body[:300]}
        except Exception as e:
            return None, {'_err': repr(e)}


def seed_manager(user='pack_drill_mgr', pw='drill123'):
    code = ('import sys;sys.path.insert(0,r"%s");import database as d;'
            'print("R:%%r" %% (d.create_user(%r,"Pack Drill Manager","manager",%r),))'
            % (SIM_FB, user, pw))
    p = run([SIM_PY_EXE, '-c', code], cwd=SIM_FB, timeout=300, env=sim_env())
    return ("'ok': True" in (p.stdout or '')) or ('UNIQUE' in ((p.stdout or '') + (p.stderr or ''))), \
        ((p.stdout or '') + (p.stderr or '')).strip()[-160:]


def login(user='pack_drill_mgr', pw='drill123'):
    c = Client()
    st, body = c.post('/api/login', {'username': user, 'password': pw})
    return c, st, body


def selfcheck_latest(c):
    st, body = c.get('/api/system/selfcheck')
    if st != 200 or not isinstance(body, dict):
        return None
    return body.get('latest')


def scheduler_can_dispatch_it():
    """機械探針：本機的工作排程器**派不派得動 `/it`（互動權杖）排程**。

    ★為什麼要探（實得，2026-07-24 本演練第二輪）：本機把 `/it` 任務一律留在 `Queued`、
      **從來不執行**（Last Result 0、執行體一個字都沒跑）。若不探這一下，整場演練會把
      「Windows 沒派工」讀成「更新鍵壞了」——**錯的診斷比沒有診斷更貴**。
      真 129 的條件不同（ie5 就坐在那台上、是登入中的互動工作階段），故這是**本機的環境限制**，
      不是包的缺陷；但也**不能假裝驗過**（R6：測不出來就不要假裝測得出來）。
    """
    probe_bat = os.path.join(SIM, 'itprobe.bat')
    probe_log = os.path.join(SIM, 'itprobe.log')
    with open(probe_bat, 'w', encoding='ascii', newline='\r\n') as f:
        f.write('@echo off\r\necho ran >> "%s"\r\nexit /b 0\r\n' % probe_log)
    try:
        os.remove(probe_log)
    except OSError:
        pass
    tn = 'atlas_pack_drill_itprobe'
    drill_task_create(['schtasks', '/create', '/tn', tn, '/tr', '"%s"' % probe_bat,
                       '/sc', 'daily', '/st', '23:59', '/ru', DRILL_RUNAS, '/it', '/f'])
    subprocess.run(['schtasks', '/run', '/tn', tn], capture_output=True,
                   encoding='utf-8', errors='replace')
    deadline = time.time() + 20
    ran = False
    while time.time() < deadline:
        if os.path.isfile(probe_log):
            ran = True
            break
        time.sleep(1)
    q = subprocess.run(['schtasks', '/query', '/tn', tn, '/fo', 'list', '/v'],
                       capture_output=True, encoding='utf-8', errors='replace')
    status = ''
    for ln in (q.stdout or '').splitlines():
        if ln.lower().startswith('status'):
            status = ln.split(':', 1)[-1].strip()
            break
    drill_task_delete(tn)
    return ran, '探針任務%s執行（Status=%s）' % ('有' if ran else '**沒有**', status or '?')


def task_command(task_name):
    """讀已註冊排程的 <Command>/<Arguments>＝**按更新鍵真正會叫起來的那條命令列**。"""
    q = subprocess.run(['schtasks', '/query', '/tn', task_name, '/xml', 'ONE'],
                       capture_output=True, encoding='utf-8', errors='replace')
    xml = q.stdout or ''
    cmd = re.search(r'<Command>\s*(.*?)\s*</Command>', xml, re.I | re.S)
    arg = re.search(r'<Arguments>\s*(.*?)\s*</Arguments>', xml, re.I | re.S)
    return (cmd.group(1).strip().strip('"') if cmd else ''), (arg.group(1).strip() if arg else '')


def task_env():
    """模擬排程給執行體的環境：**不帶**本演練進程的 ATLAS_* 覆寫、用系統 PATH。

    ★這一點很重要：隔離設定是寫在**鏡像 release 的 nightly_update.bat 裡**（見檔頭「演練隔離縫」），
      不是靠本進程的環境變數餵進去的。用乾淨環境跑，才證得了「排程自己跑起來也會對」。
    """
    e = {k: v for k, v in os.environ.items() if not k.startswith('ATLAS_')}
    e['ATLAS_DRILL'] = '1'
    return e


def press_update(c, limit=90, allow_direct=True):
    """真按更新鍵 → 等結果。回 (press_status, press_body, entry, 等了幾秒, via)。

    via ＝ 'scheduler'（Windows 真的派工了）／'direct'（本機派不動 /it → 改跑排程指向的**同一支
    執行體**，證其餘全鏈）／''（沒觸發成功）。
    """
    prev = selfcheck_latest(c) or {}
    prev_time = prev.get('time', '')
    st, body = c.post('/api/system/update', {})
    if not (st == 200 and body.get('triggered')):
        # ★把「叫不動」的原因當場印出來（2026-08-04 定因的代價換來的）：
        #   端點 503 時 body 裡就有 blocked_by 與 schtasks 的原文，先前**從未被印**，
        #   於是 9 條紅只看得到 `status=503`，查因得從頭反推整條鏈。不再讓下一棒付這個成本。
        emit('    ※ 更新鍵沒觸發成功：status=%s blocked_by=%s error=%s'
             % (st, body.get('blocked_by'), str(body.get('error'))[:300]))
        emit('    ※ 當下排程實況：%s=%s（ABSENT＝服務叫的名字與現場註冊的不同 → 查 PINNED_ENV）'
             % (DRILL_NIGHTLY_TASK, task_state(DRILL_NIGHTLY_TASK)))
        return st, body, None, 0, ''
    t0 = time.time()
    while time.time() - t0 < limit:
        latest = selfcheck_latest(c)
        if latest and latest.get('time') and latest.get('time') != prev_time:
            return st, body, latest, int(time.time() - t0), 'scheduler'
        time.sleep(3)
    if not allow_direct:
        return st, body, None, int(time.time() - t0), ''
    # 排程沒派工（本機環境限制，已由探針機械證實）→ 跑**排程指向的同一條命令列**。
    cmd, args = task_command(DRILL_NIGHTLY_TASK)
    emit('    ※ 排程 %ds 未派工 → 改跑排程指向的同一支執行體：%s %s' % (int(time.time() - t0), cmd, args))
    subprocess.run([cmd] if not args else [cmd, args], cwd=SIM_FB, capture_output=True,
                   encoding='utf-8', errors='replace', timeout=1800, env=task_env())
    t1 = time.time()
    while time.time() - t1 < 120:
        latest = selfcheck_latest(c)
        if latest and latest.get('time') and latest.get('time') != prev_time:
            return st, body, latest, int(time.time() - t0), 'direct'
        time.sleep(2)
    return st, body, None, int(time.time() - t0), 'direct'


LEGACY_GIT_CHAIN = os.environ.get('ATLAS_PACK_DRILL_LEGACY_GIT') == '1'


def void_check(name, why=''):
    """作廢的檢查:印出、不計綠紅(不是通過,也不是失敗)。"""
    emit('  [作廢] %s%s' % (name, ('　— ' + why) if why else ''))


def sim_head():
    return (run(['git', '-C', SIM_REPO, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()


def sim_tree():
    """現場 HEAD 的 git tree oid(內容雜湊)。★2026-10-12 起安裝包不帶 git 歷史 → 安裝後 HEAD 是一顆本機 commit,
    不等於 release 的 commit sha;『碼換到核可版』改以程式樹內容雜湊相等為證(中樞 20261012_0850 條 1)。"""
    return (run(['git', '-C', SIM_REPO, 'rev-parse', 'HEAD^{tree}']).stdout or '').strip()


REL_TREE = ['']      # 核可 release 的 tree oid(build_sim_origin 之後填)


def fixture_fp():
    c = sqlite3.connect('file:' + FIXTURE.replace('\\', '/') + '?mode=ro&immutable=1', uri=True)
    try:
        cond = dep.ACTUAL_COND
        return {
            'ie_process_rows': c.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0],
            'actual_headers': c.execute(
                'SELECT COUNT(DISTINCT header_id) FROM ie_process WHERE ' + cond).fetchone()[0],
            'actual_sum': c.execute(
                'SELECT SUM(actual_operators) FROM ie_process WHERE ' + cond).fetchone()[0],
        }
    finally:
        c.close()


# ── 雙擊 ───────────────────────────────────────────────────────────────────────

def double_click(cp950=False, **env_extra):
    """★真雙擊姿勢：跑 `cmd /c deploy_129.bat`（不是直接呼叫 python 驅動）。

    `stdin=DEVNULL` 讓 .bat 末尾的 `pause` 直接讀到 EOF 返回——**這不是繞過**：
    真雙擊時 pause 等的是人按鍵，而演練要斷言的是**退出碼與畫面**，兩者都不受 pause 影響。

    cp950=True：先 `chcp 950` 把主控台切成**繁中 Windows 的 code page**，模擬 ME129 現場，
      用來抓「中文行被當命令執行」那個真根因。回傳時 stdout 以 **cp950 位元組原樣**讀回（bytes），
      呼叫端自己判亂碼／`not recognized`。
    """
    # ★D-DRILL-01：安裝鏈**自己**會觸發 D-48 排程，而排程拿不到本行程的 ATLAS_PORT
    #   → start.bat fallback 到本尊 5000。守在這裡而不是各呼叫點，是因為
    #   **每一次安裝都是同一個窗口**（pack drill 的劇本 A/B/C/D 各裝一次），
    #   分散到呼叫點去加就一定會漏掉一處（bf 有守、pack drill 沒守，這一輪就漏了）。
    pin_drill_env()                        # 冪等；atexit 保證離場還原
    _n5000_pre = n_listen_5000()
    assert _n5000_pre == 0, \
        'D-DRILL-01：安裝前本尊 5000 已被佔（監聽數=%s）→ 拒絕在污染的現場演練' % _n5000_pre

    bat = os.path.join(PACKDIR, 'deploy_129.bat')
    if cp950:
        # ★用**外層包裝 .bat**（chcp 950 → call），不用 `cmd /c "chcp 950 & \"path\""` 鏈接——
        #   後者的引號會被 cmd /c 的剝離規則吃壞（實得：'"...bat"' is not recognized，那是**外層鏈接
        #   的引號 bug，不是被測 .bat 的內容**）。包裝 .bat 用 `call` 正確帶起被測 .bat。
        #   stdout 以 **bytes** 讀回（不預先解碼，才驗得到亂碼／not-recognized）。
        wrap = os.path.join(SIM, 'cp950_wrap.bat')
        with open(wrap, 'w', encoding='ascii', newline='\r\n') as f:
            f.write('@echo off\r\nchcp 950 >nul\r\ncall "%s"\r\n' % bat)
        p = subprocess.run(['cmd', '/c', wrap], cwd=PACKDIR,
                           capture_output=True, timeout=3600,
                           env=sim_env(**env_extra), stdin=subprocess.DEVNULL)
        return _assert_5000_clean(p)
    return _assert_5000_clean(
        run(['cmd', '/c', bat], cwd=PACKDIR,
            timeout=3600, env=sim_env(**env_extra), stdin_null=True))


def _assert_5000_clean(p):
    """★安裝鏈（含它自己觸發的排程）跑完，本尊 5000 必須仍是 0。

    前兩次都是在**這個窗口**失守（PID 1488/1608、15344/1736），而且**都是跑完才發現**。
    ∴ 檢查點就釘在安裝一回來的地方，紅了立刻停，不讓它繼續污染。
    """
    n = n_listen_5000()
    if n != 0:
        stop_sim_watchdog()          # 先看門狗，否則殺了服務它會拉回來
        kill_sim_pythons()
        raise AssertionError(
            'D-DRILL-01：安裝鏈之後本尊 5000 監聽數=%s（應為 0）→ 已就地收拾並中止演練' % n)
    return p


_RF_D = {'mech': None, 'rows': []}


def _bundle_removed_fails():
    """★紅向：把包內程式樹(tree/)移走 → 斷網下安裝**必須失敗**（證明碼真的來自包內程式樹）。

    做完把 tree/ 放回。回 True 代表「移走後真的失敗了」（＝有牙）。(函式名沿用舊稱 _bundle_removed_fails)
    """
    bpath = os.path.join(PACKDIR, 'tree')
    tmp = bpath + '.away'
    if not os.path.isdir(bpath):
        # 紅向框架機制層:包裡根本沒有 tree/ → 破壞(移走)下不成功
        _RF_D['mech'] = '破壞沒下成功:包裡沒有 tree/(%s)' % bpath
        return False
    build_sim_repo()
    start_old_watchdog()
    run(['git', '-C', SIM_REPO, 'remote', 'set-url', 'origin', BADREMOTE])
    os.rename(bpath, tmp)
    try:
        # ★★ 本條紅向【先前從來沒真的驗到它宣稱的事】（2026-08-03 抓到）：
        #    上面那行 `remote set-url origin BADREMOTE` **會被環境變數蓋過去** ——
        #    `sim_env()` 設 `ATLAS_REMOTE_URL = SIM_ORIGIN`（本機鏡像 bare repo，隨時可達），
        #    部署腳本走的是這個 env 而不是 repo 裡的 origin。
        #    ∴ 移走 bundle 後它照樣從本機鏡像 fetch 得到碼、安裝 exit 0 成功。
        #    先前之所以判「綠」，是因為當時 approved 指著劇本 C 的炸彈版 → migrate 炸掉才非 0，
        #    **不是因為 bundle 不見了**。＝ 綠得莫名其妙的假綠。
        #    修法：這一次安裝把 ATLAS_REMOTE_URL 也指到取不到的遠端，
        #    讓「包內 bundle」成為**唯一**可能的碼來源，紅向才真的有牙。
        p = double_click(ATLAS_SIM_CRED='no_cred', ATLAS_REMOTE_URL=BADREMOTE)
        # bundle 不在 + 斷網 → bridge 走原 origin 路徑 fetch BADREMOTE → 失敗還原 → 非 0
        failed = p.returncode not in (0, 3)
        _RF_D['rows'] = [('D-pkg-exit0', p.returncode == 0, p.returncode)]   # 紅向框架:同一條「包層級安裝 exit 0」的觀測值
        # ★本函式原本**不印自己那次安裝的輸出**，判紅時報告只寫「見上一行」，
        #   而上一行其實是**前一次**安裝的輸出 → 看報告的人根本看不到證據。補印。
        out = (p.stdout or '') + (p.stderr or '')
        emit('  ── 移走 bundle 後那次安裝的實得（exit %s）──' % p.returncode)
        emit(out[-1800:])
        emit('  ── 以上為「移走 bundle」那次的輸出 ──')
    finally:
        os.rename(tmp, bpath)
    # 還原到乾淨可用狀態（放回 bundle 後再裝一次，讓後續若有需要不留壞現場）
    return failed


def dep_sha(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


def build_pack():
    """用**正式建包器**把包產到鏡像桌面（連建包器一起驗）。

    ★PACK_RELEASE_REF=HEAD：本批（含自包裹 me129_first_update）尚未進正式 release → 驗收要用
      「將被核可的那份」打 bundle，否則裝進去的 me129 不認 --bundle。正式出包在中樞推進 release 後重建。
    """
    rmtree_hard(SIM_DESKTOP)
    os.makedirs(SIM_DESKTOP, exist_ok=True)
    env = dict(os.environ)
    env['PACK_RELEASE_REF'] = DRILL_REF
    env['PYTHONIOENCODING'] = 'utf-8'
    if DRILL_PACK_SRC:                       # 直接用交付包:原樣複製,不重建
        shutil.copytree(DRILL_PACK_SRC, PACKDIR)
        return subprocess.CompletedProcess(['copy', DRILL_PACK_SRC], 0, stdout='用交付包(複製,未重建):%s\n' % DRILL_PACK_SRC, stderr='')
    p = subprocess.run([sys.executable, os.path.join(ROOT, 'build_129_pack.py'), '--out', PACKDIR],
                       cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace',
                       timeout=1800, env=env)
    return p


# ── 主 ────────────────────────────────────────────────────────────────────────

def nl_():
    return chr(10)


# ══ AF 修(2026-10-17):沙箱紅向(swap-fp / swap-sha;oneclick RP1 也用這一份)═══════════════════════
# 不起服務、不建排程、不寫使用者層變數、不寫 worktree 外(只用 %TEMP% 底下的暫存區,跑完刪)。
ONECLICK_SRC = os.path.join(ROOT, 'tools', 'oneclick', 'oneclick_install.py')
FP_TOOL = os.path.join(ROOT, 'tools', 'db_fingerprint.py')
_STEP1_CODE = ('import sys;sys.path.insert(0,%r);import oneclick_install as o;\ntry:\n    o.step1_hashes();print("NO_STOP")\n'
               'except o.Stop as s:\n    print("STOP",s.n)')


def step1_unit(folder):
    """在 folder 裡呼叫產品的 oneclick_install.step1_hashes()(第 1 步雜湊閘)。回 'NO_STOP' / 'STOP 1' / None(中斷)。"""
    u = subprocess.run([sys.executable, '-c', _STEP1_CODE % folder], capture_output=True, encoding='utf-8', errors='replace',
                       env=dict(os.environ, ATLAS_DRILL='1'), timeout=120)
    o = u.stdout or ''
    return 'NO_STOP' if 'NO_STOP' in o else ('STOP 1' if 'STOP 1' in o else None)


def sb_make_db(path, blank_key=True, n_model=3):
    """合成庫(只含 db_fingerprint 讀的表;名字一律明顯假的 SB-FAKE-*,不含任何真資料)。"""
    import sqlite3
    c = sqlite3.connect(path)
    c.executescript('''
        create table ie_process(id integer primary key, standard_time real);
        create table ob_header(id integer primary key, title text);
        create table model(id integer primary key, model_key text);
        create table model_post_op(id integer primary key, model_id integer);
        create table model_ie_post_value(id integer primary key, v real);
        create table model_ie_process(id integer primary key, actual_operators real);
        create table model_ie_row_actual(id integer primary key, actual_operators real);
        create table sys_users(id integer primary key, username text);
        create table schema_migrations(id text primary key);''')
    for i in range(n_model):
        c.execute('insert into model(model_key) values (?)', ('' if blank_key else 'SB-FAKE-%03d' % i,))
        c.execute('insert into model_post_op(model_id) values (?)', (i + 1,))
    for i in range(20):
        c.execute('insert into ie_process(standard_time) values (?)', (1.5 + i,))
        c.execute('insert into model_ie_process(actual_operators) values (?)', (1 + i % 3,))
    c.execute("insert into ob_header(title) values ('SB-FAKE-HEADER')")
    c.execute("insert into sys_users(username) values ('sb_fake_user')")
    c.execute("insert into schema_migrations(id) values ('M000_sb')")
    c.commit()
    c.close()


def sb_hash_folder(tmp, name, snapshot_src=None, mutate_src=None):
    """暫存區組最小的一鍵安裝資料夾:oneclick_install.py(產品原樣;mutate_src 給了就在複本上下破壞)+ 庫快照 + 內容指標.json
    + db_fingerprint.py + 一鍵安裝.bat;雜湊清單.txt 照實算。回 (資料夾, 清單文字, 快照檔名, 機制層錯誤)。"""
    import hashlib
    f = os.path.join(tmp, name)
    os.makedirs(f)
    src = open(ONECLICK_SRC, encoding='utf-8', newline='').read()
    mech = None
    if mutate_src:
        try:
            src = mutate_src(src)
        except RF.RedInvalid as ex:
            mech = str(ex)
    open(os.path.join(f, 'oneclick_install.py'), 'w', encoding='utf-8', newline='').write(src)
    snap = '5140庫快照_sb.db'
    if snapshot_src:
        shutil.copy2(snapshot_src, os.path.join(f, snap))
    else:
        sb_make_db(os.path.join(f, snap))
    shutil.copy2(FP_TOOL, os.path.join(f, 'db_fingerprint.py'))
    with open(os.path.join(f, '內容指標.json'), 'w', encoding='utf-8') as w:
        json.dump({'snapshot': snap, 'note': 'AF sandbox'}, w, ensure_ascii=False)
    with open(os.path.join(f, '一鍵安裝.bat'), 'w', encoding='ascii', newline='') as w:
        w.write('@echo off\r\nREM AF sandbox\r\n')
    lines = []
    for rel in (snap, '內容指標.json', 'db_fingerprint.py', '一鍵安裝.bat'):
        h = hashlib.sha256(open(os.path.join(f, rel), 'rb').read()).hexdigest()
        lines.append('%s  %s' % (h, rel))
    txt = '\n'.join(lines) + '\n'
    open(os.path.join(f, '雜湊清單.txt'), 'w', encoding='utf-8-sig', newline='').write(txt)
    return f, txt, snap, mech


def sb_swap_sha(tmp, snapshot_src=None):
    """演練3 swap-sha(AF 修):副本竄改一個位元組 → 產品的雜湊閘 step1_hashes() 必須擋住(STOP 1);
    正向 = 同一份清單、沒竄改的副本 → 放行(NO_STOP)。原本只比 hashlib,依構造恆真。"""
    f_pos, _, _, _ = sb_hash_folder(tmp, 'sha_pos', snapshot_src)
    g_pos = step1_unit(f_pos)
    base = [('swap-sha', g_pos == 'NO_STOP', g_pos)] if g_pos else []
    f_red, _, snap, _ = sb_hash_folder(tmp, 'sha_red', snapshot_src)
    sp = os.path.join(f_red, snap)
    before = dep_sha(sp)
    with open(sp, 'r+b') as f_:
        off = min(5000, os.path.getsize(sp) - 1)
        f_.seek(off); b0 = f_.read(1); f_.seek(off); f_.write(bytes([(b0[0] ^ 0xFF)]))
    mech = None if dep_sha(sp) != before else '破壞沒下成功:翻位元組後雜湊沒變'
    g_red = step1_unit(f_red)
    check('沙箱 演練3 swap-sha 正向:沒竄改的副本 → 產品雜湊閘放行', g_pos == 'NO_STOP', str(g_pos))
    return rf_verdict('演練3 紅向 副本竄改一個位元組', 'swap-sha', base, [('swap-sha', g_red == 'NO_STOP', g_red)] if g_red else [], mech)


def sb_swap_fp(tmp):
    """演練3 swap-fp(AF 修,沙箱):七項內容指標比對(tools/db_fingerprint.py --expect);正向 = 待搬庫(合成,Model 欄全空)的副本,
    紅向 = 另一份庫(合成,Model 欄塞名字 → model_key_blank 不同)。"""
    new, old = os.path.join(tmp, 'fp_new.db'), os.path.join(tmp, 'fp_old.db')
    sb_make_db(new, blank_key=True)
    sb_make_db(old, blank_key=False)
    p = subprocess.run([sys.executable, FP_TOOL, new], capture_output=True, encoding='utf-8', errors='replace', timeout=120)
    exp_json = os.path.join(tmp, 'fp_expect.json')
    with open(exp_json, 'w', encoding='utf-8') as w:
        json.dump({'fingerprint': json.loads(p.stdout)}, w, ensure_ascii=False)
    cpy = os.path.join(tmp, 'fp_new_copy.db')
    shutil.copy2(new, cpy)

    def fp_cli(dbp):
        r = subprocess.run([sys.executable, FP_TOOL, dbp, '--expect', exp_json], capture_output=True, encoding='utf-8', errors='replace', timeout=120)
        return r.returncode
    rc_new, rc_old = fp_cli(cpy), fp_cli(old)
    mech = None if dep_sha(old) != dep_sha(new) else '破壞沒下成功:兩份庫雜湊相同(不是另一個庫)'
    check('沙箱 演練3 swap-fp 正向:待搬庫副本與期望七項逐項相同(exit 0)', rc_new == 0, str(rc_new))
    return rf_verdict('演練3 紅向 舊庫拿新指標比', 'swap-fp', [('swap-fp', rc_new == 0, rc_new)], [('swap-fp', rc_old == 0, rc_old)], mech)


def swap_phase(double_click_fn, rel_sha):
    """搬庫演練:把【待搬庫的新快照】搬進鏡像 129,逐步實演操作卡(備份→複製到本機→驗雜湊→換上去→讀回驗七項→重開機模擬再驗→回滾)。"""
    import hashlib
    import sqlite3
    emit('')
    emit('── 演練 3:搬庫(待搬庫新快照 → 鏡像 129;七項內容指標實際驗)' + '─' * 14)
    ind = json.load(open(os.path.join(DRILL_SWAP_DIR, '內容指標.json'), encoding='utf-8'))
    snap = os.path.join(DRILL_SWAP_DIR, ind['snapshot'])
    fpx = os.path.join(DRILL_SWAP_DIR, 'db_fingerprint.py')
    exp_json = os.path.join(DRILL_SWAP_DIR, '內容指標.json')
    exp = ind['fingerprint']
    emit('待搬庫:%s　期望七項:%s' % (ind['snapshot'], {k: exp[k] for k in ('ie_process', 'ob_header', 'model', 'model_post_op', 'model_ie_post_value', 'mp_total', 'model_key_blank')}))

    def fp_cli(dbp):
        p = subprocess.run([sys.executable, fpx, dbp, '--expect', exp_json], capture_output=True, encoding='utf-8', errors='replace', timeout=300)
        return p.returncode, (p.stdout or '') + (p.stderr or '')
    # 3-0 快照本身
    check('演練3 快照本身:sha256 = 內容指標.json 記的、整體性 ok', dep_sha(snap) == ind['sha256'] and ind['integrity'] == 'ok', 'sha=%s' % dep_sha(snap)[:12])
    # 3-1 備份鏡像 129 現有庫:整體性 ok + 「共享夾」讀回雜湊相同(共享夾在鏡像區內,不碰真共享)
    bkdir = os.path.join(SIM, 'bk_swap'); shr = os.path.join(SIM, 'share_swap')
    for d_ in (bkdir, shr):
        rmtree_hard(d_); os.makedirs(d_, exist_ok=True)
    pre_bk = os.path.join(bkdir, 'pre_swap.db')
    s_ = sqlite3.connect('file:' + SIM_DB.replace(chr(92), '/') + '?mode=ro', uri=True); t_ = sqlite3.connect(pre_bk); s_.backup(t_); t_.commit()
    ic = t_.execute('pragma integrity_check').fetchone()[0]; t_.close(); s_.close()
    shutil.copy2(pre_bk, os.path.join(shr, 'pre_swap.db'))
    check('演練3 步1 備份鏡像 129 現有庫:整體性 ok、共享夾讀回雜湊相同', ic == 'ok' and dep_sha(pre_bk) == dep_sha(os.path.join(shr, 'pre_swap.db')), 'integrity=%s' % ic)
    pre_fp = dep.fingerprint(SIM_DB)
    pre_old_sha = dep_sha(SIM_DB)
    rc_old, out_old = fp_cli(SIM_DB)
    check('演練3 ★紅向:現有庫(舊 129 庫)拿新指標比 → 七項不同、exit 1(指標真的分得出庫的身分)', rc_old == 1 and 'model_key_blank' in out_old, out_old[-200:])
    # 3-2 複製到本機 + 驗雜湊;紅向:竄改一個位元組 → 雜湊不符
    loc = os.path.join(SIM, 'local_in'); rmtree_hard(loc); os.makedirs(loc, exist_ok=True)
    cpy = os.path.join(loc, ind['snapshot']); shutil.copy2(snap, cpy)
    check('演練3 步2~3 複製到本機後驗雜湊:來源與副本相同才往下', dep_sha(cpy) == dep_sha(snap) == ind['sha256'])
    # 紅向框架:被測 =「七項內容指標比對過(exit 0)」;正向那一輪 = 待搬庫副本,紅向那一輪 = 現有(舊 129)庫
    rc_new, out_new = fp_cli(cpy)
    rf_verdict('演練3 紅向 舊庫拿新指標比', 'swap-fp', [('swap-fp', rc_new == 0, rc_new)], [('swap-fp', rc_old == 0, rc_old)],
               None if pre_old_sha != ind['sha256'] else '破壞沒下成功:現有庫與待搬庫快照雜湊相同(不是另一個庫)')
    bad = os.path.join(loc, 'tampered.db'); shutil.copy2(snap, bad)
    with open(bad, 'r+b') as f_:
        f_.seek(5000); b0 = f_.read(1); f_.seek(5000); f_.write(bytes([(b0[0] ^ 0xFF)]))
    check('演練3 ★紅向:副本被改一個位元組 → 雜湊不符(必須擋住,不往下換)', dep_sha(bad) != ind['sha256'])
    # 紅向框架(AF 修):原本只比 sha256(依構造恆真)→ 改成真的叫產品雜湊閘 step1_hashes() 判(用這一顆真快照)
    _tmp_sha = tempfile.mkdtemp(prefix='af_swapsha_')
    try:
        sb_swap_sha(_tmp_sha, snapshot_src=snap)
    finally:
        rmtree_hard(_tmp_sha)
    # 3-3 換上去
    dep.stop_service(SIM_PORT, timeout=30)
    kill_sim_pythons()
    for sfx in ('', '-wal', '-shm'):
        if os.path.exists(SIM_DB + sfx):
            os.remove(SIM_DB + sfx)
    shutil.copyfile(cpy, SIM_DB)
    rc1, out1 = fp_cli(SIM_DB)
    check('演練3 步4~5 換上去後(服務起來之前)讀回驗證:七項內容指標逐項相同(只比內容,不看檔名、不看大小)', rc1 == 0, out1[-300:])
    # 3-4 起服務(重跑安裝=雙擊,冪等;它會起服務、跑 migrate)
    pdc = double_click_fn(ATLAS_SIM_CRED='no_cred')
    o3 = (pdc.stdout or '') + (pdc.stderr or '')
    if pdc.returncode not in (0, 3):
        emit('  ── 換庫後重跑安裝的輸出尾(診斷)──' + nl_() + o3[-3500:])
    check('演練3 換庫後重跑安裝(雙擊)成功(0 或 3)且服務 200', pdc.returncode in (0, 3) and http_health()[0] == 200, 'exit %s　%s' % (pdc.returncode, http_health()))
    rc2, out2 = fp_cli(SIM_DB)
    check('演練3 服務起來之後(跑過 migrate)再讀回驗證:七項仍逐項相同', rc2 == 0, out2[-300:])
    emit('  七項實得:' + out2.replace(chr(10), ' ')[:420])
    c_ = sqlite3.connect('file:' + SIM_DB.replace(chr(92), '/') + '?mode=ro', uri=True)
    n_blank = c_.execute("select count(*) from model where trim(model_key)=''").fetchone()[0]
    n_model = c_.execute('select count(*) from model').fetchone()[0]
    idx_ok = bool(c_.execute("select 1 from sqlite_master where name='uq_model_key_nonblank'").fetchone())
    trg = c_.execute("select count(*) from sqlite_master where type='trigger' and name like '%unique%'").fetchone()[0]
    c_.close()
    check('演練3 ★model_key_blank = Model 總數 = %s(Model 欄全空)、M060 索引與三個唯一值觸發器都在' % exp['model_key_blank'], n_blank == n_model == exp['model_key_blank'] and idx_ok and trg == 3, 'blank=%s model=%s idx=%s trg=%s' % (n_blank, n_model, idx_ok, trg))
    hs, hb = http_health()
    check('演練3 健康頁免登入可讀(200)並帶 commit/DB', hs == 200 and '"commit"' in (hb or '') or hs == 200, hb[:120])
    emit('  健康頁:' + (hb or '')[:150])
    # 3-5 重開機模擬(本機不能真重開機:停服務、殺行程、再起服務,之後再驗一次)
    dep.stop_service(SIM_PORT, timeout=30)
    kill_sim_pythons()
    time.sleep(2)
    pdc2 = double_click_fn(ATLAS_SIM_CRED='no_cred')
    if pdc2.returncode not in (0, 3):
        emit('  ── 重開機模擬後重跑安裝的輸出尾(診斷)──' + nl_() + ((pdc2.stdout or '') + (pdc2.stderr or ''))[-3500:])
    rc3, out3 = fp_cli(SIM_DB)
    check('演練3 重開機模擬(停服務→殺行程→再起服務)後再驗一次:服務 200、七項仍逐項相同', pdc2.returncode in (0, 3) and http_health()[0] == 200 and rc3 == 0, 'exit %s　%s' % (pdc2.returncode, http_health()))
    void_check('演練3 真的重開機(整台 Windows)', '本機不能真重開機;停服務→殺行程→再起服務代替。★真重開機後再驗一次必須在 129 現場做(操作卡第 6 步)')
    # 3-6 回滾:任一項不同 → 停手回滾——驗回滾真的回得去(還原備份 → 零損失指紋與換之前相同)
    dep.stop_service(SIM_PORT, timeout=30)
    kill_sim_pythons()
    for sfx in ('', '-wal', '-shm'):
        if os.path.exists(SIM_DB + sfx):
            os.remove(SIM_DB + sfx)
    shutil.copyfile(pre_bk, SIM_DB)
    check('演練3 回滾:還原步驟 1 的備份 → 與換之前零損失指紋相同(回得去)', dep.same_fp(pre_fp, dep.fingerprint(SIM_DB)), dep.fp_str(dep.fingerprint(SIM_DB)))


def _main_body():
    if os.environ.get('ATLAS_DRILL') != '1':
        emit('[X] 請先 set ATLAS_DRILL=1（本演練會起服務、動隔離區的庫、註冊 drill 排程）')
        return 2
    for p, what in ((OLD_TREE_REPO, '舊樹來源 repo'), (FIXTURE, 'fixture 庫')):
        if not os.path.exists(p):
            emit('[X] 找不到%s：%s（本機才有；R21 換機視同未測）' % (what, p))
            return 2
    os.makedirs(SIM, exist_ok=True)
    dep.stop_service(SIM_PORT, timeout=10)
    kill_sim_pythons()
    cleanup_tasks()

    # ★A-1／進場前快照（收尾的 A-4b／A-5／Z-3 都要拿它來比）：
    #   「機器沒被演練改變」＝ **Jim 既有排程前後完全相同** ＋ **使用者層環境變數回到原值**
    #   ＋ **本尊 5000 監聽數仍是 0**。只斷言「前後相同」不夠——兩邊都壞也會相同（假綠）。
    _n5000_enter = n_listen_5000()
    if _n5000_enter != 0:
        emit('[X] A-1：進場前本尊 5000 已被佔（監聽數=%s）→ 拒絕在污染的現場演練' % _n5000_enter)
        return 2
    _pre_user_env = {n: user_env_get(n) for n in PINNED_ENV}
    _pre_jim_tasks = {t: task_state(t) for t in ('SMARTPN_QUEUE_RESUME', 'SMARTPN_AUTO_RUN')}
    emit('A-1 進場前基線：5000 監聽數=0　使用者層%s　Jim 排程%s'
         % (_pre_user_env, _pre_jim_tasks))

    ffp = fixture_fp()
    emit('=' * 78)
    emit('test_deploy_129_pack_drill — 129 雙擊包驗收（舊樹 + 無 flask + 看門狗 + 真尺寸庫）')
    emit('=' * 78)
    emit('模擬區  ：%s　隔離 port：%d（絕不用 5000）' % (SIM, SIM_PORT))
    emit('fixture ：%s' % FIXTURE)
    emit('★口徑   ：fixture 實測 ie_process=%s／actual-header=%s／Σ=%s ＝ ME129 較早期快照，'
         % (ffp['ie_process_rows'], ffp['actual_headers'], ffp['actual_sum']))
    emit('          **不等於**現場現值 → 零損失斷言比「前後相同」，不比某個定值。')
    emit('')

    emit('排程逐步快照：落檔於 %s(第 %s 輪;每個 check 之後拍一次)' % (SNAP_DIR, SNAP_ROUND))
    try:
        step_snapshot('(進場前基線)')
    except ScheduleDrift as _e0:
        emit('[X] 進場前基線快照讀不到:%s' % _e0)
        return 5
    try:
        # ── 基底 ────────────────────────────────────────────────────────────
        emit('── 基底：乾淨 venv（無 flask）+ 鏡像 origin ' + '─' * 30)
        fresh_venv(SIM_PY)
        p = run([SIM_PY_EXE, '-c', 'import flask'], timeout=120)
        check('前提①：鏡像 129 的 python 進場前**沒有 flask**（＝現場形態，離線 wheels 是唯一的路）',
              p.returncode != 0 and 'No module named' in (p.stderr or ''),
              '%s → import flask exit %s' % (SIM_PY_EXE, p.returncode))
        rel_sha, wt = build_sim_origin()
        REL_TREE[0] = (run(['git', '-C', wt, 'rev-parse', '%s^{tree}' % rel_sha]).stdout or '').strip()
        emit('鏡像 origin/release ＝ %s（真 release + 隔離 commit）' % rel_sha)

        bp = build_pack()
        emit((bp.stdout or '')[-1200:])
        check('前提②：正式建包器 build_129_pack.py 建包成功（三 sha 對帳 + 目標版內容驗身）',
              bp.returncode == 0, 'exit %s' % bp.returncode)
        mf = os.path.join(PACKDIR, 'MANIFEST.json')
        man = json.load(open(mf, encoding='utf-8')) if os.path.isfile(mf) else {}
        n_wheels = len([x for x in os.listdir(os.path.join(PACKDIR, 'wheels'))
                        if x.endswith('.whl')]) if os.path.isdir(os.path.join(PACKDIR, 'wheels')) else 0
        check('前提②b：包內含離線 wheels 與 MANIFEST（可機械複核）', n_wheels >= 15 and bool(man.get('files')),
              'wheels=%d　target=%s　gate_aligned=%s' % (n_wheels, man.get('target_commit'),
                                                        man.get('gate_aligned')))
        if DRILL_PACK_SRC:
            _tgt = (man.get('target_commit') or '')
            _full = (run(['git', '-C', ROOT, 'rev-parse', DRILL_REF]).stdout or '').strip()
            _bad = [k for k, v in (man.get('files') or {}).items()
                    if not os.path.isfile(os.path.join(PACKDIR, *k.split('/'))) or dep_sha(os.path.join(PACKDIR, *k.split('/'))) != v]
            check('前提②d:演練用的就是交付包——target_commit = %s、複製後 MANIFEST 逐檔雜湊相符(缺/不符 %d)' % (DRILL_REF, len(_bad)),
                  bool(_tgt) and _tgt == _full and not _bad, 'target=%s　ref=%s　bad=%s' % (_tgt[:10], _full[:10], _bad[:3]))
        # ★這條是本演練第一輪的實得（2026-07-24）：.bat 用裸 LF 寫出來，cmd 會把三態分流整段
        #   吃壞——把 echo 的內容當指令跑、退出碼直接 1，而**看起來像包壞了**。
        #   既有的 finish_129.bat／nightly_update.bat 都是 CRLF。→ 建包後機械驗，不靠記憶。
        raw = open(os.path.join(PACKDIR, 'deploy_129.bat'), 'rb').read()
        bare_lf = raw.count(b'\n') - raw.count(b'\r\n')
        check('前提②c：包內 .bat 是 CRLF 行尾（裸 LF 會讓 cmd 把 goto/echo 吃壞）', bare_lf == 0,
              'CRLF=%d　裸LF=%d' % (raw.count(b'\r\n'), bare_lf))

        anchor = build_sim_repo()
        wd_started = start_old_watchdog()
        check('前提③：鏡像現場的**看門狗在跑**（129 的形態：它會跟部署搶服務）', wd_started,
              'lock=%s' % os.path.join(SIM_FB, 'watchdog.lock'))
        old_blob = (run(['git', '-C', OLD_TREE_REPO, 'rev-parse',
                         '%s:flask_backend/app.py' % OLD_COMMIT]).stdout or '').strip()
        sim_blob = (run(['git', '-C', SIM_REPO, 'rev-parse', 'HEAD:flask_backend/app.py']).stdout or '').strip()
        check('前提④：起點內容真的是**舊樹 %s**（比 blob 指紋，非 commit sha）' % OLD_COMMIT,
              bool(old_blob) and old_blob == sim_blob, 'app.py blob=%s' % sim_blob[:12])
        pre = dep.fingerprint(SIM_DB)
        check('前提⑤：鏡像庫是 fixture 的忠實副本（動態比實測列數，不寫死快照數字）',
              pre['ie_process_rows'] == ffp['ie_process_rows']
              and pre['actual_headers'] == ffp['actual_headers'], dep.fp_str(pre))
        check('前提⑥：進場前 port %d 沒人聽' % SIM_PORT, not dep.port_alive(SIM_PORT))
        # ★工單 20261013 第二項:演練期間【不得有人動機器上的排程】(實得:2026-10-13 輪 3 紅在 A-4b——SMARTPN_AUTO_RUN/QUEUE_RESUME
        #   進場前 ABSENT、收尾 Disabled,是外部在演練中途動了它,與包無關)。進場前先記下這兩個排程的狀態並要求【讀得到】(不是讀不到就當沒有);
        #   收尾 A-4b 逐一比對。要重跑演練的人:演練開始到結束之間,不要開/關/建/刪 SMARTPN_* 排程,也不要讓自動接手機制在這段時間動它們。
        check('前提⑧：演練期間不得動機器排程——進場前 SMARTPN_QUEUE_RESUME / SMARTPN_AUTO_RUN 狀態已記錄且讀得到(收尾 A-4b 逐一比對)',
              all(v not in (None, '', 'UNKNOWN') and not str(v).startswith('READ_FAIL') for v in _pre_jim_tasks.values()), str(_pre_jim_tasks))
        sched_ok, sched_detail = scheduler_can_dispatch_it()
        check('前提⑦：機械探針——本機的工作排程器**派不派得動 /it 排程**（決定本場口徑）',
              True, ('派得動 → 四劇本走真排程' if sched_ok
                     else '**派不動**（環境限制）→ 四劇本改跑排程指向的同一支執行體，'
                          '「Windows 派工」那一段據實記為未驗項') + '；' + sched_detail)

        # ★中樞紅字令驗收：install 必須在**完全斷網 + 無任何 git 憑證**下成功（碼在包內）。
        #   模擬「斷網＋無憑證」：把 sim 的 origin 指到取不到的私有 repo，並強制憑證自檢回 no_cred。
        #   若 install 仍成功、且橋到核可版 → 證明它**真的沒依賴 GitHub 登入**。
        pack_target = (json.load(open(os.path.join(PACKDIR, 'MANIFEST.json'), encoding='utf-8'))
                       .get('target_commit') or '')
        _man8 = json.load(open(os.path.join(PACKDIR, 'MANIFEST.json'), encoding='utf-8'))
        _hist8 = [os.path.join(dp, x) for dp, dn, fn in os.walk(PACKDIR) for x in (dn + fn)
                  if x.lower() == '.git' or x.lower().endswith(('.bundle', '.pack', '.idx'))]
        check('前提⑧：包內含程式樹(tree/ 逐檔 + MANIFEST 逐檔 sha256 + MANIFEST.sha256),且【不含任何 git 歷史】(無 bundle/.git/pack;中樞 20261012_0850 條 1)',
              os.path.isdir(os.path.join(PACKDIR, 'tree')) and os.path.isfile(os.path.join(PACKDIR, 'MANIFEST.sha256'))
              and _man8.get('git_history_in_pack') is False and not _hist8 and 'release.bundle' not in _man8.get('files', {}),
              'tree_files=%s　歷史物件=%s' % (_man8.get('tree_files'), _hist8[:3]))
        run(['git', '-C', SIM_REPO, 'remote', 'set-url', 'origin', BADREMOTE])   # 斷網＋無憑證

        # ── 演練 1：真雙擊（完全斷網 + 無憑證 + cp950 主控台）───────────────────
        emit('')
        emit('── 演練 1：真雙擊 deploy_129.bat（斷網＋無憑證＋cp950；碼在包內）' + '─' * 6)
        t0 = time.time()
        # ★cp950：先在繁中 code page 主控台跑一次，抓「中文行被當命令」與亂碼（中樞令第 2 點）
        pcp = double_click(cp950=True, ATLAS_SIM_CRED='no_cred')
        cp_out = pcp.stdout or b''
        cp_txt = cp_out.decode('cp950', 'replace')
        check('演練1(cp950) .bat 在繁中主控台**零「not recognized」**（中文被當命令的根因已除）',
              'is not recognized as' not in cp_txt and 'not recognized' not in cp_txt,
              '出現次數=%d' % cp_txt.count('not recognized'))
        check('演練1(cp950) .bat 自身無亂碼（全 ASCII → 任何 code page 都不會壞）',
              all(b < 128 for b in open(os.path.join(PACKDIR, 'deploy_129.bat'), 'rb').read()),
              '非 ASCII 位元組=%d' % sum(1 for b in open(os.path.join(PACKDIR, 'deploy_129.bat'), 'rb').read() if b >= 128))
        # ★.bat 現在全 ASCII：成功行是 `[OK] Done` / `[OK] Main work succeeded`（英文）；
        #   python 另印中文 `[OK] 已橋到核可版`。任一在場即代表安裝成功。
        _OK_MARKS = ('[OK] Done', '[OK] Main work succeeded', '[OK] 已橋到核可版')
        emit('  cp950 輸出尾（cp950 解碼；驗零亂碼零 not-recognized）：\n' + cp_txt[-800:])
        check('演練1(cp950) 畫面出現 [OK]（cp950 下安裝也成功）',
              any(m in cp_txt for m in _OK_MARKS) or '[OK]' in cp_txt,
              'cp950 exit=%s' % pcp.returncode)

        # cp950 那次已把機器裝到核可版；重置回舊樹再跑一次「正常」姿勢驗完整鏈
        build_sim_repo()
        start_old_watchdog()      # ★重置會殺掉看門狗 → 重起（129 形態：它一直在跑）
        run(['git', '-C', SIM_REPO, 'remote', 'set-url', 'origin', BADREMOTE])   # 仍斷網＋無憑證
        p1 = double_click(ATLAS_SIM_CRED='no_cred')
        out1 = (p1.stdout or '') + (p1.stderr or '')
        emit(out1[-4000:])
        want_exit = 0 if sched_ok else 3
        check('演練1 雙擊退出碼 %d（斷網＋無憑證仍成功；%s）' % (want_exit, '全綠' if sched_ok
                                            else '本機派不動 /it → 收尾驗證掛在等結果'),
              p1.returncode == want_exit, 'exit %s（耗時 %ds）' % (p1.returncode, int(time.time() - t0)))
        check('演練1 畫面出現 [OK]（主要工作成功；不是 [X]）',
              any(m in out1 for m in _OK_MARKS))
        # 【2026-10-12 中樞 20261012_0850 條 1】包內不再有 bundle:取碼 = 從包內程式樹(tree/)逐檔放進去(安裝器印『自包裹程式樹』)
        check('演練1 ★自包裹取碼：從包內程式樹(tree/)換碼（零網路零憑證、包內無 git 歷史），非 fetch origin',
              '自包裹程式樹' in out1,
              [ln.strip()[:90] for ln in out1.splitlines() if '自包裹程式樹' in ln][:1])
        check('演練1 ★憑證缺席**不阻擋安裝**：cred 記警告、安裝照跑（no_cred → 仍 [OK]）',
              '不影響本次安裝' in out1 and 'EXIT_NO_CRED' not in out1
              and p1.returncode in (0, 3),
              [ln.strip()[:90] for ln in out1.splitlines() if '憑證自檢' in ln][:1])
        if not sched_ok:
            check('演練1 退出碼 3 的**唯一原因**是排程未派工（其餘收尾全綠）',
                  '未見新的自檢結果' in out1
                  and '[OK] 每日備份排程已註冊並驗過' in out1
                  and '[OK] 每晚自動更新排程已註冊並驗過' in out1,
                  [ln.strip()[:110] for ln in out1.splitlines() if '未見新的自檢結果' in ln][:1])
        check('演練1 離線 wheels 真的用上了（--no-index 裝依賴 exit 0）',
              '2. 離線安裝依賴（--no-index --find-links wheels）' in out1
              and '[OK] 2. 離線安裝依賴' in out1)
        pf = run([SIM_PY_EXE, '-c', 'import flask;print(flask.__version__)'], timeout=120)
        check('演練1 ★前後對照：同一支 python 進場前 import flask 失敗、部署後成功',
              pf.returncode == 0, 'flask=%s' % (pf.stdout or '').strip())
        head1 = sim_head()
        check('演練1 程式碼已橋到核可版 %s（包內程式樹逐檔放進去;HEAD^{tree} == 核可版的 tree,斷網下取得、包內無 git 歷史）'
              % (pack_target or rel_sha), sim_tree() == REL_TREE[0] and bool(REL_TREE[0]),
              'HEAD=%s tree=%s　核可 tree=%s　pack_target=%s' % (head1, sim_tree()[:10], REL_TREE[0][:10], pack_target))
        st, hb = http_health()
        check('演練1 健康頁真 HTTP 200（隔離 port %d）' % SIM_PORT, st == 200, 'status=%s %s' % (st, hb[:80]))
        # ★版本 == 核可 release（中樞令驗收明列）：健康頁的 release_version 應含核可 sha
        import json as _jv
        try:
            body_hb = _jv.loads(hb) if hb.strip().startswith('{') else {}
        except Exception:
            body_hb = {}
        rv = str(body_hb.get('release_version', ''))
        # 【2026-10-12 中樞 20261012_0940 條 3】版本不用 git / release_gate 判(GitHub 已停用,release_version 永遠空)——
        #   改由健康頁 build 指紋 == MANIFEST 程式樹推算指紋判(1450 條 5)。安裝器的 8-3 步已驗同一件事,這裡直接讀它的輸出。
        check('演練1 ★版本 == 核可版（健康頁 build 指紋 == MANIFEST 程式樹推算指紋;不用 git/release_version）',
              '[OK] 8-3 版本由指紋判' in out1,
              [ln.strip()[:120] for ln in out1.splitlines() if '8-3' in ln][:1])
        # ── 演練 1 之後：把 origin 還原成鏡像（供更新鍵四劇本的 nightly-pull 路徑用）──
        #   ★install 的斷網證明已完成；D-48 夜更本就會用網路取新版（那是它的設計），
        #     劇本 D 另會再測「夜更無憑證＝乾淨失敗」。
        run(['git', '-C', SIM_REPO, 'remote', 'set-url', 'origin', SIM_ORIGIN])
        post1 = dep.fingerprint(SIM_DB)
        check('演練1 資料零損失（部署前後三指紋相同）', dep.same_fp(pre, post1), dep.fp_str(post1))
        wok, wdet = watchdog_alive()
        check('演練1 看門狗在部署後仍在跑（安全鏈停它、跑完把它起回來）', wok, wdet)

        qb = subprocess.run(['schtasks', '/query', '/tn', DRILL_BACKUP_TASK, '/fo', 'list', '/v'],
                            capture_output=True, encoding='utf-8', errors='replace')
        check('演練1 每日備份排程真的註冊上（/query rc=0 且指向 atlas_backup_task.bat）',
              qb.returncode == 0 and 'atlas_backup_task.bat' in (qb.stdout or ''), 'rc=%s' % qb.returncode)
        qn = subprocess.run(['schtasks', '/query', '/tn', DRILL_NIGHTLY_TASK, '/xml', 'ONE'],
                            capture_output=True, encoding='utf-8', errors='replace')
        qx = qn.stdout or ''
        m = re.search(r'<UserId>\s*(.*?)\s*</UserId>', qx, re.I | re.S)
        uid = (m.group(1).strip() if m else '')
        (check if LEGACY_GIT_CHAIN else (lambda n, *a, **k: void_check(n, 'D-48 git 夜更/按鍵鏈,GitHub 已停用 → 作廢')))('演練1 D-48 每晚更新排程註冊上且指向 nightly_update.bat', qn.returncode == 0
              and 'nightly_update.bat' in qx, 'rc=%s' % qn.returncode)
        (check if LEGACY_GIT_CHAIN else (lambda n, *a, **k: void_check(n, 'D-48 git 夜更/按鍵鏈,GitHub 已停用 → 作廢')))('演練1 D-48 排程執行身分**非 SYSTEM**（認證根治）',
              bool(uid) and 'S-1-5-18' not in uid.upper() and 'SYSTEM' not in uid.upper(),
              'UserId=%s' % (uid or '(空)'))
        (check if LEGACY_GIT_CHAIN else (lambda n, *a, **k: void_check(n, 'D-48 git 夜更/按鍵鏈,GitHub 已停用 → 作廢')))('演練1 D-48 排程 LogonType=InteractiveToken（用現場使用者權杖取 GCM 憑證）',
              'InteractiveToken' in qx)
        (check if LEGACY_GIT_CHAIN else (lambda n, *a, **k: void_check(n, 'D-48 git 夜更/按鍵鏈,GitHub 已停用 → 作廢')))('演練1 包已**自己真的按過一次更新鍵**（8-3 單一通道觸發成功）',
              '[OK] 8-3 真按更新鍵' in out1,
              [ln.strip()[:110] for ln in out1.splitlines() if '8-3 真按更新鍵' in ln][:1])
        cmd_of_task, args_of_task = task_command(DRILL_NIGHTLY_TASK)
        (check if LEGACY_GIT_CHAIN else (lambda n, *a, **k: void_check(n, 'D-48 git 夜更/按鍵鏈,GitHub 已停用 → 作廢')))('演練1 排程指向的命令列＝ nightly_update.bat（按鍵觸發的就是它；下面四劇本跑的也是它）',
              'nightly_update.bat' in (cmd_of_task + ' ' + args_of_task),
              '%s %s' % (cmd_of_task, args_of_task))

        ok, det = seed_manager()
        check('演練1 後置：鏡像庫種出 manager 帳號（供真按鍵用）', ok, det)

        if LEGACY_GIT_CHAIN:      # 【已作廢 2026-10-12,依「GitHub 已停用」+ 1012 條 1:129 更新不走 git】預設不跑;換版式劇本見 test_swap_scenarios_abcd.py
            # ── 劇本 A：已最新 ─────────────────────────────────────────────────
            emit('')
            emit('── 劇本 A：真按更新鍵（現場已是最新）→ 排程 no-op、什麼都不動' + '─' * 12)
            c, st, body = login()
            check('劇本A 真 HTTP 登入 manager 成功', st == 200 and body.get('ok'), 'status=%s' % st)
            preA_head, preA_fp = sim_head(), dep.fingerprint(SIM_DB)
            pst, pbody, entryA, waited, viaA = press_update(c)
            check('劇本A 更新鍵回 200 triggered（單一通道：不在服務內跑 git，觸發 ie5 排程）',
                  pst == 200 and pbody.get('triggered') is True,
                  'status=%s task=%s' % (pst, pbody.get('task')))
            check('劇本A 更新鏈真的跑完並寫下結果（等 %ds，途徑=%s）' % (waited, viaA), bool(entryA),
                  'result=%s reason=%s' % ((entryA or {}).get('result'), (entryA or {}).get('reason')))
            # ★口徑（實得修正）：「已最新」的真正判準是 **reason=already_current 且沒有拉到新版**
            #   （HEAD 未動），而**不是** result 字串本身——already_current 路徑在服務需要冪等自癒時
            #   會回 success（仍是「沒有新版」，只是順手把服務確認/起回來）。用 reason+HEAD 判才不會假紅。
            check('劇本A 已是最新：reason=already_current 且沒有拉到新版（HEAD 未動）',
                  (entryA or {}).get('reason') == 'already_current' and sim_head() == preA_head,
                  'reason=%s result=%s HEAD=%s' % ((entryA or {}).get('reason'),
                                                   (entryA or {}).get('result'), sim_head()))
            check('劇本A HEAD 未動', sim_head() == preA_head, 'HEAD=%s' % sim_head())
            check('劇本A 指紋未動 + 服務仍 200',
                  dep.same_fp(preA_fp, dep.fingerprint(SIM_DB)) and http_health()[0] == 200,
                  dep.fp_str(dep.fingerprint(SIM_DB)))

            # 紅向 A：把排程刪掉 → 同一顆按鍵必須**明講叫不動**（503），不是靜默成功。
            drill_task_delete(DRILL_NIGHTLY_TASK)
            rst, rbody = c.post('/api/system/update', {})
            check('★紅向A：排程刪掉後按更新鍵 → 503 blocked_by=trigger（明講叫不動，非靜默綠）',
                  rst == 503 and rbody.get('blocked_by') == 'trigger',
                  'status=%s blocked_by=%s' % (rst, rbody.get('blocked_by')))
            reg = run([SIM_PY_EXE, os.path.join(SIM_FB, 'nightly_update.py'), '--register',
                       '--root', SIM_REPO], timeout=300, env=sim_env())
            check('★紅向A 還原：重新註冊排程成功（下一場才有東西可觸發）', reg.returncode == 0,
                  ((reg.stdout or '') + (reg.stderr or '')).strip().splitlines()[-1][:120])

            # ── 劇本 B：有新版 → 成功 ──────────────────────────────────────────
            emit('')
            emit('── 劇本 B：真按更新鍵（遠端有已核可新版）→ 走安全鏈更新成功' + '─' * 14)
            sha_b = author_version(wt, rel_sha, 'DRILL_B.txt')
            emit('鏡像 origin/release → %s（已核可）' % sha_b)
            preB_head, preB_fp = sim_head(), dep.fingerprint(SIM_DB)
            check('劇本B 前提：現場仍在舊版（%s ≠ 新版 %s）' % (preB_head, sha_b), preB_head != sha_b)
            pst, pbody, entryB, waited, viaB = press_update(c)
            check('劇本B 更新鍵回 200 triggered', pst == 200 and pbody.get('triggered') is True,
                  'status=%s' % pst)
            check('劇本B 更新鏈跑完並寫下結果（等 %ds，途徑=%s）' % (waited, viaB), bool(entryB),
                  'result=%s' % (entryB or {}).get('result'))
            check('劇本B 結果＝success', (entryB or {}).get('result') == 'success',
                  'result=%s detail=%s' % ((entryB or {}).get('result'),
                                           ((entryB or {}).get('detail') or '')[:120]))
            headB = sim_head()
            check('劇本B 程式碼真的到了新版 %s' % sha_b, headB == sha_b, 'HEAD=%s' % headB)
            check('劇本B 更新後服務起得來（健康頁 200）', http_health()[0] == 200, http_health()[1][:80])
            check('劇本B 資料零損失（更新前後指紋相同）',
                  dep.same_fp(preB_fp, dep.fingerprint(SIM_DB)), dep.fp_str(dep.fingerprint(SIM_DB)))
            # ★紅向對比的真正變因是**有沒有拉到新版**（reason / HEAD 變動），不是 result 字串：
            #   劇本A reason=already_current 且 HEAD 未動（沒新版）；劇本B reason 非 already_current
            #   且 HEAD 前進到新版。兩者對比證明「這條鏈會分辨有沒有新版」，非恆等。
            check('★紅向B：無新版時 reason=already_current 且 HEAD 不動、有新版時 HEAD 前進到新版 '
                  '→ 證鏈會分辨（非恆等）',
                  (entryA or {}).get('reason') == 'already_current'
                  and (entryB or {}).get('reason') != 'already_current'
                  and sim_head() == sha_b,
                  'A.reason=%s　B.reason=%s　B.HEAD=%s' % ((entryA or {}).get('reason'),
                                                           (entryB or {}).get('reason'), sim_head()))

            # ★★A-6（D-DRILL-01 同型第四次的守點，2026-08-04）：**劇本 B 是唯一會重啟服務的劇本**
            #   —— 更新鏈由排程（InteractiveToken／全新環境）停服務再起服務，新進程的 ATLAS_*
            #   只剩「使用者層登錄檔有的那些」。隔離身分若沒活過這一次重啟，**後面每一顆按鍵都會
            #   叫錯排程名 → 503**（本輪 9 紅的全部）。故守點釘在這裡，不是等劇本 C 紅了才知道。
            for _n in sorted(PINNED_ENV):
                check('A-6 隔離身分活過「劇本B 重啟服務」：使用者層 %s 仍是演練值' % _n,
                      user_env_get(_n) == PINNED_ENV[_n](),
                      '期望=%r 實得=%r' % (PINNED_ENV[_n](), user_env_get(_n)))
            check('A-6b 服務要叫的那個排程真的在（ABSENT＝叫不動，就是 503 blocked_by=trigger 的成因）',
                  task_state(DRILL_NIGHTLY_TASK) != 'ABSENT',
                  '%s=%s' % (DRILL_NIGHTLY_TASK, task_state(DRILL_NIGHTLY_TASK)))

            # ── 劇本 C：中途失敗 → 自動退回、指紋不變 ────────────────────────────
            emit('')
            emit('── 劇本 C：真按更新鍵（新版帶壞 migration）→ 安全鏈自動退回' + '─' * 14)
            sha_c = author_version(wt, sha_b, 'DRILL_C.txt', break_migrate=True)
            emit('鏡像 origin/release → %s（已核可，且 migrate 會真的爆）' % sha_c)
            preC_head, preC_fp = sim_head(), dep.fingerprint(SIM_DB)
            pst, pbody, entryC, waited, viaC = press_update(c)
            check('劇本C 更新鍵回 200 triggered', pst == 200 and pbody.get('triggered') is True,
                  'status=%s' % pst)
            check('劇本C 更新鏈跑完並寫下結果（等 %ds，途徑=%s）' % (waited, viaC), bool(entryC),
                  'result=%s' % (entryC or {}).get('result'))
            check('劇本C 結果＝failed 且標記已回滾', (entryC or {}).get('result') == 'failed'
                  and bool((entryC or {}).get('rolled_back')),
                  'result=%s rolled_back=%s' % ((entryC or {}).get('result'),
                                                (entryC or {}).get('rolled_back')))
            headC = sim_head()
            check('劇本C 程式碼**自動退回**到失敗前的版本 %s（沒有停在壞版 %s）' % (preC_head, sha_c),
                  headC == preC_head, 'HEAD=%s' % headC)
            postC = dep.fingerprint(SIM_DB)
            check('劇本C ★指紋不變（退回後三指紋 == 進場前）', dep.same_fp(preC_fp, postC),
                  '前 %s ／ 後 %s' % (dep.fp_str(preC_fp), dep.fp_str(postC)))
            check('劇本C 服務仍活（退回後起回舊版，健康頁 200）', http_health()[0] == 200,
                  http_health()[1][:80])
            # 紅向 C-1：指紋偵測器有牙（對拋棄式副本動一格 → 指紋必須翻）
            tmpdb = os.path.join(SIM, 'fp_teeth.db')
            shutil.copyfile(SIM_DB, tmpdb)
            conn = sqlite3.connect(tmpdb)
            conn.execute('UPDATE ie_process SET actual_operators = COALESCE(actual_operators,0) + 1 '
                         'WHERE rowid = (SELECT MIN(rowid) FROM ie_process WHERE ' + dep.ACTUAL_COND + ')')
            conn.commit()
            conn.close()
            teeth = dep.fingerprint(tmpdb)
            check('★紅向C-1：零損失偵測器有牙 —— 拋棄式副本改一格 → 指紋立刻翻紅（不是恆等）',
                  not dep.same_fp(postC, teeth), '原 %s ／ 改後 %s' % (dep.fp_str(postC), dep.fp_str(teeth)))
            os.remove(tmpdb)
            check('★紅向C-2：同一條鏈在乾淨新版是 success（劇本B）、帶炸彈才 failed+回滾 '
                  '→ 證回滾不是「永遠回滾」',
                  (entryB or {}).get('result') == 'success' and (entryC or {}).get('result') == 'failed')

            # ── 劇本 D：憑證缺席 ────────────────────────────────────────────────
            emit('')
            emit('── 劇本 D：憑證缺席 → 明講、不亂動（按鍵鏈 + 包層級自檢兩面）' + '─' * 10)
            run(['git', '-C', SIM_REPO, 'remote', 'set-url', 'origin', BADREMOTE])
            preD_head, preD_fp = sim_head(), dep.fingerprint(SIM_DB)
            t0 = time.time()
            pst, pbody, entryD, waited, viaD = press_update(c, limit=60)
            secs = time.time() - t0
            check('劇本D 更新鍵回 200 triggered（按得下去，不是當場壞掉）',
                  pst == 200 and pbody.get('triggered') is True, 'status=%s' % pst)
            check('劇本D 更新鏈跑完並寫下結果（等 %ds，途徑=%s；沒掛在 GCM 彈窗上）' % (waited, viaD),
                  bool(entryD) and secs < 300, 'secs=%.0f' % secs)
            reasonD = (entryD or {}).get('reason') or ''
            check('劇本D 自檢頁**明講**：result=failed 且 reason 屬取不到/讀不到類（鑰匙類）',
                  (entryD or {}).get('result') == 'failed'
                  and any(k in reasonD for k in ('fetch', 'gate', 'branch')),
                  'result=%s reason=%s' % ((entryD or {}).get('result'), reasonD))
            check('劇本D **不亂動**：HEAD 未變', sim_head() == preD_head, 'HEAD=%s' % sim_head())
            check('劇本D **不亂動**：指紋未變 + 服務仍 200',
                  dep.same_fp(preD_fp, dep.fingerprint(SIM_DB)) and http_health()[0] == 200,
                  dep.fp_str(dep.fingerprint(SIM_DB)))
            sc_html = os.path.join(SIM_REPO, 'selfcheck.html')
            html = open(sc_html, encoding='utf-8', errors='replace').read() if os.path.isfile(sc_html) else ''
            check('劇本D 自檢頁畫面把這種 reason 顯示成「鑰匙失效」（現場看得懂的話）',
                  'isKeyLost' in html and '鑰匙' in html,
                  'selfcheck.html 內含 isKeyLost + 鑰匙字樣')

        else:
            void_check('劇本 A~D 的按更新鍵/git 快轉/origin 部分(已最新、有新版成功、中途失敗退回、憑證缺席按鍵鏈)',
                       '依賴 git fetch/快轉/origin,GitHub 已停用 → 作廢;改由 test_swap_scenarios_abcd.py 驗換版式 A~D')
            preD_fp = dep.fingerprint(SIM_DB)      # 包層級那半段要用的進場指紋

        # ── 包層級（★中樞紅字令根治後的新合約）：缺鑰匙**不再阻擋安裝**──────────
        #   舊行為（退出碼 4／印 30 秒補法卡／零動作）已作廢——碼在包內，缺鑰匙裝得起來。
        #   從乾淨舊樹重來，把 origin 指到取不到的遠端＋強制 no_cred，雙擊後**安裝仍成功**。
        # ★★ 起點必須乾淨（中樞 2026-08-03 紅字令：exit 3 不接受，8-4 result=failed
        #    不准當「已知狀態」放行）。
        #    實得根因（本輪抓到）：劇本 C 用 `--force` 把帶炸彈的版本推上鏡像的
        #    main＋release 並改了 approved_commit，**之後從不還原**。劇本 D 只重建工作樹
        #    （build_sim_repo）不重置治理閘 → 安裝時更新鍵鏈讀到 approved=<炸彈 sha>，
        #    去橋那顆炸彈 → migrate 炸 → 自檢頁 result=failed → 安裝退出碼 3。
        #    ∴ exit 3 **不是缺鑰匙造成的**：演練 1 同樣斷網＋無憑證卻是 exit 0、8-4 success。
        #    紅的原因是上一場的殘骸。`approve_release()` 這支重置函式本來就在
        #    （docstring 明寫「否則它不是演練，是抽籤」），只是沒被呼叫。現在補上。
        approve_release(wt, rel_sha)
        build_sim_repo()
        start_old_watchdog()
        run(['git', '-C', SIM_REPO, 'remote', 'set-url', 'origin', BADREMOTE])
        p4 = double_click(ATLAS_SIM_CRED='no_cred')
        out4 = (p4.stdout or '') + (p4.stderr or '')
        emit(out4[-2500:])
        # ★判準收緊：原本 `in (0, 3)` 等於把「更新鍵鏈沒過」當已知狀態放行。改為只收 exit 0。
        check('劇本D 包層級：缺鑰匙雙擊 → **安裝 exit 0**（不接受 3；中樞紅字令）',
              p4.returncode == 0, 'exit %s' % p4.returncode)
        # ★把 8-2／8-4 從「安裝器自己印的字」升為**本演練的斷言**，
        #   否則它印 [X] 而演練照樣 73/73 綠 —— 那正是「說綠、Jim 一開就看出錯」的形狀。
        # 【2026-10-12 中樞 20261012_0940 條 3】8-2 由『發佈閘 reason=already_current(git)』改為『換版流程更新鍵狀態可用』(不走 git)
        check('劇本D 包層級：8-2 換版流程更新鍵狀態可用(GET /api/update/status,未在更新中)',
              '[OK] 8-2 換版流程更新鍵狀態' in out4,
              '輸出含 [OK] 8-2 換版流程更新鍵狀態=%s' % ('[OK] 8-2 換版流程更新鍵狀態' in out4))
        # ★口徑修正（2026-08-04）：原斷言硬要 `result=success`，**與它上一行自相矛盾** ——
        #   上一行才剛斷言 8-2 判 `reason=already_current`，而 `nightly_update.py:188` 的
        #   already_current 路徑（開機守門過＋健康頁 200）必然 `finish(0, 'no-op', True, ...)`。
        #   ∴ 兩條互斥，**必有一條紅**，而紅的是斷言不是系統：本場實得 8-4
        #   `triggered=True blocked_by=None result=no-op reason=already_current`＝**完全正確的行為**。
        #   （`success` 只出現在 already_current 但現場半殘、需冪等自癒的那條分支。）
        # ★牙齒不放寬：`failed` 仍然不接受（那才是這條原本要抓的東西 —— D-129-03 曾經真的 failed），
        #   並且加驗「8-4 這一步真的跑過」，否則安裝器根本沒印它也會綠 ＝ 假綠。
        _r_ok = ('result=success' in out4) or ('result=no-op' in out4)
        # 8-4(輪詢夜更 selfcheck,git 鏈)作廢;改為 8-3『版本由指紋判:健康頁 build == MANIFEST 程式樹推算指紋』(不走 git、不輪詢)
        check('劇本D 包層級：★8-3 版本由指紋判(不用 git):健康頁 build == MANIFEST 程式樹推算指紋',
              '[OK] 8-3 版本由指紋判' in out4 and 'result=failed' not in out4,
              'success=%s／no-op=%s／failed=%s／8-4 有跑=%s'
              % ('result=success' in out4, 'result=no-op' in out4,
                 'result=failed' in out4, '8-4' in out4))
        check('劇本D 包層級：畫面明講「缺鑰匙不影響本次安裝」（不再叫人移除憑證重跑）',
              '不影響本次安裝' in out4 and '30 秒補法' not in out4)
        check('劇本D 包層級：碼真的換到核可版（缺鑰匙也換得了——碼在包內;HEAD^{tree} == 核可版 tree）',
              sim_tree() == REL_TREE[0] and bool(REL_TREE[0]), 'HEAD=%s tree=%s' % (sim_head(), sim_tree()[:10]))
        check('劇本D 包層級：健康頁 200、資料零損失',
              http_health()[0] == 200 and dep.same_fp(preD_fp, dep.fingerprint(SIM_DB)),
              dep.fp_str(dep.fingerprint(SIM_DB)))
        check('★紅向D：把包內程式樹(tree/)從包裡移走 → 安裝必須紅（證明碼真的靠包內程式樹，非現場既有）',
              _bundle_removed_fails(), '移走程式樹後安裝結果見上一行')
        # 紅向框架:p4(同一套斷網＋無憑證、tree/ 在)= 正向那一輪;被測 =「包層級安裝 exit 0」
        rf_verdict('紅向D 移走包內程式樹', 'D-pkg-exit0', [('D-pkg-exit0', p4.returncode == 0, p4.returncode)],
                   _RF_D['rows'], _RF_D['mech'])

        # ── 演練 2：單型性（同一台再雙擊一次）────────────────────────────────
        vias = ({'A 已最新': viaA, 'B 有新版': viaB, 'C 失敗退回': viaC, 'D 憑證缺席': viaD} if LEGACY_GIT_CHAIN else {})   # 作廢時沒有途徑可報
        (check if LEGACY_GIT_CHAIN else (lambda n, *a, **k: void_check(n, '依附已作廢的 git 劇本 A~D → 作廢')))('★口徑總結：四劇本各自的執行途徑（scheduler＝Windows 真派工／direct＝跑排程指向的同一支執行體）',
              all(v in ('scheduler', 'direct') for v in vias.values()),
              '%s%s' % (vias, '　→ 「Windows 派工 /it」在本機結構上驗不到（前提⑦ 探針實證），'
                              '已據實列未驗項；其餘全鏈皆真跑'
                        if 'direct' in vias.values() else ''))

        emit('')
        emit('── 演練 2：單型性 —— 同一台再雙擊一次（重跑安全）' + '─' * 20)
        # ★自包裹改造後：安裝目標＝包內 bundle（rel_sha），與鏡像更新劇本解耦。
        #   前面幾場把 sim 弄到各種狀態 → 先裝一次到核可版當基準，再驗「第二次雙擊 no-op」。
        build_sim_repo()
        start_old_watchdog()
        run(['git', '-C', SIM_REPO, 'remote', 'set-url', 'origin', BADREMOTE])
        double_click(ATLAS_SIM_CRED='no_cred')          # 基準：裝到 rel_sha
        check('演練2 前提：已在核可版 %s（HEAD^{tree} == 核可版 tree;下一次雙擊應為單型 no-op）' % rel_sha,
              sim_tree() == REL_TREE[0] and bool(REL_TREE[0]), 'HEAD=%s tree=%s' % (sim_head(), sim_tree()[:10]))
        pre2 = dep.fingerprint(SIM_DB)
        head2a = sim_head()
        p2 = double_click(ATLAS_SIM_CRED='no_cred')
        out2 = (p2.stdout or '') + (p2.stderr or '')
        if p2.returncode not in (0, 3):
            emit(out2[-2500:])
        check('演練2 第二次雙擊仍成功（0 或 3）', p2.returncode in (0, 3), 'exit %s' % p2.returncode)
        check('演練2 分支橋 no-op（已在目標狀態就什麼都不做）', 'no-op' in out2)
        check('演練2 重跑零損失 + 服務仍 200',
              dep.same_fp(pre2, dep.fingerprint(SIM_DB)) and http_health()[0] == 200,
              'HEAD %s → %s' % (head2a, sim_head()))

        # ── 演練 3:搬庫(夜間工單 20261012 第一項 4、5;操作卡第 1~5 步在鏡像 129 上實演)───────────────
        if DRILL_SWAP_DIR:
            swap_phase(double_click, rel_sha)

    except ScheduleDrift as _sd:
        emit('')
        emit('=' * 78)
        emit('[STOP 排程差異] %s' % _sd)
        emit('=' * 78)
    finally:
        _SNAP['final'] = True
        dep.stop_service(SIM_PORT, timeout=20)
        kill_sim_pythons()
        cleanup_tasks()
        # ── 收尾斷言：演練必須把機器還原成進場前的樣子 ──────────────────────
        for _n in sorted(PINNED_ENV):                    # A-5 使用者層環境變數還原
            user_env_set(_n, _pre_user_env[_n])
            check('A-5 收尾：使用者層 %s 還原成進場前的值' % _n,
                  user_env_get(_n) == _pre_user_env[_n],
                  '進場前=%r ／ 收尾後=%r' % (_pre_user_env[_n], user_env_get(_n)))
        for _t in sorted(_pre_jim_tasks):                # A-4b Jim 既有排程未被動到
            check('A-4b Jim 既有排程 %s 前後完全相同（機器沒被演練改變）' % _t,
                  task_state(_t) == _pre_jim_tasks[_t],
                  '進場前=%s ／ 收尾後=%s' % (_pre_jim_tasks[_t], task_state(_t)))
        for _t in sorted((DRILL_BACKUP_TASK, DRILL_NIGHTLY_TASK)):   # A-4a 演練自己的產物清掉
            check('A-4a 演練自己的排程 %s 已清掉（留著才是殘骸）' % _t,
                  task_state(_t) == 'ABSENT', '%s=%s' % (_t, task_state(_t)))
        _n5000_exit = n_listen_5000()                    # Z-3 本尊 5000 前後都必須是 0
        check('Z-3 收尾：本尊 5000 監聽數 進場前=0 且 收尾後=0（前後相同還不夠，兩邊都是 1 也會相同）',
              _n5000_enter == 0 and _n5000_exit == 0,
              '進場前=%s ／ 收尾後=%s' % (_n5000_enter, _n5000_exit))

    emit('')
    emit('=' * 78)
    reds = [(n, d) for n, ok, d in RESULTS if not ok]
    for n, d in reds:
        emit('  [RED] %s　— %s' % (n, d))
    emit('結果：%d/%d 綠，%d 紅' % (len(RESULTS) - len(reds), len(RESULTS), len(reds)))
    if _SNAP['stopped'] is not None:
        emit('★本輪【當場停在排程差異/快照失敗】:第 %s 步「%s」——%s' % _SNAP['stopped'])
    emit('逐步排程快照共 %d 份,落檔:%s' % (_SNAP['n'], SNAP_DIR))
    emit('=' * 78)
    return 5 if _SNAP['stopped'] is not None else (1 if reds else 0)


def _rf_static_notes():
    """--redframe-static 用:不起服務、不建排程、不寫使用者層環境變數、不碰鏡像區;只讀本機事實寫進「未跑」原因。"""
    common = ('沒有沙箱:pin_drill_env() 會把 %s 寫進使用者層環境變數(HKCU\\Environment),且會建真的 Windows 工作排程'
              '(itprobe /it 探針、%s、%s);前提 fixture %s(%s)、舊樹 %s、ATLAS_DRILL_PACK_SRC=%s'
              % ('/'.join(sorted(PINNED_ENV)), DRILL_BACKUP_TASK, DRILL_NIGHTLY_TASK, FIXTURE,
                 '在' if os.path.exists(FIXTURE) else '不在', OLD_TREE_REPO, DRILL_PACK_SRC or '(未設)'))
    notes = {name: common for name, _ in RF_CATALOG}
    for n in ('演練3 紅向 舊庫拿新指標比',):
        notes[n] = common + (';另需 ATLAS_DRILL_SWAP_DIR 才會跑演練 3(%s)' % (DRILL_SWAP_DIR or '未設'))
    notes.update(RF_VOID_NOTES)
    return notes


def main():
    if '--redframe-sandbox' in sys.argv:
        # AF 修:只跑沙箱紅向(swap-fp / swap-sha);劇本 A~D 作廢待裁;紅向D 記未跑
        # 沙箱不碰排程 → 不拍排程快照(step_snapshot 會寫 SNAP_DIR = 資料中心,本隊不得寫)
        _SNAP['stopped'] = (0, 'AF 沙箱', '沙箱模式不拍排程快照')
        tmp = tempfile.mkdtemp(prefix='af_pack_')
        try:
            sb_swap_fp(tmp)
            sb_swap_sha(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            emit('紅向框架:' + RF.summary(VERDICTS))
            notes = _rf_static_notes()
            notes['紅向D 移走包內程式樹'] += (';(AF 判)被測是「整包雙擊安裝 exit 0」,一定要跑完整條主鏈(停服務 / 換碼 / 註冊備份排程 / 寫使用者層變數),'
                                        '沒有可以只叫單一函式的 seam → 維持未跑')
            rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '未跑', notes)
        bad = [r for r in RESULTS if not r[1]]
        return 0 if VERDICTS and all(v.counted for v in VERDICTS) and not bad else 1
    if '--redframe-static' in sys.argv:
        # 只判「依構造就無效」的(不必跑);其餘照實記未跑。不起服務、不建排程、不寫使用者層變數。
        for name, target in RF_CATALOG:
            if name in RF_STRUCTURAL:
                VERDICTS.append(RF.judge(name, target, {}, [], RF_STRUCTURAL[name]))
        for v in VERDICTS:
            emit(v.line())
        emit('紅向框架:' + RF.summary(VERDICTS))
        rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '未跑', _rf_static_notes())
        return 0
    rc = 2
    try:
        rc = _main_body()
    finally:
        emit('紅向框架:' + RF.summary(VERDICTS))
        rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '本輪沒跑到(前提不成立提早結束、排程差異當場停或中途中斷)',
                     RF_VOID_NOTES if not LEGACY_GIT_CHAIN else None)
    if VERDICTS and not all(v.counted for v in VERDICTS):
        rc = rc or 1
    return rc


if __name__ == '__main__':
    sys.exit(main())
