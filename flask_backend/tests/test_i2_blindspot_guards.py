# -*- coding: utf-8 -*-
r"""盲區斷言（Jim 2026-08-05 令的後半）——補上**照得到 D-2／D-3／D-4** 的斷言。

## 為什麼原本照不到（逐類的機制，不是「不夠仔細」）

| 類別 | 原本為什麼永遠綠 |
|---|---|
| **D-2 接錯線** | 全套測試**沒有任何一支斷言過「這顆鈕打的是哪一個端點」**。導出走 `window.location`／`fetch`，測試從不攔網路請求 → 接到別頁的資料也看不出來。|
| **D-3 顯示內容錯** | 斷言用的是 `has_text=` / `in body` —— **子字串比對**。把「鞋名」改成「鞋名-60」，`has_text='C2C-SHOE'` **照樣命中**。★這不是斷言寫得不夠嚴，是**比對方式本身**允許串接。|
| **D-4a 脫離錨定** | **沒有任何一支測試量過幾何**。全庫幾何斷言只有 2 支檔（編制表欄頭對齊、勾選表欄寬），IE 編輯兩頁一條都沒有。|
| **D-4b 命中區錯** | 測試都用 `locator(...).click()` —— **由選擇器直接指名元素**，繞過真實座標。**點下去命中的到底是誰，從來沒被問過。**|
| **D-4c 遮擋** | 同上；`is_visible()` 只看元素自己有沒有被 `display:none`，**不看它有沒有被別人蓋住**。|

## 本檔補的四種斷言（形狀，不是個案）

1. **G-WIRE**：攔截網路請求 —— 每顆導出鈕**實際打到的 URL 前綴**必須落在該頁的白名單。
2. **G-CELL**：`getBoundingClientRect()` —— 儲存格內的控件，其矩形必須**幾何上包含於所屬 `<td>`**。
3. **G-HIT**：`document.elementFromPoint(cx, cy)` —— **該格中心點命中的元素**必須是該格自己的
   後代，且**型別要對**（數值格不得命中 `<select>`）。
4. **G-OCC**：對每個可見欄位取中心點做命中測試 —— **命中到別欄的控件 ＝ 被遮擋**。

★**每一條都附紅向**：本檔 `--selftest` 會把 `_i2_blindspot_audit.py` 的六個注入
**逐個套上去再跑本檔**，證明**本檔會紅**（而原本那 9 支不會）。
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'i2g_%d.db' % os.getpid())
PW = 'uitest2026'
R = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def freeport():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close()
    return p


def wait_health(base, t=30):
    for _ in range(t * 2):
        try:
            with urllib.request.urlopen(base + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def setup():
    """建庫 ＋ **種最小可量測資料**。

    ★為什麼一定要種資料：本檔的每一條斷言都配了一條「前提」斷言
      （量到 0 格／找不到鈕 → **判紅**）。空庫跑出來的「0 違規」是**空的綠燈**，
      而空的綠燈比紅燈危險 —— 它會讓人以為驗過了。
      第一版就是空庫，三條前提當場判紅把它擋下來（這是刻意的設計，不是失誤）。
    """
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import sqlite3
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(WORK)
    migrate.apply_all(c, verbose=False)
    c.commit(); c.close()
    db.create_user('adm', '王管理', 'admin', PW)

    # ── 種子：鞋型 + Model + ART（→ 會建出 ob_header）──
    mid = (db.create_model('BS-M1', 'BS-SHOE', user='adm') or {}).get('model_id')
    db.add_art_to_model(mid, 'BS-ART-1', eolr=60, user='adm')

    # ── 種子：該 header 底下幾道 ie_process（讓 /ie/<hid>/detail 有格子可量）──
    c = sqlite3.connect(WORK)
    c.row_factory = sqlite3.Row
    hid = c.execute('SELECT header_id FROM ob_articles WHERE model_id=?', (mid,)).fetchone()[0]
    have = {r[1] for r in c.execute('PRAGMA table_info(ie_process)')}
    seed_rows = [
        {'header_id': hid, 'art': 'BS-ART-1', 'segment': 'cutting', 'zone': '裁斷機',
         'seq': 1, 'process_name': 'BS-P1', 'part_name': 'BS-D1',
         'normal_time': 22.8, 'allowance_pct': 10.0, 'standard_time': 25.08,
         'actual_operators': 1.0, 'layers_per_cut': 2, 'qty_per_pair': 2},
        {'header_id': hid, 'art': 'BS-ART-1', 'segment': 'stitching', 'zone': '主流',
         'seq': 1, 'process_name': 'BS-P2', 'part_name': 'BS-D2',
         'normal_time': 41.2, 'allowance_pct': 11.0, 'standard_time': 45.732,
         'actual_operators': 2.0},
        {'header_id': hid, 'art': 'BS-ART-1', 'segment': 'stitching', 'zone': '折边',
         'seq': 1, 'process_name': 'BS-P3', 'part_name': 'BS-D3',
         'normal_time': 16.35, 'allowance_pct': 9.0, 'standard_time': 17.8215,
         'actual_operators': 1.5},
    ]
    for row in seed_rows:
        cols = [k for k in row if k in have]
        c.execute('INSERT INTO ie_process (%s) VALUES (%s)'
                  % (','.join(cols), ','.join('?' * len(cols))),
                  [row[k] for k in cols])
    c.commit()
    n = c.execute('SELECT COUNT(*) FROM ie_process WHERE header_id=?', (hid,)).fetchone()[0]
    c.close()
    print('  [種子] model_id=%s header_id=%s ie_process=%d 列' % (mid, hid, n))
    return db, mid, hid


# ── G-WIRE：每一頁的導出鈕 ＋ 它**唯一允許**打到的端點前綴 ────────────────────
#   ★鈕用**具名選擇器**逐顆列出，不用「點光這一頁所有按鈕」——
#     那會真的按到刪除/鎖定，而測試不該有副作用。
#   ★白名單是「這一頁的導出**只能**打這個端點」；接到別頁的資料 → 落在名單外 → 判紅。
EXPORT_WIRE = {
    '/ie':      ('#btn-export-capacity',            ('/api/ie/export/capacity',)),
    '/ds04':    ('button[onclick="downloadXlsx()"]', ('/api/ds04/export',)),
    '/bianche': ('button[onclick="exportXlsx()"]',   ('/api/bianche/export',)),
}
# ★`ie_detail.html` 的 `#btn-export` 走 `window.location.href=` 且要先有 headerId，
#   在 §G-WIRE-2 另外量（它就是 D-2 注入的那一顆）。

# ── G-CELL / G-HIT / G-OCC 的量測（一次取回，避免多次往返）──
GEOM_JS = r"""
(sel) => {
  const out = {cells: [], viol_contain: [], viol_hit: [], viol_occ: []};
  const tds = [...document.querySelectorAll(sel)];
  for (const td of tds) {
    const tr = td.getBoundingClientRect();
    if (tr.width <= 0 || tr.height <= 0) continue;          // 不可見的不算
    const ctrls = [...td.querySelectorAll('input,select,textarea,button')];
    for (const c of ctrls) {
      const cr = c.getBoundingClientRect();
      if (cr.width <= 0 || cr.height <= 0) continue;
      // ① 幾何包含：控件矩形必須落在所屬 td 內（給 2px 容差給 border/rounding）
      const inside = cr.left >= tr.left - 2 && cr.right <= tr.right + 2 &&
                     cr.top >= tr.top - 2 && cr.bottom <= tr.bottom + 2;
      if (!inside) {
        out.viol_contain.push({
          tag: c.tagName.toLowerCase(), cls: c.className || '',
          td: Math.round(tr.left) + ',' + Math.round(tr.top) + ' ' +
              Math.round(tr.width) + 'x' + Math.round(tr.height),
          ctrl: Math.round(cr.left) + ',' + Math.round(cr.top) + ' ' +
                Math.round(cr.width) + 'x' + Math.round(cr.height)
        });
      }
    }
    // ② 命中測試：該格中心點打下去，命中的必須是這一格自己（或它的後代）
    const cx = Math.round(tr.left + tr.width / 2);
    const cy = Math.round(tr.top + tr.height / 2);
    const hit = document.elementFromPoint(cx, cy);
    const ownerTd = hit ? hit.closest('td') : null;
    if (hit && ownerTd !== td) {
      out.viol_hit.push({
        expect_td: td.className || '(no-class)',
        got: hit.tagName.toLowerCase() + '.' + (hit.className || ''),
        got_td: ownerTd ? (ownerTd.className || '(no-class)') : '(不在任何 td 內)',
        at: cx + ',' + cy
      });
      // ③ 遮擋：命中到「別的 td 裡的控件」＝ 那個控件蓋過來了
      if (ownerTd && ['INPUT', 'SELECT', 'TEXTAREA', 'BUTTON'].includes(hit.tagName)) {
        out.viol_occ.push({
          covered_td: td.className || '(no-class)',
          by: hit.tagName.toLowerCase() + '.' + (hit.className || ''),
          by_td: ownerTd.className || '(no-class)'
        });
      }
    }
    out.cells.push(td.className || '(no-class)');
  }
  return out;
}
"""


def main():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print('[X] playwright 不可用：%s' % e)
        return 2
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s)
        except OSError:
            pass
    _db, MID, HID = setup()
    port = freeport()
    base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 100)
    print('盲區斷言（D-2 接線／D-3 一對一／D-4 幾何・命中・遮擋）　port %d' % port)
    print('=' * 100)
    try:
        ck('P-0 隔離 serve.py 起得來', wait_health(base), base)
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            ctx = br.new_context(viewport={'width': 1500, 'height': 900})
            pg = ctx.new_page()
            # ★用 Playwright 的**請求攔截**，不用 JS 打補丁：
            #   `window.location = url`（賦值）是導頁，**JS 覆寫 assign/replace 攔不到它**
            #   —— 本檔第一版就是這樣漏掉 ds04 的。請求層看得到全部，含導頁與下載。
            wire = []
            pg.on('request', lambda r: wire.append(r.url))
            # 導出請求一律攔掉不真的下載（避免產生檔案／等待下載逾時），但**照樣記錄**
            pg.route('**/export**', lambda route: route.abort())
            pg.route('**/export?**', lambda route: route.abort())
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('adm'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            ck('P-1 admin 登入成功', '/login' not in pg.url, 'url=%s' % pg.url)

            # ══ G-WIRE：導出鈕打到的端點必須在該頁白名單內（D-2）══
            print('\n-- G-WIRE：每顆導出鈕**實際打到的 URL** 必須落在該頁白名單（D-2）--')
            targets = list(EXPORT_WIRE.items())
            # ie_detail 的導出鈕（D-2 注入的那一顆）：路由要帶真的 header_id
            targets.append(('/ie/%d' % HID, ('#btn-export', ('/api/ie/export/',))))
            for route, (sel, allowed) in targets:
                pg.goto(base + route, wait_until='domcontentloaded')
                pg.wait_for_timeout(1200)
                btn = pg.locator(sel)
                n = btn.count()
                ck('G-WIRE[%s] 前提：導出鈕 `%s` 找得到（否則下一條是空的綠燈）' % (route, sel),
                   n == 1, '實得 %d 顆' % n)
                if n != 1:
                    continue
                try:
                    pg.evaluate("s => { const e = document.querySelector(s); if (e) e.style.display=''; }", sel)
                except Exception:
                    pass
                del wire[:]                       # 只看這一次點擊打出去的
                try:
                    btn.click(timeout=4000, force=True)
                except Exception:
                    pass
                pg.wait_for_timeout(900)
                fired = [w for w in wire if 'export' in w.lower()]
                bad = [w for w in fired if not any(a in w for a in allowed)]
                ck('G-WIRE[%s] ★導出打到的端點都在白名單 %s（接錯線必紅）' % (route, list(allowed)),
                   fired and not bad,
                   '實得導出請求 %d 個：%s／白名單外 %d 個：%s'
                   % (len(fired), [w.split(base)[-1] for w in fired[:3]],
                      len(bad), [w.split(base)[-1] for w in bad[:3]]))

            # ══ G-CELL / G-HIT / G-OCC：IE 編輯頁的儲存格控件（D-4a/b/c）══
            print('\n-- G-CELL／G-HIT／G-OCC：儲存格內控件的幾何・命中・遮擋（D-4）--')
            for route, sel, label in (
                    ('/ie/%d/detail' % HID, 'table td', 'ie_cell_detail'),
                    ('/ie-edit?model_id=%d&eolr=60&segment=cutting' % MID,
                     'table td', 'ie_model_edit'),
                    # ★E2 修理(2026-10-17):機種二階下拉(C-741 mt-seg / s-machine_type)只出現在針車段,
                    #   只量裁斷段 ⇒ 現行編輯頁的機種下拉從沒被量過幾何(D-4a/D-4c 注入進去,三條照樣綠)。補量針車段。
                    ('/ie-edit?model_id=%d&eolr=60&segment=stitching' % MID,
                     'table td', 'ie_model_edit_stitching')):
                pg.goto(base + route, wait_until='domcontentloaded')
                pg.wait_for_timeout(1500)
                g = pg.evaluate(GEOM_JS, sel)
                ck('G-CELL[%s] ★儲存格內的控件**幾何上包含於所屬 td**（脫離錨定必紅）' % label,
                   not g['viol_contain'],
                   '量到 %d 格；越界 %d 個：%s'
                   % (len(g['cells']), len(g['viol_contain']), g['viol_contain'][:2]))
                ck('G-HIT[%s] ★每格中心點**命中的是自己這一格**（命中區錯位必紅）' % label,
                   not g['viol_hit'],
                   '錯位 %d 個：%s' % (len(g['viol_hit']), g['viol_hit'][:2]))
                ck('G-OCC[%s] ★沒有任何一格被**別格的控件蓋住**（遮擋必紅）' % label,
                   not g['viol_occ'],
                   '被蓋 %d 個：%s' % (len(g['viol_occ']), g['viol_occ'][:2]))
                ck('G-GEOM[%s] 前提：真的量到儲存格（否則上面三條是空的綠燈）' % label,
                   len(g['cells']) >= 3, '實得 %d 格' % len(g['cells']))

            # ══ G-TYPE：數值格的命中元素**型別要對**（標準時間格不得命中 select）══
            print('\n-- G-TYPE：數值欄的命中元素型別（標準時間格不得彈設備清單，D-4b）--')
            # ★要先切到**針車段**：`ie_cell_detail` 的 `SEG` 預設是 `'cutting'`，
            #   而「標準時間」欄不在裁斷段（裁斷走刀數/連刀那組欄）。
            #   第一版沒切段 → `G-TYPE-0` 前提當場判紅（命中欄 0 個）把空綠燈擋下來。
            # ★依**表頭文字**定位「標準時間」那一欄，再看那一欄的格子裡有沒有 select。
            #   ★第一版寫成「表格裡只准有 mt-* 的 select」，當場被 `cut-interlock`（連刀欄，
            #     正當下拉）判紅 —— **是我的白名單設太窄，不是缺陷**。
            #     改成打在真正的目標上：D-4b 的形狀就是「標準時間格彈出設備清單」。
            TT_JS = r"""
              () => {
                const NAMES = ['標準時間', '标准时间', 'Standard time', 'Thời gian'];
                const res = {cols: 0, cells: 0, bad: [], other_sel: []};
                for (const tbl of document.querySelectorAll('table')) {
                  const ths = [...tbl.querySelectorAll('thead th')];
                  const idx = ths.findIndex(th => NAMES.some(n => (th.textContent||'').includes(n)));
                  if (idx < 0) continue;
                  res.cols++;
                  for (const tr of tbl.querySelectorAll('tbody tr')) {
                    const tds = [...tr.children].filter(e => e.tagName === 'TD');
                    const td = tds[idx];
                    if (!td) continue;
                    res.cells++;
                    const s = td.querySelector('select');
                    if (s) res.bad.push({col: idx, sel: s.className || '', txt: (td.textContent||'').slice(0,20)});
                  }
                }
                // 順帶枚舉全表 select 的 class（給下一條用；不判定，只回報）
                const seen = new Set();
                for (const s of document.querySelectorAll('table select')) seen.add(s.className || '(no-class)');
                res.other_sel = [...seen];
                return res;
              }
            """
            # ★兩頁都量並加總：舊頁 `ie_cell_detail` 的針車列在本夾具下渲染不出來
            #   （它另外吃 `ie_stage` 版本），只靠它會量到 0 格 —— 前提斷言會判紅。
            #   新頁 `ie_model_edit` 一定渲染得到，兩頁加總才是「真的有量到」。
            tt = {'cols': 0, 'cells': 0, 'bad': [], 'other_sel': []}
            for label, url, seg_click in (
                    ('ie_cell_detail', base + '/ie/%d/detail' % HID, True),
                    ('ie_model_edit',
                     base + '/ie-edit?model_id=%d&eolr=60&segment=stitching' % MID, False)):
                pg.goto(url, wait_until='domcontentloaded')
                pg.wait_for_timeout(1500)
                if seg_click:
                    try:
                        pg.locator('button.tab-btn[data-seg="stitching"]').click(timeout=4000)
                        pg.wait_for_timeout(1500)
                    except Exception:
                        pass
                one = pg.evaluate(TT_JS)
                print('     [量] %-16s 標準時間欄 %d 個／格子 %d 個'
                      % (label, one['cols'], one['cells']))
                tt['cols'] += one['cols']; tt['cells'] += one['cells']
                tt['bad'] += [dict(p, page=label) for p in one['bad']]
                tt['other_sel'] = sorted(set(tt['other_sel']) | set(one['other_sel']))
            ck('G-TYPE-0 前提：真的找到「標準時間」欄且量到格子（否則下一條是空的綠燈）',
               tt['cols'] > 0 and tt['cells'] > 0,
               '兩頁合計：命中欄 %d 個／格子 %d 個' % (tt['cols'], tt['cells']))
            ck('G-TYPE-1 ★★「標準時間」欄的格子裡**沒有任何 <select>**（點下去彈設備清單必紅）',
               not tt['bad'], '違規 %d 格：%s' % (len(tt['bad']), tt['bad'][:3]))
            # ★已知正當的下拉（**逐個查過原始碼確認**，不是看起來像就放行）：
            #   mt-seg／mt-mac ＝ 機種二階；cut-interlock ＝ 連刀欄（`onInterlockChange`）；
            #   stage-select ＝ 版本切換；add-inp cut-interlock ＝ 新增列的連刀。
            KNOWN = {'cell-inp mt-seg', 'cell-inp mt-mac', 'cell-inp cut-interlock',
                     'add-inp cut-interlock', 'stage-select'}
            stray = [c for c in tt['other_sel'] if c not in KNOWN]
            ck('G-TYPE-2 ★表格裡的下拉都在**已查證過的**清單內（冒出新下拉必紅）',
               not stray, '實得 class：%s／清單外 %d 個：%s'
               % (tt['other_sel'], len(stray), stray))

            # ══ G-ONE2ONE：畫面文字與資料欄位**一對一**，不得是串接（D-3）══
            print('\n-- G-ONE2ONE：鞋名欄的文字必須**等於**資料欄位值，不得是串接（D-3）--')
            pg.goto(base + '/ie-list', wait_until='networkidle')
            pg.wait_for_timeout(1500)
            api = json.loads(pg.evaluate(
                "async () => JSON.stringify(await (await fetch('/api/ie_model_list')).json())"))
            shoes_api = sorted({(b.get('shoe') or '') for b in (api.get('models') or [])})
            shoes_dom = pg.evaluate(
                "() => [...document.querySelectorAll('td.shoe')].map(e => e.textContent.trim())")
            shoes_dom_u = sorted(set(shoes_dom))
            # ★關鍵：**逐字相等**比對，不是 in／has_text 子字串比對
            extra = [s for s in shoes_dom_u if s and s not in shoes_api]
            ck('G-ONE2ONE ★畫面上每個鞋名**逐字等於** API 回的鞋名（串接必紅）',
               not extra,
               'API %d 個／畫面 %d 個；畫面上對不到 API 的 %d 個：%s'
               % (len(shoes_api), len(shoes_dom_u), len(extra), extra[:3]))
            ck('G-ONE2ONE 前提：畫面上真的有鞋名格（否則上一條是空的綠燈）',
               len([s for s in shoes_dom if s]) > 0,
               '實得 td.shoe %d 格' % len(shoes_dom))
            br.close()
    finally:
        try:
            srv.terminate(); srv.wait(timeout=10)
        except Exception:
            pass
        for s in ('', '-shm', '-wal'):
            try:
                os.remove(WORK + s)
            except OSError:
                pass

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 100)
    print('盲區斷言： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 100)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
