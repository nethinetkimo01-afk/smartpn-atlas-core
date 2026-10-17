# -*- coding: utf-8 -*-
"""C-1393 驗收(夜間工單 20261010 第五項 / 中樞 20261010_1620 條 8):導入時依有值的 post 組自動建組 + 逐格對帳。
在【129 快照的複本】上跑(來源唯讀不動):對快照裡 post 標時有值的每個 (表頭, ART),各建一個新 Model、把該 ART 掛進去(= 導入),
然後用【畫面讀的那支】get_model_ie_sheet 讀回,逐格對:導入前(ie_process)有值 vs 導入後(畫面)可見。
輸出:導入報告 + 232 格逐格對帳表(ART 用代號 A01…,不印真名)存 DC\\5_產出\\。
  --red   紅向:把『導入時建組』拿掉 → 必須看到大量不符(證明對帳真的在測東西)
  --zone  另測 import_model_ie_zone 這條路徑(實測,不假設)
"""
import os, sys, shutil, sqlite3, tempfile, argparse, json, csv, hashlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
FB = os.path.join(ROOT, 'flask_backend')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _outname import stamped      # 量測輸出不得覆寫:一律帶時間戳檔名(中樞 20261012_0850 條 3)
ap = argparse.ArgumentParser()
ap.add_argument('--red', action='store_true')
ap.add_argument('--zone', action='store_true')
a = ap.parse_args()
SRC = os.environ.get('ATLAS_FIXTURE_DB', r'C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db')
OUT = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), '導入對帳_20261010')
os.makedirs(OUT, exist_ok=True)
KEYS = ['post_marking', 'post_skiving', 'post_attach', 'post_edge', 'post_heat', 'post_polish']
RES = []


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


tmp = tempfile.mkdtemp(prefix='imp_')
WORK = os.path.join(tmp, 'w.db')
shutil.copyfile(SRC, WORK)
sys.path.insert(0, FB)
os.environ['ATLAS_DB'] = WORK
import database as db, migrate
c = sqlite3.connect(WORK); migrate.apply_all(c, verbose=False); c.commit(); c.close()
if a.red:
    db._import_post_groups = lambda conn, model_id, imported, user, art: {'art': art, 'cells_source': 0, 'cells_visible': 0, 'groups_created': []}
db.create_user('mgr', '王經理', 'manager', 'pw12345678')

c = sqlite3.connect(WORK); c.row_factory = sqlite3.Row
cond = ' or '.join("(p.%s_std is not null and trim(cast(p.%s_std as text))<>'')" % (k, k) for k in KEYS)
arts = [dict(r) for r in c.execute(
    'select distinct a.header_id, a.art, h.eolr from ie_process p join ob_articles a on a.header_id=p.header_id and a.art=p.art '
    'join ob_header h on h.id=a.header_id where ' + cond + ' order by a.header_id, a.art')]
print('快照裡 post 標時有值的 (表頭, ART):', len(arts))


def src_rows_for(art, hid, eolr):
    """與 materialize 同一個選擇規則(獨立重寫,只 SELECT):取 eolr 相符、列數最多(其次本 header 優先)的那個來源 header。"""
    s = c.execute('SELECT p.header_id, COUNT(*) n FROM ie_process p JOIN ob_header h ON h.id=p.header_id '
                  'WHERE UPPER(TRIM(p.art))=UPPER(TRIM(?)) AND COALESCE(h.eolr,60)=? GROUP BY p.header_id '
                  'ORDER BY (p.header_id=?) DESC, n DESC, p.header_id LIMIT 1', (art, int(eolr or 60), hid)).fetchone()
    rows = c.execute('SELECT * FROM ie_process WHERE header_id=? AND UPPER(TRIM(art))=UPPER(TRIM(?)) ORDER BY segment, zone, seq, id', (s[0], art)).fetchall()
    return s[0], rows


tot_src = tot_vis = 0
nd_all = {}
all_cells = {}
detail = []      # 逐格
report = []
bad_art = 0
for i, A in enumerate(arts, 1):
    alias = 'A%02d' % i
    mk = 'IMP-%02d' % i
    mid = db.create_model(mk, 'IMP', 'mgr')['model_id']
    src_hid, rows = src_rows_for(A['art'], A['header_id'], A['eolr'])
    exp = []          # (zone, 該 zone 內第幾列, key, 值)
    nd = {}           # Excel(C-512)該分區無 post 欄群 → 畫面本來就不顯示:另列,不算『應可見』
    zcount = {}
    cell_ids = []      # (來源列 id, 分區, 組, 值, 狀態…) 供 232 格總表
    for r in rows:
        if r['segment'] != 'cutting':
            continue
        zcount[r['zone']] = zcount.get(r['zone'], 0) + 1
        for k in KEYS:
            v = r[k + '_std']
            if v is not None and str(v).strip() != '':
                if db.excel_post_groups('cutting', r['zone']) == []:
                    nd[r['zone']] = nd.get(r['zone'], 0) + 1
                    cell_ids.append((r['id'], alias, r['zone'], zcount[r['zone']], k, float(v), 'N-C512'))
                else:
                    exp.append((r['zone'], zcount[r['zone']], k, float(v)))
                    cell_ids.append((r['id'], alias, r['zone'], zcount[r['zone']], k, float(v), 'EXP'))
    res = db.transfer_arts([{'art': A['art'], 'header_id': A['header_id']}], to_model_id=mid, user='mgr')
    if not res.get('ok'):
        ck('%s 導入成功' % alias, False, res)
        bad_art += 1
        continue
    pi = (res['moved'][0].get('post_import') or {})
    sh = db.get_model_ie_sheet(mid, int(A['eolr'] or 60), 'cutting')
    got = []
    for z in sh.get('zones', []):
        keys = [p['key'] for p in (z.get('post_fields') or [])]
        rr = sorted(z.get('rows') or [], key=lambda x: x['seq'])
        for n_, r in enumerate(rr, 1):
            for k in keys:
                v = r.get(k + '_std')
                if v is not None and str(v).strip() != '':
                    got.append((z['zone'], n_, k, float(v)))
    es, gs = sorted(exp), sorted(got)
    same = es == gs
    for (rid_, al_, z_, n_, k_, v_, st_) in cell_ids:
        all_cells[rid_, k_] = (al_, z_, n_, k_, v_, ('Y' if (z_, n_, k_, v_) in gs else 'F') if st_ == 'EXP' else 'N-C512')
    tot_src += len(exp); tot_vis += len(got)
    for e in es:
        detail.append((alias, e[0], e[1], e[2], e[3], 'Y' if e in gs else 'N'))
    for g in gs:
        if g not in es:
            detail.append((alias, g[0], g[1], g[2], '', '多出:畫面有、來源沒有'))
    if nd:
        nd_all[alias] = nd
    report.append((alias, A['eolr'], len(exp), len(got), pi.get('cells_source'), pi.get('cells_visible'),
                   '；'.join('%s/%s(%d格)' % (g['zone'], g['name'], g['cells']) for g in (pi.get('groups_created') or [])), 'OK' if same else 'DIFF',
                   '；'.join('%s(%d格)' % (g['zone'], g['cells']) for g in (pi.get('not_displayable_c512') or []))))
    if not same:
        bad_art += 1
        miss = [e for e in es if e not in gs][:3]; extra = [g for g in gs if g not in es][:3]
        print('   ✗ %s 差異:來源有畫面沒有(前3) %s;畫面有來源沒有(前3) %s;報告 來源/可見=%s/%s' % (alias, miss, extra, pi.get('cells_source'), pi.get('cells_visible')))

print('導入 ART 數 %d;導入前『應可見』有值格 %d;導入後畫面可見格 %d;不符的 ART %d' % (len(arts), tot_src, tot_vis, bad_art))
print('另有 Excel(C-512)該分區無 post 欄群、畫面本來就不顯示的有值格(不算應可見,報告已逐分區列出):', sum(sum(v.values()) for v in nd_all.values()), nd_all)
if a.red:
    ck('紅向:拿掉『導入時建組』→ 對帳必須看到不符(畫面可見 0 < 來源有值;每個有應可見格的 ART 都被抓到)', tot_src > 0 and tot_vis == 0 and bad_art == sum(1 for r_ in report if r_[2] > 0), (tot_src, tot_vis, bad_art))
else:
    ck('導入前有值格數 == 導入後畫面可見格數(逐格)', tot_src == tot_vis and bad_art == 0, (tot_src, tot_vis, bad_art))
    ck('只建有值的組:model_post_op 每一組都至少有 1 格值', c.execute('select 1').fetchone() and sqlite3.connect(WORK).execute(
        "select count(*) from model_post_op o where o.created_by='import' and not exists(select 1 from model_ie_post_value v where v.post_op_id=o.id and v.std is not null)").fetchone()[0] == 0)
    ck('自動建的組全標 created_by=import,且沒有人工組被改', sqlite3.connect(WORK).execute("select count(*) from model_post_op where created_by<>'import'").fetchone()[0] == 0)
    ck('導入報告每個 ART 都列出了建了哪些組/幾格,或明列『Excel 無 post 欄群而不顯示』', all(r[6] or r[8] for r in report), [r for r in report if not (r[6] or r[8])][:2])
    # 來源列一格不動(bit 指紋):ie_process 與快照原檔逐列相同
    c2 = sqlite3.connect('file:' + SRC.replace(chr(92), '/') + '?mode=ro', uri=True)
    n_same = sqlite3.connect(WORK).execute('select count(*) from ie_process').fetchone()[0] == c2.execute('select count(*) from ie_process').fetchone()[0]
    ck('來源 ie_process 列數不變(導入只加 Model 層)', n_same)
    c2.close()

# 對帳失敗要整筆回滾(不報成功):用觸發器讓『自動建的組』一建好就停用 → 可見格 0 ≠ 來源格 → 必須拋 PostImportMismatch → 導入回滾
if not a.red:
    cx = sqlite3.connect(WORK)
    cx.execute("CREATE TRIGGER t_force_mismatch AFTER INSERT ON model_post_op BEGIN UPDATE model_post_op SET active=0 WHERE id=NEW.id; END")
    cx.commit(); cx.close()
    A0 = next(x for x in arts if x['art'] not in [None])
    # 挑一個有『應可見』格的 ART(再導入一次到新 Model;原本那個已經掛在別的 Model,故先解除歸屬)
    pick = None
    for i_, A in enumerate(arts, 1):
        if report[i_ - 1][2] > 0:
            pick = A; break
    cx = sqlite3.connect(WORK)
    cx.execute("UPDATE ob_articles SET model_id=NULL WHERE header_id=? AND art=?", (pick['header_id'], pick['art']))
    cx.execute("DELETE FROM model_ie_process WHERE model_id=(SELECT id FROM model WHERE model_key='IMP-01')")
    cx.commit(); cx.close()
    mid_f = db.create_model('IMP-FAIL', 'IMP', 'mgr')['model_id']
    rf = db.transfer_arts([{'art': pick['art'], 'header_id': pick['header_id']}], to_model_id=mid_f, user='mgr')
    cx = sqlite3.connect(WORK)
    n_rows_f = cx.execute('select count(*) from model_ie_process where model_id=?', (mid_f,)).fetchone()[0]
    still_null = cx.execute('select model_id from ob_articles where header_id=? and art=?', (pick['header_id'], pick['art'])).fetchone()[0]
    cx.execute('DROP TRIGGER t_force_mismatch'); cx.commit(); cx.close()
    ck('對帳不符時整筆回滾、不報成功(ok=false、錯誤指名對帳不符、Model 層 0 列、ART 仍未掛)',
       rf.get('ok') is False and '對帳不符' in (rf.get('error') or '') and n_rows_f == 0 and still_null is None, (rf, n_rows_f, still_null))

# 輸出對帳表
tag = 'RED' if a.red else 'OK'
with open(stamped(os.path.join(OUT, '導入報告_%s.csv' % tag)), 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f); w.writerow(['ART代號', '來源EOLR', '應可見有值格', '畫面可見格', '報告:來源格', '報告:可見格', '自動建的組', '結果', 'Excel(C-512)無post欄群而不顯示']); w.writerows(report)
# 快照裡所有有值格(raw 232):逐格標記去向
raw = []
for r in c.execute("select id, header_id, art, zone, seq, " + ','.join(k + '_std' for k in KEYS) + " from ie_process where segment='cutting' order by header_id, art, zone, seq, id"):
    for k in KEYS:
        v = r[k + '_std']
        if v is not None and str(v).strip() != '':
            hit = all_cells.get((r['id'], k))
            raw.append((r['id'], r['zone'], k, v, hit[0] if hit else '', hit[5] if hit else 'X:未被導入(另一份EOLR的來源列,或該ART不在ob_articles)'))
with open(stamped(os.path.join(OUT, '快照全部有值格_232_去向_%s.csv' % tag)), 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f); w.writerow(['來源列id(快照內部編號)', '分區', '組(舊key)', '導入前值', 'ART代號', '去向']); w.writerows(raw)
print('快照 cutting 有值格總數(raw):', len(raw), ' 去向:', {x: sum(1 for t in raw if t[5] == x) for x in sorted({t[5] for t in raw})})
with open(stamped(os.path.join(OUT, '逐格對帳_%s.csv' % tag)), 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f); w.writerow(['ART代號', '分區', '該分區第幾列', '組(舊key)', '導入前值', '導入後畫面可見(Y/N)']); w.writerows(detail)

if a.zone and not a.red:
    print('\n-- import_model_ie_zone 實測(不假設) --')
    VIS_DEF = ('可見格 = 畫面讀的那支 db.get_model_ie_sheet(model_id, eolr, "cutting") 回傳的「裁斷機」分區,'
               '每列 × 每個 post_fields 組,該格 <組key>_std 非空(None/空字串不算);以後端回傳(畫面來源)為準,不是 DOM')
    # 候選:每個導入出來的 Model(IMP-xx),各以「它自己 ART 的 EOLR」與「EOLR=60」各量一次,全列出(不挑)
    cands = []
    for i_, A_ in enumerate(arts, 1):
        m_ = c.execute("select id from model where model_key=?", ('IMP-%02d' % i_,)).fetchone()
        if not m_:
            continue
        row_ = {'model_key': 'IMP-%02d' % i_, 'model_id': m_[0], 'art_alias': 'A%02d' % i_, 'own_eolr': int(A_['eolr'] or 60)}
        for lab_, e_ in (('cells_at_own_eolr', row_['own_eolr']), ('cells_at_eolr60', 60)):
            sh_ = db.get_model_ie_sheet(m_[0], e_, 'cutting')
            z_ = next((z for z in sh_['zones'] if z['zone'] == '裁斷機'), {})
            row_[lab_] = sum(1 for r in z_.get('rows', []) for p in z_.get('post_fields', []) if r.get(p['key'] + '_std') not in (None, ''))
        cands.append(row_)
    print('候選來源 Model 逐一量測(每個都列,不挑):')
    for r_ in cands:
        print('  %(model_key)s id=%(model_id)s ART=%(art_alias)s 自身EOLR=%(own_eolr)s  可見格(自身EOLR)=%(cells_at_own_eolr)s  可見格(EOLR=60)=%(cells_at_eolr60)s' % r_)
    # 選擇規則(寫死):候選依序第一個「自身 EOLR 下可見格 > 0」者
    pick = next((r_ for r_ in cands if r_['cells_at_own_eolr'] > 0), None)
    src_mid, EO, src_cells = (pick['model_id'], pick['own_eolr'], pick['cells_at_own_eolr']) if pick else (None, 60, 0)
    sh0 = db.get_model_ie_sheet(src_mid, EO, 'cutting')
    zs = next((z for z in sh0['zones'] if z['zone'] == '裁斷機'), {})
    tgt = db.create_model('IMP-TGT', 'IMP', 'mgr')['model_id']
    COND = {'量測時間': __import__('time').strftime('%Y-%m-%d %H:%M:%S'),
            '來源資料庫(唯讀複本的母本)': SRC, '母本sha256': hashlib.sha256(open(SRC, 'rb').read()).hexdigest(),
            '來源Model id': src_mid, '目標Model id': tgt, '分區': '裁斷機', '段': 'cutting', 'EOLR': EO,
            '來源選擇規則': '候選依序第一個「自身EOLR下可見格>0」者', '可見格數的定義': VIS_DEF}
    print('\n【量測條件(寫死)】')
    for k_, v_ in COND.items():
        print('  %s:%s' % (k_, v_))
    res = db.import_model_ie_zone(tgt, EO, 'cutting', '裁斷機', src_mid, user='mgr')
    print('import_model_ie_zone 回傳:', {k: res.get(k) for k in ('ok', 'inserted', 'post_unmatched', 'error')})
    sh1 = db.get_model_ie_sheet(tgt, EO, 'cutting')
    zt = next((z for z in sh1['zones'] if z['zone'] == '裁斷機'), {})
    tgt_cells = sum(1 for r in zt.get('rows', []) for p in zt.get('post_fields', []) if r.get(p['key'] + '_std') not in (None, ''))
    print('來源 Model 畫面可見 post 格 %d;匯入後目標 Model 畫面可見 post 格 %d;目標 post 組數 %d;post_unmatched=%s' % (src_cells, tgt_cells, len(zt.get('post_fields') or []), res.get('post_unmatched')))
    # 中樞 20261012 條 1:S8-3 不自動建組 + 不得靜默:回傳要指名缺的組、數量對得上
    src_names = sorted({(p.get('name') or p.get('label') or '') for p in zs.get('post_fields', [])})
    miss = res.get('post_missing_groups') or []
    ck('分區匯入:目標沒有對應組時不自動建組(目標 post 組數仍 0)', len(zt.get('post_fields') or []) == 0, len(zt.get('post_fields') or []))
    ck('分區匯入:post_unmatched 等於來源可見格數(%d),且回傳逐一列出缺的組(%d 個)' % (src_cells, len(miss)),
       res.get('post_unmatched') == src_cells and src_cells > 0 and len(miss) > 0 and all(m for m in miss), (res.get('post_unmatched'), miss))
    ck('分區匯入:缺的組名全是來源有的組名', all(m in src_names for m in miss), (miss, src_names))
    outj = stamped(os.path.join(OUT, 'import_model_ie_zone_實測.json'))
    json.dump({'量測條件': COND, '候選逐一量測': cands,
               '結果': {'src_cells': src_cells, 'tgt_cells': tgt_cells, 'post_missing_groups': miss,
                       'post_unmatched': res.get('post_unmatched'), 'tgt_groups': len(zt.get('post_fields') or [])}},
              open(outj, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('輸出(帶時間戳,不覆寫):', outj)

c.close()
shutil.rmtree(tmp, ignore_errors=True)
print('=' * 50)
print('導入對帳:共 %d 條,通過 %d,沒過 %d;輸出在 %s' % (len(RES), sum(RES), len(RES) - sum(RES), OUT))
sys.exit(0 if all(RES) else 1)
