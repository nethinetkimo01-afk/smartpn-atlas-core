# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 12 批量測工具(第 111~120 條;這幾條在「查 · 已實作退回」沒有現成量表,照各條驗收方式欄逐字量)。

由 tools\\redrun_b12.py 經 tools\\redrun_pfunc2.py 另起行程呼叫(落檔夾 BOX、狀態檔 STATE、程式樹 ROOT 由呼叫端換成這一趟的複本)。
段:
  docs  不開站:ROOT 的產品碼(flask_backend\\*.py 不含 test_* + 根目錄 *.html / *.js)、SPECP(10_SPEC 或它的複本)、GOLDP(13_GOLDEN_DATASET)、
        5140 `station.db` 線上複本(sqlite backup,唯讀開)→ 112 ⑥(期望值那一半)、113 ①②③、115 ①②③、116 ①~④、117 ②③(程式碼那一半)
  api   沙盒站(seed 庫,樹 = state root):111 ③、112 ①②③④(存檔重整那一半)⑥(系統那一半)、114 ③、117 ①
  ui    (類 4)沙盒站真瀏覽器:111 ①②④、112 ④(填得進去那一半)⑤、114 ①②、117 ②(0 列分區照常顯示那一半)、118 ①~⑤、119 ①~③、120 ①~③
不截圖;落檔只記數字、布林、我自己建的名字與值(Model 只記 id)。沙盒帳號密碼每趟隨機、不落檔。
UIMUT(破壞用):json 檔路徑(內容 = {"sql": [...]} 開站後下在沙盒庫上的 SQL;只在沙盒複本上)。
"""
import io
import json
import os
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acc_032_recheck_b13_probe as P13    # noqa: E402

P13.USERS.setdefault('viewer', ('b12_view', 'B12檢視', 'read_only'))   # 118 ② 要 viewer 那一份實得(沙盒庫裡建,密碼每趟隨機)
ROOT = os.path.dirname(HERE)
BOX = P13.BOX
DC = P13.DC
LIVE = P13.LIVE
SPECP = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
GOLDP = os.path.join(DC, '1_規格', 'M1_IE', '13_GOLDEN_DATASET.md')
UIMUT = ''
q, one, save, Client, Srv = P13.q, P13.one, P13.save, P13.Client, P13.Srv
SEGS4 = ('cutting', 'stitching', 'assembly', 'stf')
SC6 = ('ATOM', 'EMMA', 'Laser', 'YINGHUI', '移印', '轉印')          # 結構 C 六區(10_SPEC 第二部開頭那張表)
OD = '其它直工'


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace', newline='').read()


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def live_copy(name):
    p = os.path.join(BOX, name)
    if os.path.exists(p):
        os.remove(p)
    s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(p)
    s0.backup(d0)
    d0.close()
    s0.close()
    return p


# ══ docs ═════════════════════════════════════════════════════════════════════
def prod_files():
    """產品碼 = flask_backend 底下 .py(不含 test_*、不含 __pycache__)+ 根目錄 .html / .js。"""
    out = []
    fb = os.path.join(ROOT, 'flask_backend')
    for dp, dn, fn in os.walk(fb):
        dn[:] = [d for d in dn if d != '__pycache__' and not d.startswith('test')]
        for f in fn:
            if f.endswith('.py') and not f.startswith('test_'):
                out.append(os.path.join(dp, f))
    for f in os.listdir(ROOT):
        if f.endswith('.html') or f.endswith('.js'):
            out.append(os.path.join(ROOT, f))
    return sorted(out)


def is_comment(path, ln):
    s = ln.strip()
    if path.endswith('.py'):
        return s.startswith('#')
    return s.startswith('//') or s.startswith('/*') or s.startswith('*') or s.startswith('<!--')


def grep_prod(pat):
    """產品碼逐行 grep → [(相對路徑, 行號, 是不是註解行, 行首 100 字)]。"""
    rx = re.compile(pat)
    hits = []
    for p in prod_files():
        for i, ln in enumerate(rd(p).split('\n'), 1):
            if rx.search(ln):
                hits.append([os.path.relpath(p, ROOT), i, is_comment(p, ln), ln.strip()[:100]])
    return hits


def literal_lists(names, min_n=3):
    """產品碼裡【一個字面清單】(Python / JS 的 [..] ( .. ) { .. } 一段,不跨 40 行)同時寫了 ≥ min_n 個 names 的處。"""
    out = []
    nm = [n for n in names if n]
    for p in prod_files():
        lines = rd(p).split('\n')
        for i, ln in enumerate(lines):
            if is_comment(p, ln):
                continue
            m = re.search(r'[\[\(\{]', ln)
            if not m:
                continue
            seg = '\n'.join(x for x in lines[i:i + 40] if not is_comment(p, x))
            # 只看這一個括號到它配對的右括號
            depth, end = 0, None
            for k, ch in enumerate(seg[seg.find(m.group(0)):]):
                if ch in '[({':
                    depth += 1
                elif ch in '])}':
                    depth -= 1
                    if depth == 0:
                        end = k
                        break
            if end is None:
                continue
            body = seg[seg.find(m.group(0)):seg.find(m.group(0)) + end + 1]
            got = sorted({n for n in nm if ("'%s'" % n) in body or ('"%s"' % n) in body})
            if len(got) >= min_n:
                out.append([os.path.relpath(p, ROOT), i + 1, len(got), got[:8]])
    # 同一個清單會被它前面幾行的括號再數一次 ⇒ 同檔 40 行內同一組名字只留最後一處(最內層)
    ded = []
    for h in out:
        if ded and ded[-1][0] == h[0] and h[1] - ded[-1][1] < 40 and set(h[3]) <= set(ded[-1][3]):
            ded[-1] = h
        else:
            ded.append(h)
    return ded


def md_table_after(text, head_re):
    """head_re 那一行之後的第一張 markdown 表 → 資料列(每列 = 儲存格清單)。"""
    lines = text.split('\n')
    st = next((i for i, l in enumerate(lines) if re.search(head_re, l)), None)
    if st is None:
        return None, []
    i = st + 1
    while i < len(lines) and not lines[i].startswith('|'):
        i += 1
    rows = []
    while i < len(lines) and lines[i].startswith('|'):
        cells = [c.strip() for c in lines[i].strip().strip('|').split('|')]
        rows.append(cells)
        i += 1
    data = [r for r in rows[2:]] if len(rows) >= 2 and re.match(r'^:?-+', rows[1][0] or '') else rows[1:]
    return st + 1, data


def func_body(src, name):
    """Python 原始碼裡【最後一支】def name 的 body(到下一個頂層 def / class 為止)。"""
    ms = list(re.finditer(r'(?m)^def %s\(' % re.escape(name), src))
    if not ms:
        return None
    a = ms[-1].start()
    m2 = re.search(r'(?m)^(def |class |[A-Za-z_]\w* *=)', src[a + 4:])
    return src[a:(a + 4 + m2.start()) if m2 else len(src)]


def seg_docs():
    P13.seg_banner(1, 1, 'docs')
    out = {'5140 開場': P13.live_sha(), '檔': {'ROOT': ROOT, 'SPECP': SPECP, 'GOLDP': GOLDP}, '產品碼檔數': len(prod_files())}
    sp = rd(SPECP)
    # ── 112 ⑥ 黃金數據 S4(13_GOLDEN_DATASET 1-2-1 那張表:欄 = 欄序 | 欄 | 式 | 舊 | 新 | 系統)──
    g = rd(GOLDP)
    ln, rows = md_table_after(g, r'^## 1-2-1 ')
    S4 = {}
    for r in rows:
        if len(r) >= 5:
            k = re.sub(r'[★*`\s]', '', r[1])
            S4[k] = [fnum(re.sub(r'[★*`\s]', '', r[3])), fnum(re.sub(r'[★*`\s]', '', r[4]))]
    out['112 ⑥ 黃金數據 1-2-1 表(欄名: [舊鏈期望, 重算期望])'] = S4
    out['112 ⑥ 1-2-1 表起行'] = ln
    m = re.search(r'雙每次\s*20\s*手工\s*25\s*換夾板\s*8\s*機器\s*38\s*寬放\s*10', g)
    out['112 ⑥ S4 輸入那一句在不在(雙每次20 手工25 換夾板8 機器38 寬放10)'] = bool(m)
    # ── 113 §2-5 ──
    sec = re.search(r'(?m)^## 2-5 [^\n]*\n(.*?)(?=^## |\Z)', sp, re.S)
    out['113 ① 節號 2-5 標題行'] = [l for l in sp.split('\n') if re.match(r'^## 2-5\b', l)]
    out['113 ① 2-5 節內有作廢註記'] = bool(sec and '作廢' in sec.group(1))
    out['113 ① 2-5 節內非空行數'] = len([l for l in (sec.group(1).split('\n') if sec else []) if l.strip()])
    h = grep_prod('同材共裁')
    out['113 ② 產品碼 grep「同材共裁」命中(檔, 行, 註解行?, 行)'] = h
    out['113 ② 命中處數'] = len(h)
    out['113 ② 其中不是註解行的處數'] = len([x for x in h if not x[2]])
    ln, rows = md_table_after(sp, r'^# 第二部')
    out['113 ③ 第二部開頭那張表 起行'] = ln
    out['113 ③ 第二部開頭那張表 各列第一格'] = [r[0] for r in rows]
    out['113 ③ 列數'] = len(rows)
    out['113 ③ 第一格是結構字母(A~Z 開頭)的列數'] = len([r for r in rows if re.match(r'^\**\s*[A-Z]\b', r[0])])
    # ── 115 §3-3-a ──
    p = live_copy('b12_docs_live.db')
    c = sqlite3.connect(p)
    Q = lambda s, *a: [tuple(r) for r in c.execute(s, a).fetchall()]   # noqa: E731
    out['115 ③ 5140 線上複本:勾選移出列數'] = Q('SELECT COUNT(*) FROM allocation_item WHERE is_checked=1')[0][0]
    out['115 ③ 5140 線上複本:有任一段 Model MP 的 Model 數'] = Q('SELECT COUNT(*) FROM model WHERE cutting_mp IS NOT NULL OR stitching_mp IS NOT NULL OR assembly_mp IS NOT NULL')[0][0]
    out['115 ③ 5140 線上複本:同時有勾選移出與 Model MP 的 ART 數'] = Q(
        'SELECT COUNT(DISTINCT ai.art) FROM allocation_item ai JOIN ob_articles oa ON oa.art=ai.art JOIN model m ON m.id=oa.model_id '
        'WHERE ai.is_checked=1 AND (m.cutting_mp IS NOT NULL OR m.stitching_mp IS NOT NULL OR m.assembly_mp IS NOT NULL)')[0][0]
    c.close()
    os.remove(p)
    dbsrc = rd(os.path.join(ROOT, 'flask_backend', 'database.py'))
    al = []
    for mm in re.finditer(r'(?m)^def (\w+)\(', dbsrc):
        b = func_body(dbsrc, mm.group(1)) or ''
        if b.startswith('def %s(' % mm.group(1)) and 'allocation_item' in b and 'is_checked' in b and 'actual_operators' in b:
            al.append(mm.group(1))
    out['115 ② 移出那一邊取【實際人數】的函式(body 同時有 allocation_item / is_checked / actual_operators)'] = sorted(set(al))
    # ── 116 §3-3-b ──
    out['116 機台數量(machine_count / 機台數量)產品碼命中'] = [x for x in grep_prod(r'machine_count|機台數量')][:20]
    out['116 機台數量 不是註解行的處數'] = len([x for x in grep_prod(r'machine_count|機台數量') if not x[2]])
    out['116 月參有哪些欄(get_month_params body 裡的鍵)'] = sorted(set(re.findall(r"'(\w+)'", func_body(dbsrc, 'get_month_params') or '')))[:40]
    out['116 滿載率 / load_rate 產品碼命中'] = grep_prod(r'滿載率|load_rate')[:20]
    # ── 117 §第四部 ②③(程式碼那一半)──
    try:
        sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
        import ie_excel_source as XS
        XS.excel_cols('cutting', '裁斷機')
        zones = sorted({z for (_s, z) in XS.EXCEL_ZONE_COLS})
    except Exception as e:       # noqa: BLE001
        zones = []
        out['117 ② Excel 分區清單讀不到'] = str(e)[:200]
    out['117 ② 分區名(Excel 分區清單)'] = zones
    out['117 ② 產品碼裡寫死 ≥ 3 個分區名的字面清單(檔, 行, 幾個, 前 8)'] = literal_lists(zones, 3) if zones else None
    posts = ['post_marking', 'post_skiving', 'post_attach', 'post_edge', 'post_heat', 'post_polish',
             '印线/画线', '削皮', '贴补强', '涂边/烘毛边', '热压', '磨皮']
    out['117 ③ 產品碼裡寫死 ≥ 3 個 post 工序的字面清單(檔, 行, 幾個, 前 8)'] = literal_lists(posts, 3)
    out['5140 收尾'] = P13.live_sha()
    save('b12_docs.json', out)
    return 0


# ══ api ══════════════════════════════════════════════════════════════════════
def sheet(cl, mid, e, seg, sid=None):
    st, j = cl.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s%s' % (mid, e, seg, ('&stage_id=%d' % sid) if sid else ''))
    return j, {z['zone']: z for z in j.get('zones') or []}


def row_of(zz, zone, seq):
    return next((r for r in (zz.get(zone) or {}).get('rows') or [] if r.get('seq') == seq), None)


def put_row(cl, mid, sid, seg, zone, seq, cur, **vals):
    body = dict({'eolr': 120, 'segment': seg, 'zone': zone, 'seq': seq, 'stage_id': sid}, **vals)
    if cur and cur.get('row_version') is not None:
        body['base_row_version'] = cur.get('row_version')
    st, js = cl.call('PUT', '/api/model/%d/ie_row' % mid, body)
    return [st, js.get('ok'), (js.get('error') or '')[:160]]


RK = ('bobbin_change_time', 'manual_time', 'clamp_change_time', 'machine_time', 'allowance_pct', 'normal_time_calc', 'standard_time_calc')


def seg_api():
    P13.seg_banner(1, 1, 'api')
    stt = P13.state()
    out = {'5140 開場': P13.live_sha()}
    srv = Srv(stt['root'], 6121, 'b12api', src=stt['seed_db'])
    try:
        db = srv.db
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        (mid, sid), (mid2, sid2) = stt['std'], stt['nm']
        out['分派'] = [mgr.call('POST', '/api/model/%d/assign' % m, {'user_id': ed})[0] for m in (mid, mid2)]
        ce = Client(srv, 'editor')
        out['樣本'] = {'std': [mid, sid], 'nm': [mid2, sid2]}
        # ── 111 ③ ATOM 第 1 列 ──
        j, zz = sheet(ce, mid, 120, 'cutting', sid)
        r = row_of(zz, 'ATOM', 1) or {}
        out['111 ③ ATOM 第 1 列'] = {k: r.get(k) for k in ('machine_cut_time', 'layers_per_cut', 'qty_per_pair', 'allowance_pct', 'normal_time_calc', 'standard_time_calc')}
        # ── 112 電腦針車 ──
        j, zz = sheet(ce, mid, 120, 'stitching', sid)
        r1, r2 = row_of(zz, '電腦針車', 1) or {}, row_of(zz, '電腦針車', 2) or {}
        E = {'第 1 列(手工 < 換線芯+換夾板+機器)': {k: r1.get(k) for k in RK}}
        E['改第 2 列 手工 100'] = put_row(ce, mid, sid, 'stitching', '電腦針車', 2, r2, manual_time=100)
        j, zz = sheet(ce, mid, 120, 'stitching', sid)
        r2 = row_of(zz, '電腦針車', 2) or {}
        E['第 2 列(手工 > 換線芯+換夾板+機器)'] = {k: r2.get(k) for k in RK}
        E['改第 2 列 S4 輸入(換線芯 1.6 手工 25 換夾板 8 機器 38 寬放 10)'] = put_row(ce, mid, sid, 'stitching', '電腦針車', 2, r2, bobbin_change_time=1.6, manual_time=25,
                                                                         clamp_change_time=8, machine_time=38, allowance_pct=10)
        j, zz = sheet(ce, mid, 120, 'stitching', sid)
        r2 = row_of(zz, '電腦針車', 2) or {}
        E['第 2 列 S4'] = {k: r2.get(k) for k in RK}
        E['④ 第 1 列換線芯填 5.5'] = put_row(ce, mid, sid, 'stitching', '電腦針車', 1, r1, bobbin_change_time=5.5)
        ce2 = Client(srv, 'editor')                        # 重整 = 另開一個 session 重新 GET
        j, zz = sheet(ce2, mid, 120, 'stitching', sid)
        E['④ 重整後第 1 列換線芯'] = (row_of(zz, '電腦針車', 1) or {}).get('bobbin_change_time')
        E['④ 庫裡第 1 列換線芯'] = one(db, "SELECT bobbin_change_time FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='stitching' AND zone='電腦針車' AND seq=1", mid, sid)
        out['112 電腦針車'] = E
        # ── 114 ③ 其它直工 實際人數 ──
        j0, zz = sheet(ce, mid, 120, 'stitching', sid)
        z0 = zz.get(OD) or {}
        o1 = row_of(zz, OD, 1) or {}
        ac0 = fnum(o1.get('actual_operators'))
        new = (ac0 or 0) + 2.5
        R3 = {'前': {'第 1 列(流程, 實際人數)': [o1.get('process_name'), ac0], 'zone_actual': z0.get('zone_actual'), 'zone_ie_sec': z0.get('zone_ie_sec'),
                    'seg_actual': j0.get('seg_actual'), 'seg_ie_sec': j0.get('seg_ie_sec')}}
        R3['改第 1 列實際人數'] = [new, put_row(ce, mid, sid, 'stitching', OD, 1, o1, actual_operators=new)]
        j1, zz = sheet(ce, mid, 120, 'stitching', sid)
        z1 = zz.get(OD) or {}
        R3['後'] = {'第 1 列實際人數': fnum((row_of(zz, OD, 1) or {}).get('actual_operators')), 'zone_actual': z1.get('zone_actual'),
                   'zone_ie_sec': z1.get('zone_ie_sec'), 'seg_actual': j1.get('seg_actual'), 'seg_ie_sec': j1.get('seg_ie_sec')}
        out['114 ③ 其它直工(針車段)'] = R3
        # ── 117 ① 機器名稱 ──
        st, mt = ce.call('GET', '/api/machine_types?grouped=1')      # 編輯頁兩個下拉讀的那一支(app.py machine_types_api)
        by = mt.get('by_segment') or {}
        out['117 ① GET /api/machine_types?grouped=1'] = st
        st2, ma = ce.call('GET', '/api/machine_types?ie_segment=assembly')
        opa = ma.get('options') or []
        out['117 ① GET /api/machine_types?ie_segment=assembly'] = [st2, len(opa)]
        out['117 ① 成型段下拉「打磨机」(id, 越文)'] = [[o.get('id'), o.get('name_vi')] for o in opa if o.get('name_zh') == '打磨机']
        out['117 ① 各段筆數'] = {k: len(v) for k, v in by.items()}
        out['117 ① 各段中文名重複的(段, 中文名, 筆數, 越文)'] = [[s, n, len(v), [x.get('name_vi') for x in v]] for s, lst in by.items()
                                                    for n, v in {o.get('name_zh'): [x for x in lst if x.get('name_zh') == o.get('name_zh')] for o in lst}.items() if len(v) > 1]
        out['117 ① 庫裡 machine_type 列數'] = one(db, 'SELECT COUNT(*) FROM machine_type')
        out['117 ① 庫裡 (段, 中文名) 重複'] = [list(x.values()) for x in q(db, 'SELECT segment, name_zh, COUNT(*) n, GROUP_CONCAT(seq) seqs FROM machine_type GROUP BY segment, name_zh HAVING COUNT(*)>1')]
    finally:
        srv.stop()
    out['5140 收尾'] = P13.live_sha()
    save('b12_api.json', out)
    return 0


# ══ ui(類 4)═══════════════════════════════════════════════════════════════════
JS_EDIT = r"""()=>{ const vis=e=>{const r=e.getBoundingClientRect(); const s=getComputedStyle(e); return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none';};
  const en=e=>{const t=(e.type||'').toLowerCase(); if(t==='hidden') return false; if(e.disabled||e.readOnly) return false; return vis(e);};
  const out=[]; document.querySelectorAll('#grid table.zt').forEach(t=>{
    const nm=t.getAttribute('data-zone')||((t.querySelector('[data-zone-name]')||{}).textContent||'').trim();
    const h2=[...t.querySelectorAll('thead tr.hdr2 th')];
    const ths=h2.map(th=>(th.innerText||'').replace(/\s+/g,' ').trim());
    const h1=t.querySelectorAll('thead tr.hdr1').length>0;
    const h1s=[...t.querySelectorAll('thead tr.hdr1 > *')].reduce((a,c)=>a+parseInt(c.getAttribute('colspan')||'1',10),0);
    const rows=[...t.querySelectorAll('tbody tr[data-seq]:not([data-newrow])')];
    const st=[...t.querySelectorAll('tbody tr[data-seq]:not([data-newrow]) input.st-out')];
    const bob=[...t.querySelectorAll('tbody tr[data-seq]:not([data-newrow]) input.s-bobbin_change_time')];
    const txt=rows.map(tr=>[...tr.querySelectorAll('input,select')].map(i=>i.value).concat([(tr.innerText||'').replace(/\s+/g,' ').trim()]).join(' | ').slice(0,200));
    out.push({zone:nm, ths:ths, n_th:ths.length, hdr2_cols:h2.map(th=>th.getAttribute('data-col')||th.getAttribute('data-pc')||th.getAttribute('data-pv')||''),
      has_hdr1:h1, hdr1_colspan:h1?h1s:null, hdr2_th:h2.length,
      post_th:t.querySelectorAll('thead th[data-pc], thead th[data-pv]').length, post_groups:t.querySelectorAll('thead th[data-ph1]').length,
      badges:t.querySelectorAll('.pbadge, [class*="badge"]').length,
      rows:rows.length, row_text:txt,
      st_n:st.length, st_en:st.filter(en).length, st_gray:st.filter(i=>(i.disabled||i.readOnly)&&((i.closest('td')||{}).classList||{contains:()=>false}).contains('mp-cell')).length,
      bob_n:bob.length, bob_en:bob.filter(en).length, bob_gray:bob.filter(i=>((i.closest('td')||{}).classList||{contains:()=>false}).contains('mp-cell')).length});
  });
  return {tables:out, badges_page:document.querySelectorAll('#grid .pbadge, #grid [class*="badge"]').length}; }"""

JS_HSCROLL = r"""async ()=>{
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const ws=[...document.querySelectorAll('#grid .ztwrap')].filter(w=>w.querySelector('thead th[data-pc]') && w.querySelector('tbody tr[data-seq]'));
  const res={wraps_with_post:ws.length};
  if(!ws.length) return res;
  const ov=ws.map(w=>w.scrollWidth-w.clientWidth); const wi=ov.indexOf(Math.max(...ov)); const w=ws[wi];
  res.zone=(w.querySelector('table.zt')||{getAttribute:()=>''}).getAttribute('data-zone'); res.over=ov[wi];
  const tr=w.querySelector('tbody tr[data-seq]');
  const c1=tr.querySelector('td.frz-1'), c2=tr.querySelector('td.frz-2');
  const pc=tr.querySelector('td[data-pc], td[data-pv]') || [...tr.children].slice(-3)[0];
  const pts=[];
  for(const s of STEPS){ w.scrollLeft=s; w.dispatchEvent(new Event('scroll')); await sleep(150);
    pts.push({sl:w.scrollLeft, 序號left:c1?c1.getBoundingClientRect().left:null, 名稱left:c2?c2.getBoundingClientRect().left:null, post_left:pc?pc.getBoundingClientRect().left:null}); }
  w.scrollLeft=0; res.pts=pts; return res; }"""
STEPS = '[0,100,300,600,100000]'

JS_LIST = r"""()=>{ const vis=e=>{const r=e.getBoundingClientRect(); const s=getComputedStyle(e); return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none';};
  const hdr=[...document.querySelectorAll('#grid thead tr.hdr th')].filter(vis);
  const H=hdr.map(th=>({col:th.getAttribute('data-col')||th.getAttribute('data-gcol')||'', t:(th.innerText||'').replace(/\s+/g,' ').trim()}));
  const ctl=[...document.querySelectorAll('button, input[type=search], input[type=text], input:not([type])')].filter(e=>vis(e) && !e.closest('#grid') && !e.closest('.fpop') && !e.closest('#gtabs') && !e.closest('[role=dialog]'));
  const C=ctl.map(e=>({id:e.id||'', tag:e.tagName, t:((e.innerText||e.placeholder||'').replace(/\s+/g,' ').trim()).slice(0,30)}));
  const rows=[...document.querySelectorAll('#grid tbody tr.mrow')];
  const per={}; rows.forEach(tr=>{const m=tr.getAttribute('data-model'); per[m]=(per[m]||0)+1;});
  const mp=[]; let bad0=0, badfmt=0, cells=0, nonnull=0;
  rows.forEach(tr=>{ const m=tr.getAttribute('data-model'), e=tr.getAttribute('data-eolr');
    const rec=(typeof SUM!=='undefined'?SUM:[]).find(r=>String(r.model_id)===m && String(r.eolr==null?'':r.eolr)===e) || null;
    ['cutting','stitching','assembly'].forEach(k=>{ const td=tr.querySelector('td[data-g="hc.'+k+'"]'); if(!td) return; cells++;
      const tx=(td.innerText||'').trim(); const v=rec?((rec.hc||{})[k]):undefined;
      if(!(v===null||v===undefined||v==='')) nonnull++;
      if((v===null||v===undefined||v==='') && tx!=='—') bad0++;
      if(!(tx==='—' || /^-?\d+\.\d$/.test(tx))) badfmt++;
      if(mp.length<12) mp.push([m,e,k,tx,v===undefined?'(無此列)':v]); }); });
  return {hdr:H, n_hdr:H.length, ctl:C, export_vis:ctl.filter(e=>e.id==='btn-export').length, newshoe_vis:ctl.filter(e=>e.id==='btn-new-shoe').length,
          rows_per_model:per, mp_cells:cells, mp_nonnull:nonnull, mp_null_not_dash:bad0, mp_bad_format:badfmt, mp_sample:mp, sum_len:(typeof SUM!=='undefined'?SUM.length:null)}; }"""

JS_DETAIL = r"""async ()=>{ const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  // 看得見 = display 不是 none 且 getBoundingClientRect() 有寬高(5-5 驗收 ② 逐字:用 display + getBoundingClientRect 判,不用 offsetParent)
  const vis=e=>{const r=e.getBoundingClientRect(); const s=getComputedStyle(e); return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden';};
  const cs=document.getElementById('chkSecondary'), cf=document.getElementById('chkFoldEmpty');
  const TH=/理論人數|理论人数/, TG=/生產目標|生产目标/;
  const hd=()=>[...document.querySelectorAll('th')].filter(e=>(e.children.length===0||e.querySelectorAll('*').length<=2));
  const thv=()=>hd().filter(e=>TH.test(e.innerText||e.textContent||'')).filter(vis).length;
  const tha=()=>hd().filter(e=>TH.test(e.textContent||'')).length;
  const tgv=()=>hd().filter(e=>TG.test(e.innerText||e.textContent||'')).filter(vis).length;
  const tgv_op=()=>hd().filter(e=>TG.test(e.textContent||'')).filter(e=>e.offsetParent!==null).length;
  const thv_op=()=>hd().filter(e=>TH.test(e.textContent||'')).filter(e=>e.offsetParent!==null).length;
  const cards=()=>[...document.querySelectorAll('.zone-card')].map(c=>({zone:((c.querySelector('.zone-title, .zone-name, h3, h4')||{}).textContent||'').trim().slice(0,20),
      empty:c.classList.contains('zone-empty'), folded:c.classList.contains('zone-folded'),
      body_vis:[...c.querySelectorAll('.zone-body')].some(vis), btn:((c.querySelector('.fold-toggle')||{}).textContent||'').trim(), h:Math.round(c.getBoundingClientRect().height),
      data_rows:c.querySelectorAll('tbody tr').length}));
  const r={has_secondary:!!cs, has_foldempty:!!cf, secondary_default:cs?cs.checked:null, foldempty_default:cf?cf.checked:null, cards_0:cards()};
  // ② 先把空區展開(空區折疊與次要欄是兩件事;折起來的區塊裡的表頭本來就看不見)
  if(cf && cf.checked){ cf.click(); await sleep(300); }
  r.theory_all=tha(); r.theory_vis_0=thv(); r.target_vis_0=tgv(); r.theory_offsetparent_0=thv_op();
  if(cs){ cs.click(); await sleep(300); r.secondary_after=cs.checked; r.theory_vis_1=thv(); r.target_vis_1=tgv(); r.theory_offsetparent_1=thv_op(); r.target_offsetparent_1=tgv_op(); cs.click(); await sleep(200); }
  // ③ 自動收合空區塊:先不勾(兩區都展開)→ 按一下勾起來
  if(cf){ if(cf.checked){ cf.click(); await sleep(300); } r.cards_off=cards(); cf.click(); await sleep(300); r.foldempty_after=cf.checked; r.cards_on=cards(); }
  return r; }"""


def ui_mut(db):
    """UIMUT 檔裡的 SQL 下在沙盒庫上(只在沙盒複本)。"""
    if not UIMUT:
        return []
    sq = json.load(io.open(UIMUT, encoding='utf-8')).get('sql') or []
    c = sqlite3.connect(db)
    res = []
    for s in sq:
        try:
            res.append([s[:160], 'ok', c.execute(s).rowcount])
        except Exception as e:      # noqa: BLE001
            res.append([s[:160], 'err', str(e)[:160]])
    c.commit()
    c.close()
    return res


def seg_ui():
    P13.seg_banner(1, 1, 'ui')
    stt = P13.state()
    out = {'5140 開場': P13.live_sha()}
    srv = Srv(stt['root'], 6122, 'b12ui', src=stt['seed_db'])
    try:
        db = srv.db
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        (mid, sid), (mid2, sid2) = stt['std'], stt['nm']
        out['分派'] = [mgr.call('POST', '/api/model/%d/assign' % m, {'user_id': ed})[0] for m in (mid, mid2)]
        out['117 ② nm 刪掉轉印兩列(造一個 0 列分區)'] = one(db, "SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='cutting' AND zone='轉印'", mid2, sid2)
        c = sqlite3.connect(db)
        c.execute("DELETE FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='cutting' AND zone='轉印'", (mid2, sid2))
        c.commit()
        c.close()
        hdr = one(db, 'SELECT header_id FROM ob_articles WHERE model_id=? ORDER BY header_id LIMIT 1', mid) or one(db, 'SELECT MIN(header_id) FROM ob_articles')
        art = one(db, 'SELECT art FROM ob_articles WHERE header_id=?', hdr)
        # ── 樣本(只在沙盒庫):119 ② 要 Excel 裁斷機那六組 post 才量得到「18 欄」;120 ③ 要【有資料那一區】當對照組 ──
        c = sqlite3.connect(db)
        n_po = c.execute("SELECT COUNT(*) FROM model_post_op WHERE model_id=? AND segment='cutting' AND zone='裁斷機'", (mid,)).fetchone()[0]
        have = {r[0] for r in c.execute("SELECT legacy_key FROM model_post_op WHERE model_id=? AND segment='cutting' AND zone='裁斷機'", (mid,))}
        add = [(k, n) for k, n in (('post_marking', '印线/画线'), ('post_skiving', '削皮'), ('post_attach', '贴补强'), ('post_edge', '涂边/烘毛边'),
                                    ('post_heat', '热压'), ('post_polish', '磨皮')) if k not in have]
        for i, (k, n) in enumerate(add):
            c.execute("INSERT INTO model_post_op (model_id, segment, zone, seq, name_zh, legacy_key, active) VALUES (?,?,?,?,?,?,1)", (mid, 'cutting', '裁斷機', n_po + i + 1, n, k))
        for s_ in (1, 2):
            c.execute("INSERT INTO ie_process (header_id, art, segment, zone, stage, seq, process_name, layers_per_cut, qty_per_pair, cut_per_hour, allowance_pct, "
                      "standard_time, actual_operators, interlock_cut) VALUES (?,?,?,?,1,?,?,1,2,100,10,79.2,1,1)", (hdr, art, 'cutting', '裁斷機', s_, 'B12樣本%d' % s_))
        c.commit()
        c.close()
        out['樣本:std 裁斷機 post 組 補前 → 補後'] = [n_po, n_po + len(add), [k for k, _ in add]]
        out['樣本:明細頁 ie_process 裁斷機 插 2 列(header)'] = [hdr, one(db, "SELECT COUNT(*) FROM ie_process WHERE header_id=? AND segment='cutting'", hdr)]
        # 118 ④ 要有值的 MP 格(列表頁只認已核准鎖定版):nm 走一趟 送審(editor)→ 核准(manager)
        ce = Client(srv, 'editor')
        st_s, j_s = ce.call('POST', '/api/model/%d/review/submit' % mid2, {'stage_id': sid2, 'eolr': 120})
        rid = j_s.get('review_id')
        st_a, j_a = mgr.call('POST', '/api/ie/review/%s/approve' % rid, {}) if rid else (None, {})
        out['樣本:nm 送審 → 核准(118 ④ 要有值的 MP 格)'] = [[st_s, j_s.get('ok'), (j_s.get('error') or '')[:160], rid],
                                                     [st_a, j_a.get('ok'), (j_a.get('error') or '')[:160]]]
        out['破壞 SQL'] = ui_mut(db)
        out['樣本'] = {'std': [mid, sid], 'nm': [mid2, sid2], 'detail header': hdr}
        V = {}
        c = sqlite3.connect(db)
        for sql_ in ('SELECT p.model_id, a.eolr FROM model_ie_row_actual a JOIN model_ie_process p ON p.id = a.row_id',
                     'SELECT p.model_id, a.eolr FROM model_ie_post_actual a JOIN model_ie_process p ON p.id = a.row_id',
                     'SELECT g.model_id, h.eolr FROM model_ie_group_headcount h JOIN model_ie_process_group g ON g.id = h.group_id',
                     'SELECT model_id, eolr FROM model_ie_stage_approved', 'SELECT model_id, eolr FROM model_ie_stage_snapshot',
                     'SELECT model_id, eolr FROM model_mp', 'SELECT model_id, eolr FROM model_ie_process WHERE eolr <> 0'):
            try:
                for a_, b_ in c.execute(sql_):
                    if a_ is not None and b_ is not None and int(b_) in (60, 120):
                        V.setdefault(str(a_), set()).add(int(b_))
            except sqlite3.Error:
                pass
        c.close()
        out['118 ⑤ 庫裡每顆 Model 已存在的 EOLR 版本(操作員存出來的那幾份;只認 60 / 120)'] = {k: sorted(v) for k, v in V.items()}
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'editor')
            E = {}
            for seg in SEGS4:
                pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=120&segment=%s&stage_id=%d' % (mid, seg, sid))
                pg.wait_for_load_state('networkidle')
                pg.wait_for_timeout(1500)
                E[seg] = pg.evaluate(JS_EDIT)
            out['編輯頁各段(std)'] = E
            for vw in (1600, 1000):
                pg.set_viewport_size({'width': vw, 'height': 1000})
                pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=120&segment=cutting&stage_id=%d' % (mid, sid))
                pg.wait_for_load_state('networkidle')
                pg.wait_for_timeout(1500)
                out['119 ③ 橫向捲動(裁斷段,視窗寬 %d)' % vw] = pg.evaluate(JS_HSCROLL.replace('STEPS', STEPS))
            pg.set_viewport_size({'width': 1600, 'height': 1000})
            pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=120&segment=cutting&stage_id=%d' % (mid2, sid2))
            pg.wait_for_load_state('networkidle')
            pg.wait_for_timeout(1500)
            ev = pg.evaluate(JS_EDIT)
            out['117 ② nm 裁斷段畫面上的分區(分區, 列數)'] = [[t['zone'], t['rows']] for t in ev['tables']]
            out['120 明細頁(editor)'] = None
            try:
                pg.goto(srv.base + '/ie/%d/detail' % (hdr or 0))
                pg.wait_for_load_state('networkidle')
                pg.wait_for_timeout(2500)
                out['120 明細頁(editor)'] = pg.evaluate(JS_DETAIL)
            except Exception as ex:      # noqa: BLE001
                out['120 明細頁(editor)'] = {'錯': str(ex)[:300]}
            ctx.close()
            L = {}
            for role in ('editor', 'viewer', 'admin', 'manager'):
                ctx, pg = P13.login_pg(br, srv, role)
                try:
                    pg.goto(srv.base + '/ie-list')
                    pg.wait_for_load_state('networkidle')
                    pg.wait_for_timeout(2500)
                    L[role] = pg.evaluate(JS_LIST)
                except Exception as ex:      # noqa: BLE001
                    L[role] = {'錯': str(ex)[:300]}
                ctx.close()
            out['118 列表頁各角色'] = L
            br.close()
    finally:
        srv.stop()
    out['5140 收尾'] = P13.live_sha()
    save('b12_ui.json', out)
    return 0


if __name__ == '__main__':
    sys.exit({'docs': seg_docs, 'api': seg_api, 'ui': seg_ui}[sys.argv[1]]())
