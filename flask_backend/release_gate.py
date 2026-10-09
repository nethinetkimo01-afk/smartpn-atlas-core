# -*- coding: utf-8 -*-
"""
release_gate.py — 發佈防呆（Jim 要求 2026-07-15，G2）。

★為什麼要這個：
  2026-07-15 Jim 人工發現「更新鈕地雷」——/api/system/update 直接 `git pull origin main` 並重啟。
  只要開發者把半成品 push 上 main，現場（ME129）誤按更新就會拉到半成品：
  程式新、DB 舊 → 白畫面/掛死，且現場沒有回頭路。13 支閘門全綠也擋不住，因為
  **沒有任何閘門攻擊「營運/發佈路徑」**（45 號檔失敗案例表已補此列）。

本模組提供兩道閘：
  一、發佈閘 release gate
      更新目標改為 approved_branch(release)，且遠端該分支的 commit 必須 == RELEASE_GATE.json
      的 approved_commit 才准更新。不符 → 拒絕 + 顯示「等待中樞核可」，**服務照跑不中斷**。
  二、開機 schema 守門 schema guard
      app 啟動先比對「DB 實際 schema」vs「現行程式期望的 schema」。缺表/缺欄 → 拒絕啟動 +
      印出明確訊息 + 一鍵回滾指令，**絕不讓現場拿到白畫面**。
      期望 schema 的唯一真相來源 = schema.sql 的 CREATE TABLE ＋ migrate.py 的 MIGRATIONS。
      只檢查「該有的有沒有」，**不管多出來的**（基準庫獨有欄/表原樣保留，見中樞裁決③）。
"""
import os
import re
import sys
import json
import sqlite3
import subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(BASE, '..'))
GATE_FILE = os.path.join(ROOT, '00_HANDOFF', 'RELEASE_GATE.json')
SCHEMA_SQL = os.path.join(BASE, 'schema.sql')

WAIT_MSG = '等待中樞核可'

# ★治理來源（P-16 修復，D-32 授權）：權威 approved_commit 只由中樞在治理分支 main 填。
#   RELEASE_GATE.json 在**樹內**的相對路徑；發佈閘一律從 origin/GOV_BRANCH 的樹上讀它，
#   **不從被部署的樹（=release）讀**——否則鏡像 release 機讀到的永遠是舊值（見 check_release 說明）。
GOV_BRANCH = 'main'
GATE_PATH_IN_TREE = '00_HANDOFF/RELEASE_GATE.json'


# ── 發佈閘 ────────────────────────────────────────────────────────────────────

def load_gate():
    """讀 RELEASE_GATE.json。讀不到/壞掉 → 回 None（呼叫端一律以『不准更新』處理，fail-closed）。"""
    try:
        with open(GATE_FILE, 'r', encoding='utf-8') as f:
            g = json.load(f)
        if not g.get('approved_commit'):
            return None
        return g
    except Exception:
        return None


def _git(args, timeout=20):
    """★R7（cp950 家族第二咬；2026-07-18 真 129 實測）：本函式讀 `git show origin/main:RELEASE_GATE.json`，
      而 git 對 blob 輸出的是 **UTF-8 原始位元組**（治理 gate 開頭「發」＝ 0xe7 0x99 0xbc）。
      舊碼用 `text=True`（＝系統預設，129 是 cp950）→ 解 UTF-8 為 cp950 → UnicodeDecodeError（position 0）
      → 本函式回 rc=1 → gov_gate() 回 None → check_release 回 gate_unreadable → 403。
      **即使 origin/main 已 fetch 也照爆**——所以「鏈內 fetch origin/main」修不好它，根因在解碼。
      故 encoding 寫死 utf-8 + errors='replace'（字醜可接受，擷取不到輸出不可接受）。

    ★非互動（②，同源）：repo 為私有 + GCM 為 credential.helper。服務 session（session 0）
      無法彈 UI → GCM 帳號選擇視窗迴圈、瀏覽器不彈。GIT_TERMINAL_PROMPT=0 + credential.interactive=false
      + guiPrompt=false 讓 git：有已存憑證 → 靜默取用（→ 已是最新 200）；無憑證 → 乾淨非 0 失敗、零彈窗
      （check_release 對非 0 fetch 一律 fail-closed → 等待中樞核可、服務照跑）。
      **保留** credential.helper（不清空）→ 129 上 GCM 已存的憑證仍可用，這是回 200 的關鍵。"""
    env = dict(os.environ)
    env.setdefault('GIT_TERMINAL_PROMPT', '0')
    env.setdefault('GCM_INTERACTIVE', 'Never')
    cred = ['-c', 'credential.interactive=false', '-c', 'credential.guiPrompt=false']
    try:
        p = subprocess.run(['git'] + cred + args, cwd=ROOT, capture_output=True,
                           encoding='utf-8', errors='replace', timeout=timeout, env=env,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000))   # 不得閃黑窗
        return p.returncode, (p.stdout or '').strip(), (p.stderr or '').strip()
    except Exception as e:
        return 1, '', str(e)


def _short(sha):
    return (sha or '').strip()[:7]


def gov_gate():
    """讀**治理來源**（origin/GOV_BRANCH 的樹）上的 RELEASE_GATE.json＝權威核可值。

    ★P-16 修復核心（D-32 授權）——為什麼不能讀本地/被部署的樹：
      `approved_commit` 住在 RELEASE_GATE.json，而該檔又在 release 樹**之內**。鏡像 release 機
      （HEAD==origin/release、無自有歷史）拉的就是 release，於是本地檔案裡的 approved 永遠是
      **該 release commit 建立之前的舊值**——一顆 commit 無法在自己的樹裡寫下自己的 sha
      （寫入什麼值，得到的 commit sha 就一定不是那個值，已被 f793334≠3142f15 機械證明）。
      故 `remote(release tip) != approved(舊值)` 恆成立 → 鏡像機永遠回 not_approved，
      ok／already_current 結構性不可達。
      解法：把核可來源與**被部署的樹**解耦——只從中樞治理分支 main 的樹讀 approved（D-03：
      approved_commit 只由中樞在 main 填）。main 上「核可 X」是一顆在 X **之後**的 main commit，
      它的樹能合法地含有 X → 不再有自我指涉悖論。

    回傳解析後的 dict；讀不到／壞掉／未填 approved_commit → None（呼叫端一律當『不准更新』，fail-closed）。
    ★seam：走 `_git(['show', ...])`，deploy_gate 等測試可 monkeypatch `_git` 注入治理 gate。
    """
    rc, out, _ = _git(['show', 'origin/%s:%s' % (GOV_BRANCH, GATE_PATH_IN_TREE)])
    if rc != 0 or not out:
        return None
    try:
        g = json.loads(out)
    except Exception:
        return None
    if not isinstance(g, dict) or not g.get('approved_commit'):
        return None
    return g


def check_release(fetch=True):
    """回傳 (ok, info)。ok=True 才准更新。

    語義（P-16 修復後）：
      remote   = origin/<approved_branch>（要被部署的 tip）
      approved = **origin/GOV_BRANCH（main）樹上**的 approved_commit（權威、當前值；與被部署樹解耦）
      remote == approved  → 部署目標已獲中樞核可（INV1：release 超前未核可即擋）
      local  == approved  → already_current（已在核可版）；否則 → ok（可更新至核可版）

    fail-closed（INV3）：任何一步不確定（治理 gate 讀不到/壞、fetch 失敗、分支不存在）一律 ok=False，
    因為「不更新」永遠比「更新到未核可的版本」安全——現場服務本來就還在跑。
    """
    # ① 先取治理分支（approved 的權威來源），再依它宣告的 approved_branch 取部署 tip。
    if fetch:
        rc, _, err = _git(['fetch', 'origin', GOV_BRANCH])
        if rc != 0:
            return False, {'reason': 'fetch_failed',
                           'message': f'{WAIT_MSG}：取不到治理分支 {GOV_BRANCH}（{err[:120]}）',
                           'approved_branch': GOV_BRANCH}

    g = gov_gate()
    if not g:
        return False, {'reason': 'gate_unreadable',
                       'message': f'{WAIT_MSG}：治理來源 origin/{GOV_BRANCH} 的發佈閘設定檔讀不到'
                                  f'或未填 approved_commit',
                       'gov_branch': GOV_BRANCH, 'gate_path': GATE_PATH_IN_TREE}
    branch = g.get('approved_branch') or 'release'
    approved = _short(g.get('approved_commit'))

    if fetch:
        rc, _, err = _git(['fetch', 'origin', branch])
        if rc != 0:
            return False, {'reason': 'fetch_failed',
                           'message': f'{WAIT_MSG}：取不到遠端 {branch} 分支（{err[:120]}）',
                           'approved_commit': approved, 'approved_branch': branch}

    rc, remote, err = _git(['rev-parse', '--short', f'origin/{branch}'])
    if rc != 0:
        return False, {'reason': 'branch_missing',
                       'message': f'{WAIT_MSG}：遠端沒有 {branch} 分支（尚未有任何核可版本）',
                       'approved_commit': approved, 'approved_branch': branch}
    remote = _short(remote)
    _, local, _ = _git(['rev-parse', '--short', 'HEAD'])
    local = _short(local)

    info = {'approved_branch': branch, 'approved_commit': approved,
            'remote_commit': remote, 'local_commit': local,
            'approved_by': g.get('approved_by', ''), 'approved_at': g.get('approved_at', ''),
            'last_good_commit': _short(g.get('last_good_commit')),
            'gov_branch': GOV_BRANCH,
            'up_to_date': local == approved}

    if remote != approved:
        info['reason'] = 'not_approved'
        info['message'] = (f'{WAIT_MSG}：遠端 {branch}={remote} 與核可版 {approved} 不符。'
                           f'中樞核可前不會更新，現場服務照常運作。')
        return False, info

    if local == approved:
        info['reason'] = 'already_current'
        info['message'] = f'已是核可版 {approved}，無需更新。'
        return False, info

    info['reason'] = 'ok'
    info['message'] = f'可更新至核可版 {approved}。'
    return True, info


# ── 開機 schema 守門 ──────────────────────────────────────────────────────────

_CREATE_RE = re.compile(
    r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`"\[]?(\w+)[`"\]]?\s*\((.*?)\)\s*;',
    re.IGNORECASE | re.DOTALL)
_ADDCOL_RE = re.compile(
    r'ALTER\s+TABLE\s+[`"\[]?(\w+)[`"\]]?\s+ADD\s+COLUMN\s+[`"\[]?(\w+)[`"\]]?',
    re.IGNORECASE)


def _strip_comments(sql):
    """去掉 -- 行註解與 /* */ 區塊註解。

    註解裡的逗號/括號會讓欄位切分與括號深度全亂（實測：'-- 1=外移' 會被當成欄名、
    括號深度被註解裡的 '(' 帶偏 → 表級約束 UNIQUE(a, b) 被誤切成欄位）。
    """
    sql = re.sub(r'/\*.*?\*/', ' ', sql, flags=re.DOTALL)
    sql = re.sub(r'--[^\n]*', ' ', sql)
    return sql


def _parse_cols(body):
    """從 CREATE TABLE 的括號內容抓欄名。跳過 表級約束(PRIMARY KEY(..)/UNIQUE(..)/FOREIGN KEY..)。"""
    cols, depth, cur = [], 0, ''
    for ch in body:
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        if ch == ',' and depth == 0:
            cols.append(cur); cur = ''
        else:
            cur += ch
    cols.append(cur)
    out = []
    for c in cols:
        c = c.strip()
        if not c:
            continue
        first = c.split()[0].strip('`"[]')
        if first.upper() in ('PRIMARY', 'UNIQUE', 'FOREIGN', 'CHECK', 'CONSTRAINT'):
            continue
        out.append(first)
    return out


class SchemaSourceError(RuntimeError):
    """期望 schema 的真相來源（schema.sql / migrate.py）讀不到或建不起來。

    獨立成一類，讓 check_schema 能把「無法舉證」與「舉證後發現缺表」分開報，
    但兩者對外都是不通過——fail-closed。"""


def expected_schema():
    """現行程式期望的 schema：schema.sql 的 CREATE TABLE ＋ migrate.py MIGRATIONS 的增修。

    回傳 {table: set(columns)}。這是**唯一真相來源**——改 schema 一律走 schema.sql / migrate.py，
    守門才不會和實作脫節。

    ★做法：把 schema.sql + MIGRATIONS 真的**建進一個 :memory: DB**，再用 PRAGMA 讀回來。
      （不用 regex 剖 SQL：實測 regex 會把 -- 註解、表級約束 UNIQUE(a, b)、
        DEFAULT (datetime('now')) 的括號通通剖歪 → ie_process 只剖出 4 欄。
        讓 SQLite 自己剖是唯一不會歪的解。）
    """
    mem = sqlite3.connect(':memory:')
    try:
        with open(SCHEMA_SQL, 'r', encoding='utf-8') as f:
            mem.executescript(f.read())
    except Exception as e:
        # ★不可以 except: pass（坑3）：這裡吞掉例外 → exp 變成空 dict →
        #   check_schema 逐表比對時一圈都跑不到 → problems 空 → 回報「schema 正常」。
        #   也就是說：**守門在自己壞掉的時候，會說一切正常**，而且是對每一份 DB 都說。
        #   讀不到期望 schema ≠ schema 沒問題。無法舉證＝不算過，往外拋讓呼叫端擋下。
        mem.close()
        raise SchemaSourceError('讀不到 schema.sql（%s）：%s' % (SCHEMA_SQL, e))

    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location('_mig', os.path.join(BASE, 'migrate.py'))
        mig = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mig)
        migrations = getattr(mig, 'MIGRATIONS', None)
        if migrations is None:
            raise SchemaSourceError('migrate.py 沒有 MIGRATIONS')
    except SchemaSourceError:
        mem.close()
        raise
    except Exception as e:
        # 同理：migrate.py 掛了就代表期望 schema 只有一半（缺 MIGRATIONS 的增修），
        # 拿半份期望去比對＝守門把「缺欄」看成「沒缺」。一律擋。
        mem.close()
        raise SchemaSourceError('載入 migrate.py 失敗：%s' % e)

    for m in migrations:
        for stmt in m.get('sql', []):
            try:
                mem.execute(stmt)
            except Exception:
                # 這層 pass 是對的：duplicate column / already exists ＝ 該欄本來就在
                # schema.sql 裡，兩份真相來源重疊是預期的，不是錯誤。
                # 與上面兩個 pass 的差別：這裡失敗不影響期望 schema 的完整性。
                pass

    exp = {}
    for (t,) in mem.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        if t.startswith('sqlite_'):
            continue
        exp[t] = {r[1] for r in mem.execute(f'PRAGMA table_info({t})')}
    mem.close()
    if not exp:
        # 兩份真相來源都讀到了卻一張表都建不出來 → 內容不對，同樣不能當「沒問題」。
        raise SchemaSourceError('期望 schema 是空的（schema.sql + MIGRATIONS 建不出任何表）')
    return exp


def actual_schema(db_path):
    uri = 'file:' + db_path.replace('\\', '/') + '?mode=ro'
    c = sqlite3.connect(uri, uri=True)
    c.execute('PRAGMA query_only = ON')
    out = {}
    for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        out[t] = {r[1] for r in c.execute(f'PRAGMA table_info({t})')}
    c.close()
    return out


def check_schema(db_path):
    """回傳 (ok, problems, detail)。只驗『該有的有沒有』，多出來的一律放行。

    期望 schema 建不起來 → 直接判不過（fail-closed，見 expected_schema 的說明）。
    """
    if not os.path.exists(db_path):
        return False, [f'DB 不存在：{db_path}'], {}
    try:
        exp = expected_schema()
    except SchemaSourceError as e:
        return False, ['期望 schema 建構失敗，無法舉證這份 DB 配得上現行程式：%s' % e], {}
    act = actual_schema(db_path)
    missing_tables, missing_cols = [], []
    for t, cols in exp.items():
        if t not in act:
            missing_tables.append(t)
            continue
        miss = sorted(cols - act[t])
        if miss:
            missing_cols.append((t, miss))
    problems = []
    for t in sorted(missing_tables):
        problems.append(f'缺表：{t}')
    for t, miss in sorted(missing_cols):
        problems.append(f'缺欄：{t}.{", ".join(miss)}')
    return (not problems), problems, {'expected_tables': len(exp), 'actual_tables': len(act)}


def _emit(msg=''):
    """安全輸出。

    ★別把這行改回 print()：ME129 的主控台是 cp950，print('❌…中文…') 會直接
      UnicodeEncodeError 炸掉——守門本身變成 traceback，現場只看到堆疊錯誤，
      正是本模組要防的「看不懂 + 沒有回頭路」。實測炸在 guard_or_die 第一行。
    """
    try:
        print(msg)
    except UnicodeEncodeError:
        enc = (getattr(sys.stdout, 'encoding', None) or 'ascii')
        sys.stdout.write(msg.encode(enc, 'replace').decode(enc, 'replace') + '\n')


def guard_or_die(db_path):
    """app 啟動時呼叫。schema 不符 → 印明確訊息 + 一鍵回滾指令 → 拒絕啟動（絕不白畫面）。"""
    ok, problems, detail = check_schema(db_path)
    if ok:
        return True
    # 能升級成 UTF-8 就升（訊息才看得懂）；不行也不能炸 → 下面 _emit 還有一層保險。
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    g = load_gate() or {}
    last_good = g.get('last_good_commit') or 'dbbf2cd'
    line = '=' * 72
    _emit(line)
    _emit('[X] 拒絕啟動：DB schema 與現行程式不符（開機守門 schema guard）')
    _emit(line)
    _emit(f'  DB：{db_path}')
    _emit(f'  期望 {detail.get("expected_tables", "?")} 表 / 實際 {detail.get("actual_tables", "?")} 表')
    _emit('  不符項目：')
    for p in problems:
        _emit(f'    - {p}')
    _emit('')
    _emit('  這代表「程式比 DB 新」——若硬啟動，現場會拿到白畫面或掛死，所以這裡直接擋下。')
    _emit('')
    _emit('  修法二選一：')
    _emit('    (1) 升級 DB：python flask_backend\\migrate.py')
    _emit('    (2) 一鍵回滾上一版程式（現場優先，先讓系統跑起來）：')
    _emit('        python flask_backend\\rollback_release.py')
    _emit(f'        → 回滾到 last_good_commit = {last_good}')
    _emit(line)
    return False
