# -*- coding: utf-8 -*-
"""往來 017 真環境驗收(test_doorbell.py 是 2 秒 / 5 秒的縮時版;這支用真預設值與真 claude)。

沙盒一律建在 DC\\9_待刪\\017_門鈴沙盒_<時間>\\(DC / 鎖目錄 / current 檔各自一份,不碰真 DC 的心跳、真鎖、
D:\\smartpn-station\\doorbell_current.json)。

  A 段(假 claude 跑 330 秒,週期 2 分 / 判死 5 分 = 真預設值,不設 DOORBELL_BEAT_SEC / DEAD_SEC)
    H-1 心跳時間在開工狀態下至少再前進 2 次
    H-6 開工 305 秒後(已超過判死 300 秒)--judge 必須「不判死」
  B 段(真 claude.exe,沙盒工單 902:跑 slow.py 150 秒、把輸出抄進回報)
    H-2 slow.py 開始後 taskkill /PID <claude> /F(不加 /T)→ 等心跳判死 → 下一輪心跳帳有「上一輪無聲死亡」、死在 902
    H-3 下一輪真 claude 重做 902、寫出回報
    H-4 不當成做完:孤兒 slow.py(claude 被砍不連帶它)會自己把「完成」寫進輸出檔 → 檔案看起來是做完的;
        下一輪必須再跑一次(輸出檔出現第二個 pid 的開始 + 完成)
    H-5 正常收工後 current 檔不存在
用法:python tools/acc_017_doorbell.py [A|B|AB]   結果 JSON 寫進 DC\\5_產出\\017_往來\\
"""
import datetime
import json
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_doorbell as T            # noqa: E402

DC_REAL = r'D:\smartpn-datacenter\DC'
DOORBELL = os.path.join(HERE, 'doorbell.py')
STAMP = datetime.datetime.now().strftime('%Y%m%dT%H%M%S')
OUT_DIR = os.path.join(DC_REAL, '5_產出', '017_往來')


def ts():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def say(*a):
    print(ts(), *a, flush=True)


def sandbox(tag):
    root = os.path.join(r'D:\smartpn-station\沙盒', '017_門鈴沙盒_%s_%s' % (STAMP, tag))
    dc = os.path.join(root, 'DC')
    os.makedirs(os.path.join(dc, T.CH))
    os.makedirs(os.path.join(dc, '3_過程'))
    open(os.path.join(dc, '00_任務順序.md'), 'w', encoding='utf-8').write(T.Q_JIM)
    e = dict(os.environ, DOORBELL_DC=dc, DOORBELL_LOCKDIR=os.path.join(root, 'lock'),
             DOORBELL_CURRENT=os.path.join(root, 'station', 'doorbell_current.json'), DOORBELL_DISPATCH='claude')
    for k in ('DOORBELL_CHILD', 'DOORBELL_NOW', 'DOORBELL_BEAT_SEC', 'DOORBELL_DEAD_SEC', 'DOORBELL_CLAUDE'):
        e.pop(k, None)
    return root, dc, e


def judge(e):
    return subprocess.run([sys.executable, DOORBELL, '--judge'], env=e, capture_output=True,
                          encoding='utf-8', errors='replace').stdout.strip()


# ---------- A 段 ----------

def part_a():
    root, dc, e = sandbox('A')
    ctl = os.path.join(root, 'ctl')
    os.makedirs(ctl)
    open(os.path.join(ctl, 'fake_claude.py'), 'w', encoding='utf-8').write(T.FAKE)
    open(os.path.join(ctl, 'secs.txt'), 'w').write('330')
    open(os.path.join(dc, T.CH, '901_中樞_測試.md'), 'w', encoding='utf-8').write('x\n')
    e.update(DOORBELL_CLAUDE=os.path.join(ctl, 'fake_claude.py'), FAKE_CTL=ctl, FAKE_DOORBELL=DOORBELL)
    t0 = time.time()
    r = subprocess.Popen([sys.executable, DOORBELL], env=e)
    T.wait_for(lambda: os.path.exists(os.path.join(ctl, 'started_0')), 60)
    t_fake = T.heart_kv(dc).get('時間', '')
    seen, j = [], None
    while r.poll() is None:
        h = T.heart_kv(dc)
        if h.get('狀態') == '開工' and h.get('時間', '') > t_fake and h['時間'] not in seen:
            seen.append(h['時間'])
            say('A 週期心跳', h['時間'], h.get('現在在做'))
        if j is None and time.time() - t0 >= 305:
            j = judge(e)
            say('A judge(開工後 %d 秒)' % (time.time() - t0), j)
        time.sleep(3)
    return {'H-1': {'ok': len(seen) >= 2, '假claude_beat': t_fake, '之後前進': seen},
            'H-6': {'ok': bool(j) and j.startswith('不判死|開工'), 'judge': j, '開工後秒數': 305},
            '沙盒': root}


# ---------- B 段 ----------

SLOW = r'''# -*- coding: utf-8 -*-
import datetime, os, sys, time
out, secs = sys.argv[1], float(sys.argv[2])
def w(s):
    open(out, 'a', encoding='utf-8').write('%s %d %s\n' % (s, os.getpid(), datetime.datetime.now().astimezone().isoformat(timespec='seconds')))
w('開始')
time.sleep(secs)
w('完成')
'''

ORDER = '''# 往來 902 · 沙盒 · 慢工作(門鈴判死驗收用)· 2026-10-20

> 本資料夾是 `tools\\acc_017_doorbell.py` 建的沙盒,不是真的資料中心。

## 一 · 第一項 · 跑一段慢工作並記錄

- **模組**:指揮中心
- **規格節次**:`_協定.md` 五 A
- **依據 Jim 哪一句**:2026-10-20 11:03 逐字「我看 code 是停了」

1. 動手前跑 `python tools\\doorbell.py --beat 開工 "902 第一項"`。
2. 用 Bash 跑(timeout 設 600000,前台跑、不得背景):`python "%(slow)s" "%(out)s" 150`
3. 跑完把 `%(out)s` 的全部內容逐字照抄進回報 `902_執行端_回報_20261020.md`(寫在本工單同一個資料夾)。

## 不得

- 不得動本沙盒資料夾以外的任何檔案;不得 commit;不得碰 129 / GitHub / 網路。
'''

PROTO = '''# 沙盒協定(acc_017)

只執行本資料夾的 `NNN_中樞_*.md`;一則跑完寫 `NNN_執行端_回報_YYYYMMDD.md`。本沙盒只有一則 902。
'''


def redo_pids(out_before, out_after, t2):
    """H-4 判準:第二輪開始(t2)之後有一支 slow.py 開始且完成,而且不是上一輪(孤兒)那一支。
    第二輪 claude 留不留上一輪的舊行都可以(重做前清掉半成品不違反「從頭重做」)。
    第一版要求舊行一定留著 → 10-20 13:44 那次第二輪清掉舊檔再重跑,被判紅 = 假紅,改成這一版。"""
    def parse(t):
        return [ln.split(' ') for ln in t.strip().split('\n') if ln.strip()]
    old = {l[1] for l in parse(out_before)}
    rows = parse(out_after)
    started = {l[1] for l in rows if l[0] == '開始' and l[2] >= t2}
    done = {l[1] for l in rows if l[0] == '完成'}
    return sorted((started & done) - old)


def part_b():
    root, dc, e = sandbox('B')
    slow = os.path.join(root, 'slow.py')
    out = os.path.join(root, 'slow_out.txt')
    open(slow, 'w', encoding='utf-8').write(SLOW)
    ch = os.path.join(dc, T.CH)
    open(os.path.join(ch, '_協定.md'), 'w', encoding='utf-8').write(PROTO)
    open(os.path.join(ch, '902_中樞_沙盒慢工作_20261020.md'), 'w', encoding='utf-8').write(ORDER % {'slow': slow, 'out': out})
    open(os.path.join(dc, '00_中樞必讀.md'), 'w', encoding='utf-8').write('# 沙盒\n\n只做工單裡寫的事。\n')
    cur_p = e['DOORBELL_CURRENT']
    res = {'沙盒': root}

    say('B 第一輪起(真 claude)')
    r1 = subprocess.Popen([sys.executable, DOORBELL], env=e)
    started = T.wait_for(lambda: os.path.exists(out) and '開始' in open(out, encoding='utf-8').read(), 900)
    cur = json.load(open(cur_p, encoding='utf-8')) if os.path.exists(cur_p) else {}
    pid = cur.get('pid')
    name = subprocess.run(['tasklist', '/FI', 'PID eq %s' % pid, '/FO', 'CSV', '/NH'], capture_output=True,
                          encoding='utf-8', errors='replace').stdout.strip()
    say('B slow 開始=%s current=%s 行程=%s' % (started, cur, name))
    if not (started and pid and 'claude' in name.lower()):
        r1.kill()
        res['錯誤'] = '前提不成立:slow 沒開始或 current 的 pid 不是 claude(%s / %s)' % (cur, name)
        return res
    k = subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True, encoding='utf-8', errors='replace')
    say('B taskkill /PID %s /F → rc=%d %s' % (pid, k.returncode, (k.stdout + k.stderr).strip()))
    rc1 = r1.wait(timeout=120)
    lg_after_kill = T.hlog(dc)
    res['被砍那一輪'] = {'doorbell_exit': rc1, '收工行': lg_after_kill.count('| 收工 |'), 'current還在': os.path.exists(cur_p),
                     'taskkill_rc': k.returncode}
    t_kill = time.time()
    j = ''
    while time.time() - t_kill < 900:
        j = judge(e)
        if j.startswith('疑似死亡'):
            break
        time.sleep(15)
    say('B 判死:%s(砍後 %d 秒)' % (j, time.time() - t_kill))
    out_before = open(out, encoding='utf-8').read()
    lg0 = len(T.hlog(dc))
    say('B 第二輪起(真 claude)')
    t2 = ts()
    r2 = subprocess.run([sys.executable, DOORBELL], env=e, timeout=3600)
    new = T.hlog(dc)[lg0:]
    dl = [ln for ln in new.split('\n') if '| 上一輪無聲死亡 |' in ln]
    out_after = open(out, encoding='utf-8').read()
    rep = [n for n in os.listdir(ch) if n.startswith('902_執行端_回報_')]
    redo = redo_pids(out_before, out_after, t2)
    res['H-2'] = {'ok': len(dl) == 1 and '902' in dl[0] and res['被砍那一輪']['收工行'] == 0, '判死': j, '死亡行': dl}
    res['H-3'] = {'ok': bool(rep) and r2.returncode == 0, '回報': rep, '第二輪_exit': r2.returncode}
    res['H-4'] = {'ok': bool(redo) and out_before.startswith('開始 ') and '\n完成 ' in out_before,
                  '第二輪開始前輸出檔(孤兒已寫完成=看起來做完了)': out_before, '第二輪後輸出檔': out_after, '重做的pid': redo}
    res['H-5'] = {'ok': not os.path.exists(cur_p) and T.heart_kv(dc).get('狀態') == '收工',
                  'current還在': os.path.exists(cur_p), '心跳': T.heart_kv(dc)}
    return res


if __name__ == '__main__':
    which = (sys.argv[1] if len(sys.argv) > 1 else 'AB').upper()
    os.makedirs(OUT_DIR, exist_ok=True)
    allres = {}
    if 'A' in which:
        allres['A'] = part_a()
        say('A', json.dumps(allres['A'], ensure_ascii=False))
    if 'B' in which:
        allres['B'] = part_b()
        say('B', json.dumps(allres['B'], ensure_ascii=False))
    f = os.path.join(OUT_DIR, '017_真環境驗收_%s_%s.json' % (which, STAMP))
    json.dump(allres, open(f, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    say('寫出', f)
