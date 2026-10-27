# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 2 批(第 16~30 條)判定工具。
判法:`5_產出\\031_往來\\查狀態待查\\判法_先寫死_20261027.md`(一字不改)。
13 條用「跑 · M1 紅向」線照驗收方式欄逐字寫的量表 + 判定函式 j1NN(),今天重跑【基線】那一趟(不造破壞):
  16 §5-9-4-3-a = b13 j128(C-948 掃描基線 scan13('base'),同產品碼 HEAD rc 0 才重用)   18 §5-9-5-4 = b13 j130
  19 §5-9-7 = b14 j132   20 §5-9-8 = b14 j138   21 §5-9-9-2 = b14 j139   22 §5-9-9-4 = b14 j140
  23 §5-9-9-7 = b15 j141 24 §5-9-10-1 = b15 j143 26 §5-9-11-1-a = b15 j144 27 §5-9-11-3 = b15 j145
  28 §5-9-11-4 = b15 j146 29 §5-9-11-5-a = b15 j147 30 §5-9-11-6 = b15 j148
§5-9-5-3(第 17 條)、§5-9-11(第 25 條)紅向線沒量過 ⇒ 吃 tools\\pending_225_b02_probe.py 的落檔。
用法:python tools/pending_225_b02.py [--show]   不帶 --show 就寫 `第02批_結果.jsonl`(先刪舊檔,整批一趟)
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
OUTD = os.path.join(DC, '5_產出', '031_往來', '查狀態待查')
LIST = json.load(io.open(os.path.join(OUTD, '第02批_清單.json'), encoding='utf-8'))
PROBE = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b02', 'p225_b02_probe.json')
DAY = '2026-10-27'


def norm(items):
    """R.run 回 ([(子項, 判, 實得)...], '') 或 (None, 例外訊息)→ {子項: [判, 實得字串]}。"""
    out = {}
    subs, err = items
    if subs is None:
        return {'量表本身出錯': ['跑不了', err]}
    for k, v, g in subs:
        out[k] = [v, g if isinstance(g, str) else json.dumps(g, ensure_ascii=False, default=str)]
    return out


def base_b13():
    import redrun_b13 as M
    from redrun_b13_infra import scan13
    W948 = os.path.join(M.TOOLS, '_c948_whitelist.py')
    S0 = scan13('base')[2]
    return {16: norm(M.frun(M.j128, S0, W948)),
            18: norm(M.frun(M.j130, os.path.join(M.TOOLS, '_c910_classify.py'), R.SPEC))}


def base_b14():
    import redrun_b14 as M
    c954 = json.loads(M.dc_show(M.C954))
    red = json.load(io.open(M.C954_RED, encoding='utf-8'))
    pages, _ = M.fresh_pages()
    c953 = M.git_show(M.C953_REV, 'DC/3_過程/工具/_c953_whitelist.py')
    return {19: norm(M.frun(M.j132, M.SPEC, M.LOGIC)), 20: norm(M.frun(M.j138, M.SPEC, c953)),
            21: norm(M.frun(M.j139, c954, pages, red)), 22: norm(M.frun(M.j140, c954))}


def base_b15():
    import redrun_b15 as M
    M.corpus_cached()
    land = os.path.join(M.HIST, 'C956_母體切法_實得.json')
    out = {23: norm(M.frun(M.j141, M.SPEC)),
           24: norm(M.frun(M.j143, os.path.join(M.HIST, 'C955_216種分堆.json'), M.fendui_run('p225b02'))),
           26: norm(M.frun(M.j144, M.qie('p225b02j144'), land)),
           27: norm(M.frun(M.j145, land)), 28: norm(M.frun(M.j146, land)),
           29: norm(M.frun(M.j147, M.cutter(M.qie('p225b02j147')))),
           30: norm(M.frun(M.j148, os.path.join(M.HIST, 'C956_交叉表_實得.json'), M.cross_fire(M.cross_mod('p225b02'))))}
    return out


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
    for f in (base_b13, base_b14, base_b15):
        S.update(f())
    P = json.load(io.open(PROBE, encoding='utf-8'))
    for k in ('17', '25'):
        S[int(k)] = P['判'][k]
    full = [int(a.split('=')[1]) for a in sys.argv if a.startswith('--full=')]
    for n in sorted(S):
        if full and n not in full:
            continue
        print('=' * 6, n, verdict(S[n]))
        for k, v in S[n].items():
            print('   [%s] %s :: %s' % (v[0], k[:70], v[1] if full else v[1][:260]))
    if show:
        return 0
    assert sorted(S) == list(range(16, 31)), sorted(S)
    SRC = {16: 'b13 scan_base + _c948_whitelist', 17: 'p225 b02 probe', 18: 'b13 _c910_classify + 規格 + C910 落檔', 19: 'b14 規格 + 01_JIM做事邏輯',
           20: 'b14 規格 + C-948 / C-953 掃描器', 21: 'b14 C954 落檔 + _c885_page_scan 當場重跑 + _c954_red', 22: 'b14 C954 落檔',
           23: 'b15 規格', 24: 'b15 _c955_fendui 當場重跑 + 9_歸檔 C955', 25: 'p225 b02 probe', 26: 'b15 _c956_qie 複本 + 9_歸檔 C956',
           27: 'b15 9_歸檔 C956', 28: 'b15 9_歸檔 C956', 29: 'b15 _c956_qie 複本 Cutter.classify + 規格', 30: 'b15 9_歸檔 C956 交叉表 + _c956_cross 複本'}
    jp = os.path.join(OUTD, '第02批_結果.jsonl')
    if os.path.exists(jp):
        os.remove(jp)
    tally = {}
    with io.open(jp, 'a', encoding='utf-8') as fo:
        for n in range(16, 31):
            it = [x for x in LIST['items'] if x['n'] == n][0]
            v = verdict(S[n])
            tally[v] = tally.get(v, 0) + 1
            fo.write(json.dumps({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '子項': S[n], '量表落檔': SRC[n],
                                 '自立驗收欄': '執行端自立' in it['acc'], 'HEAD': R.head(), '日期': DAY}, ensure_ascii=False) + '\n')
    print('寫入', jp, tally)
    return 0


if __name__ == '__main__':
    sys.exit(main())
