# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 11 批量測工具(第 103~110 條;這幾條在「查 · 已實作退回」沒有現成量表,照各條驗收方式欄逐字量)。

由 tools\\redrun_b11.py 經 tools\\redrun_pfunc2.py 另起行程呼叫(落檔夾 BOX、狀態檔 STATE、程式樹 ROOT 由呼叫端換成這一趟的複本)。
段:
  db    不開站:5140 `station.db` 線上複本(sqlite backup,唯讀開)+ MUTSQL(破壞用 SQL,只下在複本上)
        → 103 §1-1 三條機械掃、107 §1-3 ②(庫裡 eolr / row_eolr 取值)、105 §1-2-b(真庫 0 列的分區)
  docs  不開站:SPECP(10_SPEC 或它的複本)、QUEUEP(00_任務順序 或它的複本)、STATEP(00_現在狀態)→ 104 §1-2-a、105、106 §1-2-c
  api   沙盒站(seed 庫,樹 = state root):107 ②寫入口 ③ ④、109 ②、110 ①(值)②、C-711 ①
  ui    (類 4)沙盒站真瀏覽器:108 §2-0-b ①②③、109 ①、110 ①(灰底鎖死)③④、C-711 ③
  calc  第 19 批 probe seg_calc(fed=True) 原樣(Excel 重算檔 copy 進 BOX):109 ③
  base22 第 22 批 probe seg_base 原樣(ROOT / BOX 換成這一趟;MUTSQL 下在 5140 線上複本上)
不截圖;落檔只記數字、布林、我自己建的名字與值(Model 只記 id)。沙盒帳號密碼每趟隨機、不落檔。
"""
import io
import json
import os
import re
import shutil
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acc_032_recheck_b13_probe as P13    # noqa: E402

ROOT = os.path.dirname(HERE)
BOX = P13.BOX
DC = P13.DC
LIVE = P13.LIVE
MUTSQL = ''
SPECP = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
QUEUEP = os.path.join(DC, '00_任務順序.md')
STATEP = os.path.join(DC, '00_現在狀態.md')
XLDIR = os.path.join(DC, '9_待刪', '032_recheck')
q, one, save, Client, Srv = P13.q, P13.one, P13.save, P13.Client, P13.Srv
SEGS4 = ('cutting', 'stitching', 'assembly', 'stf')
PE_ZONES = ('成型UV', '打粗', '水洗', '照射', '貼底')       # 37-3 那五個(逐列 EOLR 的分區)
STF4 = ('打粗', '水洗', '照射', '貼底')


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace', newline='').read()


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


def apply_mut(p):
    """MUTSQL = json 檔路徑(內容 = SQL 字串清單);逐句下在複本 p 上,記每句結果。"""
    if not MUTSQL:
        return []
    sqls = json.load(io.open(MUTSQL, encoding='utf-8'))
    c = sqlite3.connect(p)
    res = []
    for s in sqls:
        try:
            cur = c.execute(s)
            res.append([s[:200], 'ok', cur.rowcount])
        except Exception as e:      # noqa: BLE001 —— 照實記(破壞造不上去由呼叫端判)
            res.append([s[:200], 'err', str(e)[:200]])
    c.commit()
    c.close()
    return res


# ══ db ═══════════════════════════════════════════════════════════════════════
def seg_db():
    P13.seg_banner(1, 1, 'db')
    out = {'5140 開場': P13.live_sha()}
    p = live_copy('b11_db_live.db')
    out['破壞 SQL'] = apply_mut(p)
    c = sqlite3.connect(p)
    Q = lambda s, *a: [tuple(r) for r in c.execute(s, a).fetchall()]   # noqa: E731
    out['103 ① ob_articles 列數'] = Q('SELECT COUNT(*) FROM ob_articles')[0][0]
    out['103 ① 孤兒 ART(model_id 空或指不到 model.id)'] = Q('SELECT COUNT(*) FROM ob_articles a WHERE a.model_id IS NULL '
                                                         'OR NOT EXISTS (SELECT 1 FROM model m WHERE m.id=a.model_id)')[0][0]
    out['103 ② model 列數'] = Q('SELECT COUNT(*) FROM model')[0][0]
    out['103 ② 重複的 model_key(值, 列數)'] = Q('SELECT model_key, COUNT(*) FROM model GROUP BY model_key HAVING COUNT(*)>1')
    mc = [r[1] for r in Q('PRAGMA table_info(model)')]
    ac = [r[1] for r in Q('PRAGMA table_info(ob_articles)')]
    out['103 ③ model 四欄在不在'] = {k: (k in mc) for k in ('cutting_mp', 'stitching_mp', 'assembly_mp', 'stock_mp')}
    out['103 ③ ob_articles 上 *_mp 欄'] = [x for x in ac if re.search(r'_mp$', x, re.I)]
    out['107 ② model_ie_process 列數'] = Q('SELECT COUNT(*) FROM model_ie_process')[0][0]
    out['107 ② eolr 取值(值, 列數)'] = Q('SELECT eolr, COUNT(*) FROM model_ie_process GROUP BY eolr ORDER BY eolr')
    out['107 ② row_eolr 取值(值, 列數)'] = Q('SELECT row_eolr, COUNT(*) FROM model_ie_process GROUP BY row_eolr ORDER BY row_eolr')
    out['105 各分區列數(段, 分區, 列)'] = Q('SELECT segment, zone, COUNT(*) FROM model_ie_process GROUP BY segment, zone ORDER BY segment, zone')
    c.close()
    os.remove(p)
    out['5140 收尾'] = P13.live_sha()
    save('b11_db.json', out)
    return 0


# ══ docs ═════════════════════════════════════════════════════════════════════
N_ZONE = re.compile(r'(?<![第\d.,])(\d+)\s*(?:個\s*)?(?:分區|區)(?![塊域間段隔])')
KOUJING = ('分頁, 分區', '分頁,分區', '(分頁,', '相異分區名稱', '分區名稱', '地基分區', 'F-134', '口徑')
DBNAME = re.compile(r'[\w\-]+\.db\b|真形狀庫|現場庫|線上複本|庫複本|`[^`\n]*庫[^`\n]*`|ie_process')
DATE = re.compile(r'20\d\d-\d\d-\d\d|20\d\d/\d\d?/\d\d?|20\d{6}')


def sentences(txt):
    """(行號, 句子);句 = 以 。!? 或換行切開的一段。"""
    out = []
    for i, ln in enumerate(txt.split('\n'), 1):
        for s in re.split(r'[。！？!?]', ln):
            if s.strip():
                out.append((i, s))
    return out


def paragraphs(txt):
    """(起行號, 段落);段落 = 以空行分開的一塊。"""
    out, cur, st = [], [], None
    for i, ln in enumerate(txt.split('\n'), 1):
        if ln.strip():
            if st is None:
                st = i
            cur.append(ln)
        elif cur:
            out.append((st, '\n'.join(cur)))
            cur, st = [], None
    if cur:
        out.append((st, '\n'.join(cur)))
    return out


def seg_docs():
    P13.seg_banner(1, 1, 'docs')
    out = {'5140 開場': P13.live_sha(), '檔': {'SPECP': SPECP, 'QUEUEP': QUEUEP, 'STATEP': STATEP}}
    # ── 104 §1-2-a ──
    miss, hit = [], 0
    for tag, p in (('10_SPEC', SPECP), ('00_任務順序', QUEUEP)):
        for ln, s in sentences(rd(p)):
            for m in N_ZONE.finditer(s):
                hit += 1
                if not any(k in s for k in KOUJING):
                    miss.append([tag, ln, m.group(0), s.strip()[:80]])
    out['104 ① 寫「N 個分區 / N 區」的處數'] = hit
    out['104 ① 沒標口徑的處數'] = len(miss)
    out['104 ① 沒標口徑(檔, 行, 字, 句)前 30'] = miss[:30]
    sp = rd(SPECP)
    m = re.search(r'逐格驗收一律用[^\n]*?對\s*=\s*\**\s*(\d+)', sp)
    out['104 ② 逐格驗收母體(1-2-a 那一句)'] = int(m.group(1)) if m else None
    # ── 105 §1-2-b ──
    p = live_copy('b11_docs_live.db')
    c = sqlite3.connect(p)
    have = {(r[0], r[1]): r[2] for r in c.execute('SELECT segment, zone, COUNT(*) FROM model_ie_process GROUP BY segment, zone')}
    c.close()
    os.remove(p)
    sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
    import ie_excel_source as XS     # 只讀 Excel 的分區清單(與系統同一份);不寫任何東西
    XS.excel_cols('cutting', '裁斷機')
    zones = sorted(XS.EXCEL_ZONE_COLS) if getattr(XS, 'EXCEL_ZONE_COLS', None) else []
    if not zones:
        import database as DB        # noqa: F401  —— 舊名退路
        zones = sorted(getattr(DB._XLS, 'EXCEL_ZONE_COLS', {}))
    zero = [list(k) for k in zones if have.get(tuple(k), 0) == 0]
    out['105 Excel 分區清單'] = [list(k) for k in zones]
    out['105 真庫 0 列的分區'] = zero
    lines = sp.split('\n')
    out['105 ② 0 列分區在規格上標【存疑·凍結】的(分區, 行號)'] = {z: [i + 1 for i, l in enumerate(lines) if z in l and '存疑·凍結' in l] for _s, z in zero}
    out['105 ② 規格全篇【存疑·凍結】出現行號'] = [i + 1 for i, l in enumerate(lines) if '存疑·凍結' in l]
    T1 = [f for f in os.listdir(os.path.join(DC, '1_規格')) if 'T-1' in f or 'T1' in f]
    out['105 ① T-1 驗收母體清單檔(1_規格 底下檔名含 T-1 / T1)'] = T1
    # ── 106 §1-2-c ──
    mis6, n6 = [], 0
    for tag, p in (('10_SPEC', SPECP), ('00_任務順序', QUEUEP), ('00_現在狀態', STATEP)):
        for st, para in paragraphs(rd(p)):
            if '零資料分區' in para or '凍結' in para:
                n6 += 1
                if not (DBNAME.search(para) and DATE.search(para)):
                    mis6.append([tag, st, ('零資料分區' if '零資料分區' in para else '凍結'), para.split('\n')[0][:80]])
    out['106 ① 寫出零資料分區或凍結的段落數'] = n6
    out['106 ① 同段找不到庫名 + 日期的段落數'] = len(mis6)
    out['106 ① 其中寫「零資料分區」的'] = [x for x in mis6 if x[2] == '零資料分區'][:20]
    out['106 ① 缺(檔, 起行, 字, 首行)前 30'] = mis6[:30]
    out['5140 收尾'] = P13.live_sha()
    save('b11_docs.json', out)
    return 0


# ══ api ══════════════════════════════════════════════════════════════════════
def sheet(cl, mid, e, seg, sid=None):
    st, j = cl.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s%s' % (mid, e, seg, ('&stage_id=%d' % sid) if sid else ''))
    return j, {z['zone']: z for z in j.get('zones') or []}


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def used_eolr(r):
    st, th = fnum(r.get('standard_time_calc')), fnum(r.get('theory_operators'))
    if not st or th is None:
        return None
    return round(3600.0 * th / st, 6)


def stages(cl, mid):
    st, j = cl.call('GET', '/api/model/%d/ie_stages' % mid)
    return [s['id'] for s in (j.get('stages') or []) if not str(s.get('stage_name') or '').startswith('~scratch~')]


def seg_api():
    P13.seg_banner(1, 1, 'api')
    stt = P13.state()
    out = {'5140 開場': P13.live_sha()}
    srv = Srv(stt['root'], 6111, 'b11api', src=stt['seed_db'])
    try:
        db = srv.db
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        (mid, sid), (mid2, sid2) = stt['std'], stt['nm']
        out['分派'] = [mgr.call('POST', '/api/model/%d/assign' % m, {'user_id': ed})[0] for m in (mid, mid2)]
        ce = Client(srv, 'editor')
        out['樣本'] = {'std': [mid, sid], 'nm': [mid2, sid2]}
        # ── 107 ② 寫入口 ──
        n0 = [one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE eolr=100'), one(db, 'SELECT COUNT(*) FROM model_ie_row_actual WHERE eolr=100')]
        st, js = ce.call('PUT', '/api/model/%d/ie_row' % mid, {'eolr': 100, 'segment': 'stitching', 'zone': '針車主流', 'seq': 1,
                                                               'actual_operators': 3, 'stage_id': sid})
        n1 = [one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE eolr=100'), one(db, 'SELECT COUNT(*) FROM model_ie_row_actual WHERE eolr=100')]
        st2, js2 = ce.call('PUT', '/api/model/%d/ie_row' % mid, {'eolr': 120, 'segment': 'stitching', 'zone': '針車主流', 'seq': 1,
                                                                 'actual_operators': 3, 'stage_id': sid})
        out['107 ② 寫入口'] = {'送 eolr=100': [st, js.get('ok'), (js.get('error') or '')[:160]], 'eolr=100 的列(工序, 實際人數)前 → 後': [n0, n1],
                              '對照:送 eolr=120': [st2, js2.get('ok'), (js2.get('error') or '')[:120]]}
        # ── 107 ③ 逐頁籤印出用的 EOLR ──
        T = {}
        for e in (120, 60):
            for seg in SEGS4:
                j, zz = sheet(ce, mid, e, seg, sid)
                T['%d/%s' % (e, seg)] = {z: sorted({used_eolr(r) for r in (zz[z].get('rows') or []) if used_eolr(r) is not None}) for z in zz}
        out['107 ③ 各頁籤各分區理論人數用的 EOLR(3600×理論÷標時)'] = T
        # ── 109 ② 成型UV / STF 四區逐列 EOLR ──
        P = {}
        for seg, z in (('assembly', '成型UV'),) + tuple(('stf', x) for x in STF4):
            j, zz = sheet(ce, mid, 120, seg, sid)
            Z = zz.get(z) or {}
            P[z] = {'cols 有 row_eolr': 'row_eolr' in (Z.get('cols') or []), '列數': len(Z.get('rows') or []),
                    '各列 row_eolr': [r.get('row_eolr') for r in Z.get('rows') or []], '各列用的 EOLR': [used_eolr(r) for r in Z.get('rows') or []]}
        j, zz = sheet(ce, mid, 120, 'stf', sid)
        rws = (zz.get('貼底') or {}).get('rows') or []
        last = max(r['seq'] for r in rws)
        st, js = ce.call('POST', '/api/model/%d/ie_row' % mid, {'eolr': 120, 'segment': 'stf', 'zone': '貼底', 'after_seq': last, 'stage_id': sid})
        j, zz = sheet(ce, mid, 120, 'stf', sid)
        nr = [r for r in (zz.get('貼底') or {}).get('rows') or [] if r['seq'] == last + 1]
        if nr:
            st2, js2 = ce.call('PUT', '/api/model/%d/ie_row' % mid, {'eolr': 120, 'segment': 'stf', 'zone': '貼底', 'seq': last + 1, 'normal_time': 20,
                                                                     'allowance_pct': 10, 'stage_id': sid, 'base_row_version': nr[0].get('row_version')})
        else:
            st2, js2 = None, {}
        j, zz = sheet(ce, mid, 120, 'stf', sid)
        nr = [r for r in (zz.get('貼底') or {}).get('rows') or [] if r['seq'] == last + 1]
        P['新插一列(沒給 EOLR)'] = {'插': [st, js.get('ok')], '填正常時間 20': [st2, js2.get('ok'), (js2.get('error') or '')[:120]],
                                 'row_eolr': nr[0].get('row_eolr') if nr else '沒有這一列', '用的 EOLR': used_eolr(nr[0]) if nr else None,
                                 '標時 / 理論': [nr[0].get('standard_time_calc'), nr[0].get('theory_operators')] if nr else None}
        r1 = [r for r in rws if r['seq'] == 1][0]
        th0 = fnum(r1.get('theory_operators'))
        st3, js3 = ce.call('PUT', '/api/model/%d/ie_row' % mid, {'eolr': 120, 'segment': 'stf', 'zone': '貼底', 'seq': 1, 'row_eolr': 150,
                                                                 'stage_id': sid, 'base_row_version': r1.get('row_version')})
        j, zz = sheet(ce, mid, 120, 'stf', sid)
        r1b = [r for r in (zz.get('貼底') or {}).get('rows') or [] if r['seq'] == 1][0]
        stb = fnum(r1b.get('standard_time_calc'))
        P['改第 1 道 EOLR 190 → 150'] = {'PUT': [st3, js3.get('ok'), (js3.get('error') or '')[:120]], 'row_eolr 前 → 後': [r1.get('row_eolr'), r1b.get('row_eolr')],
                                       '理論 前 → 後': [th0, fnum(r1b.get('theory_operators'))], '標時': stb,
                                       '期望(標時 ÷ (3600 ÷ 150))': (stb / (3600.0 / 150)) if stb else None}
        out['109 ② 逐列 EOLR'] = P
        # ── 110 ①(值)② 裁斷機 ──
        j, zz = sheet(ce, mid, 120, 'cutting', sid)
        Z = zz.get('裁斷機') or {}
        C = {'cols': Z.get('cols'), 'cols 裡 post_* / post:: 個數': len([k for k in Z.get('cols') or [] if str(k).startswith('post_') or str(k).startswith('post::')])}
        rows = []
        for r in Z.get('rows') or []:
            cph, lay, il, qty = (fnum(r.get(k)) for k in ('cut_per_hour', 'layers_per_cut', 'interlock_cut', 'qty_per_pair'))
            exp = (3600.0 / cph / lay / (il or 1.0) * qty) if (cph and lay and qty) else None
            rows.append({'seq': r['seq'], '刀 層 連刀 片': [cph, lay, il, qty], '正常時間(系統)': r.get('normal_time_calc'), '正常時間(3600÷刀÷層÷連刀×片)': exp,
                         '相同': (exp is not None and fnum(r.get('normal_time_calc')) is not None and abs(exp - fnum(r.get('normal_time_calc'))) <= 1e-9 * max(1, abs(exp))),
                         '寬放 / 標時': [r.get('allowance_pct'), r.get('standard_time_calc')]})
        C['各列'] = rows
        r1 = [r for r in Z.get('rows') or [] if r['seq'] == 1][0]
        ap0 = fnum(r1.get('allowance_pct'))
        ap1 = (ap0 if ap0 is not None else 10.0) + 5.0
        st4, js4 = ce.call('PUT', '/api/model/%d/ie_row' % mid, {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1, 'allowance_pct': ap1,
                                                                 'stage_id': sid, 'base_row_version': r1.get('row_version')})
        j, zz = sheet(ce, mid, 120, 'cutting', sid)
        r1b = [r for r in (zz.get('裁斷機') or {}).get('rows') or [] if r['seq'] == 1][0]
        ntb = fnum(r1b.get('normal_time_calc'))
        C['改第 1 道寬放率'] = {'PUT': [st4, js4.get('ok'), (js4.get('error') or '')[:120]], '寬放 前 → 後': [ap0, fnum(r1b.get('allowance_pct'))],
                             '標時 前 → 後': [fnum(r1.get('standard_time_calc')), fnum(r1b.get('standard_time_calc'))],
                             '期望(正常時間 × (1 + 寬放/100))': (ntb * (1 + ap1 / 100.0)) if ntb else None}
        out['110 ①② 裁斷機'] = C
        # ── 107 ④ 只存一版的 Model 重整後仍一版;對照組:存兩版的 Model 兩版都在 ──
        V = {'庫裡每顆 Model 版本數分布(開場)': [list(x.values()) for x in q(db, "SELECT n, COUNT(*) c FROM (SELECT model_id, COUNT(*) n FROM model_ie_stage "
                                                                         "WHERE stage_name NOT LIKE '~scratch~%' GROUP BY model_id) GROUP BY n")]}
        st5, js5 = ce.call('POST', '/api/model/%d/ie_stages' % mid2, {'stage_name': 'B11雙版對照', 'source_stage_id': sid2})
        V['對照組:nm 另存一版'] = [st5, js5.get('ok'), (js5.get('error') or '')[:120]]
        b1, b2 = stages(ce, mid), stages(ce, mid2)
        for k in range(2):
            for m_ in (mid, mid2):
                for seg in SEGS4:
                    ce.call('GET', '/api/model/%d/ie?eolr=120&segment=%s' % (m_, seg))
        a1, a2 = stages(ce, mid), stages(ce, mid2)
        V['只存一版的(std)版本數 重整前 → 後'] = [len(b1), len(a1)]
        V['存兩版的(nm)版本數 重整前 → 後'] = [len(b2), len(a2)]
        V['庫裡每顆 Model 版本數分布(收尾)'] = [list(x.values()) for x in q(db, "SELECT n, COUNT(*) c FROM (SELECT model_id, COUNT(*) n FROM model_ie_stage "
                                                                         "WHERE stage_name NOT LIKE '~scratch~%' GROUP BY model_id) GROUP BY n")]
        out['107 ④ 版本'] = V
    finally:
        srv.stop()
    out['5140 收尾'] = P13.live_sha()
    save('b11_api.json', out)
    return 0


# ══ ui(類 4)═══════════════════════════════════════════════════════════════════
JS_EDIT = r"""()=>{ const vis=e=>{const r=e.getBoundingClientRect(); const s=getComputedStyle(e); return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none';};
  const en=e=>{const t=(e.type||'').toLowerCase(); if(t==='hidden') return false; if(e.disabled||e.readOnly) return false; return vis(e);};
  const out=[]; document.querySelectorAll('table.zt').forEach(t=>{
    const nm=((t.querySelector('[data-zone-name]')||{}).textContent||'').trim();
    const ths=[...t.querySelectorAll('thead th')].map(th=>(th.innerText||'').replace(/\s+/g,' ').trim());
    const zh=t.querySelector('tr.zone-h td, tr.zone-h th'); const h1=t.querySelector('thead tr.hdr1 th:last-child');
    const inp=[...t.querySelectorAll('tbody input, tbody select, tbody textarea, tbody [contenteditable=true]')];
    const der=[...t.querySelectorAll('tbody input')].filter(i=>/^(st-out|th-out|d-|po-)/.test(i.className||''));
    const rows=[...t.querySelectorAll('tbody tr[data-seq]:not([data-newrow])')];
    const eo=rows.map(tr=>{const i=tr.querySelector('input.s-row_eolr, select.s-row_eolr'); return i?[i.value, i.placeholder||'', i.disabled||i.readOnly]:null;});
    const zhs=[...t.querySelectorAll('tr.zone-h > *')].reduce((a,c)=>a+parseInt(c.getAttribute('colspan')||'1',10),0);
    const h1s=[...t.querySelectorAll('thead tr.hdr1 > *')].reduce((a,c)=>a+parseInt(c.getAttribute('colspan')||'1',10),0);
    const tb=rows.length? [...rows[0].children].reduce((a,c)=>a+parseInt(c.getAttribute('colspan')||'1',10),0) : null;
    const nt=[...t.querySelectorAll('tbody tr[data-seq]:not([data-newrow]) input.d-normal_time')];
    out.push({zone:nm, ths:ths, n_th:ths.length, rows:rows.length,
      en_inputs:inp.filter(en).length,
      der:der.length, der_td_no_mpcell:der.filter(i=>!((i.closest('td')||{}).classList||{contains:()=>false}).contains('mp-cell')).length,
      der_editable:der.filter(i=>!(i.disabled||i.readOnly)).length,
      post_std_en:[...t.querySelectorAll('tbody input')].filter(i=>/^ps-/.test(i.className||'')).filter(en).length,
      post_std_all:[...t.querySelectorAll('tbody input')].filter(i=>/^ps-/.test(i.className||'')).length,
      eolr_cells:eo, colspan_zoneh:zhs, colspan_hdr1:h1s, colspan_tbody:tb,
      nt_der:nt.length, nt_der_locked_gray:nt.filter(i=>(i.disabled||i.readOnly)&&((i.closest('td')||{}).classList||{contains:()=>false}).contains('mp-cell')).length});
  }); return out; }"""

JS_STATCOLS = r"""(words)=>{ const vis=e=>{const r=e.getBoundingClientRect(); const s=getComputedStyle(e); return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none';};
  const en=e=>{const t=(e.type||'').toLowerCase(); if(t==='hidden') return false; if(e.disabled||e.readOnly) return false; return vis(e);};
  const out=[]; document.querySelectorAll('table').forEach((t,ti)=>{ if(!vis(t)) return;
    const hr=[...t.querySelectorAll('thead tr')]; const hdr=hr.length? hr[hr.length-1] : t.querySelector('tr'); if(!hdr) return;
    let ci=0; const cols=[]; [...hdr.children].forEach(th=>{const sp=parseInt(th.getAttribute('colspan')||'1',10); const tx=(th.innerText||'').replace(/\s+/g,' ').trim();
      if(words.some(w=>tx.includes(w))) cols.push({ci:ci, sp:sp, tx:tx.slice(0,30)}); ci+=sp;});
    if(!cols.length) return;
    const res=cols.map(c=>({hdr:c.tx, cells:0, inputs:0}));
    t.querySelectorAll('tbody tr').forEach(tr=>{ let k=0; [...tr.children].forEach(td=>{ const sp=parseInt(td.getAttribute('colspan')||'1',10);
      cols.forEach((c,j)=>{ if(sp===1 && k>=c.ci && k<c.ci+c.sp){ res[j].cells++; res[j].inputs+=[...td.querySelectorAll('input,select,textarea,[contenteditable=true]')].filter(en).length+(td.isContentEditable?1:0); } });
      k+=sp; }); });
    out.push({table:ti, id:t.id||'', cols:res}); }); return out; }"""

JS_TBLINPUTS = r"""()=>{ const vis=e=>{const r=e.getBoundingClientRect(); const s=getComputedStyle(e); return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none';};
  const en=e=>{const t=(e.type||'').toLowerCase(); if(t==='hidden') return false; if(e.disabled||e.readOnly) return false; return vis(e);};
  const all=[...document.querySelectorAll('table input, table select, table textarea, table [contenteditable=true]')];
  return {tables:document.querySelectorAll('table').length, td:document.querySelectorAll('table td').length, inputs:all.length, en_inputs:all.filter(en).length}; }"""
STATW = ['SUM', '彙總', '滿載率', '完成時數']


def seg_ui():
    P13.seg_banner(1, 1, 'ui')
    stt = P13.state()
    out = {'5140 開場': P13.live_sha()}
    srv = Srv(stt['root'], 6112, 'b11ui', src=stt['seed_db'])
    try:
        db = srv.db
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        mid, sid = stt['std']
        out['分派'] = mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})[0]
        hdr = one(db, 'SELECT header_id FROM ob_articles WHERE model_id=? ORDER BY header_id LIMIT 1', mid)
        hdr = hdr or one(db, 'SELECT MIN(header_id) FROM ie_process')
        out['樣本'] = {'std': [mid, sid], 'ie_sum header': hdr}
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
            out['編輯頁各段'] = E
            ctx.close()
            ctx, pg = P13.login_pg(br, srv, 'manager')
            S = {}
            for path in ('/ds04', '/bianche', '/ie/%d/sum' % (hdr or 0), '/allocation', '/ie-list'):
                try:
                    pg.goto(srv.base + path)
                    pg.wait_for_load_state('networkidle')
                    pg.wait_for_timeout(2500)
                    S[path] = {'統計欄': pg.evaluate(JS_STATCOLS, STATW), '表內輸入': pg.evaluate(JS_TBLINPUTS)}
                except Exception as ex:      # noqa: BLE001
                    S[path] = {'錯': str(ex)[:300]}
            out['統計頁'] = S
            ctx.close()
            br.close()
    finally:
        srv.stop()
    out['5140 收尾'] = P13.live_sha()
    save('b11_ui.json', out)
    return 0


# ══ calc(第 19 批 probe seg_calc fed=True 原樣)═════════════════════════════════
def seg_calc():
    import acc_032_recheck_b19_probe as P19
    P19.BOX = P13.BOX
    for e in (60, 120):
        shutil.copy2(os.path.join(XLDIR, 'b19_xlcalc_%d.json' % e), os.path.join(P13.BOX, 'b19_xlcalc_%d.json' % e))
    return P19.seg_calc(True)


# ══ base22(第 22 批 probe seg_base 原樣;ROOT / BOX 換成這一趟,MUTSQL 下在 5140 線上複本上)═══════
def seg_base22():
    import acc_032_recheck_b21_probe as P21
    import acc_032_recheck_b22_probe as P22
    P22.ROOT = ROOT
    P22.BOX = P21.BOX = P13.BOX
    orig = P21.live_copy

    def lc(name):
        pth = orig(name)
        apply_mut(pth)
        return pth
    P21.live_copy = lc
    return P22.seg_base()


if __name__ == '__main__':
    sys.exit({'db': seg_db, 'docs': seg_docs, 'api': seg_api, 'ui': seg_ui, 'calc': seg_calc, 'base22': seg_base22}[sys.argv[1]]())
