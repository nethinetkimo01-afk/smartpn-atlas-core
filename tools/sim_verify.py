# -*- coding: utf-8 -*-
"""sim_verify.py -- 5140 模擬資料的自驗(只讀):頁簽值 vs 編輯頁合計逐欄對照、60/120 關係、效率對比手算、截圖。
用法:python tools\\sim_verify.py        輸出:D:\\smartpn-datacenter\\DC\\5_產出\\更新包\\模擬資料_20261008\\(驗證輸出.txt、截圖\\)"""
# ★【作廢 2026-10-12】夜間工單 20261012 第三項:本檔依附 2026-10-08『5140 模擬資料』(GD-M3 / GD-M4 / SIM-* 與固定 model_id、版本號);
#   該批模擬資料已依清單清掉、5140 已清空重匯(Model 欄全空、無 GD-/SIM- 鞋型)⇒ 前提不存在,不是缺陷。
#   預設不跑(印 [作廢]、不計綠紅);不刪檔、斷言一字未改。要看舊行為:環境變數 ATLAS_LEGACY_SIMDATA=1(需先自行放回模擬資料)。
import os as _os, sys as _sys
if _os.environ.get('ATLAS_LEGACY_SIMDATA') != '1':
    print('[作廢] %s:依附已清掉的 2026-10-08 模擬資料(GD-/SIM- 鞋型與固定 id),不跑、不計綠紅。' % _os.path.basename(__file__))
    _sys.exit(0)
import http.cookiejar
import json
import math
import os
import re
import sys
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BASE = 'http://127.0.0.1:5140'
OUT = r'D:\smartpn-datacenter\DC\5_產出\更新包\模擬資料_20261008'
SHOT = os.path.join(OUT, '截圖')
os.makedirs(SHOT, exist_ok=True)
LINES = []
SEGS = ('cutting', 'stitching', 'assembly', 'stf')
SEGN = {'cutting': '裁斷', 'stitching': '針車', 'assembly': '成型', 'stf': 'STF'}


def P(s=''):
    print(s)
    LINES.append(s)


class S:
    def __init__(self, user):
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.call('/api/login', {'username': user, 'password': 'sim2026'})

    def call(self, path, body=None):
        req = urllib.request.Request(BASE + path, data=(json.dumps(body).encode() if body is not None else None), headers={'Content-Type': 'application/json'})
        with self.op.open(req, timeout=60) as r:
            return json.loads(r.read().decode('utf-8'))


def same(a, b, tol=1e-9):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def f(v, nd=4):
    return '—' if v is None else ('%.*f' % (nd, v))


def main():
    m = S('manager')
    summ = m.call('/api/ie_summary')
    rows = summ['rows']
    cfg = summ['config']
    mid_of = {r['model_key']: r['model_id'] for r in rows}
    # 編輯頁(鎖定版)各段合計 —— 獨立於 ie_summary 的答案
    import sqlite3
    c = sqlite3.connect('file:D:/smartpn-station/station.db?mode=ro', uri=True)
    appr = {(a, b): s for a, b, s in c.execute('SELECT model_id, eolr, stage_id FROM model_ie_stage_approved')}
    c.close()
    edit = {}
    for r in rows:
        k = (r['model_id'], r['eolr'])
        if r['locked'] and k not in edit:
            edit[k] = {seg: m.call('/api/model/%d/ie?eolr=%d&segment=%s&stage_id=%d' % (r['model_id'], r['eolr'], seg, appr[k])) for seg in SEGS}

    P('═' * 100)
    P('二、人數 / PPH / 標時 三個頁簽 vs 編輯頁各段合計(逐欄)——只列 GD-M3 與 SIM-M2 兩顆的 60 / 120(其餘列的比對結果在最後一行總計)')
    P('═' * 100)
    tot = bad = 0
    for r in rows:
        if not r['locked']:
            continue
        ed = edit[(r['model_id'], r['eolr'])]
        ea = {s: ed[s].get('seg_actual') for s in SEGS}
        es = {s: ed[s].get('seg_ie_sec') for s in SEGS}
        csa_raw = sum(ea[s] for s in ('cutting', 'stitching', 'assembly'))
        c2b_raw = csa_raw + ea['stf']
        exp = {  # (頁簽, 欄) → (頁簽值, 編輯頁推出來的值)
            **{('人數', SEGN[s]): (r['hc'][s], ea[s]) for s in SEGS},
            ('人數', 'CSA(進位)'): (r['hc']['csa'], math.ceil(round(csa_raw, 6))), ('人數', 'C2B(進位)'): (r['hc']['c2b'], math.ceil(round(c2b_raw, 6))),
            ('PPH', '裁斷+針車'): (r['pph']['cs'], r['eolr'] / (ea['cutting'] + ea['stitching'])), ('PPH', '成型'): (r['pph']['assembly'], r['eolr'] / ea['assembly']),
            ('PPH', 'STF'): (r['pph']['stf'], r['eolr'] / ea['stf']), ('PPH', 'CSA'): (r['pph']['csa'], r['eolr'] / csa_raw), ('PPH', 'C2B'): (r['pph']['c2b'], r['eolr'] / c2b_raw),
            **{('標時', SEGN[s]): (r['std'][s], es[s]) for s in SEGS}, ('標時', '四部門總標時'): (r['std']['total'], sum(es.values())),
        }
        show = r['model_key'] in ('GD-M3', 'SIM-M2') and r['art'] in ('A-301', 'SIM-A201')
        if show:
            P('')
            P('▌%s / %s / EOLR %d(版本 #%d)' % (r['model_key'], r['art'], r['eolr'], appr[(r['model_id'], r['eolr'])]))
            P('  %-6s %-12s %16s %16s  %s' % ('頁簽', '欄', '頁簽值', '編輯頁合計', '相同?'))
        for (tab, col), (a, b) in exp.items():
            ok = (a == b) if (isinstance(a, int) and not isinstance(a, bool)) else same(a, b)
            tot += 1
            bad += 0 if ok else 1
            if show:
                P('  %-6s %-12s %16s %16s  %s' % (tab, col, f(a, 6) if not isinstance(a, int) else str(a), f(b, 6) if not isinstance(b, int) else str(b), '相同' if ok else '★不同'))
    P('')
    P('全部有鎖定版的列(%d 列)逐欄比對 %d 格:不同 %d 格' % (len([r for r in rows if r['locked']]), tot, bad))

    P('')
    P('═' * 100)
    P('三、60 與 120 實際數字(補正單第一節那張表的對照)')
    P('═' * 100)
    for mk, art in (('SIM-M1', 'SIM-A101'), ('GD-M3', 'A-301')):
        a = [r for r in rows if r['model_key'] == mk and r['art'] == art and r['eolr'] == 60][0]
        b = [r for r in rows if r['model_key'] == mk and r['art'] == art and r['eolr'] == 120][0]
        P('')
        P('▌%s / %s%s' % (mk, art, ('(實際人數沒被人工改過 = 理論人數)' if mk == 'SIM-M1' else '(帶著規格書範例的人工實際人數)')))
        P('  %-16s %16s %16s  %s' % ('項目', 'EOLR 60', 'EOLR 120', '60 與 120'))
        items = [('裁斷+針車 PPH', a['pph']['cs'], b['pph']['cs']), ('成型 PPH', a['pph']['assembly'], b['pph']['assembly']), ('CSA PPH', a['pph']['csa'], b['pph']['csa']),
                 ('STF PPH', a['pph']['stf'], b['pph']['stf']), ('C2B PPH', a['pph']['c2b'], b['pph']['c2b'])]
        items += [('標時 ' + SEGN[s], a['std'][s], b['std'][s]) for s in SEGS] + [('四部門總標時', a['std']['total'], b['std']['total'])]
        for nm, x, y in items:
            P('  %-16s %16s %16s  %s' % (nm, f(x, 6), f(y, 6), '相同' if same(x, y) else '不同'))
        P('  — 人數(實際,未進位)—')
        for s in SEGS:
            ratio = (b['hc'][s] / a['hc'][s]) if a['hc'][s] else None
            P('  %-16s %16s %16s  120 ÷ 60 = %s' % ('人數 ' + SEGN[s], f(a['hc'][s], 6), f(b['hc'][s], 6), f(ratio, 6)))
    P('')
    P('')
    P('  ▌逐項對照 規格書修正單_20261008c 的對照表(用 SIM-M1:實際人數沒被人工改過,最乾淨的一顆)')
    a = [r for r in rows if r['model_key'] == 'SIM-M1' and r['art'] == 'SIM-A101' and r['eolr'] == 60][0]
    b = [r for r in rows if r['model_key'] == 'SIM-M1' and r['art'] == 'SIM-A101' and r['eolr'] == 120][0]
    ratio = lambda s_: b['hc'][s_] / a['hc'][s_]
    exp = [('裁斷+針車 PPH', same(a['pph']['cs'], b['pph']['cs']), True, '相同'), ('成型 PPH', same(a['pph']['assembly'], b['pph']['assembly']), False, '不同'),
           ('STF PPH', same(a['pph']['stf'], b['pph']['stf']), False, '不同'), ('CSA PPH', same(a['pph']['csa'], b['pph']['csa']), False, '不同'),
           ('C2B PPH', same(a['pph']['c2b'], b['pph']['c2b']), False, '不同'), ('四段標時與總標時', all(same(a['std'][k], b['std'][k]) for k in a['std']), True, '相同'),
           ('裁斷人數 120÷60 = 2', same(ratio('cutting'), 2.0), True, '成比例(2 倍)'), ('針車人數 120÷60 = 2', same(ratio('stitching'), 2.0), True, '成比例(2 倍)'),
           ('成型人數 不是 2 倍', not same(ratio('assembly'), 2.0), True, '不成比例'), ('STF 人數 相同', same(ratio('stf'), 1.0), True, '相同'),
           ('CSA 人數 不是 2 倍', not same((b['hc']['csa'] / a['hc']['csa']), 2.0, 1e-3), True, '不成比例'), ('C2B 人數 不是 2 倍', not same((b['hc']['c2b'] / a['hc']['c2b']), 2.0, 1e-3), True, '不成比例')]
    nbad_c = 0
    P('  %-22s %-14s %-10s' % ('項目', '10-08c 預期', '實際'))
    for nm, got, want, txt in exp:
        ok = (got == want)
        nbad_c += 0 if ok else 1
        P('  %-22s %-14s %-10s %s' % (nm, txt, ('符合' if ok else '★不符'), ''))
    P('  → 與 10-08c 對照表不符的項目:%d' % nbad_c)
    bad += nbad_c
    P('')
    P('═' * 100)
    P('四、效率對比手算核對(常數取設定檔:233、0.8;編制人數 76.6 / 49.1 / 40.08)')
    P('═' * 100)
    for mk, art, e in (('GD-M3', 'A-301', 60), ('GD-M3', 'A-301', 120), ('SIM-M2', 'SIM-A201', 60)):
        r = [x for x in rows if x['model_key'] == mk and x['art'] == art and x['eolr'] == e][0]
        ed = edit[(r['model_id'], e)]
        ea = {s: ed[s]['seg_actual'] for s in SEGS}
        csa_raw = ea['cutting'] + ea['stitching'] + ea['assembly']
        c2b_raw = csa_raw + ea['stf']
        cs, asm, stf = 76.6, 49.1, 40.08
        hc_csa = cs + asm
        hc_c2b = hc_csa + stf
        pph_csa, pph_c2b = e / csa_raw, e / c2b_raw
        e_csa = (cfg['target_ratio'] / hc_csa) * cfg['eff_divisor']
        e_c2b = (cfg['target_ratio'] / hc_c2b) * cfg['eff_divisor']
        eff_csa, eff_c2b = pph_csa * hc_csa / cfg['eff_divisor'], pph_c2b * hc_c2b / cfg['eff_divisor']
        P('')
        P('▌%s / %s / EOLR %d' % (mk, art, e))
        P('  ① 編制人數 CSA = CS + Assembly = %s + %s = %s' % (cs, asm, hc_csa))
        P('  ② 編制人數 C2B = CSA + Stockfitting = %s + %s = %s' % (hc_csa, stf, hc_c2b))
        P('  ③ CSA 人數(編輯頁,未進位)= %s + %s + %s = %.6f;C2B 人數 = %.6f + %s = %.6f' % (f(ea['cutting'], 6), f(ea['stitching'], 6), f(ea['assembly'], 6), csa_raw, csa_raw, f(ea['stf'], 6), c2b_raw))
        P('  ④ CSA PPH = EOLR ÷ CSA 人數 = %d ÷ %.6f = %.6f;C2B PPH = %d ÷ %.6f = %.6f' % (e, csa_raw, pph_csa, e, c2b_raw, pph_c2b))
        P('  ⑤ E-PPH CSA = (0.8 ÷ %s) × 233 = %.6f;E-PPH C2B = (0.8 ÷ %s) × 233 = %.6f' % (hc_csa, e_csa, hc_c2b, e_c2b))
        P('  ⑥ Diff CSA = %.6f − %.6f = %.6f;Diff C2B = %.6f − %.6f = %.6f' % (pph_csa, e_csa, pph_csa - e_csa, pph_c2b, e_c2b, pph_c2b - e_c2b))
        P('  ⑦ Eff CSA = CSA PPH × 編制人數 CSA ÷ 233 = %.6f × %s ÷ 233 = %.6f;Eff C2B = %.6f × %s ÷ 233 = %.6f' % (pph_csa, hc_csa, eff_csa, pph_c2b, hc_c2b, eff_c2b))
        chk = [('編制人數 CSA', r['eff']['hc_csa'], hc_csa), ('編制人數 C2B', r['eff']['hc_c2b'], hc_c2b), ('E-PPH CSA', r['eff']['e_pph_csa'], e_csa), ('E-PPH C2B', r['eff']['e_pph_c2b'], e_c2b),
               ('Diff CSA', r['eff']['diff_csa'], pph_csa - e_csa), ('Diff C2B', r['eff']['diff_c2b'], pph_c2b - e_c2b), ('Eff CSA', r['eff_csa'], eff_csa), ('Eff C2B', r['eff_c2b'], eff_c2b)]
        P('  系統頁簽值 vs 手算:' + ';'.join('%s %s/%s %s' % (n, f(a, 6), f(b, 6), '✓' if same(a, b) else '✗') for n, a, b in chk))
    open(os.path.join(OUT, '驗證輸出.txt'), 'w', encoding='utf-8').write('\n'.join(LINES) + '\n')
    return bad


def shots():
    from playwright.sync_api import sync_playwright
    TABS = [('hc', '人數'), ('pph', 'PPH'), ('std', '標時'), ('eff', '效率對比'), ('info', '鞋型資訊')]
    out = {}
    with sync_playwright() as p:
        br = p.chromium.launch()

        def login(user, w=1500, h=620):
            pg = br.new_page(viewport={'width': w, 'height': h})
            pg.goto(BASE + '/login')
            pg.locator('#username').fill(user)
            pg.locator('#password').fill('sim2026')
            pg.keyboard.press('Enter')
            pg.wait_for_url(re.compile(r'/(app|change-password)'), timeout=20000)
            pg.goto(BASE + '/app#ie')
            pg.wait_for_load_state('networkidle')
            pg.wait_for_timeout(2500)
            fr = [f for f in pg.frames if f.locator('#gtabs').count()][0]
            return pg, fr
        pg, fr = login('manager')
        for k, nm in TABS:
            fr.locator('button.gtab[data-gtab=%s]' % k).click()
            pg.wait_for_timeout(300)
            pg.screenshot(path=os.path.join(SHOT, '1_%s頁簽.png' % nm))
        # 60/120 兩列合併(人數頁簽,放大到表頭 + 前幾列)
        fr.locator('button.gtab[data-gtab=hc]').click()
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(SHOT, '2_60與120兩列合併.png'), clip={'x': 0, 'y': 150, 'width': 1400, 'height': 260})
        out['merge'] = fr.evaluate("[...document.querySelectorAll('#grid tbody tr.mrow[data-key=\"GD-M3\"]')].map(r=>[r.dataset.eolr,[...r.cells].filter(c=>c.rowSpan>1).map(c=>c.className+':'+c.rowSpan).join(',')])")
        pg.close()
        # 捲動位置不變:把視窗壓矮,捲到底之後切五個頁簽
        pg, fr = login('manager', 1500, 330)
        wrap = lambda: fr.evaluate("document.querySelector('.wrap').scrollTop")
        fr.evaluate("()=>{const w=document.querySelector('.wrap'); w.scrollTop = w.scrollHeight}")
        pg.wait_for_timeout(300)
        before = wrap()
        seen = [before]
        topkey = lambda: fr.evaluate("(()=>{const w=document.querySelector('.wrap').getBoundingClientRect().top+40; const r=[...document.querySelectorAll('#grid tbody tr.mrow')].find(x=>x.getBoundingClientRect().bottom>w); return r.dataset.key+'/'+r.dataset.art+'/'+r.dataset.eolr})()")
        keys = [topkey()]
        for k, nm in TABS[1:] + TABS[:1]:
            fr.locator('button.gtab[data-gtab=%s]' % k).click()
            pg.wait_for_timeout(300)
            seen.append(wrap())
            keys.append(topkey())
            if nm == 'PPH':
                pg.screenshot(path=os.path.join(SHOT, '3_捲到底切頁簽後位置不變_PPH頁簽.png'))
        pg.screenshot(path=os.path.join(SHOT, '3_捲到底切頁簽後位置不變_回到人數頁簽.png'))
        out['scroll'] = {'scrollTop_each_tab': seen, 'top_row_each_tab': keys}
        pg.close()
        # editor 9 欄 / 其他角色 8 欄
        for who, w in (('editor', 'editor_9欄'), ('manager', 'manager_8欄'), ('viewer', 'viewer_8欄')):
            pg, fr = login(who)
            out[w] = fr.evaluate("[...document.querySelectorAll('#grid thead th[data-col]')].map(t=>t.textContent.trim())")
            pg.screenshot(path=os.path.join(SHOT, '4_%s.png' % w))
            pg.close()
        br.close()
    return out


if __name__ == '__main__':
    bad = main()
    o = shots()
    P('')
    P('═' * 100)
    P('五、畫面驗證(真登入 5140)')
    P('═' * 100)
    P('捲動:捲到底之後來回切五個頁簽,每個頁簽的 scrollTop = %s;視窗最上面那一列 = %s' % (o['scroll']['scrollTop_each_tab'], o['scroll']['top_row_each_tab']))
    P('  → 位置不變:%s;最上面那一列不變:%s' % (len(set(o['scroll']['scrollTop_each_tab'])) == 1, len(set(o['scroll']['top_row_each_tab'])) == 1))
    P('60/120 合併:GD-M3 兩列的 rowspan 格 = %s' % o['merge'])
    for w in ('editor_9欄', 'manager_8欄', 'viewer_8欄'):
        P('%s:%d 欄 %s' % (w, len(o[w]), o[w]))
    open(os.path.join(OUT, '驗證輸出.txt'), 'w', encoding='utf-8').write('\n'.join(LINES) + '\n')
    sys.exit(1 if bad else 0)
