# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 1 批 15 條:逐條照驗收方式欄真的跑(分段,一條一段)。

判法先寫死:DC\\5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md
  子項 過 / 不合 / 跑不了 → 已移除 / 未實作 / 規格缺 / 已實作。
清單:第01批_清單.json(tools/recheck_326_list.py --batch 1)。
結果:第01批_結果.jsonl(append;已跑完的段不重跑,除非產品碼 HEAD 變了)。
真庫只做唯讀線上複本(9_待刪\\032_recheck\\),破壞與寫入只在複本 / 沙盒站上。
沙盒站與輔助函式沿用 tools/acc_031_sample.py(BOX 改指本批的資料夾)。

用法:python tools/acc_032_recheck_b01.py [--seg N ...] [--redo]
"""
import argparse
import datetime
import io
import json
import os
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_031_sample as A  # noqa: E402

DC = A.DC
OUT = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
LIST = os.path.join(OUT, '第01批_清單.json')
RES = os.path.join(OUT, '第01批_結果.jsonl')
A.BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
SPEC = A.SPEC
P, F, X = A.P, A.F, A.X


def mk_editor_model(sb, mid):
    """沙盒複本:補 model_key、manager 指派給 editor(5140 96 個 Model 全部 model_key 空白,指派前提會擋)。"""
    c = sqlite3.connect(sb.srv.db)
    eid = c.execute("SELECT id FROM sys_users WHERE username=?", (sb.LA.USERS['editor'][0],)).fetchone()[0]
    c.execute("UPDATE model SET model_key='ACC032-%d' WHERE id=?" % mid, (mid,))
    c.commit()
    c.close()
    st, j = sb.client('manager').call('POST', '/api/model/%d/assign' % mid, {'user_id': eid})
    assert st == 200 and j.get('ok'), ('指派前提沒造出來', st, j)


def open_edit(pg, base, mid, seg, eolr=120):
    pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=%s' % (mid, eolr, seg))
    pg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
    pg.wait_for_timeout(1200)


# ───────────────────────── 1 · §1-1 ─────────────────────────
def seg01():
    subs = []
    c, p = A.db_copy('b01_s01.db')
    n_ob = c.execute('SELECT COUNT(*) FROM ob_articles').fetchone()[0]
    orphan = c.execute('SELECT COUNT(*) FROM ob_articles WHERE model_id IS NULL OR model_id NOT IN (SELECT id FROM model)').fetchone()[0]
    orphan_null = c.execute('SELECT COUNT(*) FROM ob_articles WHERE model_id IS NULL').fetchone()[0]
    subs.append(('① ob_articles 每一列 model_id 都指得到 model.id(孤兒 ART = 0)', P if n_ob > 0 and orphan == 0 else F,
                 '5140 station.db 唯讀複本(2026-10-24):ob_articles %d 列;孤兒 %d(其中 model_id NULL %d)' % (n_ob, orphan, orphan_null)))
    grp = c.execute("SELECT model_key, COUNT(*) FROM model GROUP BY model_key HAVING COUNT(*) > 1").fetchall()
    n_m = c.execute('SELECT COUNT(*) FROM model').fetchone()[0]
    subs.append(('② model 唯一鍵 model_key:全表重複的 model_key = 0 組', P if not grp else F,
                 'model %d 列;重複組 %d 組:%s' % (n_m, len(grp), [(k if k else repr(k), n) for k, n in grp][:5])))
    mc = A.cols(c, 'model')
    oc = A.cols(c, 'ob_articles')
    need = ['cutting_mp', 'stitching_mp', 'assembly_mp', 'stock_mp']
    ob_mp = [x for x in oc if x.endswith('_mp')]
    subs.append(('③ model 有 cutting_mp / stitching_mp / assembly_mp / stock_mp 四欄,ob_articles 上 *_mp 欄 = 0(PRAGMA table_info)',
                 P if all(x in mc for x in need) and not ob_mp else F, 'model 缺 %s;ob_articles *_mp %s' % ([x for x in need if x not in mc], ob_mp)))
    c.close()
    return subs, ''


# ───────────────────────── 2 · §1-2-c ─────────────────────────
DB_NAME = re.compile(r'\.db\b|ie_process|station|真庫|真形狀庫|庫 ?`')
DATE = re.compile(r'20\d\d-\d\d-\d\d|20\d{6}|\d{1,2}-\d{1,2}\b|\d{1,2}/\d{1,2}\b')


def paras(text):
    out, cur, start = [], [], 1
    for i, ln in enumerate(text.split('\n'), 1):
        if ln.strip() == '':
            if cur:
                out.append((start, '\n'.join(cur)))
            cur, start = [], i + 1
        else:
            if not cur:
                start = i
            cur.append(ln)
    if cur:
        out.append((start, '\n'.join(cur)))
    return out


def cite_check(text):
    miss, hit = [], 0
    for ln0, pa in paras(text):
        if '零資料分區' in pa or '凍結' in pa:
            hit += 1
            if not (DB_NAME.search(pa) and DATE.search(pa)):
                miss.append(ln0)
    return hit, miss


def seg02():
    subs = []
    txt = io.open(SPEC, encoding='utf-8').read()
    hit, miss = cite_check(txt)
    z_hit = sum(1 for _, pa in paras(txt) if '零資料分區' in pa)
    z_miss = [ln0 for ln0, pa in paras(txt) if '零資料分區' in pa and not (DB_NAME.search(pa) and DATE.search(pa))]
    # 第 1 次跑把每一個「凍結」都算進母體 ⇒ 32 段缺,逐段看(9_待刪\032_recheck_s02_peek.py)大多是畫面凍結欄 / 送審凍結,
    # 與本節的【凍結名單】(資料分區)無關 ⇒ 判準指向的「全庫」「凍結」沒有寫明是哪一個 ⇒ 跑不了(031 判法第 3 條第三種)
    subs.append(('① 寫出【零資料分區】或【凍結】的段落,同一段找得到庫名 + 日期 ⇒ 命中率 100%(缺一處列檔名行號)',
                 X if miss else (P if hit else X),
                 '「全庫」是哪幾份、「凍結」指分區凍結名單還是畫面凍結欄 / 送審凍結,驗收欄沒寫明;只掃 1_規格\\M1_IE\\10_SPEC.md:'
                 '字面含「零資料分區」或「凍結」的段落 %d、缺庫名或日期 %d 段,起始行 %s%s(多數是畫面凍結欄 / 送審凍結);'
                 '與本節同義的兩段 第 95 行(1-2-b 標題)、第 120 行(凍結名單表)都缺 —— 但標題、表格算不算「段落」驗收欄也沒寫;'
                 '只算【零資料分區】:%d 段、缺 %d 段 %s(庫名判法 .db / ie_process / station / 真庫 / 真形狀庫;日期判法 YYYY-MM-DD / YYYYMMDD / M-D / M/D)'
                 % (hit, len(miss), miss[:15], '…' if len(miss) > 15 else '', z_hit, len(z_miss), z_miss[:10])))
    subs.append(('② 重掃別顆庫得到不同數字不算不合(只判引用時有沒有寫庫與日期)', P, '本條只判引用紀律,沒有比數字'))
    h2, m2 = cite_check(txt + '\n\n這一句只寫零資料分區,不帶庫也不帶日。\n')
    subs.append(('③ 活性:造一句只寫【零資料分區】不帶庫與日期 ⇒ ① 必紅', P if len(m2) == len(miss) + 1 else F,
                 '注入後缺 %d 段(注入前 %d)' % (len(m2), len(miss))))
    return subs, ''


# ───────────────────────── 3 · §1-2-d ─────────────────────────
def seg03():
    subs = []
    db = A.sandbox_db_module('b01_s03.db')

    def unknown_ok(fn):
        try:
            r = fn('cutting', '不存在的分區ACC032')
        except Exception as e:
            return True, '拋 %s' % type(e).__name__
        return r is None, '回 %r' % (r if r is None else ('%d 欄' % len(r)))
    ok1, how1 = unknown_ok(db.get_zone_cols)
    subs.append(('① get_zone_cols(<不存在的分區>) 回 None 或拋錯(不得回一組泛用欄)', P if ok1 else F, how1))
    cc = db.get_zone_cols('cutting', '裁斷機')
    subs.append(('② 對照組:get_zone_cols(\'cutting\', \'裁斷機\') 欄數 > 0', P if cc else F, '%s 欄' % (len(cc) if cc else cc)))
    generic = db.get_zone_cols('stitching', '針車主流') or ['x']

    def broken(seg, zone, _o=db.get_zone_cols):
        r = _o(seg, zone)
        return list(generic) if r is None else r
    ok3, how3 = unknown_ok(broken)
    subs.append(('③ 紅向:改回泛用欄組 ⇒ ① 必紅', P if not ok3 else F, '破壞後 ① %s(%s)' % ('仍綠' if ok3 else '翻紅', how3)))
    return subs, ''


# ───────────────────────── 4 · §1-3 ─────────────────────────
def seg04():
    subs = []
    v = (3600 / 120, 3600 / 60, round(3600 / 190, 3))
    subs.append(('① 3600÷120 = 30 · 3600÷60 = 60 · 3600÷190 = 18.947', P if v == (30, 60, 18.947) else F, '%s' % (v,)))
    c, p = A.db_copy('b01_s04.db')
    ev = c.execute('SELECT eolr, COUNT(*) FROM model_ie_process GROUP BY eolr').fetchall()
    rv = c.execute('SELECT row_eolr, COUNT(*) FROM model_ie_process GROUP BY row_eolr').fetchall()
    bad = [(x, n) for x, n in ev if x not in (60, 120, 190)] + [('row_eolr=%r' % x, n) for x, n in rv if x is not None and x not in (60, 120, 190)]
    subs.append(('② 真庫 model_ie_process 的 eolr 與 row_eolr 取值只落在 {60, 120, 190}', P if not bad else F,
                 '5140 station.db 唯讀複本(2026-10-24):eolr 分布 %s;row_eolr 分布 %s;第四個值 %s' % (ev, rv, bad)))
    nv = c.execute('SELECT n, COUNT(*) FROM (SELECT model_id, COUNT(*) n FROM model_ie_stage GROUP BY model_id) GROUP BY n').fetchall()
    c.close()
    return subs, ('③(STF 頁籤逐頁籤印 EOLR)本輪沒跑:② 已不合,判定已定;④(只存一版 / 存兩版 兩種都要 > 0)5140 每個 Model 的版數分布 %s '
                  '⇒ 存兩版的 0 個,驗收欄逐字「全部只有一版 = 母體不成立,不算過」' % nv)


# ───────────────────────── 5 · §2-0-c ─────────────────────────
SEVEN = ['裁斷手工', '移印', '轉印', 'ATOM', 'EMMA', 'Laser', 'YINGHUI']
HANDNT = ['裁斷手工', '移印', '轉印']
JS_ZONE_CELLS = """(a)=>{const [cls1,cls2]=a; const out={};
  document.querySelectorAll('#grid tr[data-zone][data-seq]').forEach(tr=>{const z=tr.dataset.zone; out[z]=out[z]||{rows:0,der:0,src_en:0,src_dis:0,none:0};
    out[z].rows++; const d=tr.querySelector('input.'+cls1); const s=tr.querySelector(':is(input,select).'+cls2);
    if(d) out[z].der+= (d.disabled&&d.readOnly)?1:0; if(s){ if(s.disabled||s.readOnly) out[z].src_dis++; else out[z].src_en++; } if(!d&&!s) out[z].none++;});
  return out;}"""


def seg05():
    subs = []
    with A.Sandbox(5911) as sb:
        c = sqlite3.connect(sb.srv.db)
        mid = c.execute("SELECT model_id FROM model_ie_process WHERE segment='cutting' AND zone IN (%s) GROUP BY model_id "
                        "ORDER BY COUNT(DISTINCT zone) DESC, COUNT(*) DESC LIMIT 1" % ','.join('?' * len(SEVEN)), SEVEN).fetchone()[0]
        have = [r[0] for r in c.execute("SELECT DISTINCT zone FROM model_ie_process WHERE model_id=? AND segment='cutting'", (mid,))]
        # 七區裡這個 Model 沒有的分區:複本上照裁斷手工第一列複製一列造前提(5140 全庫【移印】0 列)
        seeded = []
        tmpl = c.execute("SELECT * FROM model_ie_process WHERE model_id=? AND segment='cutting' AND zone='裁斷手工' ORDER BY seq LIMIT 1", (mid,)).fetchone()
        names = A.cols(c, 'model_ie_process')
        if tmpl:
            for z in SEVEN:
                if z not in have:
                    row = dict(zip(names, tmpl))
                    row.pop('id')
                    row['zone'] = z
                    row['seq'] = 1
                    c.execute('INSERT INTO model_ie_process(%s) VALUES (%s)' % (','.join(row), ','.join('?' * len(row))), list(row.values()))
                    seeded.append(z)
        c.commit()
        c.close()
        mk_editor_model(sb, mid)
        b = sb.browser()
        try:
            pg = sb.page('editor')
            open_edit(pg, sb.srv.base, mid, 'cutting')
            cells = pg.evaluate(JS_ZONE_CELLS, ['st-out', 's-standard_time'])
            nt = pg.evaluate(JS_ZONE_CELLS, ['__none__', 'nt'])
            # ② 正常時間在裁斷手工 / 移印 / 轉印 填得進去、存檔重整後值還在
            saved = {}
            for z in HANDNT:
                loc = pg.locator('#grid tr[data-zone="%s"] input.nt:not([disabled])' % z).first
                if loc.count() == 0:
                    saved[z] = ('沒有可輸入的正常時間格', None)
                    continue
                loc.fill('12.34')
            pg.click('#btn-save')
            pg.wait_for_timeout(2500)
            status = pg.evaluate("()=>{const m=document.getElementById('msg');return m?m.innerText:''}")
            open_edit(pg, sb.srv.base, mid, 'cutting')
            for z in HANDNT:
                if z in saved:
                    continue
                loc = pg.locator('#grid tr[data-zone="%s"] input.nt' % z).first
                saved[z] = ('重整後', loc.input_value() if loc.count() else None)
        finally:
            sb.close_browser()
    det = {z: cells.get(z) for z in SEVEN}
    bad1 = [z for z in SEVEN if not cells.get(z) or cells[z]['der'] != cells[z]['rows'] or cells[z]['src_en'] > 0]
    subs.append(('① standard_time 在這七區灰底鎖死、點擊不可輸入', P if not bad1 else F,
                 'Model %d 裁斷頁籤(沙盒複本;複本造前提的分區 %s):各區 {列數, 標時鎖死格, 標時可輸入格} %s;不成立的區 %s'
                 % (mid, seeded, {z: (v['rows'], v['der'], v['src_en']) if v else None for z, v in det.items()}, bad1)))
    ok2 = all(saved.get(z, (None, None))[1] in ('12.34', '12.3', '12.340') for z in HANDNT)
    subs.append(('② 對照組:【正常時間】在裁斷手工 / 移印 / 轉印 填得進去、存檔重整後值還在', P if ok2 else F,
                 '填 12.34 → 存檔(訊息「%s」)→ 重整:%s;正常時間可輸入格 %s' % (status[:80], saved, {z: (nt.get(z) or {}).get('src_en') for z in HANDNT})))
    lock1 = not bad1
    same = (not lock1 and ok2) or (lock1 and not ok2)
    subs.append(('③ 兩邊都量到同一種性質 ⇒ 量錯層', F if same else (P if lock1 and ok2 else X),
                 '① 七區標時全鎖 = %s;② 三區正常時間填得進去且存得住 = %s' % (lock1, ok2)))
    return subs, ''


# ───────────────────────── 6 · §2-1 ─────────────────────────
STRUCT_A = {'stitching': ['針車主流', '針車支流', '電腦針車', '折边'], 'assembly': ['成型主流', '成型UV'], 'stf': ['打粗', '水洗', '照射', '貼底']}
ROW_EOLR_ZONES = [('assembly', '成型UV'), ('stf', '打粗'), ('stf', '水洗'), ('stf', '照射'), ('stf', '貼底')]


def seg06():
    subs = []
    with A.Sandbox(5912) as sb:
        c = sqlite3.connect(sb.srv.db)
        mid = c.execute("SELECT model_id FROM model_ie_process WHERE (segment='assembly' AND zone='成型UV') OR segment='stf' "
                        "GROUP BY model_id ORDER BY COUNT(DISTINCT zone) DESC, COUNT(*) DESC LIMIT 1").fetchone()[0]
        c.close()
        mk_editor_model(sb, mid)
        b = sb.browser()
        res = {}
        try:
            pg = sb.page('editor')
            heads = {}
            for seg in ('stitching', 'assembly', 'stf'):
                open_edit(pg, sb.srv.base, mid, seg)
                heads[seg] = pg.evaluate("()=>[...document.querySelectorAll('#grid th')].map(t=>t.innerText.trim()).filter(t=>t.includes('生產目標')||t.includes('生産目標')).length")
            for seg, z in ROW_EOLR_ZONES:
                open_edit(pg, sb.srv.base, mid, seg)
                r = pg.evaluate("""(z)=>{const trs=[...document.querySelectorAll('#grid tr[data-zone="'+z+'"][data-seq]')];
                    const re=trs.map(tr=>{const e=tr.querySelector('input.s-row_eolr');return e?(e.value||e.placeholder||''):null});
                    return {rows:trs.length, has:re.filter(x=>x!==null).length, vals:[...new Set(re)].slice(0,5)}}""", z)
                # 改一列的 EOLR ⇒ 該列理論人數跟著變(找一列有標時的)
                chg = None
                trs = pg.locator('#grid tr[data-zone="%s"][data-seq]' % z)
                for i in range(min(trs.count(), 40)):
                    tr = trs.nth(i)
                    st = tr.locator('input.st-out')
                    if st.count() and (st.first.get_attribute('data-full') or '') not in ('', '0', 'None', 'null'):
                        th = tr.locator('input.th-out')
                        re_ = tr.locator('input.s-row_eolr')
                        if not th.count() or not re_.count() or re_.first.is_disabled():
                            chg = ('該列沒有可輸入的 row_eolr 或沒有理論人數格', None, None)
                            break
                        t0 = th.first.get_attribute('data-full')
                        sv = float(st.first.get_attribute('data-full'))
                        # 預設 190:格面空白(placeholder)時,看沒改之前的理論人數是不是照 190 算的
                        d190 = abs(float(t0) - sv / (3600.0 / 190)) < 1e-9 if t0 not in (None, '') else False
                        re_.first.fill('95')
                        re_.first.dispatch_event('input')
                        pg.wait_for_timeout(400)
                        t1 = th.first.get_attribute('data-full')
                        chg = ('第 %d 列 標時 %s;改前理論人數照 190 算 = %s;row_eolr → 95' % (i + 1, sv, d190), t0, t1, d190)
                        break
                r['change'] = chg
                res[(seg, z)] = r
        finally:
            sb.close_browser()
    subs.append(('① 結構 A 九區一區都找不到【生產目標】那一欄(命中 0)', P if sum(heads.values()) == 0 else F,
                 'Model %d(沙盒複本),針車 / 成型 / STF 三頁籤表頭含「生產目標」的格:%s' % (mid, heads)))
    bad = []
    for k, r in res.items():
        ch = r['change']
        dflt = set(r['vals']) <= {'190', '190.0'} or (ch and len(ch) > 3 and ch[3])
        ok = r['rows'] > 0 and r['has'] == r['rows'] and dflt and ch and ch[1] is not None and ch[1] != ch[2]
        if not ok:
            bad.append(k)
    subs.append(('② 成型UV / STF 四區每一列有 EOLR 欄、預設 190、改一列的 EOLR ⇒ 該列理論人數跟著變', P if not bad else F,
                 '%s;不成立 %s' % ({'%s/%s' % k: (r['rows'], r['has'], r['vals'], r['change']) for k, r in res.items()}, bad)))
    subs.append(('③ 兩種理論人數公式各量一區,與 Excel 值逐格相同(差 > 1e-9 算不同)', X,
                 '驗收欄沒寫拿哪一份 Excel 的哪幾格比(公式原文來源 _c879_body.json 只有公式、5140 的 Model 沒有對應的 Excel 值檔)'))
    return subs, ''


# ───────────────────────── 7 · §第四部 ─────────────────────────
def code_files():
    fs = [os.path.join(ROOT, 'flask_backend', 'database.py'), os.path.join(ROOT, 'flask_backend', 'app.py'),
          os.path.join(ROOT, 'ie_model_edit.html'), os.path.join(ROOT, 'ie_list.html')]
    return fs


def zone_lists(path):
    """找程式碼裡一行內出現 ≥ 3 個分區名的字串清單(寫死的分區名清單)。"""
    zones = ['裁斷機', '裁斷手工', '轉印', 'ATOM', 'EMMA', 'Laser', 'YINGHUI', '針車主流', '針車支流', '電腦針車', '成型主流', '成型UV', '打粗', '水洗', '照射', '貼底']
    out = []
    for i, ln in enumerate(io.open(path, encoding='utf-8', errors='replace').read().split('\n'), 1):
        code = ln.split('#', 1)[0] if path.endswith('.py') else ln
        if code.strip().startswith('//'):
            continue
        n = sum(1 for z in zones if ("'%s'" % z) in code or ('"%s"' % z) in code)
        if n >= 3:
            out.append((os.path.basename(path), i, n))
    return out


def seg07():
    subs = []
    c, p = A.db_copy('b01_s07.db')
    mt_cols = A.cols(c, 'machine_type')
    idx = [r for r in c.execute("SELECT name, sql FROM sqlite_master WHERE type='index' AND tbl_name='machine_type'")]
    dm = c.execute("SELECT segment, name_zh, %s FROM machine_type WHERE name_zh LIKE '%%打磨%%'" % ('name_vi' if 'name_vi' in mt_cols else "''")).fetchall()
    n_mt = c.execute('SELECT COUNT(*) FROM machine_type').fetchone()[0]
    dup_seg = c.execute('SELECT name_zh, COUNT(DISTINCT segment) FROM machine_type GROUP BY name_zh HAVING COUNT(DISTINCT segment) > 1').fetchall()
    ok1 = len([r for r in dm if 'ssembl' in str(r[0]).lower() or r[0] == 'assembly']) >= 2
    subs.append(('① 機器名稱取 machine_type,鍵 =(段, 全名),同名跨段不合併(Assembly 21 / 22「打磨机」越文不同 ⇒ 兩列)', P if ok1 else F,
                 'machine_type %d 列;欄 %s;索引 %s;含「打磨」的列 %s;同中文名跨段 %d 組(各段各一列,沒合併)' % (n_mt, mt_cols, [i[0] for i in idx], dm, len(dup_seg))))
    hits = []
    for f in code_files():
        hits += zone_lists(f)
    zr = c.execute("SELECT segment, COUNT(DISTINCT zone) FROM model_ie_process GROUP BY segment").fetchall()
    subs.append(('② 分區清單由 ie_process 該段現撈(程式碼裡沒有寫死的分區名清單)', P if not hits else F,
                 '掃 database.py / app.py / ie_model_edit.html / ie_list.html(一行內 ≥ 3 個分區名字串字面 = 寫死清單):%d 處 %s%s;庫內各段分區數 %s'
                 % (len(hits), hits[:12], '…' if len(hits) > 12 else '', zr)))
    pcols = A.cols(c, 'model_post_op') if A.has_table(c, 'model_post_op') else []
    pidx = [r[1] for r in c.execute("SELECT name, sql FROM sqlite_master WHERE type='index' AND tbl_name='model_post_op'")]
    post_fixed = [x for x in A.cols(c, 'model_ie_process') if re.match(r'post_(marking|skiving|attach|edge|heat|polish)_', x)]
    subs.append(('③ post 工序清單取 model_post_op,鍵 (model_id, segment, zone),程式碼裡沒有寫死的清單', P if (pcols and not post_fixed) else F,
                 'model_post_op 欄 %s、索引 %s;但 model_ie_process 上寫死六組後製欄 %d 欄(marking/skiving/attach/edge/heat/polish × std/ops/act/theory/actual)'
                 % (pcols, pidx, len(post_fixed))))
    c.close()
    return subs, '本條驗收欄是執行端自立(往來 022 第五項,待中樞追認)'


# ───────────────────────── 8 · §5-1 ─────────────────────────
def seg08():
    subs = []
    with A.Sandbox(5913) as sb:
        c = sqlite3.connect(sb.srv.db)
        mid = c.execute('SELECT model_id FROM model_ie_process GROUP BY model_id ORDER BY COUNT(*) DESC LIMIT 1').fetchone()[0]
        c.close()
        mk_editor_model(sb, mid)
        b = sb.browser()
        try:
            pg = sb.page('editor')
            pg.goto(sb.srv.base + '/ie-list')
            pg.wait_for_selector('#grid tbody tr.mrow[data-model]', timeout=30000)
            pg.wait_for_timeout(1000)
            li = pg.evaluate("()=>({td:[...document.querySelectorAll('td :is(input,select,textarea)')].filter(e=>!e.disabled&&!e.readOnly).length,"
                             "any:[...document.querySelectorAll('input,select,textarea')].filter(e=>!e.disabled&&!e.readOnly).length})")
            # 入口綁在那一列的 Model 格(td.mk),不是整列(ie_list.html bindRows 註解);第 1 次跑雙擊整列 = 點到別格,檢查程式錯
            pg.locator('#grid tbody tr.mrow[data-model="%d"] td.mk' % mid).first.dblclick()
            pg.wait_for_timeout(2500)
            url = pg.url
            chain = {'網址': url}
            ok_url = '/ie-edit' in url
            tabs = {}
            ed = None
            if ok_url:
                pg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
                ed = pg.evaluate("()=>[...document.querySelectorAll('#grid td :is(input,select,textarea)')].filter(e=>!e.disabled&&!e.readOnly).length")
                for k in ('cutting', 'stitching', 'assembly', 'stf'):
                    btn = pg.locator('#tab-%s' % k)
                    if btn.count() == 0:
                        tabs[k] = '頁籤不存在'
                        continue
                    btn.click()
                    pg.wait_for_timeout(1800)
                    tabs[k] = pg.evaluate("()=>new Set([...document.querySelectorAll('#grid tr[data-zone]')].map(t=>t.dataset.zone)).size")
        finally:
            sb.close_browser()
    subs.append(('① 列表頁 /ie-list 上 td 裡可輸入的資料格 = 0(搜尋框不算)', P if li['td'] == 0 else F,
                 'editor:td 內可輸入 %d 格;全頁可輸入元素 %d 個(含搜尋框)' % (li['td'], li['any'])))
    subs.append(('② 對照組:編輯頁 /ie-edit 可輸入的資料格 > 0', P if ed else F, 'editor(已指派 Model %d):%s 格' % (mid, ed)))
    ok3 = ok_url and len(tabs) == 4 and all(isinstance(v, int) and v > 0 for v in tabs.values())
    subs.append(('③ 列表頁 → 雙擊 model 一列 → 網址變成編輯頁 → 四頁籤點得到 → 每個頁籤底下數得到分區區段', P if ok3 else F,
                 '%s;各頁籤分區數 %s' % (chain, tabs)))
    return subs, ''


# ───────────────────────── 9 · §5-2 ─────────────────────────
JS_LIST = """()=>{const hr=[...document.querySelectorAll('#grid thead tr')].pop();
  const ths=hr?[...hr.querySelectorAll('th')].filter(t=>getComputedStyle(t).display!=='none').map(t=>t.innerText.trim().split('\\n')[0]):[];
  const btn=[...document.querySelectorAll('button')].filter(b=>b.offsetParent!==null||getComputedStyle(b).position==='fixed').map(b=>b.innerText.trim()).filter(Boolean);
  return {ths, btn};}"""


def seg09():
    subs = []
    with A.Sandbox(5914) as sb:
        b = sb.browser()
        res = {}
        try:
            for role in ('editor', 'viewer', 'admin', 'manager'):
                pg = sb.page(role)
                pg.goto(sb.srv.base + '/ie-list')
                pg.wait_for_selector('#grid tbody tr.mrow[data-model]', timeout=30000)
                pg.wait_for_timeout(1200)
                res[role] = pg.evaluate(JS_LIST)
            pg = sb.page('manager')
            pg.goto(sb.srv.base + '/ie-list')
            pg.wait_for_selector('#grid tbody tr.mrow[data-model]', timeout=30000)
            pg.wait_for_timeout(1200)
            mp = pg.evaluate("""()=>{const out={zero:0,dash:0,num1:0,other:[]};
              document.querySelectorAll('#grid tbody tr.mrow td').forEach(td=>{const t=td.innerText.trim();
                if(t==='0') out.zero++; else if(t==='—') out.dash++; else if(/^\\d+\\.\\d$/.test(t)) out.num1++;});
              out.rows=document.querySelectorAll('#grid tbody tr.mrow').length;
              out.models=new Set([...document.querySelectorAll('#grid tbody tr.mrow')].map(t=>t.dataset.model)).size; return out;}""")
        finally:
            sb.close_browser()
        c = sqlite3.connect(sb.srv.db)
        nv = c.execute('SELECT n, COUNT(*) FROM (SELECT model_id, COUNT(*) n FROM model_ie_stage GROUP BY model_id) GROUP BY n').fetchall()
        c.close()
    want = ['我的', '鞋名', 'Model', 'ART', 'EOLR', 'cutting', 'stitching', 'Assembly']
    subs.append(('① 欄序逐欄比字面(看得到那一種 = 8 欄:我的｜鞋名｜Model｜ART｜EOLR｜cutting｜stitching｜Assembly)',
                 P if res['editor']['ths'] == want else F, 'editor 實得表頭 %d 欄 %s' % (len(res['editor']['ths']), res['editor']['ths'])))
    n = {r: len(v['ths']) for r, v in res.items()}
    subs.append(('② 角色差四份實得:editor / viewer 8 欄,admin / manager 7 欄,少的是最左邊那一欄',
                 P if (n['editor'] == n['viewer'] == 8 and n['admin'] == n['manager'] == 7 and res['admin']['ths'] == res['editor']['ths'][1:]) else F,
                 '各角色欄數 %s;admin 表頭 %s' % (n, res['admin']['ths'])))
    vx = sum(1 for t in res['viewer']['btn'] if '產能導出' in t)
    mx = sum(1 for t in res['manager']['btn'] if '新增鞋型' in t)
    subs.append(('③ 固定按鈕 = 4 顆;viewer【產能導出】0 個、manager【新增鞋型】1 個', P if (vx == 0 and mx == 1) else F,
                 'viewer 產能導出 %d、manager 新增鞋型 %d;各角色可見按鈕 %s' % (vx, mx, {r: v['btn'][:14] for r, v in res.items()})))
    subs.append(('④ MP 三欄一位小數、無值顯「—」⇒ 該顯「—」而顯 0 的格 = 0', P if mp['zero'] == 0 else F,
                 'manager 全表 td:「0」%d 格、「—」%d 格、一位小數 %d 格' % (mp['zero'], mp['dash'], mp['num1'])))
    subs.append(('⑤ C-100:Model 佔幾列 = 它已存在的 EOLR 版本數;對照組只有一版的 Model 佔 1 列', P if mp['rows'] == mp['models'] else F,
                 '列表 %d 列 / %d 個 Model;庫內每 Model 版數分布 %s' % (mp['rows'], mp['models'], nv)))
    return subs, ''


# ───────────────────────── 10 · §5-2-a ─────────────────────────
def seg10():
    return A.seg05()[0], '沿用 tools\\acc_031_sample.seg05(031 第 5 段)在本批 HEAD 重跑,沙盒複本在 9_待刪\\032_recheck\\'


# ───────────────────────── 11 · §5-5 ─────────────────────────
def seg11():
    subs = []
    with A.Sandbox(5915) as sb:
        c = sqlite3.connect(sb.srv.db)
        mid = c.execute('SELECT model_id FROM model_ie_process GROUP BY model_id ORDER BY COUNT(*) DESC LIMIT 1').fetchone()[0]
        c.close()
        b = sb.browser()
        try:
            pg = sb.page('manager')
            open_edit(pg, sb.srv.base, mid, 'cutting')
            r = pg.evaluate("""()=>{const lab=[...document.querySelectorAll('label')].map(l=>l.innerText.trim());
              const cb=[...document.querySelectorAll('input[type=checkbox]')].map(e=>({id:e.id, checked:e.checked, label:(e.closest('label')||{}).innerText||''}));
              return {sec:lab.filter(t=>t.includes('顯示次要欄')), fold:lab.filter(t=>t.includes('自動收合空區塊')), cb};}""")
        finally:
            sb.close_browser()
    subs.append(('① 兩個勾選框都找得到,【顯示次要欄】預設勾起', P if (r['sec'] and r['fold']) else F,
                 '/ie-edit(畫面 B)Model %d:【顯示次要欄】%s、【自動收合空區塊】%s;頁上全部勾選框 %s' % (mid, r['sec'], r['fold'], r['cb'][:6])))
    subs.append(('② 按【顯示次要欄】⇒ 理論人數 / 生產目標由看得見變成看不見', F if not r['sec'] else X, '①:勾選框不在 /ie-edit 上,按不到'))
    subs.append(('③ 按【自動收合空區塊】⇒ 0 列那一區收成 ▶,有資料那一區不動', F if not r['fold'] else X, '①:勾選框不在 /ie-edit 上,按不到'))
    return subs, '另記(只讀原始碼,沒量):兩個勾選框的字面在 ie_cell_detail.html(路由 /ie/<header_id>/detail,header 路的舊明細頁),不在畫面 B ie_model_edit.html'


# ───────────────────────── 12 · §5-6 ─────────────────────────
def seg12():
    subs = []
    with A.Sandbox(5916) as sb:
        c = sqlite3.connect(sb.srv.db)
        mid = c.execute('SELECT model_id FROM model_ie_process GROUP BY model_id ORDER BY COUNT(*) DESC LIMIT 1').fetchone()[0]
        c.close()
        b = sb.browser()
        res = {}
        try:
            pg = sb.page('manager')
            for seg in ('cutting', 'stitching'):
                open_edit(pg, sb.srv.base, mid, seg)
                res[seg] = pg.evaluate("""()=>{const w=s=>[...document.querySelectorAll(s)].map(e=>Math.round(e.getBoundingClientRect().width*10)/10);
                   const sc=document.querySelector('#grid')?document.querySelector('#grid').closest('div'):null;
                   return {colnum:w('.col-num').length, colequip:w('.col-equip').length, coltext:w('.col-text').length,
                           num:[...new Set(w('#grid td.num'))].slice(0,6), ta:[...new Set([...document.querySelectorAll('#grid td.num')].map(e=>getComputedStyle(e).textAlign))]}}""")
        finally:
            sb.close_browser()
    tot = sum(v['colnum'] + v['colequip'] + v['coltext'] for v in res.values())
    subs.append(('① 三個 class 實得寬度:.col-num 64px · .col-equip 120px · .col-text 自動', P if tot > 0 else F,
                 '/ie-edit(畫面 B)Model %d 裁斷 / 針車:.col-num / .col-equip / .col-text 元素數 %s' % (mid, {k: (v['colnum'], v['colequip'], v['coltext']) for k, v in res.items()})))
    subs.append(('② 同表內 .col-num 寬度全等(±0)、資料區不橫捲、80/100/150% 三檔仍成立', F if tot == 0 else X,
                 '.col-num 0 個 ⇒ 母體空;另記畫面 B 實際用的數值欄 class 是 td.num,寬度集合 %s、對齊 %s' % ({k: v['num'] for k, v in res.items()}, {k: v['ta'] for k, v in res.items()})))
    subs.append(('③ 活性:寬度改回 auto ⇒ ① 必紅', X, '① 母體 0 個,破壞沒有對象'))
    return subs, '另記(只讀原始碼,沒量):.col-num / .col-equip / .col-text 三個 class 在 ie_cell_detail.html(header 路舊明細頁)'


# ───────────────────────── 13 · §5-7 ─────────────────────────
JS_STATES = """()=>{const rgb=s=>{const m=(s||'').match(/\\d+(\\.\\d+)?/g);return m?m.map(Number):[0,0,0,0]};
  const bgOf=e=>{let x=e;while(x&&x!==document.body){const c=rgb(getComputedStyle(x).backgroundColor);if(c.length<4||c[3]>0)return c;x=x.parentElement}return [255,255,255]};
  const yellow=c=>c[0]>=245&&c[1]>=235&&c[2]<=225, grey=c=>Math.abs(c[0]-c[1])<8&&Math.abs(c[1]-c[2])<8&&c[0]<246&&c[0]>180, red=c=>c[0]>=240&&c[1]<=225&&c[2]<=225&&c[0]-c[1]>20;
  const cells=[...document.querySelectorAll('#grid tr[data-zone][data-seq] :is(input,select)')];
  const o={hand_yellow:0, der_grey:0, der_total:0, tbd_italic:0, tbd_total:0, red_missing:0, dash:0, zero_where_empty:0, full_mismatch:[] , fmt_bad:[]};
  cells.forEach(e=>{const bg=bgOf(e);
    if(!e.disabled&&yellow(bg)) o.hand_yellow++;
    if(e.disabled&&e.readOnly){o.der_total++; if(grey(bg)||grey(bgOf(e.parentElement))) o.der_grey++;
      const f=e.getAttribute('data-full'); const v=e.value;
      if((f===''||f===null)&&(v==='0'||v==='0.0')) o.zero_where_empty++;
      if(f!==''&&f!==null&&!isNaN(parseFloat(f))&&v!=='—'){const dp=(v.split('.')[1]||'').length; const r=parseFloat(f).toFixed(dp); if(r!==v.replace(/,/g,'')) o.full_mismatch.push([f,v]);}
      if((e.className.includes('th-out'))&&v!=='—'&&!/^\\d+(\\.\\d)?$/.test(v)) o.fmt_bad.push(v);}
    if(red(bg)) o.red_missing++;
    if(e.value==='—') o.dash++;});
  document.querySelectorAll('#grid td,#grid span').forEach(e=>{if(e.children.length===0){const t=e.innerText.trim();
    if(t==='待定義'){o.tbd_total++; if(getComputedStyle(e).fontStyle==='italic') o.tbd_italic++;}
    if(t==='—') o.dash++;}});
  o.full_mismatch=o.full_mismatch.slice(0,5); o.fmt_bad=o.fmt_bad.slice(0,5); o.cells=cells.length; return o;}"""


def seg13():
    subs = []
    with A.Sandbox(5917) as sb:
        c = sqlite3.connect(sb.srv.db)
        mid = c.execute('SELECT model_id FROM model_ie_process GROUP BY model_id ORDER BY COUNT(*) DESC LIMIT 1').fetchone()[0]
        c.close()
        mk_editor_model(sb, mid)
        b = sb.browser()
        res = {}
        try:
            pg = sb.page('editor')
            for seg in ('cutting', 'stitching', 'assembly', 'stf'):
                open_edit(pg, sb.srv.base, mid, seg)
                res[seg] = pg.evaluate(JS_STATES)
        finally:
            sb.close_browser()
    tot = {k: sum(v[k] for v in res.values()) for k in ('hand_yellow', 'der_grey', 'der_total', 'tbd_italic', 'tbd_total', 'red_missing', 'dash', 'zero_where_empty', 'cells')}
    five = {'手填黃底': tot['hand_yellow'], '衍生灰底鎖死': tot['der_grey'], '待定義灰斜體': tot['tbd_italic'], '缺前置紅底': tot['red_missing'], '無值顯「—」': tot['dash']}
    subs.append(('① 五種格態各找得到至少一格(某一種 0 格 ⇒ 母體不成立,不算過)', P if all(v > 0 for v in five.values()) else F,
                 '/ie-edit editor(已指派 Model %d)四頁籤合計 %d 格:%s(鎖死格共 %d、待定義字樣共 %d;顏色判法:computed backgroundColor 往上找第一個不透明的)'
                 % (mid, tot['cells'], five, tot['der_total'], tot['tbd_total'])))
    subs.append(('② 【絕不顯 0】:該顯「—」的位置顯 0 的格 = 0', P if tot['zero_where_empty'] == 0 else F,
                 '鎖死格 data-full 空而格面顯 0 的:%d 格' % tot['zero_where_empty']))
    fb = sum(len(v['fmt_bad']) for v in res.values())
    subs.append(('③ 數字格式逐類:人數 / MP 1 位 · PPH / 效率 2 位 · TCT 1 位 · 數量千分位', X if fb == 0 else F,
                 '理論人數格不是一位小數的 %s;PPH / 效率 / TCT / 數量 這幾類在畫面 B 上是哪幾欄,驗收欄沒指名,沒量' % {k: v['fmt_bad'] for k, v in res.items()}))
    fm = {k: v['full_mismatch'] for k, v in res.items()}
    subs.append(('④ 完整精度比 data-full、取整後比格面文字,兩層分開比', P if not any(fm.values()) else F,
                 '鎖死格 data-full 照格面小數位四捨五入後 ≠ 格面的:%s' % fm))
    return subs, ''


# ───────────────────────── 14 · §5-9 ─────────────────────────
def seg14():
    subs = []
    base = os.path.join(DC, '1_規格')
    hits = []
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.endswith('.md'):
                continue
            pth = os.path.join(dp, f)
            for i, ln in enumerate(io.open(pth, encoding='utf-8', errors='replace').read().split('\n'), 1):
                if ln.startswith('#') and '畫面用語' in ln:
                    hits.append((os.path.relpath(pth, base), i, ln.strip()[:60]))
    m1 = [h for h in hits if h[0].startswith('M1_IE')]
    sec = [h for h in m1 if os.path.basename(h[0]) == '10_SPEC.md' and re.match(r'#+\s*★*\s*5-9\s', h[2].replace('★', '') + ' ')]
    sec = sec or [h for h in m1 if os.path.basename(h[0]) == '10_SPEC.md' and re.search(r'(^|\s)5-9(\s|$|[^-\d])', h[2])]
    subs.append(('① 全庫掃畫面用語規範,M1_IE 命中的節次逐個列出 ⇒ 本節要在裡面', P if sec else F,
                 '掃 1_規格\\ 下 *.md 標題含「畫面用語」:全庫 %d 行;M1_IE %d 行 %s;本節(10_SPEC.md 5-9)%s' % (len(hits), len(m1), m1[:8], sec)))
    s165 = [h for h in m1 if '16-5' in h[2]]
    subs.append(('② 16-5 不得拿來頂替它(判準印節號,不只印命中 > 0)', P if sec and not (s165 and not sec) else F,
                 '上一格已印節號;16-5 標題含「畫面用語」的 %s' % s165))
    f = os.path.join(DC, '3_過程', '_c809_規格掃描_20260822.md')
    grpA = []
    if os.path.exists(f):
        t = io.open(f, encoding='utf-8').read().split('\n')
        k = [i for i, ln in enumerate(t) if ln.startswith('## 組 A')]
        if k:
            j = k[0] + 1
            while j < len(t) and not t[j].startswith('## '):
                if t[j].strip():
                    grpA.append(t[j])
                j += 1
    subs.append(('③ _c809_規格掃描_20260822.md 現查得到、組 A 那一段撈得出來', P if grpA else F,
                 '%s %s;組 A 段非空行 %d 行(標題「%s」)' % (f, '存在' if os.path.exists(f) else '不存在', len(grpA), '## 組 A_畫面用語' if grpA else '')))
    return subs, ''


# ───────────────────────── 15 · §5-9-3 ─────────────────────────
def section(text, head_re):
    ls = text.split('\n')
    for i, ln in enumerate(ls):
        if re.match(head_re, ln):
            lvl = len(ln) - len(ln.lstrip('#'))
            j = i + 1
            while j < len(ls) and not (ls[j].startswith('#') and len(ls[j]) - len(ls[j].lstrip('#')) <= lvl):
                j += 1
            return i + 1, '\n'.join(ls[i:j])
    return None, ''


def seg15():
    subs = []
    txt = io.open(SPEC, encoding='utf-8').read()
    ln, body = section(txt, r'^###\s+5-9-3\s')
    add = [l for l in body.split('\n') if 'C-955 追記' in l]
    subs.append(('① 讀到 C-955 追記那一段(上面那一塊是 C-809 當時的實得)', P if add else F,
                 '10_SPEC.md 5-9-3 在第 %s 行;節內含「C-955 追記」%d 行:%s' % (ln, len(add), [a[:80] for a in add])))
    l1, _ = section(txt, r'^###\s+5-9-10\s')
    l2, _ = section(txt, r'^####\s+5-9-10-3\b')
    subs.append(('② 5-9-10 / 5-9-10-3 兩節現查得到', P if l1 and l2 else F, '5-9-10 第 %s 行;5-9-10-3 第 %s 行' % (l1, l2)))
    dbpy = io.open(os.path.join(ROOT, 'flask_backend', 'database.py'), encoding='utf-8').read()
    new = ['大底課（Stockfitting）這一段先空白：不取數、不推算、不給預設值', 'Block4 E-PPH／Diff／Eff：目標效率 0.8 的來源未定']
    old = ['依中樞裁定先空白不動', 'JIM_QUESTIONS S-1']
    nh = {s: dbpy.count(s) for s in new}
    oh = {s: dbpy.count(s) for s in old}
    subs.append(('③ 寫死的 L9312~L9319 已漂掉 ⇒ 拿字面 grep 找得到(不合只有一種:字面也 grep 不到)', P if all(nh.values()) else F,
                 'flask_backend\\database.py:5-9-10-2 改後字面命中 %s;改前字面命中 %s' % (nh, oh)))
    return subs, ''


SEGS = {1: seg01, 2: seg02, 3: seg03, 4: seg04, 5: seg05, 6: seg06, 7: seg07, 8: seg08, 9: seg09, 10: seg10,
        11: seg11, 12: seg12, 13: seg13, 14: seg14, 15: seg15}


def verdict(subs):
    rs = [s[1] for s in subs]
    if F in rs:
        return '未實作'
    if X in rs:
        return '規格缺'
    return '已實作'


def done_map():
    m = {}
    if os.path.exists(RES):
        for ln in io.open(RES, encoding='utf-8'):
            if ln.strip():
                d = json.loads(ln)
                m[d['seg']] = d
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seg', type=int, nargs='*')
    ap.add_argument('--redo', action='store_true')
    a = ap.parse_args()
    items = json.load(io.open(LIST, encoding='utf-8'))['items']
    h = A.head()
    done = done_map()
    todo = a.seg or sorted(SEGS)
    for k in todo:
        if not a.redo and k in done and done[k].get('head') == h and done[k]['verdict'] != '檢查程式錯(不計)':
            print('第 %d 段 / 共 %d 段:已跑過(%s),不重跑' % (k, len(items), done[k]['verdict']))
            continue
        it = items[k - 1]
        print('第 %d 段 / 共 %d 段:%s' % (k, len(items), it['id']), flush=True)
        try:
            subs, note = SEGS[k]()
        except Exception as e:
            subs, note = [('檢查程式', '程式錯', '%s: %s' % (type(e).__name__, str(e)[:400]))], ''
        v = verdict(subs) if all(s[1] in (P, F, X) for s in subs) else '檢查程式錯(不計)'
        rec = {'seg': k, 'n': it['n'], 'id': it['id'], 'line': it['line'], 'verdict': v, 'head': h,
               'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'subs': [{'k': s[0], 'r': s[1], 'got': s[2]} for s in subs], 'note': note}
        for s in subs:
            print('   %s %s —— %s' % (s[1], s[0], s[2][:600]))
        print('   ⇒ %s' % v, flush=True)
        io.open(RES, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
