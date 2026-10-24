# -*- coding: utf-8 -*-
"""往來 038 第三項驗收:編制表流程卡 2 —— 名稱「IE 版本確認」、拿掉 /eolr-settings 連結、上一步沒完成顯示「尚未就緒」(M2 J09 驗收 1)。
類 4 重活(瀏覽器),經 heavy.py 起。沙盒 = station.db 線上複本 + 另一埠;前提只在複本造:ds04_orders 插一筆(ART 沒有核准鎖定版)
⇒ 卡 1 完成、卡 2 未完成 ⇒ 卡 3 起被擋。
  C1 卡 2 標題 = 「2. IE 版本確認」;畫面上 a[href*=eolr-settings] 0 個;API 卡 2 page = null
  C2 點卡 2:不開內嵌頁(iframe src 不含 eolr-settings),toast = 「這一步看的是 IE 核准鎖定版,沒有要維護的設定」
  C3 點卡 3(被擋):toast 含「尚未就緒」、不含「需先完成」;卡 3 的 title = 「尚未就緒」
紅向(程式複本):RC2-a gateReason 換回舊字面 ⇒ C3 翻紅;RC2-b 卡 2 換回舊名稱與連結 ⇒ C1 翻紅
用法:python tools/acc_038_card2.py --out <結果.json> [--shots DIR]
"""
import argparse
import json
import os
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
BOX = r'D:\smartpn-datacenter\DC\9_待刪\acc038c_box'
RES = []
NOTE = '這一步看的是 IE 核准鎖定版,沒有要維護的設定'


def rec(fid, ok, got, phase):
    RES.append({'id': fid, 'ok': bool(ok), 'got': got, 'phase': phase})
    print('%s %s %s' % ('✓' if ok else '✗', fid, str(got)[:300]), flush=True)
    return bool(ok)


def prep(db):
    c = sqlite3.connect(db)
    c.execute('DELETE FROM ds04_orders')
    c.execute("INSERT INTO ds04_orders (dept, lean, model_name, art, order_no, qty, is_deleted, created_at) "
              "VALUES ('X', '1A', 'M', 'SYN-A038', 'A038', 10, 0, '2026-10-24')")
    c.commit()
    c.close()


def run(root, port, phase, shots=None):
    import lc_acceptance as LA
    import c9_acceptance as C9
    from playwright.sync_api import sync_playwright
    tmp = tempfile.mkdtemp(prefix='a38c_', dir=BOX)
    srv = LA.Srv(root, port, tmp)
    out = {}
    try:
        prep(srv.db)
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx, pg = C9.login(b, srv, 'manager')
            pg.goto(srv.base + '/bianche', wait_until='networkidle')
            pg.wait_for_selector('#flow-bar > div', timeout=30000)
            pg.wait_for_timeout(800)
            api = pg.evaluate("async()=>{const m=document.querySelector('select')?null:null;"
                              "const r=await (await fetch('/api/bianzhi/flow_state?month=2026-06')).json();return r.steps}")
            cards = pg.evaluate("()=>[...document.querySelectorAll('#flow-bar > div')].map(d=>({t:d.innerText.split('\\n')[0].trim(),title:d.title}))")
            links = pg.locator('a[href*="eolr-settings"]').count()
            s2 = [s for s in api if s['id'] == 2][0]
            out['C1'] = rec('C1 卡 2 名稱 / 連結', len(cards) >= 3 and cards[1]['t'] == '2. IE 版本確認' and links == 0 and s2.get('page') is None,
                            '卡 %s;連結 %d;API 卡 2 page=%r status=%s' % ([c['t'] for c in cards], links, s2.get('page'), s2.get('status')), phase)
            pg.locator('#flow-bar > div').nth(1).click()
            pg.wait_for_timeout(500)
            toast2 = pg.evaluate("()=>{const t=document.getElementById('toast');return t&&t.style.display!=='none'?t.textContent:''}")
            src = pg.evaluate("()=>{const f=document.getElementById('flow-embed');return f?(f.getAttribute('src')||''):''}")
            out['C2'] = rec('C2 點卡 2 只出說明', toast2 == NOTE and 'eolr-settings' not in src, 'toast=%r;iframe src=%r' % (toast2, src), phase)
            if shots:
                pg.screenshot(path=os.path.join(shots, '%s_點卡2.png' % phase.replace(' ', '')))
            pg.wait_for_timeout(4200)
            pg.locator('#flow-bar > div').nth(2).click()
            pg.wait_for_timeout(500)
            toast3 = pg.evaluate("()=>{const t=document.getElementById('toast');return t&&t.style.display!=='none'?t.textContent:''}")
            out['C3'] = rec('C3 卡 3 被擋顯示「尚未就緒」', '尚未就緒' in toast3 and '需先完成' not in toast3 and cards[2]['title'] == '尚未就緒',
                            'toast=%r;卡 3 title=%r' % (toast3, cards[2]['title']), phase)
            if shots:
                pg.screenshot(path=os.path.join(shots, '%s_點卡3.png' % phase.replace(' ', '')))
            ctx.close()
            b.close()
    finally:
        srv.stop()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--shots')
    a = ap.parse_args()
    os.makedirs(BOX, exist_ok=True)
    if a.shots:
        os.makedirs(a.shots, exist_ok=True)
    os.environ['TEMP'] = os.environ['TMP'] = BOX
    import c9_acceptance as C9
    base = run(ROOT, 5883, '正向', a.shots)
    reds = [
        ('RC2-a', 'gateReason 換回舊字面', 'C3', [('bianche.html', "  return '尚未就緒';\n",
                                                 "  const prev = steps.find(s=>s.id===id-1);\n  return prev ? `需先完成第 ${prev.id} 步「${prev.name}」` : '尚未解鎖';\n")]),
        ('RC2-b', '卡 2 換回舊名稱與連結', 'C1', [('flask_backend/database.py', "'name': 'IE 版本確認', 'status': s2,", "'name': 'EOLR 確認', 'status': s2,"),
                                            ('flask_backend/database.py', "'page': None,\n             'note': '", "'page': '/eolr-settings',\n             'note': '")]),
    ]
    for key, what, target, edits in reds:
        tmp = tempfile.mkdtemp(prefix='a38cr_', dir=BOX)
        r = run(C9.code_copy(tmp, key, edits), 5884, '紅向 ' + key)
        rec('%s 翻紅(%s)' % (key, what), base.get(target) and not r.get(target), '應翻紅 %s;紅向結果 %s' % (target, r), '紅向')
    pos = [x for x in RES if x['phase'] in ('正向', '紅向')]
    res = {'pass': sum(x['ok'] for x in pos), 'total': len(pos), 'results': RES}
    json.dump(res, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('正向 + 紅向 %d / %d 過' % (res['pass'], res['total']))
    return 0 if res['pass'] == res['total'] else 1


if __name__ == '__main__':
    sys.exit(main())
