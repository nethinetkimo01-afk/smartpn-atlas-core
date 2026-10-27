# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 1 批:紅向線沒量過的兩條,照驗收方式欄逐字量。
判法:`5_產出\\031_往來\\查狀態待查\\判法_先寫死_20261027.md`。

第 3 條 SPEC §2-0-a(C-1288 三點):
  ① 那張表每一列的 Excel 公式原文,在 `3_過程\\_c879_body.json` 逐字找得到(印命中處:頁籤 / 分區 / 欄);
  ② 系統算出來的值與 Excel 值逐格相同(差 > 1e-9 算不同):`_c879_body.json` 每一列帶 Excel 快取值,
     把該列的源頭格餵 HEAD 樹複本的 `database.ie_row_derive(row, 頁 EOLR, 段, 區)`,
     比 正常時間(Excel 是公式的分區)/ 標準時間 / 理論人數 三欄(Excel 有值的格才比;post 欄不在那張表裡,不比);
  ③ 驗收欄寫的紅向:HEAD 樹複本把裁斷機標準時間改回【不套寬放】⇒ 裁斷機那一列標時必變 ⇒ ② 必紅(破壞造上去先斷言)。
第 10 條 SPEC §4-a(C-997 四點):
  ① 全樹掃外包判定的實作:產品碼(git ls-files 的 *.py,去掉 tests / data 底下)非註解行裡,
     「外包 / outsource」與「== 'Y'」在同一行的寫法命中數;
  ② ③ 列在 / 不在「外包(永好)」分頁的單:先查產品碼裡有沒有讀「外包(永好)」分頁的地方(非 tests 命中數)、
     5140 線上複本 ds04_orders 外包旗標分布 —— 系統沒有那個分頁的資料來源 ⇒ 母體查不到;
  ④ 驗收欄寫的紅向:要 ② 先成立才比得出「② 必變」。
落檔:`D:\\smartpn-station\\沙盒\\p225\\b01\\p225_b01_probe.json`。只記數字、布林、檔名行號、我自己造的值(樣本是 Excel 規格檔的示範列)。
用法:python tools/pending_225_b01_probe.py            (主程式)
      python tools/pending_225_b01_probe.py child <樹>  (內部:在樹複本裡算 ② 逐格,印 JSON)
"""
import io
import json
import os
import re
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

DC = r'D:\smartpn-datacenter\DC'
C879 = os.path.join(DC, '3_過程', '_c879_body.json')
OUT = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b01')
PY = sys.executable
FORMULAS = ['=(3600/F11/D11/G11)*E11', '=I11*((1+(H11/100)))', '=J11/$B$4', '=C20*((1+(D20/100)))', '=E20/$B$4',
            '=F28/C28*E28', '=G28*((1+(H28/100)))', '=IF((C32+E32+F32)>D32,(C32+E32+F32)-D32,(C33+D33+E33)-F33)',
            '=C11*((1+(D11/100)))', '=E11/$B$4', '=D25*((1+(E25/100)))', '=F25/(3600/C25)']
STD_AP = "        ap = f('allowance_pct')\n        return nt * (1.0 + (DEFAULT_ALLOWANCE_PCT if ap is None else ap) / 100.0)\n"
CMP = [('normal_time', 'normal_time_calc'), ('standard_time', 'standard_time_calc'), ('theory_operators', 'theory_operators')]


def child(tree):
    """在樹複本裡 import database,逐列算衍生欄,與 Excel 快取值逐格比。"""
    fb = os.path.join(tree, 'flask_backend')
    sys.path.insert(0, fb)
    os.environ.setdefault('SKIP_SCHEMA_GUARD', '1')
    import database as db
    info = db.ie_excel_source_info()
    d = json.load(io.open(C879, encoding='utf-8'))
    rows, diff = 0, []
    cells = 0
    for z in d['zones']:
        pg = d['pages'][z['seg']]
        fcols = {c['key'] for c in z['cols'] if c['nature'] == '公式'}
        for r in z['rows']:
            c = dict(r['cells'])
            src = {k: v for k, v in c.items() if k not in ('normal_time', 'standard_time', 'theory_operators') or k not in fcols}
            out = db.ie_row_derive(src, pg['eolr'], z['seg'], z['zone'])
            rows += 1
            for xk, sk in CMP:
                if xk not in fcols or c.get(xk) is None:
                    continue
                cells += 1
                sv = out.get(sk)
                if sv is None or abs(float(sv) - float(c[xk])) > 1e-9:
                    diff.append([z['sheet'], z['zone'], r['excel_row'], xk, c[xk], sv])
    print(json.dumps({'規格來源': info, '列數': rows, '比的格數': cells, '不同的格(頁籤, 分區, Excel 列, 欄, Excel 值, 系統值)': diff},
                     ensure_ascii=False, default=str))
    return 0


def run_child(tree):
    r = subprocess.run([PY, os.path.abspath(__file__), 'child', tree], capture_output=True, encoding='utf-8', errors='replace',
                       env=dict(os.environ, PYTHONIOENCODING='utf-8'), timeout=600)
    line = [x for x in r.stdout.splitlines() if x.startswith('{')]
    assert r.returncode == 0 and line, (r.returncode, r.stdout[-800:], r.stderr[-1500:])
    return json.loads(line[-1])


def is_comment(line):
    s = line.strip()
    return s.startswith('#')


def main():
    import redrun_common as R
    os.makedirs(OUT, exist_ok=True)
    res = {'HEAD': R.head(), '5140 開場': R.live_sha()}
    # ══ 第 3 條 §2-0-a ══
    raw = io.open(C879, encoding='utf-8').read()
    d = json.loads(raw)
    hits = {}
    for fx in FORMULAS:
        where = [[z['sheet'], z['zone'], c['name']] for z in d['zones'] for c in z['cols'] if c.get('formula') == fx]
        hits[fx] = {'整檔逐字出現次數': raw.count(json.dumps(fx, ensure_ascii=False)[1:-1]), '命中(頁籤, 分區, 欄)前 4': where[:4], '命中數': len(where)}
    res['3 ① 公式原文命中'] = hits
    t = R.tree('p225b01')
    try:
        res['3 ② 基線(HEAD 樹複本)'] = run_child(t)
        made = R.edit(os.path.join(t, 'flask_backend', 'database.py'), STD_AP,
                      "        if z0 == '裁斷機':\n            return nt   # p225:裁斷機標時改回不套寬放\n" + STD_AP)
        res['3 ③ 破壞造上去(改前, 改後)'] = [m[:200] for m in made]
        res['3 ③ 破壞後'] = run_child(t)
    finally:
        R.rmtree(t)
    # ══ 第 10 條 §4-a ══
    r = subprocess.run(['git', '-c', 'core.quotepath=off', 'ls-files', '*.py'], cwd=R.ROOT, capture_output=True, encoding='utf-8')
    files = [p for p in r.stdout.splitlines() if not re.search(r'(^|/)(tests?|data)/', p) and not p.startswith('tools/')
             and not os.path.basename(p).startswith('test_')]
    pat_y = re.compile(r"""==\s*['"]Y['"]""")
    pat_out = re.compile(r'外包|outsource', re.I)
    yhits, yong = [], []
    for p in files:
        try:
            lines = io.open(os.path.join(R.ROOT, p), encoding='utf-8', errors='replace').read().splitlines()
        except Exception:
            continue
        for i, ln in enumerate(lines, 1):
            if is_comment(ln):
                continue
            if pat_y.search(ln) and pat_out.search(ln):
                yhits.append([p, i, ln.strip()[:160]])
            if '永好' in ln:
                yong.append([p, i, ln.strip()[:160]])
    res['10 ① 掃的產品碼檔數(*.py,去 tests / data / tools / test_*)'] = len(files)
    res['10 ① 外包判定讀【某欄 == Y】的非註解行(檔, 行, 原文)'] = yhits
    res['10 ②③ 產品碼非註解行提到「永好」(外包分頁)的(檔, 行, 原文)'] = yong
    lc = os.path.join(OUT, 'p225_live.db')
    s0 = sqlite3.connect('file:%s?mode=ro' % R.LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(lc)
    s0.backup(d0)
    d0.close()
    s0.close()
    c = sqlite3.connect(lc)
    res['10 ②③ 5140 線上複本 ds04_orders 外包旗標分布(旗標, 筆數)'] = c.execute(
        'SELECT is_outsource_upper, COUNT(*) FROM ds04_orders WHERE COALESCE(is_deleted,0)=0 GROUP BY is_outsource_upper').fetchall()
    tabs = [x[0] for x in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    res['10 ②③ 5140 線上複本表名含 outsource / 外包 的'] = [x for x in tabs if re.search('outsource|外包', x, re.I)]
    c.close()
    os.remove(lc)
    res['5140 收尾'] = R.live_sha()
    # ══ 判定(子項 → 過 / 不合 / 跑不了)══
    b, k = res['3 ② 基線(HEAD 樹複本)'], res['3 ③ 破壞後']
    kd = k['不同的格(頁籤, 分區, Excel 列, 欄, Excel 值, 系統值)']
    cut_std = [x for x in kd if x[1] == '裁斷機' and x[3] == 'standard_time']
    J3 = {
        '① 那張表每一列的 Excel 公式原文在 _c879_body.json 逐字找得到': [
            '過' if all(h['命中數'] > 0 for h in hits.values()) else '不合',
            '12 條公式各自命中數 %s' % {fx: h['命中數'] for fx, h in hits.items()}],
        '② 系統算出來的值與 Excel 值逐格相同(差 > 1e-9 算不同)': [
            '過' if b['規格來源'].get('ok') and b['比的格數'] > 0 and not b['不同的格(頁籤, 分區, Excel 列, 欄, Excel 值, 系統值)'] else '不合',
            '規格來源 ok=%s;%d 列、比 %d 格、不同 %d 格 %s' % (b['規格來源'].get('ok'), b['列數'], b['比的格數'],
                                                    len(b['不同的格(頁籤, 分區, Excel 列, 欄, Excel 值, 系統值)']),
                                                    b['不同的格(頁籤, 分區, Excel 列, 欄, Excel 值, 系統值)'][:6])],
        '③ 紅向:標準時間改回不套寬放 ⇒ 裁斷機那一列標時必變 ⇒ 必紅': [
            '過' if cut_std and kd else '不合',
            '破壞後不同 %d 格,其中裁斷機標準時間 %d 格 %s' % (len(kd), len(cut_std), cut_std[:3])]}
    J10 = {
        '① 讀【主表某欄 == Y】那一種外包判定寫法命中 = 0': ['過' if not yhits else '不合', '命中 %d 處 %s' % (len(yhits), yhits[:4])],
        '② 列在外包分頁的單:裁斷 MP 與針車 MP 都 = 0': ['跑不了', '母體查不到:產品碼非註解行提到「永好」%d 處;5140 線上複本外包相關表 %s;ds04_orders 外包旗標分布 %s(旗標來自主表欄,不是外包分頁)'
                                          % (len(yong), res['10 ②③ 5140 線上複本表名含 outsource / 外包 的'], res['10 ②③ 5140 線上複本 ds04_orders 外包旗標分布(旗標, 筆數)'])],
        '③ 對照組:不在外包分頁的單,裁斷或針車 MP > 0': ['跑不了', '同 ②:沒有外包分頁就分不出「不在外包分頁的單」'],
        '④ 紅向:判定改成讀主表某欄 ⇒ ② 必變': ['跑不了', '要 ② 先成立才比得出「必變」;且現行判定本身就是讀主表欄(① 實得)']}
    res['判'] = {'3': J3, '10': J10}
    io.open(os.path.join(OUT, 'p225_b01_probe.json'), 'w', encoding='utf-8').write(json.dumps(res, ensure_ascii=False, indent=1, default=str))
    print(json.dumps(res['判'], ensure_ascii=False, indent=1)[:6000])
    return 0


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'child':
        sys.exit(child(sys.argv[2]))
    sys.exit(main())
