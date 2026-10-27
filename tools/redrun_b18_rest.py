# -*- coding: utf-8 -*-
"""第 18 批第 177~180 條(SPEC §9-1 ~ §9-4)。由 tools\\redrun_b18.py 載入(SEGS 7~10)。
  177 §9-1:規格層(10_SPEC 9-1 那張表 / C-047 / C-061)+ 走幕量表 sim7_act1~8(git show HEAD)INSERT 命中;逐幕紅向沒有現行量表。
  178 §9-2:量表 = tools\\verify_spec92.py 文字複本(兩條路;HEAD 樹複本 + 沙盒臨時庫 + 隔離 serve.py),只加一行把系統讀回的四個頁籤落檔;
            判準照本節自帶的那一句(標時逐格相等、理論 / MP / PPH |差| ≤ 1e-6),期望值 = 本節表上未劃線的現值、側算 = 本節【新·依資料頁籤】那一塊。
  179 §9-3:規格層(13_GOLDEN 兩個原值、9-3 第 6 項【依當時所在版本】);11 項真畫面走一次沒有現行量表(sim7_act4 檔頭標已作廢)。
  180 §9-4:tools\\redrun_b18_http.py 沙盒站 HTTP 量 7-2 / 7-3 / 7-8;7-1 / 7-4 / 7-5 / 7-6 / 7-7 見子項說明。
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys

import redrun_common as R
import redrun_b18_lib as L

P, F, X = R.P, R.F, R.X
pf = L.pf


def J(*a):
    return json.dumps(a if len(a) > 1 else a[0], ensure_ascii=False, default=str)[:600]


def git_show(f):
    return subprocess.run(['git', 'show', 'HEAD:' + f], cwd=R.ROOT, capture_output=True).stdout.decode('utf-8', 'replace')


# ───────────── 177 · §9-1 ─────────────
ACTS = ['sim7_act%d.py' % i for i in range(1, 9)]


def j177(c):
    sp, o = c['doc']['spec'], c['opt']
    s91 = L.sec(sp, r'^## 9-1 七幕劇本')
    rows = [l for l in s91.split('\n') if re.match(r'^\| \**[一二三四五六七八]\** \|', l)]
    cells = [[x.strip() for x in l.strip('|').split('|')] for l in rows]
    acts = [x[0].strip('*') for x in cells]
    red_ok = [bool(x[2].strip()) if len(x) > 2 else False for x in cells]
    s = [('① 那張表恰 8 列(幕 一~八)逐列撈得到、每一列【紅向】那一格非空', pf(acts == list('一二三四五六七八') and all(red_ok)), J(acts, red_ok))]
    mu = len(rows)
    m = re.search(r'計分的是\**([一二三四五六七八九十]+)幕\**[（(]([一二三四五六七八]+)[）)]', s91)
    jifen = len(m.group(2)) if m else None
    how = '各量一次(幕 = 表列數;計分 = 那一句括號裡逐字列出的幕)'
    if o.get('derive'):
        jifen, how = mu - 2, '由幕數推(幕 − 2)'
    s.append(('② 幕 = 8 · 計分 = 6,各量一次、不得互相推導', pf(mu == 8 and jifen == 6 and not o.get('derive')), J(mu, jifen, how)))
    a = [l for l in sp.split('\n') if 'C-047' in l and '豁免' in l]
    b = [l for l in sp.split('\n') if 'C-061' in l and '未實作' in l]
    s.append(('③ 第六幕【C-047 豁免】與第八幕【C-061 功能未實作】在 10_SPEC 各找得到', pf(bool(a) and bool(b)), J(len(a), len(b))))
    ins = {f: c['files'].get(f, git_show(f)).count('INSERT') for f in ACTS}
    s.append(('④ 走這幾幕的量表(sim7_act1~8)INSERT 命中 0', pf(sum(ins.values()) == 0), J(ins)))
    s.append(('⑤ 逐幕照表中紅向欄造破壞、該幕必紅', X, '走幕量表 sim7_act1~8 是 2026-08 的劇本(sim7_act4 / act7 檔頭標【已作廢 2026-10-12 … 歷史腳本,不再當回歸判準】),'
                                                    '其餘幕的期望值寫的是 ⑪ 非基準那一套;本節標題要求真畫面一格一格建(不得種資料)⇒ 沒有現行量表可借,第一、二幕的前置(真畫面建滿 18 分區)本批造不出來'))
    return s


def seg07():
    g = lambda c: j177(c)
    rows = [
        ('① 刪掉表中任一列 ⇒ ① 必紅', 'doc', [('spec', '| 三 | 兩版 EOLR | 改 60 版源頭欄 → 120 版沒跟著變 → **必紅** |\n', '', 1)], [1], None),
        ('① 任一列紅向格清空 ⇒ ① 必紅', 'doc', [('spec', '| 三 | 兩版 EOLR | 改 60 版源頭欄 → 120 版沒跟著變 → **必紅** |', '| 三 | 兩版 EOLR |  |', 1)], [1], None),
        ('② 幕數與計分數用其中一個推另一個 ⇒ 必判不合', 'gauge', {'derive': True}, [2], None),
        ('③ 10_SPEC 複本刪掉 C-047 豁免那一句 ⇒ ③ 必紅', 'doc', [('spec', 'C-047', 'C-O47', -1)], [3], None),
        ('③ 找不到而仍寫【有依據】⇒ 必判不合', 'cant', '量表照實量找得到 / 找不到,沒有【仍寫有依據】那一條路可破 ⇒ 造不上去', [3], None),
        ('④ 走幕量表任一支有種資料那一段(INSERT ≥ 1)⇒ ④ 必紅', 'cant', '基線本身不過,翻紅無從區分(基線 ④ 不合:sim7_act2.py 1 處(在一段訊息字串裡)、sim7_act8.py 1 處(E.qexec 那一句 SQL)INSERT 命中)', [4], None),
        ('⑤ 逐幕照表中紅向欄造破壞 ⇒ 該幕必紅', 'cant', '沒有現行的走幕量表(見子項 ⑤ 的實得),逐幕破壞無從量', [5], None),
    ]
    # ③ 那一道:C-047 全檔換掉(每一處都換;apply 的 cnt 要等於實際處數)
    n47 = L.DOCS0['spec'].count('C-047')
    rows[3] = (rows[3][0], 'doc', [('spec', 'C-047', 'C-O47', n47)], [3], None)
    daos, base = L.run_daos(g, rows)
    return daos, '自寫量表 j177(規格層 10_SPEC 記憶體複本;走幕量表 = repo 根 sim7_act1~8.py git show HEAD)'


# ───────────── 178 · §9-2 ─────────────
EXP_ROW = {'D3': (11, 0.366667), 'D4': (16.8, 0.56), 'D5': (16.8, 0.56), 'D6': (16.8, 0.56), 'D7': (16.8, 0.56), 'D8': (11, 0.366667), 'D9': (11, 0.366667),
           'S1': (11, 0.366667), 'S2': (11, 0.366667), 'S3': (11, 0.366667), 'S4': (30.8, 1.026667), 'A1': (11, 0.366667), 'A2': (11, 0.580556),
           'T1': (11, 0.580556), 'T2': (11, 0.580556), 'T3': (11, 0.580556), 'T4': (11, 0.580556), 'D1': (6.6, 0.22), 'D2': (5.5, 0.183333)}
POSTEXP = [4, 2.667, 2, 1.667, 1.333, 1, 0.667]
SIDE = {'cutting': (512.3, 17.076667), 'stitching': (63.8, 2.126667), 'assembly': (22, 0.947222), 'stf': (44, 2.322222)}
SIDE_TOT = {'CSA': 20.150556, 'C2B': 22.472778, '總標時': 642.1, 'PPH': 5.339794}
B92 = os.path.join(R.BOX, 'b18', 'spec92')
DUMP_AT = "        sheets = {seg: call('/api/model/%d/ie?eolr=%d&segment=%s' % (mid, EOLR, seg), ed) for seg in ('cutting', 'stitching', 'assembly', 'stf')}\n"
HOOK = ("\n\n@app.after_request\ndef _b18_92(resp):\n"
        "    try:\n"
        "        import re as _re\n"
        "        if _re.match(r'^/api/model/\\d+/ie$', request.path) and resp.mimetype == 'application/json':\n"
        "            d = _json.loads(resp.get_data())\n"
        "            seg = request.args.get('segment')\n"
        "%s\n"
        "            resp.set_data(_json.dumps(d))\n"
        "    except Exception:\n"
        "        pass\n"
        "    return resp\n")
ROWMUT = ("            for z in d.get('zones', []):\n"
          "                for r in z.get('rows', []):\n"
          "                    if (r.get('part_name') or r.get('process_name')) == %r:\n"
          "                        r[%r] = float(r.get(%r) or 0) + %r\n")
HOOKS = {
    'st': HOOK % (ROWMUT % ('S1', 'standard_time', 'standard_time', 0.01)),
    'th': HOOK % (ROWMUT % ('S2', 'theory_operators', 'theory_operators', 1e-5)),
    'round': HOOK % "            d['seg_mp'] = sum(round(float(z.get('zone_theory') or 0), 3) for z in d.get('zones', []))",
    'spider': HOOK % "            if seg == 'cutting': d['seg_mp'] = float(d.get('seg_mp') or 0) + 2",
    'stf30': HOOK % "            if seg == 'stf': d['seg_mp'] = float(d.get('seg_ie_sec') or 0) / 30.0",
}


def run92(tag, hook=None):
    """HEAD 樹複本 + verify_spec92.py 文字複本(只加一行落檔)→ 跑 → 讀落檔。"""
    dump = os.path.join(B92, '%s_sheets.json' % tag)
    if os.path.exists(dump) and os.path.getmtime(dump) > os.path.getmtime(__file__):
        return json.load(io.open(dump, encoding='utf-8')), '(沿用同一份量表碼的落檔)'
    t = R.tree('b18_92_%s' % tag)
    v = os.path.join(t, 'tools', 'verify_spec92.py')
    src = R.rd(v)
    nl = '\r\n' if '\r\n' in src else '\n'
    at = DUMP_AT.replace('\n', nl)
    assert src.count(at) == 1, 'verify_spec92.py 落檔插入點命中 %d' % src.count(at)
    src = src.replace(at, at + "        json.dump(sheets, open(os.environ['B18_DUMP'], 'w', encoding='utf-8'), ensure_ascii=False)" + nl)
    R.wr(v, src)
    made = '原樣'
    if hook:
        ap = os.path.join(t, 'flask_backend', 'app.py')
        R.wr(ap, R.rd(ap) + hook)
        made = 'app.py 檔尾追加:' + hook.strip()[:200]
    os.makedirs(B92, exist_ok=True)
    env = dict(os.environ, B18_DUMP=dump, TEMP=B92, TMP=B92, SMARTPN_TEST_OUT=B92, PYTHONIOENCODING='utf-8')
    r = subprocess.run([sys.executable, '-u', v], cwd=t, env=env, capture_output=True, encoding='utf-8', errors='replace', timeout=600)
    io.open(os.path.join(B92, '%s_out.txt' % tag), 'w', encoding='utf-8').write(r.stdout[-6000:] + '\n--stderr--\n' + r.stderr[-3000:])
    R.rmtree(t)
    if not os.path.exists(dump):
        raise AssertionError('verify_spec92 複本沒落檔(exit %s):%s' % (r.returncode, (r.stdout + r.stderr)[-300:]))
    return json.load(io.open(dump, encoding='utf-8')), made


def j178(c):
    sh, o, doc = c['d'], c['opt'], c['doc']
    tol = o.get('tol', 1e-6)
    eq = (lambda a, b: abs(a - b) <= tol) if o.get('st_tol') else (lambda a, b: abs(a - b) < 1e-9)
    s = []
    rows = {}
    for seg, d in sh.items():
        for z in d.get('zones', []):
            for r in z.get('rows', []):
                k = r.get('part_name') or r.get('process_name')
                rows[k] = (z['zone'], r.get('standard_time'), r.get('theory_operators'), z.get('zone_ie_sec'))
    bad, got, cut = [], {}, []
    for k, (st, th) in EXP_ROW.items():
        if k not in rows:
            bad.append((k, '系統沒有這一列'))
            continue
        z, sst, sth, zsec = rows[k]
        if z == '裁斷機':
            cut.append((k, sst, sth))
            continue
        sst = sst if sst is not None else zsec
        got[k] = (sst, sth)
        if sst is None or not eq(float(sst), st) or sth is None or abs(float(sth) - th) > tol:
            bad.append((k, sst, sth))
    s.append(('①a 逐列(裁斷機以外 17 列)標時與本節完全相等、理論人數 |差| ≤ 1e-6(本節表上未劃線的現值)', pf(not bad and len(got) == 17), J(bad[:6], len(got))))
    s.append(('①b 裁斷機 D1 / D2 逐列標時', X if all(x[1] is None for x in cut) else pf(all(x[1] is not None and eq(float(x[1]), EXP_ROW[x[0]][0]) for x in cut)),
              '系統回應裁斷機列不帶逐列標時(standard_time = None;verify_spec92 原註【裁斷機列不回逐列標時】)⇒ 逐列量不到:%s' % J(cut)))
    cz = next((z for z in sh['cutting']['zones'] if z['zone'] == '裁斷機'), {})
    post = [r.get('theory_operators') for r in cz.get('post_rows', [])] if cz.get('post_rows') else None
    s.append(('① post 七組理論人數 4/2.667/2/1.667/1.333/1/0.667(|差| ≤ 1e-6)', X if post is None else pf(all(abs(float(a) - b) <= tol for a, b in zip(post, POSTEXP))),
              '系統回應沒有逐組 post 理論人數欄(裁斷機分區只回分區合計)' if post is None else J(post)))
    two = []
    for seg, (sec, mp) in SIDE.items():
        two.append((seg, sh[seg].get('seg_ie_sec'), sh[seg].get('seg_mp'), eq(float(sh[seg]['seg_ie_sec']), sec) and abs(float(sh[seg]['seg_mp']) - mp) <= tol))
    csa = sum(float(sh[x]['seg_mp']) for x in ('cutting', 'stitching', 'assembly'))
    c2b = csa + float(sh['stf']['seg_mp'])
    tot = sum(float(sh[x]['seg_ie_sec']) for x in sh)
    t2 = [abs(csa - SIDE_TOT['CSA']) <= tol, abs(c2b - SIDE_TOT['C2B']) <= tol, eq(tot, SIDE_TOT['總標時']), abs(120.0 / c2b - SIDE_TOT['PPH']) <= tol]
    s.append(('② 四個頁籤合計 + CSA / C2B MP + 總標時 + PPH 兩條路(系統逐段 / 本節側算)相等', pf(all(x[3] for x in two) and all(t2) and not o.get('onepath')),
              J(two, [csa, c2b, tot, 120.0 / c2b], t2, '只算一條' if o.get('onepath') else '兩條')))
    s.append(('③ 13_GOLDEN C-060 段磁碟上找得到', pf(bool(re.search(r'(?m)^## ★C-060', doc['gold']))), ''))
    s92 = L.sec(doc['spec'], r'^## 9-2 第二幕期望值')
    s.append(('④ 【C-044 更正】/【C-060 全精度】原文不刪,逐處撈得到', pf(s92.count('★C-044 更正') >= 2 and s92.count('★C-060') >= 3), J(s92.count('★C-044 更正'), s92.count('★C-060'))))
    s.append(('判準口徑:標時零誤差、理論 / MP / PPH |差| ≤ 1e-6(不另訂)', pf(tol == 1e-6 and not o.get('st_tol')), J(tol, bool(o.get('st_tol')))))
    return s


def seg08():
    base, made0 = run92('base')
    rows = []
    for name, hk, idx in (('① 系統任一列標時差一個最小單位(S1 11 → 11.01)⇒ 標時逐格比必紅', 'st', [1]),
                          ('① 任一列理論人數差 > 1e-6(S2 +1e-5)⇒ 必紅', 'th', [1]),
                          ('② 退回【先取整再加總】(逐區三位小數再加)⇒ 兩條路不相等必紅', 'round', [4]),
                          ('③ 退回舊口徑:水蜘蛛算進理論人數合計 ⇒ 必紅', 'spider', [4]),
                          ('③ 退回舊口徑:STF 用除數 30 ⇒ 必紅', 'stf30', [4])):
        rows.append((name, hk, idx))
    out = []
    bctx = {'d': base, 'files': {}, 'doc': dict(L.DOCS0), 'opt': {}}
    b = R.run(lambda: (j178(bctx), ''))
    for name, hk, idx in rows:
        i0 = [i - 1 for i in idx]
        if b[0] is None or any(b[0][i][1] != P for i in i0):
            out.append(R.cant(name, hk, '基線本身不過,翻紅無從區分(基線 %s)' % ([(i + 1, b[0][i][1], b[0][i][2][:300]) for i in i0] if b[0] else b[1])))
            continue
        try:
            sh, made = run92(hk, HOOKS[hk])
        except AssertionError as e:
            out.append(R.cant(name, hk, str(e)))
            continue
        c = {'d': sh, 'files': {}, 'doc': dict(L.DOCS0), 'opt': {}}
        out.append(R.dao(name, 'verify_spec92 複本 + 系統破壞', b, R.run(lambda: (j178(c), '')), i0, made))
    for name, kind, arg, idx in (('② 只算一條路 ⇒ 必判證不出 C-060 那個病', 'gauge', {'onepath': True}, [4]),
                                 ('④ 13_GOLDEN 的 C-060 段沙盒拿掉 ⇒ ③ 必紅', 'doc', [('gold', '## ★C-060', '## ★C-O60', 1)], [5]),
                                 ('⑤ 刪掉任一處【C-044 更正】舊值 ⇒ ④ 必紅', 'doc', [('spec', '★C-044 更正(原 583.2 / 21.44 含同材共裁 D10 的 12.1 / 0.403)', '', 1)], [6]),
                                 ('⑥ 判準放寬成 |差| ≤ 1e-3 ⇒ 必判不合', 'gauge', {'tol': 1e-3}, [7]),
                                 ('⑥ 標時改成容許誤差 ⇒ 必判不合', 'gauge', {'st_tol': True}, [7])):
        i0 = [i - 1 for i in idx]
        if b[0] is None or any(b[0][i][1] != P for i in i0):
            out.append(R.cant(name, kind, '基線本身不過,翻紅無從區分(基線 %s)' % ([(i + 1, b[0][i][1], b[0][i][2][:300]) for i in i0] if b[0] else b[1])))
            continue
        try:
            c, made = L.apply(bctx, kind, arg)
        except AssertionError as e:
            out.append(R.cant(name, kind, str(e)))
            continue
        out.append(R.dao(name, kind, b, R.run(lambda: (j178(c), '')), i0, made))
    return out, '量表 = tools\\verify_spec92.py 文字複本(HEAD 樹複本、沙盒臨時庫、隔離 serve.py;只加一行把系統讀回的四個頁籤落檔)+ 自寫判準 j178(期望值 = 本節表上未劃線的現值、側算 = 【新·依資料頁籤】那一塊);基線 verify_spec92 自己的判定見 9_待刪 spec92\\base_out.txt'


# ───────────── 179 · §9-3 ─────────────
def j179(c):
    doc, o = c['doc'], c['opt']
    s = [('① 那張表恰 11 列逐列真畫面走一次、期望連鎖逐格相同', X, '真畫面逐列走 11 項沒有現行量表(sim7_act4.py 檔頭標【已作廢 2026-10-12 … 歷史腳本,不再當回歸判準】;§9-1 標題要求不得種資料、前置要第一、二幕真畫面建滿)⇒ 本批造不出前置'),
         ('② 不該動的四項(第 4 / 9 / 10 / 11 項)逐項量沒動', X, '同 ①:要真畫面走那一幕')]
    s93 = L.sec(doc['spec'], r'^## 9-3 第四幕聯動')
    r6 = [l for l in s93.split('\n') if l.startswith('| 6 |')]
    rec = not o.get('pick')
    s.append(('③ 第 6 項兩值都涵蓋(依當時所在版本)、量表先記這一趟在哪一版、不挑一個數當答案', pf(len(r6) == 1 and '依當時所在版本' in r6[0] and rec), J(len(r6), rec)))
    g = doc['gold']
    s.append(('③ 那兩個原值一個都不改(13_GOLDEN【理論人數 0.6(EOLR 60 版)不動】/【EOLR 120 版為 1.2】)', pf('理論人數 0.6(EOLR 60 版)不動' in g and 'EOLR 120 版為 1.2' in g), ''))
    return s


def seg09():
    rows = [
        ('① 表中任一項連鎖斷一格 / 少走任一列 ⇒ 該項必紅 / 不算數', 'cant', '基線本身量不到(子項 ① 跑不了:沒有現行真畫面量表)', [1], None),
        ('② 不該動的四項各一種破壞 / 只量有動的那一半 ⇒ 必紅 / 等於沒量', 'cant', '基線本身量不到(子項 ② 跑不了)', [2], None),
        ('③ 改 D1 實際人數讓理論人數跟著變 ⇒ 必紅', 'cant', '要真畫面走第 6 項(子項 ① 同因)⇒ 量不到', [1], None),
        ('③ 沒先記這一趟在哪一版就挑 0.6 / 1.2 其一當答案 ⇒ 必判不合', 'gauge', {'pick': True}, [3], None),
        ('③ 改動那兩個原值任一個 ⇒ 必紅', 'doc', [('gold', 'EOLR 120 版為 1.2', 'EOLR 120 版為 1.3', 1)], [4], None),
        ('④ 第 8 項存檔重開頁任一格漂移 ⇒ 必紅', 'cant', '基線本身量不到(子項 ① 跑不了)', [1], None),
    ]
    daos, base = L.run_daos(j179, rows)
    return daos, '自寫量表 j179(規格層;真畫面 11 項量不到)'


# ───────────── 180 · §9-4 ─────────────
HB = os.path.join(R.BOX, 'b18', 'http')
STACK = re.compile(r'Traceback|File "|Error:|Exception|\bline \d+')


def hload(v):
    p = os.path.join(HB, v, 'b18_http.json')
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def j180(c):
    d = c['d']
    s = [('7-1 標時填 0 生產目標顯示【—】', X, '生產目標欄 §9-2 依 C-505 已整欄移除 ⇒ 無格可量;紅向欄逐字【要中樞裁 7-1 改看哪一格;裁前照原文判 ⇒ 母體不成立、不得判過】')]
    a = d['7-2']
    s.append(('7-2 必填未填送審被擋並指名哪一格', pf(a['送審 http'] != 200 and not a['ok'] and bool(a.get('missing')) and a['pending 前→後'][0] == a['pending 前→後'][1]), J(a['送審 http'], a['ok'], a['pending 前→後'])))
    r = d['7-3']['各輸入']
    ok3 = all(x['http'] >= 400 and x['ok'] is False and x['前'] == x['後'] and x['error'] and not STACK.search(x['error']) for x in r)
    s.append(('7-3 負數 / 文字 / 全形數字 / 超長字串被擋、訊息人看得懂、非堆疊(回頭查庫那一道沒變)', pf(ok3), J([(x['輸入'], x['http'], (x['error'] or '')[:60], x['前'] == x['後']) for x in r])))
    s.append(('7-4 兩個 editor 同改一列 → 409、不互相覆蓋', X, '沙盒帳號(lc_acceptance.USERS)只有一個 editor ⇒ 造不出【兩個 editor】'))
    s.append(('7-5 存檔中途斷線(fault_at=N)DB 0 列變動', X, 'fault_at 只在 ATLAS_ALLOW_FAULT_INJECT=1 時認(app.py 第 3721 行起),沙盒站 lc_acceptance.Srv 起站時把這個變數拿掉 ⇒ 造不出中途斷線'))
    s.append(('7-6 切越文後欄位標題 / 工序名 / 機種名 / 對話框 / 錯誤訊息全越文', X, '要真畫面切語言逐處看;本批探針沒有這一趟(執行端沒量,不是量不到 —— 下一輪可補)'))
    s.append(('7-7 連點兩次存檔只寫一次', X, '要真畫面連點;本批探針沒有這一趟(執行端沒量,不是量不到 —— 下一輪可補)'))
    e = d['7-8']['editor 對鎖定版存檔']
    s.append(('7-8 另一 session 鎖定後 editor 存檔 → 409、DB 值沒變', pf(bool(e) and e['http'] == 409 and [e['前']] == e['後'] and d['7-8']['審核通過 review_id'] is not None), J(e)))
    return s


def seg10():
    base = hload('base')
    if base is None or '錯' in base:
        return [R.cant('全部', '', 'HTTP 探針 base 沒落檔或崩:%s' % (base or {}).get('錯'))], ''
    bc = {'d': base, 'files': {}, 'doc': {}, 'opt': {}}
    b = R.run(lambda: (j180(bc), ''))
    out = [R.cant('7-1 沙盒讓標時填 0 時那一格顯示 0 / Infinity / NaN / 拋錯 ⇒ 必紅', '', '基線本身不過(母體不成立:生產目標欄已整欄移除;紅向欄逐字要中樞裁)')]
    for name, var, idx in (('7-2 讓必填未填也送得出去 / 擋了但沒指名 ⇒ 必紅', None, [2]),
                           ('7-3 負數被存進去 ⇒ 必紅', 'v180_neg', [3]),
                           ('7-3 訊息是堆疊(Traceback / 例外類別名)⇒ 必紅', 'v180_stack', [3]),
                           ('7-8 另一 session 鎖定後 editor 存檔回 200、DB 值變了 ⇒ 必紅', 'v180_lock', [8])):
        i0 = [i - 1 for i in idx]
        if b[0] is None or any(b[0][i][1] != P for i in i0):
            out.append(R.cant(name, var or '', '基線本身不過,翻紅無從區分(基線 %s)' % [(i + 1, b[0][i][1], b[0][i][2][:300]) for i in i0]))
            continue
        d = hload(var)
        if d is None or '錯' in d:
            out.append(R.cant(name, var, '變體沒落檔或崩:%s' % (d or {}).get('錯')))
            continue
        made = json.load(io.open(os.path.join(HB, var, 'variant.json'), encoding='utf-8'))['造上去']
        c = {'d': d, 'files': {}, 'doc': {}, 'opt': {}}
        out.append(R.dao(name, 'HTTP 探針變體', b, R.run(lambda: (j180(c), '')), i0, made[:300]))
    for name, why in (('7-4 拿掉 base_row_version 比對 ⇒ 後者蓋掉前者 ⇒ 必紅', '基線本身量不到(只有一個 editor 帳號)'),
                      ('7-5 fault_at 中途斷線後 DB 有變動 ⇒ 必紅;沒先證 fault_at 真的觸發 ⇒ 不算數', '基線本身量不到(沙盒站不認 fault_at)'),
                      ('7-6 切越文後任一處仍是中文 ⇒ 必紅', '基線本身沒量(本批探針沒有切越文那一趟)'),
                      ('7-7 拿掉連點防護 ⇒ 連點兩次 DB 兩筆 ⇒ 必紅', '基線本身沒量(本批探針沒有連點那一趟)'),
                      ('任一項只量畫面不回頭查 DB ⇒ 必判不算數', '量表 7-3 / 7-8 每一案都回頭查庫那一道;7-4 / 7-5 / 7-7 基線量不到 ⇒ 這一道沒有可破的【只量畫面】那一條路')):
        out.append(R.cant(name, '', why))
    return out, '自寫量表 j180 + HTTP 探針 tools\\redrun_b18_http.py(base + 3 變體,沙盒站 5419)'


SEGS = {7: (seg07, False), 8: (seg08, False), 9: (seg09, False), 10: (seg10, False)}
