# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 18 批(第 171~180 條;SPEC §8-4-14-a ~ §9-4)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py、tools\\redrun_b18_lib.py。
10 條都不在「查 · 已實作退回」判已實作那一群 ⇒ 一律照各條驗收方式欄逐字寫量表 j1NN(ctx)(每一子項怎麼量寫在子項名稱)。
171~176 的真畫面 / HTTP / 層三由 tools\\redrun_b18_probe.py 經 heavy.py run 4 量好落檔(變體 = 樹複本一處破壞),本支只讀;
碼層讀 git show HEAD:<檔>(破壞 = 那份文字的複本改一處);規格層讀 10_SPEC / 07_GAP / 02_OUT / 12_溯源表 / 13_GOLDEN 的記憶體複本。
177~180 見各段說明。基線那一子項本身不過 ⇒ 那一道照判法第 2 步記 跑不了,不再造破壞。
用法:python tools\\redrun_b18.py [--seg N ...] [--redo]
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R          # noqa: E402
import redrun_b18_lib as L         # noqa: E402

P, F, X = R.P, R.F, R.X
pf = L.pf
APP, DBPY, EDIT, LST, RQ, I18N = 'flask_backend/app.py', 'flask_backend/database.py', 'ie_model_edit.html', 'ie_list.html', 'review_queue.html', 'atlas_i18n.js'


def J(*a):
    return json.dumps(a if len(a) > 1 else a[0], ensure_ascii=False, default=str)[:600]


def same(c, key, part=None):
    """0 位元:複本那一份(或那一塊)與 HEAD 錨相同。"""
    a, b = L.ANCHOR[key], c['files'][key]
    if part:
        a, b = part(a), part(b)
    return a == b and a is not None


def blk(name):
    return lambda s: L.pyblock(s, name)


def line_of(startswith):
    return lambda s: '\n'.join(L.jsline(s, startswith)) or None


def tab3(c, tables):
    if c['opt'].get('rowcount'):
        d = c['d']
        r = {t: (len(d['層三 前'][t]) == len(d['層三 後'][t])) if isinstance(d['層三 前'][t], list) else d['層三 前'][t] for t in tables}
        return all(v is True for v in r.values()), r, '只比列數'
    r = L.same3(c['d'], tables)
    return all(v is True for v in r.values()), r, '逐列逐格'


def gapv(g):
    """07_GAP 標題計數:全部恰 1 ⇒ 過;有 0 的 ⇒ 跑不了(07_GAP 沒有那個編號;驗收欄另指的未解清單 / 00_待辦 本批沒查到在哪)。"""
    if all(v == 1 for v in g.values()):
        return P
    return F if any(v > 1 for v in g.values()) else X


def col_cell(text, header_has, row_start):
    """表格:表頭含 header_has 那一欄、row_start 開頭那一列的那一格。"""
    lines = text.split('\n')
    for i, l in enumerate(lines):
        if l.startswith('|') and header_has in l:
            hs = [x.strip() for x in l.strip('|').split('|')]
            k = [j for j, x in enumerate(hs) if header_has in x][0]
            for r in lines[i + 2:]:
                if not r.startswith('|'):
                    break
                cs = [x.strip() for x in r.strip('|').split('|')]
                if cs and cs[0].startswith(row_start) and k < len(cs):
                    return cs[k]
    return None


def dup(c):
    if c['opt'].get('dupshot'):
        return 1, 0
    return L.shots_dup(c['d'])


# ───────────── 171 · SPEC §8-4-14-a ─────────────
def j171(c):
    d, fs, doc, o = c['d'], c['files'], c['doc'], c['opt']
    s = []
    cnt = (lambda role, k: d['畫面'][role]['reviews'][k])
    vis_only = o.get('visible_only')

    def tq(role, k):          # 節點數;量表破壞 visible_only = 只算看得見的那幾顆
        n = cnt(role, k)
        if vis_only and n and d['畫面'][role]['reviews'].get(k + ' display') == 'none':
            return 0
        return n
    s.append(('V1 viewer /ie/reviews #tab-queue 節點數 0', pf(tq('viewer', '#tab-queue') == 0), J(d['畫面']['viewer']['reviews'])))
    s.append(('V2 viewer #panel-queue 節點數 0', pf(tq('viewer', '#panel-queue') == 0), J(cnt('viewer', '#panel-queue'))))
    s.append(('V3 viewer 整頁命中【你沒有權限】= 1', pf(cnt('viewer', '你沒有權限 命中') == 1), J(cnt('viewer', '你沒有權限 命中'))))
    s.append(('V4 viewer button[id^=btn-unapprove-] 節點數 0', pf(cnt('viewer', 'button[id^=btn-unapprove-]') == 0), J(cnt('viewer', 'button[id^=btn-unapprove-]'))))
    a = d['畫面']['manager']['reviews']
    s.append(('V5 對照組 manager #tab-queue 節點數 1 且有面積', pf(a['#tab-queue'] == 1 and a['#tab-queue 面積'] and min(a['#tab-queue 面積']) > 0), J(a['#tab-queue'], a['#tab-queue 面積'])))
    e = d['畫面']['editor']['reviews']
    s.append(('V6 對照組 editor #tab-queue 0 且【你沒有權限】0', pf(e['#tab-queue'] == 0 and e['你沒有權限 命中'] == 0), J(e['#tab-queue'], e['你沒有權限 命中'])))
    s.append(('V7 對照組 admin #tab-queue 0', pf(cnt('admin', '#tab-queue') == 0), J(cnt('admin', '#tab-queue'))))
    rid = d['母體']['review_id']
    ids = [r[0] for r in d['層三 前']['ie_review']]
    tags = ['fake approve', 'fake approve', 'fake approve'] if o.get('fakeid') else ['real approve', 'real reject', 'real unapprove']
    v8 = [L.http(d, 'viewer', t) for t in tags]
    used = [re.search(r'/review/(\d+)/', h['path']).group(1) for h in d['HTTP'] if h['角色'] == 'viewer' and h['格'] in tags]
    q = L.http(d, 'viewer', 'q GET')
    s.append(('V8 viewer 直呼 queue 403 + approve/reject/unapprove 三支 403;<id> = 後端回得出來的真 review_id',
              pf(q[0] == 403 and all(h[0] == 403 for h in v8) and used and all(u in ids for u in used)), J(q, v8, '用的 id', used, 'ie_review 有的 id', ids, 'rid', rid)))
    s.append(('V9 對照組 manager GET queue 200', pf(L.http(d, 'manager', 'q GET')[0] == 200), J(L.http(d, 'manager', 'q GET'))))
    ok, r3, how = tab3(c, ['ie_review'])
    s.append(('V10 層三 ie_review 整表逐列逐格沒動', pf(ok), J(r3)))
    sp = doc['spec']
    s14 = L.sec(sp, r'8-4-14 ★★`admin`')
    vl = [l for l in s14.split('\n') if l.startswith('| `viewer`(`read_only`) |') and '看不到(★整頁【你沒有權限】)' in l]
    s.append(('V11 8-4-14【一】viewer 那一格原文命中 1 且後面有取代標', pf(len(vl) == 1 and vl[0].find('已被 `8-4-12`【四】取代') > vl[0].find('看不到(★整頁【你沒有權限】)')), J(len(vl))))
    s.append(('V12 8-4-14 這一節對自己的【已被 8-4-12【四】取代】標記恰 1 處', pf(s14.count('已被 `8-4-12`【四】取代') == 1), J(s14.count('已被 `8-4-12`【四】取代'))))
    nd, nn = dup(c)
    s.append(('截圖 同輪 sha256 相同 = 0', pf(nd == 0 and nn > 0), J(nd, nn)))
    rq = fs[RQ]
    live = L.js_live(rq)
    s.append(('碼層① review_queue.html init() early-return 恰 1 處、角色字面 [admin,manager,data_entry]', pf(live.count("['admin','manager','data_entry'].includes(ME.role)") == 1),
              J(live.count("['admin','manager','data_entry'].includes(ME.role)"), [l.strip()[:120] for l in live.split('\n') if '.includes(ME.role)' in l and 'if(!ME' in l])))
    s.append(('碼層③ denied 那一行 style.display=\'block\' 逐字仍在', pf("document.getElementById('denied').style.display='block'" in live), ''))
    other = len(re.findall(r"getElementById\('(?:tab|panel)-queue'\)(?!\?)\.remove\(\)|removeChild", live))
    s.append(('碼層④ .remove() 沿用 C-1031 那一組(?.remove())、沒有第二種寫法', pf(other == 0 and live.count("getElementById('tab-queue')?.remove();") >= 1), J(other)))
    z = [same(c, RQ, line_of('const CAN_AUDIT_C1032')), same(c, APP, blk('_require_auditor')), same(c, APP, blk('_require_review_reader')), same(c, LST)]
    s.append(('碼層⑤ CAN_AUDIT_C1032 / _require_auditor / _require_review_reader / ie_list.html 0 位元', pf(all(z)), J(z)))
    jn = len(re.findall(r'(?m)^J[1-9] ', s14))
    s14a = L.sec(sp, r'8-4-14-a ★★`viewer`')
    vn = len(re.findall(r'(?m)^V(?:[1-9]|1[0-2]) ', s14a))
    if o.get('swapJV'):
        vn = jn
    s.append(('⑨ J1~J9 恰 9 條、V1~V12 恰 12 條撈得到(兩套不互相頂替)', pf(jn == 9 and vn == 12), J(jn, vn)))
    g = L.sec(doc['gap'], r'`G-230`')
    s.append(('⑨ G-230 在 07_GAP 仍在且標【已處理 · C-1079】', pf(bool(g) and '已處理** · `C-1079`' in g), J(bool(g))))
    s.append(('判準口徑:V1/V2 量的是節點數(不是看不看得見)', pf(not vis_only), '量表參數 visible_only' if vis_only else '節點數'))
    s.append(('判準口徑:層三逐列逐格(不是只比列數)', pf(how == '逐列逐格'), how))
    return s


def seg01():
    rows = [
        ('① viewer #tab-queue / #panel-queue 留在 DOM 只設 display:none ⇒ V1 / V2 必紅', 'var', 'v171_dispnone', [1, 2],
         lambda c: (c['d']['畫面']['viewer']['reviews']['#tab-queue'] == 1, J(c['d']['畫面']['viewer']['reviews']))),
        ('① 判準只量【看不看得見】(同一份 display:none 資料)⇒ 必判被 display:none 騙過、不算數', 'gauge', {'visible_only': True}, [20], None),
        ('② 拿掉 denied 那一行 ⇒ V3 必紅', 'doc', [], [3], None),
        ('③ viewer 長出 button[id^=btn-unapprove-] ⇒ V4 必紅', 'var', 'v171_unapp', [4], None),
        ('④ manager #tab-queue 也被拿掉 ⇒ V5 必紅', 'var', 'v171_mgrnotab', [5], None),
        ('④ editor 那一趟走成 denied ⇒ V6 必紅', 'var', 'v171_eddenied', [6], None),
        ('④ admin 長出 #tab-queue ⇒ V7 必紅', 'var', 'v171_admtab', [7], None),
        ('⑤ 後端 queue 對 viewer 回 200 ⇒ V8 必紅', 'var', 'v171_api200', [8], None),
        ('⑤ V8 用假 review_id 打出 4xx ⇒ 必判不算數', 'gauge', {'fakeid': True}, [8], None),
        ('⑤ manager 直呼 GET queue 不是 200 ⇒ V9 必紅', 'var', 'v171_mgrq500', [9], None),
        ('⑥ 任一趟改到 ie_review 一格 ⇒ V10 必紅', 'var', 'write', [10], None),
        ('⑥ 只比列數 ⇒ 必判不算數', 'gauge', {'rowcount': True}, [21], None),
        ('⑦ 刪掉 8-4-14【一】那一格原文 ⇒ V11 必紅', 'doc', [('spec', '看不到(★整頁【你沒有權限】) ★★【★這一格', '看不到 ★★【★這一格', 1)], [11], None),
        ('⑦ 拿掉它後面的取代標 ⇒ V11 必紅', 'doc', [('spec', '【★這一格★**已被 `8-4-12`【四】取代** · 中樞 · 2026-09-18 · `C-1079`】', '', 1)], [11], None),
        ('⑦ 同一節標兩處取代 ⇒ V12 必紅', 'doc', [('spec', '看不到(★整頁【你沒有權限】) ★★【★這一格', '看不到(★整頁【你沒有權限】) ★★已被 `8-4-12`【四】取代 ★★【★這一格', 1)], [12], None),
        ('⑧ early-return 改成兩處 ⇒ 必紅', 'file', [(RQ, "  if(!ME || !['admin','manager','data_entry','read_only','agent'].includes(ME.role)){", "  if(!ME || !['admin','manager','data_entry'].includes(ME.role)){}\n  if(!ME || !['admin','manager','data_entry','read_only','agent'].includes(ME.role)){", 1)], [14], None),
        ('⑧ .remove() 換一種新寫法 ⇒ 必紅', 'file', [(RQ, "    document.getElementById('tab-queue')?.remove();\n    document.getElementById('panel-queue')?.remove();\n    document.getElementById('find-queue')?.remove();   // ★★C-1233:那一塊拿掉了,★它的查詢框也要一起(★不然畫面上會留一個濾不到東西的框)\n    showTab('hist');",
                                                      "    const _t=document.getElementById('tab-queue'); if(_t) _t.parentNode.removeChild(_t);\n    document.getElementById('panel-queue')?.remove();\n    document.getElementById('find-queue')?.remove();   // ★★C-1233:那一塊拿掉了,★它的查詢框也要一起(★不然畫面上會留一個濾不到東西的框)\n    showTab('hist');", 1)], [16], None),
        ('⑧ CAN_AUDIT_C1032() 動一位元 ⇒ 必紅', 'file', [(RQ, "const CAN_AUDIT_C1032 = () => !!ME && ME.role === 'manager';", "const CAN_AUDIT_C1032 = () => !!ME && ME.role === 'manager' ;", 1)], [17], None),
        ('⑧ _require_auditor() 動一位元 ⇒ 必紅', 'file', [(APP, 'def _require_auditor():\n', 'def _require_auditor():\n    pass\n', 1)], [17], None),
        ('⑧ ie_list.html 動一位元 ⇒ 必紅', 'file', [(LST, '<div id="ctx"></div>', '<div id="ctx"> </div>', 1)], [17], None),
        ('⑨ J1~J9 拿來頂替 V1~V12 ⇒ 必判不合', 'gauge', {'swapJV': True}, [18], None),
        ('⑨ G-230 從 07_GAP 刪掉(不是標已處理)⇒ 必紅', 'doc', [('gap', '## `G-230`', '## `G-23O`', 1)], [19], None),
        ('⑩ 同輪兩張截圖 sha256 相同 ⇒ 必紅', 'gauge', {'dupshot': True}, [13], None),
    ]
    rows[2] = ('② 拿掉 denied 那一行 style.display=\'block\'(【你沒有權限】命中 0)⇒ V3 必紅', 'cant',
               '基線本身不過,翻紅無從區分(基線 V3 viewer【你沒有權限】命中 0 ≠ 1:review_queue.html C-1233 起 read_only 進得來、走【不是 manager】那一段,不再落 denied)', [3], None)
    daos, base = L.run_daos(j171, rows)
    return daos, '自寫量表 j171(25 子項)+ 探針 redrun_b18_probe(base + 8 變體);碼層讀 git show HEAD;規格層 10_SPEC / 07_GAP 記憶體複本'


# ───────────── 172 · SPEC §8-4-15 ─────────────
L4 = ('L-lock POST', 'L-lock DELETE', 'L-stage approve', 'L-stage unlock')


def j172(c):
    d, fs, doc, o = c['d'], c['files'], c['doc'], c['opt']
    s = []
    b = lambda r, i: L.btn(d, r, 'edit', i)
    s.append(('L1 admin /ie-edit #btn-approve-stage 0 且 #btn-unlock-stage 0', pf(b('admin', 'btn-approve-stage')[0] == 0 and b('admin', 'btn-unlock-stage')[0] == 0), J(b('admin', 'btn-approve-stage'), b('admin', 'btn-unlock-stage'))))
    s.append(('L2 對照組 manager 兩顆之中至少 1 顆節點數 1 且有面積', pf(L.seen(d, 'manager', 'edit', 'btn-approve-stage') or L.seen(d, 'manager', 'edit', 'btn-unlock-stage')), J(b('manager', 'btn-approve-stage'), b('manager', 'btn-unlock-stage'))))
    k = lambda r, i: L.btn(d, r, 'ctx', i)
    s.append(('L3 admin 右鍵 #ctx-lock 0 且 #ctx-unlock 0', pf(k('admin', 'ctx-lock')[0] == 0 and k('admin', 'ctx-unlock')[0] == 0), J(k('admin', 'ctx-lock'), k('admin', 'ctx-unlock'))))
    s.append(('L4 manager 右鍵 #ctx-lock 1 且 #ctx-unlock 1;同輪錨 admin #ctx-newmodel 1', pf(k('manager', 'ctx-lock')[0] == 1 and k('manager', 'ctx-unlock')[0] == 1 and k('admin', 'ctx-newmodel')[0] == 1),
              J(k('manager', 'ctx-lock'), k('manager', 'ctx-unlock'), k('admin', 'ctx-newmodel'))))
    real = [L.http(d, 'admin', 'real ' + t) for t in L4]
    s.append(('L5 admin 直呼四格(真 id)全 403;同一支帳號 GET /api/model/<id>/lock 200', pf(all(h[0] == 403 for h in real) and L.http(d, 'admin', 'lock GET')[0] == 200), J(real, L.http(d, 'admin', 'lock GET'))))
    pre = 'real ' if o.get('realid') else 'fake '
    mg = [L.http(d, 'manager' if not o.get('realid') else 'admin', pre + t) for t in L4]
    paths = [h['path'] for h in d['HTTP'] if h['角色'] == ('manager' if not o.get('realid') else 'admin') and h['格'] in [pre + t for t in L4]]
    s.append(('L6 對照組 manager 直呼同四格不是 403(<id> 一律站上不存在的 999999)', pf(all(h[0] != 403 for h in mg) and paths and all('999999' in p for p in paths)), J(mg, paths)))
    s.append(('L7 對照組 editor / viewer 直呼同四格仍 403', pf(all(L.http(d, r, 'fake ' + t)[0] == 403 for r in ('editor', 'viewer') for t in L4)), J([[L.http(d, r, 'fake ' + t)[0] for t in L4] for r in ('editor', 'viewer')])))
    ok, r3, how = tab3(c, ['ie_stage', 'model_ie_stage', 'ie_lock_history'])
    s.append(('L8 層三 ie_stage / model_ie_stage / ie_lock_history 整表逐列逐格沒動', pf(ok), J(r3)))
    app, ed = fs[APP], fs[EDIT]
    cl = [l for l in L.js_live(ed).split('\n') if re.match(r'\s*CAN_LOCK\s*=', l)]
    lk = L.pyblock(app, '_require_locker') or ''
    s.append(('L9 碼層 CAN_LOCK 角色集不含 admin;_require_locker() 逐字 != \'manager\';_require_manager() 本體 0 位元',
              pf(cl and all("'admin'" not in l for l in cl) and "!= 'manager'" in lk and same(c, APP, blk('_require_manager'))), J(cl, "!= 'manager'" in lk)))
    nd, nn = dup(c)
    s.append(('L10 截圖 同輪 sha256 相同 = 0', pf(nd == 0 and nn > 0), J(nd, nn)))
    rl = L.routes_calling(app, '_require_locker(')
    want = {'/api/model/<int:model_id>/lock', '/api/ie/stages/<int:header_id>/<int:stage_id>/approve', '/api/ie/stages/<int:header_id>/unlock'}
    s.append(('驗收欄① _require_locker() 找得到、只掛【三】那三支 route(不多不少)', pf(L.ndef(app, '_require_locker') == 1 and {r[0] for r in rl} == want and len(rl) == 3), J(rl)))
    six = ['_require_manager', '_require_auditor', '_unit_allowed', '_require_review_reader', '_require_ie_editor', '_require_editor']
    z6 = {f: same(c, APP, blk(f)) for f in six}
    s.append(('驗收欄② 六支 _require_* / _unit_allowed 對錨 0 位元', pf(all(z6.values())), J(z6)))
    m = re.findall(r"CAN_LOCK\s*=\s*!!me\.user\s*&&\s*(\[[^\]]*\])", L.js_live(ed))
    z3 = [same(c, EDIT, line_of('READONLY = ')), same(c, EDIT, line_of('IS_MANAGER = '))]
    s.append(('驗收欄③ CAN_LOCK 角色集現撈 = [\'manager\'];READONLY / IS_MANAGER 兩行 0 位元', pf(m == ["['manager']"] and all(z3)), J(m, z3)))
    s.append(('驗收欄④ 三個角色 #ctx-lock / #ctx-unlock 節點數 0;CAN_MANAGE() 那一行 0 位元',
              pf(all(k(r, i)[0] == 0 for r in ('editor', 'admin', 'viewer') for i in ('ctx-lock', 'ctx-unlock')) and same(c, LST, line_of('const CAN_MANAGE'))), ''))
    s.append(('驗收欄⑤ atlas_i18n.js 0 位元', pf(same(c, I18N)), ''))
    ra = {r[0] for r in L.routes_calling(app, '_require_auditor(')}
    rk = {r[0] for r in rl}
    nshare = L.ndef(app, '_require_locker') == 1 and L.ndef(app, '_require_auditor') == 1 and not (ra & rk) and '_require_auditor(' not in L.mask(lk)
    if o.get('roleset_only'):
        nshare = True
    s.append(('不共用:_require_locker / _require_auditor 定義各 1、呼叫點(route)集合交集 0', pf(nshare), J(sorted(ra & rk))))
    callees = ('db.lock_model(', 'db.unlock_model(', 'db.set_stage_approved(', 'db.unlock_stage(')
    en = {}
    for ce in callees:
        for p_, ms, fn in L.routes_calling(app, ce):
            en[p_] = ms
    if o.get('handtyped'):
        en = {'/api/model/<id>/lock': ['POST', 'DELETE'], '/api/ie/stages/<h>/<s>/approve': ['POST'], '/api/ie/stages/<h>/unlock': ['POST']}
    cells = sum(len(v) for v in en.values())
    s.append(('⑧ 機械枚舉:叫得到 db.lock_model( 等四支的 route = 3 支 / 4 格', pf(len(en) == 3 and cells == 4 and not o.get('handtyped')), J(en, cells)))
    s.append(('⑨ 8-4-14 原文對版本線(本輪開場 10_SPEC)逐行比不見的行 = 0', pf(L.sec(doc['spec'], r'8-4-14 ★★`admin`') == L.sec(L.DOCS0['spec'], r'8-4-14 ★★`admin`')), ''))
    import glob
    hit, defs = 0, 0
    for p_ in glob.glob(os.path.join(R.DC, '1_規格', '**', '*.md'), recursive=True):
        t = doc['spec'] if os.path.normcase(p_) == os.path.normcase(R.SPEC) else R.rd(p_)
        for ln in t.split('\n'):
            if '【閘 2】' in ln:
                hit += ln.count('【閘 2】')
                defs += 1 if re.match(r'\s*[#*]*\s*【閘 2】\s*[:=:]', ln) else 0
    s.append(('判法③【閘 2】在 1_規格 命中 3 處、定義 0 處(現量)', pf(hit == 3 and defs == 0), J(hit, defs)))
    s.append(('判準口徑:不只驗碼層、L2 / L4 / L6 都在', pf(not o.get('codeonly')), ''))
    return s


def seg02():
    rows = [
        ('① admin #btn-approve-stage / #btn-unlock-stage 留在 DOM(只藏)⇒ L1 必紅', 'var', 'v172_admshow', [1],
         lambda c: (L.btn(c['d'], 'admin', 'edit', 'btn-approve-stage')[0] == 1, J(L.btn(c['d'], 'admin', 'edit', 'btn-approve-stage')))),
        ('② manager 那兩顆也不見 ⇒ L2 必紅', 'var', 'v172_mgrhide', [2], None),
        ('② manager 右鍵 #ctx-lock / #ctx-unlock 不見 ⇒ L4 必紅', 'var', 'v172_ctxnone', [4], None),
        ('② admin 右鍵選單根本沒開出來(#ctx-newmodel 0)⇒ L4 同輪錨必紅、L3 的 0 不算數', 'var', 'v172_ctxnone', [4], None),
        ('③ admin 直呼四格任一格回 200 ⇒ L5 必紅', 'var', 'v172_adm200', [5], None),
        ('③ admin GET /api/model/<id>/lock 不是 200 ⇒ L5 對照組必紅', 'var', 'v172_admget', [5], None),
        ('③ 用假 id 打出 4xx 當 L5 的 403 ⇒ 必判不算數', 'var', 'v172_adm200', [5], None),
        ('④ manager 直呼同四格回 403 ⇒ L6 必紅', 'var', 'v172_mgr403', [6], None),
        ('④ L6 打真 id ⇒ 必判不合(會寫真資料)', 'gauge', {'realid': True}, [6], None),
        ('⑤ 任一趟改到 ie_stage / model_ie_stage / ie_lock_history 一格 ⇒ L8 必紅', 'var', 'write', [8], None),
        ('⑥ CAN_LOCK 角色集含 admin ⇒ L9 / ③ 必紅', 'file', [(EDIT, "CAN_LOCK = !!me.user && ['manager'].includes(me.user.role);", "CAN_LOCK = !!me.user && ['admin','manager'].includes(me.user.role);", 1)], [9, 13], None),
        ('⑥ _require_locker() 不是逐字 != \'manager\' ⇒ 必紅', 'fnfile', (APP, '_require_locker', "u['role'] != 'manager'", "u['role'] not in ('manager', 'admin')"), [9], None),
        ('⑥ _require_locker 掛到【三】以外的 route ⇒ 驗收欄① 必紅', 'file', [(APP, "def api_model_add_art(model_id):\n", "def api_model_add_art(model_id):\n    _require_locker()\n", 1)], [11], None),
        ('⑥ 少掛一支 ⇒ 驗收欄① 必紅', 'file', [(APP, "    err = _require_locker()\n", "    err = None\n", 3)], [11], None),
        ('⑥ _require_manager() 動一位元 ⇒ 必紅', 'file', [(APP, 'def _require_manager():\n', 'def _require_manager():\n    pass\n', 1)], [12], None),
        ('⑥ READONLY 那一行動一位元 ⇒ 必紅', 'file', [(EDIT, "    READONLY = !me.user || !['data_entry'].includes(me.user.role);", "    READONLY = !me.user || !['data_entry'].includes(me.user.role) ;", 1)], [13], None),
        ('⑥ CAN_MANAGE() 那一行動一位元 ⇒ 必紅', 'file', [(LST, "const CAN_MANAGE = ()=>", "const CAN_MANAGE  = ()=>", 1)], [14], None),
        ('⑥ atlas_i18n.js 動一位元 ⇒ 必紅', 'file', [(I18N, '', '\n', 0)], [15], None),
        ('⑦ _require_locker() 呼叫 _require_auditor()(交集 ≠ 0)⇒ 必紅', 'file', [(APP, "def _require_locker():\n", "def _require_locker():\n    _require_auditor()\n", 1)], [16], None),
        ('⑦ 只量角色集相同 ⇒ 必判證不出不共用', 'cant', '量表要先有一份【只量角色集】的判準才造得出這一道;驗收欄給的是兩支定義各 1 + 交集 0 的口徑,沒有【只量角色集】那一把尺可破 ⇒ 造不上去', [16], None),
        ('⑧ 機械枚舉不是恰 3 支 / 4 格 ⇒ 必判母體換了', 'file', [(APP, "def api_model_add_art(model_id):\n", "def api_model_add_art(model_id):\n    db.lock_model\n    _x = db.lock_model(0)\n", 1)], [17], None),
        ('⑧ 手打母體 ⇒ 必判不合', 'gauge', {'handtyped': True}, [17], None),
        ('⑨ 改 8-4-14 原文一字 ⇒ 逐行比 ≠ 0 ⇒ 必紅', 'doc', [('spec', 'J1 admin 開 /ie-list ⇒ #btn-review-queue ★★節點數 0', 'J1 admin 開 /ie-list ⇒ #btn-review-queue ★★節點數 O', 1)], [18], None),
        ('⑨【閘 2】命中處數變了而照抄本節 ⇒ 必判要重判', 'doc', [('spec', '', '\n【閘 2】(B18 多一處)\n', 0)], [19], None),
        ('⑩ 只驗碼層 L9 ⇒ 必判不算數', 'gauge', {'codeonly': True}, [20], None),
        ('⑩ 同輪兩張截圖 sha256 相同 ⇒ L10 必紅', 'gauge', {'dupshot': True}, [10], None),
    ]
    daos, base = L.run_daos(j172, rows)
    return daos, '自寫量表 j172(20 子項;驗收欄指名的 _c1033_verify.py 寫死 BASE=5140、站上帳號 s7*,5140 沒有那幾個帳號(第 17 批實得)⇒ 照 L1~L10 逐字自寫)+ 探針 base + 3 變體'


# ───────────── 173 · SPEC §8-4-16 ─────────────
G4 = ('G1', 'G2', 'G3', 'G4')


def j173(c):
    d, fs, doc, o = c['d'], c['files'], c['doc'], c['opt']
    s = []
    b = lambda r, i, pg='edit': L.btn(d, r, pg, i)
    s.append(('M1 admin #btn-submit-review + #btn-withdraw-review 節點數 0', pf(b('admin', 'btn-submit-review')[0] == 0 and b('admin', 'btn-withdraw-review')[0] == 0), J(b('admin', 'btn-submit-review'), b('admin', 'btn-withdraw-review'))))
    s.append(('M2 對照組 editor 兩顆合計至少 1 顆且有面積', pf(L.seen(d, 'editor', 'edit', 'btn-submit-review') or L.seen(d, 'editor', 'edit', 'btn-withdraw-review')), J(b('editor', 'btn-submit-review'), b('editor', 'btn-withdraw-review'))))
    s.append(('M3 admin 右鍵 #ctx-review 0', pf(b('admin', 'ctx-review', 'ctx')[0] == 0), J(b('admin', 'ctx-review', 'ctx'))))
    s.append(('M3b 同輪錨 admin 右鍵 #ctx-manage 1', pf(b('admin', 'ctx-manage', 'ctx')[0] == 1), J(b('admin', 'ctx-manage', 'ctx'))))
    s.append(('M4 對照組 editor 同一列右鍵 #ctx-review 1 且有面積', pf(L.seen(d, 'editor', 'ctx', 'ctx-review')), J(b('editor', 'ctx-review', 'ctx'))))
    real = [L.http(d, 'admin', 'real ' + g) for g in G4]
    s.append(('M5 admin 直呼四格(真 id)全 403;同一支帳號 GET /api/model/<id>/review 200', pf(all(h[0] == 403 for h in real) and L.http(d, 'admin', 'review GET')[0] == 200), J(real, L.http(d, 'admin', 'review GET'))))
    s.append(('M6 對照組 editor 同四格(假 id)非 403', pf(all(L.http(d, 'editor', 'fake ' + g)[0] != 403 for g in G4)), J([L.http(d, 'editor', 'fake ' + g) for g in G4])))
    s.append(('M7 manager / viewer 同四格仍 403', pf(all(L.http(d, r, 'fake ' + g)[0] == 403 for r in ('manager', 'viewer') for g in G4)), ''))
    ok, r3, how = tab3(c, ['ie_review'])
    s.append(('M8 層三 ie_review 那一族整表逐列逐格沒動', pf(ok), J(r3)))
    app = fs[APP]
    wl = o.get('wholeline', False)
    ncall = L.live_count(app, '_require_editor(', wl) - L.ndef(app, '_require_editor')
    s.append(('M9 碼層 _require_editor() 呼叫點 = 0', pf(ncall == 0), J(ncall)))
    nd, nn = dup(c)
    s.append(('M10 截圖 同輪 sha256 相同 = 0', pf(nd == 0 and nn > 0), J(nd, nn)))
    sp = doc['spec']
    s12 = L.sec(sp, r'8-4-12 ★★權限')
    ar = col_cell(s12, '存檔 / 另存 / 送審', '`admin`') or col_cell(s12, '存檔 / 另存 / 送審', 'admin')
    s.append(('①-1 8-4-12【二】admin 那一列【存檔 / 另存 / 送審】仍是【不可】', pf(bool(ar) and '不可' in ar and s12 == L.sec(L.DOCS0['spec'], r'8-4-12 ★★權限')), J(ar)))
    s.append(('①-2 8-4-15 原文對版本線逐行比不見的行 = 0', pf(L.sec(sp, r'8-4-15 ★★`admin`') == L.sec(L.DOCS0['spec'], r'8-4-15 ★★`admin`')), ''))
    t3 = [('8-4-11', L.sec(sp, r'8-4-11 ★★職責分離')), ('15-1', L.sec(sp, r'^## 15-1 七種閘')), ('12_溯源表', doc['trace'])]
    hit = {k: bool(re.search(r'已被[^\n]{0,60}(取代|更正)|【[^】\n]{0,40}(取代|更正)', t)) for k, t in t3}
    hit['12_溯源表 C-1034 那一行'] = [i + 1 for i, l in enumerate(doc['trace'].split('\n')) if 'C-1034' in l and ('更正' in l or '取代' in l)][:3]
    s.append(('①-3 三處(8-4-11 / 15-1 / 12_溯源表)逐處找得到【已標取代 / 更正】', pf(all(v for v in hit.values())), J(hit)))
    en = L.routes_calling(app, '_require_editor(', wl)
    s.append(('㈠ 機械枚舉 本體叫得到 _require_editor( 的 route = 4 支 / 4 格', pf(len(en) == 4 and sum(len(r[1]) for r in en) == 4), J(en)))
    rs = re.findall(r"ROLE_IE_EDIT\w*\s*=\s*(\([^)]*\))|role[^\n]{0,30}not in\s*(\([^)]*\))", L.pyblock(app, '_require_ie_editor') or '')
    s.append(('㈡ _require_ie_editor() 角色集 = (\'data_entry\',) 且 admin 真打 PUT /api/model/<id>/ie_row 403', X, '探針沒有打 PUT ie_row(量不到);角色集現撈 %s' % J(rs)))
    sd = L.http(d, 'admin', 'fake stage delete')
    lit = o.get('literal200')
    s.append(('㈢ admin POST /api/ie/stages/<h>/<s>/delete 現量(讀 8-4-17 取代標再判);G-204 在 07_GAP 以 ## `G-204` 起頭的節恰 1',
              pf(sd[0] == 200 if lit else (sd[0] == 403 and '8-4-17' in sp)) if gapv({'G-204': len(re.findall(r'(?m)^## `G-204`', doc['gap']))}) == P else X,
              J(sd, len(re.findall(r'(?m)^## `G-204`', doc['gap'])), '07_GAP 沒有 G-204 ⇒ 量不到' if 'G-204' not in doc['gap'] else '')))
    rsub = L.routes_calling(app, '_require_submitter(')
    want = {'/api/model/<int:model_id>/review/submit', '/api/model/<int:model_id>/review/withdraw', '/api/ie/review/submit', '/api/ie/review/withdraw'}
    s.append(('五件① _require_submitter() 只掛四格', pf({r[0] for r in rsub} == want and sum(len(r[1]) for r in rsub) == 4), J(rsub)))
    s.append(('五件② _require_editor() 本體 0 位元且呼叫點 0', pf(same(c, APP, blk('_require_editor')) and ncall == 0), J(ncall)))
    m = re.findall(r"CAN_SUBMIT\s*=\s*!!me\.user\s*&&\s*(\[[^\]]*\])", L.js_live(fs[EDIT]))
    s.append(('五件③ CAN_SUBMIT 角色集 = [\'data_entry\'];READONLY 那一行 0 位元', pf(m == ["['data_entry']"] and same(c, EDIT, line_of('READONLY = '))), J(m)))
    z4 = [same(c, LST, line_of(x)) for x in ('const CAN_EDIT', 'const CAN_MANAGE', 'const IS_AUDITOR', 'const IS_LOCKER')]
    s.append(('五件④ ctx-review 不該看到的三個角色節點數 0;CAN_EDIT / CAN_MANAGE / IS_AUDITOR / IS_LOCKER 四行 0 位元',
              pf(all(b(r, 'ctx-review', 'ctx')[0] == 0 for r in ('manager', 'admin', 'viewer')) and all(z4)), J(z4)))
    s.append(('五件⑤ atlas_i18n.js 0 位元', pf(same(c, I18N)), ''))
    sb = L.pyblock(app, '_require_submitter') or ''
    ri = {r[0] for r in L.routes_calling(app, '_require_ie_editor(')}
    s.append(('紀律㈠ 不共用 _require_ie_editor:定義各 1、呼叫點交集 0', pf(L.ndef(app, '_require_submitter') == 1 and L.ndef(app, '_require_ie_editor') == 1 and not ({r[0] for r in rsub} & ri) and '_require_ie_editor(' not in L.mask(sb)), J(sorted({r[0] for r in rsub} & ri))))
    e = d['畫面']['editor']['edit 回來之前']
    nb = sum(b('editor', i, 'early')[0] for i in ('btn-submit-review', 'btn-withdraw-review'))
    s.append(('紀律㈡ fail-open 反面量:/api/me 回來之前 editor 那兩顆節點數 ≥ 1', pf(not o.get('afteronly') and e['__me'] == {'delayed': True, 'done': False} and nb >= 1), J(e['__me'], nb)))
    g5 = gapv({'G-205': len(re.findall(r'(?m)^## `G-205`', doc['gap']))})
    s.append(('【沒做的】③ G-205 判不成立並結案、仍掛在清單上', (pf('不成立' in L.sec(sp, r'8-4-20 ★★`G-168`')) if g5 == P else g5), J(g5)))
    s.append(('判準口徑:活碼遮 COMMENT / STRING 字元(不遮整行)', pf(not wl), '遮整行' if wl else '遮字元'))
    return s


def seg03():
    rows = [
        ('① admin #btn-submit-review / #btn-withdraw-review 留在 DOM(只藏)⇒ M1 必紅', 'var', 'v173_admshow', [1],
         lambda c: (L.btn(c['d'], 'admin', 'edit', 'btn-submit-review')[0] == 1, J(L.btn(c['d'], 'admin', 'edit', 'btn-submit-review')))),
        ('② editor 兩顆都不見 ⇒ M2 必紅', 'var', 'v173_edhide', [2], None),
        ('② admin 右鍵選單沒開出來(#ctx-manage 0)⇒ M3b 必紅', 'var', 'v172_ctxnone', [4], None),
        ('② editor 右鍵 #ctx-review 不見 ⇒ M4 必紅', 'var', 'v173_edctx', [5], None),
        ('③ admin 直呼四格任一格回 200 ⇒ M5 必紅', 'var', 'v173_adm200', [6], None),
        ('③ admin GET /api/model/<id>/review 不是 200 ⇒ M5 必判分不出權限 / 參數', 'var', 'v173_admget', [6], None),
        ('③ editor 同四格回 403 ⇒ M6 必紅', 'var', 'v173_ed403', [7], None),
        ('④ 任一趟改到 ie_review 那一族一格 ⇒ M8 必紅', 'var', 'write', [9], None),
        ('④ 對照組 POST 打真 id / 母體手打 ⇒ 必判不合', 'cant', '量表的對照組 POST(editor 四格)基線本身不過(假 id 被分派閘 403,M6 不合),打真 id 那一面翻不翻區分不出', [7], None),
        ('⑤ _require_submitter() 掛到四格以外 ⇒ 必紅', 'file', [(APP, "def api_model_add_art(model_id):\n", "def api_model_add_art(model_id):\n    _require_submitter()\n", 1)], [18], None),
        ('⑤ _require_editor() 本體動一位元 ⇒ 必紅', 'file', [(APP, 'def _require_editor():\n', 'def _require_editor():\n    pass\n', 1)], [19], None),
        ('⑤ CAN_SUBMIT 角色集不是只有 data_entry ⇒ 必紅', 'file', [(EDIT, "CAN_SUBMIT = !!me.user && ['data_entry'].includes(me.user.role);", "CAN_SUBMIT = !!me.user && ['data_entry','admin'].includes(me.user.role);", 1)], [20], None),
        ('⑤ CAN_EDIT() 動一位元 ⇒ 必紅', 'file', [(LST, "const CAN_EDIT   = ()=>", "const CAN_EDIT    = ()=>", 1)], [21], None),
        ('⑤ atlas_i18n.js 動一位元 ⇒ 必紅', 'file', [(I18N, '', '\n', 0)], [22], None),
        ('⑥ _require_submitter() 呼叫 _require_ie_editor() ⇒ 必紅', 'file', [(APP, "def _require_submitter():\n", "def _require_submitter():\n    _require_ie_editor()\n", 1)], [23], None),
        ('⑦ ROLE_READY 未成立時就先 remove 那兩顆 ⇒ /api/me 回來之前 editor 節點數 0 ⇒ 必紅', 'var', 'v173_failopen', [24],
         lambda c: (c['d']['畫面']['editor']['edit 回來之前']['__me'].get('done') is False, J(c['d']['畫面']['editor']['edit 回來之前']))),
        ('⑦ 只在回來之後量 ⇒ 必判證不出 fail-open', 'gauge', {'afteronly': True}, [24], None),
        ('⑧ 活碼口徑用遮整行 ⇒ 必判口徑錯', 'gauge', {'wholeline': True}, [26], None),
        ('⑨ 機械枚舉 _require_editor( 的 route 不是恰 4 支 / 4 格 ⇒ 必判母體換了', 'file', [(APP, "def api_model_add_art(model_id):\n", "def api_model_add_art(model_id):\n    _require_editor()\n", 1)], [15], None),
        ('⑨ stage delete 對 admin 量到 403 而照本節【200】判不合 ⇒ 必判口徑錯', 'gauge', {'literal200': True}, [17], None),
        ('⑩ 改 8-4-15 原文一字 ⇒ 必紅', 'doc', [('spec', 'L1 admin 開 `/ie-edit?model_id=<真的那一顆>`', 'L1 admin 開  `/ie-edit?model_id=<真的那一顆>`', 1)], [13], None),
        ('⑩ 刪掉 8-4-11 / 15-1 / 12_溯源表 任一處取代標 ⇒ 必紅', 'doc', [('trace', '★已被 `10_SPEC` `8-4-16` 更正', '★', 1)], [14], None),
        ('⑪ G-205 從清單上拿掉 ⇒ 必紅', 'doc', [('gap', '## `G-205`', '## `G-2O5`', 1)], [25], None),
        ('⑫ 同輪兩張截圖 sha256 相同 ⇒ M10 必紅', 'gauge', {'dupshot': True}, [11], None),
    ]
    daos, base = L.run_daos(j173, rows)
    return daos, '自寫量表 j173(26 子項;㈡ 探針沒打 PUT ie_row 量不到)+ 探針 base + 7 變體;碼層 git show HEAD;規格層 10_SPEC / 07_GAP / 12_溯源表 記憶體複本'


# ───────────── 174 · SPEC §8-4-17 ─────────────
def n8a(snap):
    return sorted(r[0] for r in snap['model_ie_stage'] if r[4] not in ('None', '') and r[3] in ('0', 'False'))


def j174(c):
    d, fs, doc, o = c['d'], c['files'], c['doc'], c['opt']
    s = []
    b = lambda r, i='btn-del-stage': L.btn(d, r, 'edit', i)
    s.append(('N1 editor 未通過那一版 #btn-del-stage 節點數 1 且有面積', pf(L.seen(d, 'editor', 'edit', 'btn-del-stage')), J(b('editor'))))
    for k, r in (('N2', 'admin'), ('N3', 'manager'), ('N4', 'viewer')):
        s.append(('%s %s #btn-del-stage 節點數 0(不是 display:none)' % (k, r), pf(b(r)[0] == 0), J(b(r))))
    s.append(('N5 editor 直呼【二】那一格(假 id)不是 403', pf(L.http(d, 'editor', 'fake stage delete')[0] != 403), J(L.http(d, 'editor', 'fake stage delete'))))
    s.append(('N6 admin / manager 直呼同一格(假 id)403', pf(all(L.http(d, r, 'fake stage delete')[0] == 403 for r in ('admin', 'manager'))), ''))
    s.append(('N7 四個角色 GET /api/model/<id>/ie_stages 全 200', pf(all(L.http(d, r, 'ie_stages GET')[0] == 200 for r in L.ROLES)), J([L.http(d, r, 'ie_stages GET')[0] for r in L.ROLES])))
    a0, a1 = n8a(d['層三 前']), n8a(d['層三 後'])
    if o.get('n8a_mut'):
        a1 = a1 + ['B18']
    s.append(('N8a 兩把尺差集 {曾通過 且 is_approved=0}(model_ie_stage)動手前後相同', pf(a0 == a1), J(a0, a1)))
    app = fs[APP]
    live_del = L.pyblock(app, 'api_model_ie_stage_delete') or ''
    old_del = L.pyblock(app, 'ie_stage_delete') or ''
    s.append(('N8b 活路逐字 return jsonify(res), (200 if res.get(\'ok\') else int(res.get(\'code\', 400)));舊路 return jsonify(db.delete_ie_stage(...)) 沒帶 status',
              pf("return jsonify(res), (200 if res.get('ok') else int(res.get('code', 400)))" in live_del and re.search(r"return jsonify\(db\.delete_ie_stage\([^\n]*\)\)\s*$", old_del, re.M) is not None), J(bool(live_del), bool(old_del))))
    e5 = L.http(d, 'editor', 'fake live DELETE')
    s.append(('N5b editor 直呼活路(假 id)訊息含【這個型體沒有分派給你】', pf(e5[0] is not None and '這個型體沒有分派給你' in (e5[1] or '')), J(e5)))
    m6 = [L.http(d, r, 'fake live DELETE') for r in ('manager', 'admin', 'viewer')]
    s.append(('N6b manager / admin / viewer 直呼活路三個都 403,manager 訊息逐字【manager 無法編輯 IE 工序資料】', pf(all(h[0] == 403 for h in m6) and m6[0][1] == 'manager 無法編輯 IE 工序資料'), J(m6)))
    ok, r3, how = tab3(c, ['ie_stage', 'model_ie_stage', 'model_ie_stage_approved'])
    s.append(('N9 層三 ie_stage / model_ie_stage / model_ie_stage_approved 整表逐列逐格沒動', pf(ok), J(r3)))
    dl = L.pyblock(app, '_require_stage_deleter') or ''
    nm = L.live_count(app, '_require_manager(') - L.ndef(app, '_require_manager')
    s.append(('N10 _require_stage_deleter() 逐字 != \'data_entry\';_require_manager() 本體 0 位元;呼叫點 83', pf("!= 'data_entry'" in dl and same(c, APP, blk('_require_manager')) and nm == 83), J(nm)))
    nd, nn = dup(c)
    s.append(('N11 截圖 同輪 sha256 相同 = 0', pf(nd == 0 and nn > 0), J(nd, nn)))
    rd_ = L.routes_calling(app, '_require_stage_deleter(')
    s.append(('驗收欄① _require_stage_deleter() 只掛【二】那一格', pf(len(rd_) == 1 and rd_[0][0] == '/api/ie/stages/<int:header_id>/<int:stage_id>/delete' and rd_[0][1] == ['POST']), J(rd_)))
    nm86 = len([l for l in app.split('\n') if '_require_manager(' in l]) if o.get('grepc') else nm + 1
    s.append(('驗收欄② _require_manager 現撈(tokenize 遮字元)活碼命中 85 = 呼叫點 84 + def(本刀前口徑)', pf(nm86 == 84 and not o.get('grepc')), J(nm86)))
    ed = fs[EDIT]
    z = [same(c, EDIT, lambda s_: '\n'.join(l for l in s_.split('\n') if 'can_delete' in l)), same(c, APP, lambda s_: '\n'.join(l for l in s_.split('\n') if "s['can_delete']" in l))]
    s.append(('驗收欄④ can_delete 那一段 0 位元', pf(all(z)), J(z)))
    np_ = L.js_live(ed).count('if(ROLE_READY && !CAN_DELSTAGE){')
    s.append(('驗收欄 ③-b 不該看到就 remove 量兩個施加點(恰 2 處)', pf(np_ == 2), J(np_)))
    paths = [h['path'] for h in d['HTTP'] if h['格'] in ('fake stage delete', 'fake live DELETE')]
    if o.get('realid'):
        paths = paths + ['/api/model/%d/ie_stages/%d' % (d['母體']['M2']['mid'], d['母體']['M2']['sid'])]
    s.append(('快照四列① 整趟一律打 999999;前後逐表快照異動 0 張', pf(all('999999' in p for p in paths) and ok), J(len(paths))))
    return s


def seg04():
    rows = [
        ('① 拿掉 editor 的 #btn-del-stage ⇒ N1 必紅', 'var', 'v174_edhide', [1], None),
        ('② admin / manager / viewer 的 #btn-del-stage 留在 DOM(只藏)⇒ N2~N4 必紅', 'var', 'v174_hide', [2, 3, 4],
         lambda c: (L.btn(c['d'], 'admin', 'edit', 'btn-del-stage')[0] == 1, J(L.btn(c['d'], 'admin', 'edit', 'btn-del-stage')))),
        ('③ editor 直呼【二】那一格(假 id)回 403 ⇒ N5 必紅', 'var', 'v174_ed403', [5], None),
        ('③ 少了 N5 ⇒【全部都被擋】也會過 ⇒ 必判不算數', 'cant', '基線本身不過,翻紅無從區分(基線 N5 editor 假 id 被分派閘擋 403)', [5], None),
        ('④ admin 或 manager 直呼同一格回非 403 ⇒ N6 必紅', 'var', 'v174_adm200', [6], None),
        ('④ 對照組四個角色 GET ie_stages 任一個不是 200 ⇒ N7 必紅', 'var', 'getstages', [7], None),
        ('⑤ 照原 N8 打真 id ⇒ 必判不合', 'gauge', {'realid': True}, [19], None),
        ('⑤ N8a 兩把尺差集動手前後不同 ⇒ 必紅', 'gauge', {'n8a_mut': True}, [8], None),
        ('⑤ N8b 活路那一支回不出 409 ⇒ 必紅', 'fnfile', (APP, 'api_model_ie_stage_delete', "return jsonify(res), (200 if res.get('ok') else int(res.get('code', 400)))", "return jsonify(res)"), [9], None),
        ('⑥ N5b editor 直呼活路被角色閘擋(訊息不是【這個型體沒有分派給你】)⇒ 必紅', 'var', 'v174_n5b', [10], None),
        ('⑥ N6b manager 直呼活路非 403 ⇒ 必紅', 'var', 'v174_n6b', [11], None),
        ('⑦ 任一趟改到 ie_stage / model_ie_stage / model_ie_stage_approved 一格 ⇒ N9 必紅', 'var', 'write', [12], None),
        ('⑧ _require_stage_deleter() 不是逐字 != \'data_entry\' ⇒ N10 必紅', 'fnfile', (APP, '_require_stage_deleter', "u['role'] != 'data_entry'", "u['role'] not in ('data_entry', 'admin')"), [13], None),
        ('⑧ _require_stage_deleter 掛到【二】以外 ⇒ 必紅', 'file', [(APP, "def api_model_add_art(model_id):\n", "def api_model_add_art(model_id):\n    _require_stage_deleter()\n", 1)], [15], None),
        ('⑧ 呼叫點數照抄 C-1033 的 86(grep -c 整行口徑)⇒ 必判口徑錯', 'gauge', {'grepc': True}, [16], None),
        ('⑧ can_delete 那一段動一位元 ⇒ 必紅', 'file', [(APP, "s['can_delete'] = not db.model_stage_ever_approved(model_id, s['id'])", "s['can_delete'] = not  db.model_stage_ever_approved(model_id, s['id'])", 1)], [17], None),
        ('⑨ 不該看到就 remove 只放一處 ⇒ 必紅', 'file', [(EDIT, "  if(ROLE_READY && !CAN_DELSTAGE){\n    const db2_ = $('btn-del-stage');", "  if(false){\n    const db2_ = $('btn-del-stage');", 1)], [18], None),
        ('⑩ 前後逐表快照比異動 ≠ 0 張 ⇒ 必紅', 'var', 'write', [19], None),
        ('⑪ 同輪兩張截圖 sha256 相同 ⇒ N11 必紅', 'gauge', {'dupshot': True}, [14], None),
    ]
    daos, base = L.run_daos(j174, rows)
    return daos, '自寫量表 j174(20 子項;N8a 兩把尺在 model_ie_stage 上算:曾通過 = approved_at 非空,現在不是 = is_approved=0 —— 條文寫 ie_stage,ie_stage 沒有 approved_at 欄,照實記口徑)+ 探針 base + 7 變體'


# ───────────── 175 · SPEC §8-4-18 ─────────────
REDLINE = "    # err = _require_editor()\n"


def j175(c):
    d, fs, doc, o = c['d'], c['files'], c['doc'], c['opt']
    s = []
    app = fs[APP]
    wl = o.get('wholeline', False)
    lv = L.live_count(app, '_require_editor(', wl)
    raw = app.count('_require_editor(')
    s.append(('P1 _require_editor( 活碼命中 = 1(只剩 def)', pf(lv == 1), J(lv)))
    s.append(('P2 那 4 行原文以註解形式逐行仍在(strip 去註解符後逐字相同)', pf(len([l for l in app.split('\n') if l.strip().lstrip('#').strip() == 'err = _require_editor()' and l.strip().startswith('#')]) == 4), ''))
    s.append(('P3 _require_editor() 本體與動手之前逐位元相同', pf(same(c, APP, blk('_require_editor'))), ''))
    ns = L.live_count(app, '_require_submitter(') - L.ndef(app, '_require_submitter')
    s.append(('P4 _require_submitter( 活碼呼叫點 = 4', pf(ns == 4), J(ns)))
    want = {'editor': [400, 200, 200, 200], 'manager': [403] * 4, 'admin': [403] * 4, 'viewer': [403] * 4}
    got = {r: [L.http(d, r, 'fake ' + g)[0] for g in G4] for r in L.ROLES}
    s.append(('P5 四個角色 × 四格(假 id)與【二】那張表逐格相同(editor G1 400、其餘 200;另三個角色 403)', pf(got == want), J(got)))
    s.append(('P6 對照組 四個角色 GET /api/model/<id>/review 200', pf(all(L.http(d, r, 'review GET')[0] == 200 for r in L.ROLES)), J([L.http(d, r, 'review GET')[0] for r in L.ROLES])))
    bb = lambda r, i: L.btn(d, r, 'edit', i)
    p7 = (L.seen(d, 'editor', 'edit', 'btn-submit-review') or L.seen(d, 'editor', 'edit', 'btn-withdraw-review')) and \
        all(bb(r, i)[0] == 0 for r in ('admin', 'manager', 'viewer') for i in ('btn-submit-review', 'btn-withdraw-review'))
    s.append(('P7 editor 兩顆 ≥ 1 且有面積;admin / manager / viewer 各 0', pf(p7), J({r: [bb(r, 'btn-submit-review')[0], bb(r, 'btn-withdraw-review')[0]] for r in L.ROLES})))
    s.append(('P7b 同輪錨 admin #stage-sel = 1', pf(bb('admin', 'stage-sel')[0] == 1), J(bb('admin', 'stage-sel'))))
    ok, r3, how = tab3(c, ['ie_review'])
    s.append(('P8 層三 ie_review 那一族整表逐列逐格沒動', pf(ok), J(r3)))
    nd, nn = dup(c)
    s.append(('P9 截圖 同輪 sha256 相同 = 0', pf(nd == 0 and nn > 0), J(nd, nn)))
    tree = d['_variant']['樹']
    t0 = os.path.getmtime(os.path.join(L.PBOX, d['_variant']['變體'], 'variant.json')) - 600
    out_scope = [APP, DBPY, EDIT, LST, RQ, I18N]
    late = [f for f in out_scope if os.path.getmtime(os.path.join(tree, f)) > t0]
    s.append(('P10 範圍外那幾支(那一趟起站的樹)晚於本圈開場 = 0 份', pf(not late), J(late)))
    s.append(('驗收欄① 口徑對照組:同一份檔遮整行跑出的數與遮字元不一樣(5 / 9 那一型)', pf(L.live_count(app, '_require_editor(', True) != L.live_count(app, '_require_editor(') and not wl and raw >= 5), J(L.live_count(app, '_require_editor(', True), lv, raw)))
    shape = []
    for m in L.ROUTE.finditer(app):
        if m.group('path') in ('/api/model/<int:model_id>/review/submit', '/api/model/<int:model_id>/review/withdraw', '/api/ie/review/submit', '/api/ie/review/withdraw'):
            body = L.pyblock(app, m.group('fn')) or ''
            i1, i2 = body.find('# err = _require_editor()'), body.find('err = _require_submitter()')
            shape.append((m.group('path'), i1 >= 0 and i2 > i1))
    s.append(('驗收欄③ 那四處形狀:舊那一行在前、err = _require_submitter() 在後(逐處)', pf(len(shape) == 4 and all(x[1] for x in shape)), J(shape)))
    hl = d.get('health 連續', [])
    s.append(('驗收欄⑥ 站真的 stop+start 過、health 連 3 次 200(穩)', pf(not o.get('health1') and hl[-3:] == [200, 200, 200]), J(hl if not o.get('health1') else hl[:1])))
    sp = doc['spec']
    s153 = L.sec(sp, r'^## 15-3 流程端點')
    l3 = [l for l in s153.split('\n') if re.search(r'/api/\S+\s+(POST|GET)\s+_require_editor\s*$', l)]
    gp = doc['gap']
    g = {k: len(re.findall(r'(?m)^## `%s`' % k, gp)) for k in ('G-168', 'G-205', 'G-206', 'G-208', 'G-209')}
    s.append(('八件① 本體仍在且活碼呼叫點 0;② 15-3 那 3 行仍寫 _require_editor 且表後有更正標',
              pf(L.pyblock(app, '_require_editor') is not None and lv - 1 == 0 and len(l3) == 3 and re.search(r'更正|取代', s153.split(l3[-1])[-1][:3000] if l3 else '') is not None), J(len(l3))))
    s.append(('八件③④ G-168 / G-205 / G-206 / G-208 / G-209 仍在清單', gapv(g), J(g)))
    return s


def seg05():
    rows = [
        ('① 那 4 行 err = _require_editor() 留成活碼 ⇒ P1 必紅', 'file', [(APP, REDLINE, "    err = _require_editor()\n", 4)], [1], None),
        ('② 那 4 行整行刪掉(不是留成註解)⇒ P2 必紅、【不遮命中 ≥ 5】必紅', 'file', [(APP, REDLINE, "", 4)], [2, 12], None),
        ('② 只量【活碼 1】而沒翻 ⇒ 必判被整行刪掉騙過', 'file', [(APP, REDLINE, "", 4)], [12], None),
        ('③ _require_editor() 本體動一位元 ⇒ P3 必紅', 'file', [(APP, 'def _require_editor():\n', 'def _require_editor():\n    pass\n', 1)], [3], None),
        ('③ _require_submitter( 活碼呼叫點不是恰 4 ⇒ P4 必紅', 'file', [(APP, "def api_model_add_art(model_id):\n", "def api_model_add_art(model_id):\n    _require_submitter()\n", 1)], [4], None),
        ('④ 讓後一行移到前一行之前 ⇒ 必紅', 'file', [(APP, '一律送不出去。"""\n    # err = _require_editor()\n', '一律送不出去。"""\n', 1),
                                                   (APP, "    err = _require_submitter()\n    if err: return err\n    err = _require_model_assigned(model_id, '送審')", "    err = _require_submitter()\n    # err = _require_editor()\n    if err: return err\n    err = _require_model_assigned(model_id, '送審')", 1)], [13], None),
        ('⑤ 口徑對照組:用遮整行跑出的數與遮字元相同 ⇒ 必判那把尺沒在遮', 'gauge', {'wholeline': True}, [12], None),
        ('⑥ 4×4 表任一格改前改後不同 ⇒ P5 必紅', 'var', 'v173_adm200', [5], None),
        ('⑥ s7ed G1 變成 403 ⇒ 必紅', 'var', 'v173_ed403', [5], None),
        ('⑥ 對照組 GET review 任一角色不是 200 ⇒ P6 必紅', 'var', 'v173_admget', [6], None),
        ('⑦ editor 那兩顆不見 ⇒ P7 必紅', 'var', 'v173_edhide', [7], None),
        ('⑦ admin 那一顆留在 DOM ⇒ P7 必紅', 'var', 'v173_admshow', [7], None),
        ('⑦ admin #stage-sel = 0 ⇒ P7b 必紅', 'var', 'v175_nosel', [8], None),
        ('⑧ 任一趟改到 ie_review 那一族一格 ⇒ P8 必紅', 'var', 'write', [9], None),
        ('⑨ 範圍外那幾支任一支晚於本圈開場 ⇒ P10 必紅', 'var', 'v175_nosel', [11], None),
        ('⑩ health 只查一次 ⇒ 量到的結果必判不算數', 'gauge', {'health1': True}, [14], None),
        ('⑪ _require_editor() 本體被刪 ⇒ 必紅', 'file', [(APP, 'def _require_editor():\n', 'def _b18_gone():\n', 1)], [15], None),
        ('⑪ 15-3 那 3 行原文被刪 ⇒ 必紅', 'doc', [('spec', '撤回      /api/ie/review/withdraw         POST  _require_editor', '撤回      /api/ie/review/withdraw         POST', 1)], [15], None),
        ('⑪ G-208 從未解清單消失 ⇒ 必紅', 'doc', [('gap', '## `G-208`', '## `G-2O8`', 1)], [16], None),
        ('⑪ 拿 s14_k8e.py / s14_roles.py 的結果當現況 ⇒ 必判不合', 'cant', '量表沒有用到那兩支尺的結果(驗收欄⑦只要求對錨 0 位元並據實記【尺比規格舊】),沒有一處讀它們結果可破 ⇒ 造不上去', [15], None),
        ('⑫ 同輪兩張截圖 sha256 相同 ⇒ P9 必紅', 'gauge', {'dupshot': True}, [10], None),
    ]
    daos, base = L.run_daos(j175, rows)
    return daos, '自寫量表 j175(15 子項)+ 探針 base + 5 變體(與 173 共用 4 個)'


# ───────────── 176 · SPEC §8-4-20 ─────────────
def j176(c):
    d, fs, doc, o = c['d'], c['files'], c['doc'], c['opt']
    s = []
    b = lambda r, i: L.btn(d, r, 'edit', i)
    s.append(('S1 editor #btn-save-as 節點數 1 且 w>0 h>0', pf(L.seen(d, 'editor', 'edit', 'btn-save-as')), J(b('editor', 'btn-save-as'))))
    for k, r in (('S2', 'manager'), ('S3', 'admin'), ('S4', 'viewer')):
        s.append(('%s %s #btn-save-as 節點數 0' % (k, r), pf(b(r, 'btn-save-as')[0] == 0), J(b(r, 'btn-save-as'))))
    s.append(('S5 同輪錨 S2~S4 那三趟 #btn-save 1 + #stage-sel 1', pf(all(b(r, 'btn-save')[0] == 1 and b(r, 'stage-sel')[0] == 1 for r in ('manager', 'admin', 'viewer'))),
              J({r: [b(r, 'btn-save')[0], b(r, 'stage-sel')[0]] for r in ('manager', 'admin', 'viewer')})))
    p6 = {r: L.http(d, r, 'fake ie_stages POST') for r in L.ROLES}
    s.append(('S6 POST /api/model/<id>/ie_stages:manager / admin / viewer 403、editor 非 403', pf(all(p6[r][0] == 403 for r in ('manager', 'admin', 'viewer')) and p6['editor'][0] != 403), J(p6)))
    s.append(('S7 四個角色 GET /api/model/<id>/ie_stages 全 200', pf(all(L.http(d, r, 'ie_stages GET')[0] == 200 for r in L.ROLES)), ''))
    ok, r3, how = tab3(c, ['ie_stage'])
    s.append(('S8 層三 ie_stage 整表逐列逐格與動手之前相同', pf(ok), J(r3)))
    nd, nn = dup(c)
    s.append(('S9 截圖 同輪 sha256 相同 0 組', pf(nd == 0 and nn > 0), J(nd, nn)))
    app = fs[APP]
    blk_ = L.pyblock(app, 'api_model_add_art') or ''
    aa = {r: L.http(d, r, 'fake add_art')[0] for r in L.ROLES}
    s.append(('S10 / ㈡ G-205:add_art 掛 _require_editplus(不是 _require_ie_editor);三個角色 200、viewer 403、admin 必須 200',
              pf('_require_editplus(' in L.mask(blk_) and '_require_ie_editor(' not in L.mask(blk_) and aa == {'editor': 200, 'manager': 200, 'admin': 200, 'viewer': 403}), J(aa)))
    z = [same(c, APP), same(c, DBPY), same(c, LST), same(c, I18N), same(c, EDIT, line_of('READONLY = '))]
    s.append(('S11 範圍外 app.py / database.py / ie_list.html / atlas_i18n.js / READONLY 那一行 0 位元', pf(all(z)), J(z)))
    ep = L.pyblock(app, '_require_editplus') or ''
    s.append(('㈠ ctxAddArt() 那一行與 api_model_add_art() 第一行各恰 1 處;_require_editplus 角色集 (admin,manager,data_entry);兩支各自定義恰 1',
              pf(fs[LST].count('async function ctxAddArt(') == 1 and app.count('def api_model_add_art(') == 1 and "('admin','manager','data_entry')" in ep.replace(' ', '') and L.ndef(app, '_require_editplus') == 1 and L.ndef(app, '_require_ie_editor') == 1), ''))
    paths = [h['path'] for h in d['HTTP'] if h['格'] == 'fake add_art']
    if o.get('realid'):
        paths.append('/api/model/%d/add_art' % d['母體']['M2']['mid'])
    ok4, r4, how4 = tab3(c, ['ie_review', 'ie_stage', 'model_ie_stage', 'model_ie_stage_approved'])
    s.append(('㈢ model_id 打假 999999 ⇒ 4 張表整表快照逐列逐格比異動 0;對照組 GET /api/models 四個角色 200', pf(all('999999' in p for p in paths) and ok4 and how4 == '逐列逐格' and all(L.http(d, r, 'models GET')[0] == 200 for r in L.ROLES)), J(r4, how4)))
    s.append(('兩趟對比(改前 / 改後)量得出改的是藏的方式', X, '改前那一份(C-1038 之前的樹)本批沒有起站量(只有 HEAD 樹)⇒ 量不到'))
    sp = doc['spec']
    s16 = L.sec(sp, r'8-4-16 ★★`admin`')
    s.append(('②-2 8-4-16【四】② 那一句原文仍在且有更正標;02_OUT 沒有為 G-205 成不成立而開的列',
              pf('★★而後端 `_require_ie_editor()` 已經 403' in s16 and '那一句 ★★是★★假的' in s16 and not [l for l in doc['out02'].split('\n') if 'G-205' in l and ('成不成立' in l or '成立' in l) and l.startswith('|')]), ''))
    gp = doc['gap']
    g = {k: len(re.findall(r'(?m)^## `%s`' % k, gp)) for k in ('G-168', 'G-202', 'G-203', 'G-204', 'G-205', 'G-206')}
    s13 = L.sec(sp, r'^#### 5-9-13-13 ').replace('★', '').replace('*', '')
    s.append(('G-168 甲:5-9-13-13 仍找得到【本節沒有裁】', pf('本節沒有裁' in s13), J('本節沒有裁' in s13)))
    s.append(('G-202 / 203 / 204 / 205 / 206 仍在清單', gapv(g), J(g)))
    return s


def seg06():
    rows = [
        ('① 拿掉 editor 的 #btn-save-as ⇒ S1 必紅', 'var', 'v176_edhide', [1], None),
        ('② manager / admin / viewer 的 #btn-save-as 留在 DOM(只藏 = 動手之前那個狀態)⇒ S2~S4 必紅', 'var', 'v176_hide', [2, 3, 4],
         lambda c: (L.btn(c['d'], 'admin', 'edit', 'btn-save-as')[0] == 1 and L.btn(c['d'], 'admin', 'edit', 'btn-save-as')[2] == 0, J(L.btn(c['d'], 'admin', 'edit', 'btn-save-as')))),
        ('② 只做改後單趟 ⇒ 必判不算數', 'cant', '基線本身量不到(兩趟對比子項 = 跑不了:改前那一份樹本批沒有起站)', [14], None),
        ('③ 那三趟整頁沒畫出來(#btn-save 或 #stage-sel = 0)⇒ S5 必紅', 'var', 'v176_noload', [5], None),
        ('④ manager / admin / viewer 直打 POST ie_stages 回非 403 ⇒ S6 必紅', 'var', 'v176_post', [6], None),
        ('④ editor 回 403 ⇒ S6 對照組必紅', 'var', 'v176_ed403', [6], None),
        ('④ 對照組 GET ie_stages 任一角色不是 200 ⇒ S7 必紅', 'var', 'getstages', [7], None),
        ('⑤ 任一趟改到 ie_stage 一格 ⇒ S8 必紅', 'var', 'write', [8], None),
        ('⑥ api_model_add_art() 改掛 _require_ie_editor() / admin 那一格變成 403 ⇒ 必紅', 'var', 'v176_addart', [10], None),
        ('⑥ ctxAddArt() 撈到不是恰 1 處 ⇒ 必紅', 'file', [(LST, 'async function ctxAddArt(mid){', 'async function ctxAddArt(mid){}\nasync function ctxAddArt(mid){', 1)], [12], None),
        ('⑥ model_id 打真 id / 只比列數 ⇒ 必判不算數', 'gauge', {'realid': True, 'rowcount': True}, [13], None),
        ('⑦ 範圍外 database.py 動一位元 ⇒ S11 必紅', 'file', [(DBPY, '', '\n', 0)], [11], None),
        ('⑧ 8-4-16【四】② 那一句原文被刪 ⇒ 必紅', 'doc', [('spec', '★★而後端 `_require_ie_editor()` 已經 403', '★★', 1)], [15], None),
        ('⑧ 02_OUT 出現為 G-205 成不成立而開的列 ⇒ 必紅', 'doc', [('out02', '', '\n| B18 | G-205 成不成立 | 要 Jim 裁 |\n', 0)], [15], None),
        ('⑨ G-202 從清單消失 ⇒ 必紅', 'doc', [('gap', '## `G-202`', '## `G-2O2`', 1)], [17], None),
        ('⑨ 5-9-13-13【本節沒有裁】那一句拿掉 ⇒ 必紅', 'doc', [('spec', '★★本節★沒有裁 —— ★★那是另一題', '★★那是另一題', 1)], [16], None),
        ('⑩ 同輪截圖 sha256 有相同 ⇒ S9 必紅', 'gauge', {'dupshot': True}, [9], None),
    ]
    daos, base = L.run_daos(j176, rows)
    return daos, '自寫量表 j176(16 子項;兩趟對比量不到)+ 探針 base + 3 變體(getstages / write 與 174 共用)'


SEGS = {1: (seg01, False), 2: (seg02, False), 3: (seg03, False), 4: (seg04, False), 5: (seg05, False), 6: (seg06, False)}
try:
    import redrun_b18_rest as REST     # noqa: E402  177~180
    SEGS.update(REST.SEGS)
except ImportError:
    pass

if __name__ == '__main__':
    sys.exit(R.main(18, SEGS, sys.argv[1:]))
