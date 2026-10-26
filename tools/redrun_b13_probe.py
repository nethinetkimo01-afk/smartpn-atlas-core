# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 13 批量測工具(瀏覽器那幾段;第 123 / 125 / 127 / 128 條)。

由 tools\\redrun_b13.py 經 tools\\redrun_pfunc2.py 另起行程呼叫(落檔夾 BOX、狀態檔 STATE、程式樹 ROOT 由呼叫端換成這一趟的複本)。
段:
  i18n (類 4)沙盒站真瀏覽器,editor 開 /ie-edit(seed 庫 C879 標準樣本)→ 123 §5-8 ①~⑤
  scan (類 4)C-948 那一支掃描器(DC\\3_過程\\工具\\_c948_whitelist.py;同一份判準、同一支 JS、同一支 walk / controls)
       在沙盒站上四個角色各走一遍全部頁(母體 = _c885_page_scan 當場枚舉)→ 125 §5-9-4、127 §5-9-4-2、128 §5-9-4-3-a 的基線;
       VARIANT(破壞用)= 掃描器原始碼的替換表(json 檔;只改複本,另存成一支模組再載入),SUBSET = 只走哪幾個角色 / 哪幾頁。
落檔只記數字、布林、畫面上的字(沙盒站、seed 庫);沙盒帳號密碼每趟隨機、不落檔。
"""
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import sqlite3
import sys
import types

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acc_032_recheck_b13_probe as P13    # noqa: E402

P13.USERS.setdefault('viewer', ('b13_view', 'B13檢視', 'read_only'))
ROOT = os.path.dirname(HERE)
BOX = P13.BOX
DC = P13.DC
TOOLS_DC = os.path.join(DC, '3_過程', '工具')
JIM_NOW = os.path.join(DC, '4_參考', '_ARCHIVE', '20260906', '01_IN_2026-09-04_說明文字判準改白名單.md')
sys.path.insert(0, TOOLS_DC)
ORDER = ['editor', 'manager', 'viewer', 'admin']
VARIANT = ''
SUBSET = ''
OUTNAME = 'b02_scan_c948.json'
q, one, save, Client, Srv = P13.q, P13.one, P13.save, P13.Client, P13.Srv


# ══ i18n(123 §5-8)══════════════════════════════════════════════════════════════
JS_I18N = r"""async ()=>{ const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const vis=e=>{const r=e.getBoundingClientRect(); const s=getComputedStyle(e); return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none';};
  const T=e=>((e.innerText||e.textContent||'').replace(/[ \t]+/g,' ').trim());
  const o={lang:(window.AtlasI18n&&AtlasI18n.lang)?AtlasI18n.lang():null, ls:null};
  try{o.ls=localStorage.getItem('ie_lang');}catch(e){o.ls='(讀不到)';}
  const ths=[...document.querySelectorAll('#grid thead tr.hdr2 th')].filter(vis);
  o.th_lines=ths.map(th=>(th.innerText||'').split('\n').map(s=>s.trim()).filter(Boolean));
  o.cls={};
  o.cls['欄位標題']=ths.map(T).filter(Boolean).slice(0,12);
  o.cls['按鈕']=[...document.querySelectorAll('button')].filter(b=>vis(b)&&!b.closest('#langsw')&&!b.closest('#grid')).map(T).filter(Boolean).slice(0,12);
  o.cls['分區名']=[...document.querySelectorAll('[data-zone-name]')].map(T).filter(Boolean).slice(0,12);
  o.cls['工序名']=[...document.querySelectorAll('#grid input.pn, #grid input.pnvi')].map(i=>i.value).filter(Boolean).slice(0,12);
  o.cls['機種名']=[...document.querySelectorAll('#grid select.eq')].map(s=>s.selectedIndex>=0&&s.options[s.selectedIndex]?T(s.options[s.selectedIndex]):'').filter(Boolean).slice(0,12);
  o.user=[...document.querySelectorAll('#grid input.part, #grid input.rm, #grid input.cat')].map(i=>i.value).filter(Boolean).slice(0,20);
  o.fb=document.querySelectorAll('.i18n-fb, [data-i18n-fb="1"]').length;
  o.ph=((document.body.innerText||'').match(/⟪[^⟫]*⟫/g)||[]).slice(0,10);
  o.ph_n=((document.body.innerText||'').match(/⟪/g)||[]).length;
  // 對話框:叫這一頁自己鎖定那一顆鈕用的那一個對話框(同 lockModel() 的參數),讀完按取消
  o.cls['對話框']=[];
  try{ if(window.AtlasDialog){ AtlasDialog.confirm({title:AtlasI18n.t('btn.lock'), message:AtlasI18n.t('ask.lock'), okText:AtlasI18n.t('btn.lock'), danger:true});
        await sleep(300); const d=document.getElementById('atlas-dlg'); if(d) o.cls['對話框']=[T(d)].filter(Boolean);
        const c=document.getElementById('atlas-dlg-cancel'); if(c) c.click(); await sleep(200);} }catch(e){ o.dlg_err=String(e).slice(0,160); }
  return o; }"""
JS_ERR = r"""()=>{ const T=e=>((e.innerText||'').replace(/[ \t]+/g,' ').trim());
  const m=document.getElementById('msg'); const g=document.getElementById('grid');
  return {msg:m?T(m):null, grid:g?T(g).slice(0,240):null, body_ph:((document.body.innerText||'').match(/⟪/g)||[]).length,
          lang:(window.AtlasI18n&&AtlasI18n.lang)?AtlasI18n.lang():null}; }"""


def seg_i18n():
    P13.seg_banner(1, 1, 'i18n')
    stt = P13.state()
    out = {'5140 開場': P13.live_sha()}
    srv = Srv(stt['root'], 6131, 'b13i18n', src=stt['seed_db'])
    try:
        db = srv.db
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        mid, sid = stt['std']
        out['分派'] = mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})[0]
        out['樣本'] = {'std': [mid, sid]}
        url = srv.base + '/ie-edit?model_id=%d&eolr=120&segment=cutting&stage_id=%d' % (mid, sid)
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'editor')
            L = {}
            E = {}
            for lang in ('zh', 'en', 'vi'):
                pg.goto(url)
                pg.wait_for_load_state('networkidle')
                pg.wait_for_timeout(1200)
                set_ok = pg.evaluate("(l)=>{ try{ return AtlasI18n.setLang(l); }catch(e){ return 'ERR '+e; } }", lang)
                pg.reload()                          # ③ 重整之後還在不在
                pg.wait_for_load_state('networkidle')
                pg.wait_for_timeout(1800)
                r = pg.evaluate(JS_I18N)
                r['setLang 回'] = set_ok
                L[lang] = r
                pg.goto(srv.base + '/ie-edit')        # 錯誤訊息那一類:不帶 model_id 進來(畫面上的錯誤訊息)
                pg.wait_for_load_state('networkidle')
                pg.wait_for_timeout(1500)
                E[lang] = pg.evaluate(JS_ERR)
            out['三語'] = L
            out['錯誤訊息頁(不帶 model_id)'] = E
            ctx.close()
            br.close()
    finally:
        srv.stop()
    out['5140 收尾'] = P13.live_sha()
    save('b13_i18n.json', out)
    return 0


# ══ scan(125 / 127 / 128)══════════════════════════════════════════════════════
def load_scanner(variant):
    """C-948 掃描器;variant = [[old, new, count], ...] ⇒ 原始碼複本逐處替換(old 必須恰好出現 count 次)後另存成一支模組再載入。"""
    src_p = os.path.join(TOOLS_DC, '_c948_whitelist.py')
    s = io.open(src_p, encoding='utf-8').read()
    made = []
    for old, new, cnt in variant:
        n = s.count(old)
        assert n == cnt, '破壞造不上去:掃描器原始碼裡「%s」出現 %d 次(要 %d 次)' % (old[:60], n, cnt)
        s = s.replace(old, new)
        made.append([old[:120], new[:120]])
    d = os.path.join(BOX, 'scanner')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, '_c948_whitelist_redrun.py' if variant else '_c948_whitelist.py')
    io.open(p, 'w', encoding='utf-8').write(s)
    spec = importlib.util.spec_from_file_location('c948_redrun_%d' % len(made), p)
    W = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(W)
    return W, made, p


JIM_BAR = ['左鍵雙擊 model 那一格 → 進入編輯;右鍵 → 開操作選單。',
           'MP(灰底)= IE 該段【實際人數】加總 - 移出 MP(勾走部件的【理論人數】加總),只能在編輯頁改。']
JS_BAR = r"""(o)=>{ const d=document.createElement('div'); d.id='_b13_jimbar';
  d.style.cssText='position:fixed;left:0;top:120px;z-index:2147483646;background:#dbeafe;color:#1e3a8a;padding:6px';
  o.t.forEach(t=>{const p=document.createElement('div'); p.textContent=t; d.appendChild(p);}); document.body.appendChild(d); return true; }"""
OLD_LIST = ['★', '備註', '刻意', 'datalist', '模擬網頁版', '含水蜘蛛', '規格', '判準', '出處', '說明', '注意', '提示:', 'UNKNOWN', 'TODO', '待補', '已列', 'C-', 'F-', 'BT-']


def cats(rows):
    c = {str(k): 0 for k in range(1, 7)}
    for r in rows:
        w = r.get('white') or ''
        m = re.match(r'([1-6]) ', w)
        if m:
            c[m.group(1)] += 1
    return c


def seg_scan():
    P13.seg_banner(1, 1, 'scan')
    stt = P13.state()
    out_meta = {'5140 開場': P13.live_sha()}
    variant = json.load(io.open(VARIANT, encoding='utf-8')) if VARIANT else {}
    subset = json.load(io.open(SUBSET, encoding='utf-8')) if SUBSET else {}
    W, made, wp = load_scanner(variant.get('scanner') or [])
    import _c885_page_scan as PS
    root = stt['root']
    srv = Srv(root, 6132, 'b13scan', src=stt['seed_db'])
    try:
        W.BASE = srv.base
        W.JIM = JIM_NOW
        W.PW = P13.PW
        W.DB = srv.db
        roles = subset.get('roles') or ORDER
        W.ROLES = [(P13.USERS[r][0], r) for r in roles]
        W.SHOT = os.path.join(BOX, 'b02_shots')
        if os.path.isdir(W.SHOT):
            shutil.rmtree(W.SHOT)
        PS.APP = os.path.join(root, 'flask_backend', 'app.py')
        PS.OUT = os.path.join(BOX, 'b13_pages.json')
        W.SCAN_JSON = PS.OUT

        def fake_run(*a, **k):
            PS.main()
            return types.SimpleNamespace(returncode=0, stderr=b'', stdout=b'')
        W.subprocess = types.SimpleNamespace(run=fake_run)
        from playwright.sync_api import sync_playwright
        rule = W.read_rule()
        muti = W.build_muti()
        pages = muti['pages']
        if subset.get('pages'):
            pages = [it for it in pages if it['url'] in subset['pages']]
        res = {'C': 'C-948(redrun b13)', '判準': rule, '母體': muti, '角色': {}, '變體': made, '子集': subset, '掃描器': wp}
        shots = []
        extra = {'六類': {}, 'jimbar': {}}
        with sync_playwright() as p:
            br = p.chromium.launch()
            for user, label in W.ROLES:
                ctx = br.new_context(viewport={'width': 1440, 'height': 900})
                pg = ctx.new_page()
                st = W.login(pg, user)
                if st != 200:
                    raise SystemExit('%s 登入 %s' % (label, st))
                hang = subset.get('hang') or []
                for u in hang:                       # 128 ② 破壞:讓那一頁打不開(請求中斷 ⇒ goto 炸)
                    pg.route(srv.base + u, lambda route: route.abort())   # 第一趟用「永遠不回」⇒ goto 逾時後 evaluate 卡住整趟(實得 10 分鐘沒動),改成直接中斷連線
                rows = []
                extra['六類'][label] = {}
                for it in pages:
                    r = W.walk(pg, it, label, rule, shots)
                    rows.append(r)
                    try:
                        sr, _ = W.scan(pg, rule)
                        extra['六類'][label][it['url']] = cats(sr)
                    except Exception as e:      # noqa: BLE001
                        extra['六類'][label][it['url']] = {'錯': str(e)[:160]}
                    print('  %-8s %-30s 節點 %-5s 白 %-5s 命中 %-4s %s' % (label, it['url'][:30], r.get('文字節點數'), r.get('白名單內'), r.get('命中數'), r['判']), flush=True)
                # 128 ② 那一趟(hang)第一次實得:/models 中斷之後 goto /ie-list 被 chrome-error 那一頁打斷、整趟 rc=1 ⇒ 有 hang 的那一趟不注藍底列(只有 125 ④ 用得到它,在基線那一趟)
                if label == 'editor' and any(it['url'] == '/ie-list' for it in pages) and not hang:
                    pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded', timeout=20000)
                    pg.wait_for_timeout(W.WAIT_MS)
                    pg.main_frame.evaluate(JS_BAR, {'t': JIM_BAR})
                    sr, _ = W.scan(pg, rule)
                    weak = dict(rule, 長度門檻=10 ** 6, 整句命中字元=[])
                    sw, _ = W.scan(pg, weak)
                    extra['jimbar'] = {'白名單這一版命中': [x['text'] for x in sr if x['text'] in JIM_BAR and x.get('hit')],
                                       '判準拿掉兩條命中規則(長度門檻 10^6、整句字元空)那一版命中': [x['text'] for x in sw if x['text'] in JIM_BAR and x.get('hit')],
                                       '黑名單那一版命中(5-9-0 ① 那張詞表)': {t: [w for w in OLD_LIST if w in t] for t in JIM_BAR},
                                       '注進去的段數': len([x for x in sr if x['text'] in JIM_BAR])}
                res['角色'][label] = {'帳號': user, '登入碼': st, 'rows': rows,
                                      '過': sum(1 for r in rows if r['判'] == '過'),
                                      '不合': sum(1 for r in rows if r['判'].startswith('★不合')),
                                      '導開': sum(1 for r in rows if r['判'].startswith('導開')),
                                      '量不到': sum(1 for r in rows if r['判'].startswith('★量不到')),
                                      '命中合計': sum(r.get('命中數') or 0 for r in rows)}
                ctx.close()
            br.close()
        res['截圖'] = {'張數': len(shots), '不同 sha256': len(set(s['sha256'] for s in shots if 'sha256' in s))}
        tot = {'過': 0, '不合': 0, '導開': 0, '量不到': 0, '命中合計': 0}
        for k in res['角色']:
            for g in tot:
                tot[g] += res['角色'][k][g]
        res['合計'] = tot
        agg = {}
        for k in res['角色']:
            for r in res['角色'][k]['rows']:
                for h in (r.get('命中') or []):
                    a = agg.setdefault(h['text'], {'字面': h['text'], 'tag': h['tag'], '出現在': set()})
                    a['出現在'].add(r['url'])
        res['命中字面'] = sorted(({'字面': v['字面'], 'tag': v['tag'], '頁數': len(v['出現在'])} for v in agg.values()), key=lambda x: -x['頁數'])
        res['額外'] = extra
        res['5140'] = [out_meta['5140 開場'], P13.live_sha()]
        save(OUTNAME, res)
    finally:
        srv.stop()
    return 0


if __name__ == '__main__':
    sys.exit({'i18n': seg_i18n, 'scan': seg_scan}[sys.argv[1]]())
