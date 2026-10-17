# -*- coding: utf-8 -*-
"""B 線第三批(工單_20261017_B線_agent骨架與IE總表修正 v2 · 第五項):IE 總表搜尋大小寫 / 全半形正規化 —— 在演練複本上跑,不動 5140。
  K1 母體:複本裡找得到一個帶英文字母的 ART,不搜時列表有列
  K2 同一個 ART 用 小寫 / 大寫 / 全形 三種輸入,真畫面上都只剩同一筆(同一個鞋型列)
  K3 四處都改(不得只改一處):ie_list.html 第 348/388/432/448 一帶的關鍵字、主列表、未指派、待建 四處比對都走 norm()(NFKC + 小寫)
紅向:R1 攔截頁面拿掉 .normalize('NFKC') → K2 全形那一項翻紅;R2 攔截頁面把「待建」那一處改回 toLowerCase → K3 翻紅
用法:python test_agent_b3.py
"""
import os, re, sqlite3, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402
import redframe as RF                              # noqa: E402  紅向框架(第十六項第 1 件)

SHOTS = os.environ.get('B3_SHOTS') or os.path.join(tempfile.gettempdir(), 'b3_shots')


def fullwidth(s):
    return ''.join(chr(ord(c) + 0xFEE0) if 0x21 <= ord(c) <= 0x7E else c for c in s)


def static_check(html):
    need = [
        r"const q=norm\(\(\$\('q'\)\.value\|\|''\)\.trim\(\)\);",
        r"const hay=norm\(r0\.shoe\+' '\+r0\.model_key",
        r"const hay=norm\(\(u\.shoe\|\|''\)",
        r"if\(q && norm\(s\)\.indexOf\(q\)<0\) return;",
    ]
    miss = [p for p in need if not re.search(p, html)]
    has_nfkc = "normalize('NFKC')" in html
    return (not miss and has_nfkc), (miss, has_nfkc)


def run(mode):
    res = []

    def ck(fid, name, ok, got=''):
        res.append((fid, bool(ok), got))
        print(('  ✓ ' if ok else '  ✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:300]))

    shots = os.path.join(SHOTS, mode)
    os.makedirs(shots, exist_ok=True)
    with Rehearsal() as rh, sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={'width': 1500, 'height': 900})
        served = {}

        def fix(route):
            r = route.fetch()
            t = r.text()
            if mode == '紅向R1_拿掉NFKC':
                t = RF.replace_n(t, ".normalize('NFKC')", '', t.count(".normalize('NFKC')") or 1)
            elif mode == '紅向R2_待建那處改回':
                t = RF.replace_once(t, "if(q && norm(s).indexOf(q)<0) return;", "if(q && s.toLowerCase().indexOf(q)<0) return;")
            served['html'] = t
            route.fulfill(response=r, body=t)
        pg.route(re.compile(r'/ie-list(\?.*)?$'), fix)
        pg.goto(rh.base + '/login')
        pg.fill('#username', 'viewer'); pg.fill('#password', 'sim2026'); pg.keyboard.press('Enter')
        pg.wait_for_url(re.compile(r'/(app|allocation|change-password)'), timeout=20000)
        pg.goto(rh.base + '/ie-list')
        pg.wait_for_selector('#grid tr.mrow', timeout=20000)
        c = sqlite3.connect('file:%s?mode=ro' % rh.db.replace('\\', '/'), uri=True)
        arts = [a for (a,) in c.execute("SELECT DISTINCT art FROM ob_articles WHERE model_id IS NOT NULL AND art GLOB '*[A-Za-z]*' ORDER BY art")]
        c.close()
        n_all = pg.evaluate("document.querySelectorAll('#grid tr.mrow').length")
        art = None
        for a in arts:      # 挑一個在畫面上搜得到、而且只對到一個鞋型列的 ART
            pg.fill('#q', a.lower())
            pg.wait_for_timeout(300)
            shoes = pg.evaluate("[...document.querySelectorAll('#grid tr.mrow')].map(r=>r.dataset.shoe||r.innerText.slice(0,30))")
            if len(set(shoes)) == 1 and shoes:
                art = a
                break
        ck('K1', '母體:複本有帶英文字母的 ART(%d 個)、不搜時列表 %d 列,找到一個搜得到且只對一個鞋型的 ART' % (len(arts), n_all), art and n_all > 0, (len(arts), n_all))
        if art:
            got = {}
            for nm, val in (('小寫', art.lower()), ('大寫', art.upper()), ('全形', fullwidth(art.upper()))):
                pg.fill('#q', val)
                pg.wait_for_timeout(400)
                got[nm] = sorted(set(pg.evaluate("[...document.querySelectorAll('#grid tr.mrow')].map(r=>r.dataset.shoe||r.innerText.slice(0,30))")))
                pg.screenshot(path=os.path.join(shots, 'K2_%s.png' % nm), full_page=False)
            base = got['小寫']
            ck('K2', '同一個 ART 用 小寫 / 大寫 / 全形 輸入,真畫面上都只剩同一個鞋型列', all(v == base and len(v) == 1 for v in got.values()), {k: len(v) for k, v in got.items()})
        ok3, why3 = static_check(served.get('html', ''))
        ck('K3', '四處都改:關鍵字 / 主列表 / 未指派 / 待建 都走 norm()(NFKC + 小寫);以瀏覽器實際拿到的頁面判', ok3, why3)
        br.close()
    return res


def main():
    modes = [('正向', None), ('紅向R1_拿掉NFKC', 'K2'), ('紅向R2_待建那處改回', 'K3')]
    verdict = {}
    VERDICTS, base_obs = [], {}
    for name, red in modes:
        print('=' * 60); print('【%s】' % name)
        try:
            res = run(name)
        except Exception as ex:
            print('  ✗ 中斷:%s' % str(ex)[:300]); res = [('中斷', False, str(ex)[:300])]
        fails = [r[0] for r in res if not r[1]]
        if red is None:
            verdict[name] = not fails; base_obs = RF.observations(res)
        else:   # 紅向框架:被測觀測值要跟正向不同才算數(破壞確實改變了被測行為)
            v = RF.judge(name, red, base_obs, res); VERDICTS.append(v); print('  ' + v.line())
            verdict[name] = v.counted
        print('  → 沒過:', fails or '無')
    print('=' * 60)
    for k, v in verdict.items():
        print(('[OK] ' if v else '[X]  ') + k)
    print('紅向框架:' + RF.summary(VERDICTS))
    sys.exit(0 if all(verdict.values()) else 1)


if __name__ == '__main__':
    main()
