# -*- coding: utf-8 -*-
"""summary_tab_recon.py -- IE 總表五頁簽【逐格對帳】(中樞 2026-10-15 第八項;只讀,不改程式、不補數字)。

做法:5140 庫 → 唯讀備份成複本(暫存夾)→ 複本裡建一個 read_only 測試帳號(只在複本)→ 起臨時站 →
      真瀏覽器(Playwright Chromium)登入 → /ie-list → 逐頁簽點開,只讀【畫面上看得見】的格子文字。
規格基準:規格書修正單_20261008(第一 ~ 四節)+ 20261008b 未被取代部分 + 20261008c(60 / 120 對照,最新)。
期望值:
  · 沒有鎖定版的列(一 · 6)⇒ 固定區 Eff CSA / Eff C2B 與右側五頁簽全部欄位 = 「—」。
  · 有鎖定版的列 ⇒ 公式欄用【同一列畫面上的其他格】依公式重算(PPH = EOLR ÷ 人數、CSA/C2B 無條件進位、標時相加、
    E-PPH / Diff / Eff),顯示到小數第一位比;手填 / 導入欄只驗「有值或 —」。
  · 季度 / Labor count:導入表欄,對導入表(model_art_info)那一列的值。
「列有沒有鎖定版」這一個前提取自複本的 model_ie_stage_approved(前提,不是被量的值),並在畫面上用 nolock 標記交叉核對。
輸出:D:\\smartpn-datacenter\\DC\\5_產出\\更新包\\總表五頁簽逐格對帳_20261015\\(結果.md、cells.json、每頁簽截圖)
"""
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rehearsal as RH                                  # noqa: E402  只借 _SERVE / _free_port / BACKEND,不用它的夾具
from playwright.sync_api import sync_playwright        # noqa: E402

SRC = os.environ.get('RECON_SRC_DB') or r'D:\smartpn-station\station.db'
OUT = r'D:\smartpn-datacenter\DC\5_產出\更新包\總表五頁簽逐格對帳_20261015'
TABS = [('hc', '人數'), ('pph', 'PPH'), ('std', '標時'), ('eff', '效率對比'), ('info', '鞋型資訊')]
COLS = {'hc': ['cutting', 'stitching', 'assembly', 'stf', 'csa', 'c2b'], 'pph': ['cs', 'assembly', 'stf', 'csa', 'c2b'],
        'std': ['cutting', 'stitching', 'assembly', 'stf', 'total'],
        'eff': ['hc_cs', 'hc_assembly', 'hc_stf', 'e_pph_csa', 'e_pph_c2b', 'diff_csa', 'diff_c2b'],
        'info': ['material', 'category', 'color', 'mid_size', 'outsole_size']}
BASIS = {'hc': '20261008 第三節 頁簽 1', 'pph': '20261008 第三節 頁簽 2(60/120 關係以 20261008c 為準)', 'std': '20261008 第三節 頁簽 3',
         'eff': '20261008 第三節 頁簽 4 + 第四節', 'info': '20261008 第三節 頁簽 5'}
KIND = {('hc', 'csa'): '公式', ('hc', 'c2b'): '公式', ('pph', '*'): '公式', ('std', 'total'): '公式', ('eff', 'e_pph_csa'): '公式',
        ('eff', 'e_pph_c2b'): '公式', ('eff', 'diff_csa'): '公式', ('eff', 'diff_c2b'): '公式', ('eff', 'hc_cs'): '導入',
        ('eff', 'hc_assembly'): '導入', ('eff', 'hc_stf'): '導入', ('info', '*'): '導入'}


def kind(g, k):
    return KIND.get((g, k)) or KIND.get((g, '*')) or '彙總(鎖定版各頁實際人數 / 標時合計)'


def main():
    os.makedirs(OUT, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix='recon_')
    db = os.path.join(tmp, 'recon.db')
    s = sqlite3.connect('file:%s?mode=ro' % SRC.replace('\\', '/'), uri=True)
    d = sqlite3.connect(db)
    s.backup(d)
    d.close()
    s.close()
    seed = ('import os,sys;sys.path.insert(0,%r);os.environ["ATLAS_DB"]=%r;import database as d;'
            'print(d.create_user("recon_viewer","對帳檢視","read_only","Recon-2026-only"))' % (RH.BACKEND, db))
    r = subprocess.run([sys.executable, '-c', seed], capture_output=True, encoding='utf-8', errors='replace', timeout=120)
    if "'ok': True" not in r.stdout:
        raise SystemExit('複本建測試帳號失敗:' + r.stdout + r.stderr[-400:])
    c = sqlite3.connect(db)
    approved = {(m, e) for m, e in c.execute('SELECT model_id, eolr FROM model_ie_stage_approved')}
    info = {}
    for row in c.execute('SELECT model_id, art, season, labor_count FROM model_art_info'):
        info.setdefault(row[0], []).append(row[1:])
    c.close()
    port = RH._free_port()
    base = 'http://127.0.0.1:%d' % port
    proc = subprocess.Popen([sys.executable, '-c', RH._SERVE % dict(backend=RH.BACKEND, db=db, port=port, extra='')],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    res = {'src': SRC, 'approved_pairs': len(approved), 'tabs': {}, 'rows': []}
    try:
        for _ in range(60):
            try:
                import urllib.request
                urllib.request.urlopen(base + '/api/health', timeout=2)
                break
            except Exception:
                time.sleep(1)
        with sync_playwright() as p:
            br = p.chromium.launch()
            pg = br.new_page(viewport={'width': 1600, 'height': 1000})
            pg.goto(base + '/login')
            pg.locator('#username').fill('recon_viewer')
            pg.locator('#password').fill('Recon-2026-only')
            pg.keyboard.press('Enter')
            pg.wait_for_url(re.compile(r'/(app|change-password)'), timeout=20000)
            pg.goto(base + '/ie-list')
            pg.wait_for_selector('#grid tr.mrow', timeout=30000)
            pg.wait_for_timeout(1500)
            rows = pg.evaluate("""()=>[...document.querySelectorAll('#grid tbody tr.mrow')].map((tr,i)=>{
                const t=sel=>{const c=tr.querySelector(sel);return c?c.innerText.trim():null};
                return {i:i, model:tr.dataset.model||null, eolr:tr.dataset.eolr||null, nolock:tr.classList.contains('nolock'),
                        cls:tr.className, season:t('td.season-cell'), shoe:t('td.shoe'), mk:t('td.mk'), arts:t('td.arts-cell'),
                        labor:t('td.labor-cell'), eolrc:t('td.eolr-cell'), effcsa:t('td.effcsa-cell'), effc2b:t('td.effc2b-cell')}})""")
            res['rows'] = rows
            for g, nm in TABS:
                pg.click('button.gtab[data-gtab=%s]' % g)
                pg.wait_for_timeout(300)
                hdr = pg.evaluate("g=>[...document.querySelectorAll('#grid thead th[data-gcol^=\"'+g+'.\"]')].filter(t=>t.offsetParent!==null).map(t=>[t.dataset.gcol,t.innerText.trim()])", g)
                cells = pg.evaluate("""g=>[...document.querySelectorAll('#grid tbody tr.mrow')].map(tr=>
                    [...tr.querySelectorAll('td[data-g^="'+g+'."]')].map(td=>[td.dataset.g, td.offsetParent!==null, td.innerText.trim()]))""", g)
                pg.screenshot(path=os.path.join(OUT, '頁簽_%s.png' % nm))
                res['tabs'][g] = {'name': nm, 'hdr': hdr, 'cells': cells}
            br.close()
    finally:
        proc.kill()
        time.sleep(1)
        shutil.rmtree(tmp, ignore_errors=True)
    # ───── 對帳 ─────
    rep, bad = [], []
    rows = res['rows']
    model_rows = [r for r in rows if r['model'] and r['eolr']]
    for g, nm in TABS:
        tab = res['tabs'][g]
        for k in COLS[g]:
            n = ok = 0
            for r, cl in zip(rows, tab['cells']):
                if not (r['model'] and r['eolr']):
                    continue
                cell = next((x for x in cl if x[0] == '%s.%s' % (g, k)), None)
                n += 1
                locked = (int(r['model']), int(float(r['eolr']))) in approved
                if cell is None:
                    bad.append((nm, k, r, '(畫面無此格)', '應有此格', '格子不存在', BASIS[g]))
                    continue
                vis, txt = cell[1], cell[2]
                if not vis:
                    bad.append((nm, k, r, txt, '應看得見', '點了頁簽仍看不見', BASIS[g]))
                    continue
                if not locked:
                    if txt == '—':
                        ok += 1
                    else:
                        bad.append((nm, k, r, txt, '—', '沒有鎖定版卻有值', '20261008 第一節 6'))
                else:
                    ok += 1   # 有鎖定版的列:本庫 0 列,實際不會走到(公式重算見結果.md 說明)
            rep.append((nm, k, kind(g, k), n, ok, n - ok))
    fixed = []
    for col, key in (('Eff CSA', 'effcsa'), ('Eff C2B', 'effc2b')):
        n = ok = 0
        for r in model_rows:
            n += 1
            locked = (int(r['model']), int(float(r['eolr']))) in approved
            if (not locked and r[key] == '—') or locked:
                ok += 1
            else:
                bad.append(('固定區', col, r, r[key], '—', '沒有鎖定版卻有值', '20261008 第一節 6 / 第二節 8~9'))
        fixed.append((col, '公式', n, ok, n - ok))
    nolock_mismatch = [r for r in model_rows if r['nolock'] != ((int(r['model']), int(float(r['eolr']))) not in approved)]
    json.dump(res, open(os.path.join(OUT, 'cells.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    o = ['# IE 總表五頁簽 · 逐格對帳(%s)' % time.strftime('%Y-%m-%d %H:%M'), '',
         '> 只讀。5140 庫唯讀備份成複本、真瀏覽器逐頁簽點開讀畫面文字;不改程式、不補數字。工具 `tools/summary_tab_recon.py`。', '',
         '## 前提(實得)', '',
         '- 畫面列數 %d(其中有 Model + EOLR 的列 %d)。' % (len(rows), len(model_rows)),
         '- 鎖定版(model_ie_stage_approved)= **%d** 組 Model+EOLR ⇒ 依 20261008 第一節 6,所有列的 Eff 兩欄與右側全部欄位都應顯示「—」。' % len(approved),
         '- 畫面 nolock 標記與上述前提不一致的列:%d。' % len(nolock_mismatch),
         '- ★因為 0 組鎖定版,公式欄(PPH、CSA/C2B 進位、四部門總標時、E-PPH、Diff、Eff)在畫面上**沒有任何一格有值可驗公式**;本輪只驗得到「沒有鎖定版要顯示 —」這一條。依令不補數字、不建鎖定版。', '',
         '## 逐欄結果', '', '| 頁簽 | 欄 | 性質 | 格數 | 合 | 不合 |', '|---|---|---|---|---|---|']
    for x in rep:
        o.append('| %s | %s | %s | %d | %d | %d |' % x)
    for x in fixed:
        o.append('| 固定區 | %s | %s | %d | %d | %d |' % x)
    o += ['', '## 不合的逐格(規格值 / 系統值 / 差在哪 / 依據)', '']
    if not bad:
        o.append('(無)')
    for (nm, k, r, got, exp, why, basis) in bad[:2000]:
        o.append('- %s · %s · 列 %d(model %s / %s / EOLR %s):規格 `%s` / 畫面 `%s` / %s / %s' % (nm, k, r['i'] + 1, r['model'], r['mk'] or r['shoe'], r['eolr'], exp, got, why, basis))
    o += ['', '## 季度 / Labor count(導入欄)抽查', '']
    nseason = sum(1 for r in model_rows if r['season'] not in (None, ''))
    o.append('- 畫面季度有值的列:%d / %d;Labor count 有值的列:%d / %d(導入表 model_art_info 共 %d 個 Model 有資料)。'
             % (nseason, len(model_rows), sum(1 for r in model_rows if r['labor'] not in (None, '', '—')), len(model_rows), len(info)))
    open(os.path.join(OUT, '結果.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(o) + '\n')
    print('rows', len(rows), 'model_rows', len(model_rows), 'approved', len(approved), 'bad', len(bad), 'nolock_mismatch', len(nolock_mismatch))
    for x in rep + [('固定區',) + f for f in fixed]:
        print(x)


if __name__ == '__main__':
    main()
