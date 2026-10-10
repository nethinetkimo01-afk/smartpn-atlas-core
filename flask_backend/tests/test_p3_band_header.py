# -*- coding: utf-8 -*-
# ======================================================================
# 【已作廢 2026-10-10,依 BT-28~BT-32(post 清單掛 Model 層、動態、不得寫死)+ C-1382(post 切換,只讀 model_post_op)+ 中樞裁示 20261010_1450 條 6,原測舊寫死六組行為】
#   範圍:僅斷言 B-2-pre(前提自證:同頁同時有「無 post」與「有 post」的分區,預設組已不存在)。★B-9c 不在作廢範圍(未釐清)。
#   本檔不刪(保留為歷史證據);斷言內容與判準一字未改,不得改成通過。清單見 flask_backend/tests/VOIDED_20261010.md
# ======================================================================
r"""P-3（中樞第三次退回，2026-08-07）—— 「凍結區／主計算區」不得以表頭形式重現。

## 中樞的判定（逐字）

> 「凍結區 / 主計算區(源頭欄+標時/生產目標/理論人數/實際人數)」仍佔整列表頭，
> 每個分區重複一次、一頁重複九次（越文版 Vùng cố định / Vùng tính chính…）。
> 那是**區段說明不是欄位標題**，白白佔掉九列高度。
> 修：①刪掉那一列 ②改用底色分隔區分凍結區與主計算區
>    ③說明文字若要保留，移到頁面上方黃底說明列講一次就好
> **紅向：讓該列以表頭形式重現 → 必紅**

## 判準（本檔逐條真點，不搜字串搜到就算）

| # | 斷言 | 對應 |
|---|---|---|
| `B-1` | 全頁 `thead th` 的文字**零命中**兩段名（zh／vi 各驗）| ①，中樞紅向的正面 |
| `B-2` | 沒有 post 的分區**整列不輸出**（hdr1 真的不存在）| ①「刪掉那一列」 |
| `B-3` | ★**colspan 契約不變**：每分區 hdr1 colspan 總和 == hdr2 的 th 數 | 防兩層錯位 |
| `B-4` | 兩層合讀的欄名仍逐欄對齊（post 組名對到自己那三欄）| 防**安靜的**錯位 |
| `B-5` | 兩段用**底色**分得出來：hdr2 凍結區 th 背景 ≠ 主計算區 th 背景 | ② |
| `B-6` | 說明列（`#legend`）**整頁恰好一次**講兩段；表頭零次 | ③ |
| `B-7` | 表頭高度真的變矮：thead 列數／整頁 `thead th` 文字量前後可量 | ①的實益 |
| `B-8` | sticky 位移**跟著結構走**：有 hdr1 → hdr2 top=26px；無 hdr1 → top=0 | 刪列的副作用 |
| `B-9` | 切 vi 後說明列跟著換，且**仍然只在說明列**（不回到表頭）| ③ ＋ 越文版 |

★**口徑**：隔離庫（`ATLAS_DB` 指向 TEMP）＋隔離 `serve.py`（隨機 port），
資料**合成去識別化**（`P3-M1`／`P3-SHOE`／`P3-ART-1`），**不碰 5000 本尊、不碰正式庫、不碰 129**。
★截圖寫 `00_HANDOFF/screenshots/`（合成資料，無真鞋名 → 可具名入 repo）。
"""
import json as _j
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or r'D:\smartpn-datacenter\DC\5_產出\測試產物'), 'screenshots')
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'p3band_%d.db' % os.getpid())
R = []
EOLR = 120
PW = 'p3test2026'

# ★兩段名的三語逐字（權威表述在 `atlas_i18n.js` 的 hdr.frozen／hdr.main）。
#   這裡**刻意寫死**：斷言若去讀語言表，語言表被改掉時斷言會跟著改而永遠綠 ——
#   那正是「調成永遠綠燈」的形狀（R6 假紅／假綠）。中樞看到的是這些字，斷言就守這些字。
BAND_WORDS = {
    'zh': ['凍結區', '主計算區'],
    'en': ['Frozen', 'Main area'],
    'vi': ['Vùng cố định', 'Vùng tính chính'],
}
POST_VALS = {'post_marking': 120.0, 'post_skiving': 50.0, 'post_attach': 30.0,
             'post_edge': 20.0, 'post_heat': 40.0}


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def freeport():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def wait_health(base, t=30):
    for _ in range(t * 2):
        try:
            with urllib.request.urlopen(base + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def shot(pg, name):
    p = os.path.join(SHOTS, name + '.png')
    pg.screenshot(path=p, full_page=True)
    print('     [截圖] %s' % os.path.relpath(p, ROOT).replace('\\', '/'))
    return p


def login_cookie(base, user):
    rq = urllib.request.Request(base + '/api/login', method='POST',
                                headers={'Content-Type': 'application/json'},
                                data=_j.dumps({'username': user, 'password': PW}).encode())
    with urllib.request.urlopen(rq) as f:
        return (f.getheader('Set-Cookie') or '').split(';')[0]


def call(base, path, cookie, method='GET', body=None):
    data = _j.dumps(body).encode() if body is not None else None
    rq = urllib.request.Request(base + path, method=method, data=data,
                                headers={'Content-Type': 'application/json', 'Cookie': cookie})
    try:
        with urllib.request.urlopen(rq) as f:
            return f.status, _j.loads(f.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'replace')
        try:
            return e.code, _j.loads(raw)
        except Exception:
            return e.code, {'raw': raw[:200]}


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(WORK); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    for un, dn, role in (('mgr', '王經理', 'manager'), ('ed', '陳員工', 'data_entry')):
        db.create_user(un, dn, role, PW)
    c = sqlite3.connect(WORK)
    uid = c.execute('SELECT id FROM sys_users WHERE username=?', ('ed',)).fetchone()[0]
    c.close()
    m = db.create_model('P3-M1', 'P3-SHOE', 'mgr')['model_id']
    db.add_art_to_model(m, 'P3-ART-1', eolr=EOLR, user='mgr')
    # ★夾具修正 2026-10-10(依 BT-28~BT-32 + C-1382,中樞 20261010_1620 條 5『照 iui 同一做法補夾具』):
    #   原夾具靠『裁斷機預設六組』;post 切換後清單只讀 model_post_op ⇒ 先為裁斷機建組(五組有值 + 第六組無值)。只加組,不動任何斷言與期望值。
    _lab = {'post_marking': '印线/画线', 'post_skiving': '削皮', 'post_attach': '贴补强', 'post_edge': '涂边', 'post_heat': '热压', 'post_polish': '打磨'}
    c = sqlite3.connect(WORK)
    for i, k in enumerate(list(POST_VALS) + [x for x in _lab if x not in POST_VALS][:1], start=1):
        c.execute('INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,legacy_key,active) VALUES(?,?,?,?,?,?,1)', (m, 'cutting', '裁斷機', i, _lab[k], k))
    c.commit(); c.close()
    return db, m, uid


# ══ 頁面探針：一次把整頁的表頭結構撈出來，後面每條斷言各自判 ═════════════════
PROBE = r"""()=>{
  const out={zones:[], legend:'', bodyText:document.body.innerText,
             theadText:'', rows:0};
  document.querySelectorAll('table.zt').forEach(t=>{
    const zn=t.getAttribute('data-zone');
    const h1=[...t.querySelectorAll('thead tr.hdr1 th')];
    const h2=[...t.querySelectorAll('thead tr.hdr2 th')];
    const span=h1.reduce((a,e)=>a+parseInt(e.getAttribute('colspan')||'1',10),0);
    const top=[];
    h1.forEach(e=>{ const n=parseInt(e.getAttribute('colspan')||'1',10);
                    const k=e.getAttribute('data-ph1')||'';
                    for(let i=0;i<n;i++) top.push(k); });
    const merged=h2.map((e,i)=>((top[i]?top[i]+' ':'')+
                  e.textContent.replace(/\s+/g,' ').trim()).trim());
    const frz=t.querySelector('thead tr.hdr2 th.frz-2');
    const mainTh=[...h2].find(e=>!e.classList.contains('frz') &&
                                 !e.hasAttribute('data-pc') && !e.hasAttribute('data-pv'));
    const cs=e=>e? getComputedStyle(e).backgroundColor : null;
    out.zones.push({zone:zn, nPosts:t.querySelectorAll('thead tr.hdr1 th[data-ph1]').length,
      hdr1Rows:t.querySelectorAll('thead tr.hdr1').length,
      h1Cells:h1.length, h1Span:span, h2Cells:h2.length, merged:merged,
      h1Text:h1.map(e=>e.textContent.replace(/\s+/g,' ').trim()).join('|'),
      frzBg:cs(frz), mainBg:cs(mainTh), mainName:mainTh? mainTh.textContent.trim():null,
      frzIdx:h2.map((e,i)=>e.classList.contains('frz')?i:-1).filter(i=>i>=0),
      h2Names:h2.map(e=>e.textContent.replace(/\s+/g,' ').trim()),
      h2Top:h2.length? getComputedStyle(h2[0]).top : null});
    out.rows+=t.querySelectorAll('thead tr').length;
  });
  document.querySelectorAll('table.zt thead th').forEach(e=>{
    out.theadText+=' '+e.textContent.replace(/\s+/g,' ').trim(); });
  const g=document.getElementById('legend');
  out.legend=g? g.innerText.replace(/\s+/g,' ').trim() : '';
  return out;
}"""


def count_in(hay, needle):
    return hay.count(needle)


def check_lang(p, lang, tag):
    """三語共用的判準：表頭零命中、說明列恰好一次。"""
    zh_words = BAND_WORDS[lang]
    for w in zh_words:
        ck('B-1%s ★★【中樞紅向的正面】表頭**零命中**「%s」（%s）' % (tag, w, lang),
           count_in(p['theadText'], w) == 0,
           '`table.zt thead th` 全文命中 %d 次' % count_in(p['theadText'], w))
    for w in zh_words:
        n = count_in(p['legend'], w)
        ck('B-6%s 說明列（#legend）**恰好一次**講「%s」（%s）' % (tag, w, lang), n == 1,
           '實得 %d 次；說明列全文 %d 字' % (n, len(p['legend'])))
    for w in zh_words:
        n = count_in(p['bodyText'], w)
        ck('B-6%s-page ★整頁**只講一次**「%s」（不是搬到別處再重複）' % (tag, w), n == 1,
           '整頁 innerText 命中 %d 次' % n)


def main():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e); return 2
    os.makedirs(SHOTS, exist_ok=True)
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s)
        except OSError:
            pass
    db, MID, UID = setup()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1',
               PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('P-3 區段說明不得以表頭形式重現　port %d　EOLR=%d　DB=%s' % (port, EOLR, WORK))
    print('=' * 96)
    try:
        ck('P0 前提自證：隔離 serve.py 起得來', wait_health(base), base)
        mgr = login_cookie(base, 'mgr')
        call(base, '/api/model/%d/assign' % MID, mgr, 'POST', {'user_id': UID})
        ed = login_cookie(base, 'ed')
        body = {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                'part_name': 'D1-部件名稱', 'mat_cat': '皮',
                'layers_per_cut': 4, 'qty_per_pair': 12, 'cut_per_hour': 300,
                'interlock_cut': 1, 'actual_operators': 2}
        # ★夾具修正(同上依據):動態組的值走長表 post_values(op_id),不再用舊寬欄往沒有長表值的組寫
        _c = sqlite3.connect(WORK)
        _ops = {r[0]: r[1] for r in _c.execute("SELECT legacy_key, id FROM model_post_op WHERE model_id=? AND segment='cutting' AND zone='裁斷機'", (MID,))}
        _c.close()
        body['post_values'] = [{'op_id': _ops[k], 'std': v} for k, v in POST_VALS.items()]
        st, w = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT', body)
        ck('P1 前提自證：裁斷機 D1 ＋ post 五組建得起來（標時 36）',
           st == 200 and w.get('ok') and abs((w.get('standard_time_calc') or 0) - 36) < 1e-9,
           'HTTP %d／標時 %r' % (st, w.get('standard_time_calc')))

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (MID, EOLR),
                    wait_until='networkidle'); pg.wait_for_timeout(1500)

            p = pg.evaluate(PROBE)
            nz = len(p['zones'])
            ck('P2 前提自證：本頁真的畫出多個分區（否則「一頁重複九次」無從量起）',
               nz >= 2, '實得 %d 個分區：%s' % (nz, '／'.join(z['zone'] for z in p['zones'])))

            # ══ B-1／B-6 zh ═══════════════════════════════════════════════
            print('\n-- B-1／B-6 中文版：表頭零命中、說明列恰好一次 --')
            check_lang(p, 'zh', 'a')

            # ══ B-2 沒有 post 的分區整列不輸出 ═════════════════════════════
            print('\n-- B-2 ★「刪掉那一列」：沒有 post 的分區 hdr1 真的不存在 --')
            nopost = [z for z in p['zones'] if z['nPosts'] == 0]
            haspost = [z for z in p['zones'] if z['nPosts'] > 0]
            ck('B-2-pre 前提自證：本頁**同時**有「無 post」與「有 post」的分區'
               '（否則這條斷言測不到東西）',
               len(nopost) > 0 and len(haspost) > 0,
               '無 post %d 個：%s／有 post %d 個：%s'
               % (len(nopost), '、'.join(z['zone'] for z in nopost) or '—',
                  len(haspost), '、'.join(z['zone'] for z in haspost) or '—'))
            bad = [z['zone'] for z in nopost if z['hdr1Rows'] != 0]
            ck('B-2a ★無 post 的 %d 個分區**整列不輸出**（hdr1 列數 == 0）' % len(nopost),
               not bad, ('仍有 hdr1 的分區：' + '、'.join(bad)) if bad
                        else '%d 個分區各省下一列表頭' % len(nopost))
            bad2 = [z['zone'] for z in haspost if z['hdr1Rows'] != 1]
            ck('B-2b 有 post 的分區 hdr1 仍在（那是 IE_UI_SPEC §三之二的**post 工序名層**，'
               '不是區段說明）', not bad2, '有 post 分區 %d 個，hdr1 各 1 列' % len(haspost))
            emptyish = [z['zone'] for z in haspost if z['h1Text'].replace('|', '').replace('⊞', '')
                        .strip() and any(w in z['h1Text'] for w in BAND_WORDS['zh'])]
            ck('B-2c 留下的 hdr1 **只裝 post 徽章**，不夾帶區段說明',
               not emptyish, ('夾帶說明的分區：' + '、'.join(emptyish)) if emptyish else '零夾帶')

            # ══ B-3 colspan 契約 ═══════════════════════════════════════════
            print('\n-- B-3 ★★colspan 契約：hdr1 總和 == hdr2 欄數（錯位是安靜的）--')
            for z in haspost:
                ck('B-3 %s：hdr1 colspan 總和 %d == hdr2 th 數 %d'
                   % (z['zone'], z['h1Span'], z['h2Cells']),
                   z['h1Span'] == z['h2Cells'],
                   'h1 儲存格 %d 個（%s）' % (z['h1Cells'], z['h1Text'] or '(全空)'))

            # ══ B-4 兩層合讀仍逐欄對齊 ═════════════════════════════════════
            print('\n-- B-4 兩層合讀的欄名仍對得上（防「組名對到隔壁欄」）--')
            zc = next((z for z in p['zones'] if z['zone'] == '裁斷機'), None)
            if zc:
                act = [n for n in zc['merged'] if n.endswith(' 實際人數') and n != '實際人數']
                ck('B-4a 裁斷機 %d 個 post 組各有一個「〈組名〉 實際人數」（兩層合讀）'
                   % zc['nPosts'], len(act) == zc['nPosts'],
                   '實得 %d 個：%s' % (len(act), '／'.join(act)))
                dup = sorted({n for n in zc['merged'] if n and zc['merged'].count(n) > 1})
                ck('B-4b 兩層合讀後**零同名重複欄**（重複＝兩層錯位的徵狀）',
                   not dup, ('重複：' + '／'.join(dup)) if dup else '零重複')
                head = [n for n in zc['merged'][:3]]
                ck('B-4c 前三欄仍是「#／部件名稱／…」（凍結區欄名沒被空殼吃掉）',
                   len(head) >= 2 and head[1] != '', '實得前三欄：%s' % '｜'.join(head))
            else:
                ck('B-4 裁斷機分區存在', False, '找不到 data-zone="裁斷機"')

            # ══ B-5 底色分隔 ═══════════════════════════════════════════════
            print('\n-- B-5 ★②改用底色分隔：凍結區表頭底色 ≠ 主計算區表頭底色 --')
            for z in p['zones'][:3]:
                ck('B-5 %s：凍結區表頭 %s ≠ 主計算區表頭（%s）%s'
                   % (z['zone'], z['frzBg'], z['mainName'], z['mainBg']),
                   bool(z['frzBg']) and bool(z['mainBg']) and z['frzBg'] != z['mainBg'],
                   '兩者相同就等於沒分隔' if z['frzBg'] == z['mainBg'] else '色差成立')
            # ★★底色分隔要讀得出「這一段不會動」，前提是**凍結區真的是連續的一段**。
            #   上色的欄若是第 0、2 欄（中間夾一個沒上色的），畫面上讀到的不是「一段」，
            #   而是「兩個不相干的欄」—— 那樣 ② 等於沒做到。
            for z in p['zones']:
                idx = z['frzIdx']
                ck('B-5b ★%s：凍結區的欄**連續**（索引 %s）' % (z['zone'], idx),
                   idx == list(range(len(idx))) and len(idx) >= 1,
                   '欄序：%s' % '｜'.join(z['h2Names'][:4]))

            # ══ B-7 表頭真的變矮 ═══════════════════════════════════════════
            print('\n-- B-7 ①的實益：表頭列數與表頭字量 --')
            ck('B-7a 整頁 thead 列數 ＝ %d（分區 %d 個 × 標題列 ＋ hdr2 ＋ 有 post 才有的 hdr1）'
               % (p['rows'], nz),
               p['rows'] == nz * 2 + len(haspost),
               '公式 %d×2+%d ＝ %d' % (nz, len(haspost), nz * 2 + len(haspost)))
            ck('B-7b ★省下 %d 列表頭高度（＝無 post 的分區數）' % len(nopost),
               len(nopost) > 0, '無 post 分區：%s' % '、'.join(z['zone'] for z in nopost))

            # ══ B-8 sticky 位移跟著結構走 ══════════════════════════════════
            print('\n-- B-8 刪列的副作用：hdr2 的 sticky top 必須跟著結構 --')
            for z in haspost[:2]:
                ck('B-8a %s（有 hdr1）hdr2 top ＝ 26px' % z['zone'], z['h2Top'] == '26px',
                   '實得 %r' % z['h2Top'])
            for z in nopost[:2]:
                ck('B-8b ★%s（無 hdr1）hdr2 top ＝ 0px —— **不得沿用寫死的 26px**'
                   '（浮空 26px 會讓資料列鑽進那道縫，而那是安靜的）' % z['zone'],
                   z['h2Top'] == '0px', '實得 %r' % z['h2Top'])

            shot(pg, '301_p3_zh_裁斷機編輯頁_區段說明移出表頭')

            # ══ B-9 切 vi ══════════════════════════════════════════════════
            print('\n-- B-9 ★越文版：Vùng cố định／Vùng tính chính 只在說明列 --')
            pg.evaluate("()=>{AtlasI18n.setLang('vi');}")
            pg.wait_for_timeout(1200)
            pv = pg.evaluate(PROBE)
            ck('B-9-pre 前提自證：語言真的切成 vi（畫面出現越文字串）',
               any(w in pv['bodyText'] for w in BAND_WORDS['vi']),
               '說明列首 60 字：%s' % pv['legend'][:60])
            check_lang(pv, 'vi', 'b')
            zc2 = next((z for z in pv['zones'] if z['zone'] == '裁斷機'), None)
            ck('B-9c 切語言後 colspan 契約仍成立（重繪不會把對齊弄丟）',
               bool(zc2) and zc2['h1Span'] == zc2['h2Cells'],
               '裁斷機 h1Span %r vs h2Cells %r' % (zc2 and zc2['h1Span'], zc2 and zc2['h2Cells']))
            ck('B-9d 切語言後底色分隔仍在', bool(zc2) and zc2['frzBg'] != zc2['mainBg'],
               '%r vs %r' % (zc2 and zc2['frzBg'], zc2 and zc2['mainBg']))
            shot(pg, '302_p3_vi_裁斷機編輯頁_區段說明移出表頭')

            ck('B-0 全程零 JS 例外', not errs, '；'.join(errs[:3]) if errs else '零例外')
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()

    g = sum(1 for _, ok in R if ok); b = len(R) - g
    print('\n' + '=' * 96)
    print('P-3 結果：%d 綠 / %d 紅' % (g, b))
    for n, ok in R:
        if not ok:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
