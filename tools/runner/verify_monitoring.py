# -*- coding: utf-8 -*-
r"""A13 補監控：把「這台機器還活著嗎」變成**一條指令答得出來**的事。

工單點名三件（ORDERS_20260813_1030 A13）：
  ① `_poll.log` 完整化
  ② 排程 `0x80070002`
  ③ `verify_resume.bat`

★這支的判準一律是「**執行體自己留下的證據**」，不是元件說自己好。
  這條規矩是被騙出來的：`SMARTPN_ORDERS_POLL` 曾經每一次都
  `0x80070002`（工作排程器不繼承 PATH ⇒ 裸 `python` 找不到），
  而排程 UI 上 `Status: Ready`、`Next Run Time` 有值、看起來完全正常。
  ∴ 這裡**不接受** `Last Result: 0`：要嘛日誌多一行，要嘛就是沒跑。

三段各自能單獨判紅；不做「全部都好」這種一句話結論。
"""
import os
import re
import subprocess
import sys
import time
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(os.path.dirname(HERE))
DC = r'D:\smartpn-datacenter'
POLL_LOG = os.path.join(DC, '_poll.log')
RESUME_LOG = os.path.join(DC, '_resume.log')
STATUS = os.path.join(DC, 'STATUS.md')
POLL_BAT = os.path.join(DC, '_auto', 'poll.bat')
RESUME_BAT = os.path.join(DC, '_auto', 'resume.bat')
STARTUP = os.path.join(os.environ.get('APPDATA', ''), 'Microsoft', 'Windows',
                       'Start Menu', 'Programs', 'Startup',
                       'smartpn_auto_resume.bat')
TASK = 'SMARTPN_ORDERS_POLL'
# `_poll.log` 的行格式（A1-2 定死）：時間戳 | 判斷 | 工單檔名 | 備註
POLL_LINE = re.compile(r'^\S+ \| [^|]+ \| [^|]+ \| ')

R = []


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name,
                         ('\n        └─ %s' % detail) if detail else ''))
    return bool(ok)


def sh(args, timeout=1800):
    """回 (rc, 輸出)。★輸出**同時**用 UTF-8 與 cp950 解一遍再串起來。

    ★這是 CLAUDE.md 坑①的實例，本輪當場踩到：
      `schtasks /query /v` 在這台繁中 Windows 下輸出的是 **cp950 的中文欄名**
      （`執行工作:`／`上次結果:`），不是 `Task To Run:`／`Last Result:`。
      用 utf-8 解 → 中文變成替代字元 → 正則抓不到 → 兩條斷言判紅，
      而**紅的是我的讀法，不是排程**。
      （同一支指令在 PowerShell 底下印的是英文欄名 —— ∴ 「我剛剛在別的殼看到英文」
        不構成「程式裡也會拿到英文」，兩邊的 console 編碼與 UI 語言不同。）
      ∴ 兩種編碼都解、兩種欄名都認：欄名是英文或中文都抓得到，
      而 ASCII 部分在兩種解碼下位元組相同，串起來不會互相干擾。
    """
    p = subprocess.run(args, cwd=WORK, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=timeout)
    raw = p.stdout
    return p.returncode, (raw.decode('utf-8', 'replace') + '\n'
                          + raw.decode('cp950', 'replace'))


def field(text, *names):
    """從 `schtasks` 輸出裡取一個欄位值；英／中欄名都認。"""
    for n in names:
        m = re.search(re.escape(n) + r'\s*[:：]\s*(.+)', text)
        if m:
            return m.group(1).strip()
    return ''


def tail(path, n=6):
    try:
        return open(path, encoding='utf-8', errors='replace').read().split('\n')[-n:]
    except OSError as e:
        return ['(讀不到：%s)' % e]


def main():
    print('=' * 92)
    print('A13 補監控驗收：`_poll.log` 完整化 ／ 排程 0x80070002 ／ resume 掛載')
    print('=' * 92)

    # ══ ① `_poll.log` 完整化 ══════════════════════════════════════════
    print('\n── ① `_poll.log` ──')
    before = os.path.getsize(POLL_LOG) if os.path.isfile(POLL_LOG) else 0
    ck('①-0 前提：`_auto\\poll.bat` 存在（不存在的話下面全是空的）',
       os.path.isfile(POLL_BAT), POLL_BAT)
    rc, _ = sh(['cmd', '/c', POLL_BAT])
    after = os.path.getsize(POLL_LOG) if os.path.isfile(POLL_LOG) else 0
    ck('①-1 ★實跑一次 → 日誌**真的多出東西**（不是看 rc）',
       after > before, '%d → %d bytes（rc=%d）' % (before, after, rc))

    # ★用**位元組**切，不用字元切：`before`／`after` 來自 `getsize()`（位元組），
    #   而 `.read()` 回的是**字元**。日誌裡是中文（UTF-8 一字 3 bytes）⇒
    #   `log[before:]` 會從一個完全錯的位置開始切，切出來的「新行」是半截舊行，
    #   四欄格式當然對不上 —— 第一次跑 ①-2／①-3 判紅就是這個原因，
    #   而**紅的是我的切法，不是日誌**。
    raw = open(POLL_LOG, 'rb').read() if after else b''
    log = raw.decode('utf-8', 'replace')
    new_lines = [l for l in raw[before:].decode('utf-8', 'replace').split('\n')
                 if l.strip()]
    ck('①-2 新寫的每一行都符合四欄格式「時間戳 | 判斷 | 工單 | 備註」',
       bool(new_lines) and all(POLL_LINE.match(l) for l in new_lines),
       new_lines[:3])
    ck('①-3 新寫的行裡有**判斷**（有新工單／無新工單／⛔無工單）',
       any(re.search(r'\|\s*(有新工單|無新工單|⛔無工單|launcher)\s*\|', l)
           for l in new_lines), new_lines[:3])
    ck('①-4 ★整份不得出現 git（C-031）', 'git' not in log.lower(),
       [l for l in log.split('\n') if 'git' in l.lower()][:3] or '0 行')

    # ══ ② 排程 0x80070002 ═════════════════════════════════════════════
    print('\n── ② 排程 %s ──' % TASK)
    rc_q, q = sh(['schtasks', '/query', '/tn', TASK, '/fo', 'LIST', '/v'])
    ck('②-0 前提：排程存在', rc_q == 0, 'schtasks rc=%d' % rc_q)
    target = field(q, 'Task To Run', '執行工作')
    ck('②-1 ★動作指向一個**存在的檔**（0x80070002 的直接成因是指到不存在的東西）',
       bool(target) and os.path.isfile(target.strip('"')), target or '(讀不到)')
    ck('②-2 ★動作**不是**裸 `python`（排程不繼承 PATH，裸 python 必 0x80070002）',
       bool(target) and not re.match(r'^\s*python(\.exe)?\s', target, re.I), target)
    # 啟動器裡的 python 絕對路徑要真的在
    py = None
    if os.path.isfile(POLL_BAT):
        b = open(POLL_BAT, encoding='utf-8', errors='replace').read()
        mm = re.search(r'OP_PY=([^"\r\n]+)', b)
        py = mm.group(1).strip() if mm else None
    ck('②-3 啟動器內的 python **絕對路徑**真的存在',
       bool(py) and os.path.isfile(py), py or '(找不到 OP_PY)')

    size0 = os.path.getsize(POLL_LOG)
    rc_r, _ = sh(['schtasks', '/run', '/tn', TASK])
    deadline = time.time() + 120
    while time.time() < deadline and os.path.getsize(POLL_LOG) <= size0:
        time.sleep(3)
    grew = os.path.getsize(POLL_LOG) > size0
    ck('②-4 ★★`schtasks /run` 後日誌**真的多一行** —— '
       '`Last Result: 0` 不算證據（實得被它騙過一次）',
       grew, '%d → %d bytes（/run rc=%d）' % (size0, os.path.getsize(POLL_LOG), rc_r))
    lr = field(q, 'Last Result', '上次結果').split()
    lr = lr[0] if lr else ''
    # ★這條要能因為「讀不到」而紅，不能因為讀不到就當成通過 ——
    #   「查不出上次結果」與「上次結果很好」不是同一件事。
    ck('②-5 上一次結果不是 0x80070002（找不到檔案）',
       bool(lr) and lr.lower() not in ('0x80070002', '2147942402'),
       lr or '(讀不到)')

    # ══ ③ resume 掛載 ════════════════════════════════════════════════
    print('\n── ③ resume 掛載 ──')
    ck('③-0 `_auto\\resume.bat` 存在', os.path.isfile(RESUME_BAT), RESUME_BAT)
    ck('③-1 開機自啟指向 `_auto\\resume.bat`（不是已作廢的 A 線 relay）',
       os.path.isfile(STARTUP) and 'datacenter\\_auto\\resume.bat' in
       open(STARTUP, encoding='utf-8', errors='replace').read(),
       STARTUP)
    rc_t, t = sh(['tasklist', '/FI', 'IMAGENAME eq python.exe', '/NH'])
    rc_w, w = sh(['wmic', 'process', 'where', "name='python.exe'", 'get',
                  'CommandLine'], timeout=300)
    ck('③-2 ★看門狗**現在真的在跑**（進程列表看得到 resume_loop）',
       'resume_loop' in w, [l.strip()[:90] for l in w.split('\n')
                            if 'resume_loop' in l][:1] or '查無')
    age = (time.time() - os.path.getmtime(RESUME_LOG)) if os.path.isfile(RESUME_LOG) else None
    ck('③-3 ★`_resume.log` 是**新的**（看門狗有在寫，不只是進程掛著）',
       age is not None and age < 20 * 60,
       '%s 秒前' % (int(age) if age is not None else '讀不到'))
    ck('③-4 最後一筆 TICK 講得出理由（不是空轉）',
       any('TICK' in l for l in tail(RESUME_LOG, 4)), tail(RESUME_LOG, 2))

    # STATUS 心跳（A0-3 的輸入；它壞了閒置判斷就整條失效）
    hb = None
    try:
        for ln in open(STATUS, encoding='utf-8', errors='replace').read().split('\n'):
            m2 = re.match(r'^心跳:\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\s*([+-]\d{4})', ln)
            if m2:
                hb = datetime.strptime(m2.group(1) + m2.group(2),
                                       '%Y-%m-%d %H:%M:%S%z')
                break
    except OSError:
        pass
    ck('③-5 ★STATUS 心跳讀得出來（A0-3 的閒置判斷全靠它；讀不到＝閒置判斷失效）',
       hb is not None, hb.strftime('%H:%M:%S %z') if hb else '讀不到')

    g = sum(1 for _, ok in R if ok)
    r = len(R) - g
    print('\n' + '=' * 92)
    print('%d 綠 / %d 紅   （共 %d 條）' % (g, r, len(R)))
    for n, ok in R:
        if not ok:
            print('  紅 - %s' % n)
    print('=' * 92)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
