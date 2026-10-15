# -*- coding: utf-8 -*-
r"""run_drill_segments.py —— 安裝演練 v2 分段跑(2026-10-15 中樞裁示二)。
  · 每個劇本(前提、N、F、S、S2、P、A、RN、RS、RP、RA)各自一支獨立行程:用 tools/run_drill_bg.py 背景啟動(C-1472 跑法),
    各自寫 drill_<tag>_<劇本>.out 與 .exit。
  · 一支跑完(.exit 出現)才起下一支,不並行;任一支 exit ≠ 0 就停,不往下跑。
  · 收尾彙總一張表(劇本 / 綠紅 / exit / 項數),印出並寫 drill_<tag>_彙總.md;全部劇本都綠才算「一輪全綠」。
  · 不量記憶體(C-1465 第三節已作廢)。中止只損失一個劇本。
  · ★埠快照與歸屬(2026-10-15 中樞裁示,v2r3 劇本 F 的 PID 16008 事後查不到 → 改成當場記):
    每段【啟動前】與【收尾後】各拍一張演練埠快照(drill_<tag>_<劇本>.埠快照_前/後.json:監聽者 PID / ExecutablePath /
    完整 CommandLine / 起始時間 / 父行程,加上演練埠看門狗/服務);段中每秒監看(.埠監看.jsonl);
    該段自己起過的行程 PID 由演練自己記(.自記PID.jsonl);段後沿父 PID 歸屬(.埠歸屬.md)。
  · 啟動前快照不乾淨 → 停手回報、印出那個行程的完整命令列,不得硬跑;收尾後快照不乾淨 → 該段記紅。
用法:python tools/run_drill_segments.py --pack <新包目錄> --tag <輪名> [--out DIR] [--from <劇本>]
      --from:從某個劇本開始(前面的劇本以先前同 tag 的 .exit 為準,不重跑;沒有 .exit 或非 0 就不准跳)。"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import drill_ports                                                   # noqa: E402
PORT = int(os.environ.get('ATLAS_DRILL_PORT') or '5799')
SEGS = ['前提', 'N', 'F', 'S', 'S2', 'P', 'A', 'RN', 'RS', 'RP', 'RA']     # A / RA:第十項核可(Jim 2026-10-15 15:06)
SEG_TAG = {'前提': 'PRE'}


def tag_of(tag, seg):
    return '%s_%s' % (tag, SEG_TAG.get(seg, seg))


def summary_line(txt):
    m = re.search(r'安裝演練 v2【.*?】:共 (\d+) 項,通過 (\d+),不合 (\d+)', txt)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pack', required=True)
    ap.add_argument('--tag', required=True)
    ap.add_argument('--out', default=os.environ.get('SMARTPN_TEST_OUT') or r'D:\smartpn-datacenter\DC\5_產出\測試產物')
    ap.add_argument('--from', dest='start', choices=SEGS)
    ap.add_argument('--budget', type=int, default=3600, help='單一劇本最長等幾秒(逾時記紅並停)')
    a = ap.parse_args()
    rows = []
    start = SEGS.index(a.start) if a.start else 0
    for seg in SEGS[:start]:
        base = os.path.join(a.out, 'drill_%s' % tag_of(a.tag, seg))
        ex = open(base + '.exit').read().strip() if os.path.exists(base + '.exit') else None
        if ex != '0':
            print('[X] --from %s 但前面的劇本 %s 沒有綠的 .exit(%s)→ 不准跳' % (a.start, seg, ex))
            return 2
        txt = open(base + '.out', encoding='utf-8', errors='replace').read()
        rows.append((seg, '綠(沿用)', ex, summary_line(txt), base + '.out', '-', '-'))
    env = dict(os.environ, ATLAS_DRILL_SCRIPT=os.path.join(ROOT, 'test_install_drill_v2.py'), ATLAS_DRILL_PACK=os.path.abspath(a.pack),
               PYTHONIOENCODING='utf-8')
    stopped = None
    for seg in SEGS[start:]:
        t = tag_of(a.tag, seg)
        base = os.path.join(a.out, 'drill_%s' % t)
        env['ATLAS_DRILL_ONLY'] = seg
        # ── 啟動前快照:演練埠必須乾淨,否則停手、印出是誰(不殺、不硬跑)
        s0 = drill_ports.snapshot(PORT)
        json.dump(s0, open(base + '.埠快照_前.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        if not s0['clean']:
            print('[%s] 劇本 %s 啟動前演練埠 %d 不乾淨 → 停手,不跑:' % (time.strftime('%H:%M:%S'), seg, PORT))
            print('\n'.join(drill_ports.describe(s0)))
            rows.append((seg, '未跑(啟動前埠不乾淨)', '-', None, base + '.埠快照_前.json', '不乾淨', '-'))
            stopped = seg
            break
        for ext in ('.自記PID.jsonl', '.埠監看.jsonl', '.埠監看.stop'):
            if os.path.exists(base + ext):
                os.replace(base + ext, base + ext + '.' + time.strftime('%H%M%S') + '.old')
        env['ATLAS_DRILL_SELF_PIDS'] = base + '.自記PID.jsonl'
        watcher = subprocess.Popen([sys.executable, os.path.join(ROOT, 'tools', 'drill_ports.py'), 'watch', '--port', str(PORT),
                                    '--out', base + '.埠監看.jsonl', '--stop', base + '.埠監看.stop'],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
        time.sleep(3)                                                # 讓監看先記下基準行程表
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'run_drill_bg.py'), '--tag', t, '--out', a.out],
                           env=env, capture_output=True, encoding='utf-8', errors='replace')
        print('[%s] 劇本 %s 背景啟動:%s' % (time.strftime('%H:%M:%S'), seg, (r.stdout.strip().splitlines() or [''])[0]))
        sys.stdout.flush()
        t0 = time.time()
        while not os.path.exists(base + '.exit') and time.time() - t0 < a.budget:
            time.sleep(10)
        ex = open(base + '.exit').read().strip() if os.path.exists(base + '.exit') else None
        txt = open(base + '.out', encoding='utf-8', errors='replace').read() if os.path.exists(base + '.out') else ''
        sm = summary_line(txt)
        # ── 收尾後快照 + 停監看 + 歸屬
        s1 = drill_ports.snapshot(PORT)
        json.dump(s1, open(base + '.埠快照_後.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        open(base + '.埠監看.stop', 'w').close()
        try:
            watcher.wait(timeout=30)
        except subprocess.TimeoutExpired:
            watcher.kill()
        alines, foreign = drill_ports.analyze(base + '.埠監看.jsonl', base + '.自記PID.jsonl', base + '.pid')
        with open(base + '.埠歸屬.md', 'w', encoding='utf-8') as f:
            f.write('# 劇本 %s 演練埠 %d 歸屬(段中每個監聽者是誰、是不是本段自己起的)\n\n' % (seg, PORT))
            f.write('啟動前快照:\n' + '\n'.join(drill_ports.describe(s0)) + '\n\n收尾後快照:\n' + '\n'.join(drill_ports.describe(s1)) + '\n\n')
            f.write('段中出現的監聽者(%d 個外來):\n' % foreign + '\n'.join(alines) + '\n')
        green = ex == '0' and sm is not None and sm[2] == 0 and sm[0] > 0 and s1['clean']
        rows.append((seg, '綠' if green else '紅', ex if ex is not None else '逾時(無 .exit)', sm, base + '.out',
                     '乾淨' if s1['clean'] else '不乾淨', str(foreign)))
        print('[%s] 劇本 %s 結束:%s exit=%s %s 收尾後埠%s 段中外來監聽者 %d(%.0f 秒)' % (
            time.strftime('%H:%M:%S'), seg, '綠' if green else '紅', ex, '項數 %d/%d' % (sm[1], sm[0]) if sm else '無總結行',
            '乾淨' if s1['clean'] else '不乾淨', foreign, time.time() - t0))
        if not s1['clean']:
            print('\n'.join(drill_ports.describe(s1)))
        sys.stdout.flush()
        if not green:
            stopped = seg
            break
    for seg in SEGS[len(rows):]:
        rows.append((seg, '未跑(前面已紅)', '-', None, '', '-', '-'))
    all_green = all(r[1].startswith('綠') for r in rows) and len(rows) == len(SEGS)
    lines = ['# 安裝演練 v2 分段彙總 · %s · %s' % (a.tag, time.strftime('%Y-%m-%d %H:%M:%S')), '',
             '新包:`%s`' % os.path.abspath(a.pack), '',
             '| 劇本 | 綠紅 | exit | 項數(通過/共) | 收尾後演練埠 | 段中外來監聽者 | 輸出 |', '|---|---|---|---|---|---|---|']
    for seg, st, ex, sm, out, after, foreign in rows:
        lines.append('| %s | %s | %s | %s | %s | %s | %s |' % (seg, st, ex, '%d/%d' % (sm[1], sm[0]) if sm else '-', after, foreign,
                                                         os.path.basename(out) if out else '-'))
    lines += ['', '**結論:%s**' % ('一輪全綠(%d 個劇本都綠)' % len(SEGS) if all_green else '不是一輪全綠 —— 停在劇本 %s' % stopped)]
    txt = '\n'.join(lines) + '\n'
    print('\n' + txt)
    with open(os.path.join(a.out, 'drill_%s_彙總.md' % a.tag), 'w', encoding='utf-8') as f:
        f.write(txt)
    return 0 if all_green else 1


if __name__ == '__main__':
    sys.exit(main())
