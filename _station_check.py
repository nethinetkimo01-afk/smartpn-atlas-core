# -*- coding: utf-8 -*-
r"""常駐測試站的交付前自檢(B1/B2/B3 + A3 + C4)。★只量不改。★對著 5140 那個常駐站跑。"""
import hashlib
import json
import os
import sys

os.environ['SIM7_PORT'] = '5140'          # ★指向常駐站(★不啟新 server)
import sim7_env as E                       # noqa: E402

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BAN = ['★', '備註', '刻意', 'datalist', '規格', '判準', '出處', '說明', '注意',
       '提示:', 'UNKNOWN', 'TODO', '待補', 'C-', 'F-', 'BT-']
SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_station_shots')
rep = {'網址': E.BASE}


def scan(pg):
    txt = pg.evaluate("() => document.body.innerText") or ''
    return [w for w in BAN if w in txt]


def main():
    os.makedirs(SHOTS, exist_ok=True)
    import urllib.request
    with urllib.request.urlopen(E.BASE + '/api/health', timeout=20) as r:
        rep['B1_打得開'] = [r.status, r.read(120).decode('utf-8', 'replace')]
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch(headless='--headless' in sys.argv)
        try:
            for role in ('editor', 'manager', 'viewer', 'admin'):
                c = br.new_context(viewport={'width': 1900, 'height': 1080})
                pg = c.new_page()
                E.login(pg, role)
                pg.wait_for_timeout(1200)
                pg.goto(E.BASE + '/ie-list', wait_until='networkidle')
                pg.wait_for_timeout(1500)
                rep['B2_%s_登得進去' % role] = '/login' not in pg.url
                rep['B3_%s_第一眼' % role] = {
                    'url': pg.url,
                    'h1': (pg.locator('h1').first.inner_text().strip()
                           if pg.locator('h1').count() else ''),
                    'cols': pg.evaluate(
                        "() => Array.from(document.querySelectorAll('table thead th'))"
                        ".map(e=>e.innerText.trim())"),
                    'rows': pg.evaluate(
                        "() => document.querySelectorAll('table tbody tr').length"),
                    '三欄有數字的列': pg.evaluate(
                        "() => Array.from(document.querySelectorAll('table tbody tr'))"
                        ".map(r=>Array.from(r.querySelectorAll('td')).map(t=>t.innerText.trim()))"
                        ".filter(a=>a.some(x=>/^[0-9]+(\.[0-9]+)?$/.test(x)))"),
                }
                rep['A3_%s_命中' % role] = scan(pg)
                f = os.path.join(SHOTS, 'ST_%s_IE總表.png' % role)
                pg.screenshot(path=f, full_page=True)
                rep.setdefault('C4_截圖', {})[
                    hashlib.sha256(open(f, 'rb').read()).hexdigest()[:16]] = os.path.basename(f)
                c.close()
        finally:
            br.close()
    rep['A3_命中總數'] = sum(len(v) for k, v in rep.items() if k.startswith('A3_') and isinstance(v, list))
    rep['C4_同輪sha256相同的張數'] = 4 - len(rep.get('C4_截圖', {}))
    out = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), '_station_check_out.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    print('落檔:%s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
