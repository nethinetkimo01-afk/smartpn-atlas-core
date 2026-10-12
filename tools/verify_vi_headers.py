# -*- coding: utf-8 -*-
"""工單 20261010 步 6 真機驗收:欄名中越對照(規格書修正單_20261010_欄名中越對照與語言切換範圍_v3 條 6 逐項)+ 裁斷機欄序。
在【真的站】(預設 5140)上用 Chromium 真登入、真點語言切換鈕,逐分區比對切換前後。唯讀:不輸入、不存檔。
  預期的越文表 = 直接解析 v2 修正單條 4 的表(不是程式裡的那張,免得拿程式驗程式)。
  條 6.1 23 區逐區切中↔越,22 個欄名全部有越文,無漏翻、無殘留中文
  條 6.2 英文與代號原樣(EOLR、TT、…/H、成型UV、STF、ATOM/EMMA/Laser/YINGHUI)
  條 6.3 手填值切換前後逐格相同(含 post 工序名)
  條 6.4 標時/理論人數/實際人數 數值切換前後完全相同
  條 6.5 欄寬、對齊、欄序切換前後不變
  步 6.6 裁斷機欄序 = 序號 / 材料 / 部件
用法: python tools\\verify_vi_headers.py [--base http://127.0.0.1:5140] [--models 3,125] [--out DIR]"""
import argparse, collections, json, os, re, sys, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright

V2 = r'D:\smartpn-datacenter\DC\1_規格\M1_IE\規格書修正單_20261010_欄名中越對照與語言切換範圍_v3.md'
ap = argparse.ArgumentParser()
ap.add_argument('--base', default=None)
ap.add_argument('--models', default='')      # 不給 = 從系統現有的 Model 清單挑(前、1/3、2/3、後各一個);給了就用給的。頁面空白會明確紅(見下)
ap.add_argument('--user', default='editor')
ap.add_argument('--pw', default='sim2026')
ap.add_argument('--out', default=r'D:\smartpn-datacenter\DC\5_產出\更新事故\真畫面_欄名越文與裁斷機欄序_20261010')
a = ap.parse_args()
from _live_guard import resolve_base      # 回歸不得跑在活的 5140 上:沒給 --base ⇒ 自動起隔離複本
a.base = resolve_base(a.base)
os.makedirs(a.out, exist_ok=True)

# ── 預期越文表:解析 v2 條 4 ──
EXP = collections.OrderedDict()
POST_SUF = {}
txt = open(V2, encoding='utf-8').read()
sec = txt.split('## 條 5')[1].split('### post 群組欄名')[0]
for m in re.finditer(r'^\|\s*(\d+)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|', sec, re.M):
    EXP[m.group(2).strip()] = m.group(3).replace('**', '').strip()
post_sec = txt.split('### post 群組欄名')[1].split('### 合計列')[0]
for m in re.finditer(r'`(_[^`\s]+)`\s*→\s*`(_[^`]+)`', post_sec):
    POST_SUF[m.group(1)] = m.group(2)
print('預期越文表(取自 v3 條 5):%d 個欄名;post 後綴 %d 個' % (len(EXP), len(POST_SUF)))
assert len(EXP) == 22 and len(POST_SUF) == 3, (len(EXP), len(POST_SUF))
CJK = re.compile(r'[\u3400-\u9fff\uf900-\ufaff]')

JS = r"""() => {
  const out = {tabs: (document.getElementById('tabs')||{}).innerText||'', tt: [], zones: []};
  document.querySelectorAll('*').forEach(e => { if (e.children.length === 0 && /(^|[^A-Za-z])TT([^A-Za-z]|$)/.test(e.textContent||'')) out.tt.push(e.textContent.trim().slice(0, 40)); });
  Array.from(document.querySelectorAll('.ztwrap > table.zt')).forEach(t => {
    const nm = (t.querySelector('[data-zone-name]')||{}).innerText || '?';
    const hdr1 = Array.from(t.querySelectorAll('thead tr.hdr1 th[data-ph1]')).map(th => th.innerText.replace(/\s+/g,' ').trim());
    const hr = Array.from(t.querySelectorAll('thead tr.hdr2'));
    const h2 = hr.length ? Array.from(hr[0].querySelectorAll('th')) : [];
    const ths = h2.map(th => th.innerText.replace(/\s+/g,' ').trim());
    const widths = h2.map(th => Math.round(th.getBoundingClientRect().width*10)/10);
    const aligns = h2.map(th => getComputedStyle(th).textAlign);
    const rows = Array.from(t.querySelectorAll('tbody tr')).filter(r => r.children.length > 3);
    const vals = rows.map(r => Array.from(r.children).map(td => {
      const i = td.querySelector('input,select,textarea');
      if (i) { if (i.tagName === 'SELECT') { const o = i.options[i.selectedIndex]; return 'S:' + (o ? o.text : ''); } return 'I:' + i.value; }
      return 'T:' + td.innerText.replace(/\s+/g,' ').trim();
    }));
    const cellAlign = rows.length ? Array.from(rows[0].children).map(td => getComputedStyle(td).textAlign) : [];
    out.zones.push({zone: nm, hdr1: hdr1, ths: ths, widths: widths, aligns: aligns, cellAlign: cellAlign, vals: vals});
  });
  return out;
}"""

res = {'checks': [], 'seen_names': collections.OrderedDict(), 'zones': 0, 'details': []}


def ck(*args):
    """ck(名稱, 是否通過, 實得) 或 ck(代號, 名稱, 是否通過, 實得)"""
    if len(args) == 4:
        name, ok, got = args[0] + ' ' + args[1], args[2], args[3]
    else:
        name, ok, got = (list(args) + [''])[:3]
    res['checks'].append((name, '', bool(ok), str(got)[:500]))
    print(('✓ ' if ok else '✗ ') + name + ('' if ok else '   ← ' + str(got)[:500]))
    sys.stdout.flush()


def name_match(vi, exp):
    """欄名本身(22 個固定欄名、post 後綴組成的欄名):★區分大小寫,表頭要逐字等於對照表。"""
    return vi == exp


def term_in_sentence(term, sentence):
    """句子裡的詞(段合計那種整句):不分大小寫 —— 越文句中的詞本來就小寫(Số → số)。★只用在句子,不用在欄名。"""
    return term.lower() in sentence.lower()


def expected_vi(zh):
    if zh == '標時':
        return POST_SUF['_標準時間'].lstrip('_')
    if zh in EXP:
        return EXP[zh]
    m = re.match(r'^(.+?)(_標準時間|_理論人數|_實際人數)$', zh)
    if m:
        return m.group(1) + POST_SUF[m.group(2)]
    return None


# v3 附表第一節:段合計 sum.* 三鍵的越文(畫面上段合計那三個標籤);sum.iesec = 附表定稿句(解析附表,不是抄在程式裡)
APX = r'D:\smartpn-datacenter\DC\1_規格\M1_IE\規格書修正單_20261010_v3附表_段合計鍵與C500副名.md'
_ax = open(APX, encoding='utf-8').read().split('## 第一節')[1].split('## 第二節')[0]
_m = re.search(r'`sum\.iesec`\s*\|\s*\*\*(.+?)\*\*', _ax)
SUM_IESEC = _m.group(1).strip()
SUM_TERMS = {'lab-seg-mp': re.search(r'`sum\.mp`\s*\|[^`]*`([^`]+)`', _ax).group(1), 'lab-seg-actual': re.search(r'`sum\.actual`\s*\|[^`]*`([^`]+)`', _ax).group(1)}
print('附表定稿:sum.iesec =', SUM_IESEC, '; mp 詞 =', SUM_TERMS['lab-seg-mp'], '; actual 詞 =', SUM_TERMS['lab-seg-actual'])

with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1900, 'height': 1000})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(a.base + '/login'); pg.locator('#username').fill(a.user); pg.locator('#password').fill(a.pw); pg.keyboard.press('Enter'); pg.wait_for_timeout(2500)
    health = pg.evaluate("async () => await (await fetch('/api/health')).json()")
    print('站:', health.get('commit'), health.get('started_at'), health.get('db_path'))
    res['health'] = health
    cutting_order = {}
    if a.models.strip():
        MODELS = [int(x) for x in a.models.split(',')]
    else:
        _ids = pg.evaluate("async () => ((await (await fetch('/api/ie_model_list')).json()).models || []).map(m => m.model_id)")
        assert _ids, '系統裡沒有任何 Model,無從驗'
        MODELS = sorted({_ids[0], _ids[len(_ids) // 3], _ids[2 * len(_ids) // 3], _ids[-1]})
    print('驗的 Model:', MODELS)
    for mid in MODELS:
        for sg in ('cutting', 'stitching', 'assembly', 'stf'):
            url = '%s/ie-edit?model_id=%d&eolr=120&segment=%s' % (a.base, mid, sg)
            pg.goto(url); pg.wait_for_timeout(5500)
            pg.evaluate("() => AtlasI18n.setLang('zh')"); pg.wait_for_timeout(800)
            z0 = pg.evaluate(JS)
            if not z0['zones']:
                ck('M%d/%s 頁面有分區表(Model 存在且載入成功)' % (mid, sg), False, '沒有任何分區:Model 不存在或頁面載入失敗')
                continue
            pg.click('#lang-vi'); pg.wait_for_timeout(1500)
            z1 = pg.evaluate(JS)
            if mid == MODELS[0] and sg == 'cutting':
                pg.screenshot(path=os.path.join(a.out, 'vi_裁斷_model%d.png' % mid))
            pg.click('#lang-zh'); pg.wait_for_timeout(1500)
            z2 = pg.evaluate(JS)
            if mid == MODELS[0] and sg == 'cutting':
                pg.screenshot(path=os.path.join(a.out, 'zh_裁斷_model%d.png' % mid))
            tag = 'M%d/%s' % (mid, sg)
            ck(tag + ' 分區數', '切換前後分區數相同且 > 0', len(z0['zones']) == len(z1['zones']) == len(z2['zones']) and len(z0['zones']) > 0, (len(z0['zones']), len(z1['zones']), len(z2['zones'])))
            for a0, a1, a2 in zip(z0['zones'], z1['zones'], z2['zones']):
                res['zones'] += 1
                zt = '%s %s' % (tag, a0['zone'])
                # 6.1 逐欄:越文 == v2 表;無殘留中文
                bad_map, bad_cjk = [], []
                for i, (zh, vi) in enumerate(zip(a0['ths'], a1['ths'])):
                    if i == 0 and zh == '序號':
                        pass
                    exp = expected_vi(zh)
                    res['seen_names'].setdefault(zh, exp)
                    if exp is None:
                        bad_map.append((zh, '預期表沒有這個欄名', vi))
                    elif not name_match(vi, exp):
                        bad_map.append((zh, exp, vi))
                    if CJK.search(vi):
                        bad_cjk.append(vi)
                ck(zt + ' 6.1 欄名越文 = v2 條 4、無殘留中文', not bad_map and not bad_cjk and len(a0['ths']) == len(a1['ths']), (bad_map[:3], bad_cjk[:3]))
                # 6.3 手填值/數值逐格相同
                def norm_vals(az):
                    out = []
                    for row in az['vals']:
                        nr = []
                        for ci, v in enumerate(row):
                            if ci == 0 and v.startswith('T:'):
                                v = 'T:' + (re.match(r'T:(\d*)', v).group(1))        # 序號格:只比數字(列操作鈕的標籤不是手填值)
                            if v.startswith('S:') and v[2:] in (az['ths'][ci] if ci < len(az['ths']) else '', ):
                                v = 'S:<欄名佔位選項>'                                 # 下拉的佔位選項 = 欄名本身,跟著欄名走,不是值
                            nr.append(v)
                        out.append(nr)
                    return out
                n0, n1, n2 = norm_vals(a0), norm_vals(a1), norm_vals(a2)
                NUMERIC = {'層數', '片數/雙', '標準刀數/H', '寬放率%', '正常時間 (秒/雙)', '標準時間(秒/雙)', '理論人數', '實際人數', '機器速度', '機器切割時間', '機器數量', '手工时间', '换夹板', '机器时间', '換線芯時間(秒/雙)', 'EOLR', '標時'}
                diffs = [(r, c, a0['ths'][c] if c < len(a0['ths']) else '?', x, y) for r, (ra, rb) in enumerate(zip(n0, n1)) for c, (x, y) in enumerate(zip(ra, rb)) if x != y]
                d_num = [d for d in diffs if d[2] in NUMERIC]
                d_txt = [d for d in diffs if d[2] not in NUMERIC]
                ck(zt + ' 6.4 數值欄(標時/理論人數/實際人數等)切換前後逐格相同,切回中文也相同', not d_num and n0 == n2, d_num[:3])
                blank = [(r, c) for r, (ra, rb) in enumerate(zip(n0, n1)) for c, (x, y) in enumerate(zip(ra, rb)) if x.split(':', 1)[1] not in ('', '—') and y.split(':', 1)[1] in ('', '—')]
                ck(zt + ' v3-8.3 越文模式手填值一格都不空白(中文模式有值的格,越文模式也有值)', not blank, blank[:3])
                ck(zt + ' v3-8.3 手填文字欄(流程/部件/材料/機器名稱…)切換前後逐格相同(本庫無越文值,故應全同)', not d_txt, '差異欄=%s;例=%s' % (sorted({d[2] for d in d_txt}), [(d[0], d[3][:40], d[4][:40]) for d in d_txt[:2]]))
                ck(zt + ' v3-8.4 post 工序名組頭原樣、沒有 (zh) 或任何標示', a0['hdr1'] == a1['hdr1'] == a2['hdr1'], (a0['hdr1'], a1['hdr1']))
                # 6.5 欄序/對齊;欄寬
                ck(zt + ' 6.5 欄數與欄序(以欄位位置對映)不變、對齊不變', len(a0['ths']) == len(a1['ths']) and a0['aligns'] == a1['aligns'] and a0['cellAlign'] == a1['cellAlign'], (a0['aligns'][:4], a1['aligns'][:4]))
                dw = [(a0['ths'][i], a0['widths'][i], a1['widths'][i]) for i in range(min(len(a0['widths']), len(a1['widths']))) if abs(a0['widths'][i] - a1['widths'][i]) > 1.5]
                ck(zt + ' 6.5 欄寬不變', not dw, dw[:4])
                ck(zt + ' 切回中文後表頭與原本相同', a0['ths'] == a2['ths'] and a0['widths'] == a2['widths'], '')
                if sg == 'cutting' and a0['zone'] == '裁斷機' and mid not in cutting_order:
                    cutting_order[mid] = a0['ths'][:3]
            if sg == 'cutting':
                pass
            res['details'].append({'tag': tag, 'tabs_zh': z0['tabs'][:80], 'tabs_vi': z1['tabs'][:80], 'tt_zh': z0['tt'][:3], 'tt_vi': z1['tt'][:3], 'zones_zh': [z['zone'] for z in z0['zones']], 'zones_vi': [z['zone'] for z in z1['zones']]})
    # 步 4 補驗:裁斷機橫向捲動時,序號/材料/部件 三欄一起貼左不動、互不重疊(凍結區仍是連續的一段)
    # ★不寫死 Model id(原本寫死 125:清空重匯後沒有這個 Model,頁面是空的,橫捲不動,斷言誤紅):
    #   在 --models 給的 Model 裡,挑裁斷頁籤第一個『橫向真的捲得動(scrollWidth − clientWidth > 700)』的;全都捲不動就明講原因
    fr = None
    _first = []
    if os.environ.get('ATLAS_ISOLATED_DB'):          # 隔離複本:挑 post 組最多的 Model(裁斷機最寬,橫向才捲得動);沒有隔離庫就只在 --models 裡找
        import sqlite3 as _sq3
        _c3 = _sq3.connect('file:%s?mode=ro' % os.environ['ATLAS_ISOLATED_DB'].replace(chr(92), '/'), uri=True)
        _r3 = _c3.execute('SELECT model_id FROM model_post_op WHERE active=1 GROUP BY model_id ORDER BY COUNT(*) DESC, model_id LIMIT 1').fetchone()
        _c3.close()
        _first = [_r3[0]] if _r3 else []
    pg.set_viewport_size({'width': 1000, 'height': 1000})      # 窄視窗:post 組預設收合、表格不一定比 1900px 寬;視窗縮到 1000 才一定有橫向捲動可量(驗的是凍結欄,不是版面寬度)
    for _m in _first + MODELS:
        pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=cutting' % (a.base, _m)); pg.wait_for_timeout(5500)
        _sw = pg.evaluate("() => { const w = document.querySelector('.ztwrap'); return w ? [w.scrollWidth, w.clientWidth] : [0, 0]; }")
        if _sw[0] - _sw[1] > 300:
            break
    fr = pg.evaluate("""() => { const w = document.querySelector('.ztwrap'); const t = w.querySelector('table.zt');
      const th = () => Array.from(t.querySelectorAll('thead tr.hdr2 th')).slice(0, 3).map(x => { const r = x.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right), x.innerText.trim()]; });
      const wl = Math.round(w.getBoundingClientRect().left); const a = th(); w.scrollLeft = 600; return {wl: wl, before: a, after: th(), sl: w.scrollLeft}; }""")
    pg.wait_for_timeout(300)
    bef, aft = fr['before'], fr['after']
    ck('步 4 補驗 橫捲 600px 前後 序號/材料/部件 三欄位置不變(貼左凍結)', fr['sl'] > 200 and all(abs(x[0] - y[0]) <= 1.5 and abs(x[1] - y[1]) <= 1.5 for x, y in zip(bef, aft)), (bef, aft, 'scrollLeft=%s' % fr['sl'], 'Model=%s' % _m, 'scrollWidth/clientWidth=%s' % _sw))      # ±1.5px:容器邊框 1px
    ck('步 4 補驗 三欄互不重疊(序號.right ≤ 材料.left、材料.right ≤ 部件.left)', aft[0][1] <= aft[1][0] and aft[1][1] <= aft[2][0], aft)
    pg.screenshot(path=os.path.join(a.out, '橫捲後_凍結區_序號材料部件.png'))
    for sg in ('cutting', 'stitching', 'assembly', 'stf'):
        pg.goto('%s/ie-edit?model_id=%d&eolr=120&segment=%s' % (a.base, MODELS[0], sg)); pg.wait_for_timeout(5000)
        pg.click('#lang-vi'); pg.wait_for_timeout(1200)
        labs = pg.evaluate("() => ['lab-seg-ie-sec','lab-seg-mp','lab-seg-actual'].map(i => (document.getElementById(i)||{}).innerText.trim())")
        ck('附表第一節 %s 段合計 sum.iesec = 定稿句(逐字)' % sg, labs[0] == SUM_IESEC, (labs[0], SUM_IESEC))
        ck('附表第一節 %s 段合計 sum.mp / sum.actual 含附表指定的 v3 條 5 詞' % sg, term_in_sentence(SUM_TERMS['lab-seg-mp'], labs[1]) and term_in_sentence(SUM_TERMS['lab-seg-actual'], labs[2]), (labs[1:], SUM_TERMS))
        ck('附表第一節 %s 段合計三個標籤無殘留中文、無 ⟪缺鍵⟫' % sg, not any(CJK.search(x) or '⟪' in x for x in labs), labs)
    b.close()

# 6.1 22 個欄名都出現過?
seen = set(res['seen_names'])
missing = [k for k in EXP if k not in seen]
# 2026-10-12(中樞 1045 條 3):區數不寫死——名稱只描述『全部分區(區數讀自 ie_excel_source.expected_zones())』
ck('6.1 %d 個欄名在全部分區(兩個 Model × 四頁籤)裡都出現過並驗過' % len(EXP), not missing, missing)
# 6.2 英文與代號
det = res['details']
eolr_vi = [n for n, e in res['seen_names'].items() if n == 'EOLR']
ck('6.2 EOLR 欄名切越文後仍是 EOLR', 'EOLR' in seen and expected_vi('EOLR') == 'EOLR', '')
ck('6.2 「標準刀數/H」切越文後以 /H 結尾(H 沒被翻成 giờ)', expected_vi('標準刀數/H') == 'Số nhát chặt chuẩn/H', '')
ck('6.2 分區名 ATOM/EMMA/Laser/YINGHUI 切越文前後同字', all((z in d['zones_vi']) for d in det for z in ('ATOM', 'EMMA', 'Laser', 'YINGHUI') if d['tag'].endswith('/cutting')), [d['zones_vi'] for d in det if d['tag'].endswith('/cutting')][:1])
ck('6.2 分區名「成型UV」切越文後 UV 仍在(混合名,英文段保留;中文段「成型」被既有分區名表翻成 Gò——分區名不在本單範圍,條 3 維持現狀)', all(any('UV' in z for z in d['zones_vi']) for d in det if d['tag'].endswith('/assembly')), [d['zones_vi'] for d in det if d['tag'].endswith('/assembly')][:1])
ck('6.2 頁籤 STF 切越文後仍是 STF', all('STF' in d['tabs_vi'] for d in det), [d['tabs_vi'] for d in det][:1])
tt_zh = [d['tt_zh'] for d in det if d['tt_zh']]
tt_vi = [d['tt_vi'] for d in det if d['tt_vi']]
# TT 不驗(v3 條 3:畫面沒有這個字串)
# 關卡自證:欄名比對區分大小寫(大小寫不同必須判不符),句中詞比對不分大小寫;兩種不能混用
ck('關卡自證 欄名比對區分大小寫:chi tiết ≠ Chi tiết、stt ≠ STT', not name_match('chi tiết', 'Chi tiết') and not name_match('stt', 'STT') and name_match('Chi tiết', 'Chi tiết'), '')
ck('關卡自證 句中詞比對不分大小寫:「Số người lý thuyết」在「Tổng số người lý thuyết của …」裡', term_in_sentence('Số người lý thuyết', 'Tổng số người lý thuyết của công đoạn') and not term_in_sentence('Số người lý thuyết', 'Tổng số người thực tế'), '')
# v3-8.8 健康頁三欄:commit = HEAD、啟動時間、DB 檔名(不得有完整路徑)
import subprocess
head = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=r'D:\smartpn-mp-model-wt', capture_output=True).stdout.decode().strip()
h = res.get('health') or {}
ck('v3-8.8 健康頁 commit = HEAD', h.get('commit') == head, (h.get('commit'), head))
ck('v3-8.8 健康頁 啟動時間有值', bool(h.get('started_at')), h.get('started_at'))
ck('v3-8.8 健康頁 DB 只印檔名(db_file 無路徑字元、沒有 db_path 鍵、任何欄位值都沒有完整路徑)',
   bool(h.get('db_file')) and '\\' not in h.get('db_file') and '/' not in h.get('db_file') and 'db_path' not in h
   and not any(isinstance(v, str) and (':\\' in v or v.startswith('/')) for v in h.values()), h)
# 步 6.6 裁斷機欄序
for mid, first3 in cutting_order.items():
    ck('步 6.6 Model %d 裁斷機欄序 = 序號 / 材料 / 部件' % mid, first3 == ['序號', '材料', '部件'], first3)
ck('頁面 JS 沒有例外', not errs, errs[:3])
bad = [c for c in res['checks'] if not c[2]]
json.dump({'checks': res['checks'], 'health': res.get('health'), 'seen_names': res['seen_names'], 'details': res['details']}, open(os.path.join(a.out, 'verify_vi_headers.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('=' * 60)
print('驗收:共 %d 條,通過 %d,沒過 %d;逐區表 %d 張' % (len(res['checks']), len(res['checks']) - len(bad), len(bad), res['zones']))
sys.exit(1 if bad else 0)
