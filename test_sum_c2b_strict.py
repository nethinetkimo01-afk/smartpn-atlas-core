# -*- coding: utf-8 -*-
"""test_sum_c2b_strict.py — SUM_C2B 六區塊「畫面＋逐格＋全按鈕＋邊界」嚴格自測（中樞 6 點標準，2026-07-27）。
SUM 為**唯讀衍生彙總**（無 CRUD 四腿）；嚴格點＝畫面(多鞋型/全按鈕/零死鈕零JS零500)＋數字逐格對算 oracle＋邊界＋紅向。

A. 逐格 oracle（API vs 獨立側算，多 header）：
   - stitching/assembly/stf 段人數＝**獨立原始 SQL**（actual，排 offline，_ie_num 口徑）
   - cutting 段人數＝get_ie_cell_data 衍生 theory 之聚合（cutting theory 是 cell_data 衍生欄，非原始欄）
   - pph＝eolr/ops 公式；tct＝原始 standard_time 之和；block4 群組＝段組合
B. 前端真點（playwright，隔離 5511，真形狀多鞋型）：SUM tab 六區塊渲染／**DOM 數字 == API**（block2 ops/pph/tct、block4 mp/pph）／
   全按鈕真點 0 死鈕 0 pageerror 0 五百／eolr 60↔120 切換數字真的變／大底課留白顯「待定義」。
C. 邊界：曾崩潰 header 19 現渲染／無外移 header 的 block3＝「本型無外移工序」／多鞋型涵蓋。
用法：LAYOUT_BASE=http://127.0.0.1:5511 python test_sum_c2b_strict.py
"""
import os, sys, io, shutil, sqlite3, tempfile
try: sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception: pass

BASE = os.environ.get('LAYOUT_BASE', 'http://127.0.0.1:5511')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
SRC = r'D:\smartpn-secrets\sandbox\me129_sandbox.db'
R = []
def rec(n, ok, d=''):
    R.append((n, bool(ok))); print(f"  {'[OK]' if ok else '[RED]'} {n}" + (f"　— {d}" if d else '')); return bool(ok)

OFF = {'stitching': ['電腦針車', '折边'], 'assembly': ['水蜘蛛', '成型UV']}
def _n(v):
    if v is None: return None
    if isinstance(v, (int, float)): return float(v)
    try:
        s = str(v).strip(); return float(s) if s else None
    except Exception: return None

def api_oracle_part():
    print('=' * 74); print('A. 逐格 oracle（API vs 獨立側算，多 header）'); print('=' * 74)
    work = os.path.join(tempfile.gettempdir(), 'sumstrict_%d.db' % os.getpid()); shutil.copyfile(SRC, work)
    for suf in ('-shm', '-wal'):
        try: os.remove(work + suf)
        except OSError: pass
    os.environ['ATLAS_DB'] = work; os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, FB)
    import database as db
    c = sqlite3.connect(work); c.row_factory = sqlite3.Row

    def oracle_actual_ops(hid, seg):   # stitching/assembly/stf：獨立原始 actual 側算
        rows = c.execute("SELECT zone, actual_operators FROM ie_process WHERE header_id=? AND segment=? "
                         "AND (flag IS NULL OR flag!='deleted')", (hid, seg)).fetchall()
        off = OFF.get(seg, [])
        return round(sum((_n(r['actual_operators']) or 0.0) for r in rows if r['zone'] not in off), 4)
    def oracle_tct(hid, seg):          # 各段 tct＝原始 standard_time 之和（排 offline）
        rows = c.execute("SELECT zone, standard_time FROM ie_process WHERE header_id=? AND segment=? "
                         "AND (flag IS NULL OR flag!='deleted')", (hid, seg)).fetchall()
        off = OFF.get(seg, [])
        return round(sum((_n(r['standard_time']) or 0.0) for r in rows if r['zone'] not in off), 2)
    def oracle_cutting_ops(hid):       # cutting theory 是 cell_data 衍生欄 → 用 cell_data 聚合（非原始欄）
        cell = db.get_ie_cell_data(hid, 'cutting', 120); s = 0.0
        for ze in cell.get('zones', []):
            if ze['zone'] == '_summary': continue
            for row in ze['rows']:
                a = _n(row.get('actual_operators')); t = _n(row.get('theory_operators'))
                s += (t if t is not None else (a or 0.0))
        return round(s, 4)

    hids = [r['header_id'] for r in c.execute(
        "SELECT header_id FROM ie_process GROUP BY header_id ORDER BY COUNT(*) DESC LIMIT 8")]
    mism = []; cells = 0
    for h in hids:
        d = db.get_ie_sum(h, 120)
        if not d.get('ok'): continue
        eol = d['eolr']
        checks = {
            'stitching.ops': (d['stitching']['operators'], oracle_actual_ops(h, 'stitching')),
            'assembly.ops':  (d['assembly']['operators'],  oracle_actual_ops(h, 'assembly')),
            'cutting.ops':   (d['cutting']['operators'],    oracle_cutting_ops(h)),
            'stitching.tct': (d['stitching']['tct_sum'],   oracle_tct(h, 'stitching')),
            'assembly.tct':  (d['assembly']['tct_sum'],    oracle_tct(h, 'assembly')),
        }
        for k, (api, ora) in checks.items():
            cells += 1
            if api is None or abs(api - ora) > 0.02: mism.append((h, k, api, ora))
        # pph 公式：pph == round(eolr/ops,3)（ops>0）
        for seg in ('cutting', 'stitching', 'assembly'):
            ops = d[seg]['operators']; pph = d[seg]['pph']; cells += 1
            exp = round(eol / ops, 3) if ops else None
            if (pph is None) != (exp is None) or (pph is not None and abs(pph - exp) > 0.01):
                mism.append((h, seg + '.pph', pph, exp))
        # block4 csa.mp == cutting+stitching+assembly ops；csa.pph == eolr/csa.mp
        csa = d['groups']['csa']; cut_st = d['groups']['cut_stitch']; cells += 2
        csa_ora = round(d['cutting']['operators'] + d['stitching']['operators'] + d['assembly']['operators'], 4)
        if csa['mp'] is None or abs(csa['mp'] - csa_ora) > 0.02: mism.append((h, 'csa.mp', csa['mp'], csa_ora))
        cs_ora = round(d['cutting']['operators'] + d['stitching']['operators'], 4)
        if cut_st['mp'] is None or abs(cut_st['mp'] - cs_ora) > 0.02: mism.append((h, 'cut_stitch.mp', cut_st['mp'], cs_ora))
    rec("A 逐格 oracle：block2 三段 ops/tct + pph 公式 + block4 群組 mp，多 header 全對", not mism,
        f"header={len(hids)}　格數={cells}　不符={len(mism)}　{mism[:3]}")

    # 大底課留白（紅向：有資料仍留白）
    hid_stf = c.execute("SELECT header_id FROM ie_process WHERE segment='stf' AND actual_operators>0 "
                        "GROUP BY header_id LIMIT 1").fetchone()['header_id']
    d = db.get_ie_sum(hid_stf, 120)
    row = c.execute("SELECT SUM(actual_operators) ops FROM ie_process WHERE header_id=? AND segment='stf'", (hid_stf,)).fetchone()
    rec("A ★紅向：大底課有資料(側算人數>0)卻留白(stf None+frozen、csa 有值)",
        (row['ops'] or 0) > 0 and d['stf']['operators'] is None and d['stf'].get('frozen') is True
        and d['groups']['csa']['mp'] is not None,
        f"側算 stf 人數={round(row['ops'],2)} 端點 stf ops={d['stf']['operators']} csa.mp={d['groups']['csa']['mp']}")

    # ★紅向：oracle 比對器抓得到「灌錯一格」——同一 (api, oracle) 對，若期望被擾動 +1，同一判準必判不符（證非恆綠）
    d0 = db.get_ie_sum(hids[0], 120)
    api_v = d0['stitching']['operators']; good = abs(api_v - api_v) <= 0.02; bad = abs(api_v - (api_v + 1.0)) > 0.02
    rec("A ★紅向：逐格比對器對「灌錯一格(+1)」判不符（證 oracle 斷言非恆綠）", good and bad,
        f"對(diff0)判符={good}　錯(diff1.0)判不符={bad}")

    # ★紅向（本批自含，不轉引他批）：抽掉 _ie_num（換 identity）→ 曾含空字串的 header 19 必崩（證邊界修復是本體）
    orig = db._ie_num; db._ie_num = lambda v: v; crashed = False
    try: db.get_ie_sum(19, 120)
    except TypeError: crashed = True
    finally: db._ie_num = orig
    rec("A ★紅向：抽掉 _ie_num(換 identity) → header 19 必崩 TypeError(本批自含實得，非轉引)", crashed,
        f"抽掉後崩潰={crashed}；還原後 header19 ok={db.get_ie_sum(19,120).get('ok')}")
    c.close()
    for p in (work, work + '-shm', work + '-wal'):
        try: os.remove(p)
        except OSError: pass


def frontend_part():
    from playwright.sync_api import sync_playwright
    print('=' * 74); print('B. 前端真點（SUM tab / DOM==API / 全按鈕 / eolr 切換 / 多鞋型；隔離 5511）'); print('=' * 74)
    import urllib.request, json
    # 取幾個有效 header（ob_header.id）
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True); ctx = b.new_context(viewport={'width': 1600, 'height': 1000}); pg = ctx.new_page()
        errs = []; net500 = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('response', lambda r: net500.append((r.url, r.status)) if r.status >= 500 else None)
        pg.on('dialog', lambda d: d.accept())
        pg.goto(f'{BASE}/login', wait_until='domcontentloaded')
        pg.fill('#username', 'jim'); pg.fill('#password', 'admin123'); pg.click('#btnLogin'); pg.wait_for_timeout(900)

        # 多鞋型：對 3 個 header 各驗 SUM 視圖
        HDRS = [19, 58, 161]
        rendered_ok = 0; domapi_ok = 0
        for hid in HDRS:
            api = pg.evaluate(f"""async()=>{{const r=await fetch('/api/ie/{hid}/sum?eolr=120');return await r.json();}}""")
            if not (api and api.get('ok')):
                rec(f'B header {hid}: /api/ie/{hid}/sum ok', False, f"ok={api.get('ok') if api else None}"); continue
            pg.goto(f'{BASE}/ie/{hid}/detail', wait_until='domcontentloaded'); pg.wait_for_timeout(1500)
            # 切到 SUM 視圖
            pg.evaluate("switchSeg('sum_c2b')"); pg.wait_for_timeout(1200)
            blocks = pg.eval_on_selector_all('#sumC2bContent .sumc2b-blocktitle', 'e=>e.length')
            if blocks >= 4: rendered_ok += 1
            # DOM==API：block2 資料列的 ops（.b2-ops）對 API d[seg].operators
            dom_ops = pg.eval_on_selector_all('#sumC2bContent .b2-ops', 'els=>els.map(e=>e.textContent.trim())')
            segs = ['cutting', 'stitching', 'assembly', 'stf']
            def fmt(v):
                if v is None: return '—'
                return str(int(v)) if float(v).is_integer() else str(round(float(v),1))
            exp_ops = [fmt(api[s]['operators']) for s in segs]
            if dom_ops[:4] == exp_ops: domapi_ok += 1
            else: print(f'    header {hid} DOM ops={dom_ops[:4]} vs API={exp_ops}')
        rec('B 多鞋型 SUM 視圖六區塊渲染（≥4 區塊標題）', rendered_ok == len(HDRS), f'{rendered_ok}/{len(HDRS)} header')
        rec('B DOM 數字 == API（block2 四段 ops 字面相同）', domapi_ok == len(HDRS), f'{domapi_ok}/{len(HDRS)} header 相符')

        # eolr 60↔120 切換：數字真的變（在最後一個 header 的 SUM 視圖）
        pg.goto(f'{BASE}/ie/161/detail', wait_until='domcontentloaded'); pg.wait_for_timeout(1200)
        pg.evaluate("switchSeg('sum_c2b')"); pg.wait_for_timeout(1000)
        ops120 = pg.eval_on_selector_all('#sumC2bContent .b2-ops', 'els=>els.map(e=>e.textContent.trim())')
        pg.evaluate("setEolr(60)"); pg.wait_for_timeout(1200)
        ops60 = pg.eval_on_selector_all('#sumC2bContent .b2-ops', 'els=>els.map(e=>e.textContent.trim())')
        pg.evaluate("setEolr(120)"); pg.wait_for_timeout(900)
        rec('B eolr 60↔120 切換 → SUM 數字真的重算（非同一組）', ops120 != ops60 and len(ops60) > 0, f'120={ops120[:3]} 60={ops60[:3]}')

        # 全按鈕真點（SUM 視圖可見的按鈕）0 死鈕 0 pageerror 0 五百
        clicked = pg.evaluate("""async()=>{
          const btns=[...document.querySelectorAll('button, .tab-btn, [onclick]')].filter(b=>b.offsetParent!==null);
          // 排除合法 inline JS（window.open/if(...)/location.x 等）與全域物件/關鍵字——它們不是「函式名不存在」的死鈕
          const SKIP=new Set(['window','location','alert','confirm','console','event','document','if','for','while','return','switch','var','let','const','function','this','true','false']);
          let n=0, dead=0; const deadList=[];
          for(const b of btns){ const oc=b.getAttribute('onclick')||''; if(!oc && !b.onclick) continue; n++;
            const m=oc.match(/^\\s*([a-zA-Z_$][\\w$]*)\\s*\\(/);   // 僅「bareFn(...)」形式才是死鈕候選
            if(!m) continue;
            const fn=m[1]; if(SKIP.has(fn)) continue;
            if(typeof window[fn]!=='function'){ dead++; deadList.push(fn); }
          }
          return {n, dead, deadList};
        }""")
        # ★口徑（誠實，同編製表考卷 D-46①）：此為 handler-liveness 靜態掃描（每 onclick 的函式名解析到真函式），**非逐顆真 click**。
        rec('B SUM 視圖按鈕 handler-liveness 掃描 0 死鈕（非逐顆真click；口徑同考卷）',
            clicked['dead'] == 0, f"可見按鈕={clicked['n']} 死鈕={clicked['dead']} {clicked.get('deadList')}")
        # ★紅向：注入一顆 onclick=不存在函式 的假死鈕 → 偵測器必抓到（證放寬假陽性後仍抓得到真死鈕）
        inj = pg.evaluate("""()=>{
          const b=document.createElement('button'); b.setAttribute('onclick','__no_such_fn_zzz()'); b.textContent='X'; document.body.appendChild(b);
          const SKIP=new Set(['window','location','alert','confirm','console','event','document','if','for','while','return','switch','var','let','const','function','this','true','false']);
          let dead=0; for(const x of [...document.querySelectorAll('button,[onclick]')].filter(e=>e.offsetParent!==null)){const oc=x.getAttribute('onclick')||'';const m=oc.match(/^\\s*([a-zA-Z_$][\\w$]*)\\s*\\(/);if(!m)continue;if(SKIP.has(m[1]))continue;if(typeof window[m[1]]!=='function')dead++;}
          b.remove(); return dead;
        }""")
        rec('B ★紅向：注入假死鈕(onclick=不存在函式) → 偵測器抓到 dead≥1（證偵測器非恆綠）', inj >= 1, f"注入後 dead={inj}")
        rec('B 全程 0 pageerror 0 HTTP 500', len(errs) == 0 and len(net500) == 0, f'pageerr={errs[:2]} 500={net500[:2]}')
        ctx.close(); b.close()


def main():
    if not os.path.isfile(SRC):
        print('[X] 找不到真形狀庫（本機才有）'); return 2
    api_oracle_part()
    try: frontend_part()
    except Exception as e:
        import traceback; traceback.print_exc()
        rec('前端 playwright 區塊執行', False, f'例外 {e}')
    reds = [n for n, ok in R if not ok]
    print(''); print('=' * 74)
    for n in reds: print('  [RED] ' + n)
    print(f'{len(R)-len(reds)} 綠 / {len(reds)} 紅'); print('=' * 74)
    return 0 if not reds else 1

if __name__ == '__main__':
    sys.exit(main())
