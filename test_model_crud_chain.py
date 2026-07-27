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
try: sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception: pass

BASE = os.environ.get('LAYOUT_BASE', 'http://127.0.0.1:5401')
DB = os.path.join(tempfile.gettempdir(), 'layout_sandbox_5401.db')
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
    call('/login'); st, _ = call('/api/login', {'username': 'jim', 'password': 'admin123'})
    fp0 = fp(); print(f'  基線 ie_process 指紋：列數={fp0[0]} Σstd={fp0[1]}')
    K1 = 'CRUD%d' % (os.getpid() % 100000); K1b = K1 + 'R'

    # 1) CREATE
    st, r = call('/api/model/create', {'model_key': K1, 'display_name': '車測CRUD'})
    mid = r.get('model_id')
    rec('【新增】create → ok 且回 model_id', r.get('ok') and mid, f'model_id={mid}')
    rec('【新增-DB】model 列真的在庫', bool(dbq('SELECT 1 FROM model WHERE id=?', (mid,))), f'id={mid}')
    # 紅向：重複 key 被拒
    st, rd = call('/api/model/create', {'model_key': K1})
    rec('★紅向【新增】重複 key 被拒（非靜默成功）', not rd.get('ok') and '存在' in str(rd.get('error', '')), f'{rd.get("error")}')

    # 2) READ / 新增即現
    has, models = models_has(K1)
    rec('【列表】新增即現：/api/models 立刻含新 Model', has, f'models={len(models)}')

    # 3) USABLE（可被其他功能使用：搬運目標）＋差分紅向（控制組 ART 不受影響）
    rows2 = dbq("SELECT art, header_id, model_id FROM ob_articles WHERE art!='' LIMIT 2")
    src = rows2[0]; ctrl = rows2[1]; hid = src['header_id']
    ctrl_before = dbq('SELECT model_id FROM ob_articles WHERE art=? AND header_id=?', (ctrl['art'], ctrl['header_id']))[0]['model_id']
    st, rt = call('/api/ie/transfer_art', {'items': [{'art': src['art'], 'header_id': hid}], 'to_model_id': mid})
    rec('【被使用】現有 ART 可搬入新 Model（transfer ok）', rt.get('ok') and rt.get('count') == 1, f'{rt.get("moved")}')
    after = dbq('SELECT model_id FROM ob_articles WHERE art=? AND header_id=?', (src['art'], hid))[0]['model_id']
    rec('【被使用-DB】ob_articles.model_id 已指向新 Model', after == mid, f'{after} vs {mid}')
    # ★紅向（差分）：只有被搬的那顆變了，控制組 ART 的歸屬**未被波及**（證搬運是針對性的、非全表亂改）
    ctrl_after = dbq('SELECT model_id FROM ob_articles WHERE art=? AND header_id=?', (ctrl['art'], ctrl['header_id']))[0]['model_id']
    rec('★紅向【被使用】控制組 ART 歸屬未受影響（搬運針對性，非全表改）', ctrl_after == ctrl_before, f'control {ctrl_before}→{ctrl_after}')

    # 4) EDIT（改名）
    st, re_ = call(f'/api/model/{mid}', {'model_key': K1b, 'display_name': '車測CRUD改'}, method='PUT')
    rec('【編輯】rename → ok 且新 key 生效', re_.get('ok') and re_.get('model_key') == K1b, f'{re_}')
    has_b, _ = models_has(K1b)
    has_old, _ = models_has(K1)
    rec('【編輯-列表】列表反映改名後的 key', has_b, f'K1b={K1b}')
    # ★紅向（差分）：舊 key 已**不在**列表——證改名是真改（非新增一筆重複、非 no-op）；若是 no-op 舊 key 會殘留 → 紅
    rec('★紅向【編輯】改名後舊 key 從列表消失（差分證真改非 no-op）', not has_old, f'舊 key {K1} 仍在列表={has_old}')
    # 紅向：改成別的已存在 key → 撞名拒收
    other = dbq("SELECT model_key FROM model WHERE id!=? AND model_key!='' LIMIT 1", (mid,))[0]['model_key']
    st, rc = call(f'/api/model/{mid}', {'model_key': other}, method='PUT')
    rec('★紅向【編輯】撞名（改成已存在 key）被拒', not rc.get('ok') and '存在' in str(rc.get('error', '')), f'{rc.get("error")}')

    # 5) DELETE — 紅向：有 ART 歸屬時不可刪
    st, rdel1 = call(f'/api/model/{mid}', method='DELETE')
    rec('★紅向【刪除】有 ART 歸屬時被擋（指名筆數，避免懸空歸屬）',
        not rdel1.get('ok') and rdel1.get('art_count') == 1, f'{rdel1.get("error")}')
    # 先把 ART 搬走（解除歸屬），再刪
    call('/api/ie/transfer_art', {'items': [{'art': src['art'], 'header_id': hid}], 'to_model_id': None})
    # 刪前記一個「手足」Model（不該被這次刪除波及）
    sib = dbq("SELECT id, model_key FROM model WHERE id!=? LIMIT 1", (mid,))[0]
    st, rdel2 = call(f'/api/model/{mid}', method='DELETE')
    rec('【刪除】空 Model 刪得掉 → ok', rdel2.get('ok') and rdel2.get('deleted_id') == mid, f'{rdel2}')
    # 刪後不留殘影：列表 + DB 皆無
    has_after, _ = models_has(K1b)
    in_db_after = bool(dbq('SELECT 1 FROM model WHERE id=?', (mid,)))
    rec('【刪除-消失】刪後列表 + DB 皆查無此 Model（不留殘影）', (not has_after) and (not in_db_after),
        f'列表含={has_after} DB含={in_db_after}')
    # ★紅向（差分）：手足 Model 仍在——證刪除是針對性的（非清空整表；若 DELETE 少了 WHERE 會全清 → 手足消失 → 紅）
    sib_alive = bool(dbq('SELECT 1 FROM model WHERE id=?', (sib['id'],)))
    rec('★紅向【刪除】手足 Model 未被波及仍存活（差分證刪除針對性）', sib_alive, f'手足 id={sib["id"]} 存活={sib_alive}')

    # 6) 資料零損失：整個過程 ie_process 全表指紋不變（Model CRUD 只碰 model/ob_articles.model_id，結構上碰不到 ie_process）
    #   ★期望值來源＝**操作前在同一拋棄式複本上實測的快照 fp0**（每次跑重新量，非寫死常數；同 d24 批「期望＝套用前快照」形式，R2）。
    #   ★此斷言為何非恆綠（結構性紅向）：fp 比 (列數, Σstandard_time)；若任何操作誤動 ie_process（少一列或改一個標時），fp1≠fp0 即紅。
    #     本批操作全部只 UPDATE/DELETE 於 model / ob_articles.model_id → 結構上不可能改 ie_process，故恆等；但斷言本身會抓到真損失。
    fp1 = fp()
    rec('【零損失】全程 ie_process 全表指紋不變（期望＝操作前實測快照 fp0，非寫死）', fp1 == fp0, f'期望(操作前快照)={fp0} 實得(操作後)={fp1}')
    # 且被搬過的 ART 已回到未歸屬（我們解除了）＝無殘影
    back = dbq('SELECT model_id FROM ob_articles WHERE art=? AND header_id=?', (src['art'], hid))[0]['model_id']
    rec('【收尾】測試用 ART 已還原為未歸屬（不污染沙盒歸屬）', back is None, f'model_id={back}')


def frontend_part():
    from playwright.sync_api import sync_playwright
    print('='*74); print('B. Model 管理前端真點（新增即現 / 改名 / 刪除 / 搬運；零 pageerror）'); print('='*74)
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True); ctx = b.new_context(viewport={'width':1600,'height':1000}); pg = ctx.new_page()
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('dialog', lambda d: d.accept())
        pg.goto(f'{BASE}/login', wait_until='domcontentloaded')
        pg.fill('#username','jim'); pg.fill('#password','admin123'); pg.click('#btnLogin'); pg.wait_for_timeout(900)
        pg.goto(f'{BASE}/ie', wait_until='domcontentloaded'); pg.wait_for_timeout(2500)

        mmBtn = pg.evaluate("() => { const b=document.getElementById('btn-model-manage'); return b?getComputedStyle(b).display:'NO'; }")
        rec('前端：Model 管理鈕對 admin 可見', mmBtn != 'none' and mmBtn != 'NO', f'display={mmBtn}')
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
        rec('★紅向【新增即現】未刷新前列表查無、刷新後出現（證刷新＝修復本體，非恆綠）',
            (not before_refresh) and after_refresh, f'刷新前={before_refresh} 刷新後={after_refresh}')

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
            pg.evaluate(f"mmDelete({rid2})"); pg.wait_for_timeout(1000)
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
    return 0 if not reds else 1

if __name__ == '__main__':
    sys.exit(main())
