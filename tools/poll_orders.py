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
import json
import os
import re
import subprocess
import sys
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

WORK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DC = r'D:\smartpn-datacenter'
ORDERS = os.path.join(DC, 'ORDERS.md')
STATE = os.path.join(WORK, '.orders_state.json')     # 本機狀態，不進資料中心
GATE = os.path.join(WORK, 'data_leak_gate.py')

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


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true', help='不執行、不推，只印判定')
    ap.add_argument('--force', action='store_true', help='忽略 last_sha，重跑一次')
    a = ap.parse_args(argv)

    stamp = datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %z')
    print('=' * 72)
    print('ORDERS 輪詢  %s' % stamp)
    print('=' * 72)

    if not os.path.isdir(os.path.join(DC, '.git')):
        print('❌ 找不到資料中心：%s → fail-closed' % DC)
        return 2

    rc, out = run(['git', 'pull', '--ff-only', 'origin', 'main'], cwd=DC, timeout=300)
    print('git pull rc=%d' % rc)
    if rc != 0:
        print(out[-500:])
        print('❌ pull 失敗 → 不執行（可能有本地分歧，需人看）')
        return 2

    rc, sha = run(['git', 'rev-parse', 'HEAD'], cwd=DC)
    sha = sha.strip()
    st = load_state()
    print('資料中心 HEAD = %s' % sha[:9])
    print('上次執行的 ORDERS commit = %s' % (st['last_sha'][:9] if st['last_sha'] else '(無)'))

    if sha == st['last_sha'] and not a.force:
        print('→ 無新內容，不執行。')
        return 0

    if not os.path.isfile(ORDERS):
        print('→ 資料中心沒有 ORDERS.md，不執行。')
        return 0

    with open(ORDERS, 'rb') as f:
        text = f.read().decode('utf-8', 'replace')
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

    st['last_sha'] = sha
    st['history'] = (st.get('history') or [])[-19:] + [{
        'at': stamp, 'sha': sha,
        'done': [[c, p, ok, s] for c, p, ok, s in done],
        'rejected': [[c, p, why] for c, p, why in rejected],
    }]
    save_state(st)

    # 寫 STATUS（八行：原七行 ＋ 上次執行的 ORDERS commit sha）
    ok_n = sum(1 for _, _, ok, _ in done if ok)
    red = '無' if not rejected else '；'.join('%s:%s' % (c, w) for c, _, w in rejected)
    push = [sys.executable, os.path.join(WORK, 'tools', 'status_push.py'),
            '--now', 'ORDERS 輪詢執行',
            '--progress', '執行 %d 條／拒絕 %d 條' % (ok_n, len(rejected)),
            '--last', '；'.join(s for _, _, _, s in done)[:300] or '無可執行項',
            '--red', red[:300],
            '--next', '等下一條 ORDERS',
            '--pending', '；'.join('%s（%s）' % (c, w) for c, _, w in rejected)[:300] or '無',
            '--orders-sha', sha]
    if grc != 0:
        push.append('--dry-run')
    prc, pout = run(push, cwd=WORK, timeout=900)
    print(pout[-700:])
    print('status_push rc=%d' % prc)
    return 0 if (grc == 0 and prc == 0) else 1


if __name__ == '__main__':
    sys.exit(main())
