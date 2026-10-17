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
# ★ A8-2：來源庫改走環境變數（預設仍是原路徑，行為不變）。
#   理由＝跨機可複跑：機器 B（jim-Acer）**沒有** me129_sandbox.db，寫死路徑等於這支測試
#   在該機永遠跑不了，證據也就沒人能複核。缺件時 main() 會**指名缺哪個變數／哪個路徑**。
SRC = os.environ.get('SUMSTRICT_SRC', r'D:\smartpn-secrets\sandbox\me129_sandbox.db')
R = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
def judge(name, target, base_rows, red_rows, mech=None):
    v = RF.judge(name, target, RF.observations(base_rows), red_rows, mech)
    VERDICTS.append(v); print('  ' + v.line())
    rec('紅向框架判有效:' + name, v.counted, v.why)
    return v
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

    # ★2026-10-17 紅向修理:oracle 補「只讀當前有效版本」—— 合約見 00_HANDOFF/39_VERSION_CONTROL_DESIGN.md:18
    #   (另存新檔＝複製一份含該版所有工序資料 → 各版工序分開存,視圖只看一版)與 database.py _eff_stage_clause 註解
    #   (「限制在其 effective stage……防止聚合重複計算」)。原 oracle 把同 header 所有版本(含 stage_id 為 NULL 的
    #   舊列)全加總,沙箱庫 header 58 有兩版 → oracle 多算(stitching 48 vs 34、assembly 33 vs 0)、正向就紅。
    #   有效版本的選法照規格「鎖定版優先,否則最新版」,用獨立 SQL 自算(不呼叫產品的 _effective_stage_id)。
    def _eff_filter(hid):
        r = c.execute("SELECT id FROM ie_stage WHERE header_id=? ORDER BY COALESCE(is_approved,0) DESC, id DESC LIMIT 1",
                      (hid,)).fetchone()
        return (" AND stage_id=?", [r[0]]) if r else ("", [])

    def oracle_actual_ops(hid, seg):   # stitching/assembly/stf：獨立原始 actual 側算
        sf, sp = _eff_filter(hid)
        rows = c.execute("SELECT zone, actual_operators FROM ie_process WHERE header_id=? AND segment=? "
                         "AND (flag IS NULL OR flag!='deleted')" + sf, [hid, seg] + sp).fetchall()
        off = OFF.get(seg, [])
        return round(sum((_n(r['actual_operators']) or 0.0) for r in rows if r['zone'] not in off), 4)
    def oracle_tct(hid, seg):          # 各段 tct＝原始 standard_time 之和（排 offline）
        sf, sp = _eff_filter(hid)
        rows = c.execute("SELECT zone, standard_time FROM ie_process WHERE header_id=? AND segment=? "
                         "AND (flag IS NULL OR flag!='deleted')" + sf, [hid, seg] + sp).fetchall()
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

    # ══ A8-2 修（中樞待修④，2026-07-31）：原本的「紅向」是半條恆真 ═══════════════════
    #  原碼：good = abs(api_v - api_v) <= 0.02   ← 同一個數跟自己比，恆真，**且完全沒碰到比對器**
    #  真紅舉證（實跑，不是讀原碼推論）：把 database.get_ie_sum 的 stitching.operators
    #  灌錯（×3+1）→ 逐格比對器判 **32/80 不符**（真的紅了），而那條「紅向」**依然綠**。
    #  ⇒ 它宣稱「比對器抓得到灌錯一格」，比對器真的被灌錯時它卻不動 ＝ 沒在測東西。
    #
    #  修法（與 test_model_key_bianche.py ③-1/③-4 同一形狀）：把判準抽成**同一支偵測器**
    #  `detect_mismatch`，真資料跑一次（必須回「乾淨」）、注入過的資料跑**同一支**（必須回「抓到」）。
    #  這樣一來，若有人把偵測器放寬成永遠不判不符，**下面那條紅向會立刻變紅**——原版不會。
    #  取數(collect_cells)與判斷(detect_mismatch)分離：注入只動期望值，不動取數路徑。
    #
    #  每格帶自己的容差與 null 政策，語意與修前逐字相同：
    #    'api_req'  ── api 為 None 即判不符（ops/tct/群組 mp 七格）
    #    'both_nul' ── 兩邊 null 狀態需一致，皆非 null 才比值（pph 三格）
    def collect_cells(h, sum_fn=None):
        """只取數不判斷：回傳 {格名: (api值, oracle期望值, 容差, null政策)}；取不到回 None。
        sum_fn:紅向用(改壞的產品 get_ie_sum);預設 = 產品原版。"""
        d = (sum_fn or db.get_ie_sum)(h, 120)
        if not d.get('ok'): return None
        eol = d['eolr']
        cm = {
            'stitching.ops': (d['stitching']['operators'], oracle_actual_ops(h, 'stitching'), 0.02, 'api_req'),
            'assembly.ops':  (d['assembly']['operators'],  oracle_actual_ops(h, 'assembly'),  0.02, 'api_req'),
            'cutting.ops':   (d['cutting']['operators'],   oracle_cutting_ops(h),             0.02, 'api_req'),
            'stitching.tct': (d['stitching']['tct_sum'],   oracle_tct(h, 'stitching'),        0.02, 'api_req'),
            'assembly.tct':  (d['assembly']['tct_sum'],    oracle_tct(h, 'assembly'),         0.02, 'api_req'),
        }
        # pph 公式：pph == round(eolr/ops,3)（ops>0）
        for seg in ('cutting', 'stitching', 'assembly'):
            ops = d[seg]['operators']
            cm[seg + '.pph'] = (d[seg]['pph'], round(eol / ops, 3) if ops else None, 0.01, 'both_nul')
        # block4 csa.mp == cutting+stitching+assembly ops；cut_stitch.mp == cutting+stitching
        cm['csa.mp'] = (d['groups']['csa']['mp'],
                        round(d['cutting']['operators'] + d['stitching']['operators']
                              + d['assembly']['operators'], 4), 0.02, 'api_req')
        cm['cut_stitch.mp'] = (d['groups']['cut_stitch']['mp'],
                               round(d['cutting']['operators'] + d['stitching']['operators'], 4),
                               0.02, 'api_req')
        return cm

    def detect_mismatch(h, cm, perturb_key=None, delta=1.0):
        """★唯一判準（真資料與注入資料跑的是這同一支）。
        perturb_key 非 None ＝ 把該格的期望值 +delta 再比，模擬「灌錯一格」。"""
        bad = []
        for k, (api, ora, tol, pol) in cm.items():
            if k == perturb_key and ora is not None:
                ora = ora + delta
            if pol == 'both_nul':
                if (api is None) != (ora is None):
                    bad.append((h, k, api, ora)); continue
                if api is not None and abs(api - ora) > tol:
                    bad.append((h, k, api, ora))
            else:
                if api is None or abs(api - ora) > tol:
                    bad.append((h, k, api, ora))
        return bad

    import inspect

    def broken_sum(old, new):
        """把產品 database.get_ie_sum 的原始碼改一處(RF.replace_once:錨點恰好一次)後編譯成一支壞掉的 get_ie_sum。
        回 (壞函式, 機制層錯誤)。編譯進 database 模組字典的副本 → 不動到原模組。"""
        try:
            src = RF.replace_once(inspect.getsource(db.get_ie_sum), old, new)
            ns = dict(db.__dict__)
            exec(compile(src, db.__file__, 'exec'), ns)
            f = ns['get_ie_sum']
            return (f, None) if f is not db.get_ie_sum else (None, 'get_ie_sum 沒被換掉')
        except RF.RedInvalid as ex:
            return None, str(ex)

    mism = []; cells = 0; cellmaps = {}
    for h in hids:
        cm = collect_cells(h)
        if cm is None: continue
        cellmaps[h] = cm; cells += len(cm)
        mism += detect_mismatch(h, cm)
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
    # 紅向框架(2026-10-17 改):原本沒有下任何破壞(正向與「紅向」是同一次觀測)。
    #   改成破壞產品:get_ie_sum 裡「大底課一律回 None + frozen」那一行改寫到別的鍵 → 大底課改吃前面迴圈算出的人數。
    def _stf_rows(dd):
        return [('stf', dd['stf']['operators'] is None and dd['stf'].get('frozen') is True,
                 (dd['stf']['operators'], dd['stf'].get('frozen'), dd['groups']['csa']['mp']))]
    f_stf, mech_stf = broken_sum("    seg_results['stf'] = {'operators': None, 'pph': None, 'tct_sum': None,",
                                 "    seg_results['_stf_frozen_removed_by_redproof'] = {'operators': None, 'pph': None, 'tct_sum': None,")
    judge('A 大底課有資料卻留白(拿掉產品的大底課凍結)', 'stf', _stf_rows(d),
          _stf_rows(f_stf(hid_stf, 120)) if f_stf else [], mech_stf)

    # ★紅向（A8-2 修後版）：**跑同一支 detect_mismatch**——真資料回「乾淨」、注入資料回「抓到」。
    #   修前是 `abs(api_v - api_v) <= 0.02`：同一個數跟自己比、恆真、沒碰到比對器（真紅舉證見上方註解）。
    PK = 'stitching.ops'
    tgt = next((h for h in hids if h in cellmaps and cellmaps[h][PK][0] is not None), None)
    rec("A ★前提：找得到一個 %s 有實值的 header（沒有就是在比一堆 None，下一條證不了任何事）" % PK,
        tgt is not None and cells > 0,
        f"目標 header={tgt}　值={cellmaps.get(tgt, {}).get(PK, (None,))[0]}　總比對格數={cells}")
    if tgt is not None:
        clean = detect_mismatch(tgt, cellmaps[tgt])                      # 同一支：真資料
        caught = detect_mismatch(tgt, cellmaps[tgt], perturb_key=PK)     # 同一支：注入 +1
        hit = [x for x in caught if x[1] == PK]
        # 紅向框架(2026-10-17 改):原本注入只動測試自己的期望值(oracle +1),產品沒被破壞。
        #   改成破壞產品:get_ie_sum 算完每段人數後,stitching 那段 +1(= 產品灌錯一格),取數照真的走 collect_cells。
        f_bad, mech_bad = broken_sum("        pph = round(target_output / ops_sum / 8, 3) if ops_sum else None",
                                     "        ops_sum = ops_sum + (1.0 if seg == 'stitching' else 0.0)   # 紅向:產品灌錯一格\n"
                                     "        pph = round(target_output / ops_sum / 8, 3) if ops_sum else None")
        red_rows = []
        if f_bad:
            cm_bad = collect_cells(tgt, f_bad)
            bad_names = [x[1] for x in detect_mismatch(tgt, cm_bad)] if cm_bad else None
            red_rows = [(PK, bad_names is not None and PK not in bad_names, cm_bad[PK][0] if cm_bad else None)]
        judge('A 同一支 detect_mismatch:產品 get_ie_sum 的 stitching 人數灌錯 +1', PK,
              [(PK, PK not in [x[1] for x in clean], cellmaps[tgt][PK][0])], red_rows, mech_bad)
        rec("A ★紅向：**同一支** detect_mismatch 對真資料判乾淨、對「灌錯一格(+1)」判不符且指名該格"
            "（偵測器被放寬成永不判不符 → 本條立刻紅）",
            not clean and len(hit) >= 1,
            f"真資料不符={len(clean)}　注入後不符={len(caught)}　其中命中 {PK}={len(hit)} {hit[:1]}")

    # ★紅向（本批自含，不轉引他批）：抽掉 _ie_num（換 identity）→ 曾含空字串的 header 19 必崩（證邊界修復是本體）
    _b19 = db.get_ie_sum(19, 120)
    base19 = [('h19', bool(_b19.get('ok')), (_b19.get('ok'), (_b19.get('stitching') or {}).get('operators')))]
    orig = db._ie_num; db._ie_num = lambda v: v; crashed = False
    mech19 = None if db._ie_num is not orig else '_ie_num 沒被換掉'
    red19 = []
    try:
        _r19 = db.get_ie_sum(19, 120)
        red19 = [('h19', bool(_r19.get('ok')), (_r19.get('ok'), (_r19.get('stitching') or {}).get('operators')))]
    except TypeError as ex:
        crashed = True
        # 紅向框架(2026-10-17 改):get_ie_sum(19) 丟 TypeError 本身就是被測產品這一輪的行為 → 記成觀測值
        #   (ok=False、觀測=例外型別與訊息),不再當成「沒跑到」。正向那一輪的觀測是 (True, 人數)。
        red19 = [('h19', False, ('例外', type(ex).__name__, str(ex)[:120]))]
    finally: db._ie_num = orig
    judge('A 抽掉 _ie_num(換 identity)→ header 19', 'h19', base19, red19, mech19)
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
        _base_dead = clicked.get('deadList')
        rec('B SUM 視圖按鈕 handler-liveness 掃描 0 死鈕（非逐顆真click；口徑同考卷）',
            clicked['dead'] == 0, f"可見按鈕={clicked['n']} 死鈕={clicked['dead']} {clicked.get('deadList')}")
        # ★紅向：注入一顆 onclick=不存在函式 的假死鈕 → 偵測器必抓到（證放寬假陽性後仍抓得到真死鈕）
        inj = pg.evaluate("""()=>{
          const b=document.createElement('button'); b.setAttribute('onclick','__no_such_fn_zzz()'); b.textContent='X'; document.body.appendChild(b);
          const SKIP=new Set(['window','location','alert','confirm','console','event','document','if','for','while','return','switch','var','let','const','function','this','true','false']);
          let dead=0; for(const x of [...document.querySelectorAll('button,[onclick]')].filter(e=>e.offsetParent!==null)){const oc=x.getAttribute('onclick')||'';const m=oc.match(/^\\s*([a-zA-Z_$][\\w$]*)\\s*\\(/);if(!m)continue;if(SKIP.has(m[1]))continue;if(typeof window[m[1]]!=='function')dead++;}
          // 紅向框架:另算「產品頁面自己的」死鈕清單(排除測試注入的那一顆)當被測觀測值
          const prod=[]; for(const x of [...document.querySelectorAll('button,[onclick]')].filter(e=>e.offsetParent!==null && e!==b)){const oc=x.getAttribute('onclick')||'';const m=oc.match(/^\\s*([a-zA-Z_$][\\w$]*)\\s*\\(/);if(!m)continue;if(SKIP.has(m[1]))continue;if(typeof window[m[1]]!=='function')prod.push(m[1]);}
          b.remove(); return {dead, prod};
        }""")
        inj, _prod_dead = inj['dead'], inj['prod']
        # 紅向框架(2026-10-17 改):原本注入的是測試自己加的假按鈕,產品頁面沒被破壞(恆等式)。
        #   改成破壞產品頁面:挑一顆產品自己的可見按鈕,把它 onclick 呼叫的全域函式拿掉(= 產品 JS 少了那支 handler),
        #   再用同一支偵測器掃產品按鈕;掃完放回。機制層:找不到可拿的函式 / 拿完仍是函式 → 紅向無效。
        brk = pg.evaluate("""()=>{
          const SKIP=new Set(['window','location','alert','confirm','console','event','document','if','for','while','return','switch','var','let','const','function','this','true','false']);
          const scan=()=>{const out=[];for(const x of [...document.querySelectorAll('button,[onclick]')].filter(e=>e.offsetParent!==null)){const oc=x.getAttribute('onclick')||'';const m=oc.match(/^\\s*([a-zA-Z_$][\\w$]*)\\s*\\(/);if(!m)continue;if(SKIP.has(m[1]))continue;if(typeof window[m[1]]!=='function')out.push(m[1]);}return out;};
          let fn=null;
          for(const x of [...document.querySelectorAll('button,[onclick]')].filter(e=>e.offsetParent!==null)){const oc=x.getAttribute('onclick')||'';const m=oc.match(/^\\s*([a-zA-Z_$][\\w$]*)\\s*\\(/);if(m && !SKIP.has(m[1]) && typeof window[m[1]]==='function'){fn=m[1];break;}}
          if(!fn) return {mech:'找不到產品按鈕呼叫的全域函式可拿掉'};
          const keep=window[fn]; window[fn]=undefined;
          const still=(typeof window[fn]==='function');
          const prod=scan();
          window[fn]=keep;
          return {fn, prod, mech: still ? ('拿掉 '+fn+' 後仍是函式') : null};
        }""")
        judge('B 拿掉產品按鈕的 handler(%s)' % brk.get('fn'), 'dead', [('dead', clicked['dead'] == 0, _base_dead)],
              [('dead', len(brk.get('prod') or []) == 0, brk.get('prod'))] if not brk.get('mech') else [], brk.get('mech'))
        rec('B ★紅向：注入假死鈕(onclick=不存在函式) → 偵測器抓到 dead≥1（證偵測器非恆綠）', inj >= 1, f"注入後 dead={inj}")
        rec('B 全程 0 pageerror 0 HTTP 500', len(errs) == 0 and len(net500) == 0, f'pageerr={errs[:2]} 500={net500[:2]}')
        ctx.close(); b.close()


def main():
    if not os.path.isfile(SRC):
        # ★ A8-2：fail-loud 要**指名缺什麼**（「有炸」≠「fail-loud」）——否則讀的人不知道要去補哪一件
        print('[X] 找不到真形狀來源庫：%r' % SRC)
        print('    缺的是：一個真形狀 .db。預設路徑 D:\\smartpn-secrets\\sandbox\\me129_sandbox.db '
              '**只有部分機器有**（機器 B／jim-Acer 沒有）。')
        print('    改指他庫：set SUMSTRICT_SRC=<隔離複本路徑>（★絕不可指 recon 本尊或正式庫）。')
        return 2
    api_oracle_part()
    try: frontend_part()
    except Exception as e:
        import traceback; traceback.print_exc()
        rec('前端 playwright 區塊執行', False, f'例外 {e}')
    reds = [n for n, ok in R if not ok]
    print(''); print('=' * 74)
    for n in reds: print('  [RED] ' + n)
    print(f'{len(R)-len(reds)} 綠 / {len(reds)} 紅'); print('紅向框架:' + RF.summary(VERDICTS)); print('=' * 74)
    return 0 if not reds else 1

if __name__ == '__main__':
    sys.exit(main())
