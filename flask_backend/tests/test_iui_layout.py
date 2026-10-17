# -*- coding: utf-8 -*-
# 2026-10-10:P2 曾列為作廢;夾具修好後(C-1389)它轉綠 ⇒ 它測的是真需求,作廢撤銷(中樞 20261010_1620 條 3)。
r"""I-UI 介面層驗收 —— `IE_UI_SPEC.md` §七的判準逐條真點。

| # | §七判準 | 本檔 |
|---|---|---|
| 1 | 裁斷機 post 欄群全開時，**主計算區不橫捲**看得完 | ✅ `L-1` 量右緣 vs 容器寬 |
| 2 | 橫捲時序號與部件名稱**貼左不動** | ✅ `L-2` 真的捲，量捲前捲後的 x |
| 3 | post 收合成徽章，**有值才顯示**；展開後三欄可編輯 | ✅ `L-3` |
| 4 | 分區小計在標題列右側，數字正確 | ✅ `L-4` 對後端 `zone_ie_sec`／`zone_theory` |
| 5 | 十一種狀態畫面各一張截圖，訊息人看得懂 | ✅ `L-6` ＋ 截圖（I-G 用同一批）|
| 6 | 三語切換 | ⬜ **隊列 5**（本檔不宣稱）|
| 7 | Tab 跳過灰底；Enter 提交；Escape 取消 | ✅ `L-5` |

★**欄寬（§三之三）**：數值欄一律 72px、名稱欄彈性、序號 76px(【依 03部 A4「增刪道」更新期望值:「插」「×」兩顆鈕住在序號欄裡面、不另開一欄(欄數契約),序號欄因此由 40px 加寬到 76px,`.frz-2` 的 left 同步 76(ie_model_edit.html CSS 註解、commit 366333b);舊期望 40 早於 A4,沒隨條文更新】) —— `L-0` 逐欄量。
★口徑：隔離庫＋隔離 `serve.py`（隨機 port），資料合成去識別化（`UI-M1`／`UI-SHOE`）。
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
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), 'screenshots', 'iui_layout')
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'iui_%d.db' % os.getpid())
R = []
EOLR = 120
PW = 'uitest2026'
SHOT_N = [0]
# 劇本 2-1 的 D1（層4 片12 刀300 連刀1 → 基本標時 36,含 C-310 寬放 10% = 39.6）＋ post 六組（畫面現行組數）
POST_VALS = {'post_marking': 120.0, 'post_skiving': 50.0, 'post_attach': 30.0,
             'post_edge': 20.0, 'post_heat': 40.0}          # ★磨皮刻意留空 → 驗「有值才顯示」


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
    SHOT_N[0] += 1
    p = os.path.join(SHOTS, '%02d_%s.png' % (SHOT_N[0], name))
    pg.screenshot(path=p, full_page=True)
    print('     [截圖] %s' % os.path.relpath(p, ROOT).replace('\\', '/'))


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
    for un, dn, role in (('mgr', '王經理', 'manager'), ('ed', '陳員工', 'data_entry'),
                         ('ro', '林唯讀', 'read_only')):
        db.create_user(un, dn, role, PW)
    c = sqlite3.connect(WORK)
    ids = {u: c.execute('SELECT id FROM sys_users WHERE username=?', (u,)).fetchone()[0]
           for u in ('ed', 'ro')}
    c.close()
    m = db.create_model('UI-M1', 'UI-SHOE', 'mgr')['model_id']
    db.add_art_to_model(m, 'UI-ART-1', eolr=EOLR, user='mgr')
    # ★夾具修正 2026-10-10(依 BT-28~BT-32 + C-1382,中樞 15:41 乙類通則『夾具用舊寫死行為才准改』):
    #   原夾具靠『裁斷機預設六組』顯示 post 徽章;post 切換後清單只讀 model_post_op,所以夾具要像 manager 的設定動作一樣先建組。
    #   只加組,不動任何斷言與期望值(L-3b/L-3c 的判準原樣)。
    _lab = {'post_marking': '印线/画线', 'post_skiving': '削皮', 'post_attach': '贴补强',
            'post_edge': '涂边', 'post_heat': '热压', 'post_polish': '打磨'}
    c = sqlite3.connect(WORK)
    #   舊預設共六組、本測試只填五組 → 第六組『沒值』要存在,L-3b 的『沒值的組畫成淡色佔位』才測得到東西。
    for i, k in enumerate(list(POST_VALS) + [x for x in _lab if x not in POST_VALS][:1], start=1):
        c.execute('INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,legacy_key,active) VALUES(?,?,?,?,?,?,1)',
                  (m, 'cutting', '裁斷機', i, _lab[k], k))
    c.commit(); c.close()
    return db, m, ids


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
    print('I-UI 介面層驗收（IE_UI_SPEC §七）　port %d　EOLR=%d' % (port, EOLR))
    print('=' * 96)
    try:
        ck('P0 隔離 serve.py 起得來（前提自證）', wait_health(base), base)
        mgr = login_cookie(base, 'mgr')
        call(base, '/api/model/%d/assign' % MID, mgr, 'POST', {'user_id': UID['ed']})
        ed = login_cookie(base, 'ed')
        body = {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                'part_name': 'D1-很長的部件名稱測試', 'mat_cat': '皮',
                'layers_per_cut': 4, 'qty_per_pair': 12, 'cut_per_hour': 300,
                'interlock_cut': 1, 'actual_operators': 2}
        # ★夾具修正 2026-10-10(同上依據):動態組的值走長表 `post_values`(op_id),不再用舊寬欄 `post_*_std` 往沒有長表值的組寫
        #   (PR-125 口徑『只認一條路』);寫的數字與判準一字未改。
        _c = sqlite3.connect(WORK)
        _ops = {r[0]: r[1] for r in _c.execute("SELECT legacy_key, id FROM model_post_op WHERE model_id=? AND segment='cutting' AND zone='裁斷機'", (MID,))}
        _c.close()
        body['post_values'] = [{'op_id': _ops[k], 'std': v} for k, v in POST_VALS.items()]
        st, w = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT', body)
        # ★【依 C-310 更新期望值;與 pr125 同一件事,有明文取代條文,不是改測試配合程式】(中樞裁示 20261010_1620 條 1~2、夜間 20261013)
        #   D1(層4 片12 刀300 連刀1)基本標時 36 秒;C-310(2026-08-17,Jim 的 Excel)寬放 10% ⇒ 現行系統算出 36×1.1 = 39.6。
        #   舊期望 36 是 C-310 之前的值(早於 C-310,沒隨條文更新)。判準本身(標時 = 公式值)未放寬:仍是逐位相等 1e-9,只是公式值換成現行條文的。
        ck('P1 前提自證：D1 ＋ post 五組建得起來（標時 39.6 = 36×1.1,C-310 寬放 10%）',
           st == 200 and w.get('ok') and abs((w.get('standard_time_calc') or 0) - 36 * 1.1) < 1e-9,
           'HTTP %d／標時 %r' % (st, w.get('standard_time_calc')))
        st2, sheet = call(base, '/api/model/%d/ie?eolr=%d&segment=cutting' % (MID, EOLR), ed)
        zcut = next((z for z in sheet.get('zones', []) if z.get('zone') == '裁斷機'), {})
        n_posts = len(zcut.get('post_fields') or [])
        ck('P2 前提自證：裁斷機畫面上有 %d 組 post 欄群'
           '（★D-4 的動態七組尚未接到 `post_fields`，見 PR-125）' % n_posts,
           n_posts >= 5, '實得 %d 組' % n_posts)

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
                    wait_until='networkidle'); pg.wait_for_timeout(1400)
            Z = 'table.zt[data-zone="裁斷機"] '

            # ══ L-0 欄寬（§三之三 F-026）══════════════════════════════════════
            print('\n-- L-0 欄寬：數值欄 72px／名稱欄彈性／序號 76px --')
            w_seq = pg.locator(Z + 'tr.hdr2 th.frz-1').evaluate(
                "e=>Math.round(e.getBoundingClientRect().width)")
            w_name = pg.locator(Z + 'tr.hdr2 th.frz-2').evaluate(
                "e=>Math.round(e.getBoundingClientRect().width)")
            # ★`th.num.pbc` 是**收合中的 post 徽章欄**（104px），它不是「數值欄」——
            #   展開後才變回 72px 的標時欄。∴ 量 72px 時要把它排除，否則量的是兩種東西。
            nums = pg.eval_on_selector_all(
                Z + 'tr.hdr2 th.num:not(.pbc)',
                "els=>els.map(e=>Math.round(e.getBoundingClientRect().width))")
            vis_nums = [n for n in nums if n > 0]
            # 【依 03部 A4「增刪道」更新期望值:「插」「×」兩顆鈕住在序號欄裡面、不另開一欄(欄數契約),序號欄因此由 40px 加寬到 76px,`.frz-2` 的 left 同步 76(ie_model_edit.html CSS 註解、commit 366333b);舊期望 40 早於 A4,沒隨條文更新】
            ck('L-0a 序號欄 ＝ 76px', w_seq == 76, '實得 %dpx' % w_seq)
            ck('L-0b ★數值欄**全部**統一 72px（值域 0-100 的欄不拉寬）',
               vis_nums and all(n == 72 for n in vis_nums),
               '實得 %d 個數值欄，寬度集合 %s' % (len(vis_nums), sorted(set(vis_nums))))
            ck('L-0c 名稱欄彈性且比數值欄寬', w_name > 72, '名稱欄 %dpx' % w_name)

            # ══ L-1 §七之一：主計算區不橫捲 ═══════════════════════════════════
            print('\n-- L-1 ★★§七之一：post 欄群全開時，主計算區不橫捲看得完 --')
            m = pg.evaluate("""()=>{
              const t=document.querySelector('table.zt[data-zone="裁斷機"]');
              const wrap=t.closest('.ztwrap');
              const h2=[...t.querySelectorAll('thead tr.hdr2 th')];
              // 主計算區 ＝ 凍結區(2) 之後、第一個 post 欄之前
              const firstPost=t.querySelector('thead tr.hdr2 th[data-pc]');
              const idx=firstPost? h2.indexOf(firstPost) : h2.length;
              const last=h2[idx-1];
              const wr=wrap.getBoundingClientRect(), lr=last.getBoundingClientRect();
              return {right:Math.round(lr.right-wr.left), client:wrap.clientWidth,
                      scroll:Math.round(t.getBoundingClientRect().width),
                      cols:idx, lastName:last.textContent.trim()};
            }""")
            ck('L-1a ★★★主計算區最右欄（%s）的右緣 %dpx ≤ 容器可視寬 %dpx '
               '→ **不必橫捲就看得完**' % (m['lastName'], m['right'], m['client']),
               m['right'] <= m['client'],
               '主計算區共 %d 欄（含凍結區 2 欄）；整張表寬 %dpx（post 欄群才需要橫捲）'
               % (m['cols'], m['scroll']))
            ck('L-1b ★前提自證：整張表**確實**比容器寬（否則「不橫捲」是因為根本沒東西可捲）',
               m['scroll'] > m['client'] or n_posts == 0,
               '表寬 %dpx vs 容器 %dpx' % (m['scroll'], m['client']))
            shot(pg, '版面_預設收合_主計算區不橫捲')

            # ══ L-3 §七之三：post 欄群 ════════════════════════════════════════
            # ★L-3a~L-3d(預設收合成徽章／有值才顯示徽章／徽章文字／點徽章展開三欄)【作廢】【依 BT-38 / C-861(10_SPEC 8-4-4,取代 8-4-3):post 固定每組三欄、全展開、無折疊;§5-3「預設收合成徽章…點徽章展開三欄」已連帶失效;8-4-4 驗收③ 徽章節點數 = 0、展開/收合鈕節點數 = 0。徽章節點已自 ie_model_edit.html 移除】
            #   取代:post 一律全展開,該列可見 标时/理论人数/实际人数 三欄輸入格;L-3e(可編輯／鎖死二分律)不受影響,照舊量。
            print('\n-- L-3 post 欄群:恆全展開、無徽章(L-3a~d 依 BT-38 / C-861 作廢);三欄可編輯 --')
            op = pg.evaluate("""()=>{
              const t=document.querySelector('table.zt[data-zone="裁斷機"]');
              const tr=t.querySelector('tbody tr[data-seq="1"]');
              const vis=e=>e.offsetParent!==null;
              const ps=[...tr.querySelectorAll('input[class^="ps-"]')].filter(vis);
              const po=[...tr.querySelectorAll('input[class^="po-"]')].filter(vis);
              const pa=[...tr.querySelectorAll('input[class^="pa-"]')].filter(vis);
              return {ps:ps.length, po:po.length, pa:pa.length,
                      badges:document.querySelectorAll('.pbadge,.pnone').length,
                      toggles:document.querySelectorAll('[onclick*="togglePost"],[onclick*="expandAllPosts"],[data-expall]').length,
                      psEditable: ps.length? (!ps[0].disabled && !ps[0].readOnly) : false,
                      poLocked: po.length? (po[0].readOnly===true) : false};
            }""")
            # 8-4-4 驗收③:徽章節點數 = 0、展開/收合鈕節點數 = 0(規格自己的判準,不是新補的)
            ck('L-3x ★8-4-4 驗收③:徽章節點數 = 0、展開/收合鈕節點數 = 0;該列 post 三欄全可見(標時／理論／實際各 ≥1)',
               op['badges'] == 0 and op['toggles'] == 0 and op['ps'] >= 1 and op['po'] >= 1 and op['pa'] >= 1,
               '徽章 %d／展開收合鈕 %d／可見 標時 %d 理論 %d 實際 %d' % (op['badges'], op['toggles'], op['ps'], op['po'], op['pa']))
            ck('L-3e ★標時／實際可編輯、理論人數灰底鎖死（D-25 二分律）',
               op['psEditable'] and op['poLocked'],
               '標時可填=%s／理論唯讀=%s' % (op['psEditable'], op['poLocked']))
            shot(pg, '版面_post全展開')

            # ══ L-2 §七之二：橫捲時凍結區貼左不動 ═════════════════════════════
            print('\n-- L-2 ★§七之二：橫捲時序號與部件名稱貼左不動 --')
            # (原先這裡先「⊞ 展開全部」:已隨徽章一併移除,post 恆全展開——【依 BT-38 / C-861(10_SPEC 8-4-4,取代 8-4-3)…)
            # ★2026-10-14 中樞裁示(L-2b/L-2c 改測試不改程式):
            #   ① 量【未取整】的 getBoundingClientRect().left(⑨第7條:取整只在顯示層,判準不得用取整值);
            #   ② L-2b 照 47-12【二】②(C-1249 更正後)判:凍結欄 left 在各 scrollLeft 下【散度 < 1 px 且與 -scrollLeft 不線性】;
            #   ③ L-2c 部件欄的實際位置 = 序號欄 76 + 材料欄 120 = 196(C-1371:材料排在部件前面、一起凍結;
            #      見 10_SPEC 47-12a 與 ie_model_edit.html `.zt.zt-lead .frz-2{left:196px}`),不是舊的 76。
            sc = pg.evaluate("""()=>{
              const t=document.querySelector('table.zt[data-zone="裁斷機"]');
              const wrap=t.closest('.ztwrap');
              const seqTd=t.querySelector('tbody tr[data-seq="1"] td.frz-1');
              const matLeadTd=t.querySelector('tbody tr[data-seq="1"] td.frz-m');
              const nameTd=t.querySelector('tbody tr[data-seq="1"] td.frz-2');
              const matTd=t.querySelector('tbody tr[data-seq="1"] td:not(.frz)');
              const base=()=>wrap.getBoundingClientRect().left+wrap.clientLeft;   // 容器內緣(扣掉邊框),未取整
              const rel=e=>e.getBoundingClientRect().left-base();
              const right=e=>e.getBoundingClientRect().right-base();
              const maxSl=wrap.scrollWidth-wrap.clientWidth;
              const steps=[0,100,Math.round(maxSl/2),maxSl];
              const rows=[];
              for(const sl of steps){
                wrap.scrollLeft=sl;
                rows.push({sl:wrap.scrollLeft,seq:rel(seqTd),name:rel(nameTd),mat:rel(matTd),
                           lead:matLeadTd?rel(matLeadTd):null,
                           seqR:right(seqTd),nameR:right(nameTd),matR:right(matTd)});
              }
              return {rows, scrolled:wrap.scrollLeft, client:wrap.clientWidth, hasLead:!!matLeadTd};
            }""")
            _rows = sc['rows']
            _first, _last = _rows[0], _rows[-1]
            _span = _last['sl'] - _first['sl']
            def _div(k):
                v = [r[k] for r in _rows]
                return max(v) - min(v)
            def _linear(k):   # 與 -scrollLeft 線性 = 每一步位移 ≈ 捲動量(真的沒固定)
                return all(abs((r[k] - _first[k]) + (r['sl'] - _first['sl'])) < 1.0 for r in _rows[1:])
            sc['after'] = {'seq': _last['seq'], 'name': _last['name'], 'mat': _last['mat'],
                           'seqR': _last['seqR'], 'nameR': _last['nameR'], 'matR': _last['matR']}
            sc['before'] = {'seq': _first['seq'], 'name': _first['name'], 'mat': _first['mat']}
            ck('L-2a ★前提自證：真的捲得動（scrollLeft ＝ %d）' % sc['scrolled'],
               sc['scrolled'] > 100, 'scrollLeft=%d' % sc['scrolled'])
            ck('L-2b ★★橫捲過程中**序號欄**固定在左緣:未取整 left 散度 < 1 px、與 -scrollLeft 不線性、整格在可視範圍內',
               _div('seq') < 1.0 and not _linear('seq') and 0 < _last['seqR'] <= sc['client'],
               '序號欄 left 各步=%s（散度 %.4f px；scrollLeft 走 %d px；線性=%s；右緣 %.2f／可視寬 %d）'
               % ([round(r['seq'], 4) for r in _rows], _div('seq'), _span, _linear('seq'), _last['seqR'], sc['client']))
            ck('L-2c ★★橫捲過程中**部件名稱欄**固定在材料欄右邊(實際位置 = 序號 76 + 材料 120 = 196,C-1371):散度 < 1 px、不線性、相對序號欄 = 196±1',
               sc['hasLead'] and _div('name') < 1.0 and not _linear('name')
               and abs((_last['name'] - _last['seq']) - 196) < 1.0 and 196 < _last['nameR'] <= sc['client'],
               '部件欄 left 各步=%s（散度 %.4f px；線性=%s；相對序號欄 %.4f（應 196）；右緣 %.2f；有材料前置欄=%s）'
               % ([round(r['name'], 4) for r in _rows], _div('name'), _linear('name'), _last['name'] - _last['seq'], _last['nameR'], sc['hasLead']))
            ck('L-2d ★★前提自證：**非凍結欄真的被捲出畫面左邊**（否則上面兩條是空測）；選別度:該欄散度 > 100 px 且與 -scrollLeft 線性',
               sc['after']['matR'] < 0 and _div('mat') > 100 and _linear('mat'),
               '材料類別欄 捲前 x=%.2f → 捲後 x=%.2f（右緣 %.2f ＜ 0 ＝ 已捲出去；散度 %.1f；線性=%s）'
               % (sc['before']['mat'], sc['after']['mat'], sc['after']['matR'], _div('mat'), _linear('mat')))
            shot(pg, '版面_橫捲到底_凍結區貼左不動')
            pg.evaluate("()=>document.querySelectorAll('.ztwrap').forEach(w=>w.scrollLeft=0)")

            # ══ L-4 §七之四：分區小計在標題列右側且數字正確 ═══════════════════
            print('\n-- L-4 分區小計在標題列右側，數字對得上後端 --')
            zt = pg.locator('tr.zone-h[data-zone-h="裁斷機"] td[data-zone-th]').inner_text()
            zsec = pg.locator('span[data-zone-sec="裁斷機"]').inner_text()
            back_sec = zcut.get('zone_ie_sec')
            back_th = zcut.get('zone_theory')
            ck('L-4a ★分區小計就在**標題列**上（收合分區也還看得到）',
               pg.locator('tr.zone-h[data-zone-h="裁斷機"] td[data-zone-th]').is_visible()
               and pg.locator('span[data-zone-sec="裁斷機"]').is_visible(),
               'IE秒 %r／理論人數 %r' % (zsec, zt))
            ck('L-4b ★★分區小計數字 ＝ 後端 `zone_ie_sec` %.4f／`zone_theory` %.4f'
               % (back_sec, back_th),
               # ★【已驗 2026-10-13】原「已改未驗」(中樞 20261012_0850 條 4)已清:P1 依 C-310 更新期望值、L-0a 依 03部 A4 更新(76px)、
               #   徽章斷言依 BT-38/C-861 作廢後,本檔不再於 L-3 中止,L-4b 實跑到且綠(畫面 299.6／10.0 對後端 299.6000／9.9867)。
               #   ★(2026-10-14)L-2b/L-2c 已依中樞裁示改測試(未取整值、47-12【二】② 口徑、部件欄實際位置 196/C-1371)。
               # ★取樣來源修正 2026-10-12(中樞 20261012 條 2;⑨第7條『取整只在顯示層』+ C-944 一位小數):畫面值只比到顯示精度(≤0.05),後端值才比完整精度。
               abs(float(zsec) - back_sec) <= 0.05 + 1e-9 and abs(float(zt) - back_th) <= 0.05 + 1e-9,
               '畫面 IE秒 %s vs 後端 %.4f；畫面理論 %s vs 後端 %.4f'
               % (zsec, back_sec, zt, back_th))

            # ══ L-5 §七之七：Tab 跳過灰底／Enter 提交／Escape 取消 ═════════════
            print('\n-- L-5 互動層：Tab 跳過灰底／Enter 提交／Escape 取消 --')
            grey = pg.evaluate("""()=>{
              const g=[...document.querySelectorAll('#grid :is(input,select).st-out, #grid :is(input,select).th-out,'
                       +' #grid :is(input,select).tg-out')];
              return {n:g.length, bad:g.filter(e=>e.tabIndex!==-1||!e.disabled).length};
            }""")
            ck('L-5a ★★Tab **跳過灰底欄**：所有衍生欄 `tabindex=-1` 且 disabled '
               '（結構上跳過，不靠事件攔截 —— 攔截漏一個分支就破功且是安靜的）',
               grey['n'] > 0 and grey['bad'] == 0,
               '灰底欄 %d 個／不合格 %d 個' % (grey['n'], grey['bad']))
            lay = pg.locator(Z + 'tbody tr[data-seq="1"] :is(input,select).lay')
            lay.click(); lay.press('Control+a'); lay.press_sequentially('9', delay=15)
            pg.wait_for_timeout(250)
            v_after_type = lay.input_value()
            lay.press('Escape'); pg.wait_for_timeout(250)
            v_after_esc = lay.input_value()
            ck('L-5b ★★Escape ＝ 取消：把這一格**還原成進頁時的值**（不是清空）',
               v_after_type == '9' and v_after_esc == '4',
               '打成 %r → Escape 後 %r（進頁時是 4）' % (v_after_type, v_after_esc))
            ac = pg.locator(Z + 'tbody tr[data-seq="1"] :is(input,select).ac')
            ac.click(); ac.press('Control+a'); ac.press_sequentially('7', delay=15)
            pg.wait_for_timeout(200)
            ac.press('Enter'); pg.wait_for_timeout(1600)
            msg = pg.locator('#msg').inner_text()
            st3, w3 = call(base, '/api/model/%d/ie?eolr=%d&segment=cutting' % (MID, EOLR), ed)
            zc = next((z for z in w3.get('zones', []) if z.get('zone') == '裁斷機'), {})
            r1 = next((r for r in (zc.get('rows') or []) if r.get('seq') == 1), {})
            ck('L-5c ★★Enter ＝ 提交：按下去**真的存進去**（實際人數 ＝ 7）',
               '已儲存' in msg and float(r1.get('actual_operators') or -1) == 7.0,
               '#msg %r／庫內實得 %r' % (msg, r1.get('actual_operators')))

            # ══ L-6 §五 狀態層：元件都在（十一種狀態的畫面骨架）═══════════════
            print('\n-- L-6 狀態層：十一種狀態的畫面元件 --')
            have = pg.evaluate("""()=>({
              offbar: !!document.getElementById('offbar'),
              rejectbar: !!document.getElementById('rejectbar'),
              badnote: !!document.getElementById('badnote'),
              lockbar: !!document.getElementById('lockbar'),
              savebtn: !!document.getElementById('btn-save'),
              newrow: document.querySelectorAll('tr[data-newrow="1"]').length,
              dash: document.body.innerText.indexOf('—')>=0
            })""")
            ck('L-6a 狀態元件齊：離線橫幅／駁回原因／必填指名／鎖定橫幅／存檔鈕',
               all(have[k] for k in ('offbar', 'rejectbar', 'badnote', 'lockbar', 'savebtn')),
               str(have))
            ck('L-6b ★「分區 0 列」：分區仍顯示，底下只有一行空白新增列（%d 個）'
               % have['newrow'], have['newrow'] >= 1, '空白新增列 %d 個' % have['newrow'])
            ck('L-6c ★無值一律顯示「—」不顯示 0（§五末行）', have['dash'], '頁面含「—」')
            ck('L-Z 全程 0 個 JS 例外', not errs, '實得 %d 個：%s' % (len(errs), errs[:2]))
            shot(pg, '版面_互動與狀態')
            br.close()

    finally:
        try:
            srv.terminate(); srv.wait(timeout=10)
        except Exception:
            try:
                srv.kill()
            except Exception:
                pass
        for s in ('', '-shm', '-wal'):
            try:
                os.remove(WORK + s)
            except OSError:
                pass

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('I-UI 介面層驗收： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('★未涵蓋：§七之六 三語切換（隊列 5）')
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
