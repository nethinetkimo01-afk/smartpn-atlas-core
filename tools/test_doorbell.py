# -*- coding: utf-8 -*-
"""tools\\doorbell.py 驗收(往來 012 第一項 D;子程序呼叫,暫存 DC / 鎖目錄,DOORBELL_DISPATCH=none 不真派 claude)。
  S1 掃描:有 NNN_中樞_ 沒有 NNN_執行端_回報_ 的編號,小到大;已回報的、作廢_ 開頭的不算
  S2 有未回報 → 心跳先「開工」(現在在做寫出編號)再「收工」,心跳帳兩行
  S3 不疊跑:另一個行程持鎖(--hold)時跑一輪 → 00_心跳.md 一個 byte 都不變、心跳帳記「疊跑」
  S4 放鎖:持鎖行程被停掉後再跑一輪 → 心跳前進(OS 放鎖,沒有殘留死鎖)
  S5 佇列空:沒有未回報、「在等誰」沒有執行端 → 心跳寫「佇列空」(不是沒心跳)
  S6 佇列有事:「在等誰」有執行端 → 收工,現在在做寫出那條線
  S7 佇列讀不懂:沒有「現在的位置」表 → 上一輪結果寫不過,不得當成佇列空
  R1 紅向:鎖拿掉(永遠拿得到)→ S3 必須翻紅;過紅向框架
往來 023 第二項(取代 _協定.md 五 A 第 3 條):Q1~Q5 見 run_q();紅向 RQ-1~RQ-5 各翻 Q1~Q5
往來 027 第一項(再取代):D1 不等任何人 ⇒ 派;D2 Jim / 中樞 ⇒ 跳過;D3 封閉清單以外 ⇒ 擋下回報;紅向 RD-1~RD-3 各翻 D1~D3
往來 028 第一項:D4 暫停 ⇒ 跳過;紅向 RD-4(跳過清單換回 027 版)/ RD-4b(封閉清單換回 027 版)各翻 D4;RD-5 在真表複本上做(tools/check_028_queue.py)
往來 017(假 claude = 本檔產生的 .py,經 DOORBELL_CLAUDE 派;週期 2 秒、判死 5 秒,真預設值另由 acc_017 實跑):
  H-1 週期心跳會動:派工期間(假 claude 只在開頭 --beat 一次)00_心跳.md 時間至少再前進 2 次,狀態維持開工
  H-2 判得出死亡:taskkill /PID <假 claude> /F(不加 /T)→ 下一輪心跳帳有「上一輪無聲死亡」且寫出死在哪一項,
      current 內容(pid、可用記憶體)一起寫進那一行;被砍那一輪沒有收工行
  H-3 真的接手:同一輪重派 901,寫出回報、收工
  H-4 不當成做完:重派的指示寫明死在「901 第一項」、從頭重做
  H-5 current 檔會清:正常收工後 current 不存在(先斷言派工期間它真的在、pid 是假 claude)
  H-6 活著不誤判:工作已跑超過判死秒數、週期心跳在動 → --judge 不判死;下一輪疊跑、心跳帳沒有死亡行
  RH-1 週期心跳拿掉 → H-1 翻紅;RH-2 判準改「開工就算活著」→ H-2 翻紅;RH-3 不重做被砍那則 → H-3 翻紅
用法:python tools/test_doorbell.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redframe as RF            # noqa: E402

DOORBELL = os.path.join(HERE, 'doorbell.py')
CH = os.path.join('2_指令', '00_中樞與執行端往來')
Q_JIM = '## 現在的位置\n\n| 線 | 到哪 | 在等誰 |\n|---|---|---|\n| **C 129** | x | **Jim** |\n| B | y | 中樞 |\n\n## 下一節\n'
Q_EXE = '## 現在的位置\n\n| 線 | 到哪 | 在等誰 |\n|---|---|---|\n| **C 129** | x | **Jim** |\n| **B 新版 IE** | y | 執行端 |\n'


def mk(tmp, files, queue):
    dc = os.path.join(tmp, 'DC')
    os.makedirs(os.path.join(dc, CH))
    os.makedirs(os.path.join(dc, '3_過程'))
    for n in files:
        open(os.path.join(dc, CH, n), 'w', encoding='utf-8').write('x\n')
    open(os.path.join(dc, '00_任務順序.md'), 'w', encoding='utf-8').write(queue)
    return dc


def env(tmp, dc, t):
    return dict(os.environ, DOORBELL_DC=dc, DOORBELL_LOCKDIR=os.path.join(tmp, 'lock'),
                DOORBELL_DISPATCH='none', DOORBELL_NOW=t,
                DOORBELL_CURRENT=os.path.join(tmp, 'station', 'doorbell_current.json'),
                DOORBELL_PREFLIGHT=os.path.join(HERE, 'preflight.py'))


FAKE = r'''# -*- coding: utf-8 -*-
import os, subprocess, sys, time
ctl = os.environ['FAKE_CTL']
prompt = sys.argv[sys.argv.index('-p') + 1]
n = len([f for f in os.listdir(ctl) if f.startswith('prompt_')])
open(os.path.join(ctl, 'prompt_%d.txt' % n), 'w', encoding='utf-8').write(prompt)
secs = float(open(os.path.join(ctl, 'secs.txt')).read())
subprocess.run([sys.executable, os.environ['FAKE_DOORBELL'], '--beat', '開工', '901 第一項'], env=os.environ)
open(os.path.join(ctl, 'started_%d' % n), 'w').write(str(os.getpid()))
time.sleep(secs)
ch = os.path.join(os.environ['DOORBELL_DC'], '2_指令', '00_中樞與執行端往來')
open(os.path.join(ch, '901_執行端_回報_x.md'), 'w', encoding='utf-8').write('ok\n')
'''


def henv(tmp, dc, ctl, script):
    e = env(tmp, dc, '')
    e.pop('DOORBELL_NOW')
    e.pop('DOORBELL_CHILD', None)                 # 本測試可能由門鈴派出的 claude 跑;別讓子測試誤以為自己是派出去的
    e.update(DOORBELL_DISPATCH='claude', DOORBELL_CLAUDE=os.path.join(ctl, 'fake_claude.py'),
             DOORBELL_BEAT_SEC='2', DOORBELL_DEAD_SEC='5', FAKE_CTL=ctl, FAKE_DOORBELL=script)
    return e


def wait_for(cond, secs):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.2)
    return False


def heart_kv(dc):
    out = {}
    for ln in heart(dc).decode('utf-8', errors='replace').split('\n'):
        k, sep, v = ln.partition(':')
        if sep:
            out[k] = v
    return out


def run_h(script):
    import json
    res = []
    tmp = tempfile.mkdtemp(prefix='db_h_')
    try:
        dc = mk(tmp, ['901_中樞_測試.md'], Q_JIM)
        ctl = os.path.join(tmp, 'ctl')
        os.makedirs(ctl)
        open(os.path.join(ctl, 'fake_claude.py'), 'w', encoding='utf-8').write(FAKE)
        cur_p = os.path.join(tmp, 'station', 'doorbell_current.json')
        e = henv(tmp, dc, ctl, script)
        cmd = [sys.executable, script]

        # H-1:假 claude 跑 7 秒,只在開頭 beat 一次
        open(os.path.join(ctl, 'secs.txt'), 'w').write('7')
        r = subprocess.Popen(cmd, env=e)
        wait_for(lambda: os.path.exists(os.path.join(ctl, 'started_0')), 20)
        t_fake = heart_kv(dc).get('時間', '')
        seen, cur_seen = [], None
        while r.poll() is None:
            h = heart_kv(dc)
            if h.get('狀態') == '開工' and h.get('時間', '') > t_fake and h['時間'] not in seen:
                seen.append(h['時間'])
            # 派工起點先寫「開場」項,假 claude --beat 之後才是 901 第一項 —— 讀到後者為止(027 實得:只讀第一次會競態假紅)
            if (cur_seen is None or cur_seen.get('item') != '901 第一項') and os.path.exists(cur_p):
                try:
                    cur_seen = json.load(open(cur_p, encoding='utf-8'))
                except ValueError:
                    pass
            time.sleep(0.2)
        h_end = heart_kv(dc)
        res.append(('H-1', len(seen) >= 2, '假 claude beat 於 %s 之後,開工狀態下時間再前進 %d 次:%s' % (t_fake, len(seen), seen)))
        # H-5:先斷言 current 在派工期間真的存在、pid 是假 claude,才談收工後消失
        fake_pid = open(os.path.join(ctl, 'started_0')).read().strip()
        ok5 = (cur_seen is not None and str(cur_seen.get('pid')) == fake_pid and cur_seen.get('item') == '901 第一項'
               and h_end.get('狀態') == '收工' and not os.path.exists(cur_p))
        res.append(('H-5', ok5, '派工中 current=%s;收工後存在=%s;心跳狀態=%s' % (
            cur_seen and {k: cur_seen.get(k) for k in ('pid', 'item')}, os.path.exists(cur_p), h_end.get('狀態'))))

        # H-6:跑 9 秒(> 判死 5 秒);第 7 秒時 --judge 與下一輪
        os.remove(os.path.join(dc, CH, '901_執行端_回報_x.md'))
        open(os.path.join(ctl, 'secs.txt'), 'w').write('9')
        lg0 = len(hlog(dc))
        r = subprocess.Popen(cmd, env=e)
        wait_for(lambda: os.path.exists(os.path.join(ctl, 'started_1')), 20)
        time.sleep(6.5)
        j = go(script, e, '--judge').stdout.strip()
        go(script, e)
        r.wait(timeout=60)
        new = hlog(dc)[lg0:]
        ok6 = j.startswith('不判死|開工') and '| 疊跑 |' in new and '無聲死亡' not in new
        res.append(('H-6', ok6, 'judge=%s;疊跑行=%s;死亡行=%s' % (j, '| 疊跑 |' in new, '無聲死亡' in new)))

        # H-2:跑 60 秒,假 claude beat 後 taskkill /PID /F(不加 /T)
        os.remove(os.path.join(dc, CH, '901_執行端_回報_x.md'))
        open(os.path.join(ctl, 'secs.txt'), 'w').write('60')
        lg0 = len(hlog(dc))
        r = subprocess.Popen(cmd, env=e)
        wait_for(lambda: os.path.exists(os.path.join(ctl, 'started_2')), 20)
        wait_for(lambda: os.path.exists(cur_p) and '901 第一項' in open(cur_p, encoding='utf-8').read(), 10)
        time.sleep(2.5)                                   # 至少一次週期心跳,讓 current 記到記憶體
        pid = open(os.path.join(ctl, 'started_2')).read().strip()
        k = subprocess.run(['taskkill', '/PID', pid, '/F'], capture_output=True, encoding='utf-8', errors='replace')
        rc = r.wait(timeout=60)
        killed_round = hlog(dc)[lg0:]
        time.sleep(6)                                     # > 判死 5 秒
        open(os.path.join(ctl, 'secs.txt'), 'w').write('1')
        lg1 = len(hlog(dc))
        go(script, e)
        new = hlog(dc)[lg1:]
        dl = [ln for ln in new.split('\n') if '| 上一輪無聲死亡 |' in ln]   # 狀態欄;開工行的上一輪結果欄也會提到,不算
        ok2 = (k.returncode == 0 and '| 收工 |' not in killed_round and len(dl) == 1
               and '死在:901 第一項' in dl[0] and ('pid %s' % pid) in dl[0] and 'MB' in dl[0]
               and '發現 claude 結束當下' in dl[0])
        res.append(('H-2', ok2, 'taskkill rc=%d;被砍那一輪 exit=%d、收工行=%s;死亡行=%s' % (
            k.returncode, rc, '| 收工 |' in killed_round, dl)))
        # H-3:同一輪重派並寫出回報
        rep = os.path.exists(os.path.join(dc, CH, '901_執行端_回報_x.md'))
        res.append(('H-3', rep and os.path.exists(os.path.join(ctl, 'started_3')) and heart_kv(dc).get('狀態') == '收工',
                    '重派=%s;回報=%s;心跳=%s' % (os.path.exists(os.path.join(ctl, 'started_3')), rep, heart_kv(dc).get('狀態'))))
        # H-4:重派的指示要求從頭重做被砍那一項
        try:
            pr = open(os.path.join(ctl, 'prompt_3.txt'), encoding='utf-8').read()
        except OSError:
            pr = ''
        ok4 = '901' in pr and '死在「901 第一項」' in pr and '從頭重做' in pr
        res.append(('H-4', ok4, '重派指示含死在「901 第一項」=%s、從頭重做=%s' % ('死在「901 第一項」' in pr, '從頭重做' in pr)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return res


def go(script, e, *args):
    return subprocess.run([sys.executable, script] + list(args), env=e, capture_output=True,
                          encoding='utf-8', errors='replace', timeout=60)


def heart(dc):
    try:
        return open(os.path.join(dc, '00_心跳.md'), 'rb').read()
    except OSError:
        return b''


def hlog(dc):
    try:
        return open(os.path.join(dc, '3_過程', '心跳帳.md'), encoding='utf-8').read()
    except OSError:
        return ''


def qtab(*rows):
    return ('## 現在的位置\n\n| 線 | 到哪 | 還剩幾步 | 下一件事 | 在等誰 |\n|---|---|---|---|---|\n'
            + ''.join('| **%s** | x | %s | y | %s |\n' % r for r in rows) + '\n## 下一節\n')


def run_q(script, tmp):
    """往來 023 第二項:Q1 有剩餘的執行端線 ⇒ 不得寫佇列空、去做那條線;Q2 剩 0 的不算;
    Q3 由上而下取第一條還有剩的;Q4 剩餘讀不出數字不當成 0;Q5 連續兩輪佇列空 ⇒ 第三輪記「已複查」。"""
    res = []

    def one(name, queue, t='2026-10-20T11:00:00+08:00'):
        dc = mk(os.path.join(tmp, name), ['001_中樞_a.md', '001_執行端_回報_x.md'], queue)
        go(script, env(os.path.join(tmp, name), dc, t))
        return dc, heart(dc).decode('utf-8'), hlog(dc)

    dc, h, lg = one('q1', qtab(('C 129', '2', 'Jim'), ('補 · M1 驗收缺', '115 條', '**執行端**')))
    res.append(('Q1', '佇列空' not in h and '狀態:收工' in h and '| 開工 | 佇列:補 · M1 驗收缺' in lg,
                h.replace('\n', ' / ')))
    dc, h, lg = one('q2', qtab(('補 · M1 驗收缺', '0 條', '**執行端**'), ('C 129', '2', 'Jim')))
    res.append(('Q2', '狀態:佇列空' in h and '佇列:' not in lg, h.replace('\n', ' / ')))
    dc, h, lg = one('q3', qtab(('補 · M1 驗收缺', '0 條', '執行端'), ('補 · M2 驗收缺', '25 條', '執行端'),
                               ('補 · M1 紅向缺', '545 條', '執行端')))
    res.append(('Q3', '| 開工 | 佇列:補 · M2 驗收缺(執行端可做;其餘可做:補 · M1 紅向缺)' in lg,
                [ln for ln in lg.split('\n') if '佇列:' in ln][:1]))
    dc, h, lg = one('q4', qtab(('補 · M1 驗收缺', '—', '執行端')))
    res.append(('Q4', '佇列空' not in h and '佇列:補 · M1 驗收缺' in lg, h.replace('\n', ' / ')))
    q = qtab(('C 129', '2', 'Jim'))
    dc = mk(os.path.join(tmp, 'q5'), ['001_中樞_a.md', '001_執行端_回報_x.md'], q)
    marks = []
    for i, t in enumerate(('11:00', '11:30', '12:00')):
        go(script, env(os.path.join(tmp, 'q5'), dc, '2026-10-20T%s:00+08:00' % t))
        marks.append(hlog(dc).count('| 已複查 |'))
    h = heart(dc).decode('utf-8')
    res.append(('Q5', marks == [0, 0, 1] and '狀態:佇列空' in h, '各輪後「已複查」行數 %s' % marks))
    # 往來 027 第一項:D1 不等任何人 ⇒ 派出去;D2 Jim / 中樞 ⇒ 跳過;D3 封閉清單以外 ⇒ 擋下回報、不派、不寫佇列空
    dc, h, lg = one('d1', qtab(('B 新版 IE', '**4**', '不等任何人(C9 已裁)'), ('A 編制表', '4', '中樞'),
                               ('補 · M1 驗收缺', '0', '執行端')))
    res.append(('D1', '佇列空' not in h and '狀態:收工' in h and '| 開工 | 佇列:B 新版 IE(執行端可做;其餘可做:無)' in lg,
                [ln for ln in lg.split('\n') if '| 開工 |' in ln or '佇列空' in ln][:1] or h.replace('\n', ' / ')))
    dc, h, lg = one('d2', qtab(('C 129', '4', 'Jim'), ('治理', '147 條', 'Jim、中樞'), ('A 編制表', '4', '**中樞**(等裁)')))
    res.append(('D2', '狀態:佇列空' in h and '佇列:' not in lg, h.replace('\n', ' / ')))
    dc, h, lg = one('d3', qtab(('B 新版 IE', '4', '待定'), ('補 · M1 驗收缺', '3', '執行端')))
    res.append(('D3', '佇列空' not in h and '佇列:' not in lg and '上一輪結果:不過' in h and 'B 新版 IE〈待定〉' in h
                and '| 擋下 |' in lg, h.replace('\n', ' / ')))
    # 往來 028 第一項:D4 暫停 ⇒ 跳過(不論剩幾步),同表別條也沒得做 ⇒ 佇列空
    dc, h, lg = one('d4', qtab(('C 129', '2', '暫停(Jim 裁定一次做好一次更新)'), ('補 · M1 驗收缺', '0', '執行端')))
    res.append(('D4', '狀態:佇列空' in h and '佇列:' not in lg and '| 擋下 |' not in lg, h.replace('\n', ' / ')))
    return res


def run(script):
    res = []
    tmp = tempfile.mkdtemp(prefix='db_t_')
    try:
        # S1 / S2
        dc = mk(tmp, ['008_中樞_a.md', '008_執行端_回報_x.md', '010_中樞_c.md', '009_中樞_b.md',
                      '作廢_011_中樞_d.md', '_協定.md'], Q_JIM)
        e = env(tmp, dc, '2026-10-20T08:00:00+08:00')
        out = go(script, e, '--scan').stdout.strip()
        res.append(('S1', out == "['009', '010']", out))
        go(script, e)
        h = heart(dc).decode('utf-8')
        lg = hlog(dc)
        ok2 = ('狀態:收工' in h and '時間:2026-10-20T08:00:00+08:00' in h
               and '| 開工 | 往來 009、010' in lg and lg.count('| 收工 |') == 1)
        res.append(('S2', ok2, h.replace('\n', ' / ')))
        # S3 不疊跑
        holder = subprocess.Popen([sys.executable, script, '--hold', '測試持鎖'], env=e,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        line = holder.stdout.readline().decode('utf-8', errors='replace')
        before = heart(dc)
        go(script, env(tmp, dc, '2026-10-20T08:30:00+08:00'))
        after = heart(dc)
        lg = hlog(dc)
        res.append(('S3', ('持鎖' in line and before == after and '| 疊跑 | 持鎖者:測試持鎖' in lg and '唯讀掃到未回報:009、010' in lg),
                    '持鎖行:%s;心跳%s' % (line.strip(), '未動' if before == after else '被覆寫')))
        # S4 放鎖
        holder.kill()
        holder.wait(timeout=30)
        holder.stdout.close()
        go(script, env(tmp, dc, '2026-10-20T09:00:00+08:00'))
        h = heart(dc).decode('utf-8')
        res.append(('S4', '時間:2026-10-20T09:00:00+08:00' in h, h.split('\n')[0]))
        # S5 佇列空
        for n in ('009_執行端_回報_x.md', '010_執行端_回報_x.md'):
            open(os.path.join(dc, CH, n), 'w', encoding='utf-8').write('x\n')
        go(script, env(tmp, dc, '2026-10-20T09:30:00+08:00'))
        h = heart(dc).decode('utf-8')
        res.append(('S5', '狀態:佇列空' in h and '時間:2026-10-20T09:30:00+08:00' in h, h.replace('\n', ' / ')))
        # S8(往來 035 第四項第 1 點):佇列空的輪只跑 preflight 第 3、5、12 項,心跳帳記「佇列空 · 簡化自檢」與三項結果
        lg = hlog(dc)
        s8 = [ln for ln in lg.split('\n') if '佇列空 · 簡化自檢' in ln]
        res.append(('S8', len(s8) == 1 and 'preflight 簡化 3、5、12:' in s8[0] and '第 3 項' in s8[0] and '第 12 項' in s8[0]
                    and '其餘十六項跳過' in s8[0] and '第 4 項' not in s8[0], s8 or lg[-300:]))
        # S6 佇列有事
        open(os.path.join(dc, '00_任務順序.md'), 'w', encoding='utf-8').write(Q_EXE)
        go(script, env(tmp, dc, '2026-10-20T10:00:00+08:00'))
        h = heart(dc).decode('utf-8')
        lg = hlog(dc)
        # 往來 035 第二項第 2 點(2026-10-24):同一個暫存 DC 前面幾輪進度沒動 ⇒ 第 3 輪起收場狀態照規則寫「需要 Jim 介入:<線>」,也算收場
        res.append(('S6', ('狀態:收工' in h or '狀態:需要 Jim 介入:B 新版 IE' in h) and '| 開工 | 佇列:B 新版 IE' in lg,
                    h.replace('\n', ' / ')))
        # S7 佇列讀不懂
        open(os.path.join(dc, '00_任務順序.md'), 'w', encoding='utf-8').write('# 沒有表\n')
        go(script, env(tmp, dc, '2026-10-20T10:30:00+08:00'))
        h = heart(dc).decode('utf-8')
        res.append(('S7', '上一輪結果:不過' in h and '佇列空' not in h, h.replace('\n', ' / ')))
        res += run_q(script, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return res


REDS = [
    # (名稱, 被測, 哪一組, 原句, 改成)
    ('輪鎖拿掉(永遠拿得到)', 'S3', run,
     'msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)', 'pass'),
    ('RH-1 週期心跳拿掉(只剩開工 / 收工)', 'H-1', run_h,
     'periodic_beat()                       # 017 第一項:claude 還活著才寫', 'pass'),
    ('RH-2 判準改成「只要狀態是開工就算活著」', 'H-2', run_h,
     "    if h.get('狀態') != '開工':\n        return False, None",
     "    if h.get('狀態') == '開工':\n        return False, None"),
    ('RH-3 看到未回報編號但不重做被砍那一則', 'H-3', run_h,
     '    nums = unreplied()\n    streak',
     "    nums = [n for n in unreplied() if not (dead and n in dead['doing'])]\n    streak"),
    # 往來 023 第二項
    ('RQ-1 門鈴看不到「在等誰 = 執行端」的線(023 紅向:留一條執行端線卻寫佇列空)', 'Q1', run,
     'if w not in WHO_SKIP:', 'if False:'),
    ('RQ-2 「還剩幾步」= 0 的線照算', 'Q2', run,
     'remaining(cells[j]) == 0:', 'remaining(cells[j]) == -1:'),
    ('RQ-3 不由上而下取第一條(改取最後一條)', 'Q3', run,
     "doing = '佇列:%s(執行端可做;其餘可做:%s)' % (q[0], '、'.join(q[1:]) or '無')",
     "doing = '佇列:%s(執行端可做;其餘可做:%s)' % (q[-1], '、'.join(q[:-1]) or '無')"),
    ('RQ-4 讀不出數字當成 0', 'Q4', run,
     'return int(m.group(0).replace(\',\', \'\')) if m else None', 'return int(m.group(0).replace(\',\', \'\')) if m else 0'),
    ('RQ-5 連續兩輪佇列空不複查', 'Q5', run,
     'if not nums and streak >= 2:', 'if False:'),
    # 往來 027 第一項
    ('RD-1 換回舊判法(只認「在等誰」含 執行端)⇒ 不等任何人的線判佇列空', 'D1', run,
     'if w not in WHO_SKIP:', "if '執行端' in cells[k]:"),
    ('RD-2 排除法拿掉(Jim / 中樞 也派)', 'D2', run,
     'if w not in WHO_SKIP:', 'if True:'),
    ('RD-3 封閉清單以外的字面不擋、猜成可做', 'D3', run,
     "        if w is None:\n            bad.append", "        if False:\n            bad.append"),
    # 往來 028 第一項
    ('RD-4 跳過清單換回 027 版(只跳 Jim / 中樞)⇒ 暫停線被派出去', 'D4', run,
     "WHO_SKIP = ('Jim', '中樞', '暫停')", "WHO_SKIP = ('Jim', '中樞')"),
    ('RD-4b 封閉清單換回 027 版(沒有暫停)⇒ 暫停線不是佇列空(被擋下)', 'D4', run,
     "WHO = ('Jim', '中樞', '執行端', '不等任何人', '暫停')", "WHO = ('Jim', '中樞', '執行端', '不等任何人')"),
    # 往來 035 第四項第 1 點
    ('RS-8 佇列空的輪不跑簡化自檢(拿掉那一行)', 'S8', run,
     "            log_line('| %s | 佇列空 · 簡化自檢 | %s | 其餘十六項跳過 |' % (now(), simple_selfcheck()))\n", ''),
]


if __name__ == '__main__':
    base_s, base_h = run(DOORBELL), run_h(DOORBELL)
    for fid, ok, got in base_s + base_h:
        print(('✓' if ok else '✗'), fid, got)
    assert all(ok for _, ok, _ in base_s + base_h), '正向沒全過'
    vs = []
    for name, target, fn, old, new in REDS:
        tmp = tempfile.mkdtemp(prefix='db_red_')
        try:
            red = RF.replace_once(open(DOORBELL, encoding='utf-8').read(), old, new)
            rs = os.path.join(tmp, 'doorbell.py')
            open(rs, 'w', encoding='utf-8').write(red)
            got = fn(rs)
            for fid, ok, g in got:
                if fid == target:
                    print('   紅向「%s」→ %s %s' % (name, '✗' if not ok else '✓', g))
            vs.append(RF.judge(name, target, RF.observations(base_s if fn is run else base_h), got))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    for v in vs:
        print(' ', v.line())
    print(RF.summary(vs))
    sys.exit(0 if all(v.state == RF.VALID for v in vs) else 1)
