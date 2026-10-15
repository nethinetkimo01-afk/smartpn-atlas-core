# -*- coding: utf-8 -*-
r"""run_drill_segments.py —— 安裝演練 v2 分段跑(2026-10-15 中樞裁示二)。
  · 每個劇本(前提、N、F、S、S2、P、RN、RS、RP)各自一支獨立行程:用 tools/run_drill_bg.py 背景啟動(C-1472 跑法),
    各自寫 drill_<tag>_<劇本>.out 與 .exit。
  · 一支跑完(.exit 出現)才起下一支,不並行;任一支 exit ≠ 0 就停,不往下跑。
  · 收尾彙總一張表(劇本 / 綠紅 / exit / 項數),印出並寫 drill_<tag>_彙總.md;全部劇本都綠才算「一輪全綠」。
  · 不量記憶體(C-1465 第三節已作廢)。中止只損失一個劇本。
用法:python tools/run_drill_segments.py --pack <新包目錄> --tag <輪名> [--out DIR] [--from <劇本>]
      --from:從某個劇本開始(前面的劇本以先前同 tag 的 .exit 為準,不重跑;沒有 .exit 或非 0 就不准跳)。"""
import argparse
import os
import re
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEGS = ['前提', 'N', 'F', 'S', 'S2', 'P', 'RN', 'RS', 'RP']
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
        rows.append((seg, '綠(沿用)', ex, summary_line(txt), base + '.out'))
    env = dict(os.environ, ATLAS_DRILL_SCRIPT=os.path.join(ROOT, 'test_install_drill_v2.py'), ATLAS_DRILL_PACK=os.path.abspath(a.pack),
               PYTHONIOENCODING='utf-8')
    stopped = None
    for seg in SEGS[start:]:
        t = tag_of(a.tag, seg)
        base = os.path.join(a.out, 'drill_%s' % t)
        env['ATLAS_DRILL_ONLY'] = seg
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
        green = ex == '0' and sm is not None and sm[2] == 0 and sm[0] > 0
        rows.append((seg, '綠' if green else '紅', ex if ex is not None else '逾時(無 .exit)', sm, base + '.out'))
        print('[%s] 劇本 %s 結束:%s exit=%s %s(%.0f 秒)' % (time.strftime('%H:%M:%S'), seg, '綠' if green else '紅', ex,
                                                        '項數 %d/%d' % (sm[1], sm[0]) if sm else '無總結行', time.time() - t0))
        sys.stdout.flush()
        if not green:
            stopped = seg
            break
    for seg in SEGS[len(rows):]:
        rows.append((seg, '未跑(前面已紅)', '-', None, ''))
    all_green = all(r[1].startswith('綠') for r in rows) and len(rows) == len(SEGS)
    lines = ['# 安裝演練 v2 分段彙總 · %s · %s' % (a.tag, time.strftime('%Y-%m-%d %H:%M:%S')), '',
             '新包:`%s`' % os.path.abspath(a.pack), '',
             '| 劇本 | 綠紅 | exit | 項數(通過/共) | 輸出 |', '|---|---|---|---|---|']
    for seg, st, ex, sm, out in rows:
        lines.append('| %s | %s | %s | %s | %s |' % (seg, st, ex, '%d/%d' % (sm[1], sm[0]) if sm else '-', os.path.basename(out) if out else '-'))
    lines += ['', '**結論:%s**' % ('一輪全綠(%d 個劇本都綠)' % len(SEGS) if all_green else '不是一輪全綠 —— 停在劇本 %s' % stopped)]
    txt = '\n'.join(lines) + '\n'
    print('\n' + txt)
    with open(os.path.join(a.out, 'drill_%s_彙總.md' % a.tag), 'w', encoding='utf-8') as f:
        f.write(txt)
    return 0 if all_green else 1


if __name__ == '__main__':
    sys.exit(main())
