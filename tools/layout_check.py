# -*- coding: utf-8 -*-
"""規格書修正單_20261009_工具列按鈕與更新鈕 / 頁簽位置 驗收:在 5140 真登入、真開頁、真量、真截圖。
量的是畫面上【算出來的位置與樣式】,不是搜字串:
  工具列:每顆按鈕的字是不是一行(量文字的行框數)、所有按鈕是否同高、視窗拉到最窄時是否仍沒有任何折字、更新鈕旁沒有文字
  頁簽:左緣 = 第一個變動欄左緣、固定區正上方是空的、捲到第 100 列頁簽列仍在、往右捲到底頁簽左緣不動、
        選中頁簽與下方表頭同底色且較淡的是沒選中的、五個頁簽的字都在一行、切頁簽時列不動
  更新鈕:攔截 /api/update/status 造出四種狀態(有新版 / 已是最新 / 連不到 / 更新中),量 disabled、顏色、旁邊有沒有字
用法: python tools\\layout_check.py [--base URL] [--shots DIR]   (只登入與瀏覽,不寫庫;更新鈕只攔截 status,不按)"""
import sys, os, re, json, argparse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from align_check import login

RES = []


def ck(fid, name, ok, got=''):
    RES.append((fid, name, bool(ok), str(got)[:300]))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:300]))
    sys.stdout.flush()


BTN_LINES = r"""
() => {
  const out = [];
  document.querySelectorAll('.bar button, .bar .btn, .topbar button, .topbar a.btn-outline, .topbar label.btn-outline, .top button').forEach(b => {
    if (!(b.offsetWidth || b.offsetHeight)) return;
    const r = document.createRange(); r.selectNodeContents(b);
    const rects = Array.from(r.getClientRects()).filter(x => x.width > 0.5);
    // 文字落在幾個不同的「行」(top 相差超過半行高就算另一行)
    const tops = []; rects.forEach(x => { if (!tops.some(t => Math.abs(t - x.top) < 6)) tops.push(x.top); });
    out.push({t: (b.textContent || '').trim().slice(0, 12), lines: tops.length, h: Math.round(b.getBoundingClientRect().height),
              fs: getComputedStyle(b).fontSize, id: b.id || ''});
  });
  return out;
}
"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--base', default=None); ap.add_argument('--shots', default=r'D:\smartpn-datacenter\DC\5_產出\更新包\對齊_20261009\截圖_版面'); a = ap.parse_args()
    from _live_guard import resolve_base
    a.base = resolve_base(a.base)
    os.makedirs(a.shots, exist_ok=True)
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={'width': 1600, 'height': 900})
        pg = ctx.new_page(); login(pg, a.base, 'manager')

        def shot(n): pg.screenshot(path=os.path.join(a.shots, n + '.png'))

        # ── 工具列:寬 1600 與最窄 ──
        for w in (1600, 900, 360):
            pg.set_viewport_size({'width': w, 'height': 900})
            pg.goto(a.base + '/ie-list'); pg.wait_for_selector('#grid tbody tr', timeout=20000); pg.wait_for_timeout(700)
            bs = pg.evaluate(BTN_LINES)
            multi = [b for b in bs if b['lines'] > 1]
            hs = sorted(set(b['h'] for b in bs if b['id'] != ''))
            ck('T%d-a' % w, '視窗 %dpx:%d 顆工具列按鈕,每顆字都在一行' % (w, len(bs)), bs and not multi, multi)
            ck('T%d-c' % w, '視窗 %dpx:所有工具列按鈕同高、同字級' % w, len(set(b['h'] for b in bs)) == 1 and len(set(b['fs'] for b in bs)) == 1, sorted(set((b['h'], b['fs']) for b in bs)))
            if w == 360:
                rows = pg.evaluate("()=>{const b=document.querySelector('.bar');const ys=[...b.children].filter(e=>e.offsetWidth).map(e=>Math.round(e.getBoundingClientRect().top));return [...new Set(ys)].length}")
                ck('T360-b', '最窄:工具列換成多列(%d 列),仍沒有任何按鈕折字' % rows, rows >= 2 and not multi, rows)
            shot('工具列_%dpx' % w)
        pg.set_viewport_size({'width': 1600, 'height': 900})
        pg.goto(a.base + '/ie-list'); pg.wait_for_selector('#grid tbody tr', timeout=20000); pg.wait_for_timeout(700)
        ck('T-d', '更新鈕旁邊沒有任何文字(#updkey / upd-next / upd-cur / upd-res 都不存在;#updwrap 裡只有按鈕)',
           pg.evaluate("()=>!document.getElementById('updkey')&&!document.getElementById('upd-next')&&!document.getElementById('upd-cur')&&!document.getElementById('upd-res')&&((document.getElementById('updwrap')||{}).children||[]).length===1&&(document.getElementById('updwrap').textContent||'').trim()==='更新'"))

        # ── 頁簽位置 ──
        geo = pg.evaluate("""()=>{
          const g=document.getElementById('gtabs').getBoundingClientRect();
          const th=[...document.querySelectorAll('#grid thead tr.hdr th')].filter(t=>t.offsetWidth && t.classList.contains('g'))[0].getBoundingClientRect();
          const fix=document.querySelector('#grid thead th.tabfix');
          const lastFixed=document.querySelector('#grid thead th[data-col=effc2b]').getBoundingClientRect();
          return {tabL:g.left, colL:th.left, fixTxt:(fix.textContent||'').trim(), fixKids:fix.children.length, lastFixedR:lastFixed.right,
                  tabTop:g.top, wrapTop:document.querySelector('.wrap').getBoundingClientRect().top}}""")
        ck('P-a', '頁簽列左緣與第一個變動欄切齊(差 %.1fpx);固定區正上方是空的' % abs(geo['tabL'] - geo['colL']), abs(geo['tabL'] - geo['colL']) <= 1.5 and not geo['fixTxt'] and geo['fixKids'] == 0, geo)
        ck('P-g', '頁簽列在固定區右邊(不蓋到固定區):頁簽左緣 ≥ 固定區右緣', geo['tabL'] >= geo['lastFixedR'] - 1, geo)
        shot('頁簽_人數')
        names = pg.evaluate("()=>[...document.querySelectorAll('#gtabs button.gtab')].map(b=>{const r=document.createRange();r.selectNodeContents(b);const t=[];[...r.getClientRects()].forEach(x=>{if(!t.some(y=>Math.abs(y-x.top)<6))t.push(x.top)});return [b.textContent.trim(),t.length]})")
        ck('P-e', '五個頁簽的字都在一行', len(names) == 5 and all(n[1] == 1 for n in names), names)
        col = pg.evaluate("""()=>{const on=document.querySelector('#gtabs .gtab.on'),off=document.querySelector('#gtabs .gtab:not(.on)'),hd=document.querySelector('#grid thead tr.hdr th.g');
          const c=e=>getComputedStyle(e).backgroundColor;const lum=s=>{const m=s.match(/\\d+/g).map(Number);return .2126*m[0]+.7152*m[1]+.0722*m[2]};
          return {on:c(on),off:c(off),hd:c(hd),onLum:lum(c(on)),offLum:lum(c(off))}}""")
        ck('P-d', '選中頁簽與下方表頭同底色;沒選中的底色較淡', col['on'] == col['hd'] and col['offLum'] > col['onLum'], col)
        # 切頁簽列不動
        before = pg.evaluate("()=>[...document.querySelectorAll('#grid tbody tr')].map(r=>Math.round(r.getBoundingClientRect().top+r.getBoundingClientRect().height))")
        for t in ('pph', 'std', 'eff', 'info', 'hc'):
            pg.click('#gtabs button[data-gtab=%s]' % t); pg.wait_for_timeout(250)
            after = pg.evaluate("()=>[...document.querySelectorAll('#grid tbody tr')].map(r=>Math.round(r.getBoundingClientRect().top+r.getBoundingClientRect().height))")
            g2 = pg.evaluate("()=>{const g=document.getElementById('gtabs').getBoundingClientRect();const th=[...document.querySelectorAll('#grid thead tr.hdr th')].filter(t=>t.offsetWidth&&t.classList.contains('g'))[0].getBoundingClientRect();return Math.abs(g.left-th.left)}")
            ck('P-f-%s' % t, '切到「%s」頁簽:每一列位置不動,頁簽左緣仍切齊第一個變動欄(差 %.1fpx)' % (t, g2), before == after and g2 <= 1.5, (len(before), len(after), g2))
        pg.click('#gtabs button[data-gtab=std]'); pg.wait_for_timeout(250)
        # 捲到第 100 列(把現有列複製到 ≥120 列,只為了驗證 sticky;不碰資料)
        pg.evaluate("""()=>{const tb=document.querySelector('#grid tbody');const src=[...tb.querySelectorAll('tr')];let i=0;while(tb.querySelectorAll('tr').length<130){tb.appendChild(src[i%src.length].cloneNode(true));i++}}""")
        pg.evaluate("()=>{const w=document.querySelector('.wrap');w.scrollTop=w.scrollHeight*0.8}"); pg.wait_for_timeout(300)
        g3 = pg.evaluate("()=>({top:document.getElementById('gtabs').getBoundingClientRect().top, wrapTop:document.querySelector('.wrap').getBoundingClientRect().top, st:document.querySelector('.wrap').scrollTop, hdrTop:document.querySelector('#grid thead tr.hdr th.g').getBoundingClientRect().top})")
        ck('P-b', '捲到很下面(scrollTop=%d,約第 100 列以後):頁簽列仍在畫面上(離容器頂 %.0fpx),表頭也釘著' % (g3['st'], g3['top'] - g3['wrapTop']), g3['st'] > 2000 and 0 <= g3['top'] - g3['wrapTop'] <= 40 and g3['hdrTop'] - g3['wrapTop'] <= 80, g3)
        shot('頁簽_捲到第100列以後')
        # 往右捲到底:窗窄一點才有橫向捲動
        pg.set_viewport_size({'width': 1000, 'height': 900}); pg.wait_for_timeout(500)
        pg.click('#gtabs button[data-gtab=eff]'); pg.wait_for_timeout(300)
        pg.evaluate("()=>{const w=document.querySelector('.wrap');w.scrollTop=0;w.scrollLeft=0}"); pg.wait_for_timeout(200)
        l0 = pg.evaluate("()=>document.getElementById('gtabs').getBoundingClientRect().left")
        pg.evaluate("()=>{const w=document.querySelector('.wrap');w.scrollLeft=w.scrollWidth}"); pg.wait_for_timeout(300)
        sl = pg.evaluate("()=>document.querySelector('.wrap').scrollLeft")
        l1 = pg.evaluate("()=>document.getElementById('gtabs').getBoundingClientRect().left")
        ck('P-c', '往右捲到底(scrollLeft=%d):頁簽列不動(左緣 %.1f → %.1f)' % (sl, l0, l1), sl > 100 and abs(l0 - l1) <= 1.5, (sl, l0, l1))
        shot('頁簽_往右捲到底_窗1000')
        pg.set_viewport_size({'width': 360, 'height': 800}); pg.wait_for_timeout(400); shot('總表_最窄360')
        pg.set_viewport_size({'width': 1600, 'height': 900})

        # ── 更新鈕四種狀態(攔截 status,不按) ──
        def fake(body):
            pg.unroute('**/api/update/status')
            pg.route('**/api/update/status', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps(body)))
        states = [
            ('綠色可按', {'ok': True, 'current': 11, 'running': False, 'latest': None, 'available': {'batch': 12}, 'reachable': True, 'reach_code': None}, False, True, '有新版:第 12 批'),
            ('灰色已是最新', {'ok': True, 'current': 11, 'running': False, 'latest': None, 'available': None, 'reachable': True, 'reach_code': None}, True, False, '已是最新'),
            ('灰色連不到路徑', {'ok': True, 'current': 11, 'running': False, 'latest': None, 'available': None, 'reachable': False, 'reach_code': 'E-UPD-01'}, True, False, '連不到更新路徑'),
            ('灰色認證被拒', {'ok': True, 'current': 11, 'running': False, 'latest': None, 'available': None, 'reachable': False, 'reach_code': 'E-UPD-02'}, True, False, '連不到更新路徑'),
            ('更新中轉圈', {'ok': True, 'current': 11, 'running': True, 'latest': None, 'available': {'batch': 12}, 'reachable': True, 'reach_code': None}, True, False, '更新中'),
        ]
        for nm, body, dis, green, tip in states:
            fake(body)
            pg.goto(a.base + '/ie-list'); pg.wait_for_selector('#grid tbody tr')
            pg.wait_for_function("()=>typeof _upd!=='undefined' && !!_upd.tip", timeout=20000); pg.wait_for_timeout(300)      # 等狀態真的畫上去(資料多時慢,固定等 1.2 秒會在畫之前就量)
            st = pg.evaluate("""()=>{const b=document.getElementById('btn-update');return {dis:b.disabled,cls:b.className,bg:getComputedStyle(b).backgroundColor,txt:b.textContent.trim(),spin:!!b.querySelector('.spin'),pe:getComputedStyle(b).pointerEvents}}""")
            pg.mouse.move(5, 5); pg.wait_for_timeout(100)      # 先離開(重載後滑鼠還停在原處,不會再送 mouseenter)
            pg.hover('#updwrap'); pg.wait_for_timeout(300)
            tt = pg.evaluate("()=>{const t=document.getElementById('updtip');return t&&t.style.display==='block'?t.textContent:''}")
            isgreen = (st['bg'] == 'rgb(31, 122, 77)')
            ok = (st['dis'] == dis) and (isgreen == green) and st['txt'] == '更新' and (tip in tt) and (st['spin'] == (nm == '更新中轉圈'))
            ck('U-' + nm, '更新鈕「%s」:disabled=%s 綠色=%s 字=「%s」轉圈=%s 提示「%s」' % (nm, st['dis'], isgreen, st['txt'], st['spin'], tt.replace('\n', ' / ')), ok, (st, tt))
            shot('更新鈕_' + nm)
            if dis:
                # 真的按不動:嘗試點(force),不得送出 apply
                hit = []
                pg.on('request', lambda rq: hit.append(rq.url) if '/api/update/apply' in rq.url else None)
                try: pg.click('#btn-update', force=True, timeout=1500)
                except Exception: pass
                pg.wait_for_timeout(500)
                ck('U-%s-無反應' % nm, '灰色/更新中:硬點下去沒有送出任何更新請求,也沒跳訊息', not hit, hit)
        br.close()
    bad = [r for r in RES if not r[2]]
    print('\n版面自驗:共 %d 條,通過 %d,沒過 %d' % (len(RES), len(RES) - len(bad), len(bad)))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
