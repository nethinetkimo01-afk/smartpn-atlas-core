# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 9 批(第 121~135 條 / 共 225)量表。

15 條 = 修正單 20261007_帳號管理 §二 §三 / 20261007_正式站與上線順序 §一 §二 §三 /
        20261008_總表頁簽與總結欄位 §頁簽3 §四 §五 / 20261008b_總表頁簽補正 §三 §四 §五 /
        20261009_129台帳與可見性 §一 / 20261009_60_120取版與標時處置 §二 / 20261009_ART一對多Model的處置 §一 §二。
沙盒樹 = 本輪 HEAD 用 git archive 新建的那一棵(`pending_225_b09_tree.py`,逐檔驗 = HEAD,行尾差除外);
舊樹(第 13 批 b09_tree_9ede172)本輪不用(事後實比它的產品碼與 HEAD 0 檔不同,見 `pending_225_b09_oldtree.py`)。
庫 = 5140 真庫的線上複本(sqlite backup,唯讀開)。
借既有量表原樣重跑(只改落檔夾與沙盒樹,判準行不動):
  第 8 批 `pending_225_b08_probe.py` api 段(帳號管理 (a)~(g)(i))→ 121 / 122
  「查 · 已實作退回」第 20 批 `acc_032_recheck_b20_probe.py` api289 / src289 段 → 133
  第 19 批 JS_LIST、第 20 批 JS_CORNER 兩段畫面量法 → 126~128 (a)(h)(i)(m)、132 (d)
分段(每段一份落檔 `b09_<段>.json`,在 D:\\smartpn-station\\沙盒\\p225\\b09\\):
  pure   不開站:5140 指紋;123 ③;124 ⑨;125 ②③;129~131 (s);132 (a)(b);134 / 135 (c)(d)(e)
  acct   第 8 批 api 段原樣重跑(121 / 122)
  api    沙盒站:129~131 (q);134 / 135 (a)(b)(f);126~128 (m) 直打
  s289   第 20 批 api289 + src289 原樣重跑(133)
  ui     (類 4,經 heavy.py)沙盒站真瀏覽器:126~128 (a)(h)(i)(m);129~131 (o)(r);132 (d)
不截圖;落檔只記數字、布林、我自己建的名字;ART / Model 名只在記憶體比(落檔記 id 與計數)。沙盒帳號密碼每趟隨機、不落檔。
用法:python tools/pending_225_b09_probe.py <pure|acct|api|s289|ui>
"""
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
MYBOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b09')
STATE = os.path.join(MYBOX, 'state.json')
import acc_032_recheck_b13_probe as P13     # noqa: E402
P13.BOX = MYBOX
P13.STATE = STATE
import acc_032_recheck_b18_probe as P18     # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
SPEC1 = os.path.join(DC, '1_規格')
HIST = os.path.join(SPEC1, 'M1_IE', '歷史修正單')
OLD = os.path.join(DC, '5_產出', '舊系統資料_20261009')
q, one, Client, Srv = P13.q, P13.one, P13.Client, P13.Srv
fp5140 = P18.fp5140
P13.USERS.update({'admin': ('b09_adm', 'B09管理', 'admin'), 'manager': ('manager', 'B09經理', 'manager'),
                  'editor': ('editor', 'B09編輯', 'data_entry'), 'viewer': ('viewer', 'B09唯讀', 'read_only')})


def save(name, obj):
    p = os.path.join(MYBOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace').read()


def git(*a, cwd=ROOT):
    r = subprocess.run(['git'] + list(a), cwd=cwd, capture_output=True, encoding='utf-8', errors='replace')
    return r.returncode, r.stdout


def state():
    return json.load(io.open(STATE, encoding='utf-8'))


def skipped_arts():
    """134 / 135:那 10 個 ART 從匯入報告「跳過的 ART」那一列讀(不寫進程式、不落檔)。"""
    t = rd(os.path.join(OLD, '匯入報告_ART一對多跳過_20261009.md'))
    row = next(l for l in t.splitlines() if l.startswith('| 跳過的 ART'))
    cell = row.split('|')[3]
    arts = [x.strip() for x in re.split(r'[、,]', cell.split('。')[0]) if x.strip()]
    return arts


# ══ pure ══════════════════════════════════════════════════════════════════
def seg_pure():
    P13.seg_banner(1, 5, 'pure')
    out = {'5140 開場': fp5140(), 'HEAD': git('rev-parse', '--short', 'HEAD')[1].strip(),
           '沙盒樹': state()['root']}
    tracked = [x for x in git('ls-files')[1].splitlines() if x]
    # ── 123 ③ 沒有任何工具或流程拿機器 B 的資料與 129 對帳、或寫進 129 ──
    hits = []
    for f in tracked:
        if not f.endswith(('.py', '.bat', '.cmd', '.ps1')):
            continue
        try:
            t = rd(os.path.join(ROOT, f))
        except OSError:
            continue
        if re.search(r'me129|ME129|172\.16\.1\.129', t, re.I):
            w = bool(re.search(r"method\s*=\s*['\"](POST|PUT|DELETE)|requests\.(post|put)|\.backup\(|shutil\.copy", t))
            hits.append({'檔': f, '含寫入動作字樣': w})
    out['123 ③ repo 指名 129 的程式檔'] = {'檔數': len(hits), '含寫入字樣的': [h['檔'] for h in hits if h['含寫入動作字樣']],
                                       '其餘': [h['檔'] for h in hits if not h['含寫入動作字樣']]}
    # ── 124 ⑨ 備份與還原.md ──
    bp = os.path.join(SPEC1, 'M1_IE', '備份與還原.md')
    bt = rd(bp)
    out['124 ⑨ 備份與還原.md'] = {
        '在': os.path.isfile(bp), '行數': bt.count('\n') + 1, '含 129 的行數': sum('129' in l for l in bt.splitlines()),
        '含 機器 B / 機器B 的行數': sum(('機器 B' in l or '機器B' in l) for l in bt.splitlines()),
        '含 5140 的行數': sum('5140' in l for l in bt.splitlines()),
        '含「忘記密碼」的行': [l.strip()[:160] for l in bt.splitlines() if '忘記' in l and '密碼' in l][:8],
        '前 6 行': bt.splitlines()[:6]}
    # ── 125 ③ 五份規格 Jim 裁過沒 ──
    five = {}
    for nm in ('權限總表', '錯誤處理', '資料保存期限', '日誌', '故障應變'):
        cand = []
        for dp, dn, fn in os.walk(SPEC1):
            for n in fn:
                if n == nm + '.md':
                    cand.append(os.path.join(dp, n))
        five[nm] = [{'檔': os.path.relpath(p, DC), '確認狀態行': [l.strip()[:200] for l in rd(p).splitlines()[:15] if '確認狀態' in l]}
                    for p in cand]
    out['125 ③ 五份規格'] = five
    # ── 125 ② 三個免密碼帳號在產品碼(不含 tools / test)出現幾處 ──
    prod = [f for f in tracked if f.endswith(('.py', '.html', '.js')) and not f.startswith(('tools/', 'verification/'))
            and not os.path.basename(f).startswith(('test_', 'verify_', 'uat_'))]
    three = {'tongcai': 0, 'dianno': 0, 'dacu': 0}
    where = {}
    for f in prod:
        try:
            t = rd(os.path.join(ROOT, f))
        except OSError:
            continue
        for k in three:
            c = len(re.findall(r'\b%s\b' % k, t))
            if c:
                three[k] += c
                where.setdefault(k, []).append(f)
    out['125 ② 產品碼(不含 tools / test)三個帳號名出現處'] = {'計數': three, '在哪些檔': where}
    lc = __import__('sqlite3').connect('file:%s?mode=ro' % P13.LIVE.replace('\\', '/'), uri=True)
    out['125 ② 5140 庫三個帳號筆數'] = lc.execute("SELECT COUNT(*) FROM sys_users WHERE username IN ('tongcai','dianno','dacu')").fetchone()[0]
    lc.close()
    # ── 129~131 (s) 六段頁簽更新包 ──
    seg6 = []
    for base in (os.path.join(DC, '5_產出'), r'D:\smartpn-station'):
        for dp, dn, fn in os.walk(base):
            dn[:] = [d for d in dn if d not in ('9_待刪', '沙盒', '.git', '__pycache__', 'node_modules')]
            for n in dn + fn:
                if re.search(r'頁簽', n) and re.search(r'段|批|包|pack', n, re.I):
                    seg6.append(os.path.relpath(os.path.join(dp, n), base))
    out['129~131 (s) 名稱含「頁簽」且含 段 / 批 / 包 的檔或夾'] = seg6[:40]
    sp = os.path.join(HIST, '規格書修正單_20261008b_總表頁簽補正.md')
    out['129~131 (s) 第五節「本批交付給 129 時拆成六個更新包」在條文'] = '拆成六個更新包' in rd(sp)
    # ── 132 (a)(b) 台帳腳本 / 台帳本體 ──
    led = []
    for dp, dn, fn in os.walk(os.path.join(DC, '5_產出')):
        dn[:] = [d for d in dn if d not in ('9_待刪',)]
        for n in fn:
            if '台帳' in n:
                led.append(os.path.relpath(os.path.join(dp, n), DC))
    out['132 (a)(b) DC\\5_產出 檔名含「台帳」'] = led
    out['132 (a)(b) 129台帳.md 在'] = os.path.isfile(os.path.join(DC, '5_產出', '129台帳', '129台帳.md'))
    out['132 (a)(b) repo 檔名含 台帳 / ledger'] = [f for f in tracked if re.search(r'台帳|ledger', f, re.I)]
    # ── 132 (c) 本輪開工 129狀態.bat 那一個 GET 的結果(CLAUDE.md 規定開工先跑;不另打)──
    out['132 (c) 129狀態_最新.json'] = json.load(io.open(os.path.join(DC, '5_產出', '129台帳', '129狀態_最新.json'), encoding='utf-8-sig'))
    # ── 134 / 135 (c)(d)(e) ──
    arts = skipped_arts()
    raw = json.load(io.open(os.path.join(OLD, 'raw', 'arts.json'), encoding='utf-8'))
    rawtxt = json.dumps(raw, ensure_ascii=False)
    hdr_in_raw = {}
    for h in (41, 82, 107, 128, 137, 144, 205, 206):
        d = os.path.join(OLD, 'raw', 'header_%d' % h)
        hdr_in_raw[h] = {'夾在': os.path.isdir(d), '檔數': len(os.listdir(d)) if os.path.isdir(d) else 0}
    out['134 / 135 (c)'] = {'清單 ART 數': len(arts), 'raw\\arts.json 裡找得到的 ART 數': sum(a in rawtxt for a in arts),
                            '8 個 header 原始夾': hdr_in_raw}
    tb = rd(os.path.join(OLD, 'ART一對多_待補清單_20261009.md'))
    rows = [l for l in tb.splitlines() if re.match(r'\|\s*\d+\s*\|', l)]
    out['134 / 135 (d) 待補清單'] = {'在': True, '表格列數': len(rows), '清單 ART 逐一在表內': sum(any(a in r for r in rows) for a in arts),
                                     '含 中文 段': '**中文**' in tb, '含 Tiếng Việt 段': 'Tiếng Việt' in tb, '含 English 段': 'English' in tb,
                                     '欄頭三語(ART / 原掛 Model / 鞋型名 / 有無工序 / EOLR)': bool(re.search(r'Model cũ.*Old Models.*Tên giày.*Shoe name.*Có công đoạn.*Has process', tb))}
    rp = rd(os.path.join(OLD, '匯入報告_ART一對多跳過_20261009.md'))
    fin = rd(os.path.join(OLD, '匯入報告_清空重匯_20261012.md'))
    out['134 / 135 (e) 匯入報告'] = {
        'ART一對多跳過 報告:含「跳過的 ART | **10 個**」': '| 跳過的 ART | **10 個**' in rp,
        'ART一對多跳過 報告:含「不匯入的工序列 | **100 筆**」': '因此不匯入的工序列 | **100 筆**' in rp,
        'ART一對多跳過 報告:含清單位置(ART待補清單_三語)': 'ART待補清單_三語_20261009.md' in rp,
        'ART一對多跳過 報告:含「匯入本身尚未執行」': '匯入本身尚未執行' in rp,
        '清空重匯 報告(正式那一次):含「一對多」的行': [l.strip()[:220] for l in fin.splitlines() if '一對多' in l][:6],
        '清空重匯 報告:含「待補清單」': '待補清單' in fin}
    ie9 = rd(os.path.join(OLD, '匯入報告_舊系統IE_20261009.md'))
    l57 = [l for l in ie9.splitlines() if 'ART 一對多' in l and '個 ART' in l]
    out['134 / 135 (e) 匯入報告'].update({
        '舊系統IE 匯入報告:寫跳過 ART 數與清單位置的行數': sum(('10 個 ART' in l and 'ART待補清單_三語_20261009.md' in l) for l in l57),
        '舊系統IE 匯入報告:含「ART 一對多整個 header 不匯(5 個」且 100': any('ART 一對多整個 header 不匯(5 個' in l and '100' in l for l in ie9.splitlines())})
    out['5140 收尾'] = fp5140()
    save('b09_pure.json', out)
    return 0


# ══ acct:第 8 批 api 段原樣重跑(121 / 122)═══════════════════════════════════════
def seg_acct():
    P13.seg_banner(2, 5, 'acct')
    import pending_225_b08_probe as B08
    B08.MYBOX = MYBOX
    B08.B05_STATE = STATE
    real_save = B08.save
    B08.save = lambda name, obj: real_save(name.replace('b08_', 'b09_acct_from_b08_'), obj)
    return B08.seg_api()


# ══ api ══════════════════════════════════════════════════════════════════
def seg_api():
    P13.seg_banner(3, 5, 'api')
    stt = state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6091, 'b09api')
    try:
        db = srv.db
        mgr, ed, vw = Client(srv, 'manager'), Client(srv, 'editor'), Client(srv, 'viewer')
        # ── 129~131 (q) 空白範本第一列欄名 vs 規格那一行 ──
        import urllib.request
        req = urllib.request.Request(srv.base + '/api/summary/import/template')
        r = mgr.op.open(req, timeout=60)
        blob, ctype, disp = r.read(), r.headers.get('Content-Type'), r.headers.get('Content-Disposition')
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(blob))
        ws = wb.active
        row1 = [c.value for c in ws[1]]
        spec = rd(os.path.join(HIST, '規格書修正單_20261008_總表頁簽與總結欄位.md'))
        sline = next(l for l in spec.splitlines() if l.startswith('Model | ART | 季度'))
        want = [x.strip() for x in sline.split('|')]
        out['129~131 (q)'] = {'status': r.status, 'Content-Type': ctype, '下載檔名含 .xlsx': '.xlsx' in (disp or ''),
                             '第一列': row1, '規格那一行': want, '逐字相同': row1 == want, '列數': ws.max_row}
        out['126~128 (m) 直打'] = {who: {p: c.call(m, p, b)[0] for m, p, b in (
            ('GET', '/api/summary/import/template', None), ('POST', '/api/summary/import/commit', {}), ('GET', '/api/summary/import/log', None))}
            for who, c in (('editor', ed), ('viewer', vw), ('manager 對照', mgr))}
        # ── 134 / 135 (a)(b) ──
        arts = skipped_arts()
        ph = ','.join('?' * len(arts))
        A = {'清單 ART 數': len(arts),
             'ob_articles 命中列數': one(db, 'SELECT COUNT(*) FROM ob_articles WHERE art IN (%s)' % ph, *arts),
             'ob_articles 命中列數(去空白、不分大小寫)': one(db, 'SELECT COUNT(*) FROM ob_articles WHERE UPPER(TRIM(art)) IN (%s)' % ph, *[a.upper() for a in arts])}
        st, j = mgr.call('GET', '/api/arts')
        lst = j if isinstance(j, list) else (j.get('arts') or j.get('items') or [])
        txt = json.dumps(lst, ensure_ascii=False)
        A['GET /api/arts'] = {'status': st, '筆數': len(lst), '清單 ART 出現數': sum(a in txt for a in arts)}
        # 整個不匯入的 5 個 header(系統 id = 原始 + 100000)與它們的工序
        hcols = [x['name'] for x in q(db, 'PRAGMA table_info(ob_header)')]
        A['5 個整個不匯入的 header 在 ob_header'] = {h: one(db, 'SELECT COUNT(*) FROM ob_header WHERE id IN (?, ?)', h, h + 100000) for h in (82, 107, 128, 205, 206)}
        A['那 5 個 header 底下 ob_articles 列數'] = one(db, 'SELECT COUNT(*) FROM ob_articles WHERE header_id IN (%s)' % ','.join(str(h + k) for h in (82, 107, 128, 205, 206) for k in (0, 100000)))
        A['ob_header 欄'] = hcols[:12]
        pcols = [x['name'] for x in q(db, 'PRAGMA table_info(model_ie_process)')]
        A['model_ie_process 有 art 欄'] = 'art' in pcols
        if 'art' in pcols:
            A['model_ie_process 清單 ART 列數'] = one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE art IN (%s)' % ph, *arts)
        out['134 / 135 (a)(b)'] = A
        # ── 134 / 135 (f) 員工(editor)把其中一個 ART 新增到 Model 甲 → 成功;再新增到 Model 乙 → 被擋、訊息指名甲 ──
        x = arts[1] if len(arts) > 1 else arts[0]
        ms = q(db, 'SELECT id, model_key, display_name FROM model ORDER BY id LIMIT 2')
        m1, m2 = ms[0], ms[1]
        edid = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        F = {'甲 id': m1['id'], '乙 id': m2['id'],
             'manager 指派甲給 editor': mgr.call('POST', '/api/model/%d/assign' % m1['id'], {'user_id': edid})[0],
             'manager 指派乙給 editor': mgr.call('POST', '/api/model/%d/assign' % m2['id'], {'user_id': edid})[0]}
        n0 = one(db, 'SELECT COUNT(*) FROM ob_articles WHERE art=?', x)
        st1, j1 = ed.call('POST', '/api/model/%d/add_art' % m1['id'], {'art': x})
        n1 = one(db, 'SELECT COUNT(*) FROM ob_articles WHERE art=?', x)
        st2, j2 = ed.call('POST', '/api/model/%d/add_art' % m2['id'], {'art': x})
        n2 = one(db, 'SELECT COUNT(*) FROM ob_articles WHERE art=?', x)
        msg = json.dumps(j2, ensure_ascii=False)
        F.update({'新增前 ob_articles 列數': n0,
                  '加到甲': {'status': st1, 'ok': j1.get('ok'), 'code': j1.get('code')}, '加到甲之後列數': n1,
                  '加到甲之後掛在甲': one(db, 'SELECT COUNT(*) FROM ob_articles WHERE art=? AND model_id=?', x, m1['id']),
                  '加到乙': {'status': st2, 'ok': j2.get('ok'), 'code': j2.get('code')}, '加到乙之後列數': n2,
                  '加到乙之後掛在乙': one(db, 'SELECT COUNT(*) FROM ob_articles WHERE art=? AND model_id=?', x, m2['id']),
                  '擋下訊息含甲的 model_key': bool(m1['model_key']) and m1['model_key'] in msg,
                  '擋下訊息含甲的 display_name': bool(m1['display_name']) and m1['display_name'] in msg,
                  '擋下訊息含乙的 model_key(對照)': bool(m2['model_key']) and m2['model_key'] in msg,
                  '擋下訊息鍵': sorted(j2.keys()) if isinstance(j2, dict) else None})
        # editor 沒有新增權時改由 manager 再跑一趟(只在 editor 被權限擋下時)
        if st1 == 403:
            st1m, j1m = mgr.call('POST', '/api/model/%d/add_art' % m1['id'], {'art': x})
            st2m, j2m = mgr.call('POST', '/api/model/%d/add_art' % m2['id'], {'art': x})
            F['editor 403 ⇒ manager 再跑'] = {'加到甲': [st1m, j1m.get('ok')], '加到乙': [st2m, j2m.get('ok'), j2m.get('code')],
                                              '訊息含甲 model_key': m1['model_key'] in json.dumps(j2m, ensure_ascii=False)}
        out['134 / 135 (f)'] = F
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b09_api.json', out)
    return 0


# ══ s289:第 20 批 api289 + src289 原樣重跑(133)═══════════════════════════════
def seg_s289():
    P13.seg_banner(4, 5, 's289')
    import acc_032_recheck_b20_probe as B20
    B20.BOX = MYBOX
    real = P13.save
    B20.save = lambda name, obj: real(name.replace('b20_', 'b09_from_b20_'), obj)
    rc1 = B20.seg_api289()
    rc2 = B20.seg_src289()
    return rc1 or rc2


# ══ ui(類 4)════════════════════════════════════════════════════════════════
JS_FIXED = r"""()=>{
  const hdr=[...document.querySelectorAll('#grid thead tr.hdr th[data-col]')].map(th=>th.getAttribute('data-col'));
  const fix=document.querySelector('#grid thead tr.tabrow th.tabfix');
  return {固定區欄:hdr, 固定區欄數:hdr.length, 'tabfix colspan':fix?fix.getAttribute('colspan'):null,
          含mine:hdr.includes('mine'), 'mine 節點數':document.querySelectorAll('[data-col="mine"]').length}; }"""

JS_IMP = r"""()=>{
  const b=document.querySelector('.imp-box'); if(!b) return {開了:false};
  const t=b.innerText; const r=b.getBoundingClientRect();
  return {開了:true, 可見:r.width>0&&r.height>0, 字:t.slice(0,400), 'raw key(imp.)':(t.match(/\bimp\.[a-z]/g)||[]).length,
          '中文字數':(t.match(/[\u4e00-\u9fff]/g)||[]).length, '越文字母數':(t.match(/[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]/gi)||[]).length,
          '範本鈕字':(document.getElementById('imp-tpl')||{}).textContent||null, '上傳鈕字':(document.getElementById('imp-go')||{}).textContent||null}; }"""


def seg_ui():
    P13.seg_banner(5, 5, 'ui')
    stt = state()
    out = {'5140 開場': fp5140()}
    import acc_032_recheck_b19_probe as P19
    import acc_032_recheck_b20_probe as B20
    import pending_225_b08_probe as B08         # 只借 JS_BTNS / JS_QA / JS_HIST 與它的沙盒帳號表(含 agent)
    srv = Srv(stt['root'], 6092, 'b09ui')
    try:
        db = srv.db
        mgr = Client(srv, 'manager')
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            # ── 126~128 (a)(h)(i)(m) + 129~131 (o) ──
            L, O = {}, {}
            for role in ('editor', 'viewer', 'manager', 'admin'):
                ctx, pg = P13.login_pg(br, srv, role)
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_selector('#grid tr.mrow', timeout=60000)
                pg.wait_for_timeout(2000)
                L[role] = pg.evaluate(P19.JS_LIST)
                O[role] = pg.evaluate(JS_FIXED)
                ctx.close()
            out['126~128 列表頁(第 19 批 JS_LIST)'] = L
            out['129~131 (o) 固定區'] = O
            out['126~128 (l) summary_import_log 筆數'] = one(db, 'SELECT COUNT(*) FROM summary_import_log')
            # ── 132 (d) 右上角批次與版本(第 20 批 JS_CORNER,manager 5 頁)──
            mid = one(db, 'SELECT MIN(model_id) FROM model_ie_process')
            ctx, pg = P13.login_pg(br, srv, 'manager')
            D = {}
            for path in ('/ie-list', '/bianche', '/ie/reviews', '/admin/users', '/ie-edit?model_id=%d&eolr=120&segment=stitching' % mid):
                pg.goto(srv.base + path, wait_until='domcontentloaded')
                pg.wait_for_timeout(5000)
                D[path.split('?')[0]] = pg.evaluate(B20.JS_CORNER)
            out['132 (d)'] = D
            st, hj = mgr.call('GET', '/api/health')
            out['132 (d) 沙盒 /api/health'] = {'status': st, '鍵': sorted(hj.keys()) if isinstance(hj, dict) else None,
                                              'batch': hj.get('batch') if isinstance(hj, dict) else None,
                                              'version 有值': bool(isinstance(hj, dict) and (hj.get('release_version') or hj.get('version')))}
            # ── 129~131 (r) 匯入畫面切三語 ──
            R = {}
            for lang in ('zh', 'en', 'vi'):
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.evaluate("(l)=>localStorage.setItem('ie_lang', l)", lang)
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_selector('#grid tr.mrow', timeout=60000)
                pg.wait_for_timeout(1500)
                btn = pg.evaluate("()=>{const b=document.getElementById('btn-summary-import'); return b?{字:b.textContent, 顯示:getComputedStyle(b).display}:null}")
                pg.click('#btn-summary-import', timeout=5000)
                pg.wait_for_timeout(1200)
                R[lang] = {'入口鈕': btn, 'html lang / ie_lang': pg.evaluate("()=>[document.documentElement.lang, localStorage.getItem('ie_lang')]"),
                           '對話框': pg.evaluate(JS_IMP)}
            out['129~131 (r)'] = R
            ctx.close()
            # ── 121 / 122:第 8 批 ui 段「自寫 ui」那一迴圈原樣(帳號管理入口 / 新增鈕字 / body 含本趟密碼;agent 畫面);不截圖 ──
            res = {}
            mid4 = 4 if one(db, 'SELECT COUNT(*) FROM model_ie_process WHERE model_id=4') else mid
            for role in ('agent', 'viewer', 'editor', 'manager', 'admin'):
                ctx, pg = P13.login_pg(br, srv, role)
                pg.set_default_timeout(30000)
                rr = {}
                for pth in ('/ie-list', '/ie-edit?model_id=%d&eolr=60&segment=cutting' % mid4, '/ie/reviews', '/bianche', '/models', '/admin/users', '/agent-log'):
                    resp = pg.goto(srv.base + pth, wait_until='domcontentloaded')
                    try:
                        pg.wait_for_load_state('networkidle', timeout=15000)
                    except Exception:
                        pass
                    pg.wait_for_timeout(1200)
                    x = {'HTTP': resp.status if resp else None, '網址': pg.url.replace(srv.base, '')}
                    x.update(pg.evaluate(B08.JS_BTNS))
                    if pth == '/admin/users':
                        x['新增鈕字'] = pg.evaluate("()=>[...document.querySelectorAll('#add-btns button')].map(b=>(b.textContent||'').trim())")
                        x['body 含本趟密碼'] = pg.evaluate("(p)=>document.body.innerText.includes(p)", P13.PW)
                    nav = pg.evaluate("()=>[...document.querySelectorAll('a[href*=\"admin/users\"], [onclick*=\"admin/users\"]')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;}).length")
                    x['看得到的帳號管理入口'] = nav
                    rr[pth.split('?')[0]] = x
                res[role] = rr
                ctx.close()
            out['121 / 122 自寫 ui(第 8 批迴圈)'] = res
            br.close()
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b09_ui.json', out)
    return 0


if __name__ == '__main__':
    seg = sys.argv[1] if len(sys.argv) > 1 else ''
    sys.exit({'pure': seg_pure, 'acct': seg_acct, 'api': seg_api, 's289': seg_s289, 'ui': seg_ui}[seg]())
