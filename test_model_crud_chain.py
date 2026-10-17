# -*- coding: utf-8 -*-
"""test_model_crud_chain.py — Model 的 CRUD 全鏈硬關卡驗收（中樞鐵律 2026-07-27）。

★中樞鐵律：任何會 新增/讀取/編輯/刪除 資料的功能，發佈前四腿必驗 end-to-end：
   新增 → 出現於列表 → 可被其他功能使用 → 可編輯 → 可刪除 → 刪後確實消失不留殘影；每腿附紅向。
   缺任一腿＝不發。本檔即 Model 的該驗收（先前 Model 車只驗移轉，漏驗新增→列表→被搬入→改→刪）。

兩部分：
  A. API + 直讀 DB：四腿 + 紅向 + 資料零損失（ie_process 全表指紋不變）
  B. 前端 playwright 真點：Model 管理 modal 新增即現 / 改名 / 刪除；ART chip 搬運；零 pageerror

環境（隔離）：serve_sandbox_layout.py → http://127.0.0.1:5401（me129_sandbox.db 拋棄式複本、env=test）。
用法：LAYOUT_BASE=http://127.0.0.1:5401 python test_model_crud_chain.py
"""
import os, sys, io, json, tempfile, sqlite3, urllib.request, urllib.error, http.cookiejar
try: sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
except Exception: pass

BASE = os.environ.get('LAYOUT_BASE', 'http://127.0.0.1:5401')
# 2026-10-17 紅向框架改造:複本檔名跟著埠走(serve_sandbox_layout 的複本就是 layout_sandbox_<port>.db),
#   原本寫死 5401,換埠隔離跑時會讀錯庫;可用 LAYOUT_DB 覆寫。
DB = os.environ.get('LAYOUT_DB') or os.path.join(tempfile.gettempdir(), 'layout_sandbox_%s.db' % BASE.rstrip('/').rsplit(':', 1)[-1])
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
def red(nm, tgt, base_rows, red_rows, mech=None):
    """base_rows / red_rows:[(fid, ok, got)],got = 產品行為的實際值(API 回應 / 庫裡的值 / 畫面 DOM)。"""
    v = RF.judge(nm, tgt, RF.observations(base_rows), red_rows, mech)
    VERDICTS.append(v); print('  ' + v.line())
    return v
R = []
def rec(n, ok, d=''):
    R.append((n, bool(ok))); print(f"  {'[OK]' if ok else '[RED]'} {n}" + (f"　— {d}" if d else '')); return bool(ok)

cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
def call(path, data=None, method=None):
    url = BASE + path
    m = method or ('POST' if data is not None else 'GET')
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers={'Content-Type': 'application/json'}, method=m)
    try:
        r = op.open(req, timeout=15); raw = r.read().decode(errors='replace')
        try: return r.status, json.loads(raw or '{}')
        except Exception: return r.status, {'_raw': raw[:80]}
    except urllib.error.HTTPError as e:
        raw = e.read().decode(errors='replace')
        try: return e.code, json.loads(raw or '{}')
        except Exception: return e.code, {'_err': raw[:150]}

# ★2026-10-14 中樞裁示:建/改/刪 Model 只有 manager(D-5,admin 不可)⇒ 本檔改用 manager 登入,不再用 admin(jim)。
#   manager 帳號只建在【拋棄式複本】(layout_sandbox_<port>.db,每次啟動重抄)裡當夾具,不碰來源庫、不碰任何正式環境。
MGR_USER, MGR_PW = 'crudmgr', 'Crud-Mgr-2026x'
def ensure_manager():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    import database as _db
    _db.DB_PATH = DB
    if not dbq('SELECT 1 FROM sys_users WHERE username=?', (MGR_USER,)):
        assert _db.create_user(MGR_USER, 'CRUD manager', 'manager', MGR_PW).get('ok')
    c = sqlite3.connect(DB); c.execute('UPDATE sys_users SET must_change_password=0 WHERE username=?', (MGR_USER,)); c.commit(); c.close()

def dbq(sql, args=()):
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    try: return c.execute(sql, args).fetchall()
    finally: c.close()
def fp():
    r = dbq("SELECT COUNT(*) n, ROUND(COALESCE(SUM(standard_time),0),4) s FROM ie_process")[0]
    return (r['n'], r['s'])

def models_has(key):
    st, r = call('/api/models')
    return any(m.get('model_key') == key for m in (r.get('models') or [])), r.get('models') or []

def api_part():
    print('='*74); print('A. Model CRUD 全鏈（API + 直讀 DB）'); print('='*74)
    ensure_manager()
    call('/login'); st, _ = call('/api/login', {'username': MGR_USER, 'password': MGR_PW})
    # 基線快照（期望值＝操作前在**同一拋棄式複本**上實測；來源庫 me129_sandbox.db 在 repo 外 D:\smartpn-secrets\sandbox）
    def cnt(t): return dbq('SELECT COUNT(*) c FROM %s' % t)[0]['c']
    fp0 = fp(); oa0 = cnt('ob_articles'); md0 = cnt('model')
    print(f'  基線快照：ie_process(列數={fp0[0]},Σstd={fp0[1]})　ob_articles 列數={oa0}　model 列數={md0}')
    K1 = 'CRUD%d' % (os.getpid() % 100000); K1b = K1 + 'R'

    # 1) CREATE —— 實跑前後轉換（before：key 不在庫 → after：在庫）＝create 是那個翻轉
    before_create = bool(dbq('SELECT 1 FROM model WHERE model_key=?', (K1,)))
    st, r = call('/api/model/create', {'model_key': K1, 'display_name': '車測CRUD'})
    mid = r.get('model_id')
    rec('【新增】create → ok 且回 model_id', r.get('ok') and mid, f'model_id={mid}')
    after_create = bool(dbq('SELECT 1 FROM model WHERE id=?', (mid,)))
    # 紅向框架(壞輸入式):檢查器「key 在庫」對建立後(正向)vs 建立前(= create 沒做事的狀態)的實際查詢結果
    v = red('紅向【新增】前後轉換', 'in_db', [('in_db', after_create, after_create)], [('in_db', before_create, before_create)])
    rec('★紅向【新增】前後轉換：建立前庫查無此 key、建立後在庫（create 是翻轉本體，非恆有），框架判有效',
        (not before_create) and after_create and v.counted, f'前={before_create} 後={after_create} {v.state}')
    # 紅向：重複 key 被拒
    st, rd = call('/api/model/create', {'model_key': K1})
    v = red('紅向【新增】重複 key', 'create_ok', [('create_ok', bool(r.get('ok')), (r.get('ok'), r.get('error')))],
            [('create_ok', bool(rd.get('ok')), (rd.get('ok'), rd.get('error')))])
    rec('★紅向【新增】重複 key 被拒（非靜默成功），框架判有效', not rd.get('ok') and '存在' in str(rd.get('error', '')) and v.counted, f'{rd.get("error")} {v.state}')

    # 2) READ / 新增即現
    has, models = models_has(K1)
    rec('【列表】新增即現：/api/models 立刻含新 Model', has, f'models={len(models)}')

    # 3) USABLE（可被其他功能使用：搬運目標）＋差分紅向（控制組 ART 不受影響）
    rows2 = dbq("SELECT art, header_id, model_id FROM ob_articles WHERE art!='' LIMIT 2")
    src = rows2[0]; ctrl = rows2[1]; hid = src['header_id']
    ctrl_before = dbq('SELECT model_id FROM ob_articles WHERE art=? AND header_id=?', (ctrl['art'], ctrl['header_id']))[0]['model_id']
    st, rt = call('/api/ie/transfer_art', {'items': [{'art': src['art'], 'header_id': hid}], 'to_model_id': mid})
    rec('【被使用】現有 ART 可搬入新 Model（transfer ok）', rt.get('ok') and rt.get('count') == 1, f'{[dict(m, art="[ART遮罩]") for m in (rt.get("moved") or [])]}')   # 真 ART 不印出
    after = dbq('SELECT model_id FROM ob_articles WHERE art=? AND header_id=?', (src['art'], hid))[0]['model_id']
    rec('【被使用-DB】ob_articles.model_id 已指向新 Model', after == mid, f'{after} vs {mid}')
    # ★紅向（差分）：只有被搬的那顆變了，控制組 ART 的歸屬**未被波及**（證搬運是針對性的、非全表亂改）
    ctrl_after = dbq('SELECT model_id FROM ob_articles WHERE art=? AND header_id=?', (ctrl['art'], ctrl['header_id']))[0]['model_id']
    # 紅向(D 隊修)在 api_part 檔尾:用壞版 transfer_arts(UPDATE 少了 art/header 限定 = 全表改)重演搬運,
    #   同一條「控制組歸屬不變」判準再判一次。這裡先記正向觀測值。
    CTRL_POS[:] = [('ctrl', ctrl_after == ctrl_before, ctrl_after)]
    CTRL_CTX.update(src=src, ctrl=ctrl, ctrl_before=ctrl_before)
    rec('【被使用】控制組 ART 歸屬未受影響（搬運針對性，非全表改）', ctrl_after == ctrl_before, f'control {ctrl_before}→{ctrl_after}')

    # 4) EDIT（改名）
    # 前態（改名前）：列表有舊 key K1、無新 key K1b
    pre_old, _ = models_has(K1); pre_new, _ = models_has(K1b)
    st, re_ = call(f'/api/model/{mid}', {'model_key': K1b, 'display_name': '車測CRUD改'}, method='PUT')
    rec('【編輯】rename → ok 且新 key 生效', re_.get('ok') and re_.get('model_key') == K1b, f'{re_}')
    has_b, _ = models_has(K1b)
    has_old, _ = models_has(K1)
    rec('【編輯-列表】列表反映改名後的 key', has_b, f'K1b={K1b}')
    # ★紅向【編輯】實跑前後轉換：改名前(舊在/新無)→改名後(舊消失/新出現)。若 rename 是 no-op，舊 key 會殘留、新 key 不出現 → 紅。
    v = red('紅向【編輯】前後轉換', 'renamed', [('renamed', has_b and not has_old, (has_old, has_b))],
            [('renamed', pre_new and not pre_old, (pre_old, pre_new))])
    rec('★紅向【編輯】前後轉換：改名前舊key在·新key無 → 改名後舊key消失·新key出現，框架判有效',
        pre_old and (not pre_new) and has_b and (not has_old) and v.counted,
        f'前(舊={pre_old},新={pre_new}) 後(舊={has_old},新={has_b}) {v.state}')
    # 紅向：改成別的已存在 key → 撞名拒收
    _o = dbq("SELECT model_key FROM model WHERE id!=? AND model_key!='' LIMIT 1", (mid,))
    if not _o:   # 2026-10-14:沙盒複本裡沒有第二個有 key 的 Model(M061 後 key 多為空)⇒ 夾具自己建一個
        call('/api/model/create', {'model_key': K1 + 'X', 'display_name': '撞名對象'})
        _o = dbq("SELECT model_key FROM model WHERE id!=? AND model_key!='' LIMIT 1", (mid,))
    other = _o[0]['model_key']
    st, rc = call(f'/api/model/{mid}', {'model_key': other}, method='PUT')
    v = red('紅向【編輯】撞名', 'rename_ok', [('rename_ok', bool(re_.get('ok')), (re_.get('ok'), re_.get('error')))],
            [('rename_ok', bool(rc.get('ok')), (rc.get('ok'), rc.get('error')))])
    rec('★紅向【編輯】撞名（改成已存在 key）被拒，框架判有效', not rc.get('ok') and '存在' in str(rc.get('error', '')) and v.counted, f'{rc.get("error")} {v.state}')

    # 5) DELETE — 紅向：有 ART 歸屬時不可刪
    st, rdel1 = call(f'/api/model/{mid}', method='DELETE')
    rec('★紅向【刪除】有 ART 歸屬時被擋（指名筆數，避免懸空歸屬）',
        not rdel1.get('ok') and rdel1.get('art_count') == 1, f'{rdel1.get("error")}')   # 框架判定在空 Model 刪除(正向基準)之後
    # 先把 ART 搬走（解除歸屬），再刪
    call('/api/ie/transfer_art', {'items': [{'art': src['art'], 'header_id': hid}], 'to_model_id': None})
    # 刪前記一個「手足」Model（不該被這次刪除波及）＋前態（目標仍在庫、手足仍在庫）
    sib = dbq("SELECT id, model_key FROM model WHERE id!=? LIMIT 1", (mid,))[0]
    pre_del_target = bool(dbq('SELECT 1 FROM model WHERE id=?', (mid,)))
    pre_del_sib = bool(dbq('SELECT 1 FROM model WHERE id=?', (sib['id'],)))
    st, rdel2 = call(f'/api/model/{mid}', method='DELETE')
    rec('【刪除】空 Model 刪得掉 → ok', rdel2.get('ok') and rdel2.get('deleted_id') == mid, f'{rdel2}')
    v = red('紅向【刪除】有 ART 歸屬', 'delete_ok', [('delete_ok', bool(rdel2.get('ok')), (rdel2.get('ok'), rdel2.get('art_count')))],
            [('delete_ok', bool(rdel1.get('ok')), (rdel1.get('ok'), rdel1.get('art_count')))])
    rec('★紅向【刪除】有 ART 歸屬時被擋 → 框架判有效', v.counted, v.state)
    # 刪後不留殘影：列表 + DB 皆無
    has_after, _ = models_has(K1b)
    in_db_after = bool(dbq('SELECT 1 FROM model WHERE id=?', (mid,)))
    rec('【刪除-消失】刪後列表 + DB 皆查無此 Model（不留殘影）', (not has_after) and (not in_db_after),
        f'列表含={has_after} DB含={in_db_after}')
    # ★紅向【刪除】實跑前後轉換：刪前目標在庫→刪後目標消失；且手足全程在庫（若 DELETE 少 WHERE 會全清→手足消失→紅）
    sib_alive = bool(dbq('SELECT 1 FROM model WHERE id=?', (sib['id'],)))
    v = red('紅向【刪除】前後轉換', 'gone', [('gone', not in_db_after, in_db_after)], [('gone', not pre_del_target, pre_del_target)])
    rec('★紅向【刪除】前後轉換：刪前目標在·刪後目標消失，手足全程存活（證針對性非全清），框架判有效',
        pre_del_target and (not in_db_after) and pre_del_sib and sib_alive and v.counted,
        f'目標(前={pre_del_target},後={in_db_after}) 手足(前={pre_del_sib},後={sib_alive})')

    # 6) 資料零損失 —— 驗**本批真正變動的表**（不是碰不到的替身）：
    #   ★期望值＝操作前在同一拋棄式複本上實測的快照（oa0/md0/fp0，每次跑重量，非寫死；來源庫 me129_sandbox.db 在 repo 外）。
    oa1 = cnt('ob_articles'); md1 = cnt('model'); fp1 = fp()
    # (a) ob_articles：transfer/rename/delete 全程**不新增不刪 ART**，只改 model_id → 列數必恆等（少一列或多一列＝紅）
    rec('【零損失-ob_articles】ART 列數全程不變（transfer 只改 model_id 不增刪 ART）',
        oa1 == oa0, f'期望(前)={oa0} 實得(後)={oa1}')
    # (b) model：本批淨動＝建立 1 顆、刪除 1 顆 → 計數對帳回到基線（若 delete 誤刪多顆/沒刪→紅）
    rec('【零損失-model】model 計數對帳＝基線＋建立−刪除（1 建 1 刪，淨 0）',
        md1 == md0 + 1 - 1, f'期望={md0}（{md0}+1−1）實得={md1}')
    # (c) ie_process（次要，結構上本批碰不到，但仍量以防誤動）：全表指紋恆等
    rec('【零損失-ie_process】全表指紋不變（次要防線，任何誤動即紅）', fp1 == fp0, f'期望={fp0} 實得={fp1}')
    # 且被搬過的 ART 已回到未歸屬（我們解除了）＝無殘影
    back = dbq('SELECT model_id FROM ob_articles WHERE art=? AND header_id=?', (src['art'], hid))[0]['model_id']
    rec('【收尾】測試用 ART 已還原為未歸屬（不污染沙盒歸屬）', back is None, f'model_id={back}')
    red_ctrl_leg(sib['id'])


CTRL_POS, CTRL_CTX = [], {}


def red_ctrl_leg(target_id):
    """紅向【被使用】控制組(D 隊修):破壞打在產品碼 —— 取 database.transfer_arts 原始碼,RF.replace_once 把
    「UPDATE ob_articles SET model_id=? WHERE art=? AND header_id=?」改成不帶 WHERE(全表改),在 database 命名空間
    exec 出壞版,行程內對同一拋棄式複本搬同一顆 src ART,讀控制組歸屬;跑完把 ob_articles.model_id 逐列還原(先快照)。"""
    import inspect
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
    import database as _db
    _db.DB_PATH = DB
    src, ctrl, cb = CTRL_CTX['src'], CTRL_CTX['ctrl'], CTRL_CTX['ctrl_before']
    snap = [(r['rid'], r['model_id']) for r in dbq('SELECT rowid AS rid, model_id FROM ob_articles ORDER BY rowid')]
    mech, red_rows = None, []
    try:
        s = RF.replace_once(inspect.getsource(_db.transfer_arts),
                            '"UPDATE ob_articles SET model_id=? WHERE art=? AND header_id=?", (target, art, hid))',
                            '"UPDATE ob_articles SET model_id=?", (target,))')
        ns = dict(_db.__dict__)
        exec(compile(s, '<transfer_arts 壞版:全表改>', 'exec'), ns)
        ns['transfer_arts']([{'art': src['art'], 'header_id': src['header_id']}], to_model_id=target_id, user='redtest')
        got = dbq('SELECT model_id FROM ob_articles WHERE art=? AND header_id=?', (ctrl['art'], ctrl['header_id']))[0]['model_id']
        red_rows = [('ctrl', got == cb, got)]
    except RF.RedInvalid as ex:
        mech = str(ex)
    except Exception as ex:
        red_rows = [('中斷', False, repr(ex))]
    finally:
        c = sqlite3.connect(DB)
        c.executemany('UPDATE ob_articles SET model_id=? WHERE rowid=?', [(m, r) for r, m in snap]); c.commit(); c.close()
    restored = [(r['rid'], r['model_id']) for r in dbq('SELECT rowid AS rid, model_id FROM ob_articles ORDER BY rowid')] == snap
    v = red('紅向【被使用】控制組 ART 未受影響(壞版 transfer_arts 全表改)', 'ctrl', CTRL_POS, red_rows, mech)
    print(f'     (正向 {CTRL_POS}／壞版 {red_rows})')
    rec('★紅向【被使用】控制組歸屬：搬運改成全表改時必翻紅，框架判有效', v.counted, v.state)
    rec('【收尾】紅向後 ob_articles.model_id 逐列還原到紅向前快照', restored, f'{len(snap)} 列')


def frontend_part():
    from playwright.sync_api import sync_playwright
    print('='*74); print('B. Model 管理前端真點（新增即現 / 改名 / 刪除 / 搬運；零 pageerror）'); print('='*74)
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True); ctx = b.new_context(viewport={'width':1600,'height':1000}); pg = ctx.new_page()
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('dialog', lambda d: d.accept())
        pg.goto(f'{BASE}/login', wait_until='domcontentloaded')
        pg.fill('#username',MGR_USER); pg.fill('#password',MGR_PW); pg.click('#btnLogin'); pg.wait_for_timeout(900)
        pg.goto(f'{BASE}/ie', wait_until='domcontentloaded'); pg.wait_for_timeout(2500)

        mmBtn = pg.evaluate("() => { const b=document.getElementById('btn-model-manage'); return b?getComputedStyle(b).display:'NO'; }")
        rec('前端：Model 管理鈕對 manager 可見', mmBtn != 'none' and mmBtn != 'NO', f'display={mmBtn}')
        K = 'FE%d' % (os.getpid() % 100000)
        pg.click('#btn-model-manage'); pg.wait_for_timeout(600)

        # ── ★紅向【新增即現】：修復本體＝create 成功後刷新列表。抽掉刷新必轉紅 ──
        #   直接打 API 建一顆（**不經** submitCreateModel 的刷新）→ DOM 列表此刻**應查無**（紅態：未刷新）
        #   → 再 loadModels()+renderModelManage()（＝修復做的刷新）→ DOM **應出現**（轉綠）。
        KR = 'FER%d' % (os.getpid() % 100000)
        pg.evaluate(f"""async () => {{ await fetch('/api/model/create',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{model_key:'{KR}',display_name:'紅向即現'}})}}); }}""")
        pg.wait_for_timeout(400)
        before_refresh = pg.evaluate(f"() => [...document.querySelectorAll('#mm-list .mm-row')].some(r=>r.getAttribute('data-key')==='{KR}')")
        pg.evaluate("(async()=>{ await loadModels(); renderModelManage(); })()"); pg.wait_for_timeout(500)
        after_refresh = pg.evaluate(f"() => [...document.querySelectorAll('#mm-list .mm-row')].some(r=>r.getAttribute('data-key')==='{KR}')")
        v = red('紅向【新增即現】(前端)', 'dom_has', [('dom_has', after_refresh, after_refresh)], [('dom_has', before_refresh, before_refresh)])
        rec('★紅向【新增即現】未刷新前列表查無、刷新後出現（證刷新＝修復本體，非恆綠），框架判有效',
            (not before_refresh) and after_refresh and v.counted, f'刷新前={before_refresh} 刷新後={after_refresh} {v.state}')

        # 新增（走新增 Model modal）→ 回管理列表應即現
        pg.evaluate("openCreateModelModal()"); pg.wait_for_timeout(300)
        pg.fill('#cm-key', K); pg.fill('#cm-display', '前端CRUD')
        pg.evaluate("submitCreateModel()"); pg.wait_for_timeout(1000)
        appear = pg.evaluate(f"() => [...document.querySelectorAll('#mm-list .mm-row')].some(r=>r.getAttribute('data-key')==='{K}')")
        rec('前端【新增即現】新 Model 立刻出現在管理列表', appear, f'key={K}')
        # 改名（inline）
        rid = pg.evaluate(f"() => {{ const r=[...document.querySelectorAll('#mm-list .mm-row')].find(x=>x.getAttribute('data-key')==='{K}'); return r?r.getAttribute('data-id'):null; }}")
        if rid:
            pg.evaluate(f"mmRename({rid})"); pg.wait_for_timeout(300)
            pg.eval_on_selector(f'.mm-row[data-id="{rid}"] .mm-ekey', f"el=>el.value='{K}X'")
            pg.evaluate(f"mmRenameSave({rid})"); pg.wait_for_timeout(900)
            renamed = pg.evaluate(f"() => [...document.querySelectorAll('#mm-list .mm-row')].some(r=>r.getAttribute('data-key')==='{K}X')")
            rec('前端【編輯】inline 改名後列表反映新 key', renamed, f'{K}X')
            # 刪除（空 Model）
            rid2 = pg.evaluate(f"() => {{ const r=[...document.querySelectorAll('#mm-list .mm-row')].find(x=>x.getAttribute('data-key')==='{K}X'); return r?r.getAttribute('data-id'):null; }}")
            # ★2026-10-14:mmDelete 已改用 AtlasDialog.confirm(自製對話框,Promise 等人按鈕);原本 pg.evaluate 會等到永遠(整檔卡死)。
            #   改成「不等回傳」呼叫、再點對話框的確認鈕。
            pg.evaluate(f"()=>{{ mmDelete({rid2}); return 1; }}"); pg.wait_for_selector('#atlas-dlg-ok', timeout=5000)
            pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(1000)
            gone = pg.evaluate(f"() => ![...document.querySelectorAll('#mm-list .mm-row')].some(r=>r.getAttribute('data-key')==='{K}X')")
            rec('前端【刪除】刪後列表不再有此 Model（不留殘影）', gone)
        else:
            rec('前端【編輯/刪除】找得到新增列', False, '找不到 data-id')
        rec('前端：全程零 pageerror', len(errs)==0, f'{errs[:2]}')
        ctx.close(); b.close()


def main():
    api_part()
    try: frontend_part()
    except Exception as e:
        rec('前端 playwright 區塊執行', False, f'例外 {e}')
    reds = [n for n, ok in R if not ok]
    print(''); print('='*74)
    for n in reds: print('  [RED] ' + n)
    print(f'{len(R)-len(reds)} 綠 / {len(reds)} 紅'); print('='*74)
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if not reds else 1

if __name__ == '__main__':
    sys.exit(main())
