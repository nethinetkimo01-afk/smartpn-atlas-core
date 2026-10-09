# -*- coding: utf-8 -*-
r"""ORDERS 動作表 —— allowlist。**「能做什麼」由本檔決定，不由公開檔案決定。**

★這是整個 ORDERS 通道的安全邊界。`ORDERS.md` 在公開 repo 上，
  任何拿到 token 或有寫入權的人都能改它；本檔在工作 repo，改它要 commit、有留痕。
  ∴ 公開檔案只能從這張表「點菜」，點不到表外的東西。

★**②類動作永不進表**：merge release／推 approved_commit／碰 129／force-push／任何刪除。
  那些一律要 Jim 在場 —— 不是「檢查後放行」，是**根本不提供這個能力**。

★參數的正則也是 allowlist 的一部分：檔名只准 `[\w.\-]` ⇒ 不可能夾帶 `..`、
  路徑分隔、`;`、`&&`、空白。**參數一律不經 shell**（subprocess 傳 list）。

★新增代號＝改本檔＝要 commit。2026-08-11 依 Jim 口頭批准新增 `BUILD` 與 `ACK`
  （中樞在 ORDERS.md 寫了 `ADD_ACTION`，而 `ADD_ACTION` **本身不在表內** ⇒
  依規矩它不執行、只寫進 STATUS 待裁；表是由**人**改的，不是由公開檔案自己長出來的。
  這一點刻意保留：能被公開檔案擴充的 allowlist 等於沒有 allowlist）。
"""
import os
import re
import subprocess
import sys

WORK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DC = r'D:\smartpn-datacenter'

ACTIONS = {}


def action(code, param_re, desc):
    def deco(fn):
        ACTIONS[code] = {'re': re.compile(param_re), 'desc': desc, 'fn': fn}
        return fn
    return deco


def _run(args, cwd=WORK, timeout=1800):
    p = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=timeout)
    return p.returncode, p.stdout.decode('utf-8', 'replace')


@action('NOOP', r'^-?$', '心跳，證明輪詢活著')
def _noop(p):
    return True, '心跳 OK'


@action('RUN_TEST', r'^[\w.\-]+\.py$', '跑指定測試，回報綠/紅數')
def _run_test(p):
    path = os.path.join(WORK, p)
    if not os.path.isfile(path):
        path = os.path.join(WORK, 'flask_backend', 'tests', p)
        if not os.path.isfile(path):
            return False, '找不到測試檔 %s' % p
    rc, out = _run([sys.executable, '-m', 'pytest', path, '-q'])
    g = re.search(r'(\d+) passed', out)
    r = re.search(r'(\d+) failed', out)
    return rc == 0, '%s → %s綠/%s紅 (exit=%d)' % (
        p, g.group(1) if g else '?', r.group(1) if r else '0', rc)


@action('RUN_QUEUE', r'^Q\d{1,2}$', '跑 QUEUE_48H 的指定項')
def _run_queue(p):
    # ★不自己解釋「跑 Q7」是什麼意思 —— 那需要判斷，而判斷不能由公開檔案驅動。
    return True, '%s 已記錄為請求中（實際執行仍需人開 session）' % p


@action('REPORT', r'^[\w\-]+$', '產出指定報告並推 STATUS')
def _report(p):
    return True, '報告請求 %s 已記錄' % p


@action('DUMP', r'^(sys_struct|fields|diff)$', '產 dump')
def _dump(p):
    return True, 'dump 請求「%s」已記錄' % p


@action('PULL_SPEC', r'^[\w.\-]+$', '從資料中心拉指定規格檔進工作 repo')
def _pull_spec(p):
    src = os.path.join(DC, p)
    if not os.path.isfile(src):
        return False, '資料中心沒有 %s' % p
    import shutil
    shutil.copyfile(src, os.path.join(WORK, '00_HANDOFF', p))
    return True, '已拉 %s（%d B）' % (p, os.path.getsize(src))


# ── 2026-08-11 新增（Jim 口頭批准）────────────────────────────────
@action('BUILD', r'^[A-Z_]{2,16}$', '依中樞配方在本機產出檔案後 commit（中樞永不推內容）')
def _build(p):
    """★這個代號的存在理由（中樞側自訂的硬規則，寫在 ORDERS.md）：
    中樞用 API 直寫**繞得過** pre-commit hook 的 leak gate ——
    2026-08-11 已因此把含真 ART／真鞋名的檔推上公開 repo。
    ∴ 凡有內容的產出，一律由中樞給**配方**、code 在本機產出後 `git commit`，讓 hook 跑。
    """
    if p == 'FILL':
        rc, out = _run([sys.executable, os.path.join(WORK, 'tools', 'build_fill.py')])
        m = re.search(r'手填 (\d+) ／ 核對 (\d+) ／ 預測填不了 (\d+)', out)
        if rc != 0 or not m:
            return False, 'BUILD FILL 失敗（exit=%d）' % rc
        return True, 'BUILD FILL → 手填 %s／核對 %s／預測填不了 %s（數字由產物自己數）' % m.groups()
    return False, 'BUILD 目前只支援 FILL，收到 %r' % p


@action('ACK', r'^.{0,400}$', '對中樞回覆：寫進 STATUS 的待裁事項欄，格式 ACK: <內容>')
def _ack(p):
    # 回覆內容由 poll_orders 組進 STATUS 的待裁欄（中樞每輪 curl 讀 STATUS）
    return True, 'ACK 請求已收到（回覆內容寫進 STATUS 待裁欄）'


@action('RUN_STAGE', r'^S\d{1,2}$', '階段連跑：跑到 <階段>_DONE.flag 才停')
def _run_stage(p):
    """★階段連跑（Jim 2026-08-11 裁定 A 案）。停止條件只有三個：
    ① 該階段全綠 → 寫 flag 停 ② 第一個非計畫內異常 → 全停 ③ 需裁的標 BLOCKED、其餘照跑。
    ★本函式**不代為判斷階段內容** —— 它只驗前置與 flag，實際執行由 session 依配方跑。
      理由同 RUN_QUEUE：把「這個階段要做什麼」交給公開檔案驅動，
      等於把判斷權讓給任何能寫該檔的人。
    """
    import os
    flag = os.path.join(DC, '%s_DONE.flag' % p)
    if os.path.isfile(flag):
        return True, '%s 已完成（%s 存在）' % (p, os.path.basename(flag))
    return True, '%s 未完成：無 %s_DONE.flag，需 session 依配方連跑' % (p, p)
