# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 1 批(第 1~15 條)判定工具。
判法:`5_產出\\031_往來\\查狀態待查\\判法_先寫死_20261027.md`(一字不改)。
13 條用「跑 · M1 紅向」線照驗收方式欄逐字寫的量表 + 判定函式 j1NN(),吃今天 HEAD 樹複本重跑的【基線】落檔
(tools\\pending_225_b01_base.py 先跑好;同 HEAD rc 0 才重用,不是就重跑);
§2-0-a(第 3 條)、§4-a(第 10 條)紅向線沒量過 ⇒ 吃 tools\\pending_225_b01_probe.py 的落檔。
用法:python tools/pending_225_b01.py [--show]   不帶 --show 就寫 `第01批_結果.jsonl`(先刪舊檔,整批一趟)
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
LIST = json.load(io.open(os.path.join(OUTD, '第01批_清單.json'), encoding='utf-8'))
PROBE = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b01')
DAY = '2026-10-27'


def norm(items):
    """各批 frun 回的 [(子項, (判, 實得))] 或 [(子項, 判, 實得)] → {子項: [判, 實得字串]}。"""
    """R.run 回 ([(子項, 判, 實得)...], '') 或 (None, 例外訊息)。"""
    out = {}
    subs, err = items
    if subs is None:
        return {'量表本身出錯': ['跑不了', err]}
    for k, v, g in subs:
        out[k] = [v, g if isinstance(g, str) else json.dumps(g, ensure_ascii=False, default=str)]
    return out


def base_b11():
    import redrun_b11 as M
    D, A, U = M.docs11('base')[2], M.api11('base')[2], M.ui11('base')[2]
    return {1: norm(M.frun(M.j104, D)), 2: norm(M.frun(M.j105, D)), 4: norm(M.frun(M.j108, U)), 5: norm(M.frun(M.j110, U, A))}


def base_b12():
    import redrun_b12 as M
    from redrun_b12_infra import docs12, api12, ui12
    D, A, U = docs12('base')[2], api12('base')[2], ui12('base')[2]
    return {6: norm(M.frun(M.j111, U, A)), 7: norm(M.frun(M.j112, U, A, D)), 8: norm(M.frun(M.j114, U, A)),
            9: norm(M.frun(M.j115, D)), 11: norm(M.frun(M.j119, U))}


def base_b13():
    import redrun_b13 as M
    from redrun_b13_infra import i18n13, scan13
    out = {12: norm(M.frun(M.j123, i18n13('base')[2]))}
    d0 = M.arch_copy('p225s04')
    out[13] = norm(M.frun(M.j124, d0))
    M.cleanup(d0)
    out[14] = norm(M.frun(M.j125, scan13('base')[2]))
    t = R.tree('p225s06')
    try:
        out[15] = norm(M.frun(M.j126, R.SPEC, t, M.TOOLS, M.ARCH))
    finally:
        R.rmtree(t)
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
    for f in (base_b11, base_b12, base_b13):
        S.update(f())
    pj = os.path.join(PROBE, 'p225_b01_probe.json')
    if os.path.exists(pj):
        P = json.load(io.open(pj, encoding='utf-8'))
        for k in ('3', '10'):
            if k in P.get('判', {}):
                S[int(k)] = P['判'][k]
    NOTE = {}
    # 第 5 條 §2-2:驗收方式欄 = C-1288 四點;紅向線 j110 另加的 ⑤(條文內 C-711 那段的驗收)不在驗收欄裡 ⇒ 不計入判定,移到註
    k5 = [k for k in S[5] if k.startswith('⑤')]
    for k in k5:
        NOTE[5] = '驗收方式欄只有 C-1288 ①~④;紅向線量表另量的「%s」= %s(%s)不在驗收欄,不計入判定,交中樞看' % (k, S[5][k][0], S[5][k][1][:200])
        del S[5][k]
    # 第 9 條 §3-3-a:驗收欄 ③ 逐字「挑不到樣本 ⇒ 記【母體不成立】,不算過」——那是母體查不到(031 判法第 3 條第 3 種),記 跑不了,不記 不合
    for k in list(S[9]):
        if S[9][k][0] == '不合' and '母體不成立' in S[9][k][1]:
            S[9][k] = ['跑不了', '【母體不成立】' + S[9][k][1]]
    full = [int(a.split('=')[1]) for a in sys.argv if a.startswith('--full=')]
    for n in sorted(S):
        if full and n not in full:
            continue
        print('=' * 6, n, verdict(S[n]))
        for k, v in S[n].items():
            print('   [%s] %s :: %s' % (v[0], k[:70], v[1] if full else v[1][:260]))
    if show:
        return 0
    assert sorted(S) == list(range(1, 16)), sorted(S)
    SRC = {1: 'b11 docs', 2: 'b11 docs', 3: 'p225 b01 probe', 4: 'b11 ui', 5: 'b11 ui + api', 6: 'b12 ui + api', 7: 'b12 ui + api + docs',
           8: 'b12 ui + api', 9: 'b12 docs', 10: 'p225 b01 probe', 11: 'b12 ui', 12: 'b13 i18n', 13: 'b13 C807 封存落檔',
           14: 'b13 scan', 15: 'b13 樹複本 + 規格 + 封存落檔'}
    jp = os.path.join(OUTD, '第01批_結果.jsonl')
    if os.path.exists(jp):
        os.remove(jp)
    tally = {}
    with io.open(jp, 'a', encoding='utf-8') as fo:
        for n in range(1, 16):
            it = [x for x in LIST['items'] if x['n'] == n][0]
            v = verdict(S[n])
            tally[v] = tally.get(v, 0) + 1
            fo.write(json.dumps({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '子項': S[n], '量表落檔': SRC[n],
                                 '自立驗收欄': '執行端自立' in it['acc'], '註': NOTE.get(n, ''), 'HEAD': R.head(), '日期': DAY},
                                ensure_ascii=False) + '\n')
    print('寫入', jp, tally)
    return 0


if __name__ == '__main__':
    sys.exit(main())
