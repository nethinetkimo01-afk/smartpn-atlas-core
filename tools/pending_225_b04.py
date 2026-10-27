# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 4 批(第 46~60 條)判定工具。
判法:`5_產出\\031_往來\\查狀態待查\\判法_先寫死_20261027.md`(一字不改)。
14 條用「跑 · M1 紅向」線照驗收方式欄逐字寫的量表 + 判定函式,今天重跑【基線】那一趟(不造破壞):
  46 §11-b = b19 j185   47 §11-c = b19 j186(5140 庫線上複本 PRAGMA)   48 §13-1 = b19 j190(order_check.py 本輪實跑 --no-write)
  49 §13-1-a = b20 seg01 j191   50 §13-2 = b20 seg02 j192   51 §13-4-1 = b20 seg04 j194(5140 庫線上複本)   52 §14-2-a = b20 seg08 j198
  53 §16-2 = b22 seg01 j211   54 §16-3 = b22 seg02 j212   55 §16-7 = b22 seg05 j215   56 §16-8 = b22 seg06 j216   57 §第十七部 = b22 seg07 j217
  58 §第二十部 = b23 seg02 j222(b08_scan.json 本輪經 heavy 類 4 重量;need() 擋 HEAD 不同的舊落檔)
  59 §27-1 = b25 seg10 j250
b20 / b22 / b23 / b25 的段:把模組的 go() 換成【只跑 run_s(gauge) 就拋出】,段裡其餘前置照原樣跑 —— 取到的就是那一段的基線,破壞一刀都不下。
b19 三條照第 3 批 j184 的做法:R.run(lambda: (jNNN(ctx0()), ''))(= run_daos 的基線那一行)。
§27-6(第 60 條)紅向線沒量過 ⇒ 吃 tools\\pending_225_b04_probe.py 的落檔。
用法:python tools/pending_225_b04.py [--show] [--full=N]   不帶 --show 就寫 `第04批_結果.jsonl`(先刪舊檔,整批一趟)
"""
import io
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
OUTD = os.path.join(DC, '5_產出', '031_往來', '查狀態待查')
LIST = json.load(io.open(os.path.join(OUTD, '第04批_清單.json'), encoding='utf-8'))
MYBOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b04')
PROBE = os.path.join(MYBOX, 'p225_b04_probe.json')
DAY = '2026-10-27'
GITHEAD = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=R.ROOT, capture_output=True, encoding='utf-8').stdout.strip()


class Got(Exception):
    def __init__(self, base):
        Exception.__init__(self, 'base')
        self.base = base


def norm(items):
    out = {}
    subs, err = items
    if subs is None:
        return {'量表本身出錯': ['跑不了', err]}
    for k, v, g in subs:
        out[k] = [v, g if isinstance(g, str) else json.dumps(g, ensure_ascii=False, default=str)]
    return out


def seg_base(M, seg):
    """跑模組 M 的 seg(),go() 換成只取基線就拋出。"""
    def go2(gauge, rows):
        raise Got(M.run_s(gauge))
    old = M.go
    M.go = go2
    try:
        seg()
    except Got as g:
        return norm(g.base)
    except Exception as e:      # noqa: BLE001 —— 段的前置崩照實記
        return {'段前置出錯': ['跑不了', '%s: %s' % (type(e).__name__, str(e)[:400])]}
    finally:
        M.go = old
    return {'段沒走到 go()': ['跑不了', '%s 沒呼叫 go(),取不到基線' % seg.__name__]}


def base_b19():
    import redrun_b19 as M
    return {46: norm(R.run(lambda: (M.j185(M.ctx0()), ''))),
            47: norm(R.run(lambda: (M.j186(M.ctx0()), ''))),
            48: norm(R.run(lambda: (M.j190(M.ctx0()), '')))}


def base_b20():
    import redrun_b20 as M
    return {49: seg_base(M, M.seg01), 50: seg_base(M, M.seg02), 51: seg_base(M, M.seg04), 52: seg_base(M, M.seg08)}


def base_b22():
    import redrun_b22 as M
    return {53: seg_base(M, M.seg01), 54: seg_base(M, M.seg02), 55: seg_base(M, M.seg05), 56: seg_base(M, M.seg06), 57: seg_base(M, M.seg07)}


def base_b23():
    import redrun_b23 as M
    return {58: seg_base(M, M.seg02)}


def base_b25():
    import redrun_b25 as M
    return {59: seg_base(M, M.seg10)}


def verdict(subs):
    vs = [v[0] for v in subs.values()]
    if any(v == '不合' for v in vs):
        return '未實作'
    if any(v != '過' for v in vs):
        return '規格缺'
    return '已實作' if vs else '規格缺'


def main():
    show = '--show' in sys.argv
    S = {}
    for f in (base_b19, base_b20, base_b22, base_b23, base_b25):
        S.update(f())
    P = json.load(io.open(PROBE, encoding='utf-8'))
    S[60] = P['判']['60']
    full = [int(a.split('=')[1]) for a in sys.argv if a.startswith('--full=')]
    for n in sorted(S):
        if full and n not in full:
            continue
        print('=' * 6, n, verdict(S[n]))
        for k, v in S[n].items():
            print('   [%s] %s :: %s' % (v[0], k[:70], v[1] if full else v[1][:260]))
    if show:
        return 0
    assert sorted(S) == list(range(46, 61)), sorted(S)
    SRC = {46: 'b19 j185 規格層 + 02_確認結果', 47: 'b19 j186 5140 唯讀複本 PRAGMA + 02_確認結果 + HEAD migrate', 48: 'b19 j190 order_check.py 本輪 --no-write + 看板',
           49: 'b20 seg01 j191 規格層', 50: 'b20 seg02 j192', 51: 'b20 seg04 j194 規格層 + 5140 唯讀複本 PRAGMA', 52: 'b20 seg08 j198 規格層 + 07_GAP',
           53: 'b22 seg01 j211', 54: 'b22 seg02 j212', 55: 'b22 seg05 j215 規格層', 56: 'b22 seg06 j216', 57: 'b22 seg07 j217',
           58: 'b23 seg02 j222 + b08_scan 本輪真瀏覽器(heavy 類 4)+ _c827_xls / _c825 HEAD 樹', 59: 'b25 seg10 j250 規格層 + dbffc22 ie_list.html',
           60: 'p225 b04 probe(26-6 / 27-3 / 27-6 規格層 + 9_歸檔 C833 / C834 實得)'}
    jp = os.path.join(OUTD, '第04批_結果.jsonl')
    if os.path.exists(jp):
        os.remove(jp)
    tally = {}
    with io.open(jp, 'a', encoding='utf-8') as fo:
        for n in range(46, 61):
            it = [x for x in LIST['items'] if x['n'] == n][0]
            v = verdict(S[n])
            tally[v] = tally.get(v, 0) + 1
            fo.write(json.dumps({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '子項': S[n], '量表落檔': SRC[n],
                                 '自立驗收欄': '執行端自立' in it['acc'], 'HEAD': R.head(), 'git HEAD': GITHEAD, '日期': DAY}, ensure_ascii=False) + '\n')
    print('寫入', jp, tally)
    return 0


if __name__ == '__main__':
    sys.exit(main())
