# -*- coding: utf-8 -*-
"""全系統搜尋入口統一 NFKC + 小寫(工單 20261017 第十六項第 4 件;中樞裁,呈現決定)。演練複本上跑(不動 5140)。
母體 = 第十五項第 2 件重掃的全部搜尋入口(served 頁面 + 後端),每處:
  在搜尋框打「全形 + 換大小寫」的 ｚＱđ－７７,要找得到資料裡的 ZqĐ-77(含越文 Đ:非 ASCII 大小寫)。
  前端各頁:把一筆含標記的資料放進該頁已載入的資料陣列(只放資料、不動頁面程式),再走該頁自己的篩選函式,
           觀測篩選結果裡有沒有那筆(攔截的是畫面輸出那一層 render,篩選邏輯原封不動)。
  E1 IE 總覽 /ie 鞋型搜尋        E2 /ie Model 管理搜尋         E3 /ie/cutting 裁斷搜尋      E4 /ie/matrix ART 篩選
  E5 /ie/reviews 送審清單搜尋    E6 /ds03 記錄瀏覽搜尋          E7 /ds03 越文→中文對照查詢   E8 /admin/users 指派鞋型搜尋
  E9 後端 agent 查詢比對鞋型(admin 打 /api/agent/query)
  (IE 總表 ie_list 四處 → test_agent_b3;分區匯入兩支伺服器搜尋 → test_search_server_norm,本檔不重測)
  S0 靜態:上面八頁的比對函式 atlasNorm 逐字相同、且該頁搜尋處不再出現單用 toLowerCase 的比對
紅向(每處一個,只把那一處改回第十六項之前的寫法;全部過紅向框架 tools/redframe.py):R1~R8 前端字串替換、R9 後端 _search_norm 改回只小寫
用法:python test_search_unify.py
"""
import os, re, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402
import redframe as RF                              # noqa: E402

MARK = 'ZqĐ-77'                 # 資料裡的寫法
QRY = 'ｚＱđ－７７'              # 使用者打的:全形、大小寫顛倒、越文小寫
NORM = "function atlasNorm(s){ return String(s==null?'':s).normalize('NFKC').toLowerCase(); }"
PAGES = ['admin_users.html', 'ds03_ob_interface.html', 'ie_cutting.html', 'ie_interface.html', 'ie_matrix.html', 'review_queue.html', 'ie_list.html']

# 紅向:頁面路徑 → (新寫法, 第十六項之前的舊寫法)
RED = {
    '紅向R1_總覽搜尋改回': ('E1', 'ie', [("""  const q = atlasNorm(document.getElementById('search').value);
  if(!q){ renderGroupedTable(allGroups); return; }
  const filtered = allRecords.filter(r=>
    atlasNorm(r.model_name).includes(q)||
    (r.arts||[]).some(a=>atlasNorm(a).includes(q))""", """  const q = document.getElementById('search').value.toLowerCase();
  if(!q){ renderGroupedTable(allGroups); return; }
  const filtered = allRecords.filter(r=>
    (r.model_name||'').toLowerCase().includes(q)||
    (r.arts||[]).some(a=>a.toLowerCase().includes(q))""")]),
    '紅向R2_Model管理搜尋改回': ('E2', 'ie', [("""  const q = atlasNorm(document.getElementById('mm-search').value).trim();
  let ms = [...MODELS_CACHE];
  if(q) ms = ms.filter(m=>atlasNorm(m.model_key).includes(q)||atlasNorm(m.display_name).includes(q));""", """  const q = (document.getElementById('mm-search').value||'').trim().toLowerCase();
  let ms = [...MODELS_CACHE];
  if(q) ms = ms.filter(m=>(m.model_key||'').toLowerCase().includes(q)||(m.display_name||'').toLowerCase().includes(q));""")]),
    '紅向R3_裁斷搜尋改回': ('E3', 'ie/cutting', [("""  const q    = atlasNorm(document.getElementById('search').value).trim();""",
                                              """  const q    = document.getElementById('search').value.toLowerCase().trim();"""),
                                             ("""    atlasNorm(r.process_name).includes(q)||
    atlasNorm(r.art).includes(q)||
    atlasNorm(r.part_name).includes(q)""", """    (r.process_name||'').toLowerCase().includes(q)||
    (r.art||'').toLowerCase().includes(q)||
    (r.part_name||'').toLowerCase().includes(q)""")]),
    '紅向R4_矩陣篩選改回': ('E4', 'ie/matrix', [("""    tr.dataset.art = atlasNorm(row.art);
    tr.dataset.model = atlasNorm(row.model);""", """    tr.dataset.art = row.art.toLowerCase();
    tr.dataset.model = (row.model || '').toLowerCase();"""),
                                            ("  const q = atlasNorm(document.getElementById('filter-art').value);",
                                             "  const q = document.getElementById('filter-art').value.toLowerCase();")]),
    '紅向R5_送審清單搜尋改回': ('E5', 'ie/reviews', [("""  const q = atlasNorm(qWord(id));
  if(!q) return rows;
  return rows.filter(r => [r.model_name, r.model_key, r.art]
    .some(v => atlasNorm(v).includes(q)));""", """  const q = qWord(id).toLowerCase();
  if(!q) return rows;
  return rows.filter(r => [r.model_name, r.model_key, r.art]
    .some(v => String(v==null?'':v).toLowerCase().includes(q)));""")]),
    '紅向R6_記錄瀏覽搜尋改回': ('E6', 'ds03', [("""  const q = atlasNorm(document.getElementById('rec-search').value);
  renderRecordList(q
    ? allRecords.filter(r =>
        atlasNorm(r.art).includes(q) ||
        atlasNorm(r.model).includes(q))""", """  const q = document.getElementById('rec-search').value.toLowerCase();
  renderRecordList(q
    ? allRecords.filter(r =>
        (r.art   || '').toLowerCase().includes(q) ||
        (r.model || '').toLowerCase().includes(q))""")]),
    '紅向R7_越文對照改回': ('E7', 'ds03', [("""  const v = atlasNorm(viet).trim();
  if (lookup[v]) return lookup[v];
  for (const [k, zh] of Object.entries(lookup)) {
    const kn = atlasNorm(k);
    if (kn === v) return zh;
  }
  for (const [k, zh] of Object.entries(lookup)) {
    const kn = atlasNorm(k);
    if (v.includes(kn) || kn.includes(v)) return zh;
  }""", """  const v = viet.toLowerCase().trim();
  if (lookup[v]) return lookup[v];
  for (const [k, zh] of Object.entries(lookup)) {
    if (v.includes(k) || k.includes(v)) return zh;
  }""")]),
    '紅向R8_指派鞋型搜尋改回': ('E8', 'admin/users', [("""    const txt = atlasNorm(m.model_name||m.art||'');
    return !q || txt.includes(atlasNorm(q));""", """    const txt = (m.model_name||m.art||'').toLowerCase();
    return !q || txt.includes(q.toLowerCase());""")]),
    '紅向R9_後端agent比對改回只小寫': ('E9', None, "import database as _d\n_o = _d._search_norm\n_d._search_norm = lambda s: (s or '').lower()\nassert _d._search_norm is not _o\n"),
}


LAST_MECH = []   # 機制層錯誤(破壞沒下成功);頁面因此載不起來時 main 仍讀得到


def run(mode, only=None, extra='', subs=None):
    res = []

    def ck(fid, name, ok, got=''):
        res.append((fid, bool(ok), got))
        print(('  ✓ ' if ok else '  ✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:400]))

    def want(fid):
        return only is None or fid == only

    mech = LAST_MECH; mech.clear()
    with Rehearsal(extra_code=extra) as rh, sync_playwright() as p:
        br = p.chromium.launch()

        def login(user, route_page=None, pairs=None, api_hook=None):
            pg = br.new_page(viewport={'width': 1500, 'height': 950})
            pg.on('dialog', lambda d: d.accept())
            if route_page and pairs:
                def fix(route):
                    try:
                        r = route.fetch(); t = r.text()
                        crlf = '\r\n' in t
                        for a, b in pairs:
                            if crlf:   # 這幾頁存檔是 CRLF,錨點跟著換,不然機制層會判找不到
                                a, b = a.replace('\n', '\r\n'), b.replace('\n', '\r\n')
                            t = RF.replace_once(t, a, b)
                        route.fulfill(response=r, body=t)
                    except RF.RedInvalid as ex:
                        mech.append(str(ex)); route.abort()
                # 錨定整段路徑:不然 /ie/cutting 也會命中 /api/ie/cutting(JSON),機制層判找不到錨點
                pg.route(re.compile(r'^https?://[^/]+/%s(\?.*)?$' % re.escape(route_page)), fix)
            if api_hook:
                pg.route(re.compile(r'/api/ie/list_all(\?.*)?$'), api_hook)
            pg.goto(rh.base + '/login'); pg.fill('#username', user); pg.fill('#password', 'sim2026'); pg.keyboard.press('Enter')
            pg.wait_for_url(re.compile(r'/(app|allocation|change-password)'), timeout=20000)
            return pg

        def goto(pg, path, ready):
            pg.goto(rh.base + path); pg.wait_for_function(ready, timeout=30000); pg.wait_for_timeout(800)

        def red_for(path):
            if not subs or subs[0] != path:
                return None, None
            return subs[0], subs[1]

        # E1 / E2 /ie
        if want('E1') or want('E2'):
            rp, pairs = red_for('ie')
            pg = login('manager', rp, pairs)
            goto(pg, '/ie', "typeof allRecords!=='undefined' && typeof filterTable==='function'")
            if want('E1'):
                got = pg.evaluate("""([m,q])=>{allRecords.push({model_name:'B16 '+m, arts:['A-'+m], art_models:[]});
                    let cap=null; const orig=renderGroupedTable; renderGroupedTable=function(g){cap=g;};
                    document.getElementById('search').value=q; filterTable(); renderGroupedTable=orig;
                    return (cap||[]).some(g=>(g.model_name||'').indexOf(m)>=0);}""", [MARK, QRY])
                ck('E1', '/ie 鞋型搜尋:打 %s 找得到 %s → %s' % (QRY, MARK, got), got is True, got)
            if want('E2'):
                got = pg.evaluate("""([m,q])=>{MODELS_CACHE.push({id:-77, model_key:'K-'+m, display_name:'D '+m, art_count:1});
                    document.getElementById('mm-search').value=q; renderModelManage();
                    return document.getElementById('mm-list').innerText.indexOf(m)>=0;}""", [MARK, QRY])
                ck('E2', '/ie Model 管理搜尋:打 %s 找得到 → %s' % (QRY, got), got is True, got)
            pg.close()
        if want('E3'):
            rp, pairs = red_for('ie/cutting')
            pg = login('manager', rp, pairs)
            goto(pg, '/ie/cutting', "typeof allRecords!=='undefined' && typeof applyFilters==='function'")
            got = pg.evaluate("""([m,q])=>{allRecords.push({process_name:'P '+m, art:'', part_name:'', flag:'', value_type:''});
                let cap=null; const orig=renderTable; renderTable=function(r){cap=r;};
                document.getElementById('search').value=q; applyFilters(); renderTable=orig;
                return (cap||[]).some(r=>(r.process_name||'').indexOf(m)>=0);}""", [MARK, QRY])
            ck('E3', '/ie/cutting 搜尋:打 %s 找得到 → %s' % (QRY, got), got is True, got)
            pg.close()
        if want('E4'):
            rp, pairs = red_for('ie/matrix')
            pg = login('manager', rp, pairs)
            goto(pg, '/ie/matrix', "typeof matrixData!=='undefined' && matrixData && document.getElementById('matrix-table')")
            got = pg.evaluate("""([m,q])=>{matrixData.rows.push({art:'A-'+m, model:'M '+m, eolr:120, cells:[], header_id:null});
                renderTable(matrixData); document.getElementById('filter-art').value=q; applyFilter();
                const tr=[...document.querySelectorAll('#matrix-table tbody tr')].find(t=>t.cells[0].textContent.indexOf(m)>=0);
                return tr? tr.style.display!=='none' : 'no-row';}""", [MARK, QRY])
            ck('E4', '/ie/matrix ART 篩選:打 %s 那一列仍顯示 → %s' % (QRY, got), got is True, got)
            pg.close()
        if want('E5'):
            rp, pairs = red_for('ie/reviews')
            pg = login('manager', rp, pairs)
            goto(pg, '/ie/reviews', "typeof qFilter==='function'")
            got = pg.evaluate("""([m,q])=>{const inp=document.createElement('input'); inp.id='__b16q'; inp.value=q; document.body.appendChild(inp);
                const r=qFilter([{model_name:'N '+m, model_key:'', art:''},{model_name:'別的', model_key:'', art:''}], '__b16q');
                return r.map(x=>x.model_name);}""", [MARK, QRY])
            ck('E5', '/ie/reviews 送審清單搜尋:打 %s 只剩那一筆 → %s' % (QRY, got), got == ['N ' + MARK], got)
            pg.close()
        if want('E6') or want('E7'):
            rp, pairs = red_for('ds03')
            pg = login('editor', rp, pairs)
            goto(pg, '/ds03', "typeof allRecords!=='undefined' && typeof filterRecords==='function' && typeof lookupZh==='function'")
            if want('E6'):
                got = pg.evaluate("""([m,q])=>{allRecords.push({art:'A-'+m, model:'M '+m});
                    let cap=null; const orig=renderRecordList; renderRecordList=function(r){cap=r;};
                    document.getElementById('rec-search').value=q; filterRecords(); renderRecordList=orig;
                    return (cap||[]).some(r=>(r.art||'').indexOf(m)>=0);}""", [MARK, QRY])
                ck('E6', '/ds03 記錄瀏覽搜尋:打 %s 找得到 → %s' % (QRY, got), got is True, got)
            if want('E7'):
                got = pg.evaluate("""([m,q])=>{lookup[m.toLowerCase()]='測試對照'; return lookupZh(q);}""", [MARK, QRY])
                ck('E7', '/ds03 越文對照:打 %s 查得到中文 → %s' % (QRY, got), got == '測試對照', got)
            pg.close()
        if want('E8'):
            rp, pairs = red_for('admin/users')

            def hook(route):
                import json as _j
                r = route.fetch(); d = r.json()
                (d.setdefault('records', [])).insert(0, {'id': -77, 'model_name': 'S ' + MARK, 'art': 'A-' + MARK})
                route.fulfill(response=r, body=_j.dumps(d, ensure_ascii=False), headers={**r.headers, 'content-type': 'application/json'})
            pg = login('admin', rp, pairs, api_hook=hook)
            goto(pg, '/admin/users', "typeof loadQaModels==='function' && typeof openQuickAssign==='function'")
            got = pg.evaluate("""async([m,q])=>{_qaUserId=1; await loadQaModels(q); return document.getElementById('qa-list').innerText.indexOf(m)>=0;}""", [MARK, QRY])
            ck('E8', '/admin/users 指派鞋型搜尋:打 %s 找得到(資料是攔截 /api/ie/list_all 多放一筆)→ %s' % (QRY, got), got is True, got)
            pg.close()
        if want('E9'):
            pg = login('admin')
            got = pg.evaluate("""async(k)=>{const fw=[...k].map(c=>{const n=c.charCodeAt(0); return (n>=33&&n<=126)?String.fromCharCode(n+0xFEE0):c;}).join('');
                const q=(fw.toUpperCase()===fw? fw.toLowerCase(): fw.toUpperCase());
                const r=await fetch('/api/agent/query',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:'查 '+q})});
                const j=await r.json(); return {s:r.status, q:q, read:(j.data_read||[])};}""", rh.key)
            # 觀測 data_read 有沒有點名這個 Model(回答全文會被截;且 model_key 空白的 Model 不論問什麼都會命中,另案)
            hit = bool(got) and got['s'] == 200 and ('Model ' + rh.key) in got['read']
            got = {'s': got['s'], 'q': got['q'], 'hit': ('Model ' + rh.key) in got['read']} if got else got
            ck('E9', '後端 agent 查詢:問題裡打全形的 Model「%s」→ 回答點名 %s(%s)' % (got.get('q') if got else None, rh.key, str(got)[:120]), hit, got)
            pg.close()
        br.close()
    return res, (mech[0] if mech else None)


def static_check():
    out = []
    for f in PAGES:
        s = open(os.path.join(ROOT, f), encoding='utf-8').read()
        out.append((f, s.count(NORM) == 1))
    bad = [f for f, ok in out if not ok]
    leftovers = {}
    pats = {'admin_users.html': r"txt\.includes\(q\.toLowerCase\(\)\)", 'ds03_ob_interface.html': r"rec-search'\)\.value\.toLowerCase|const v = viet\.toLowerCase",
            'ie_cutting.html': r"search'\)\.value\.toLowerCase", 'ie_interface.html': r"search'\)\.value\.toLowerCase|mm-search'\)\.value\|\|''\)\.trim\(\)\.toLowerCase",
            'ie_matrix.html': r"row\.art\.toLowerCase|filter-art'\)\.value\.toLowerCase", 'review_queue.html': r"qWord\(id\)\.toLowerCase"}
    for f, pat in pats.items():
        s = open(os.path.join(ROOT, f), encoding='utf-8').read()
        if re.search(pat, s):
            leftovers[f] = pat
    return bad, leftovers


def main():
    VERDICTS, verdict = [], {}
    bad, left = static_check()
    print('【靜態】')
    ok0 = not bad and not left
    print(('  ✓ ' if ok0 else '  ✗ ') + 'S0 七頁 atlasNorm 逐字相同各一份;搜尋處沒有殘留單用 toLowerCase 的比對' + ('' if ok0 else '   ← %s %s' % (bad, left)))
    verdict['靜態'] = ok0
    print('=' * 60); print('【正向】')
    try:
        pos, _ = run('正向')
    except Exception as ex:
        print('  ✗ 中斷:%s: %s' % (ex.__class__.__name__, str(ex)[:300])); pos = [('中斷', False, str(ex))]
    verdict['正向'] = all(r[1] for r in pos) and len(pos) == 9
    base = RF.observations(pos)
    for name, (target, page, sub) in RED.items():
        print('=' * 60); print('【%s】' % name)
        try:
            if page is None:
                red, mech = run(name, only=target, extra=sub)
            else:
                red, mech = run(name, only=target, subs=(page, sub))
        except Exception as ex:
            print('  ✗ 中斷:%s: %s' % (ex.__class__.__name__, str(ex)[:300])); red, mech = [('中斷', False, str(ex))], (LAST_MECH[0] if LAST_MECH else None)
        v = RF.judge(name, target, base, red, mech)
        VERDICTS.append(v); print('  ' + v.line())
        verdict[name] = v.counted
    print('=' * 60)
    for k, v in verdict.items():
        print(('[OK] ' if v else '[X]  ') + k)
    print('紅向框架:' + RF.summary(VERDICTS))
    sys.exit(0 if all(verdict.values()) else 1)


if __name__ == '__main__':
    main()
