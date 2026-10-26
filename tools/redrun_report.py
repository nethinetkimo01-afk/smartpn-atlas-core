# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」:把 第NN批_結果.jsonl(每段取最後一筆)寫成 第NN批_結果_<日期>.md。
同一段有好幾筆的(紅向程式錯 / 破壞沒造完重跑)全部列在〈重跑紀錄〉,不刪。
用法:python tools\\redrun_report.py <批號> [--wall <這一批實測牆鐘,例 '09:20~09:52 共 32 分'>]
"""
import argparse
import collections
import datetime
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redrun_common as R  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('batch', type=int)
    ap.add_argument('--wall', default='')
    ap.add_argument('--note', action='append', default=[])
    a = ap.parse_args()
    b = a.batch
    lst = json.load(io.open(os.path.join(R.OUT, '第%02d批_清單.json' % b), encoding='utf-8'))
    recs = [json.loads(ln) for ln in io.open(os.path.join(R.OUT, '第%02d批_結果.jsonl' % b), encoding='utf-8') if ln.strip()]
    last = {}
    allr = collections.defaultdict(list)
    for r in recs:
        last[r['seg']] = r
        allr[r['seg']].append(r)
    items = lst['items']
    miss = [k for k in range(1, len(items) + 1) if k not in last]
    cnt = collections.Counter(last[k]['判定'] for k in last)
    dao_cnt = collections.Counter(d['判'] for k in last for d in last[k]['道'])
    day = datetime.date.today().strftime('%Y%m%d')
    L = ['# 跑 · M1 紅向 · 第 %02d 批結果(第 %d~%d 條)' % (b, lst['range'][0], lst['range'][1]), '',
         '> 判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`(跑之前寫死)。清單:`第%02d批_清單.json`(`tools\\redrun_545_list.py --batch %d`)。'
         '原始紀錄:`第%02d批_結果.jsonl`(每段 append;本檔取每段最後一筆)。工具:`tools\\redrun_b%02d.py` + `tools\\redrun_common.py`。' % (b, b, b, b),
         '> 產品碼版本(最後一個動到 tools\\ 以外的 commit):%s。5140 `station.db` 每趟開場 / 收尾雜湊相同(每趟輸出末行,見 9_待刪 log)。' % sorted({r['head'] for r in last.values()}),
         '']
    if a.wall:
        L += ['**實測耗時**:%s;各段量測秒數合計 %.1f 秒(每段最後一筆的「秒」)。' % (a.wall, sum(r['秒'] for r in last.values())), '']
    L += ['## 一 · 判定', '',
          '| 條 | 判定 | 有效翻紅 / 不翻紅 / 跑不了 道數 |', '|---|---|---|']
    for k in sorted(last):
        r = last[k]
        c = collections.Counter(d['判'] for d in r['道'])
        L.append('| %d %s | **%s** | %d / %d / %d |' % (r['n'], r['id'], r['判定'], c[R.OK], c[R.NOFLIP], c[R.CANT]))
    L += ['', '合計(條):%s;沒跑到的段:%s。' % (dict(cnt), miss or '無'),
          '合計(道):有效翻紅 %d · 不翻紅 %d · 跑不了 %d。' % (dao_cnt[R.OK], dao_cnt[R.NOFLIP], dao_cnt[R.CANT]), '']
    L += ['## 二 · 逐條逐道(造法 / 造上去的實得 / 各子項 基線→破壞後 / 指定子項破壞後實得)', '']
    for k in sorted(last):
        r = last[k]
        it = items[k - 1]
        L.append('### %d · %s(v3 第 %d 行;紅向欄第 %d 行)—— %s' % (r['n'], r['id'], it['line'], it['red_line'], r['判定']))
        L.append('')
        if r['note']:
            L.append('- 註:%s' % r['note'])
        for d in r['道']:
            L.append('- **[%s] %s** —— %s' % (d['判'], d['道'], d['理由']))
            L.append('  - 造法:%s;造上去:`%s`' % (d['造法'], str(d['造上去'])[:200].replace('`', "'").replace('\n', '⏎')))
            L.append('  - 各子項 基線→破壞後:%s' % d['各子項 基線→破壞後'])
            for g in d['破壞後 指定子項實得']:
                L.append('  - 破壞後實得:%s' % str(g)[:600].replace('\n', ' '))
        L.append('- 量測 %s 秒(%s)' % (r['秒'], r['at']))
        L.append('')
    reruns = {k: v for k, v in allr.items() if len(v) > 1}
    L += ['## 三 · 重跑紀錄(同一段不只一筆;前面那幾筆不計,原因照實)', '']
    if not reruns:
        L.append('無。')
    for k, v in sorted(reruns.items()):
        for r in v[:-1]:
            bad = [d['道'] for d in r['道'] if d['判'] != R.OK]
            L.append('- 第 %d 段 %s @ %s:%s;%s' % (k, r['id'], r['at'], r['判定'], (r['note'] or '') if r['判定'] == '紅向程式錯(不計)' else '未翻 / 跑不了的道 %s' % bad))
    for n in a.note:
        L.append('- %s' % n)
    p = os.path.join(R.OUT, '第%02d批_結果_%s.md' % (b, day))
    io.open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
    print('已寫 %s;條 %s;道 有效翻紅 %d / 不翻紅 %d / 跑不了 %d;沒跑到 %s' % (p, dict(cnt), dao_cnt[R.OK], dao_cnt[R.NOFLIP], dao_cnt[R.CANT], miss or '無'))


if __name__ == '__main__':
    main()
