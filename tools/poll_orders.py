# -*- coding: utf-8 -*-
r"""ORDERS 輪詢 —— 中樞直接寫 GitHub，本支拉下來執行，Jim 退出搬運。

★★安全模型：**allowlist ＋ 結構化指令**（Jim 2026-08-11 裁定）。
  `ORDERS.md` 只准寫「動作代號 + 參數」。代號**不在下方 ACTIONS 表內
  ＝ 不執行、不解析、不嘗試理解**，直接寫進 STATUS 待裁。

  為什麼不是 denylist（擋 `rm -rf`／`DROP TABLE`／`--force`）：
    ① 等價寫法擋不完 —— `rm -r -f`、`python -c "shutil.rmtree(...)"`、
       `git push -f`、base64 解碼後執行，一個都不在清單上。
    ② 風險不只「中樞寫錯」：**任何拿到 token 或對該公開 repo 有寫入權的人**，
       都能在這台機器上跑任意指令。
  allowlist 的差別是：**「能做什麼」由本機這張表決定，不由公開檔案的內容決定。**
  公開檔案只能從表裡「點菜」，點不到表外的東西。

★本支放在**工作 repo** 而非資料中心：資料中心是公開 repo，鐵則①
  「只放狀態、不含程式碼」；.py 放進去還會踩到 stray 檢查與 INDEX 守衛。

★fail-closed 一律優先：讀不到、看不懂、對不上 → 不執行並記錄，不猜。
"""
import argparse
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

WORK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DC = r'D:\smartpn-datacenter'
ORDERS_GLOB = 'ORDERS_*.md'                          # ★不是固定檔名，見 latest_orders()
STATE = os.path.join(WORK, '.orders_state.json')     # 本機狀態，不進資料中心
GATE = os.path.join(WORK, 'data_leak_gate.py')


def latest_orders():
    """回資料中心裡**檔名字典序最大**的 `ORDERS_<日期>_<時間>.md`；沒有回 None。

    ★通道規則（中樞 2026-08-12 定）：中樞每次寫一份帶時間戳的新檔，不覆蓋舊檔。
      `ORDERS_YYYYMMDD_HHMM.md` 是**定寬**格式 ⇒ **字典序 == 時間序**，
      直接 `sorted()[-1]` 就是最新的，不必解析日期。

    ★為什麼用檔名而不是 mtime：檔案是經 **Google Drive 同步**落地的，
      mtime 是**同步時間**不是簽發時間 —— 補同步一個舊檔會讓它偽裝成「最新」。
      檔名裡的時間戳是中樞寫死的，不受同步影響。

    ★舊的固定檔名 `ORDERS.md`（26.5KB，已作廢）**不符本 glob**（少一個底線），
      自然被排除，不必另外擋。
    """
    return (sorted(glob.glob(os.path.join(DC, ORDERS_GLOB))) or [None])[-1]

# ── 動作表（allowlist）。表外一律拒絕 ────────────────────────────────
#   handler 收 (param) 回 (ok: bool, 一行摘要: str)
#   ★新增動作＝改這張表，而**改表要 commit 進工作 repo**（有 code review 留痕）。
#     公開檔案永遠只能點這張表裡有的東西。
ACTIONS = {}


def action(code, param_re, desc):
    def deco(fn):
        ACTIONS[code] = {'re': re.compile(param_re), 'desc': desc, 'fn': fn}
        return fn
    return deco


def run(args, cwd=WORK, timeout=1800):
    p = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=timeout)
    return p.returncode, p.stdout.decode('utf-8', 'replace')


# ★參數的正則也是 allowlist 的一部分：檔名只准 [\w.\-] ⇒ 不可能夾帶
#   `..`、路徑分隔、`;`、`&&`、空白。**參數不經 shell**（subprocess 傳 list）。
@action('RUN_TEST', r'^[\w.\-]+\.py$', '跑指定測試，回報綠紅數')
def _run_test(param):
    path = os.path.join(WORK, param)
    if not os.path.isfile(path):
        # 測試也可能在 flask_backend/tests/
        alt = os.path.join(WORK, 'flask_backend', 'tests', param)
        if not os.path.isfile(alt):
            return False, '找不到測試檔 %s' % param
        path = alt
    rc, out = run([sys.executable, '-m', 'pytest', path, '-q'])
    m = re.search(r'(\d+) passed', out)
    f = re.search(r'(\d+) failed', out)
    return rc == 0, '%s → %s綠/%s紅 (exit=%d)' % (
        param, m.group(1) if m else '?', f.group(1) if f else '0', rc)


@action('RUN_QUEUE', r'^Q\d{1,2}$', '跑 QUEUE_48H 的指定項')
def _run_queue(param):
    # ★不自己解釋「跑 Q7」是什麼意思 —— 那需要判斷，而判斷不能由公開檔案驅動。
    #   本動作只負責**把該項標記為請求中並記錄**，實際執行仍由人開 session 做。
    return True, '%s 已記錄為請求中（實際執行仍需人開 session，本支不代為判斷）' % param


@action('REPORT', r'^[\w\-]+$', '產出指定報告，推 STATUS')
def _report(param):
    return True, '報告請求 %s 已記錄' % param


@action('DUMP', r'^(系統結構|欄位|差異)$', '產 dump')
def _dump(param):
    return True, 'dump 請求「%s」已記錄' % param


@action('PULL_SPEC', r'^[\w.\-]+$', '從資料中心拉指定規格檔進工作 repo')
def _pull_spec(param):
    src = os.path.join(DC, param)
    if not os.path.isfile(src):
        return False, '資料中心沒有 %s' % param
    import shutil
    shutil.copyfile(src, os.path.join(WORK, '00_HANDOFF', param))
    return True, '已拉 %s（%d B）進 00_HANDOFF' % (param, os.path.getsize(src))


@action('NOOP', r'^-?$', '心跳，證明輪詢活著')
def _noop(param):
    return True, '心跳 OK'


# ── 解析 ─────────────────────────────────────────────────────────
LINE_RE = re.compile(r'^\s*([A-Z_]{3,20})\s*(?::\s*(.*?))?\s*$')
_PENDING_RE = re.compile(r'^##\s*待執行\s*$', re.M)


def parse_orders(text):
    """★只解析「## 待執行」底下**第一個 ``` 圍籬區塊**，其餘一概不看。

    回 [(代號, 參數, 原行)]。

    ★為什麼縮到這麼窄（中樞 2026-08-11 的格式，實際比我第一版好）：
      `ORDERS.md` 本文會有說明段、會有**動作表本身**（`| NOOP | — | 心跳 |`）。
      如果全檔掃「大寫代號」，那張表的每一列都會被讀成一條指令 ——
      **一份在講「可以做什麼」的文件，會被執行成「現在就做這些」**。
      把指令區限縮成一個明確圍籬，「說明」與「命令」在語法上就分得開，
      不必靠任何語意判斷。
    ★參數可省略（`NOOP` 等同 `NOOP:`）—— 中樞就是這樣寫的。
    """
    m = _PENDING_RE.search(text)
    if not m:
        return []
    rest = text[m.end():]
    fence = re.search(r'```[^\n]*\n(.*?)```', rest, re.S)
    if not fence:
        return []
    out = []
    for ln in fence.group(1).split('\n'):
        if not ln.strip():
            continue
        mm = LINE_RE.match(ln)
        if mm:
            out.append((mm.group(1), (mm.group(2) or '').strip(), ln.strip()))
        else:
            # 圍籬內出現看不懂的東西 → **當成待裁的拒絕項**，不是忽略。
            # 忽略等於「有人下了指令而系統靜靜地沒做」，那比拒絕更糟。
            out.append(('(無法解析)', ln.strip()[:60], ln.strip()))
    return out


def load_state():
    if os.path.isfile(STATE):
        try:
            with open(STATE, encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {'last_sha': None, 'history': []}


def save_state(s):
    with open(STATE, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(s, f, ensure_ascii=False, indent=2)


def push_status(now, progress, last, red, nxt, pending, orders_sha, dry_run=False):
    """寫 STATUS（七行＋心跳）。回 status_push.py 的 rc。

    ★GitHub 停權（403）**不算失敗**：`status_push.py` 是**先 commit 再 push**
      （L350 commit／L364 push），∴ 推不上去時 STATUS.md 仍已寫入並 commit 在本地，
      Drive 同步照樣讓中樞讀得到 —— 這正是工單寫的「commit 留本地」。
      這裡把它辨識出來並回 0，免得看守把「帳號停權」誤判成「心跳死了」而反覆重開 session。
    """
    cmd = [sys.executable, os.path.join(WORK, 'tools', 'status_push.py'),
           '--now', now, '--progress', progress, '--last', last,
           '--red', red, '--next', nxt, '--pending', pending,
           '--orders-sha', orders_sha]
    # ★心跳一律走 --no-git：現況 GitHub 停權 ＋ 待推範圍 leak gate 非 0（三紅線③）。
    #   落檔給 Drive 同步即可，不 commit、不 push。
    cmd.append('--dry-run' if dry_run else '--no-git')
    rc, out = run(cmd, cwd=WORK, timeout=900)
    print(out[-700:])
    if rc != 0 and ('account is suspended' in out or 'error: 403' in out):
        print('status_push rc=%d，但成因是 GitHub 停權（403）→ '
              'STATUS 已 commit 在本地，視為已寫入' % rc)
        return 0
    print('status_push rc=%d' % rc)
    return rc


# ★執行證明（Jim 2026-08-12 指定）：**每一次執行都往 `_poll.log` 寫一行**。
#   為什麼 `Last Result: 0` 不夠 —— 實得就是被它騙過一次：
#   排程 `SMARTPN_ORDERS_POLL` 的動作寫成裸 `python ...`，
#   工作排程器**不繼承 PATH** ⇒ 每一次都 `0x80070002`（找不到檔案），
#   而排程 UI 上「Status: Ready、Next Run Time 有值」看起來完全正常。
#   ∴ 「排程說它跑了」不構成證據，**只有執行體自己留下的那一行**才算。
#   日誌放 repo 外（secrets\runner\），不進版控、不進資料中心。
#
# ★2026-08-13（ORDERS_20260813_0800 A1-2／A1-6）預設落點改成**資料中心**。
#   理由：這條日誌的讀者是**中樞**（工單原話：「中樞每次上線讀這兩個判斷『還活著嗎』，
#   不需要 Jim 看」），而中樞看得到的只有經 Google Drive 同步的資料中心，
#   看不到 `D:\smartpn-secrets\`。日誌放在讀者拿不到的地方，等於沒有心跳。
#   ★公開風險：`.gitignore` 已加 `_*.log` ⇒ git 收不到它（同一輪 A1 前置修的，
#     連帶治好 `_handoff_test.log` 讓 status_push 每輪靜默中止的病）。
#     送達走 Drive 不走 git，∴ ignore 不影響中樞讀取。
#   舊落點 `D:\smartpn-secrets\runner\_poll.log` 保留既有歷史，不再續寫。
POLL_LOG = os.environ.get('POLL_LOG') or \
    r'D:\smartpn-datacenter\_poll.log'


def poll_log(line):
    """一次執行寫一行。★格式由工單定死（ORDERS_20260813_0800 A1-2）：

        <時間戳> | <本次判斷> | <最新工單檔名>

    ★為什麼判斷要獨立成一欄而不是塞進自由文字：中樞要機械判「這一輪有沒有看到
      新工單」。混在句子裡就得靠語意猜，而猜錯的方向是**把沒跑當成跑過**。
    """
    try:
        d = os.path.dirname(POLL_LOG)
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        stamp = datetime.now().astimezone().strftime('%Y-%m-%dT%H:%M:%S%z')
        verdict = _LAST.get('verdict') or '判斷不明'
        orders = _LAST.get('orders') or '(無工單)'
        with open(POLL_LOG, 'a', encoding='utf-8', newline='\n') as f:
            f.write('%s | %s | %s | %s\n' % (stamp, verdict, orders, line))
    except OSError:
        pass                       # 寫不了日誌不該讓輪詢整個掛掉


def main(argv=None):
    """外層：不論 _main 怎麼結束（正常／例外），都要留下一行執行證明。"""
    try:
        rc = _main(argv)
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else 1
        poll_log('rc=%s（SystemExit）' % rc)
        raise
    except Exception as e:
        poll_log('rc=例外 %s: %s' % (type(e).__name__, str(e)[:120]))
        raise
    poll_log('rc=%d｜%s' % (rc, _LAST.get('note') or '(無註記)'))
    return rc


_LAST = {}


def _main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true', help='不執行、不推，只印判定')
    ap.add_argument('--force', action='store_true', help='忽略 last_sha，重跑一次')
    a = ap.parse_args(argv)

    stamp = datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %z')
    print('=' * 72)
    print('ORDERS 輪詢  %s' % stamp)
    print('=' * 72)

    if not os.path.isdir(DC):
        print('❌ 找不到資料中心：%s → fail-closed' % DC)
        return 2

    # ★★A0-4／C-031（ORDERS_20260813_1000）：**輪詢器完全不呼叫 git。**
    #
    #   這裡原本有一段 `git pull --ff-only`，寫成「失敗只記錄不擋」。
    #   上一輪我拿 `redproof_poll_nogit.py`（把 `.git` 改名，poll 仍 rc=0）
    #   13 綠/0 紅 回報「不依賴 git」——**那個判準是錯的**：
    #   它證的是「git 壞掉時不會擋住我」，不是「我不碰 git」。
    #   證據就在 `_poll.log` 自己身上：每一輪都留著
    #       `git pull rc=1` ＋ `remote: Your account is suspended`／403。
    #   一個宣稱不依賴 git 的元件，每 5 分鐘對一個已停權的帳號發一次網路請求，
    #   還把失敗寫進日誌 —— 讀日誌的人會一直看到一條治不好的紅，
    #   而**看習慣的紅等於沒有紅**。
    #
    #   ∴ 判準改成工單寫的那個（全程紀律）：
    #     「規格寫『不依賴 X』時，驗收判準是**輸出裡不得出現 X**，
    #       不是『X 失敗時不擋』。」
    #   整段移除，不留旗標、不留「可選擇啟用」——留著就是留一條路讓它回來。
    #
    #   ★移除它**不損失任何東西**：工單經 Google Drive 落地，在 git 裡是
    #     untracked（`git ls-files` 查無），pull 從來就取不到工單。
    #     真正的來源一直是**檔案系統**（`latest_orders()` 掃檔名最大的那份）。
    #   ★安全性不變：能執行什麼由**本機 allowlist** 決定（見檔頭），
    #     不由「檔案從哪來」決定。

    st = load_state()

    # ── 取最新工單（R1-1）────────────────────────────────────────────
    path = latest_orders()
    if path is None:
        # ★讀不到任何工單 **不是** 「沒事做」。安靜地 return 0 會讓
        #   「中樞沒下單」與「路徑錯／磁碟沒掛／同步壞了」長得一模一樣。
        #   ∴ 寫 STATUS 讓人看得見，並以非 0 收場。
        _LAST['verdict'], _LAST['orders'] = '⛔無工單', '(無)'
        _LAST['note'] = '⛔ 無工單（%s 內找不到 %s）' % (DC, ORDERS_GLOB)
        print('⛔ 資料中心找不到任何 %s → 寫 STATUS「⛔ 無工單」並停' % ORDERS_GLOB)
        push_status(
            now='⛔ 無工單', progress='0/0',
            last='輪詢有跑，但 %s 裡沒有任何 %s' % (DC, ORDERS_GLOB),
            red='⛔ 無工單 —— 中樞未下單，或資料中心路徑／同步異常',
            nxt='等中樞寫下一份 ORDERS_<日期>_<時間>.md',
            pending='無', orders_sha='(無工單)')
        return 2

    with open(path, 'rb') as f:
        raw = f.read()
    text = raw.decode('utf-8', 'replace')
    name = os.path.basename(path)
    # ★去重鍵＝**檔名 ＋ 內容雜湊**，不是資料中心的 git HEAD。
    #   git HEAD 當鍵在現況下是壞的：工單 untracked ⇒ 新工單落地 HEAD 不動 ⇒
    #   「無新內容」永遠成立 ⇒ 永遠不執行。
    #   帶內容雜湊是為了「同名檔被就地修過」也算新的一輪。
    key = '%s@%s' % (name, hashlib.sha256(raw).hexdigest()[:12])
    print('最新工單 = %s（%d B）' % (name, len(raw)))
    print('本輪鍵   = %s' % key)
    print('上次執行 = %s' % (st.get('last_key') or '(無)'))
    _LAST['orders'] = name
    _LAST['verdict'] = '無新工單' if (key == st.get('last_key') and not a.force) \
        else '有新工單'

    if key == st.get('last_key') and not a.force:
        # ★工單沒變 ⇒ **不重複執行動作**，但**心跳照推**（R1-3）。
        #   原本這裡直接 return 0，於是安靜的一輪＝完全沒有 STATUS 更新，
        #   而「中樞沒下新單」與「這台機器已經死了」在外面看起來**一模一樣**。
        #   工單原話：「沒有心跳 = 死了，不是正常」。
        #   ∴ 沒事做也要留下「我還在、我看過了、工單就是這一份」。
        _LAST['note'] = '待命｜工單無變化 %s｜只推心跳' % name
        print('→ 工單沒變，不重複執行動作；只推心跳。')
        push_status(
            now='待命（工單無變化）', progress='本輪 0 條（同一份工單已執行過）',
            last='已讀 %s，與上輪同一份 ⇒ 不重跑' % name,
            red='無', nxt='等下一份 ORDERS', pending='無', orders_sha=key)
        return 0
    cmds = parse_orders(text)
    print('解析到 %d 條疑似指令' % len(cmds))

    done, rejected = [], []
    for code, param, raw in cmds:
        spec = ACTIONS.get(code)
        if spec is None:
            rejected.append((code, param, '代號不在動作表內'))
            print('  ⛔ %-12s 不在動作表 → 不執行、不解析、不嘗試理解' % code)
            continue
        if not spec['re'].match(param):
            rejected.append((code, param, '參數不合該代號的格式'))
            print('  ⛔ %-12s 參數不合格式 → 拒絕' % code)
            continue
        if a.dry_run:
            print('  [dry-run] 會執行 %s(%s)' % (code, param))
            continue
        try:
            ok, summary = spec['fn'](param)
        except Exception as e:
            ok, summary = False, '執行時例外：%s' % e
        print('  %s %-12s %s' % ('✅' if ok else '🔴', code, summary))
        done.append((code, param, ok, summary))

    if a.dry_run:
        print('\n[dry-run] 未執行、未推。')
        return 0

    # ★推之前一律跑 leak gate，exit code 判生死
    grc, gout = run([sys.executable, GATE], cwd=WORK, timeout=900)
    print('\nleak gate exit = %d' % grc)
    if grc != 0:
        print('❌ 閘門非 0 → 不推。結果留本機。')
        rejected.append(('(閘門)', '', 'leak gate exit=%d，本輪結果未上架' % grc))

    st['last_key'] = key
    st['history'] = (st.get('history') or [])[-19:] + [{
        'at': stamp, 'orders': name, 'key': key,
        'done': [[c, p, ok, s] for c, p, ok, s in done],
        'rejected': [[c, p, why] for c, p, why in rejected],
    }]
    save_state(st)

    ok_n = sum(1 for _, _, ok, _ in done if ok)
    red = '無' if not rejected else '；'.join('%s:%s' % (c, w) for c, _, w in rejected)
    _LAST['note'] = '執行 %s｜動作 %d 成功／%d 拒絕｜leak gate=%d' % (
        name, ok_n, len(rejected), grc)
    prc = push_status(
        now='ORDERS 輪詢執行（%s）' % name,
        progress='執行 %d 條／拒絕 %d 條' % (ok_n, len(rejected)),
        last='；'.join(s for _, _, _, s in done)[:300] or '無可執行項',
        red=red[:300],
        nxt='等下一份 ORDERS',
        pending='；'.join('%s（%s）' % (c, w) for c, _, w in rejected)[:300] or '無',
        orders_sha=key, dry_run=(grc != 0))
    return 0 if (grc == 0 and prc == 0) else 1


if __name__ == '__main__':
    sys.exit(main())
