# -*- coding: utf-8 -*-
r"""A0-5／C-032：單一 session 鎖 —— 搶樹**自動解**，不寫 `_ALERT`、不停、不問。

規格（ORDERS_20260813_1030 內容區，規格書 18 部十節）：
  ① 要寫工作樹前先取鎖：`D:\smartpn-mp-model-wt\.session.lock`
     內容：`PID | 開始時間 | 目前項目`
  ② 鎖不存在        → 建鎖（寫自己 PID）→ 可寫，做主線
  ③ 鎖存在且 PID 活著 → 取不到 → 自動改做不碰工作樹的項（A13）；15 分鐘後重試
  ④ 鎖存在但 PID 已死 → 遺留鎖 → 覆蓋成自己的 → 可寫
  ⑤ session 結束時釋放鎖（刪檔）

★**兩個 session 同時存在不是錯誤**（`resume_loop` 本來就會生）。
  要防的是「**同時寫同一個檔**」，不是「同時存在」——∴ 這裡鎖的是**寫入權**，
  不是進程數。這正是把搶樹從停止條件降級成自動處置的前提。

★PID 復用的已知限制，寫在這裡而不是假裝沒有：
  Windows 的 PID 會被回收，∴ 「檔案裡那個號碼現在活著」**不等於**「當初那個 session 還活著」。
  單看 PID 有機會把一個**遺留鎖**誤判成有效鎖（後果：本 session 白白降級去做 A13，
  15 分鐘後再試 —— 代價小）。反過來（把有效鎖誤判成遺留鎖）才是貴的，
  因為那會讓兩個 session 同時寫。∴ 這裡刻意**偏向「判成還活著」**：
  ① 除了 PID 還存**進程名**，兩者都對上才算活著；
  ② `tasklist` 查不出來時一律當**活著**（fail-closed 往「不寫」的方向）。

★為什麼不用 `os.kill(pid, 0)`：那在 Windows 上對**任何**存在的 PID 都成功，
  包含不是我們開的那些，等於把①的偏向整個抵消掉。
"""
import argparse
import os
import re
import subprocess
import sys
import time
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

WORK = r'D:\smartpn-mp-model-wt'
LOCK = os.path.join(WORK, '.session.lock')
SEP = ' | '


def _tasklist(pid):
    """回 (該 PID 的映像名 or None, 查得出來嗎)。★查不出來 → (None, False)。"""
    try:
        p = subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid, '/NH', '/FO', 'CSV'],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
    except Exception:
        return None, False
    out = p.stdout.decode('utf-8', 'replace').strip()
    if not out or 'No tasks' in out or '沒有' in out:
        return None, True
    first = out.split('\n')[0].strip()
    if not first.startswith('"'):
        return None, True
    return first.split('","')[0].lstrip('"'), True


def pid_alive(pid, name=None):
    """回 (是否活著, 說明)。★查不出來一律當**活著**（見檔頭 fail-closed 方向）。

    ★`pid` 不是整數時**回「不活著」而不是炸**：拿不到 PID 的鎖沒有持有者可言，
      等同遺留鎖。第一版沒擋，`pid_alive(None)` 在格式化字串那行才 TypeError ——
      而那個例外會從 `acquire()` 一路冒出去，把「鎖判斷不出來」變成「整支掛掉」。
    """
    if not isinstance(pid, int):
        return False, 'PID 不是整數（%r）⇒ 沒有持有者，當成遺留鎖' % (pid,)
    img, ok = _tasklist(pid)
    if not ok:
        return True, 'tasklist 查不出 PID %d → 保守當成活著（不搶寫入權）' % pid
    if img is None:
        return False, 'PID %d 不存在' % pid
    if name and img.lower() != name.lower():
        return False, 'PID %d 存在但映像名是 %s（鎖裡記的是 %s）⇒ PID 被回收，非原 session' % (
            pid, img, name)
    return True, 'PID %d 活著（%s）' % (pid, img)


def parse_kv_lock(text):
    r"""★K17／C-745：把【格式①】（多行 `key=value`）裡的 PID 解出來。回 (pid, kv)。

    ★格式①（現物，C-744 實查抄的樣子）：
        session=SESSION_20260818_1613_RUN1
        pid_note=runner 第1圈 claude pid=10612
        start=2026-08-18 16:13 +0700
        scope=K14 s3_verify 複驗 / K15 s1_selfproof / S14 九幕

    ★★為什麼非解不可（C-744 判準⑥ 實得）：不解的話 `read_lock()` 回 `broken=True`，
      而 `acquire()` 對 broken 的處置是【當成遺留鎖覆蓋】⇒ ★**把別人的活鎖覆蓋掉**——
      那正是這把鎖存在的唯一理由要防的事。
    ★★只補「解得出 PID」這一件：C-744 判準⑪ 量過，格式① + PID 已死時
      兩個讀者本來就會判成遺留鎖、可接管（★對的方向）⇒ 不動那一半。
    ★兩條規則，兩條都釘在現物上，不另發明：
      ① 有一個 key 就叫 `pid`（值是純數字）
      ② 任何一個值裡出現 `pid=<數字>`（現物是 `pid_note` 那一行）
    """
    kv = {}
    for line in text.splitlines():
        if '=' not in line:
            continue
        k, v = line.split('=', 1)
        kv[k.strip()] = v.strip()
    for k, v in kv.items():
        if k.lower() == 'pid' and v.isdigit():
            return int(v), kv
    for v in kv.values():
        m = re.search(r'\bpid\s*=\s*(\d+)', v, re.I)
        if m:
            return int(m.group(1)), kv
    return None, kv


def read_lock(path=LOCK):
    """回 dict 或 None。格式壞掉 → 當成**遺留鎖**（可覆蓋），但講清楚。"""
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            text = f.read()
    except OSError:
        return None
    line = text.split('\n', 1)[0].strip()
    parts = [p.strip() for p in line.split(SEP)]
    if len(parts) >= 3 and parts[0].isdigit():
        d = {'pid': int(parts[0]), 'started': parts[1], 'item': parts[2],
             'raw': line, 'broken': False, 'fmt': 'line'}
        d['name'] = parts[3] if len(parts) > 3 else None
        return d
    # ★K17／C-745：不是單行格式 → 再試【格式①】，解得出 PID 就**不是**壞掉的鎖。
    #   ★`name` 留 None：格式① 裡沒有映像名，★編一個出來等於拿假資料去比對
    #     （`pid_alive()` 對 name=None 只比 PID，那是它自己文件寫好的行為）。
    kvpid, kv = parse_kv_lock(text)
    if kvpid is not None:
        return {'pid': kvpid, 'started': kv.get('start', ''),
                'item': kv.get('scope', '') or kv.get('session', ''),
                'raw': line, 'broken': False, 'name': None, 'fmt': 'kv'}
    return {'pid': None, 'started': '', 'item': '', 'raw': line, 'broken': True}


def write_lock(item, path=LOCK, pid=None, name=None):
    pid = pid or os.getpid()
    name = name or os.path.basename(sys.executable)
    started = datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %z')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(SEP.join([str(pid), started, item, name]) + '\n')
    return {'pid': pid, 'started': started, 'item': item, 'name': name}


# ★「沒登記的寫入者」偵測（本輪實得，2026-08-13 09:07）。
#   工單說「鎖不存在 → 建鎖 → 做主線」。但今天現場是：**鎖不存在，而工作樹正在被寫**
#   —— 另一個 session 比這套鎖更早開工，它不知道要登記。
#   照字面建鎖然後開始改 `ie_model_edit.html`，會滿足條文卻**正好造成鎖要防的那件事**：
#   工單自己寫了「要防的是**同時寫同一個檔**，不是同時存在」。
#   ∴ 建鎖前再問一句：工作樹最近有沒有**別人**在寫？有 → 當成「鎖被未登記者持有」，
#   走工單第③條（自動改做 A13，15 分鐘後重試）—— 這條路工單已經鋪好了，不必停、不必問。
#   ★只看**工作樹內會被 A5~A11 改到的檔**，不看 tools/runner/（那是本 session 自己在寫）。
WATCH = ('ie_model_edit.html', 'atlas_i18n.js',
         os.path.join('flask_backend', 'app.py'),
         os.path.join('flask_backend', 'database.py'))
QUIET_SEC = 10 * 60


def foreign_writer(work=WORK, quiet_sec=QUIET_SEC, now=None):
    """回 (有沒有別人在寫, 說明)。★判斷不出來 → 回「沒有」（不擋主線）。

    方向：這裡誤判成「有人在寫」的代價是本 session 去做 A13、15 分鐘後重試（小）；
    誤判成「沒人」的代價是兩個 session 同時改同一個檔（大，而且是安靜的）。
    但**閾值本身**要保守到不會把自己的舊編輯算進去 —— ∴ 只認 `quiet_sec` 內的。
    """
    now = now or time.time()
    hits = []
    for rel in WATCH:
        p = os.path.join(work, rel)
        try:
            age = now - os.path.getmtime(p)
        except OSError:
            continue
        if age < quiet_sec:
            hits.append('%s（%d 秒前）' % (rel, int(age)))
    if hits:
        return True, '工作樹 %d 秒內有寫入：%s' % (quiet_sec, '、'.join(hits))
    return False, '工作樹 %d 秒內沒有寫入' % quiet_sec


def acquire(item, path=LOCK, check_foreign=True):
    """回 (拿到了嗎, 說明, 現有鎖 or None)。★不丟例外、不停、不問。"""
    cur = read_lock(path)
    if cur is None:
        if check_foreign:
            busy, why = foreign_writer()
            if busy:
                return False, ('③取不到：鎖雖不存在，但有**未登記的寫入者**（%s）'
                               '—— 建鎖後開工正好造成鎖要防的那件事' % why), None
        write_lock(item, path)
        return True, '②鎖不存在且工作樹安靜 → 已建鎖，做主線（PID %d）' % os.getpid(), None
    if cur.get('broken'):
        write_lock(item, path)
        return True, '鎖檔格式壞掉（%r）→ 當成遺留鎖覆蓋，做主線' % cur['raw'][:60], cur
    if cur['pid'] == os.getpid():
        write_lock(item, path)                 # 更新「目前項目」
        return True, '鎖本來就是自己的（PID %d）→ 更新目前項目' % os.getpid(), cur
    alive, why = pid_alive(cur['pid'], cur.get('name'))
    if alive:
        return False, ('③取不到：鎖被 PID %d 持有（%s），目前項目「%s」'
                       % (cur['pid'], why, cur['item'])), cur
    write_lock(item, path)
    return True, '④遺留鎖（%s）→ 已覆蓋成自己的，做主線' % why, cur


def release(path=LOCK):
    """⑤釋放。★只刪**自己的**鎖：刪別人的鎖等於把兩個 session 同時放進來。"""
    cur = read_lock(path)
    if cur is None:
        return True, '沒有鎖可釋放'
    if cur.get('pid') != os.getpid():
        return False, '不刪：鎖屬於 PID %s，不是我（%d）' % (cur.get('pid'), os.getpid())
    try:
        os.remove(path)
    except OSError as e:
        return False, '刪不掉：%s' % e
    return True, '已釋放'


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['acquire', 'release', 'status'])
    ap.add_argument('--item', default='(未指定)')
    ap.add_argument('--lock', default=LOCK)
    a = ap.parse_args(argv)

    if a.cmd == 'status':
        cur = read_lock(a.lock)
        if cur is None:
            print('無鎖')
            return 1
        alive, why = (pid_alive(cur['pid'], cur.get('name'))
                      if cur.get('pid') else (False, '格式壞掉'))
        print('鎖：%s\n持有者：%s' % (cur['raw'], why))
        return 0 if alive else 2

    if a.cmd == 'release':
        ok, why = release(a.lock)
        print(why)
        return 0 if ok else 1

    got, why, _ = acquire(a.item, a.lock)
    print(why)
    if got:
        print('→ 做主線：%s' % a.item)
    else:
        print('→ ★自動改做 A13（只碰 tools/runner/），15 分鐘後重試取鎖。'
              '不寫 _ALERT、不停、不問。')
    return 0 if got else 3


if __name__ == '__main__':
    sys.exit(main())
