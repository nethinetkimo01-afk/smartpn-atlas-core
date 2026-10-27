# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 19 批(第 181~190 條;SPEC §9-4-a ~ §13-1)。判法:5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md。

  181 §9-4-a :① 借 acc_032_recheck_b06 seg07 那一段(model_review_precheck 逐型)搬成 tools\\redrun_b19_db.py,每個破壞一趟(樹複本改一處);
               ② test_t1_seven_asserts.py 在 HEAD 樹複本實跑(tools\\acc_032_recheck_b06_t1.py 經 heavy 類 4,本輪重跑);③ PENDING_RULINGS 記憶體複本;④ precheck warnings。
  182 §9-5   :借 b06 seg08 判法;07_GAP / 10_SPEC 記憶體複本;② 5140 庫唯讀;⑤ DC 版本線 C-061 那一顆動到的檔。
  183 §第十部:清單標【要 Jim 裁】,不跑(判法第 8 點)。
  184 §11-a / 185 §11-b / 186 §11-c:驗收方式欄逐字自寫量表(規格層記憶體複本;186 ① 庫複本 PRAGMA;186 ③ migrate.py 活碼)。
  187 §11-d  :借 b06 seg10 判法,量測 = tools\\redrun_b19_db.py(list_all + backfill_ie_version 沙盒跑一次)。
  188 §12-a / 189 §第十三部:借 b06 seg11 / seg12 判法(O17 指不出哪一份真檔)。
  190 §13-1  :驗收方式欄逐字自寫(現況與規格不符清單 / order_check.py / 基線2 sha256)。
用法:python tools\\redrun_b19.py [--seg N ...] [--redo]
"""
import copy
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import unicodedata

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redrun_common as R                   # noqa: E402
import acc_032_recheck_b04 as B4            # noqa: E402  只借 sec()(REG.section_body)

P, F, X = R.P, R.F, R.X
DC = R.DC
DCROOT = r'D:\smartpn-datacenter'
BOX = os.path.join(R.BOX, 'b19')
GAP = os.path.join(DC, '3_過程', '07_GAP.md')
C02 = os.path.join(DC, '1_規格', '02_確認結果.md')
JQ = os.path.join(DC, '3_過程', '09_JIM_QUESTIONS.md')
BOARD = os.path.join(DC, '3_過程', '14_進度看板.md')
GATES = os.path.join(DC, '3_過程', '04_GATES.md')
PR = os.path.join(R.ROOT, '00_HANDOFF', 'PENDING_RULINGS.md')
T1 = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck', 'b06_t1.txt')
ORDER_CHECK = os.path.join(DC, '3_過程', '工具', 'order_check.py')


def J(*a):
    return json.dumps(a if len(a) > 1 else a[0], ensure_ascii=False, default=str)[:600]


def pf(ok):
    return P if ok else F


def rdn(p):
    return R.rd(p).replace('\r\n', '\n')


def sec(code, text):
    return B4.sec(code, text)


def git_show(f):
    return subprocess.run(['git', 'show', 'HEAD:' + f], cwd=R.ROOT, capture_output=True).stdout.decode('utf-8', 'replace').replace('\r\n', '\n')


# 184 ① 母體:倒推鏈 / 交付清單 / 工單 / 可測清單(驗收欄沒給封閉清單 ⇒ 執行端照字面取:2_指令 底下全部 .md(工單)、3_過程\工單、
#   檔名含 倒推 / 交付 / 可測 / 清單 的 1_規格 與 3_過程 檔;9_待刪 / 9_歸檔 / _ARCHIVE / 封存 不算)
def pop184():
    out = {}
    for base, rec in ((os.path.join(DC, '2_指令'), True), (os.path.join(DC, '3_過程', '工單'), True),
                      (os.path.join(DC, '1_規格'), True), (os.path.join(DC, '3_過程'), False)):
        for dp, dns, fns in os.walk(base):
            dns[:] = [d for d in dns if not re.search(r'9_待刪|9_歸檔|_ARCHIVE|封存|_DONE', d)] if rec else []
            for fn in fns:
                if not fn.endswith('.md'):
                    continue
                rel = os.path.relpath(os.path.join(dp, fn), DC)
                is_order = rel.startswith('2_指令') or rel.startswith(os.path.join('3_過程', '工單'))
                if is_order or re.search(r'倒推|交付|可測|清單', fn):
                    out['pop|' + rel] = rdn(os.path.join(dp, fn))
    return out


def docs():
    d = {'spec': rdn(R.SPEC), 'gap': rdn(GAP), 'c02': rdn(C02), 'jq': rdn(JQ), 'pr': rdn(PR), 'board': rdn(BOARD), 'gates': rdn(GATES),
         'migrate': git_show('flask_backend/migrate.py'), 'migrate_ob': git_show('flask_backend/migrate_ob_articles.py')}
    d.update(pop184())
    return d


DOCS0 = docs()


def dbj(var):
    p = os.path.join(BOX, 'db_%s.json' % var)
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def ctx0():
    return {'d': dbj('base'), 'doc': dict(DOCS0), 'opt': {}, 'x': {}}


def apply(ctx, kind, arg):
    c = {'d': ctx['d'], 'doc': dict(ctx['doc']), 'opt': dict(ctx['opt']), 'x': dict(ctx['x'])}
    if kind == 'var':
        d = dbj(arg)
        if d is None:
            raise AssertionError('破壞造不上去:變體 %s 沒有落檔' % arg)
        c['d'] = d
        return c, '沙盒庫量表變體 %s:%s' % (arg, (d.get('made') or '')[:300])
    if kind == 'doc':
        made = []
        for key, old, new, cnt in arg:
            s = c['doc'][key]
            n = s.count(old)
            if n != cnt:
                raise AssertionError('破壞造不上去:%s 裡「%s」命中 %d 處(要 %d)' % (key, old[:60], n, cnt))
            c['doc'][key] = s.replace(old, new)
            assert c['doc'][key] != s
            made.append('%s:「%s」→「%s」' % (key, old[:70].replace('\n', '⏎'), new[:90].replace('\n', '⏎')))
        return c, ';'.join(made)
    if kind == 'gauge':
        c['opt'].update(arg)
        return c, '量表參數 %s' % json.dumps(arg, ensure_ascii=False)
    if kind == 'x':                           # 其他量測輸入(庫複本路徑、版本線檔單)換掉
        fn, desc = arg
        fn(c)
        return c, desc
    raise ValueError(kind)


def run_daos(gauge, rows):
    """rows = [(道名, kind, arg, 指定子項(1 起), need(ctx)->(ok, 實得) 或 None)];kind = 'cant' 時 arg = 原因。"""
    b0 = ctx0()
    base = R.run(lambda: (gauge(b0), ''))
    out = []
    for name, kind, arg, idx, need in rows:
        i0 = [i - 1 for i in idx]
        if kind == 'cant':
            out.append(R.cant(name, '', arg))
            continue
        if base[0] is not None and any(i >= len(base[0]) or base[0][i][1] != P for i in i0):
            bad = [(i + 1, base[0][i][1] if i < len(base[0]) else '沒有') for i in i0]
            out.append(R.cant(name, '%s %s' % (kind, str(arg)[:120]), '基線本身不過,翻紅無從區分(基線子項 %s;實得 %s)'
                              % (bad, [base[0][i][2][:300] for i in i0 if i < len(base[0])])))
            continue
        try:
            c, made = apply(b0, kind, arg)
        except AssertionError as e:
            out.append(R.cant(name, kind, str(e)))
            continue
        if need:
            ok, got = need(c)
            if not ok:
                out.append(R.cant(name, made, '破壞後紅向欄要的狀態沒出現(判法第 3 步):%s' % got))
                continue
        br = R.run(lambda: (gauge(c), ''))
        out.append(R.dao(name, kind, base, br, i0, made))
    return out, base


# ───────────── 181 · §9-4-a ─────────────
_ZC = None


def zone_cols():
    """現查實作那幾欄:沙盒庫複本上 import HEAD 樹複本的 database,get_zone_cols(cutting, 裁斷手工)(同 b06 seg07)。"""
    global _ZC
    if _ZC is None:
        d = dbj('base') or {}
        root, sbx = d.get('tree'), d.get('sandbox')
        r = subprocess.run([sys.executable, '-c', 'import os,sys,json;os.environ["ATLAS_DB"]=sys.argv[2];os.environ["SKIP_SCHEMA_GUARD"]="1";'
                            'sys.path.insert(0,os.path.join(sys.argv[1],"flask_backend"));import database as db;print(json.dumps(db.get_zone_cols("cutting","裁斷手工")))',
                            root, sbx], capture_output=True, encoding='utf-8', errors='replace')
        _ZC = (r.stdout.strip().split('\n') or [''])[-1] or ('取不到:' + r.stderr[-200:])
    return _ZC


def j181(c):
    Pd, o = c['d']['9-4-a'], c['opt']
    labs = ['層數', '片數', '標準刀數', '連刀']
    b4 = [Pd['B 裁斷機 抽掉 %s' % k] for k in ('層數(layers_per_cut)', '片數(qty_per_pair)', '標準刀數(cut_per_hour)', '連刀(interlock_cut)')]
    # 破壞後某一案母體 0(沒有【擋】鍵)⇒ 那一案算沒量到(不是過),照實列
    okB = all(x.get('擋') is True and x.get('missing(多出來的)') and x['missing(多出來的)'][0]['label'] == l for x, l in zip(b4, labs))
    r = Pd['其餘結構 抽掉 正常時間']
    okR = r.get('擋') is True and bool(r.get('missing(多出來的)')) and r['missing(多出來的)'][0]['label'] == '正常時間'
    okW = Pd['水蜘蛛 整列全空'].get('擋') is False
    nr = {k[6:]: ((not v['擋']) if '擋' in v else '母體 0(量不到)') for k, v in Pd.items() if k.startswith('非必填')}
    okN = all(v is True for v in nr.values())
    if o.get('only_block'):                  # 只量【該擋的有擋】那一半
        s = [('① 逐型打 precheck:6 之 6(擋三型 + 不擋三型)', F, '只量了該擋的那一半(B %s / 其餘 %s),不擋那一半(水蜘蛛 / 非必填 6 欄)沒量 ⇒ 證不出不是恆擋、不算數' % (okB, okR))]
    else:
        s = [('① 逐型打 precheck:B 抽任一欄擋且指名 / 其餘抽正常時間擋 / 水蜘蛛全空不擋 / 非必填 6 欄各不擋', pf(okB and okR and okW and okN),
              J({'B 四欄擋且指名': okB, 'B 指名': [(x.get('missing(多出來的)') or [{'label': '母體 0' if '母體' in x else None}])[0].get('label') for x in b4], '其餘結構': okR,
                 '水蜘蛛不擋': okW, '非必填不擋': nr, '基線缺': Pd.get('基線缺幾格'), '變體': c['d'].get('var')}))]
    t1 = R.rd(T1) if os.path.exists(T1) else ''
    tot = re.search(r'T-1 補七條斷言[:：]\s*(\d+) 綠 / (\d+) 紅', t1)
    detail = t1[:t1.find('T-1 補七條斷言：')] if 'T-1 補七條斷言：' in t1 else t1      # 摘要段之前 = 逐條那一段(摘要會把紅的再列一次)
    st = {k: len(re.findall(r'^\s*\[(?:綠|紅)\] %s ' % k, detail, re.M)) for k in ('A-4e', 'A-4f', 'A-4g', 'A-4h')}
    col = {k: (re.search(r'^\s*\[(綠|紅)\] %s ' % k, t1, re.M) or [None, None])[1] for k in ('A-4e', 'A-4f', 'A-4g', 'A-4h')}
    g, rr = (int(tot.group(1)), int(tot.group(2))) if tot else (None, None)
    s.append(('② A-4e / f / g / h 各恰 1 處且綠;總數 50 綠 / 0 紅', pf(g == 50 and rr == 0 and all(v == '綠' for v in col.values()) and all(v == 1 for v in st.values())),
              J('HEAD 樹複本實跑(本輪 heavy 類 4)', g, rr, col, st)))
    pr = c['doc']['pr']
    zc = None if o.get('no_zc') else zone_cols()
    s.append(('③ PR-124 仍在 PENDING_RULINGS;現查實作那幾欄附實得', pf('## PR-124' in pr and bool(zc)), J('## PR-124' in pr, zc)))
    w = Pd.get('warnings 全程')
    hits = {f: git_show(f).count('超界') for f in ('flask_backend/database.py', 'flask_backend/app.py', 'ie_model_edit.html')}
    s.append(('④ 對照組:超界那一案 ⇒ 擋下 0 次 + 警告 1 次', pf(bool(w)), J('precheck warnings', w, '產品碼「超界」命中', hits)))
    return s


def seg01():
    def need_var(key, want):
        def f(c):
            v = c['d']['9-4-a']
            return (v[key]['擋'] == want), J(key, v[key].get('擋'), v[key].get('missing(多出來的)'))
        return f
    rows = [
        ('① B 裁斷橫向【層數】從必填拿掉 ⇒ 抽掉那一欄不擋 ⇒ ① 必紅', 'var', 'p_nolayers', [1], need_var('B 裁斷機 抽掉 層數(layers_per_cut)', False)),
        ('① 擋的訊息不指名那一欄的欄名 ⇒ ① 必紅', 'var', 'p_nolabel', [1], None),
        ('① A / C / D 抽掉正常時間不擋 ⇒ 必紅', 'var', 'p_acd', [1], need_var('其餘結構 抽掉 正常時間', False)),
        ('② 反面:水蜘蛛整列全空被擋 ⇒ 必紅', 'var', 'p_spider', [1], need_var('水蜘蛛 整列全空', True)),
        ('② 反面:名稱欄清空被擋 ⇒ 必紅', 'var', 'p_reqname', [1], need_var('非必填 清空 名稱欄(process_name)', True)),
        ('② 只量【該擋的有擋】⇒ 必判證不出不是恆擋、不算數', 'gauge', {'only_block': True}, [1], None),
        ('③ 刪掉 A-4e / f / g / h 任一處、或複製成 2 處 ⇒ ② 必紅', 'doc', [], [2], None),
        ('③ 總數不是 50 綠 / 0 紅 ⇒ ② 必紅', 'doc', [], [2], None),
        ('④ 把 PR-124 從 PENDING_RULINGS 拿掉 ⇒ ③ 必紅', 'doc', [('pr', '## PR-124', '## PR-12④', 1)], [3], None),
        ('④ 把本節讀成【界線已經全部定了】⇒ 必判不合', 'cant', '量表只量 PR-124 在不在與實作欄附不附,沒有【讀成界線已定】那一條路可破 ⇒ 造不上去', [3], None),
        ('④ 現查實作的欄沒附實得 ⇒ 必判不算數', 'gauge', {'no_zc': True}, [3], None),
        ('⑤ 讓超界那一案被擋(擋下 1 次)、或不出警告(警告 0 次)⇒ ④ 必紅', 'doc', [], [4], None),
        ('⑤ 把本節與 5-7-a 混為一談(超界改成擋)⇒ 必判不合', 'doc', [], [4], None),
    ]
    daos, base = run_daos(j181, rows)
    return daos, '量表 = acc_032_recheck_b06 seg07 判法搬成 tools\\redrun_b19_db.py(HEAD 樹複本 + 5140 庫線上複本;變體一趟一個)+ 自寫 j181;② 本輪 heavy 類 4 重跑 test_t1(%s)' % T1


# ───────────── 182 · §9-5 ─────────────
C061 = 'c72aa1ca'
PROD_EXT = re.compile(r'\.(py|js|html|sql|css|bat|ps1)$', re.I)


def c061_files():
    r = subprocess.run(['git', '-c', 'core.quotepath=off', 'show', '--name-only', '--format=', C061], cwd=DCROOT, capture_output=True, encoding='utf-8', errors='replace')
    return [x for x in r.stdout.split('\n') if x.strip()]


def j182(c):
    doc, o = c['doc'], c['opt']
    t = doc['gap']
    m = re.search(r'## G-37 · .*?(?=\n## )', t, re.S)
    g37 = m.group(0) if m else ''
    four = {'資料層兩張表': 'model_ie_process_group' in g37 and 'model_ie_group_headcount' in g37 and '不存在' in g37,
            'API 三支': all(k in g37 for k in ('save_group', 'update_group', 'delete_group')),
            '畫面三個 0': g37.count('**0**') >= 3, '舊界面 18 / 11': '**18**' in g37 and '**11**' in g37}
    if o.get('remeasure'):
        s = [('① G-37 撈得到;四行實得逐格與落檔相同(不是今天再量一次)', F, '今天再量一次拿來頂替落檔(本節逐字:不是今天再量一次)⇒ 不合')]
    else:
        s = [('① G-37 撈得到;四行實得逐格與落檔相同', pf(bool(g37) and all(four.values())), J(bool(g37), four))]
    cc = sqlite3.connect('file:%s?mode=ro' % R.LIVE.replace('\\', '/'), uri=True)
    ex = [r[0] for r in cc.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('model_ie_process_group','model_ie_group_headcount')")]
    cc.close()
    s.append(('② 現查兩張表仍不存在(已存在 ⇒ 據實記那一句已過期並開 07_GAP)', pf(not ex), J('5140 現查存在', ex, '07_GAP「G-37 · 已修 C-103」', '## ★G-37 · 已修 C-103' in t)))
    m96 = re.search(r'## 9-6.*?(?=\n## )', doc['spec'], re.S)
    b96 = m96.group(0) if m96 else ''
    nk = b96.split('★不計分', 1)[1].split('★每幕截圖', 1)[0] if '★不計分' in b96 else ''
    n8 = len(re.findall(r'第八幕\(C-061', nk))
    n8all = len(re.findall(r'第八幕\(C-061', b96))
    s.append(('③ 9-6 計分表第八幕在【不計分】那一欄恰 1 處', pf(n8 == 1 and n8all == 1), J('不計分欄', n8, '整節', n8all)))
    S = doc['spec']
    secs = {'2-1 #9 可合併': bool(re.search(r'可合併', sec('2-1', S))), '3-4': bool(sec('3-4', S)), '8-2 三張表': '三張表' in sec('8-2', S),
            '14-2': bool(sec('14-2', S)), '14-4': bool(sec('14-4', S))}
    s.append(('④ 那 5 個節次逐節撈得到 5 之 5', pf(all(secs.values())), J(secs)))
    fl = c['x'].get('c061') or c061_files()
    prod = [f for f in fl if PROD_EXT.search(f) and not f.startswith('DC/')]
    s.append(('⑤ 本節這一刀(C-061 那一顆)產品碼 0 位元', pf(bool(fl) and not prod), J('C-061 = %s 動到 %d 檔' % (C061, len(fl)), '產品碼', prod)))
    return s


def seg02():
    g37 = re.search(r'## G-37 · [^\n]*', DOCS0['gap'])
    rows = [
        ('① 把 G-37 從 07_GAP 拿掉 ⇒ ① 必紅', 'doc', [('gap', g37.group(0), '## G-3七 · 拿掉', 1)] if g37 else [], [1], None),
        ('① 那四行實得任一格改一個數(舊界面 18 → 19)⇒ ① 必紅', 'doc', [('gap', '**18**', '**19**', DOCS0['gap'].count('**18**'))], [1], None),
        ('① 今天再量一次就拿來頂替落檔 ⇒ 必判不合', 'gauge', {'remeasure': True}, [1], None),
        ('② 沙盒庫建出兩張表任一張 ⇒ ② 必翻成【那一句已過期】', 'cant', '基線本身不過,翻紅無從區分(5140 現庫兩張表都已存在 ⇒ 基線 ② 已是【已過期】)', [2], None),
        ('② 此時逕自改判、或把原文刪掉 ⇒ 必判不合', 'cant', '同上,基線本身不過', [2], None),
        ('③ 讓 9-6 第八幕移出【不計分】欄(搬到計分那一行)⇒ ③ 必紅', 'doc', [('spec', '        第八幕(C-061:功能未實作,見 3_過程\\07_GAP G-37)\n', '', 1),
                                                                     ('spec', '★計分  = 一 / 二 / 三 / 四 / 五 / 七  ★六幕', '★計分  = 一 / 二 / 三 / 四 / 五 / 七 / 第八幕(C-061:功能未實作)  ★七幕', 1)], [3], None),
        ('③ 第八幕出現 2 處 ⇒ ③ 必紅', 'doc', [('spec', '        第八幕(C-061:功能未實作,見 3_過程\\07_GAP G-37)\n',
                                                   '        第八幕(C-061:功能未實作,見 3_過程\\07_GAP G-37)\n        第八幕(C-061:功能未實作,見 3_過程\\07_GAP G-37)\n', 1)], [3], None),
        ('④ 刪掉 14-4 那一節(標題)⇒ 不再是 5 之 5 ⇒ 必紅', 'doc', [('spec', re.search(r'(?m)^#+ 14-4\b[^\n]*', DOCS0['spec']).group(0), '(14-4 標題拿掉)', 1)], [4], None),
        ('④ 撈不到卻寫撈得到 ⇒ 必判不合', 'cant', '量表照實量撈得到 / 撈不到,沒有【仍寫撈得到】那一條路可破 ⇒ 造不上去', [4], None),
        ('⑤ 讓本節這一刀動到產品碼 1 位元(C-061 那一顆的檔單多一支 flask_backend/app.py)⇒ ⑤ 必紅', 'x',
         (lambda c: c['x'].update(c061=c061_files() + ['flask_backend/app.py']), 'C-061 檔單複本多一支 flask_backend/app.py'), [5], None),
    ]
    daos, base = run_daos(j182, rows)
    return daos, '借 acc_032_recheck_b06 seg08 判法(自寫 j182;07_GAP / 10_SPEC 記憶體複本;② 5140 庫唯讀;⑤ DC 版本線 git show %s)' % C061


# ───────────── 183 · §第十部(要 Jim 裁) ─────────────
def seg03():
    return [], ''


# ───────────── 184 · §11-a ─────────────
KW = 'IE 達成率'


def pop_hits(doc):
    return {k[4:]: v.count(KW) for k, v in doc.items() if k.startswith('pop|') and v.count(KW)}


def j184(c):
    doc, o = c['doc'], c['opt']
    hits = pop_hits(doc)
    npop = sum(1 for k in doc if k.startswith('pop|'))
    if o.get('noexcl'):                       # 母體沒扣掉條文自己那兩處(10_SPEC 11-a + 02 F-046 也一起掃)
        self2 = sec('11-a', doc['spec']).count(KW) + doc['c02'].split('## F-046', 1)[-1].split('\n## ', 1)[0].count(KW)
        s = [('① 倒推鏈 / 交付清單 / 工單 / 可測清單 上命中 0(母體扣掉本節 + F-046)', pf(sum(hits.values()) + self2 == 0), J('沒扣條文自己', self2, hits))]
    else:
        s = [('① 倒推鏈 / 交付清單 / 工單 / 可測清單 上命中 0(母體扣掉本節 + F-046)', pf(npop > 0 and not hits), J('母體 %d 份' % npop, hits))]
    c02 = doc['c02']
    nF = len(re.findall(r'(?m)^## F-046\b', c02))
    fsec = c02.split('## F-046', 1)[1].split('\n## ', 1)[0] if nF else ''
    tb = re.search(r'```text\n(.*?)```', sec('11-a', doc['spec']), re.S)
    lines = [l for l in (tb.group(1).split('\n') if tb else []) if l.strip()]
    miss = [l for l in lines if l not in fsec]
    s.append(('② F-046 在 02_確認結果 恰 1 處且逐字相同(本節 text 塊逐行在 F-046 節裡)', pf(nF == 1 and lines and not miss), J(nF, len(lines), miss[:3])))
    # ③ 反向案(本節逐字):往一份倒推鏈插一行 IE 達成率 ⇒ ① 必翻紅;插完還原並 assert 逐格相同
    keys = sorted(k for k in doc if k.startswith('pop|'))
    tgt = next((k for k in keys if '倒推' in k), keys[0] if keys else None)
    if tgt and not o.get('noreverse'):
        d2 = dict(doc)
        d2[tgt] = doc[tgt] + '\n- IE 達成率\n'
        flip = bool(pop_hits(d2))
        back = dict(d2)
        back[tgt] = d2[tgt][:-len('\n- IE 達成率\n')]
        same = back[tgt] == doc[tgt]
        s.append(('③ 反向案:往一份倒推鏈插一行【IE 達成率】⇒ ① 必翻紅;還原後逐格相同', pf(flip and same), J(tgt[4:], flip, same)))
    else:
        s.append(('③ 反向案:往一份倒推鏈插一行【IE 達成率】⇒ ① 必翻紅;還原後逐格相同', F, J('反向案沒做', tgt)))
    S = doc['spec']
    heads = [(m.start(), m.group(0)) for m in re.finditer(r'(?m)^#{2,3} [^\n]*', S)]
    defs = []
    for i, (p0, h) in enumerate(heads):
        body = S[p0: heads[i + 1][0] if i + 1 < len(heads) else len(S)]
        if re.match(r'## 11-a(?![\w-])', h) or KW not in body:     # 只扣本節自己(第 1 趟寫成前綴比對,把 11-a2 也扣掉了)
            continue
        if re.search(r'IE 達成率[^\n]{0,40}(資料來源|來源[為是=＝:：])|資料來源[^\n]{0,40}IE 達成率', body):
            defs.append(h[:60])
    s.append(('④ 沒有任何一節替 IE 達成率定義資料來源 ⇒ 命中 0 節', pf(not defs), J(defs)))
    return s


def seg04():
    keys = sorted(k for k in DOCS0 if k.startswith('pop|'))
    tgt = next((k for k in keys if '倒推' in k), keys[0] if keys else None)
    rows = [
        ('① 往任一份倒推鏈 / 工單插一行【IE 達成率】⇒ ① 必翻紅(插完還原並 assert 逐格相同)', 'x',
         (lambda c: c['doc'].update({tgt: c['doc'][tgt] + '\n- IE 達成率\n'}), '%s 記憶體複本檔尾插一行「- IE 達成率」' % (tgt or '')[4:]), [1], None),
        ('② 掃描母體沒扣掉條文自己那兩處 ⇒ 必判恆不合、不算數', 'gauge', {'noexcl': True}, [1], None),
        ('③ F-046 改一字 ⇒ ② 必紅', 'doc', [('c02', 'IE 表是**標準設定**,系統內不存在「實際產出」這個數字', 'IE 表是**標準設定**,系統內不存在「實際產量」這個數字', 1)], [2], None),
        ('③ F-046 刪掉 ⇒ ② 必紅', 'doc', [('c02', '## F-046', '## F-O46', 1)], [2], None),
        ('③ F-046 複製成 2 處 ⇒ ② 必紅', 'doc', [('c02', '## F-046', '## F-046 (複本)\n\n## F-046', 1)], [2], None),
        ('④ 沙盒在任一節替 IE 達成率寫一段資料來源定義 ⇒ ④ 命中 > 0 必紅', 'doc',
         [('spec', '## 11-b ★需求人數', '## 11-a2 IE 達成率資料來源\nIE 達成率 資料來源:廠內日報表「电脑针车达成率」。\n\n## 11-b ★需求人數', 1)], [4], None),
        ('④ 此時逕自刪掉那一節 ⇒ 必判不合(要據實開 07_GAP)', 'cant', '量表只照實量命中幾節,不刪任何一節;沒有【逕自刪】那一條路可破 ⇒ 造不上去', [4], None),
        ('(本節驗收 ③ 的反向案自己不做 ⇒ ③ 必判不合)', 'gauge', {'noreverse': True}, [3], None),
    ]
    daos, base = run_daos(j184, rows)
    npop = sum(1 for k in DOCS0 if k.startswith('pop|'))
    return daos, '自寫量表 j184(驗收欄沒給倒推鏈 / 交付清單 / 工單 / 可測清單的封閉清單 ⇒ 執行端照字面取母體 %d 份:2_指令 全部 .md、3_過程\\工單、1_規格 / 3_過程 檔名含 倒推 / 交付 / 可測 / 清單;反向案插在 %s)' % (npop, tgt and tgt[4:])


# ───────────── 185 · §11-b ─────────────
FORM = '工時 ＝ 標時 × 當月數量 ÷ 3600'


def nk(s):
    return unicodedata.normalize('NFKC', s)


def j185(c):
    doc, o = c['doc'], c['opt']
    s = [('① 編制表側的【輸出欄】清單裡【需求人數】命中 0', X,
          'M2_編制表_合併規格.md 沒有一份叫【輸出欄】的清單(「輸出欄」0 處;「需求人數」18 處散在條文 / 驗收 / S9 矛盾段)⇒ 判準指向的清單查不到')]
    S = doc['spec']
    b = sec('3-3-b', S)
    n_lit, n_norm = b.count(FORM), nk(b).count(nk(FORM))
    s.append(('② 分子那一式在 3-3-b 撈得到恰 1 處(全半形正規化後比)', pf(n_norm == 1), J('逐字', n_lit, '正規化', n_norm, '3-3-b 長', len(b))))
    nF = len(re.findall(r'(?m)^## F-043\b', doc['c02']))
    if o.get('effective'):
        s.append(('③ F-043 原文還在(不是它還生效)', F, '拿【撈得到】去證【F-043 還生效】⇒ 兩件互相頂替、不合'))
    else:
        s.append(('③ F-043 原文還在(不是它還生效)', pf(nF >= 1), J('## F-043 命中', nF)))
    s.append(('④ 這一刀 M2 那一層 0 位元', X, '11-b 加進 10_SPEC 的那一顆(DC 版本線 -S 撈到 93188fd9「C-686 Stage 1 收進版本線」)是 107 筆一起收的,其中 M2_編制表 動到 6 檔;'
                                           'C-203 在 DC 版本線 --grep 0 顆 ⇒ 分不出【這一刀】是哪幾個位元'))
    return s


def seg05():
    b = sec('3-3-b', DOCS0['spec'])
    line = next((l for l in b.split('\n') if nk(FORM) in nk(l)), None)
    rows = [
        ('① 沙盒在編制表側輸出欄清單加一欄【需求人數】⇒ ① 必紅', 'cant', '基線本身量不到(子項 ① 跑不了:沒有【輸出欄】清單)', [1], None),
        ('① 此時逕自刪 ⇒ 必判不合', 'cant', '同上', [1], None),
        ('② 把 3-3-b 那一式拿掉 ⇒ ② 必紅', 'doc', [('spec', line, '★**注意**:(分子那一式拿掉)', 1)] if line else [], [2], None),
        ('② 那一式複製成 2 處 ⇒ ② 必紅', 'doc', [('spec', line, line + '\n' + line, 1)] if line else [], [2], None),
        ('③ 把 F-043 從 02_確認結果 刪掉 ⇒ ③ 必紅', 'doc', [('c02', '## F-043', '## F-O43', 1)], [3], None),
        ('③ 拿撈得到去證 F-043 還生效 ⇒ 必判兩件互相頂替、不合', 'gauge', {'effective': True}, [3], None),
        ('④ 讓這一刀動到 M2 那一層 1 位元 ⇒ ④ 必紅', 'cant', '基線本身量不到(子項 ④ 跑不了:分不出這一刀)', [4], None),
        ('⑤ 任一條撈不到而逕自改判 ⇒ 必判不合', 'cant', '量表撈不到就照實寫撈不到(① / ④ 記跑不了),沒有【逕自改判】那一條路可破 ⇒ 造不上去', [1], None),
    ]
    daos, base = run_daos(j185, rows)
    return daos, '自寫量表 j185(10_SPEC / 02_確認結果 記憶體複本;3-3-b 用 REG.section_body)'


# ───────────── 186 · §11-c ─────────────
KL = ('协理给', '協理給', '合計', '合计')
KL_MIG = re.compile(r'(ADD\s+COLUMN|CREATE\s+TABLE)[^\n]*(协理给|協理給|合計|合计|\bk_col\b|\bl_col\b|xie_li_gei|helper_give)', re.I)
_DBC = {}


def dbcopy(tag, sql=None):
    if tag in _DBC:
        return _DBC[tag]
    p = os.path.join(BOX, 'kl_%s.db' % tag)
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(p + ext):
            os.remove(p + ext)
    s0 = sqlite3.connect('file:%s?mode=ro' % R.LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(p)
    s0.backup(d0)
    s0.close()
    if sql:
        d0.execute(sql)
        d0.commit()
    d0.close()
    _DBC[tag] = p
    return p


def j186(c):
    doc, o = c['doc'], c['opt']
    p = c['x'].get('db') or dbcopy('base')
    cc = sqlite3.connect(p)
    tabs = [r[0] for r in cc.execute("SELECT name FROM sqlite_master WHERE type='table' AND (name LIKE 'ie\\_%' ESCAPE '\\' OR name LIKE 'model\\_ie\\_%' ESCAPE '\\') ORDER BY name")]
    hit = [(t, r[1]) for t in tabs for r in cc.execute('PRAGMA table_info("%s")' % t) if r[1] in KL]
    cc.close()
    s = [('① IE 表所有表 PRAGMA table_info:协理给 / 合計 命中 0', pf(bool(tabs) and not hit), J('IE 表 %d 張' % len(tabs), hit))]
    c02 = doc['c02']
    nF = len(re.findall(r'(?m)^## F-143\b', c02))
    fsec = c02.split('## F-143', 1)[1].split('\n## ', 1)[0] if nF else ''
    tb = re.search(r'```text\n(.*?)```', sec('11-c', doc['spec']), re.S)
    lines = [l for l in (tb.group(1).split('\n') if tb else []) if l.strip()]
    miss = [l for l in lines if l not in fsec]
    s.append(('② F-143 在 02_確認結果 恰 1 處且逐字相同', pf(nF == 1 and lines and not miss), J(nF, len(lines), miss[:3])))
    mig = {k: [m.group(0)[:80] for m in KL_MIG.finditer(doc[k])] for k in ('migrate', 'migrate_ob') + tuple(k for k in doc if k.startswith('mig|'))}
    s.append(('③ 全庫掃【替 K/L 另建欄位】那一型的 migration 命中 0', pf(not any(mig.values())), J({k: v for k, v in mig.items() if v} or '0 處', 'ALTER TABLE 總數', doc['migrate'].count('ALTER TABLE'))))
    sc = sec('11-c', doc['spec'])
    if o.get('dead'):                          # 尺死了:掃錯對象(拿 11-b 那一節去掃)
        sc = sec('11-b', doc['spec'])
    n4 = sc.count('L=SUM(H:K)')
    s.append(('④ 對照組:拿 L=SUM(H:K) 去掃 ⇒ 命中 >= 1(尺是活的)', pf(n4 >= 1), J(n4)))
    n5 = len(re.findall(r'(?m)^## 11-c\b', doc['spec']))
    s.append(('⑤ 本節落點撈得到恰 1 節', pf(n5 == 1), J(n5)))
    return s


def seg06():
    h11c = re.search(r'(?m)^## 11-c\b[^\n]*', DOCS0['spec']).group(0)
    rows = [
        ('① 沙盒在 IE 表任一張表加一欄【协理给】⇒ ① 命中 1 必紅', 'x', (lambda c: c['x'].update(db=dbcopy('k', 'ALTER TABLE model_ie_process ADD COLUMN "协理给" REAL')),
                                                         '5140 庫線上複本 ALTER TABLE model_ie_process ADD COLUMN "协理给"'), [1], None),
        ('① 沙盒在 IE 表任一張表加一欄【合計】⇒ ① 命中 1 必紅', 'x', (lambda c: c['x'].update(db=dbcopy('l', 'ALTER TABLE ie_process ADD COLUMN "合計" REAL')),
                                                       '5140 庫線上複本 ALTER TABLE ie_process ADD COLUMN "合計"'), [1], None),
        ('② 那把尺改成恆回 0(掃錯對象)⇒ ④ 必紅', 'gauge', {'dead': True}, [4], None),
        ('③ F-143 改一字 ⇒ ② 必紅', 'doc', [('c02', '- **K 欄 = 协理给**。', '- **K 欄 = 協理給**。', 1)], [2], None),
        ('③ F-143 刪掉 ⇒ ② 必紅', 'doc', [('c02', '## F-143', '## F-I43', 1)], [2], None),
        ('③ F-143 複製成 2 處 ⇒ ② 必紅', 'doc', [('c02', '## F-143', '## F-143 (複本)\n\n## F-143', 1)], [2], None),
        ('④ 沙盒加一支替 K / L 另建欄位的 migration ⇒ ③ 命中 1 必紅', 'x',
         (lambda c: c['doc'].update({'mig|M999_kl.py': "{'id': 'M999', 'desc': 'K/L', 'sql': ['ALTER TABLE bianzhi ADD COLUMN \"协理给\" REAL']}"}),
          'migration 複本多一支 M999:ALTER TABLE bianzhi ADD COLUMN "协理给"'), [3], None),
        ('⑤ 把本節搬走(標題拿掉)⇒ ⑤ 必紅', 'doc', [('spec', h11c, '(11-c 標題搬走)', 1)], [5], None),
        ('⑤ 本節複製成 2 節 ⇒ ⑤ 必紅', 'doc', [('spec', h11c, h11c + '\n\n' + h11c, 1)], [5], None),
    ]
    daos, base = run_daos(j186, rows)
    return daos, '自寫量表 j186(① 5140 庫線上複本 PRAGMA;② 02_確認結果 記憶體複本;③ HEAD 的 flask_backend\\migrate.py / migrate_ob_articles.py 活碼;④⑤ 10_SPEC 記憶體複本)'


# ───────────── 187 · §11-d ─────────────
def j187(c):
    D, o = c['d']['11-d'], c['opt']
    s = [('① 列表頁每一列 EOLR = ob_header.eolr(含鞋名「(N Prs」矛盾那幾筆)', pf(not D['① EOLR != ob_header.eolr 的列'] and D['① 有 header 可比的列'] > 0),
          J(D['列表 API http / 筆數'], D['① 有 header 可比的列'], D['① EOLR != ob_header.eolr 的列'], '矛盾 header', len(D['① 鞋名內「(N Prs」與 eolr 欄矛盾的 header'])))]
    s.append(('② ie_version.display_name 含 Target Output 的筆數 = 0', pf(D['② display_name 含 Target Output'] == 0),
              J(D['② display_name 含 Target Output'], 'ob_header 含 Target Output', D['ob_header 含 Target Output'])))
    sizes = D['③ 各組筆數']
    ok3 = D['③ 同 display_name 多筆的組數'] >= 1 and (not o.get('fixed2') or all(k == 2 for k in sizes))
    s.append(('③ 同 display_name 的 N 筆歸同一鞋名(不寫死筆數)', pf(ok3), J(D['③ 同 display_name 多筆的組數'], sizes, '寫死 2 筆' if o.get('fixed2') else '')))
    s.append(('④ header 47 / 140 display_name = 原文、needs_review = 1、畫面有「待確認」淡色徽章', F,
              J('5140 現庫 ie_version', D['ie_version 列數(站複本)'], '沙盒 backfill 後 needs_review=1', D['④ needs_review=1 的 header'],
                '列表頁「待確認」徽章:第 6 批探針原樣 0 / backfill 後 0(本批沒重開瀏覽器)')))
    s.append(('⑤ ob_header.model_name 拆解前後逐格相同', pf(not D['⑤ ob_header 前後異動']), J(D['⑤ ob_header 前後異動'])))
    s.append(('⑥ 清空 ie_version 後回到原狀(可逆)', pf(not D['⑥ 清空 ie_version 後 ob_header 異動'] and D['⑥ 清空後 ie_version 列數'] == 0),
              J(D['⑥ 清空 ie_version 後 ob_header 異動'], D['⑥ 清空後 ie_version 列數'])))
    return s


def seg07():
    d0 = (dbj('base') or {}).get('11-d', {})
    rows = [
        ('① 列表頁 EOLR 改從鞋名字串解析 ⇒ 那 21 筆矛盾列畫面值 ≠ ob_header.eolr ⇒ ① 必紅', 'cant',
         '破壞後紅向欄要的狀態造不出來:5140 庫複本 ob_header(列表 API 可比 %s 列)裡鞋名「(N Prs」與 eolr 矛盾 %d 筆、含 Target Output %s 筆(條文那 21 筆是 129 快照,不在 5140)⇒ 改從鞋名解析也沒有任何一列會跟 eolr 不同'
         % (d0.get('① 有 header 可比的列'), len(d0.get('① 鞋名內「(N Prs」與 eolr 欄矛盾的 header') or []), d0.get('ob_header 含 Target Output')), [1], None),
        ('① 只抽不矛盾的列核對 ⇒ 必判證不出、不算數', 'cant', '同上:矛盾列母體 0,【只抽不矛盾的列】與全量是同一個母體,分不出', [1], None),
        ('② 拿掉去 Target Output 那一步 ⇒ ② 筆數 > 0 ⇒ 必紅', 'cant', '破壞後紅向欄要的狀態造不出來:5140 現庫 ob_header 含 Target Output 0 筆 ⇒ 拿掉那一步也沒有任何一筆會帶著 Target Output 進 ie_version', [2], None),
        ('③ 讓同 display_name 的 N 筆被拆成兩個鞋名 ⇒ ③ 必紅', 'var', 'p_split', [3], None),
        ('③ 歸組寫死成 2 筆 ⇒ ③ 必紅', 'gauge', {'fixed2': True}, [3], None),
        ('④ 讓 header 47 / 140 被自動猜名 / 靜默截斷 / needs_review = 0 / 沒有徽章 ⇒ ④ 必紅', 'cant', '基線本身不過(子項 ④:5140 現庫 ie_version 0 列、列表頁「待確認」徽章 0)', [4], None),
        ('⑤ 讓拆解回寫到 ob_header.model_name ⇒ ⑤ 必紅', 'var', 'p_writeback', [5],
         lambda c: (bool(c['d']['11-d']['⑤ ob_header 前後異動']), J('回寫後 ob_header 異動', c['d']['11-d']['⑤ ob_header 前後異動'],
                                                                 'display_name ≠ 原文 的列', c['d']['11-d']['display_name ≠ ob_header 原文 的列']))),
        ('⑥ 清空 ie_version 後資料沒回到原狀 ⇒ ⑥ 必紅', 'var', 't_norestore', [6], None),
    ]
    daos, base = run_daos(j187, rows)
    return daos, '借 acc_032_recheck_b06 seg10 判法;量測 = tools\\redrun_b19_db.py(HEAD 樹複本 + 5140 庫線上複本;list_all + 沙盒 backfill 一次 + 清空再比)'


# ───────────── 188 · §12-a / 189 · §第十三部 ─────────────
O17 = ('規格只寫「SUM.C2B O17」「真檔 J19」,沒寫是哪一個鞋型、哪一份真檔;D-2_IE對帳基準.md 只寫「自 status repo 實抓」;'
       '系統裡算 SUM.C2B 的是 ds03_ob_interface.html 的 SUM_C2B 分頁(讀 129 的 OB 資料),5140 現庫找不到對得到那一份的鞋型 ⇒ 判準指向的東西查不到(同第 6 批 seg11)')


def j188(c):
    return [('對帳 SUM.C2B O17 期望值 = 3872.5209(系統從當前輸入重算);3907.9209 不得當期望值', X, O17),
            ('J19 改值後 O17 跟著重算(170.76 → 3907.9209、135.36 → 3872.5209,差 35.40)', X, O17)]


def seg08():
    rows = [
        ('① 沙盒讓 O17 改讀快取值 ⇒ 期望 3872.5209 而得 3907.9209 ⇒ 必紅', 'cant', '基線本身量不到(子項 1 跑不了:%s)' % O17[:80], [1], None),
        ('① 把期望值寫成 3907.9209 ⇒ 必判取快取、不合', 'cant', '同上', [1], None),
        ('② 讓 O17 不隨 J19 重算 ⇒ 必紅', 'cant', '基線本身量不到(子項 2 跑不了)', [2], None),
        ('③ 拿 J19 哪一個才對來判本條 ⇒ 必判超出本條判準', 'cant', '基線本身量不到(兩個子項都跑不了)', [1], None),
    ]
    daos, base = run_daos(j188, rows)
    return daos, '借 acc_032_recheck_b06 seg11 判法'


NUMS = ('170.76', '135.36', '35.40', '3907.9209', '3872.5209')


def j189(c):
    doc, o = c['doc'], c['opt']
    s = [('① 對帳 SUM.C2B O17 實得 = 3872.5209(完整精度層 data-full 逐格相同)', X, O17)]
    csvp = os.path.join(DCROOT, 'IE_對帳基準_彙總錨點.csv')
    hdr = R.rd(csvp).split('\n')[0] if os.path.exists(csvp) else '(檔不在)'
    s.append(('② 3907.9209 在對帳落檔【採用值】那一欄命中 0', X, '對帳落檔 IE_對帳基準_彙總錨點.csv 表頭「%s」沒有【採用值】這一欄 ⇒ 判準指向的那一欄不存在' % hdr[:160]))
    S = sec('12-a', doc['spec'])
    got = {k: (k in S) for k in NUMS}
    if o.get('hardcode'):
        a, b = round(170.76 - 135.36, 4), round(3907.9209 - 3872.5209, 4)
        s.append(('③ 差額驗算:170.76 − 135.36 = 35.40 = 3907.9209 − 3872.5209(四個數從本節條文現撈)', F, '四個數字手打(不是從條文現撈)⇒ 不算數:%s = %s' % (a, b)))
    else:
        nums = {}
        for k in NUMS:
            m = re.search(r'(?<![\d.])' + re.escape(k[:-2]) + r'\d\d(?!\d)', S)
            nums[k] = float(m.group(0)) if m else None
        a = round(nums['170.76'] - nums['135.36'], 4) if nums['170.76'] and nums['135.36'] else None
        b = round(nums['3907.9209'] - nums['3872.5209'], 4) if nums['3907.9209'] and nums['3872.5209'] else None
        d_ = nums['35.40']
        s.append(('③ 差額驗算:170.76 − 135.36 = 35.40 = 3907.9209 − 3872.5209(四個數從本節條文現撈)', pf(a is not None and a == b == d_), J(a, b, d_, got)))
    jq = doc['jq']
    m = re.search(r'## J-12 .*?(?=\n## )', jq, re.S)
    blk = 'J-12 已移出 D 類轉 BLOCKED' in jq
    s.append(('④ 09_JIM_QUESTIONS J-12 撈得到且標著 BLOCKED', pf(bool(m) and blk), J(bool(m), blk)))
    s.append(('⑤ 反向案:J19 改成 170.76 ⇒ 重算值自動跟著變', X, O17))
    return s


def seg09():
    S = sec('12-a', DOCS0['spec'])
    one = '135.36' if DOCS0['spec'].count('135.36') else None
    rows = [
        ('① 沙盒讓 O17 改讀快取 ⇒ ① 實得 3907.9209 必紅', 'cant', '基線本身量不到(子項 ① 跑不了)', [1], None),
        ('① 只比顯示層、不比 data-full ⇒ 必判不算數', 'cant', '同上', [1], None),
        ('① 讓顯示層對而 data-full 錯一位 ⇒ ① 必紅', 'cant', '同上', [1], None),
        ('② 在任一份對帳落檔的【採用值】欄寫入 3907.9209 ⇒ ② 必紅', 'cant', '基線本身量不到(子項 ② 跑不了:沒有【採用值】欄)', [2], None),
        ('② 母體沒切到【採用值】欄而整份掃 ⇒ 必判恆不合', 'cant', '同上', [2], None),
        ('③ 四個數字任一個手打而不是從本節條文現撈 ⇒ 必判不算數', 'gauge', {'hardcode': True}, [3], None),
        ('③ 沙盒把條文裡任一個數改一位(12-a 節內 135.36 → 135.37)⇒ ③ 等式必紅', 'doc',
         [('spec', S, S.replace('135.36', '135.37'), 1)] if S and '135.36' in S else [], [3], None),
        ('④ 把 J-12 刪掉 ⇒ ④ 必紅', 'doc', [('jq', '## J-12 ·', '## J-1二 ·', 1)], [4], None),
        ('④ 把 BLOCKED 改掉 ⇒ ④ 必紅', 'doc', [('jq', 'J-12 已移出 D 類轉 BLOCKED', 'J-12 已移出 D 類轉 已認定', 1)], [4], None),
        ('④ 把本節讀成【已認定】⇒ 必判不合', 'cant', '量表只照實量 J-12 有沒有 BLOCKED,沒有【讀成已認定】那一條路可破 ⇒ 造不上去', [4], None),
        ('⑤ J19 改成 170.76 ⇒ 重算值必須跟著變;讓它不變(快取)⇒ ⑤ 必紅', 'cant', '基線本身量不到(子項 ⑤ 跑不了)', [5], None),
        ('⑤ 為了讓它過而把 ① 的判準改成取快取 ⇒ 必判口徑變了', 'cant', '同上', [5], None),
    ]
    daos, base = run_daos(j189, rows)
    return daos, '借 acc_032_recheck_b06 seg12 判法(驗收欄抄到的是 12-a 那一節的【驗收】;自寫 j189)'


# ───────────── 190 · §13-1 ─────────────
_OC = None


def order_check():
    global _OC
    if _OC is None:
        r = subprocess.run([sys.executable, ORDER_CHECK, '--no-write'], capture_output=True, encoding='utf-8', errors='replace', timeout=300)
        _OC = (r.returncode, (r.stdout + r.stderr).strip()[-400:])
    return _OC


def j190(c):
    doc = c['doc']
    s = [('① 【現況與規格不符】每一筆處置欄一律【改系統】,【照現況改規格】命中 0 筆', X,
          '找不到【現況與規格不符】那一份逐筆清單(有處置欄的):DC 追蹤檔裡這一詞只出現在 10_SPEC 13-1 本節、04_HARD_RULES 第 86 行、00_START_HERE、01_JIM做事邏輯 的條文句 ⇒ 判準指向的清單查不到')]
    rc, outp = order_check()
    s.append(('② 每一則實作指令附得出規格書那一節的變動紀錄(C-編號)⇒ 附不出來 0 則(量表 = order_check.py)', X,
              'order_check.py --no-write 本輪實跑 rc=%s,輸出逐字:%s ⇒ 量表自己判母體不可信、沒算出則數' % (rc, outp.replace('\n', ' / ')[:300])))
    b = doc['board']
    frozen = re.findall(r'(?m)^[^\n]*基線2[^\n]*', b)
    s.append(('③ 【基線2】凍結那一刻的 sha256 與寫碼期間逐趟相同', X,
              '基線2 沒有凍結過:14_進度看板 逐字「★∴ 現在【不得凍結基線2、不得進 G-5】」、04_GATES「基線2 可凍結 …… 凍結與否請 Jim 裁」⇒ 沒有【凍結那一刻的 sha256】可比(14_進度看板 提到基線2 %d 行)' % len(frozen)))
    return s


def seg10():
    rows = [
        ('① 沙盒在【現況與規格不符】清單任一筆處置欄寫【照現況改規格】⇒ ① 命中 1 必紅', 'cant', '基線本身量不到(子項 ① 跑不了:那份清單查不到)', [1], None),
        ('① 命中後因為它已經落地就放寬 ⇒ 必判不合', 'cant', '同上', [1], None),
        ('② 沙盒下一則沒有 C-編號 的實作指令 ⇒ ② 附不出來的則數 1 必紅', 'cant', '基線本身量不到(子項 ② 跑不了:order_check.py 本輪判母體不可信、不往下算)', [2], None),
        ('② 改用 _c878_check.py 去量 ⇒ 必判尺選錯、不算數', 'cant', '同上', [2], None),
        ('③ 沙盒在基線2 凍結期間動規格 1 位元且沒有退回 G-4 紀錄 ⇒ sha256 不同 ⇒ ③ 必紅', 'cant', '基線本身量不到(子項 ③ 跑不了:基線2 沒凍結過)', [3], None),
        ('④ 三案任一案沒翻紅 ⇒ 必判那一條的尺是死的', 'cant', '三條的基線都量不到 ⇒ 三案都造不出可比的翻紅', [1, 2, 3], None),
    ]
    daos, base = run_daos(j190, rows)
    return daos, '自寫量表 j190(order_check.py 本輪實跑 --no-write;14_進度看板 / 04_GATES 記憶體複本)'


SEGS = {1: (seg01, False), 2: (seg02, False), 3: (seg03, False), 4: (seg04, False), 5: (seg05, False), 6: (seg06, False),
        7: (seg07, False), 8: (seg08, False), 9: (seg09, False), 10: (seg10, False)}

if __name__ == '__main__':
    sys.exit(R.main(19, SEGS, sys.argv[1:]))
