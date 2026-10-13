# -*- coding: utf-8 -*-
"""編輯頁既有功能自檢 —— 逐條對照 `DC\\1_規格\\M1_IE\\既有功能清單.md`。

用法:python tools\\edit_page_selfcheck.py [--base http://127.0.0.1:5140]
規矩:每次改完 ie_model_edit.html / 後端相關碼,先跑這支;有任何一條 ✗ 就不准交。
※只讀:會在畫面上打字量公式,但從不按【儲存】;不建任何版本。
前提資料:GD-M3「C849新版」(版 6,未鎖定,各頁有資料)。庫裡有通過版時另外驗鎖定版;沒有就標「未執行」(2026-10-07 清理後庫裡只剩 GD-M3,且不得核准它)。帳號密碼都是 sim2026。
"""
import os
import re
import sys
import json
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright

BASE = None                        # 沒給 --base ⇒ 自動起隔離複本(5140 庫的複本 + 臨時埠);給了活的 5140 ⇒ 拒跑
if '--base' in sys.argv:
    BASE = sys.argv[sys.argv.index('--base') + 1]
from _live_guard import resolve_base      # 會寫入:活的 5140 一律拒跑
BASE = resolve_base(BASE)
DBP = os.environ.get('ATLAS_ISOLATED_DB') or os.environ.get('ATLAS_DB') or r'D:\smartpn-station\station.db'      # 挑 Model 時讀的庫(隔離複本)


def find_unlocked():
    """「未鎖定、有資料」的那一顆(未鎖定版那幾條檢查的對象)。預設是 GD-M3(id 3、版 6);
    ★2026-10-08 起 5140 可能放了模擬資料(GD-M3 被核准鎖定)⇒ 改找庫裡【沒有任何通過版、而且有工序列】的第一顆(例如草稿的 SIM-M3),
    找不到就退回 (3, 6)(行為與之前相同)。這不是為了讓檢查過關而放寬 —— 檢查要驗的是「未鎖定的 Model 長怎樣」,對象本來就該是庫裡未鎖定的那一顆。"""
    import sqlite3, os
    try:
        c = sqlite3.connect('file:%s?mode=ro' % DBP.replace(chr(92), '/'), uri=True)
        rows = c.execute("SELECT m.id, (SELECT MAX(s.id) FROM model_ie_stage s WHERE s.model_id=m.id AND s.stage_name NOT LIKE '~scratch~%') FROM model m "
                         "WHERE NOT EXISTS (SELECT 1 FROM model_ie_stage_approved a WHERE a.model_id=m.id) "
                         "AND (SELECT COUNT(DISTINCT p.segment) FROM model_ie_process p WHERE p.model_id=m.id)=4 ORDER BY m.id").fetchall()      # 四個頁籤(裁斷/針車/成型/STF)都有工序列,頁面檢查才有東西可量
        c.close()
        if rows and rows[0][1]:
            return (rows[0][0], rows[0][1])
        raise RuntimeError('庫裡找不到「沒有通過版、有工序列」的 Model')      # 不寫死退路 (3, 6)
    except Exception as e:
        raise RuntimeError('挑未鎖定 Model 失敗:%s' % e)


M3, M3_STAGE = find_unlocked()          # 未鎖定、有資料
RED = '--red' in sys.argv      # 紅向實證:載入後故意把合併鈕、＋工序組、匯入鈕、插刪鈕從畫面上拿掉,對應那幾條必須變紅
RES = []                      # (id, 名稱, ok(True/False/None=未執行), 實得)


def ck(fid, name, ok, got=''):
    RES.append((fid, name, bool(ok), str(got)[:160]))


def sk(fid, name, why):
    """未執行:不算過、也不算沒過,單獨計數並印出原因(沒有東西可驗不能記成綠燈)。"""
    RES.append((fid, name, None, why))


def find_locked():
    """庫裡任何一個【通過版】(model, stage, eolr);沒有 → None。2026-10-07 清理測試資料後庫裡只剩 GD-M3 規格書那一顆,
    而 GD-M3 不准被核准成鎖定版(Jim 要用它驗)⇒ 鎖定版相關的畫面檢查沒有東西可打,如實標「未執行」。"""
    import sqlite3, os
    try:
        c = sqlite3.connect('file:%s?mode=ro' % DBP.replace(chr(92), '/'), uri=True)
        r = c.execute('SELECT model_id, stage_id FROM model_ie_stage_approved ORDER BY id LIMIT 1').fetchone()
        c.close()
        return (r[0], r[1]) if r else None
    except Exception:
        return None


_lk = find_locked()
M4, M4_LOCKED = _lk if _lk else (None, None)


def login(br, user, w=1500, h=900):
    pg = br.new_page(viewport={'width': w, 'height': h})
    pg.on('dialog', lambda d: d.accept())
    pg.goto(BASE + '/login')
    pg.locator('#username').fill(user)
    pg.locator('#password').fill('sim2026')
    pg.keyboard.press('Enter')
    pg.wait_for_url(re.compile(r'/(app|allocation)'), timeout=20000)
    pg.wait_for_load_state('networkidle')
    return pg


def open_edit(pg, mid, stage, seg='cutting', eolr=60):
    pg.goto('%s/ie-edit?model_id=%d&eolr=%d&segment=%s' % (BASE, mid, eolr, seg))
    pg.wait_for_timeout(2200)
    if stage:
        pg.select_option('#stage-sel', str(stage))
        pg.wait_for_timeout(2200)
    if RED and mid == M3:
        pg.evaluate("document.querySelectorAll('.btn-merge-row,.btn-addpost,.btn-import').forEach(e=>e.remove())")


def ev(pg, js, arg=None):
    return pg.evaluate(js, arg) if arg is not None else pg.evaluate(js)


def api_json(pg, path):
    return pg.evaluate("async(p)=>{const r=await fetch(p);return {s:r.status,j:await r.json().catch(()=>({}))}}", path)


def run_locked(br, ed, base, model, stage, tag=''):
    """鎖定版相關檢查(D 鎖定版 + E 其他角色)。base/model/stage 指到有通過版的站(正式庫有就用正式庫,沒有就走演練複本)。"""
    global BASE, M4, M4_LOCKED
    _b, _m, _s = BASE, M4, M4_LOCKED
    BASE, M4, M4_LOCKED = base, model, stage
    _n0 = len(RES)
    _own = ed is None
    if _own:
        ed = login(br, 'editor')
    try:
        # ── D 鎖定版 ──
        open_edit(ed, M4, M4_LOCKED)
        lk = ev(ed, """()=>({橫幅:document.getElementById('lockbar').innerText,儲存灰:document.getElementById('btn-save').disabled,
            可輸入格:[...document.querySelectorAll('#grid input,#grid select')].filter(i=>!i.disabled&&!i.readOnly).length,
            插刪鈕:[...document.querySelectorAll('#grid .btn-ins')].filter(e=>e.offsetParent).length,另存:getComputedStyle(document.getElementById('btn-save-as')).display})""")
        ck('F12', '鎖定橫幅逐字「本版已核准鎖定,修改請用另存新版」', lk['橫幅'] == '本版已核准鎖定,修改請用另存新版', lk['橫幅'])
        ck('F44b', '鎖定版:欄位可改、儲存灰掉、另存新版在', lk['可輸入格'] > 0 and lk['儲存灰'] and lk['另存'] != 'none', lk)
        ck('F44c', '鎖定版(editor):插入/刪除鈕看得到', lk['插刪鈕'] > 0, lk['插刪鈕'])
        tl = ev(ed, "({合:[...document.querySelectorAll('.btn-merge-row')].filter(e=>e.offsetParent).length,匯入:[...document.querySelectorAll('.btn-import')].filter(e=>e.offsetParent).length,加組:[...document.querySelectorAll('.btn-addpost')].filter(e=>e.offsetParent).length})")
        ck('F44d', '鎖定版(editor):合併/匯入/＋工序組 三顆看得到(7a:一顆都不藏)', tl['合'] > 0 and tl['匯入'] > 0 and tl['加組'] > 0, tl)

        # ── E 其他角色 ──
        for role in ('manager', 'admin', 'viewer'):
            pg = login(br, role)
            open_edit(pg, M4, M4_LOCKED)
            r = ev(pg, """()=>({可輸入格:[...document.querySelectorAll('#grid input,#grid select')].filter(i=>!i.disabled&&!i.readOnly).length,
                插刪合:[...document.querySelectorAll('#grid .btn-ins,#grid .btn-del,#grid .btn-merge-row,#grid .btn-import,#grid .btn-addpost')].filter(e=>e.offsetParent).length,
                儲存另存送審節點:document.querySelectorAll('#btn-save,#btn-save-as,#btn-submit-review').length,橫幅:document.getElementById('lockbar').innerText})""")
            ck('F50-' + role, '%s:全頁唯讀(可輸入格 0、插/×/合/匯入/＋工序組 0、儲存/另存/送審節點 0)' % role, r['可輸入格'] == 0 and r['插刪合'] == 0 and r['儲存另存送審節點'] == 0, r)
            ck('F12-' + role, '%s 看到同一句鎖定橫幅' % role, r['橫幅'] == '本版已核准鎖定,修改請用另存新版', r['橫幅'])
            pg.close()
    finally:
        if _own:
            ed.close()
        BASE, M4, M4_LOCKED = _b, _m, _s
        if tag:
            for _i in range(_n0, len(RES)):
                RES[_i] = (RES[_i][0] + tag, RES[_i][1], RES[_i][2], RES[_i][3])


with sync_playwright() as p:
    br = p.chromium.launch()
    ed = login(br, 'editor')
    open_edit(ed, M3, M3_STAGE)

    # ── A 頁頂 ──
    ck('F01', '返回鈕', ev(ed, "!!document.getElementById('btn-back')&&!!document.getElementById('btn-back').offsetParent"))
    ck('F02', 'EOLR 60/120 兩顆鈕', ev(ed, "!!document.getElementById('eolr-60')&&!!document.getElementById('eolr-120')"))
    ck('F03', '版本下拉有選項', ev(ed, "document.querySelectorAll('#stage-sel option').length>=1"))
    ck('F04', '另存新版(editor 可見)', ev(ed, "!!document.getElementById('btn-save-as')&&getComputedStyle(document.getElementById('btn-save-as')).display!=='none'"))
    ck('F06', '儲存鈕(未鎖定可按)', ev(ed, "!!document.getElementById('btn-save')&&!document.getElementById('btn-save').disabled"))
    ck('F07', '送審鈕(editor 可見)', ev(ed, "!!document.getElementById('btn-submit-review')&&getComputedStyle(document.getElementById('btn-submit-review')).display!=='none'"))
    ck('F09', '語言切換三顆', ev(ed, "['lang-zh','lang-en','lang-vi'].every(i=>!!document.getElementById(i))"))
    ck('F10', '四個頁籤', ev(ed, "['tab-cutting','tab-stitching','tab-assembly','tab-stf'].every(i=>!!document.getElementById(i))"))
    ck('F11', '離線重新連線鈕存在且平常不可見', ev(ed, "(()=>{const b=document.getElementById('btn-retry');return !!b&&!b.offsetParent})()"))

    # ── B 分區 ──
    # ★夜間工單 20261012 第三項:各區欄數不寫死——分區清單與基本欄數取自 Excel 規格(`expected_zones()` / `EXCEL_ZONE_COLS`,含品包覆蓋層),
    #   post 組欄數 = 3 × 這個 Model 在庫裡 active 的 post 組數(`model_post_op`,動態)。(原本寫死 [30,7,11,11,11,11,7,7,3] = 舊測試鞋型 6 組、9 區,不含品包。)
    import sqlite3 as _sq
    os.environ['ATLAS_DB'] = DBP
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'flask_backend'))
    import database as _d
    _X = _d._XLS.EXCEL_ZONE_COLS
    _cn = _sq.connect('file:%s?mode=ro' % DBP.replace(chr(92), '/'), uri=True)
    EXPECT = {sg: [len([c for c in _X[(sg, z)] if not c[1].startswith('post::')])
                   + 3 * _cn.execute('SELECT COUNT(*) FROM model_post_op WHERE model_id=? AND segment=? AND zone=? AND active=1', (M3, sg, z)).fetchone()[0]
                   for (s_, z, _src) in _d._XLS.expected_zones() if s_ == sg] for sg in ('cutting', 'stitching', 'assembly', 'stf')}
    _cn.close()
    seg_ok = {}
    per = {}
    for seg in EXPECT:
        open_edit(ed, M3, M3_STAGE, seg)
        cols = ev(ed, "[...document.querySelectorAll('.ztwrap table.zt')].map(t=>t.querySelector('thead tr:last-child').children.length)")
        seg_ok[seg] = (cols == EXPECT[seg])
        per[seg] = ev(ed, """()=>({
          外框:[...document.querySelectorAll('.ztwrap')].every(w=>getComputedStyle(w).borderTopWidth==='1px'&&getComputedStyle(w).marginBottom==='22px'),
          標題高:Math.max(...[...document.querySelectorAll('tr.zone-h')].map(t=>Math.round(t.getBoundingClientRect().height))),
          標題底色:[...document.querySelectorAll('tr.zone-h td')].every(t=>getComputedStyle(t).backgroundColor==='rgb(227, 235, 251)'),
          欄數契約:[...document.querySelectorAll('.ztwrap table.zt')].every(t=>{const n=t.querySelector('thead tr:last-child').children.length;return (()=>{const cov=[]; return [...t.querySelectorAll('tbody tr')].every(r=>{const act=cov.filter(x=>x>0).length; const ok=(r.children.length+act===n); for(let i=0;i<cov.length;i++){if(cov[i]>0)cov[i]--} [...r.children].forEach(c=>{if(c.rowSpan>1)cov.push(c.rowSpan-1)}); return ok})})()}),
          序號欄只有數字加鈕:[...document.querySelectorAll('tr[data-zone][data-seq]:not([data-newrow])')].every(t=>/^\\d+$/.test(t.children[0].childNodes[0].nodeValue.trim())&&t.children[0].querySelector('.btn-ins')&&t.children[0].querySelector('.btn-del')),
          最右欄節點:document.querySelectorAll('.actcol').length,
          空白列無鈕:[...document.querySelectorAll('tr[data-newrow]')].every(t=>!t.querySelector('.btn-ins,.btn-del,.btn-merge-row')),
          合併鈕:[...document.querySelectorAll('tr[data-zone][data-seq]:not([data-newrow])')].filter(t=>t.querySelector('input.ac')).every(t=>!!t.querySelector('input.ac').closest('td').querySelector('.btn-merge-row')),
          衍生欄鎖死:[...document.querySelectorAll('input.d-normal_time,input.st-out,input.th-out')].every(i=>i.disabled||i.readOnly),
          第一欄固定:[...document.querySelectorAll('td.frz-1')].slice(0,3).every(t=>getComputedStyle(t).position==='sticky')})""")
    ck('F20', '四頁分區數與各區欄數(依 Excel 規格 + 該 Model 的 post 組數算出,不寫死)', all(seg_ok.values()), seg_ok)
    ck('F21', '分區外框 1px、區間空隙 22px', all(v['外框'] for v in per.values()))
    ck('F22', '分區標題列橫的一行(列高 ≤ 40px)', all(v['標題高'] <= 40 for v in per.values()), {k: v['標題高'] for k, v in per.items()})
    ck('F22b', '分區標題列淺藍底', all(v['標題底色'] for v in per.values()))
    ck('F47', '每列格數 = 表頭欄數(四頁;被合併群 rowspan 蓋住的格要算進去——匯入帶來的合併群讓人數格跨列,舊版沒有合併群資料所以沒量到)', all(v['欄數契約'] for v in per.values()))
    ck('F30', '序號欄 = 數字 + 插/×(不在最右欄)', all(v['序號欄只有數字加鈕'] and v['最右欄節點'] == 0 for v in per.values()))
    ck('F34', '常駐空白新增列沒有插/×/合', all(v['空白列無鈕'] for v in per.values()))
    ck('F32', '實際人數格內的「合」鈕(每個有資料列)', all(v['合併鈕'] for v in per.values()))
    ck('F35', '衍生欄(正常/標時/理論)灰底鎖死', all(v['衍生欄鎖死'] for v in per.values()))
    ck('F46', '序號欄固定(sticky)', all(v['第一欄固定'] for v in per.values()))

    # 收合/展開
    open_edit(ed, M3, M3_STAGE, 'stitching')
    h0 = ev(ed, "document.querySelector('.ztwrap').getBoundingClientRect().height")
    ed.locator('tr.zone-h').first.click(); ed.wait_for_timeout(400)
    h1 = ev(ed, "document.querySelector('.ztwrap').getBoundingClientRect().height")
    ed.locator('tr.zone-h').first.click(); ed.wait_for_timeout(400)
    h2 = ev(ed, "document.querySelector('.ztwrap').getBoundingClientRect().height")
    ck('F23', '點分區標題列可收合、再點展開', h1 < h0 and abs(h2 - h0) < 3, (h0, h1, h2))
    ck('F24', '分區小計(理論/實際人數)在標題列', ev(ed, "[...document.querySelectorAll('tr.zone-h')].every(t=>t.querySelector('[data-zone-th]')&&t.querySelector('[data-zone-ac]'))"))

    # 序號欄點擊 = 選取合併
    ed.locator('tr[data-zone][data-seq]:not([data-newrow]) td.frz-1').first.click(position={'x': 8, 'y': 8}); ed.wait_for_timeout(300)
    ck('F31', '點序號格 = 選取(合併用)', ev(ed, "!!document.querySelector('td.frz-1.merge-sel')"))
    open_edit(ed, M3, M3_STAGE, 'stitching')          # 重載清掉選取

    # ── C 欄位 ──
    open_edit(ed, M3, M3_STAGE, 'cutting')
    ck('F36', '連刀欄是下拉,鍵盤打字無效', ev(ed, "document.querySelectorAll('select.il').length>0"))
    il = ed.locator('select.il').first
    before = il.input_value(); il.focus(); ed.keyboard.type('8'); ed.keyboard.type('6')
    ck('F36b', '連刀欄鍵盤打字不改值', il.input_value() == before, (before, il.input_value()))
    # ATOM 公式(只打字、不存檔)
    row = ed.locator('tr[data-zone="ATOM"][data-newrow="1"]').first
    for cls, v in (('s-machine_cut_time', '30'), ('lay', '4'), ('qty', '2'), ('ap', '12')):
        f = row.locator('input.' + cls); f.click(); f.press_sequentially(v, delay=20); ed.keyboard.press('Tab')
    got = [row.locator(c).input_value() for c in ('input.d-normal_time', 'input.st-out')]
    ck('F39', 'ATOM:切割30/層4/片2/寬放12 → 正常 15.0 / 標時 16.8', got == ['15.0', '16.8'], got)
    open_edit(ed, M3, M3_STAGE, 'cutting')            # 丟掉沒存的字
    # F40 原斷言「裁斷機 post 徽章 + 展開全部(⊞)」作廢——【依 BT-38 / C-861(10_SPEC 8-4-4,取代 8-4-3):post 固定每組三欄全展開、無折疊;§5-3「預設收合成徽章」已連帶失效;徽章節點已自 ie_model_edit.html 移除】
    #   取代為規格 8-4-4 驗收③ 自己的判準:徽章節點 0、展開/收合鈕節點 0、post 三欄(標時/理論/實際)輸入格都在 DOM 且可見
    ck('F40', '裁斷機 post:徽章 0、展開/收合鈕 0、三欄全展開(8-4-4 驗收③)', ev(ed, "document.querySelectorAll('.pbadge,.pnone').length===0&&document.querySelectorAll('[onclick*=togglePost],[onclick*=expandAllPosts],[data-expall]').length===0&&[...document.querySelectorAll('table.zt[data-zone=\"裁斷機\"] tbody tr [class^=ps-]')].filter(e=>e.offsetParent!==null).length>=1"))
    ck('F41', '＋工序組鈕(裁斷機)', ev(ed, "!!document.querySelector('.btn-addpost')"))
    ck('F42', '每個分區都有「匯入」鈕', ev(ed, "[...document.querySelectorAll('.ztwrap')].every(w=>!!w.querySelector('.btn-import'))"))
    ck('F43', '資料列可拖拉(draggable)', ev(ed, "[...document.querySelectorAll('tr[data-zone][data-seq]:not([data-newrow])')].every(t=>t.draggable)"))
    ck('F44', '裁斷頁沒有機台下拉', ev(ed, "document.querySelectorAll('select.mt-seg,select.s-machine_type').length===0"))

    # 兩個下拉
    mt = api_json(ed, '/api/machine_types?grouped=1')['j']
    dd = {}
    for seg, own in (('stitching', 'Stitching'), ('assembly', 'Assembly'), ('stf', 'Stockfitting')):
        open_edit(ed, M3, M3_STAGE, seg)
        blank = ed.locator('tr[data-newrow="1"]').first
        sg = blank.locator('select.mt-seg'); mc = blank.locator('select.s-machine_type')
        counts = {}
        for t in ('Stitching', 'Assembly', 'Stockfitting'):
            sg.select_option(t); ed.wait_for_timeout(150)
            counts[t] = mc.evaluate("s=>[...s.options].filter(o=>o.value!=='').length")
        sg.select_option(own); ed.wait_for_timeout(150)
        want = {k: len(v) for k, v in mt['by_segment'].items()}
        dd[seg] = (sg.input_value() == own and counts == want)
    ck('F37', '針車/成型/STF 兩個下拉:第一層預設本頁段、第二層數量=資料庫啟用筆數(現撈)', all(dd.values()), dd)

    if M4 is None:
        sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
        from rehearsal import Rehearsal
        with Rehearsal() as _rh:
            run_locked(br, None, _rh.base, _rh.model, _rh.stage, tag='(演練複本)')
            import subprocess as _sp
            _o = _sp.run([sys.executable, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), 'number_consistency.py'), '--json'],
                         capture_output=True, encoding='utf-8', errors='replace', env=dict(__import__('os').environ, ATLAS_DB=_rh.db, PYTHONIOENCODING='utf-8'), timeout=300)
            NC_REH = json.loads(_o.stdout.strip().splitlines()[-1]) if _o.returncode in (0, 1) and _o.stdout.strip() else None
        ck('REH', '演練複本用完已刪除(暫存資料夾與庫都不在)', _rh.gone, _rh.dir)
    else:
        run_locked(br, ed, BASE, M4, M4_LOCKED)
    vw = login(br, 'viewer')
    s = api_json(vw, '/api/model/%d/ie?eolr=60&segment=cutting' % M3)
    ck('F51', 'viewer 讀沒有鎖定版的 Model → 403', s['s'] == 403, s['s'])
    vw.close()
    br.close()

# ── F 數字一致性(全庫每顆 Model、每一版、每個 EOLR;只讀庫,不經畫面) ──
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import number_consistency as _nc
NC_BAD = []
NC_REH = globals().get('NC_REH')
for _fid, _name, _cnt, _bad in _nc.run():
    if _cnt == 0 and NC_REH:
        _rr = [x for x in NC_REH if x[0] == _fid][0]
        _fid, _name, _cnt, _bad = _fid + '(演練複本)', _rr[1], _rr[2], _rr[3]
    if _cnt == 0:
        sk(_fid, '數字一致性:%s' % _name, '比對 0 格(庫裡沒有可比的資料,例如沒有通過版)')
        continue
    ck(_fid, '數字一致性:%s(比對 %d 格)' % (_name, _cnt), not _bad, '不符 %d 格,首筆:%s' % (len(_bad), _bad[0]) if _bad else '')
    NC_BAD += _bad
if NC_BAD:
    print('數字一致性不符清單(逐格):')
    for _b in NC_BAD:
        print('   ✗', _b)

bad = [r for r in RES if r[2] is False]
skipped = [r for r in RES if r[2] is None]
print('=' * 70)
for fid, name, ok, got in RES:
    if ok is None:
        print('－ ' + fid.ljust(8) + name + '   ← 未執行:' + got)
    else:
        print(('✓ ' if ok else '✗ ') + fid.ljust(8) + name + ('' if ok else '   ← 實得 ' + got))
print('=' * 70)
print('總共 %d 條自動自檢,通過 %d,沒過 %d,未執行 %d(未執行 = 庫裡沒有可驗的東西,不算過)' % (len(RES), len(RES) - len(bad) - len(skipped), len(bad), len(skipped)))
sys.exit(1 if bad else 0)
