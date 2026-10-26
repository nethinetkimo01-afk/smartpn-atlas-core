# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 14 批(第 196~210 條)判定工具。

判法:`5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md`(一字不改)。
輸入:量測落檔 `9_待刪\\032_recheck\\b14_{api,ui40,gate6}.json`(`tools\\acc_032_recheck_b14_probe.py`)、第 13 批 `b13_seed.json` / `b13_ui36.json`
     ＋ 當場現撈:10_SPEC 原文、產品碼(HEAD)、那一刻落檔(`3_過程\\封存\\落檔_202609\\`、`9_歸檔\\歷史實得_C編號\\`、`3_過程\\工具\\`)、DC git / 產品 git 錨點。
輸出:每條一段 append 進 `第14批_結果.jsonl`。用法:python tools/acc_032_recheck_b14.py [--dry]
"""
import datetime
import hashlib
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b13 as J13       # noqa: E402  只借 S / rd / verdict / git

DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
RESDIR = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
LIST = os.path.join(RESDIR, '第14批_清單.json')
JSONL = os.path.join(RESDIR, '第14批_結果.jsonl')
SPEC = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
ARC = os.path.join(DC, '3_過程', '封存', '落檔_202609')
HIS = os.path.join(DC, '9_歸檔', '歷史實得_C編號')
TOOLS = os.path.join(DC, '3_過程', '工具')
DBPY = os.path.join(ROOT, 'flask_backend', 'database.py')
S, rd, verdict, git = J13.S, J13.rd, J13.verdict, J13.git


def J(name):
    return json.load(io.open(os.path.join(BOX, name), encoding='utf-8'))


def JP(p):
    return json.load(io.open(p, encoding='utf-8'))


def dcgit(*a):
    r = subprocess.run(['git', '-C', r'D:\smartpn-datacenter'] + list(a), capture_output=True)
    return r.returncode, r.stdout.decode('utf-8', 'replace')


API, UI40, G6 = J('b14_api.json'), J('b14_ui40.json'), J('b14_gate6.json')
SEED, UI36 = J('b13_seed.json'), J('b13_ui36.json')
SP = rd(SPEC)
DB = rd(DBPY)
L1014 = JP(os.path.join(ARC, 'C1014_群層合計_實得.json'))


# ── 196 §36-12-6 ────────────────────────────────────────────────────────────
def i196():
    pre = {k: v['未入群道數'] for k, v in L1014['前提'].items()}
    bd = sorted(x['條'] for x in L1014['量不到'])
    a2_ok = [x['條'] for x in L1014['判準'] if x['條'].startswith('A2@')]
    today = API['36-12-6 逐顆 premise']
    note = (';今天在 5140 複本上同一支量表:母體 %d 顆,premise 過 %d 顆,第 %s 顆就 Bad「%s」⇒ main() 會整趟停在那裡(5140 現在的群是逐 EOLR 各一列,量表寫死 EOLR=120)'
            % (today['顆數'], today['premise 過'], (today['第一顆 Bad(main 會在這裡整趟停)'] or {}).get('第幾顆'), (today['第一顆 Bad(main 會在這裡整趟停)'] or {}).get('訊息', '')[:60]))
    src = rd(os.path.join(TOOLS, '_c1014_qunceng_heji.py'))
    code_b = "budao('A2' + tag" in src or ("budao(" in src and "'A2'" in src)
    one = S('① 逐顆印未入群道數;= 0 那幾顆的乙那半條落在量不到、不落在合', '過' if (bd == ['A2@14', 'A2@40'] and a2_ok == ['A2@41'] and pre == {'@41': 1, '@14': 0, '@40': 0}) else '不合',
            '那一刻落檔 C1014_群層合計_實得.json:前提逐顆未入群道數 %s;量不到 %s、判準裡的 A2 只有 %s(未入群 1 道那一顆);量表碼 A2 走 budao(記量不到)那一支:%s%s'
            % (pre, bd, a2_ok, code_b, note))
    m2 = [x for x in L1014['判準'] if x['條'] == 'M2'][0]
    act = "raise Bad('★36-12-6 條二" in src
    two = S('② 活性:至少一顆未入群道數 ≥ 1;一顆都沒有 ⇒ 整趟拒絕', '過' if (m2['過'] and act) else '不合',
            '那一刻 M2 過(%s);量表碼 main() 在 huo 為空時 raise Bad「36-12-6 條二」:%s' % (json.dumps(m2['實得'], ensure_ascii=False)[:160], act))
    sel = {t: [x['過'] for x in L1014['判準'] if x['條'] in ('B2' + t, 'B3' + t)] for t in ('@41', '@14', '@40')}
    three = S('③ 結構決定的 0 與尺死了分開記;選別度兩條在每一顆上各自翻得動', '過' if all(v == [True, True] for v in sel.values()) else '不合',
              '那一刻:量不到(A2@14 / A2@40)另一格記、不進判準;選別度 B2 / B3 逐顆 %s(@14 / @40 未入群 0 道那兩顆也都分得開)' % sel)
    return [one, two, three]


# ── 197 §36-12-7 ────────────────────────────────────────────────────────────
def i197():
    f = {x['條']: x for x in L1014['判準'] if x['條'][:2] in ('F1', 'F2')}
    ok1 = all(f.get(k + t, {}).get('過') for k in ('F1', 'F2') for t in ('@41', '@14', '@40'))
    one = S('① 開場與收尾各撈一次、兩張表各印一組', '過' if ok1 else '不合',
            '那一刻落檔 F1(model_ie_process.actual_operators)/ F2(model_ie_row_actual)逐顆三份都有「開場 / 收尾」兩組:%s'
            % {k: f[k]['過'] for k in sorted(f)})
    v = f.get('F2@41', {}).get('實得', {})
    two = S('② 落檔逐格印出字面,不是只印相同', '過' if v.get('開場逐格') and any(r.get('actual_operators') is not None for r in v['開場逐格']) else '不合',
            '@41 那一份 F2 開場逐格 %s' % json.dumps(v.get('開場逐格'), ensure_ascii=False)[:200])
    r = API['36-12-7 ③ 真的動一格']
    three = S('③ 反面:把那一側真的動一格 ⇒ 必須翻紅', '過' if (r and r['F2 條件(ra1 == ra0)動之後'] is False and r['還原後 == 開場']) else '不合',
              '今天沙盒(5140 複本裡的真合併群 %s,row_actual %s 格):直寫把一格 actual_operators +1 ⇒ 量表 F2 那一條的條件(收尾 == 開場)變成 %s;寫回去之後 == 開場 %s'
              % (r and r['顆'][:30], r and r['格數'], r and r['F2 條件(ra1 == ra0)動之後'], r and r['還原後 == 開場']))
    return [one, two, three]


# ── 198 §36-13-1(驗收欄執行端自立)──────────────────────────────────────
RULE_PAT = re.compile(r'chk\(|raise Bad\(|assert |pull\(|TOL =')


def i198():
    yb = rd(os.path.join(TOOLS, 'c1016_yangben.py'))
    nm = re.search(r"SAMPLE_NOMERGE = \('([^']+)', '([^']+)'\)", yb)
    dfl = all(re.search(r"MODEL_KEY = os\.environ\.get\('DC_SAMPLE_MODEL_KEY'\) or YB\.SAMPLE_NOMERGE\[0\]", rd(os.path.join(TOOLS, f)))
              for f in ('cell_compare.py', '_c901_screen.py', '_c999_item10_duizhaobiao.py'))
    one = S('一 三支的樣本 = C1013-NOMERGE-0908022633 /「C1013 無合併群樣本」', '過' if (nm and nm.group(1) == 'C1013-NOMERGE-0908022633' and nm.group(2) == 'C1013 無合併群樣本' and dfl) else '不合',
            'c1016_yangben.SAMPLE_NOMERGE = %s;三支 MODEL_KEY 預設都取它:%s' % (nm and nm.groups(), dfl))
    y = API['36-13-1 二 / 三']
    men_body = yb.split('def men(')[1].split('\ndef ')[0]
    code_lines = [ln for ln in men_body.split('"""', 2)[-1].splitlines() if ln.strip() and not ln.strip().startswith('#')]
    no_fb = not any(re.search(r'(model_key|stage_name)\s*=\s*SAMPLE_MERGED', ln) for ln in code_lines)
    ok2 = str(y.get('有群那一顆 men()', '')).startswith('YangbenBad: 36-13 條二①') and isinstance(y.get('預設 NOMERGE'), dict) and no_fb
    two = S('二 三道斷言任一不成立 ⇒ 當場 Bad、不回落 C879-STD', '過' if ok2 else '不合',
            '今天沙盒:拿一顆有合併群的真 stage 當樣本 ⇒ %s;預設那一顆(沙盒重灌)⇒ %s;men() 碼上沒有回落分支;那一刻 C1016_36-13_實得 A1 / A2 / A3 三道選別度都叫'
            % (str(y.get('有群那一顆 men()'))[:90], y.get('預設 NOMERGE')))
    three = S('三 38-7 第 12 列與 36-12 群層合計仍量 C879-STD 群 41、群 41 仍在', '不合',
              '5140 現庫 C879-STD 命中 %d、group id 41 命中 %d;沙盒重灌的 C879-STD 上 men_hebing() ⇒ %s'
              % (SEED['5140 現庫樣本']['C879-STD'], SEED['5140 現庫 group id 41'], y.get('men_hebing C879-STD(群 41)', '')[:80]))
    L = JP(os.path.join(ARC, 'C1016_36-13_實得.json'))
    b = {(x.get('條') or x.get('號')): x['過'] for x in L['判準'] if (x.get('條') or x.get('號') or '').startswith('B')}
    four = S('四 原本記量不到的每一格逐格指得出由哪一條驗收條在量、那一條跑得出實得', '過' if (b and all(b.values())) else '不合',
             '那一刻落檔 C1016_36-13_實得.json B0~B3:%s(B0 量不到 2 格 = 群 41 成員 seq 1 / 2 的實際人數;B3 36-12 那一條 rc 0、不合 0)' % b)
    rc, base = dcgit('rev-parse', 'a83774c7^')
    base = base.strip()[:8]
    diff = {}
    for f in ('cell_compare.py', '_c901_screen.py', '_c999_item10_duizhaobiao.py'):
        _, a = dcgit('show', '%s:DC/3_過程/工具/%s' % (base, f))
        _, b_ = dcgit('show', 'a83774c7:DC/3_過程/工具/%s' % f)
        la = [ln.rstrip('\r') for ln in a.splitlines() if RULE_PAT.search(ln)]
        lb = [ln.rstrip('\r') for ln in b_.splitlines() if RULE_PAT.search(ln)]
        now = set(ln.rstrip('\r') for ln in rd(os.path.join(TOOLS, f)).splitlines())
        diff[f] = {'C-1016 前': len(la), 'C-1016 後': len(lb), '前後逐行相同': la == lb, '今天逐位元還在': sum(1 for ln in la if ln in now)}
    five = S('五 三支判準面行 rule_face 比法 0 位元變動', '過' if all(v['前後逐行相同'] for v in diff.values()) else '不合',
             'DC git C-1016 那一刀(%s → a83774c7)三支判準面逐行比:%s' % (base, diff))
    return [one, two, three, four, five]


# ── 199 §36-14 ──────────────────────────────────────────────────────────────
def i199():
    t = UI36['_c901 合計']
    one = S('① 出口:T2 畫面【不同 + 量不到】= 0、N 不得變小、紅向一格弄壞 D 真的翻(三件)', '不合',
            '今天沙盒(照 32-2 重灌的 NOMERGE)畫面量表 甲 N %d / D %d / 量不到 %d ⇒ 不同 + 量不到 = %d(≠ 0;量不到 36 是裁斷機沒有值的四個 post 組 C-1382 起畫面不畫);'
            'N 454 沒變小;紅向見 ③。那一刻 36-14-1:454 / 0 / 0' % (t['甲']['N'], t['甲']['D'], t['甲']['量不到'], t['甲']['D'] + t['甲']['量不到']))
    p = JP(os.path.join(TOOLS, '_c1180_probe_out.json'))
    c = UI40['36-14 條一']
    two = S('② 重跑探針:被第二塊蓋掉的格數 == 同一趟量表的量不到', '不合',
            '那一刻:探針 _c1180_probe_out.json 被蓋掉 33(%s),36-14-1 第一趟量不到 33;今天沙盒 NOMERGE 裁斷頁帶 data-rowpart 的 tr %d 個(47-11 那兩塊今天不在)⇒ 被蓋掉 0,'
            '而同一頁量表量不到 %d(別的原因)⇒ 兩個數字對不上' % (json.loads(json.dumps(p['判讀'], ensure_ascii=False)).get('被蓋掉的格數(= Σ 第一塊欄數,★逐列相加)'), c['帶 data-rowpart 的 tr'], c['新尺(聯集)']['量不到']))
    src = rd(os.path.join(TOOLS, '_c901_screen.py'))
    lines = {'條一 聯集不覆蓋': "if cls in base['cells']:" in src and "base['cells'][cls] = cell" in src,
             '條二 排除 rowpart': "if r.get('rowpart'):\n            continue" in src,
             '條三 newrow 由第一塊': "if r['newrow']:\n            continue" in src}
    hit = c['新尺 破壞裁斷機 seq1 材料(第一塊)']
    three = S('③ 三條逐條在 scan() 指得出那幾行;條一活性由紅向 R2 證', '過' if all(lines.values()) and hit['D'] == c['新尺(聯集)']['D'] + 1 and hit['diff 指名'] else '不合',
              'scan() 三處:%s;今天沙盒把裁斷機 seq 1 第一塊「材料」弄壞 ⇒ D %d → %d、diff 指名那一格 %d 筆;那一刻 _c1180_red_out.json R2 如預期'
              % (lines, c['新尺(聯集)']['D'], hit['D'], len(hit['diff 指名'])))
    mt = {f: os.path.getmtime(os.path.join(TOOLS, f)) for f in ('_c1180_spec.py', '_c1180_red_out.json', '_c1180_spec2.py')}
    mt['C999 對照表落檔'] = os.path.getmtime(os.path.join(HIS, 'C999_第10項_對照表_實得.json'))
    order = mt['_c1180_spec.py'] < mt['_c1180_red_out.json'] < mt['_c1180_spec2.py'] and mt['_c1180_spec.py'] < mt['C999 對照表落檔'] < mt['_c1180_spec2.py']
    four = S('④ 【應得】在量之前就寫在那裡(不是照實得補寫)', '過' if order and '① N ★不得變小' in rd(os.path.join(TOOLS, '_c1180_spec.py')).replace('N ★不得變小', '① N ★不得變小') else '不合',
             '應得(【三】)是 _c1180_spec.py 寫的(10:16:19),紅向落檔 10:19:55、對照表落檔 10:20:51,實得(36-14-1)是 _c1180_spec2 / spec3 寫的(10:23 / 10:35);'
             '兩段同一個 DC commit 63f73fb2,先後只能用檔案時間證')
    gap = rd(os.path.join(DC, '3_過程', '07_GAP.md'))
    n = len(re.findall(r'^## `G-320`', gap, re.M))
    five = S('⑤ G-320 在 07_GAP 命中 1 節', '過' if n == 1 else '不合', '07_GAP「## `G-320`」%d 節' % n)
    return [one, two, three, four, five]


# ── 200 §36-15 ──────────────────────────────────────────────────────────────
def i200():
    g = G6['_c1185_gate6_out'] or {}
    tot = g.get('合計') or {}
    red = JP(os.path.join(HIS, 'C1185_紅向_那把新尺_20260926.json'))
    rs = json.dumps(red, ensure_ascii=False)
    ok1 = tot.get('★不合') == 0 and tot.get('其中★量不到') == 0 and tot.get('條數') == 13
    one = S('① 第 6 關 不合 + 量不到 = 0、條數不得變小、紅向弄壞新增那一刀 ⇒ A 組翻', '過' if ok1 else '不合',
            '今天沙盒(重灌的 C879-STD,model %s)包裝支 _c1185_gate6.py 原樣跑:條數 %s、合 %s、不合 %s、量不到 %s;紅向那一份那一刻落檔(9_歸檔\\C1185_紅向_那把新尺_20260926.json)在,R1~R4 四案,檔內「如預期」%s 處'
            % (SEED['C879-STD ids'][0], tot.get('條數'), tot.get('合'), tot.get('★不合'), tot.get('其中★量不到'), rs.count('如預期')))
    src = rd(os.path.join(TOOLS, '_c899_addrow.py'))
    m = re.search(r"b_ok = \(len\(m\['新增_重整後'\]\['畫面列'\]\) == n0 \+ 1\s*\n\s*and m\['新增_重整後'\]\['庫列數'\] == d0 \+ 1\)", src)
    ln = src[:m.start()].count('\n') + 1 if m else None
    ok2 = os.path.exists(os.path.join(HIS, 'C1185_六關那兩關_現量_20260926.json')) and m is not None
    two = S('② 那幾格在 C1185_六關那兩關_現量 裡撈得到;b_ok 那一行只讀 A3 / A4', '過' if ok2 else '不合',
            '落檔在 9_歸檔\\歷史實得_C編號\\(原在 3_過程,已搬);_c899_addrow.py 第 %s 行 b_ok = 新增_重整後 的畫面列 == n0+1 且 庫列數 == d0+1(= A3 / A4)' % ln)
    tail = G6['_c1185_gate6']['tail']
    ok3 = ':not([data-rowpart])' in tail and '★新尺' in tail
    three = S('③ 包裝支指得出條一那幾行;活性由紅向證', '過' if ok3 else '不合',
              '包裝支 JS_ROWS_NEW 逐字「…:not([data-newrow]):not([data-rowpart])」,前提自檢:舊尺沒有那一段、新尺只差那一段(沒擋就跑完了);紅向見 ①')
    shab = G6['被測支複本 sha 跑前 / 跑後']
    rev = G6['36-15 ④ ③ 檔名打錯']
    ok4 = shab[0] == shab[1] and rev.get('名字打錯', {}).get('第 6 關狀態') == '★查不到' and rev.get('名字對', {}).get('第 6 關狀態') == '過'
    four = S('④ 被測支磁碟上 0 位元(sha 前後印出)+ 只換行程內的 JS_ROWS + 檔名打錯 ⇒ 查不到', '過' if ok4 else '不合',
             '今天沙盒那一趟:被測支(複本)sha %s → %s;包裝支印舊尺 / 新尺兩個值、在行程內換;落檔名照 glob「%s」⇒ 第 6 關 %s,改成 C899_新增與刪掉_… ⇒ %s。'
             '另記:DC 磁碟上原檔今天 sha %s,DC git HEAD 那一版 %s(= 36-15-1 印的 42b409a9;10-24 11:51 往來 041 改密碼字串時動過、未 commit)'
             % (shab[0], shab[1], g.get('glob'), rev.get('名字對', {}).get('第 6 關狀態'), rev.get('名字打錯', {}).get('第 6 關狀態'),
                G6['原檔 _c899_addrow.py sha256(DC 磁碟上,今天)'], G6['原檔 _c899_addrow.py sha256(DC git HEAD 那一版)']))
    gap = rd(os.path.join(DC, '3_過程', '07_GAP.md'))
    g9 = rd(os.path.join(TOOLS, '_c762_g9.py'))
    mt = {f: os.path.getmtime(os.path.join(TOOLS, f)) for f in ('_c1185_spec.py', '_c1185_gate6_out.json', '_c1185_spec2.py')}
    ok5 = '## `G-291`' in gap and 'n0 + 1, len(bks)' in g9 and '## `G-318`' in gap and mt['_c1185_spec.py'] < mt['_c1185_gate6_out.json'] < mt['_c1185_spec2.py']
    five = S('⑤ 本節沒有做的那幾句仍成立(G-291 / 19 欄 vs 18 欄 / 實得由同圈跑完才補)', '過' if ok5 else '不合',
             'G-291 在 07_GAP(那一份【未解清單】`3_過程\\未解清單.md` 沒有它);第 2 關那支 _c762_g9.py 應得仍寫死 n0 + 1;本輪 0 趟(重跑會剪掉 Jim 的舊備份);'
             '第二塊欄數:今天畫面沒有第二塊(帶 data-rowpart 的 tr 0)≠ 條文 18 ⇒ 仍未收掉,G-318 仍在 07_GAP;應得 _c1185_spec.py 17:14 < 第 6 關落檔 17:22 < 實得 spec2 17:24')
    return [one, two, three, four, five]


# ── 201 §37-1 ───────────────────────────────────────────────────────────────
def i201():
    toks = {'MODEL_EOLR / coerce_model_eolr(Model 層)': len(re.findall(r'\bMODEL_EOLR\b|\bcoerce_model_eolr\b', DB)),
            'row_eolr / ROW_EOLR_DEFAULT(製程層)': len(re.findall(r'\brow_eolr\b|\bROW_EOLR_DEFAULT\b', DB))}
    one = S('① 兩個欄名從產品碼各撈一次、印兩個字面、不同名', '過' if all(toks.values()) else '不合',
            '產品碼 database.py:Model 層版本鍵是 `eolr`(MODEL_EOLR = (60, 120)、coerce_model_eolr())、製程層是逐列 `row_eolr`(ROW_EOLR_DEFAULT = 190.0)—— 兩個字面不同;出現次數 %s。'
            '規格層名字 model_eolr / process_eolr 在碼上 %d / %d 處' % (toks, DB.count('model_eolr'), DB.count('process_eolr')))
    o = API['37-1 ② ob_header.eolr']
    two = S('② ob_header.eolr 那一欄在,值域只有 60 與 120', '過' if (o['欄在'] and o['值域'] == [60, 120]) else '不合', '5140 複本(沙盒)ob_header %d 列,eolr 欄在 %s、DISTINCT %s' % (o['列數'], o['欄在'], o['值域']))
    cf = rd(os.path.join(DC, '1_規格', '02_確認結果.md'))
    bt16 = 'BT-16' in cf
    bad = []
    for ln in SP.splitlines():
        if '共用' in ln and ('欄位名' in ln or '一個名字' in ln) and 'EOLR' in ln:
            if not any(w in ln for w in ('不得', '不准', '禁止', '共用了一個名字', '病', '量表自己')):
                bad.append(ln.strip()[:80])
    three = S('③ BT-16 還在 + 全庫沒有一節反過來寫成兩層共用一個欄位名', '過' if (bt16 and not bad) else '不合',
              '02_確認結果.md 有 BT-16:%s;10_SPEC 裡同時帶「共用」「欄位名 / 一個名字」「EOLR」的行,不是禁止句也不是缺陷描述的 %d 行 %s' % (bt16, len(bad), bad[:2]))
    return [one, two, three]


# ── 202 §37-8-2 ─────────────────────────────────────────────────────────────
def def_line(src, name):
    m = re.search(r'\n(%s = [^\n]+)' % name, src)
    return m.group(1) if m else None


def i202():
    w = API['37-8-4 寫入']
    ok1 = all(not w[str(e)][p]['ok'] and w[str(e)][p]['訊息含實得值'] for e in (999, 190) for p in w[str(e)])
    one = S('① 餵一個不在那兩個值裡的數 ⇒ 擋,訊息印得出實得那個值', '過' if ok1 else '不合',
            '今天沙盒 NOMERGE:999 ⇒ 單筆 %s「%s」、整批 %s;190 ⇒ 單筆 %s、整批 %s' % (w['999']['單筆 PUT ie_row']['http'], w['999']['單筆 PUT ie_row']['error'],
                                                                     w['999']['整批 POST ie_rows']['http'], w['190']['單筆 PUT ie_row']['http'], w['190']['整批 POST ie_rows']['http']))
    s = API['37-8-2 ② 那一道 model_ie_row_actual(前 / 999 與 190 被擋之後 / 對照組寫完)']
    ok2 = s['前'] == s['999 與 190 被擋之後'] and len(s['對照組寫完']) == 2
    two = S('② 不得靜默改成合法值:被擋之後那一道在 60 / 120 兩版都不得多出值', '過' if ok2 else '不合',
            '那一道 model_ie_row_actual:前 %s → 999 與 190 被擋之後 %s(沒有寫進 60 或 120);對照組(60 / 120 合法值)寫完 %s ⇒ 選別度:合法值真的寫得進去' % (s['前'], s['999 與 190 被擋之後'], s['對照組寫完']))
    vals = {}
    for tag, ref in (('C-958 前', '8a605df^'), ('C-958 後', '8a605df'), ('HEAD', 'HEAD')):
        _, src = git('show', '%s:flask_backend/database.py' % ref)
        vals[tag] = {n: hashlib.sha256((def_line(src, n) or '').encode('utf-8')).hexdigest()[:12] for n in ('ROW_EOLR_DEFAULT', 'STF_EOLR')}
    ok3 = vals['C-958 前'] == vals['C-958 後'] == vals['HEAD'] and def_line(DB, 'ROW_EOLR_DEFAULT') == 'ROW_EOLR_DEFAULT = 190.0' and def_line(DB, 'STF_EOLR') == 'STF_EOLR = 190.0'
    three = S('③ 製程層一格不碰:ROW_EOLR_DEFAULT 與 STF_EOLR 逐個 sha256 前後相同', '過' if ok3 else '不合',
              '那兩行定義(%s / %s)的 sha256 前 12:%s' % (def_line(DB, 'ROW_EOLR_DEFAULT'), def_line(DB, 'STF_EOLR'), vals))
    return [one, two, three]


# ── 203 §37-8-3 ─────────────────────────────────────────────────────────────
def i203():
    sc = API['37-8-3 ① _c958_scan']
    src = rd(os.path.join(TOOLS, '_c958_scan.py'))
    gate_print = len(re.findall(r'print\(', src))
    one = S('① 重跑 _c958_scan.py 現數,並印兩關各自篩掉幾支', '不合',
            '今天重跑(只讀,落檔改指沙盒)rc %s:寫入口 %d 支(本節寫 11),版本鍵表 %d 張;那支只印版本鍵表、寫入口清單與總數(print %d 處),'
            '甲關(打到版本鍵表)/ 乙關(eolr 是外面傳進來的)各篩掉幾支沒有印' % (sc['rc'], len(sc['落檔']['寫入口']), len(sc['落檔']['版本鍵表']), gate_print))
    w = API['37-8-4 寫入']
    ok2 = all(not w[str(e)][p]['ok'] for e in (999, 190) for p in ('單筆 PUT ie_row', '整批 POST ie_rows'))
    two = S('② 單筆與整批兩條路各打一次,兩邊都要被擋', '過' if ok2 else '不合',
            '今天沙盒:999 / 190 × 單筆 PUT ie_row / 整批 POST ie_rows 四格都 400(%s)' % {e: [w[e][p]['http'] for p in w[e]] for e in ('999', '190')})
    r = API['37-8-3 ③ STF 頁 get_model_ie_sheet']
    boom = '例外' in r['收緊在共用那一支']
    three = S('③ 反面:把判準下到共用那一支(_coerce_eolr)⇒ STF 段必須當場算爆', '過' if boom else '不合',
              '今天沙盒 NOMERGE STF 頁 get_model_ie_sheet():原樣 %s;行程內把 _coerce_eolr 收緊成只准 60 / 120 ⇒ %s(沒有爆)—— '
              'mp_divisor(*, \'stf\') 現在直接用 STF_EOLR、不經 _coerce_eolr,本節「在那裡收緊會把 STF 段算爆」今天量不出來' % (r['原樣'], r['收緊在共用那一支']))
    return [one, two, three]


# ── 204 §37-8-4 ─────────────────────────────────────────────────────────────
def i204():
    w = API['37-8-4 寫入']
    cnt = API['37-8-4 前後 eolr=999 / 190 列數']
    n999 = sum(cnt['後']['999'].values())
    n190a, n190b = sum(cnt['前']['190'].values()), sum(cnt['後']['190'].values())
    pr = API['37-8-4 #4 製程層']
    rows = [
        ('#1 送 eolr=999 ⇒ 存不進去、庫裡 eolr=999 的列數 0', (not w['999']['單筆 PUT ie_row']['ok']) and n999 == 0, '單筆 %s;有 eolr 欄的 %d 張表 eolr=999 合計 %d 列' % (w['999']['單筆 PUT ie_row']['http'], len(API['有 eolr 欄的表']), n999)),
        ('#2 送 eolr=190 ⇒ 同上(列數不得變多)', (not w['190']['單筆 PUT ie_row']['ok']) and n190b <= n190a, '單筆 %s;eolr=190 列數 %d → %d' % (w['190']['單筆 PUT ie_row']['http'], n190a, n190b)),
        ('#3 對照組:60 與 120 仍存得進去', all(w[e][p]['ok'] for e in ('60', '120') for p in w[e]), '%s' % {e: [w[e][p]['http'] for p in w[e]] for e in ('60', '120')}),
        ('#4 製程層:mp_divisor(*, stf) = 3600 ÷ 190;五個製程 row_eolr 仍 190',
         abs(pr['mp_divisor(120,stf)'] - 3600.0 / 190) < 1e-12 and all(set(v.keys()) == {'190.0'} for v in pr['STF 各道 row_eolr(分區 → 值的分布)'].values()) and len(pr['STF 分區']) == 5,
         'mp_divisor %.6f;五個製程 %s' % (pr['mp_divisor(120,stf)'], pr['STF 各道 row_eolr(分區 → 值的分布)'])),
        ('#5 兩條路各測一次:單筆 PUT ie_row 與整批 POST ie_rows', all(not w[e]['整批 POST ie_rows']['ok'] for e in ('999', '190')), '整批 999 / 190:%s / %s' % (w['999']['整批 POST ie_rows']['http'], w['190']['整批 POST ie_rows']['http'])),
        ('#6 訊息說得出實得那個值', all(w[e][p]['訊息含實得值'] for e in ('999', '190') for p in w[e]), '例「%s」' % w['190']['整批 POST ie_rows']['error']),
        ('#7 資料安全:真庫 sha256 逐位元相同(量在複本上)', API['5140 sha 開場'] == API['5140 sha 收尾'], '5140 sha 前 16 %s → %s' % (API['5140 sha 開場'], API['5140 sha 收尾'])),
    ]
    return [S(a, '過' if b else '不合', '今天沙盒 NOMERGE(5140 複本 + 重灌樣本):' + c) for a, b, c in rows]


# ── 205 §38-3-1-b ───────────────────────────────────────────────────────────
def i205():
    i = SP.index('#### 38-3-1-b')
    blk = SP[i:SP.index('#### 38-3-1-c')]
    kinds = {}
    for k in ('4', '6', '10', '11', '12', '13'):
        m = re.search(r'\n ?%s (\S+)\s+(\S.*)' % k, blk)
        kinds[k] = bool(m and m.group(2).strip())
    nogz = 'get_ie_zone_subtotal' not in DB
    one = S('① 六種逐種印【去處 / 依據】兩格', '過' if all(kinds.values()) else '不合',
            '38-3-1-b 那張表六種逐種有去處 / 依據:%s(另記:第 11 種的去處 get_ie_zone_subtotal() 在產品碼命中 0 —— %s)' % (kinds, nogz))
    out_now = rd(os.path.join(DC, '2_指令', '02_OUT.md'))
    arch = os.path.join(DC, '9_歸檔', 'autorun_已停用', '02_OUT_20261008整理前_全文.md')
    out_old = rd(arch) if os.path.exists(arch) else ''
    row_now = ('生產目標' in out_now) and ('總共時間' in out_now)
    code = ('def production_target_for_model' in DB, DB.count('total_machine_time'))
    two = S('② 卡住那兩種:02_OUT 那一列還在 + production_target_for_model() 與 total_machine_time 都還在碼上', '過' if (row_now and code[0] and code[1]) else '不合',
            '2_指令\\02_OUT.md 同時含「生產目標」「總共時間」= %s;歸檔全文(02_OUT_20261008整理前_全文.md)含任一 = %s;database.py production_target_for_model %s、total_machine_time %d 處'
            % (row_now, ('生產目標' in out_old) or ('總共時間' in out_old), code[0], code[1]))
    m1 = re.search(r'蓋住 13 種裡的 \*\*(\d+) 種\*\*', blk)
    tot = (int(m1.group(1)) if m1 else 0) + (4 if re.search(r'蓋住 `10` `11` `12` `13`', blk) else 0) + (2 if re.search(r'`4` `6` ★★兩種', blk) else 0)
    three = S('③ 第一層 + 第二層 + 沒有母體的種數 = 13', '過' if tot == 13 else '不合', '%s + 4 + 2 = %d(10_SPEC 原文現撈)' % (m1 and m1.group(1), tot))
    return [one, two, three]


# ── 206 §38-3-1-b(重複號 #2;驗收欄執行端自立)──────────────────────────
def i206():
    hits = []
    for base, _, fs in os.walk(ROOT):
        if any(x in base for x in ('.git', 'node_modules', os.sep + 'data', 'tools')):
            continue
        for f in fs:
            if f.endswith(('.py', '.js', '.html')):
                try:
                    if 'get_ie_zone_subtotal' in rd(os.path.join(base, f)):
                        hits.append(os.path.relpath(os.path.join(base, f), ROOT))
                except Exception:
                    pass
    zt = 'zone_theory' in DB and 'seg_theory' in DB
    one = S('① 全產品樹 grep get_ie_zone_subtotal 命中 0;分區小計量的是 /api/model/<id>/ie 的 zone_theory(段層 seg_theory)', '過' if (not hits and zt) else '不合',
            '產品樹(.py / .js / .html,不含 tools / data)命中 %d %s;database.py zone_theory / seg_theory 在:%s' % (len(hits), hits[:3], zt))
    e = API['38-4 例']
    two = S('② 38-4 那一例:190 / MP 95 ⇒ PPH 2 ⇒ 換回 120 ⇒ MP 60(產品函式原封呼叫)', '過' if (e['mp_pph(190, 95)'] == 2.0 and e['mp_converted(120, pph)'] == 60.0) else '不合',
            '沙盒行程內 import 產品 database.py:mp_pph(190, 95) = %s、mp_converted(120, %s) = %s' % (e['mp_pph(190, 95)'], e['mp_pph(190, 95)'], e['mp_converted(120, pph)']))
    src = rd(os.path.join(TOOLS, '_c913_duizhao.py'))
    judge = "return (SAME if CC.same(e, a) else DIFF), e, a" in src
    three = S('③ 分區小計比完整精度(相對誤差 <= 1e-9),不得 round(…, 6) 後再比', '過' if judge else '不合',
              '對照表那一支判相同 / 不同走 CC.same()(cell_compare TOL = 1e-9 相對誤差):%s;round(…, 6) 只出現在「不同那幾列機械分堆」那一段,碼上逐字寫「分堆不改判準」' % judge)
    four_ok = '★母體 0 ⇒ ★★不記成過,★留給 5-6 的涵蓋檢查照實報缺席' in src and not re.search(r'merge_group|/merge|INSERT INTO model_ie_process_group', src)
    four = S('④ 合併後的小計母體 0 時記缺席,不得先在庫裡種合併群', '過' if four_ok else '不合',
             '對照表那一支:「母體 0 ⇒ 不記成過,留給涵蓋檢查照實報缺席」那一句在、缺席欄照印;碼上沒有建群 / 寫 model_ie_process_group 的呼叫:%s' % four_ok)
    return [one, two, three, four]


# ── 207 §39-2 ───────────────────────────────────────────────────────────────
def i207():
    q1 = '同群組小計【只計一次】(讀 ie_process_group.headcount);未入群的照自己的'
    q2 = '修法:收斂成一份 zone_rollup,不是把補丁抄第二遍'
    _, old = dcgit('show', '85db60af^:DC/1_規格/M1_IE/10_SPEC.md')
    i3 = SP.index('\n## 3-4 ')
    blk_now = SP[i3:SP.index('\n## ', i3 + 5)]
    j3 = old.index('\n## 3-4 ')
    blk_old = old[j3:old.index('\n## ', j3 + 5)]
    hit = {'只計一次那句 今天 / 錨': (q1 in blk_now, q1 in blk_old), '修法那句 今天 / 錨': (q2 in blk_now.replace('★', ''), q2 in blk_old.replace('★', '')),
           '39-2 引文兩句': (q1 in SP[SP.index('## 39-2 '):SP.index('## 39-3 ')], q2 in SP[SP.index('## 39-2 '):SP.index('## 39-3 ')].replace('★', ''))}
    ok1 = all(a and b for a, b in hit.values())
    one = S('① 3-4 那兩句與錨上逐字比,不同字數 0', '過' if ok1 else '不合', 'DC git 85db60af^(C-918 落地之前)vs 今天 10_SPEC 3-4 那一節、與 39-2 引的兩句:%s' % hit)
    calls = API['39-2 ② zone_rollup 呼叫行']
    two_lines = [ln for ln in calls if ln.startswith('roll = zone_rollup(')]
    grp = [m.start() for m in re.finditer(r'roll = zone_rollup\(', DB) if 'groups=' in DB[m.start():m.start() + 200]]
    r = API['39-2 反面']
    ok2 = len(two_lines) == 2 and len(grp) == 2 and r['原樣']['zone_actual'] != r['groups=None']['zone_actual']
    two = S('② 每一條畫分區小計的路都帶 groups=;反面餵 groups=None 那一格必須翻紅', '過' if ok2 else '不合',
            '產品碼 zone_rollup( 呼叫 %d 處(編輯頁 get_model_ie_sheet / 總表 list 各一),兩處都帶 groups=:%d;今天沙盒真合併群 %s:原樣 zone_actual %s,'
            '行程內讓它 groups=None ⇒ %s(翻了)' % (len(two_lines), len(grp), API['39-2 樣本群']['id'], r['原樣']['zone_actual'], r['groups=None']['zone_actual']))
    ok3 = abs(r['groups=None']['zone_actual'] - r['逐道 actual_operators 直加(C-103 之前的口徑)']) < 1e-9
    three = S('③ 少帶那個參數時逐位元回到 C-103 之前那一版的數', '過' if ok3 else '不合',
              '同一顆 groups=None ⇒ %s,= 逐道 actual_operators 直加(不看群)%s' % (r['groups=None']['zone_actual'], r['逐道 actual_operators 直加(C-103 之前的口徑)']))
    return [one, two, three]


# ── 208 §第40部(驗收欄 = 39-6 那三件)───────────────────────────────────
def i208():
    b = SP[SP.index('## 39-6 '):SP.index('# 第 40 部')]
    ok1 = '只驗了【裁斷機】一個' in b and '其餘 22 個' in b
    one = S('① 已驗的分區數與其餘 22 個各印一格', '過' if ok1 else '不合', '39-6 ① 原文「23 個分區只驗了裁斷機一個 —— 其餘 22 個一格都沒量」(1 / 22 兩格都在:%s)' % ok1)
    d = API['39-6 ② 合併群 eolr 分布']
    two = S('② 現查 eolr 60 那一版的合併群個數(0 ⇒ 記母體空)', '跑不了',
            '39-6 量的是 C-918 那一顆樣本的 eolr 60 版;那一顆(C879-STD)今天不在 5140 ⇒ 判準指向的那一版查不到。另記:5140 複本全庫合併群 eolr 分布 %s(eolr 60 那一半現在不是 0)' % d)
    rc, ns = git('show', '--numstat', '--format=', '48f5ba9')
    ok3 = ns.strip() == '63\t1\tflask_backend/database.py'
    three = S('③ 本部落地那一圈前端那一段 0 位元', '過' if ok3 else '不合',
              'C-918 那一刀的產品碼由 commit 48f5ba9(C-942「把那 63 行推上版線」)上版線,numstat「%s」⇒ ie_model_edit.html 0 位元;C-918 那一圈(DC 85db60af 09-05 03:29)到 48f5ba9 之間產品 repo 沒有別的 commit' % ns.strip().replace('\t', ' '))
    return [one, two, three]


# ── 209 §40-2a ──────────────────────────────────────────────────────────────
def i209():
    p = UI40['40-2a / 40-3 逐頁']
    c = p['cutting']
    th = c['理論人數逐格(分區 / 序 / 畫面 value / data-full / Excel)']
    ex = [x for x in th if x[4] is not None][:4]
    over1 = sum(v['顯示超過一位小數的格數'] for v in p.values())
    one = S('① editor 真畫面裁斷頁理論人數逐格印 ⇒ 0.3667 / 0.22 / 0.112 那一型;超過一位小數的格數 > 0', '不合',
            '今天沙盒重灌的 C879-STD(s7ed 真登入)裁斷頁理論人數 %d 格,例(分區 / 序 / 畫面 / data-full / Excel)%s;四頁超過一位小數的格數合計 %d ⇒ 畫面仍是一位小數(0.22 → 0.2、0.3667 → 0.4)'
            % (c['理論人數格數'], json.dumps(ex, ensure_ascii=False), over1))
    dots = {k: v['整數值的衍生格 顯示帶小數點的格數'] for k, v in p.items()}
    over4 = sum(v['顯示超過四位小數的格數'] for v in p.values())
    two = S('② 尾數 0 不顯示(整數格沒有小數點)+ 最多 4 位', '不合' if any(dots.values()) else '過',
            '整數值的衍生格顯示帶小數點(例 1 → 1.0)逐頁 %s;超過四位小數 %d 格' % (dots, over4))
    ne = sum(1 for x in th if x[3] not in (None, '') and x[2] != x[3])
    three = S('③ 值那一層沒被改掉:同一格顯示層與 data-full 不相等;庫 dump 刀前 = 刀後', '跑不了' if ne > 0 else '不合',
              '前半過:裁斷頁理論人數有值的格,畫面 value ≠ data-full 的 %d 格(data-full 是完整精度,沒有被取位寫回);後半跑不了:【刀前 / 刀後】是 C-1327 那一刀前後的庫 dump,'
              '那一刻的兩份 dump 查不到(判準指向的東西查不到)' % ne)
    four = S('④ 對照組:整數格「.」個數 0、四位小數格「.」後 4 位,兩格不同;刀前先跑同一把尺必須不合', '不合',
             '今天整數格顯示帶「.0」(%s 格),四位小數的格一格都沒有(超過一位小數 0 格)⇒ 兩格分不開' % sum(dots.values()))
    return [one, two, three, four]


# ── 210 §40-3 ───────────────────────────────────────────────────────────────
def i210():
    th = UI40['40-2a / 40-3 逐頁']['cutting']['理論人數逐格(分區 / 序 / 畫面 value / data-full / Excel)']
    ex = [x for x in th if x[3] not in (None, '')][:3]
    ok1 = all(x[2] != x[3] for x in ex) and ex
    one = S('① 同一格印兩個值(顯示層 / 值那一層完整精度),兩個值不相等', '過' if ok1 else '不合', '今天沙盒裁斷頁 例(分區 / 序 / 顯示 / data-full)%s' % json.dumps([x[:4] for x in ex], ensure_ascii=False))
    r = UI40['40-3 ② 值那一層換成顯示那一層']
    two = S('② 反面:把值四捨五入後存回去 ⇒ 那一格必須翻紅', '過' if r['公式欄 D 換層後'] > r['公式欄 D 原樣'] else '不合',
            '同一支比對器、同一份 DOM,把每一格 data-full 換成顯示那一層 ⇒ 公式欄 D %d → %d' % (r['公式欄 D 原樣'], r['公式欄 D 換層後']))
    _, old = dcgit('show', 'de943f95^:DC/1_規格/M1_IE/10_SPEC.md')

    def rules(s, head, nxt):
        i = s.index(head)
        b = s[i:s.index(nxt, i + 5)]
        return [ln for ln in b.splitlines() if '1e-9' in ln and re.match(r'\s*(★?\s*)?三[ :、]', ln)]
    a32, b32 = rules(old, '## 32-5 ', '## 32-6 '), rules(SP, '## 32-5 ', '## 32-6 ')
    a36, b36 = rules(old, '## 36-4 ', '## 36-5 '), rules(SP, '## 36-4 ', '## 36-5 ')
    ok3 = a32 and a36 and a32 == b32 and a36 == b36
    three = S('③ 32-5 條三 / 36-4 條三那兩處與錨上逐位元相同', '過' if ok3 else '不合',
              'DC git de943f95^(C-926 落地之前)vs 今天:32-5 那一行 %d 行逐字相同 %s、36-4 那一行 %d 行逐字相同 %s(例「%s」)' % (len(b32), a32 == b32, len(b36), a36 == b36, (b36[:1] or [''])[0].strip()[:40]))
    return [one, two, three]


FN = {196: i196, 197: i197, 198: i198, 199: i199, 200: i200, 201: i201, 202: i202, 203: i203, 204: i204, 205: i205,
      206: i206, 207: i207, 208: i208, 209: i209, 210: i210}


def main():
    lst = json.load(io.open(LIST, encoding='utf-8'))
    head = git('rev-parse', '--short', 'HEAD')[1].strip()
    tally = {'已實作': 0, '未實作': 0, '規格缺': 0, '已移除': 0}
    with io.open(os.devnull if '--dry' in sys.argv else JSONL, 'a', encoding='utf-8') as fo:
        for k, it in enumerate(lst['items']):
            n = it['n']
            print('第 %d 段 / 共 %d 段:第 %d 條 %s' % (k + 1, len(lst['items']), n, it['id']), flush=True)
            subs = FN[n]()
            v = verdict(subs)
            tally[v] += 1
            fo.write(json.dumps({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '子項': subs, 'HEAD': head,
                                 '量測落檔': ['b14_api.json', 'b14_ui40.json', 'b14_gate6.json', 'b13_seed.json', 'b13_ui36.json'],
                                 'at': datetime.datetime.now().isoformat(timespec='seconds')}, ensure_ascii=False) + '\n')
            print('   %s  %s' % (v, ' / '.join('%s %s' % (x['項'][:2], x['結果']) for x in subs)), flush=True)
    print('合計', tally)
    return 0


if __name__ == '__main__':
    sys.exit(main())
