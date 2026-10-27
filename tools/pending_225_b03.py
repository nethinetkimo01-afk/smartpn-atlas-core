# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 3 批(第 31~45 條)判定工具。
判法:`5_產出\\031_往來\\查狀態待查\\判法_先寫死_20261027.md`(一字不改)。
14 條用「跑 · M1 紅向」線照驗收方式欄逐字寫的量表 + 判定函式,今天重跑【基線】那一趟(不造破壞):
  32 §5-9-13-3-a = b16 j151   33 §5-9-13-9 = b16 j153   34 §5-10 = b16 j154
  35 §8-1 = b16 j157(真畫面探針 redrun_b16_nine 本輪重跑,落檔 沙盒\\p225\\b03\\nine_base)
  36 §8-2 = b16 j158(HTTP 探針 redrun_b16_v82 本輪重跑,落檔 沙盒\\p225\\b03\\v82_main.json)
  37 §8-4-2 = b17 j161(真畫面探針 redrun_b17_probe submit base 本輪重跑)
  38 §8-4-7 = b17 j164   39 §8-4-7b = b17 j165   40 §8-4-7d = b17 c1083(_c1083_verify.py 文字複本)
  41 §8-4-8 = b17 j168(真畫面探針 redrun_b17_probe review base 本輪重跑)
  42 §9-1 = b18_rest j177   43 §9-2 = b18_rest j178(verify_spec92 複本本輪重跑,tag p225b03)   44 §9-3 = b18_rest j179
  45 §11-a = b19 j184
§5-9-11-7(第 31 條)紅向線沒量過 ⇒ 吃 tools\\pending_225_b03_probe.py 的落檔。
瀏覽器探針的落檔一律要 _done.json rc 0 且 head = 今天 HEAD(探針本身記的),不是就整條記 跑不了。
用法:python tools/pending_225_b03.py [--show] [--full=N]   不帶 --show 就寫 `第03批_結果.jsonl`(先刪舊檔,整批一趟)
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
LIST = json.load(io.open(os.path.join(OUTD, '第03批_清單.json'), encoding='utf-8'))
MYBOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b03')
PROBE = os.path.join(MYBOX, 'p225_b03_probe.json')
DAY = '2026-10-27'
GITHEAD = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=R.ROOT, capture_output=True, encoding='utf-8').stdout.strip()   # 探針落檔記的是 git HEAD(測的那一棵樹)


def norm(items):
    out = {}
    subs, err = items
    if subs is None:
        return {'量表本身出錯': ['跑不了', err]}
    for k, v, g in subs:
        out[k] = [v, g if isinstance(g, str) else json.dumps(g, ensure_ascii=False, default=str)]
    return out


def jload(p):
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def head_ok(d):
    return bool(d) and d.get('rc') == 0 and d.get('head') == GITHEAD


def base_b16():
    import redrun_b16 as M
    out = {32: norm(M.frun(M.j151, M.SPEC, M.reg2('p225b03'))),
           33: norm(M.frun(M.j153, M.SPEC)),
           34: norm(M.frun(M.j154, M.C809, M.SPEC))}
    nb = os.path.join(MYBOX, 'nine_base')
    d = jload(os.path.join(nb, 'nine.json'))
    if d and d.get('head') == GITHEAD:
        out[35] = norm(M.frun(M.j157, d))
    else:
        out[35] = {'探針落檔': ['跑不了', 'nine.json 不在或 head %s ≠ 今天 git HEAD %s' % ((d or {}).get('head'), GITHEAD)]}
    vp = os.path.join(MYBOX, 'v82_main.json')
    v = jload(vp)
    if not (v and v.get('head') == GITHEAD):
        r = subprocess.run([sys.executable, os.path.join(HERE, 'redrun_b16_v82.py'), '--out', vp], capture_output=True, encoding='utf-8', errors='replace', timeout=1200)
        if r.returncode != 0:
            out[36] = {'探針落檔': ['跑不了', 'redrun_b16_v82 rc=%s:%s' % (r.returncode, (r.stdout + r.stderr)[-400:])]}
            return out
        v = jload(vp)
    out[36] = norm(M.frun(M.j158, v))
    return out


def base_b17():
    import redrun_b17 as M
    out = {}
    for n, grp, fn, j in ((37, 'submit', 'b17_submit.json', M.j161), (41, 'review', 'b17_review.json', M.j168)):
        vb = os.path.join(M.PBOX, '%s_base' % grp)
        mk = jload(os.path.join(vb, '_done.json'))
        if not head_ok(mk):
            out[n] = {'探針落檔': ['跑不了', '%s_base _done.json %s(要 rc 0 且 head = 今天 git HEAD %s)' % (grp, mk, GITHEAD)]}
            continue
        out[n] = norm(M.frun(j, jload(os.path.join(vb, fn))))
    out[38] = norm(M.frun(M.j164))
    out[39] = norm(M.frun(M.j165, root=R.ROOT))
    prod = R.tree('p225b03_s07')
    try:
        d0, db0, _ = M.c1083_box('p225b03')
        out[40] = norm(M.frun(M.c1083, 'p225b03', d0, db0, prod))
    finally:
        R.rmtree(prod)
    return out


def base_b18():
    import redrun_b18_lib as L
    import redrun_b18_rest as M
    c = {'doc': dict(L.DOCS0), 'opt': {}, 'files': {}}
    out = {42: norm(R.run(lambda: (M.j177(c), ''))), 44: norm(R.run(lambda: (M.j179(c), '')))}
    try:
        sh, made = M.run92('p225b03')
        c2 = {'d': sh, 'files': {}, 'doc': dict(L.DOCS0), 'opt': {}}
        out[43] = norm(R.run(lambda: (M.j178(c2), '')))
    except Exception as e:      # noqa: BLE001 —— 量表本身崩照實記
        out[43] = {'量表本身出錯': ['跑不了', '%s: %s' % (type(e).__name__, str(e)[:400])]}
    return out


def base_b19():
    import redrun_b19 as M
    return {45: norm(R.run(lambda: (M.j184(M.ctx0()), '')))}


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
    for f in (base_b16, base_b17, base_b18, base_b19):
        S.update(f())
    P = json.load(io.open(PROBE, encoding='utf-8'))
    S[31] = P['判']['31']
    full = [int(a.split('=')[1]) for a in sys.argv if a.startswith('--full=')]
    for n in sorted(S):
        if full and n not in full:
            continue
        print('=' * 6, n, verdict(S[n]))
        for k, v in S[n].items():
            print('   [%s] %s :: %s' % (v[0], k[:70], v[1] if full else v[1][:260]))
    if show:
        return 0
    assert sorted(S) == list(range(31, 46)), sorted(S)
    SRC = {31: 'p225 b03 probe(規格表 vs 9_歸檔 C956_紅向_實得.json)', 32: 'b16 j151 + _c973_reg2 複本', 33: 'b16 j153 規格 + 版本線',
           34: 'b16 j154 _c809_規格掃描 + 規格', 35: 'b16 j157 + redrun_b16_nine 本輪真畫面', 36: 'b16 j158 + redrun_b16_v82 本輪 HTTP',
           37: 'b17 j161 + redrun_b17_probe submit 本輪真畫面', 38: 'b17 j164 5140 唯讀 + 9_歸檔 看板', 39: 'b17 j165 5140 唯讀 + _c1081_開場 + HEAD 樹',
           40: 'b17 _c1083_verify 文字複本', 41: 'b17 j168 + redrun_b17_probe review 本輪真畫面', 42: 'b18_rest j177 規格層 + sim7_act git show',
           43: 'b18_rest j178 + verify_spec92 複本本輪', 44: 'b18_rest j179 規格層 + 13_GOLDEN', 45: 'b19 j184 規格層 + 母體檔'}
    jp = os.path.join(OUTD, '第03批_結果.jsonl')
    if os.path.exists(jp):
        os.remove(jp)
    tally = {}
    with io.open(jp, 'a', encoding='utf-8') as fo:
        for n in range(31, 46):
            it = [x for x in LIST['items'] if x['n'] == n][0]
            v = verdict(S[n])
            tally[v] = tally.get(v, 0) + 1
            fo.write(json.dumps({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '子項': S[n], '量表落檔': SRC[n],
                                 '自立驗收欄': '執行端自立' in it['acc'], 'HEAD': R.head(), '日期': DAY}, ensure_ascii=False) + '\n')
    print('寫入', jp, tally)
    return 0


if __name__ == '__main__':
    sys.exit(main())
