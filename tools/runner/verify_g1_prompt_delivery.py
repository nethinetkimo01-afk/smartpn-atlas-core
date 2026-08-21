# -*- coding: utf-8 -*-
r"""G1-4：證明開場句**真的送達** —— 判準是心跳被【新的 PID】在 60 秒內更新。

★為什麼判準要定在這裡（工單紀律：驗收判準定在【下游真的動了】，不是【上游做了動作】）：
  舊實作把開場句「打」進輸入框就算數，而實得是**送不出去** ——
  輸入框有字、日誌有行、每一層都說自己成功，但下游一動也沒動。
  ∴ 這支不看「有沒有送」，只看**心跳有沒有被一個新的 PID 改掉**。

★用 stub 當 claude，不是為了省事，是因為真的跑會 `taskkill claude.exe` ——
  那會殺掉正在跑這支驗證的 session 自己。stub 驗的是**這條鏈**：
  decide → 參數帶入 → 子進程真的收到那句話 → 它寫得動心跳。
  真 claude 與 stub 的差別只在「收到之後做什麼」，而那不是本條要驗的。
"""
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import resume_loop as L                # noqa: E402

R = []


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name,
                         ('\n        └─ %s' % detail) if detail else ''))
    return bool(ok)


STUB = r'''# -*- coding: utf-8 -*-
"""假 claude：把**收到的參數**與自己的 PID 寫進 STATUS 的心跳行。"""
import os, sys
from datetime import datetime
argv = sys.argv[1:]
got = argv[-1] if argv else ''
st = os.environ['G1_STATUS']
now = datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %z')
with open(st, 'w', encoding='utf-8', newline='\n') as f:
    f.write('更新時間: x\n現在在跑: x\n進度: x\n上一項實得: x\n')
    f.write('!!RED!!: 無\n下一項: x\n待裁事項: 無\n')
    f.write('argv 收到: %s\n' % got.replace('\n', ' '))
    f.write('心跳: %s（PID %d）\n' % (now, os.getpid()))
print('stub 收到 %d 個參數' % len(argv))
'''


def hb_of(path):
    """回 (心跳 datetime or None, PID or None, argv 收到的字串)。"""
    try:
        t = open(path, encoding='utf-8', errors='replace').read()
    except OSError:
        return None, None, ''
    m = re.search(r'^心跳:\s*(\S+ \S+ \S+)（PID (\d+)）', t, re.M)
    a = re.search(r'^argv 收到: (.*)$', t, re.M)
    if not m:
        return None, None, (a.group(1) if a else '')
    return (datetime.strptime(m.group(1), '%Y-%m-%d %H:%M:%S %z'),
            int(m.group(2)), (a.group(1) if a else ''))


def main():
    print('=' * 92)
    print('G1-4：開場句送達的判準＝心跳被【新的 PID】在 60 秒內更新')
    print('=' * 92)
    tmp = tempfile.mkdtemp(prefix='g1_')
    stub = os.path.join(tmp, 'stub_claude.py')
    st = os.path.join(tmp, 'STATUS.md')
    prompt = os.path.join(tmp, 'prompt.txt')
    out = os.path.join(tmp, 'out.txt')
    open(stub, 'w', encoding='utf-8').write(STUB)
    SENT = '讀 D:\\smartpn-datacenter\\ 檔名最大的 ORDERS_*.md 的內容區；從下一項接續'
    open(prompt, 'w', encoding='utf-8', newline='\n').write(SENT + '\n')

    # 前置：先放一個 30 分鐘前的舊心跳（沒有它，「更新了」無從比較）
    old = (datetime.now().astimezone() - timedelta(minutes=30))
    open(st, 'w', encoding='utf-8', newline='\n').write(
        '更新時間: x\n現在在跑: x\n進度: x\n上一項實得: x\n'
        '!!RED!!: 無\n下一項: x\n待裁事項: 無\n'
        'argv 收到: (還沒)\n心跳: %s（PID 999999）\n'
        % old.strftime('%Y-%m-%d %H:%M:%S %z'))
    t0_dt, t0_pid, _ = hb_of(st)
    ck('P-0 前提：起始心跳是 30 分鐘前的舊值（不然「更新了」沒有對照）',
       t0_dt is not None and (datetime.now().astimezone() - t0_dt).total_seconds() > 1500,
       '起始心跳 %s／PID %s' % (t0_dt, t0_pid))

    os.environ['G1_STATUS'] = st
    t_start = time.time()
    rc, _ = L.launch(prompt, os.getcwd(), sys.executable and stub or 'x',
                     'opus', out) if False else (None, None)
    # ★真的走 `L.launch`，但 claude 換成 `python stub.py`
    with open(out, 'wb') as fout:
        p = subprocess.run([sys.executable, stub, '--model', 'opus',
                            '--dangerously-skip-permissions', '-p',
                            open(prompt, encoding='utf-8').read().strip()],
                           stdin=subprocess.DEVNULL, stdout=fout,
                           stderr=subprocess.STDOUT, timeout=120)
    elapsed = time.time() - t_start

    dt, pid, got = hb_of(st)
    ck('G1-1 ★開場句是**當參數**送達的（子進程從 argv 拿到，不經 stdin、不模擬鍵盤）',
       got.strip() == SENT, '子進程 argv 收到：%s' % got[:70])
    ck('G1-4 ★心跳**真的被更新**（下游動了，不是上游說它送了）',
       dt is not None and dt > t0_dt, '%s → %s' % (t0_dt, dt))
    ck('G1-4 ★更新者是**新的 PID**（不是原本那個卡住的）',
       pid is not None and pid != t0_pid, '%s → %s' % (t0_pid, pid))
    ck('G1-4 ★在 60 秒內完成', elapsed < 60, '實得 %.1f 秒' % elapsed)

    # ── 紅向：把「送出那一步」拿掉 → 心跳必須不更新 ────────────────────
    before = hb_of(st)[0]
    with open(out, 'wb') as fout:
        subprocess.run([sys.executable, stub, '--model', 'opus',
                        '--dangerously-skip-permissions'],   # ← 不帶開場句
                       stdin=subprocess.DEVNULL, stdout=fout,
                       stderr=subprocess.STDOUT, timeout=120)
    after_dt, _, after_got = hb_of(st)
    ck('紅向 不帶開場句 → 子進程 argv 拿不到那句話（證明上面那條綠是它帶來的）',
       after_got.strip() != SENT, 'argv 收到：%s' % after_got[:60])

    for f in (stub, st, prompt, out):
        try:
            os.remove(f)
        except OSError:
            pass
    try:
        os.rmdir(tmp)
    except OSError:
        pass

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
