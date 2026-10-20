# -*- coding: utf-8 -*-
"""往來 020 第一項 驗收 F-a~F-m + 紅向 RF-1~RF-6(10_SPEC §5-2-F 固定區欄位篩選)。

★真畫面點擊(01_JIM做事邏輯 八 D1):篩選鈕、面板的勾選框 / 全選 / 清除 / 確定 / 取消、頁簽、工具列鈕都用 playwright 真的點;
  判讀一律讀畫面上的列(tr.mrow)與格子的字,不讀 ie_list.html 裡的 FILT / FPOP。
★列的判讀:合併格(rowspan)那幾欄只長在一組的第一列 ⇒ 本支自己沿著 rowspan 往下帶,同時檢查
  「rowspan 剛好蓋到同一個 Model 的列、沒有吃到別組、沒有超出表尾」(F-i 的判準,也套在每一次讀列)。
★沙盒:station.db 線上複本 + 另一個埠(同 lc_acceptance.Srv;沙盒內自建五角色帳號,備份 / 共享備份指暫存夾);5140 本體不動。
  F-h 需要一個 ZqĐ-77:只在沙盒複本把一個 Model 的 model_key 改成 ZqĐ-77(真資料沒有這個值)。
用法:python bf_acceptance.py --out <結果.json> [--shots <截圖夾>] [--only-pos]
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lc_acceptance as LA          # noqa: E402  Srv / USERS / PW
import c9_acceptance as C9          # noqa: E402  code_copy(紅向的程式複本)/ login

RESULTS = []
ZQ = 'ZqĐ-77'
ZQ_TYPED = 'ｚＱđ－７７'


def rec(fid, ok, got, phase='正向'):
    RESULTS.append({'id': fid, 'ok': bool(ok), 'got': got, 'phase': phase})
    print('%s %s %s' % ('✓' if ok else '✗', fid, got), flush=True)
    return bool(ok)


ROWS = r"""
() => {
  const rows = [...document.querySelectorAll('#grid tbody tr.mrow')];
  const G = ['mineflag','season-cell','shoe','mk','arts-cell','labor-cell'];
  const out = [], bad = [];
  let carry = null, left = 0;
  const txt = (tr, k) => { const td = tr.querySelector('td.' + k); return td ? td.textContent.trim() : null; };
  rows.forEach((tr, i) => {
    const sc = tr.querySelector('td.season-cell');
    if (sc) {
      if (left > 0) bad.push('第' + i + '列開新組,但上一組 rowspan 還剩 ' + left + ' 列(上一組被截斷)');
      carry = {owner: tr.dataset.model || ('pending:' + (tr.dataset.shoe || '') + (tr.dataset.header || '')), v: {}};
      G.forEach(k => { carry.v[k] = txt(tr, k); });
      left = Number(sc.getAttribute('rowspan') || 1);
    } else if (left <= 0) {
      bad.push('第' + i + '列沒有合併格、也不在任何 rowspan 裡');
    } else if ((tr.dataset.model || '') !== carry.owner) {
      bad.push('第' + i + '列(Model ' + tr.dataset.model + ')被 Model ' + carry.owner + ' 的 rowspan 吃進去');
    }
    left--;
    out.push({model: tr.dataset.model || '', eolrA: tr.dataset.eolr || '', owner: carry ? carry.owner : '',
              mine: carry ? carry.v['mineflag'] : null, season: carry ? carry.v['season-cell'] : null,
              shoe: carry ? carry.v['shoe'] : null, mk: carry ? carry.v['mk'] : null, art: carry ? carry.v['arts-cell'] : null,
              labor: carry ? carry.v['labor-cell'] : null,
              eolr: txt(tr, 'eolr-cell'), effcsa: txt(tr, 'effcsa-cell'), effc2b: txt(tr, 'effc2b-cell')});
  });
  if (left > 0) bad.push('最後一組 rowspan 超出表尾 ' + left + ' 列');
  const w = document.querySelector('.wrap');
  return {rows: out, bad: bad, scroll: w ? w.scrollTop : -1, nomatch: !!document.getElementById('st-nomatch')};
}
"""


def norm(s):
    import unicodedata
    return unicodedata.normalize('NFKC', s or '').lower()


def blank(s):
    return (s or '').strip() in ('', '—')


def pick_term(rows):
    """沒給 BF_SEARCH 時,從畫面列挑一個鞋名開頭的字當搜尋詞:搜得到 2 個以上季度、又擋得掉一部分季度(F-d / F-g 的前提)。"""
    alls = set(x['season'] for x in rows if not blank(x['season']))
    for x in rows:
        w = (x['shoe'] or '').split(' ')[0]
        if len(w) < 4:
            continue
        hit = set(y['season'] for y in rows if not blank(y['season'])
                  and norm(w) in norm((y['shoe'] or '') + ' ' + (y['mk'] or '') + ' ' + (y['art'] or '')))
        if len(hit) >= 2 and hit != alls:
            return w
    return ''


class Page:
    def __init__(self, pg, srv):
        self.pg, self.srv = pg, srv

    def load(self):
        self.pg.goto(self.srv.base + '/ie-list')
        self.pg.wait_for_selector('#grid tbody tr.mrow', timeout=30000)
        self.pg.wait_for_timeout(400)

    def rows(self):
        return self.pg.evaluate(ROWS)

    def open(self, col):
        self.pg.locator('#grid thead th[data-col="%s"] .fbtn' % col).click()
        self.pg.wait_for_selector('#fpanel', state='visible', timeout=5000)

    def panel_vals(self):
        return self.pg.evaluate("()=>[...document.querySelectorAll('#fpanel .fp-it')].filter(l=>l.style.display!=='none').map(l=>l.textContent.trim())")

    def panel_checked(self):
        return self.pg.evaluate("()=>[...document.querySelectorAll('#fpanel .fp-it input')].map(x=>x.checked)")

    def pick(self, col, labels):
        """開該欄面板 → 清除 → 逐一點要的值 → 確定。labels 不在清單裡就回 False(不套用,按取消)。"""
        self.open(col)
        have = self.panel_vals()
        miss = [x for x in labels if x not in have]
        if miss:
            self.pg.locator('#fpanel [data-a="cancel"]').click()
            return False, have
        self.pg.locator('#fpanel [data-a="clear"]').click()
        for x in labels:
            self.pg.locator('#fpanel .fp-it').filter(has_text=re.compile('^' + re.escape(x) + '$')).locator('input').click()
        self.pg.locator('#fpanel [data-a="ok"]').click()
        self.pg.wait_for_timeout(350)
        return True, have

    def drop_first(self, col):
        """開該欄面板 → 只把清單第一個值的勾拿掉 → 確定(F-l「各篩一點」)。"""
        self.open(col)
        have = self.panel_vals()
        if len(have) < 2:                       # 只剩一個值:拿掉就沒得勾(確定會變灰),不算「篩一點」
            self.pg.locator('#fpanel [data-a="cancel"]').click()
            return None
        self.pg.locator('#fpanel .fp-it input').first.click()
        self.pg.locator('#fpanel [data-a="ok"]').click()
        self.pg.wait_for_timeout(350)
        return have[0] if have else None

    def search(self, s):
        self.pg.fill('#q', s)
        self.pg.wait_for_timeout(400)

    def clear_all(self):
        self.pg.locator('#btn-flt-clear').click()
        self.pg.wait_for_timeout(350)

    def on_btns(self):
        return self.pg.evaluate("()=>[...document.querySelectorAll('#grid .fbtn.on')].map(b=>b.getAttribute('data-fcol'))")


def db_digest(path):
    """沙盒複本每一張表的內容雜湊(F-m:篩選前後逐格相同、日誌沒有新增)。"""
    c = sqlite3.connect('file:%s?mode=ro' % path.replace('\\', '/'), uri=True)
    d = {}
    for (t,) in c.execute("select name from sqlite_master where type='table' order by name"):
        h = hashlib.sha256()
        n = 0
        for r in c.execute('select * from "%s"' % t):
            h.update(repr(r).encode('utf-8'))
            n += 1
        d[t] = (n, h.hexdigest())
    c.close()
    return d


def run_suite(srv, shots=None, phase='正向'):
    from playwright.sync_api import sync_playwright
    ok = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        # ── F-a:逐角色數鈕 ─────────────────────────────────────────────
        cnt = {}
        for role in ('editor', 'viewer', 'admin', 'manager', 'agent'):
            ctx, pg = C9.login(b, srv, role)
            P = Page(pg, srv)
            try:
                P.load()
                cnt[role] = pg.evaluate("""()=>{const th=[...document.querySelectorAll('#grid thead tr.hdr th[data-col]')];
                    return {fixed: th.length, withBtn: th.filter(t=>t.querySelectorAll('.fbtn').length===1).length,
                            total: document.querySelectorAll('#grid .fbtn').length,
                            inTabs: document.querySelectorAll('#grid thead th.g .fbtn').length}}""")
            except Exception as e:
                cnt[role] = {'err': str(e)[:120]}
            ctx.close()
        want = {'editor': 9, 'viewer': 8, 'admin': 8, 'manager': 8, 'agent': 8}
        ok['F-a'] = rec('F-a 鈕存在', all(cnt[r].get('total') == want[r] == cnt[r].get('fixed') == cnt[r].get('withBtn') and cnt[r].get('inTabs') == 0 for r in want),
                        '逐角色(期望 editor 9、其餘 8;固定區每欄一顆、右側頁簽欄 0 顆):%s' % cnt, phase)

        ctx, pg = C9.login(b, srv, 'admin')
        writes = []
        pg.on('request', lambda rq: writes.append(rq.method + ' ' + rq.url) if rq.method not in ('GET', 'HEAD') else None)
        P = Page(pg, srv)
        P.load()
        base = P.rows()
        N0 = len(base['rows'])
        rec('前提:總表有列、讀列結構無誤', N0 > 20 and not base['bad'], '%d 列;結構問題 %s' % (N0, base['bad'][:2]), phase)
        sum0 = pg.evaluate("async()=>{const r=await fetch('/api/ie_summary');return await r.text()}")
        dig0 = db_digest(srv.db)
        if shots:
            pg.screenshot(path=os.path.join(shots, '%s_0_全部列.png' % phase[:6]))

        # ── F-b:面板四件 ───────────────────────────────────────────────
        try:
            P.open('season')
            vals = P.panel_vals()
            has = pg.evaluate("""()=>({q:!!document.querySelector('#fpanel input.fp-q'),all:!!document.querySelector('#fpanel [data-a=all]'),
                clear:!!document.querySelector('#fpanel [data-a=clear]'),ok:!!document.querySelector('#fpanel [data-a=ok]'),cancel:!!document.querySelector('#fpanel [data-a=cancel]')})""")
            pg.locator('#fpanel [data-a="clear"]').click()
            after_clear = P.panel_checked()
            ok_dis = pg.locator('#fpanel [data-a="ok"]').is_disabled()
            pg.locator('#fpanel [data-a="all"]').click()
            after_all = P.panel_checked()
            pg.fill('#fpanel input.fp-q', 'FW2')
            pg.wait_for_timeout(150)
            narrowed = P.panel_vals()
            if shots:
                pg.screenshot(path=os.path.join(shots, '%s_1_季度面板.png' % phase[:6]))
            pg.locator('#fpanel [data-a="clear"]').click()          # 搜尋後清除只清看得到的
            pg.locator('#fpanel [data-a="cancel"]').click()
            closed = not pg.locator('#fpanel').is_visible()
            r1 = P.rows()
            fb = (len(vals) >= 2 and all(has.values()) and not any(after_clear) and ok_dis and all(after_all)
                  and narrowed and all('fw2' in norm(x) for x in narrowed) and len(narrowed) < len(vals)
                  and closed and len(r1['rows']) == N0 and not P.on_btns())
            ok['F-b'] = rec('F-b 面板四件齊', fb, '值清單 %d 項 %s;四件 %s;按清除後全不勾 %s 且確定變灰 %s;按全選後全勾 %s;值搜尋打 FW2 → %s;取消後面板關 %s、列數 %d→%d、篩選鈕亮 %s'
                            % (len(vals), vals[:6], has, not any(after_clear), ok_dis, all(after_all), narrowed, closed, N0, len(r1['rows']), P.on_btns()), phase)
        except Exception as e:
            ok['F-b'] = rec('F-b 面板四件齊', False, '例外 %s' % str(e)[:200], phase)

        # ── F-c:季度勾 FW26 ────────────────────────────────────────────
        done, _ = P.pick('season', ['FW26'])
        r = P.rows()
        seasons = set(x['season'] for x in r['rows'])
        bg = pg.evaluate("""()=>{const on=document.querySelector('#grid th[data-col=season] .fbtn'), off=document.querySelector('#grid th[data-col=shoe] .fbtn');
            return [on.className, getComputedStyle(on).backgroundColor, off.className, getComputedStyle(off).backgroundColor]}""")
        nFW = len(r['rows'])
        if shots:
            pg.screenshot(path=os.path.join(shots, '%s_2_季度FW26.png' % phase[:6]))
        ok['F-c'] = rec('F-c 真的篩得掉', done and 0 < nFW < N0 and seasons == {'FW26'} and not r['bad'] and bg[0] != bg[2] and bg[1] != bg[3],
                        '季度勾 FW26:列數 %d→%d,剩下的季度 %s;結構問題 %s;F-3 鈕樣子 已篩 %s / 未篩 %s' % (N0, nFW, sorted(seasons), r['bad'][:2], bg[:2], bg[2:]), phase)

        # ── F-j:切頁簽保留(接著 F-c 的篩選)──────────────────────────────
        pg.evaluate("()=>{const w=document.querySelector('.wrap'); w.scrollTop=Math.min(240, w.scrollHeight-w.clientHeight);}")
        pg.wait_for_timeout(150)
        ref = P.rows()
        keyset = [(x['model'], x['eolrA']) for x in ref['rows']]
        tabs = pg.locator('#gtabs button.gtab')
        per = []
        for i in range(tabs.count()):
            pg.locator('#gtabs button.gtab').nth(i).click()
            pg.wait_for_timeout(300)
            t = P.rows()
            per.append(([(x['model'], x['eolrA']) for x in t['rows']] == keyset, t['scroll'] == ref['scroll'], t['scroll']))
        pg.locator('#gtabs button.gtab').first.click()
        ok['F-j'] = rec('F-j 切頁簽保留', len(per) == 5 and all(a and s for a, s, _ in per) and len(keyset) == nFW and ref['scroll'] > 0,
                        '篩 FW26(%d 列)、捲到 %s 後五個頁簽逐一點:每個頁簽(列集合相同, 捲動相同, 捲動值)= %s' % (len(keyset), ref['scroll'], per), phase)

        # ── F-e:季度 FW26 + EOLR 120 ──────────────────────────────────
        done_e, eolr_vals = P.pick('eolr', ['120'])
        r = P.rows()
        nBoth = len(r['rows'])
        P.clear_all()
        P.pick('eolr', ['120'])
        n120 = len(P.rows()['rows'])
        P.clear_all()
        both_ok = all(x['season'] == 'FW26' and x['eolr'] == '120' for x in r['rows'])
        ok['F-e'] = rec('F-e 多欄 AND', done_e and nBoth > 0 and both_ok and nBoth <= nFW and nBoth <= n120 and nBoth < max(nFW, n120) and not r['bad'],
                        'FW26 + 120:%d 列(全部兩條件都符合 %s);單 FW26 %d 列、單 120 %d 列;EOLR 清單 %s' % (nBoth, both_ok, nFW, n120, eolr_vals), phase)

        # ── F-i:合併格重算 ─────────────────────────────────────────────
        pair = pg.evaluate("""()=>{const td=[...document.querySelectorAll('#grid tbody td.season-cell[rowspan="2"]')][0];
            if(!td) return null; const tr=td.parentNode; return {model:tr.dataset.model, shoe:td.parentNode.dataset.shoe};}""")
        fi = False
        got = '找不到 rowspan=2 的組'
        if pair:
            r_all = P.rows()
            grp = [x for x in r_all['rows'] if x['model'] == pair['model']]
            P.pick('eolr', ['60'])
            r = P.rows()
            g2 = [x for x in r['rows'] if x['model'] == pair['model']]
            rs = pg.evaluate("(m)=>{const tr=[...document.querySelectorAll('#grid tbody tr.mrow')].filter(t=>t.dataset.model===m)[0];"
                             "if(!tr) return null; return [...tr.querySelectorAll('td[rowspan]')].map(t=>t.className+'='+t.getAttribute('rowspan'))}", pair['model'])
            fi = (len(grp) == 2 and len(g2) == 1 and g2[0]['eolr'] == '60' and rs and all(x.endswith('=1') for x in rs) and not r['bad'])
            got = 'Model %s 原本 %d 列(EOLR %s);EOLR 只勾 60 後剩 %d 列、合併格 %s;全表結構問題 %d 筆 %s' % (
                pair['model'], len(grp), [x['eolr'] for x in grp], len(g2), rs, len(r['bad']), r['bad'][:2])
            if shots:
                pg.screenshot(path=os.path.join(shots, '%s_3_EOLR只60.png' % phase[:6]))
            P.clear_all()
        ok['F-i'] = rec('F-i 合併格重算', fi, got, phase)

        # ── F-f:(空白)────────────────────────────────────────────────
        done_f, cs_vals = P.pick('effcsa', ['(空白)'])
        r = P.rows()
        ok['F-f'] = rec('F-f 空白可篩', done_f and len(r['rows']) > 0 and all(blank(x['effcsa']) for x in r['rows']) and not r['bad'],
                        'Eff CSA 清單有(空白) %s(清單尾 %s);勾它剩 %d 列,Eff CSA 全是「—」/ 空 %s' % (
                            '(空白)' in cs_vals, cs_vals[-3:], len(r['rows']), all(blank(x['effcsa']) for x in r['rows'])), phase)
        P.clear_all()

        # ── F-d:母體是畫面列 ───────────────────────────────────────────
        all_seasons = set(x['season'] for x in base['rows'])
        term = os.environ.get('BF_SEARCH') or pick_term(base['rows'])     # 規格例的鞋名是真資料,不寫進程式碼(leak gate T-L2)
        P.search(term)
        r = P.rows()
        vis_seasons = set(x['season'] for x in r['rows'])
        P.open('season')
        pv = set(P.panel_vals())
        pg.locator('#fpanel [data-a="cancel"]').click()
        lab = lambda s: '(空白)' if blank(s) else s     # noqa: E731
        ok['F-d'] = rec('F-d 母體是畫面列', len(r['rows']) > 0 and pv == set(lab(s) for s in vis_seasons) and len(all_seasons - vis_seasons) > 0,
                        '搜尋框打搜尋詞剩 %d 列,畫面上的季度 %s;季度面板清單 %s;被搜尋框擋掉的季度 %s 不得出現' % (
                            len(r['rows']), sorted(vis_seasons), sorted(pv), sorted(all_seasons - vis_seasons)), phase)

        # ── F-g:與搜尋框 AND ───────────────────────────────────────────
        g_season = os.environ.get('BF_SEASON') or max([s for s in vis_seasons if not blank(s)] or [''])
        done_g, _ = P.pick('season', [g_season])
        r = P.rows()
        g_ok = all(x['season'] == g_season and norm(term) in norm((x['shoe'] or '') + ' ' + (x['mk'] or '') + ' ' + (x['art'] or '')) for x in r['rows'])
        ok['F-g'] = rec('F-g 與搜尋框 AND', done_g and len(r['rows']) > 0 and g_ok and not r['bad'],
                        '搜尋詞 + 季度 %s:%d 列,兩者都符合 %s;(季度, EOLR)%s' % (g_season, len(r['rows']), g_ok, [(x['season'], x['eolr']) for x in r['rows']][:6]), phase)
        if shots:
            pg.screenshot(path=os.path.join(shots, '%s_4_搜尋詞加季度.png' % phase[:6]))
        P.clear_all()
        P.search('')

        # ── F-h:全形半形 ───────────────────────────────────────────────
        P.open('model')
        pg.fill('#fpanel input.fp-q', ZQ_TYPED)
        pg.wait_for_timeout(200)
        hv = P.panel_vals()
        if shots:
            pg.screenshot(path=os.path.join(shots, '%s_5_值搜尋全形.png' % phase[:6]))
        pg.locator('#fpanel [data-a="cancel"]').click()
        ok['F-h'] = rec('F-h 全形半形', ZQ in hv, 'Model 面板值搜尋打 %s → 清單 %s(要找得到 %s)' % (ZQ_TYPED, hv[:5], ZQ), phase)

        # ── F-l:清除全部 ───────────────────────────────────────────────
        d1 = P.drop_first('season')
        d2 = P.drop_first('eolr')
        d3 = P.drop_first('shoe')
        mid = P.rows()
        on3 = sorted(P.on_btns())
        P.clear_all()
        r = P.rows()
        ok['F-l'] = rec('F-l 清除全部', None not in (d1, d2, d3) and len(mid['rows']) < N0 and on3 == ['eolr', 'season', 'shoe'] and len(r['rows']) == N0 and not P.on_btns(),
                        '三欄各拿掉一個值(季度 %s、EOLR %s、鞋名 %s):%d 列、亮的鈕 %s → 按「清除全部篩選」→ %d 列(全部 %d)、亮的鈕 %s' % (
                            d1, d2, d3, len(mid['rows']), on3, len(r['rows']), N0, P.on_btns()), phase)

        # ── F-m:不動資料 ───────────────────────────────────────────────
        sum1 = pg.evaluate("async()=>{const r=await fetch('/api/ie_summary');return await r.text()}")
        dig1 = db_digest(srv.db)
        diff = [t for t in set(dig0) | set(dig1) if dig0.get(t) != dig1.get(t)]
        ok['F-m'] = rec('F-m 不動資料', sum0 == sum1 and not diff and not writes,
                        '篩選前後 /api/ie_summary 逐字相同 %s(%d 字元);沙盒庫 %d 張表逐列雜湊不同的 %s;篩選期間非 GET 請求 %s' % (
                            sum0 == sum1, len(sum0), len(dig0), diff, writes[:3]), phase)

        # ── F-k:不記住(放最後:重新整理)──────────────────────────────────
        P.pick('season', ['FW26'])
        before = len(P.rows()['rows'])
        pg.reload()
        pg.wait_for_selector('#grid tbody tr.mrow', timeout=30000)
        pg.wait_for_timeout(400)
        r = P.rows()
        ok['F-k'] = rec('F-k 不記住', before < N0 and len(r['rows']) == N0 and not P.on_btns(),
                        '篩 FW26 %d 列 → F5 → %d 列(全部 %d)、亮的鈕 %s' % (before, len(r['rows']), N0, P.on_btns()), phase)
        ctx.close()
        b.close()
    return ok


RED = [
    ('RF-1', '多欄條件 AND 改成 OR', ['F-e'], [
        ('ie_list.html', "  for(const c in FILT){ if(c===except) continue; if(!FILT[c].has(v[c])) return false; }\n  return true;",
         "  let n_=0, any_=false; for(const c in FILT){ if(c===except) continue; n_++; if(FILT[c].has(v[c])) any_=true; }\n  return n_===0||any_;"),
    ]),
    ('RF-2', '值清單母體改成全庫', ['F-d'], [
        ('ie_list.html', "  const seen=new Set(); FPOP.forEach(v=>{ if(fPass(v,c)) seen.add(v[c]); });",
         "  const seen=new Set(); FALL.forEach(v=>{ seen.add(v[c]); });"),
    ]),
    ('RF-3', 'atlasNorm 改回 toLowerCase', ['F-h'], [
        ('ie_list.html', "    const k=atlasNorm(e.target.value.trim());", "    const k=e.target.value.trim().toLowerCase();"),
        ('ie_list.html', "(!k||atlasNorm(t).indexOf(k)>=0)", "(!k||t.toLowerCase().indexOf(k)>=0)"),
    ]),
    ('RF-4', '篩選後不重算 rowspan', ['F-i'], [
        ('ie_list.html', "        const rs=' rowspan=\"'+gp.vis.length+'\"';", "        const rs=' rowspan=\"'+gp.rows.length+'\"';"),
    ]),
    ('RF-5', '切頁簽時重建列(不保留篩選)', ['F-j'], [
        ('ie_list.html', "  GTAB=t;\n", "  GTAB=t;\n  FILT={}; render();\n"),
    ]),
    ('RF-6', '把(空白)從值清單濾掉', ['F-f'], [
        ('ie_list.html', "  if(a.indexOf(FBLANK)>=0) s.push(FBLANK);", "  /* 紅向:(空白)不列 */"),
    ]),
]


def plant_zq(db):
    """只改沙盒複本:找一個有 ART 的 Model,把 model_key 改成 ZqĐ-77。回 model id。"""
    c = sqlite3.connect(db)
    row = c.execute("select m.id from model m join ob_articles a on a.model_id=m.id group by m.id order by m.id limit 1").fetchone()
    c.execute('update model set model_key=? where id=?', (ZQ, row[0]))
    c.commit()
    c.close()
    return row[0]


def one_run(root, port, tmp, shots, phase):
    srv = LA.Srv(root, port, tmp)
    try:
        mid = plant_zq(srv.db)
        rec('前提:沙盒複本 Model %s 的 model_key = %s' % (mid, ZQ), True, '只改複本', '前提' if phase == '正向' else phase)
        return run_suite(srv, shots, phase)
    finally:
        srv.stop()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--shots')
    ap.add_argument('--only-pos', action='store_true')
    ap.add_argument('--red', help='只跑這一道紅向(例 RF-1);不跑正向。每道各起一次沙盒 + 瀏覽器,分開跑才能每道開跑前量記憶體(018 A-4)')
    a = ap.parse_args()
    if a.shots:
        os.makedirs(a.shots, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix='bf_acc_')
    base = {} if a.red else one_run(HERE, 5878, tmp, a.shots, '正向')
    reds = []
    if not a.only_pos:
        for key, what, want, edits in RED:
            if a.red and key != a.red:
                continue
            root = C9.code_copy(tmp, key, edits)
            n0 = len(RESULTS)
            r = one_run(root, 5879, tmp, None, '紅向 %s:%s' % (key, what))
            flipped = [k for k in want if not r.get(k)]
            reds.append({'key': key, 'what': what, 'want_red': want, 'flipped': flipped, 'ok': flipped == want, 'checks': RESULTS[n0:]})
            rec('%s 翻紅(%s)' % (key, what), flipped == want,
                '應翻紅 %s;實際翻紅 %s;其他也紅的 %s' % (want, flipped, [k for k, v in r.items() if not v and k not in want]), '紅向')
            shutil.rmtree(root, ignore_errors=True)
    shutil.rmtree(tmp, ignore_errors=True)
    pos = [x for x in RESULTS if x['phase'] in ('正向', '紅向')]
    res = {'pass': sum(x['ok'] for x in pos), 'total': len(pos), 'positive': base, 'reds': reds, 'results': RESULTS}
    json.dump(res, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('正向 + 紅向判定 %d / %d 過' % (res['pass'], res['total']))
    return 0 if res['pass'] == res['total'] else 1


if __name__ == '__main__':
    sys.exit(main())
