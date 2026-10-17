# -*- coding: utf-8 -*-
"""工單_20261017_制度合併與資料中心整理 第十五項第 2 件:兩個伺服器端搜尋(分區匯入的找來源)原本 LIKE 對非 ASCII 字母分大小寫、全形對不上 → 改 NFKC + 小寫。
  S1 /api/model/<id>/ie_import_sources?q=(ie_model_edit.html #imp-q):同一個名稱用 小寫 / 大寫 / 全形 三種輸入都找到同一個 Model
  S2 /api/ie/import/search?q=(ie_cell_detail.html #impSearchInp):同上,找到同一個 header
  前提(演練複本):把一個 Model 與它的 header 名稱改成帶越文大寫字母的「Đôi Xanh B15」(5140 不動)
紅向 R1:伺服器裡把 _search_norm 換回「不正規化」→ S1、S2 翻紅
用法:python test_search_server_norm.py
"""
import os, re, sqlite3, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402
import redframe as RF                              # noqa: E402  紅向框架(第十六項第 1 件)

NAME = 'Đôi Xanh B15'
VARIANTS = {'小寫': 'đôi xanh b15', '大寫': 'ĐÔI XANH B15', '全形': 'ĐÔI XANH Ｂ１５'}


def run(mode, extra=''):
    res = []

    def ck(fid, name, ok, got=''):
        res.append((fid, bool(ok), got))
        print(('  ✓ ' if ok else '  ✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:300]))

    with Rehearsal(extra_code=extra) as rh, sync_playwright() as p:
        c = sqlite3.connect(rh.db)
        hid = c.execute('SELECT header_id FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL LIMIT 1', (rh.model,)).fetchone()[0]
        other = c.execute('SELECT id FROM model WHERE id<>? ORDER BY id LIMIT 1', (rh.model,)).fetchone()[0]
        c.execute('UPDATE model SET display_name=? WHERE id=?', (NAME, rh.model))
        c.execute('UPDATE ob_header SET model_name=? WHERE id=?', (NAME, hid))
        c.commit(); c.close()
        br = p.chromium.launch(); pg = br.new_page()
        pg.goto(rh.base + '/login'); pg.fill('#username', 'editor'); pg.fill('#password', 'sim2026'); pg.keyboard.press('Enter')
        pg.wait_for_url(re.compile(r'/(app|allocation|change-password)'), timeout=20000)
        get = lambda u: pg.evaluate("async(u)=>{const r=await fetch(u);return {s:r.status,j:await r.json()}}", u)
        s1 = {}
        for k, q in VARIANTS.items():
            r = get('/api/model/%d/ie_import_sources?q=%s' % (other, q))
            s1[k] = sorted(x['model_id'] for x in (r['j'].get('rows') or []) if x['model_id'] == rh.model)
        ck('S1', '找匯入來源(ie_model_edit #imp-q):「%s」用 小寫 / 大寫 / 全形 都找到同一個 Model' % NAME, all(v == [rh.model] for v in s1.values()), s1)
        s2 = {}
        for k, q in VARIANTS.items():
            r = get('/api/ie/import/search?q=%s' % q)
            s2[k] = sorted(x['header_id'] for x in (r['j'].get('results') or []) if x['header_id'] == hid)
        ck('S2', '分區匯入搜尋(ie_cell_detail #impSearchInp):同上,都找到同一個 header', all(v == [hid] for v in s2.values()), s2)
        br.close()
    return res


def main():
    modes = [('正向', '', None), ('紅向R1_不正規化', "import database as _d\n_d._search_norm = lambda s: (s or '')\n", 'S1')]
    verdict = {}
    VERDICTS, base_obs = [], {}
    for name, extra, red in modes:
        print('=' * 60); print('【%s】' % name)
        try:
            res = run(name, extra)
        except Exception as ex:
            print('  ✗ 中斷:%s' % str(ex)[:300]); res = [('中斷', False, str(ex)[:300])]
        fails = [r[0] for r in res if not r[1]]
        if red is None:
            verdict[name] = not fails; base_obs = RF.observations(res)
        else:   # 紅向框架:兩支搜尋都要觀測值變了且翻紅
            vs = [RF.judge(name + '/' + t, t, base_obs, res) for t in ('S1', 'S2')]
            for v in vs:
                VERDICTS.append(v); print('  ' + v.line())
            verdict[name] = all(v.counted for v in vs)
        print('  → 沒過:', fails or '無')
    print('=' * 60)
    for k, v in verdict.items():
        print(('[OK] ' if v else '[X]  ') + k)
    print('紅向框架:' + RF.summary(VERDICTS))
    sys.exit(0 if all(verdict.values()) else 1)


if __name__ == '__main__':
    main()
