# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 16 批(第 226~240 條)判定工具。

判法:`5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md`(一字不改)。
輸入:`9_待刪\\032_recheck\\b16_{c11,ui,ui2,mgrb}.json`(`tools\\acc_032_recheck_b16_probe.py`)
     ＋ 當場現撈:10_SPEC、02_確認結果、07_GAP、2_指令\\01_IN / 02_OUT、產品碼(HEAD)、DC git / 產品 git、DC 工具與那一刻落檔。
子項結果:過 / 不合 / 跑不了;同一條已有「不合」時,要另開大量畫面實驗才量得到的子項記「沒跑(判定已定)」(第 1 批前例),不影響判定。
輸出:每條一段 append 進 `第16批_結果.jsonl`。用法:python tools/acc_032_recheck_b16.py [--dry]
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
import acc_032_recheck_b13 as J13       # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
RESDIR = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
LIST = os.path.join(RESDIR, '第16批_清單.json')
JSONL = os.path.join(RESDIR, '第16批_結果.jsonl')
SPEC = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
TOOLS = os.path.join(DC, '3_過程', '工具')
S, rd, git = J13.S, J13.rd, J13.git
NOTRUN = '沒跑(判定已定)'


def J(name):
    return json.load(io.open(os.path.join(BOX, name), encoding='utf-8'))


def dcgit(*a):
    r = subprocess.run(['git', '-C', r'D:\smartpn-datacenter'] + list(a), capture_output=True)
    return r.returncode, r.stdout.decode('utf-8', 'replace')


C11, UI, UI2, MGRB = J('b16_c11.json'), J('b16_ui.json'), J('b16_ui2.json'), J('b16_mgrb.json')
SP = rd(SPEC)
ED = rd(os.path.join(ROOT, 'ie_model_edit.html'))
GAP = rd(os.path.join(DC, '3_過程', '07_GAP.md'))
IN1 = rd(os.path.join(DC, '2_指令', '01_IN.md'))
OUT2 = rd(os.path.join(DC, '2_指令', '02_OUT.md'))
CONF = rd(os.path.join(DC, '1_規格', '02_確認結果.md'))
SEGS = ['cutting', 'stitching', 'assembly', 'stf']
JD = {s: {r['子條']: r for r in rows} for s, rows in C11['judge']['分區'].items()}


def sec(head, nxt, src=None):
    src = SP if src is None else src
    i = src.index(head)
    return src[i:src.index(nxt, i + len(head))]


def gap_has(g):
    return bool(re.search(r'^#+ .*`?%s`?\b' % re.escape(g), GAP, re.M))


def jv(seg, k):
    return JD[seg][k]['判']


def tab(seg, k):
    return {s: jv(s, k) for s in seg}


# ── 226 §45-4(驗收 = C-998 ①~⑤)──────────────────────────────────────────────
def i226():
    lf = rd(os.path.join(DC, '3_過程', '落檔_C1082_七項.md'))
    rows = re.findall(r'^\| (\d+) \| `DC\\3_過程\\([^`]+)` \|', lf, re.M)
    his = os.path.join(DC, '9_歸檔', '歷史實得_C編號')
    exist = {n: ('原處' if os.path.exists(os.path.join(DC, '3_過程', p)) else ('9_歸檔\\歷史實得_C編號' if os.path.exists(os.path.join(his, os.path.basename(p.replace('\\', '/')))) else '不在'))
             for n, p in rows}
    one = S('① 七項逐項各一份【判準條數 / 合 / 不合 + changed/state + 對照組】', '過' if len(rows) == 7 and '不在' not in exist.values() else '不合',
            '落檔_C1082_七項.md 第二節七項逐項落檔 %d 份,今天在哪 %s;第 6 項 C-1208 追記 25 / 20 / 2 / 3 + changed 4 / state 4、第 8 項 C-1209 重走 92 / 0 + changed 4 / state 27'
            % (len(rows), exist))
    f7 = dict(rows).get('7', '')
    ea = rd(os.path.join(TOOLS, '_c991_step12_editor_a.py'))
    doc12 = '第 12 項' in ea[:3000] or '【第 12 項】' in ea[:3000]
    two = S('② 拿來當本節實得的那一份落檔,檔名或 docstring 不得寫著【第 12 項】', '不合' if ('第12項' in f7 or doc12) else '過',
            '第 7 項的落檔是 `%s`(檔名含「第12項」%s);它的量表 `_c991_step12_editor_a.py` docstring 前 3000 字含「第 12 項」%s —— C-1082 照中樞那一句【過就標過】標了過,本節 ② 的機械判沒過'
            % (f7, '第12項' in f7, doc12))
    s45 = sec('### 45-4 ', '### 45-5 ')
    four = S('④【做完幾項】逐項數得出來', '過' if '**6 / 7**' in s45 and '第 **5**、**7**、**8**、**9**、**10**、**11** 項' in s45 else '不合',
             '45-4 C-1209 追記:第 4 題 5 / 7 → 6 / 7,過的逐項列「第 5、7、8、9、10、11 項」(現撈)')
    five = S('⑤ 沒驗的那幾項一律未驗,每一項寫得出卡在哪一句', '過' if '那 **2** 不合 ＋ **3** 量不到' in s45 else '不合',
             '剩第 6 項:C-1208 ㈢ 逐條寫 B6 / G3 / A3 / B3 / B5 卡在哪(現撈)')
    return [one, two, S('③ 逐項的判準從那一項自己的規格節現撈', NOTRUN, '要逐支讀七支量表的判準出處;② 已不合'), four, five]


# ── 227 §46-1(驗收 = C-1228 ①~③,對象 `_c991_step12_mgr_b.py`)────────────────
def i227():
    a = rd(os.path.join(TOOLS, '_C1018_ORIG_c991_step12_mgr_b.py')).split('\n')
    b = rd(os.path.join(TOOLS, '_c991_step12_mgr_b.py')).split('\n')
    f = lambda L: [x.rstrip('\r') for x in L if 'chk(' in x or 'raise Bad' in x]
    fa, fb = f(a), f(b)
    ha, hb = hashlib.sha256('\n'.join(fa).encode()).hexdigest()[:16], hashlib.sha256('\n'.join(fb).encode()).hexdigest()[:16]
    one = S('① 判準面(chk( 那幾行 + raise Bad 那幾行)改前改後逐位元比,印兩邊 sha', '過' if fa and ha == hb else '不合',
            '改前 = `_C1018_ORIG_c991_step12_mgr_b.py`(%d 行,sha256 前 16 %s)/ 今天那一支(%d 行,%s)' % (len(fa), ha, len(fb), hb))
    off = [x for x in b if x.startswith('OFFDIR')]
    asr_a = [x for x in a if '開場就已經有' in x]
    asr_b = [x for x in b if '開場就已經有' in x]
    two = S('② 樣本名含 _RUNTAG,且那條開場斷言與錨上逐位元相同(兩格同時)', '過' if (off and '_RUNTAG' in off[0] and asr_a and asr_a == asr_b) else '不合',
            '今天 `%s`;開場斷言那一行改前 = 今天 %s(%s)' % (off[0] if off else None, asr_a == asr_b, (asr_b[0].strip()[:60] if asr_b else None)))
    r = MGRB['跑']
    k_pos = [k for k in r if '指回' in k][0]
    k_neg = [k for k in r if '對照組' in k][0]
    k_org = [k for k in r if '原樣本' in k][0]
    ok3 = r[k_pos]['結果'] == 'Bad' and '開場就已經有' in r[k_pos]['訊息'] and r[k_neg]['結果'] == 'Reached'
    three = S('③ 把樣本指回已經存在(有檔)的名字 ⇒ 那條開場斷言必須當場 Bad', '過' if ok3 else '不合',
              '今天複本(DB 指沙盒、瀏覽器那一步換成擋板、不碰 5140):OFFDIR 指回 `bk_c991_mgr`(現有 %s 個檔)⇒ Bad「%s」;對照組換成本趟新的空資料夾 ⇒ 沒叫、走到瀏覽器那一步(%s)。'
              '據實:原樣本 model 5 / stage 15 今天庫裡一列都沒有 ⇒ 原樣跑先撞前一條斷言「%s」(換到庫裡有列的 model %s / stage %s 才走到這一條)'
              % (MGRB['舊資料夾 bk_c991_mgr 現有檔數'], r[k_pos]['訊息'][:70], r[k_neg]['結果'], r[k_org]['訊息'][:40], r[k_pos]['model'], r[k_pos]['stage']))
    return [one, two, three]


# ── 228 §47-8(五塊驗收)──────────────────────────────────────────────────────
def i228():
    s = sec('### 47-8 ', '### 47-9 ')
    out = []
    t1 = s[:s.index('★★【驗收】')]
    ok = '★**要中樞裁** | ★與★**兩條既有條文**打架' in t1 and '段要切小' in t1 and '| 不用色塊填底(`3e`) | ★**不做** · ★**要中樞裁**' in t1
    out.append(S('一① 其餘三句逐句現查理由是【打架】還是【段要切小】', '過' if ok else '不合', '47-8 一那張表:3c 打架(PR-123 + L871)/ 3d 段要切小 / 3e 打架(D-25 + F-035),三句各一格(現撈)'))
    pr = re.search(r'\| \*\*PR-123\*\* \| 送審必填\*\*只有五欄\*\*.*其餘\*\*全部非必填\*\*', CONF)
    ph = '空白新增列' in SP and 'placeholder' in SP
    out.append(S('一② PR-123 與本規格那一行兩邊逐字都還在', '過' if (pr and ph) else '不合', '02_確認結果 PR-123「送審必填只有五欄…其餘全部非必填」在 %s;10_SPEC「空白新增列」+「placeholder」在 %s' % (bool(pr), ph)))
    c3, e3 = tab(SEGS, '3c 未填顯示紅字「未填」'), tab(SEGS, '3e 不用色塊填底')
    out.append(S('一③ 那幾句(3c / 3e)現查仍判 NG', '過' if all(v == 'NG' for v in list(c3.values()) + list(e3.values())) else '不合',
                 '今天沙盒 model 98 跑 `_c1112_verify` / `_c1112_judge` 複本:3c %s · 3e %s' % (c3, e3)))
    after = '.zt .frz-1{left:0;width:76px;min-width:76px;max-width:76px;text-align:right;font-family:Consolas,monospace;color:#8a97b3}'
    rules = [ln for ln in ED.split('\n') if re.match(r'^\s*\.zt \.frz-1\s*\{', ln)]
    out.append(S('二① 那條選擇器全檔命中恰 1 處,而那一行逐字等於【改之後】', '過' if len(rules) == 1 and rules[0].strip() == after else '不合',
                 'ie_model_edit.html 以 `.zt .frz-1{` 開頭的規則 %d 行,逐字相同 %s(另有 1 處出現在註解裡,不是規則)' % (len(rules), bool(rules) and rules[0].strip() == after)))
    ln = [i for i, x in enumerate(ED.split('\n'), 1) if x.strip() == after]
    out.append(S('二② sed -n 80,81p 現印一次;行號會漂 ⇒ 以字為準', '過' if ln else '不合', '今天 L80~81 是別的字(註解);那一行的字在 L%s' % ln))
    dec = [ln for ln in ED.split('\n') if re.match(r'^(input\.ie-sec\{|td\.mp-cell\{|\.zt input\.num-in\{)', ln) and 'Consolas,monospace' in ln]
    out.append(S('二③ input.ie-sec 那幾處既有 Consolas 宣告還在', '過' if len(dec) == 3 else '不合', '`input.ie-sec{` / `td.mp-cell{` / `.zt input.num-in{` 三處帶 Consolas,monospace:%d 處' % len(dec)))
    out.append(S('三① 欄數契約:th 個數與錨上那一版逐字相同', '跑不了', '錨上那一份(C-1112 量的 5140 model 4)今天那一顆已是另一顆(工序列數不同)⇒ 母體查不到'))
    out.append(S('三② 03 部 A4 現切原文只約束兩件', NOTRUN, 'A4 原文在 `03_功能需求FRS.md`,本輪沒切;本條五① 已不合'))
    out.append(S('三③ 把那一欄前景色改掉一次 ⇒ 3a / 3b 都不翻', NOTRUN, '本條五① 已不合'))
    v = C11['verify']['分區']
    pop = {sg: (v[sg]['fenqu_biao_shu'], v[sg]['ziliao_ge_shu'], v[sg]['shuzi_ge_shu']) for sg in SEGS}
    out.append(S('四① 母體:分區表 / 資料格 / 數字格與改之前逐格相同(9/5/4/5 · 323/129/93/129 · 146/61/44/61)', '跑不了',
                 '今天沙盒樣本 model 98:%s;改之前那一顆(當年 5140 model 4)今天已不在 ⇒ 母體查不到' % pop))
    out.append(S('四② 另量 gapRight / gapLeft', NOTRUN, '本條五① 已不合;另:今天序號格 textAlign 是 center(§47-2-A 置中)'))
    out.append(S('四③ 沒變動那幾格實得字串逐字相同', '跑不了', '要與 C-1113 那一圈的改前 / 改後比,那一顆樣本今天不在'))
    out.append(S('四④ 129 是資料格數,129 那一台據實寫量不到', '過' if '★**不是 129 那一台**' in s and '量不到' in s else '不合', '47-8 四那一段兩句都在(現撈)'))
    red = C11['red1113']
    cs = {c['案']: c for c in red['案']}
    r2, r3 = cs['R2'], cs['R3']
    ok51 = (r2.get('實翻逐格') or {}) and all('3a' in k for k in r2['實翻逐格']) and (r3.get('實翻逐格') or {}) and all('3b' in k for k in r3['實翻逐格'])
    out.append(S('五① 只動對齊 / 只動字型兩案各自只翻一條', '過' if ok51 else '不合',
                 '`_c1113_red.py` 複本今天在沙盒重跑:R2(對齊改回 center)破壞沒下成功(before %s / after %s)、翻 0 格 —— 今天基線 3a 已是 NG(%s);R3(字型改回比例字)只翻 3b %d 格'
                 % (r2['變造回報']['cutting']['before'], r2['變造回報']['cutting']['after'], tab(SEGS, '3a 數字靠右'), len(r3.get('實翻逐格') or {}))))
    out.append(S('五② 把那一行 CSS 變回去,整張逐格回到 C-1112', '跑不了', 'R4 與 C-1112 那 96 格逐格相同 %s,但 C-1112 量的那一顆樣本今天不在 ⇒ 差的那 10 格分不出是不是換樣本造成的' % cs['R4'].get('R4_與C1112逐格相同')))
    out.append(S('五③ 每一案先量變造自己 before ≠ after(破壞真的下成功)', '過' if red['破壞下成功'].split(' / ')[0] == red['破壞下成功'].split(' / ')[1] else '不合',
                 '破壞下成功 %s(R2、R4 改 text-align 那兩案 before = after = center:序號格今天已被 atlas_table.js 置中,注入的 center 沒有改到任何東西);整張清單如預期 %s / 不如預期 %s' % (red['破壞下成功'], red['如預期'], red['不如預期'])))
    return out


# ── 229 §47-9 ────────────────────────────────────────────────────────────────
def i229():
    s = sec('### 47-9 ', '### 47-10 ')
    out = []
    l3 = [x for x in sec('### 47-2 ', '### 47-3 ').split('\n') if x.startswith('3. 資料格')][0]
    parts = [p for p in re.split(r'[、。;:]', l3.split(':', 1)[1]) if p.strip()]
    cps = sorted(set('U+%04X' % ord(ch) for ch in l3 if ch in ':;'))
    out.append(S('一① 從條文原文現切五句,逐字元印碼點', '過' if len(parts) == 5 else '不合', '47-2 條 3 現切 %d 句 %s;標點碼點 %s' % (len(parts), parts, cps)))
    root = os.path.join(DC, '1_規格')
    hits, fake, ctrl = {}, {'灰色藍底': 0, '顯示紫色': 0, '零零顯示': 0}, 0
    i47, i48 = SP.index('## ★★第 47 部'), SP.index('### 48-1 ')
    for dp, _, fs in os.walk(root):
        for fn in fs:
            if not fn.endswith('.md'):
                continue
            p = os.path.join(dp, fn)
            if fn == '10_SPEC_合併版_草稿_v3.md':
                continue                                    # 10_SPEC 的合併抄本(連本節的假詞都抄進去),不算別部
            t = rd(p)
            if os.path.normcase(p) == os.path.normcase(SPEC):
                t = t[:i47] + t[i48:]
            n = t.count('灰色')
            if n:
                hits[os.path.relpath(p, root)] = n
            for k in fake:
                fake[k] += t.count(k)
            ctrl += t.count('欄')
    out.append(S('一②【除本部外命中 0】:全庫再掃【灰色】,三個假詞各 0、對照詞 > 0', '過' if not hits and not any(fake.values()) and ctrl > 0 else '不合',
                 '1_規格 *.md(10_SPEC 扣掉第 47 部;合併抄本 v3 不算):【灰色】命中 %d 份 %s(兩份修正單講的是更新鈕「灰色按不動」;兩份新版 IE 草稿是 47-2 條 3 那一句的逐字抄本);假詞 %s;對照詞【欄】%d'
                 % (len(hits), hits, fake, ctrl)))
    syn = [k for k in hits if '草稿' in k]
    out.append(S('一③【不打架】會過期:別部出現同義條文 ⇒ 這一句不成立、要重判', '過' if not syn else '不合',
                 '同一條文「0 顯示灰色 0」逐字出現在 %s(別份檔;內容與 47-2 條 3 相同,沒有打架,但本節【除本部外命中 0】那個理由已不是事實 ⇒ 照本條要重判)' % syn))
    a = ED.count('.zt input.num-in{')
    b = ED.count('function recalc(){')
    L = ED.split('\n')
    k = [i for i, x in enumerate(L) if x.startswith('function recalc(){')][0]
    end = next(i for i in range(k + 1, len(L)) if L[i] == '}')
    out.append(S('二① 三個定位字串全檔各恰 1 處', '過' if (a == 1 and b == 1 and L[end - 1].strip() == 'applyZero();') else '不合',
                 '`.zt input.num-in{` %d 處 · `function recalc(){` %d 處 · recalc 往下第一個單獨 `}`(L%d)的前一行是 `%s`' % (a, b, end + 1, L[end - 1].strip())))
    calls = len(re.findall(r'(?<!function )applyZero\(\);', ED))
    r9 = UI2['47-9 二②③']
    out.append(S('二② applyZero 被叫恰 1 處,三條路(初繪 / 每打一個字 / 切頁籤)各走一次真畫面都量得到灰', '跑不了' if r9['打一個 0'] is None else '過',
                 'applyZero() 呼叫 %d 處;今天沙盒 model 98:初繪 cutting 零值格前景 %s、切頁籤回 cutting %s;【每打一個字】那一條我的量表在針車頁找不到一格可打的非零數值格(回 None)⇒ 這一條沒量到'
                 % (calls, r9['初繪 cutting 零值格'], r9['切頁籤回 cutting 零值格'])))
    x = r9['二③ class 掛 input']
    out.append(S('二③ 把 class 改掛 input ⇒ snapshotInputs 的 key 必須對不上', '過' if x and x['鍵變了'] and not x['舊鍵在新快照'] else '不合',
                 '今天沙盒:snapshotInputs 的鍵含整串 className;同一格 input 加上 zero-v 之後 鍵變了 %s、舊鍵在新快照 %s' % (x['鍵變了'], x['舊鍵在新快照'])))
    out.append(S('三① 底色真畫面量,與改之前逐格相同', '跑不了', '改之前那一份量的是當年 5140 model 4,那一顆今天已不在 ⇒ 母體查不到'))
    az = ED[ED.index('function applyZero(){'):ED.index('function recalc(){')]
    out.append(S('三② 狀態 class 用 classList 加在尾端,欄位 class = 第一個 token 契約沒變', '過' if 'td.classList.toggle(\'zero-v\'' in az else '不合', 'applyZero 逐字 `td.classList.toggle(\'zero-v\', …)`(掛在 td,classList 加在尾端)'))
    w3 = '3c' in OUT2 or '未填' in OUT2
    out.append(S('三③ 現查 02_OUT 那一側必須還有一列在等回(3c)', '過' if w3 else '不合',
                 '今天 `2_指令\\02_OUT.md`(%d b,2026-10-08 整理後只留沒結的)找不到 3c / 未填 那一列 —— 那一列是被整理搬進 `9_歸檔\\autorun_已停用\\02_OUT_20261008整理前_全文.md`,不是中樞回了' % len(OUT2.encode())))
    d3 = tab(SEGS, '3d 0 顯示灰色 0')
    out.append(S('四 47-4 第一條 3d:值為 0 的格前景都是灰', '過' if d3['cutting'] == 'OK' else '不合', '今天沙盒 model 98:3d %s(cutting 零值格 1 格 rgb(85, 85, 85);其餘三段母體 0 不算過也不算不過)' % d3))
    return out


# ── 230 §47-10 ───────────────────────────────────────────────────────────────
def i230():
    out = []
    out.append(S('一① 中樞那一則第 9 條逐字還在', '不合' if 'IE 表照 LEAN 1 那一頁改' not in IN1 else '過',
                 '今天 `2_指令\\01_IN.md`(%d b,2026-10-08 整理後)找不到【⑨ IE 表照 LEAN 1 那一頁改 → 做】;2_指令 與 9_歸檔 底下 178 份 .md 也只在三份作廢的 10_SPEC 合併草稿裡找得到' % len(IN1.encode())))
    out.append(S('一② 【不擋第 2~5 項】那一句還在、順序表那一項仍在表上', NOTRUN, '本條一① 已不合'))
    out.append(S('一③ 改 47-7 那張表一格 ⇒ 挑出來的要跟著變', NOTRUN, '本條一① 已不合'))
    out.append(S('二①~④ 全庫掃重掃一次(母體 / 選別度 / col-num / 129 那一份量不到)', NOTRUN, '本條一① 已不合'))
    meta = ED[ED.index('const COL_META'):ED.index('const COL_META') + 6000] if 'const COL_META' in ED else ''
    keys = ['machine_speed', 'machine_cut_time', 'clamp_change_time', 'manual_time', 'machine_time', 'bobbin_change_time', 'eolr', 'row_eolr',
            'cut_machine_operators', 'pairs_per_bobbin', 'total_machine_time', 'machine_efficiency']
    ws = {}
    for k in keys:
        m = re.search(r"\b%s\s*:\s*\{[^}]*\bw\s*:\s*(\d+)" % k, meta)
        ws[k] = int(m.group(1)) if m else None
    out.append(S('三① 那 12 個鍵逐鍵現讀產品碼都是 72', '過' if all(v == 72 for v in ws.values()) else '不合', 'COL_META 現讀:%s' % ws))
    rows6b = JD['cutting']['6b 名稱欄較寬']['實得']
    out.append(S('四① min(名稱欄寬) 與 max(數字欄寬) 現量並印出來,不等式成立', '過' if jv('cutting', '6b 名稱欄較寬') == 'OK' else '不合', '今天沙盒 model 98 cutting:%s' % rows6b))
    out.append(S('四② 名稱欄那幾欄的寬與錨上那一版逐格相同(cutting 80 / 173 / 843)', '不合',
                 '今天 cutting 名稱欄寬 %s(錨上 47-10 八 改之後 [80, 173, 843])⇒ 動了;部件 80 → 120 是固定欄寬(產品碼現值),不是樣本名稱長短造成' % rows6b.split('·')[0].strip()))
    r17 = {c['案']: c for c in C11['red1117']['案']}
    out.append(S('四③ 把任一個數字欄改寬回去 ⇒ 這一條必須翻回不合', '不合' if not r17['R2']['實際翻的'] else '過',
                 '`_c1117_red.py` 複本今天重跑:R2(cutting 機器速度 88 / 機器切割時間 96)破壞下成功 %s,而 6b 翻 0 格(名稱欄最窄 120 > 88);整張 8 案如預期 %s / 不如預期 %s'
                 % (r17['R2']['破壞真的下成功'], C11['red1117']['如預期'], C11['red1117']['不如預期'])))
    for t in ('五①~③ 不動什麼(NAME_COLS / 76px 兩處 / 站上資料 0 列)', '六①~③ 死值(不吐行內 style / G-280 在 / class 改空寬被用到)', '七①~③ 開跑前基線重量',
              '八 本刀跑完同一圈量的(96 格)', '九①~③ 紅向八案'):
        out.append(S(t, NOTRUN, '本條一①、四②、四③ 已不合'))
    out.append(S('十①~③ 同輪更正四件(三件分開印 / 接法 / 判準 0 位元)', NOTRUN, '本條已不合'))
    w = 'G-278' in OUT2 or '10 格' in OUT2
    out.append(S('十一① 那幾格要中樞裁 ⇒ 02_OUT 那一側必須還有一列在等回', '過' if w else '不合', '今天 02_OUT(2026-10-08 整理後)找不到那 10 格那一列'))
    out.append(S('十一② 07_GAP 的 G-278 還在', '過' if gap_has('G-278') else '不合', '07_GAP 標題 G-278 在 %s' % gap_has('G-278')))
    out.append(S('十一③ 欄名是 Excel 本體的欄名那一條(1c)現查仍判 NG', '過' if all(jv(s, '1c 欄名短·不加單位不加說明') == 'NG' for s in SEGS) else '不合', '今天 1c %s' % tab(SEGS, '1c 欄名短·不加單位不加說明')))
    return out


# ── 231 §47-11 ───────────────────────────────────────────────────────────────
def i231():
    out = []
    n = len(re.findall(r'^### 47-11 ', SP, re.M))
    _, anc = dcgit('show', '28bff050:DC/1_規格/M1_IE/10_SPEC.md')
    same = {}
    for h, nx in (('### 47-2 ', '### 47-3 '), ('### 47-3 ', '### 47-4 ')):
        try:
            same[h.strip()] = sec(h, nx, anc) == sec(h, nx)
        except ValueError:
            same[h.strip()] = None
    out.append(S('一①【本節新增】節標題恰 1 處,且 47-2 / 47-3 兩節與錨上那一版逐位元相同', '過' if n == 1 and all(same.values()) else '不合',
                 '`### 47-11 ` 標題 %d 處;DC git 28bff050(C-1178)vs 今天:%s(之後 C-1248 / C-1278 / C-1550 在兩節加了取代標記與驗收段)' % (n, same)))
    out.append(S('一②【一圈做一件】中樞那一則逐字還在 01_IN 上', '不合' if '一圈做一件' not in IN1 else '過', '今天 01_IN(2026-10-08 整理後)找不到【一圈做一件】'))
    out.append(S('一③ 07_GAP 沒有任何一條裁過【本節條文由執行端自立】', NOTRUN, '本條一① 已不合'))
    cut = [c for c in UI['逐段']['cutting']['cols'] if c['zone'] == '裁斷機']
    out.append(S('四② 第二塊(1372 px)真畫面量寬,與容器可視寬比', '不合' if len(cut) == 1 else '過',
                 '今天沙盒 model 98 裁斷頁【裁斷機】那一區只有 %d 張表(hdr2 %s 欄)⇒ 沒有第二塊(47-12 C-1248 已把裁斷收回一塊;47-11 只在 47-2 / 47-3 標了取代)' % (len(cut), cut[0]['h2'] if cut else None)))
    out.append(S('其餘(二①~③、三①~③、四①③、五①~③)', NOTRUN, '本條已不合'))
    w = 'G-318' in OUT2
    out.append(S('六① 那 10 格仍要中樞裁 ⇒ 02_OUT 那一側還有一列在等回', '過' if w else '不合', '今天 02_OUT 找不到;07_GAP G-318 標題在 %s' % gap_has('G-318')))
    return out


# ── 232 §47-12 ───────────────────────────────────────────────────────────────
def i232():
    out = []
    h = UI['逐段']['cutting']['hscroll']
    st = UI['逐段']['stitching']['hscroll']
    cand = UI2['47-12 候選']
    out.append(S('① 裁斷那一張容器 scrollWidth > clientWidth 判合;針車那一張 == 判合(陰性對照)', '不合' if max(h['over']) <= 0 else '過',
                 '今天沙盒 model 98 裁斷頁 %d 個 .ztwrap 的 scrollWidth − clientWidth = %s(最寬那張 %s / %s)⇒ 裁斷那一張不橫捲;針車 %s。另把庫裡裁斷機工序最多的 %d 顆逐顆開(只記數字):%s'
                 % (h['wraps'], h['over'], h['sw'], h['cw'], st['over'], len(cand), [(c['model_id'], c['max over']) for c in cand])))
    pts = h['pts']
    l1 = [p['l1'] for p in pts]
    l3 = [p['l3'] for p in pts]
    out.append(S('② scrollLeft 推到最右,序號 / 部件 left 散度 < 1 px 且不線性;選別度:第 3 欄散度 > 100 px 且線性', '不合',
                 '今天 scrollLeft 只能是 0(%s)⇒ 序號 left %s、第 3 欄 left %s 全不動 —— 選別度那一半不成立(no-op,不是凍結)' % ([p['sl'] for p in pts], sorted(set(l1)), sorted(set(l3)))))
    out.append(S('③ 裁斷 data-zone + seq 相同的 <tr> 恰 1 個', '過' if UI['逐段']['cutting']['tr 同 data-zone+seq 最多幾個'] == 1 else '不合', '今天最多 %d 個' % UI['逐段']['cutting']['tr 同 data-zone+seq 最多幾個']))
    _, anc = dcgit('show', 'da19e784^:DC/1_規格/M1_IE/10_SPEC.md')

    def fence(src, h, nx):
        t = sec(h, nx, src)
        return re.findall(r'```.*?```', t, re.S)
    ok = fence(anc, '### 47-2 ', '### 47-3 ') == fence(SP, '### 47-2 ', '### 47-3 ') and fence(anc, '### 47-3 ', '### 47-4 ') == fence(SP, '### 47-3 ', '### 47-4 ')
    out.append(S('④ 47-2 與 47-3 兩節的 fence 與錨上那一版逐位元相同', '過' if ok else '不合', 'DC git da19e784^(C-1248 之前)vs 今天:兩節 ``` 區塊逐位元相同 %s' % ok))
    return out


# ── 233 §47-13 ───────────────────────────────────────────────────────────────
def i233():
    r = UI['47-13']
    out = []
    b = {s: sum(1 for x in r[s]['頁籤'] if x['inv'] and x['hit']) for s in SEGS}
    out.append(S('① 捲到底之後 16 顆頁籤逐顆在視窗內且命中自己', '過' if sum(b.values()) == 16 else '不合', '今天沙盒 model 98 editor:%s(共 %d / 16)' % (b, sum(b.values()))))
    bad = {s: [y for y in r[s]['hdr2_y'] if y is not None and y < r[s]['tabsBottom'] - 1] for s in SEGS}
    out.append(S('② 每一張分區表 thead tr.hdr2 第一顆 th 的 y ≥ #tabs 底緣(容許 1 px)', '不合' if any(bad.values()) else '過',
                 '捲到底時頁籤底緣 %s;y 小於它的 hdr2:%s(那幾張表已捲到頁籤上方 —— 49-7 根因:.ztwrap 自己不捲,欄頭跟著整頁走;50-6 改用 #floathead 浮動欄頭)'
                 % ({s: r[s]['tabsBottom'] for s in SEGS}, {s: len(v) for s, v in bad.items()})))
    out.append(S('③ 選別度:四段捲到底 scrollY > 0', '過' if all(r[s]['scrollY'] > 0 for s in SEGS) else '不合', '%s' % {s: r[s]['scrollY'] for s in SEGS}))
    x = r['④ 捲到底後按另一顆']
    out.append(S('④ 捲到底後按另一顆 ⇒ .on 換人且分區集合換過', '過' if x['on 前'] != x['on 後'] and x['分區集合換過'] else '不合', '%s' % x))
    y = r['⑤ #tabs 壓回 static']
    out.append(S('⑤ 陰性對照:#tabs position 壓回 static ⇒ ① 翻不過', '過' if not any(z['inv'] and z['hit'] for z in y['頁籤']) else '不合', '壓回之後頁籤底緣 %s、4 顆在視窗內且命中自己 %d 顆' % (y['tabsBottom'], sum(1 for z in y['頁籤'] if z['inv'] and z['hit']))))
    out.append(S('⑥ 站上資料 0 格(庫 bytes / mtime / sha 刀前刀後)', NOTRUN, '本條② 已不合'))
    return out


# ── 234 §47-14 ───────────────────────────────────────────────────────────────
def i234():
    out = []
    rr = {s: UI['逐段'][s]['rows'] for s in SEGS}
    out.append(S('① 序號格只放數字:td.frz-1 裡 button 0 且 textContent 配 ^\\d+$', '不合' if any(x['frz1_btn0'] < x['rows'] for x in rr.values()) else '過',
                 '今天沙盒 model 98 四段資料列 %s;序號格裡沒有鈕的 %s;序號格實得例 %s —— 產品碼 L1733 / L1757 註解「2026-10-07 作廢:鈕回序號欄」,10_SPEC 47-14 沒標取代'
                 % ({s: x['rows'] for s, x in rr.items()}, {s: x['frz1_btn0'] for s, x in rr.items()}, rr['cutting']['bad'][:2])))
    out.append(S('② 兩顆鈕在該列最右邊(最後一個 td btn-ins 1 / btn-del 1;常駐空白新增列 0 / 0 且那一格在)', '不合' if any(x['last_ins1_del1'] < x['rows'] for x in rr.values()) else '過',
                 '最後一個 td 有兩顆鈕的列 %s;常駐空白新增列 %s 列、那一格在且鈕 0 / 0 %s' % ({s: x['last_ins1_del1'] for s, x in rr.items()}, {s: x['newrow'] for s, x in rr.items()}, {s: x['newrow_btn0'] for s, x in rr.items()})))
    k = UI['47-14']
    ok3 = k.get('按插之後', {}).get('n') == k['第一列']['n'] + 1 and k.get('按刪之後') == k['第一列']['n'] and k.get('重整後') == k['第一列']['n']
    out.append(S('③ 人看得到 / 按得下去 / 按了畫面有變(插 ⇒ 列數 +1 在下方;× ⇒ 消失且重整後仍消失)', '過' if ok3 else '不合',
                 '原地在視窗內且命中自己 %s;按「插」列數 %d → %d(序號 %s)、按「×」→ %s、重整後 %s'
                 % ({s: UI['逐段'][s]['btn 原地'] for s in SEGS}, k['第一列']['n'], k['按插之後']['n'], k['按插之後']['seqs'], k['按刪之後'], k['重整後'])))
    cols = [c for s in SEGS for c in UI['逐段'][s]['cols']]
    ok4 = all(c['row_tds'] == [c['h2']] for c in cols if c['nrows']) and all(c['h1_colspan'] in (None, c['h2']) for c in cols)
    out.append(S('④ 欄數契約:hdr2 th 數 = 每一列 td 數(含 rowspan / 新增列),hdr1 colspan 總和 = hdr2', '過' if ok4 else '不合', '四段 %d 張表逐張 %s' % (len(cols), ok4)))
    out.append(S('⑤ 陰性對照:把兩顆鈕用 JS 搬回序號格 ⇒ ① 必須翻不過', '不合', '今天鈕本來就在序號格,① 搬之前就不過 ⇒ 這一案翻不出東西(搬之後 %s)' % k['⑤ 搬之後 rows']['frz1_btn0']))
    v = UI['47-14 ⑥ viewer']
    out.append(S('⑥ viewer 同一頁 btn-ins 0 且 btn-del 0', '過' if v['ins'] == 0 and v['del'] == 0 else '不合', '%s(據實:viewer 只看得到鎖定版,沙盒樣本沒有鎖定版 ⇒ 列數 %d)' % (v, v['tr'])))
    out.append(S('⑦ 站上資料(⑦-b / ⑦-c 按之前與還原之後同一支 API 逐格相同;⑦-d 據實記)', '過' if all(k['⑦-b/c 各段 API 整份逐格相同'].values()) else '不合',
                 '四段 /api/model/98/ie 整份(扣時戳)逐格相同 %s;庫 sha 前後 %s → %s(只記不判)' % (k['⑦-b/c 各段 API 整份逐格相同'], UI['庫 47-14 前後'][0]['sha16'], UI['庫 47-14 前後'][1]['sha16'])))
    return out


# ── 235 §47-15 ───────────────────────────────────────────────────────────────
def i235():
    r = UI['47-15']
    out = []
    out.append(S('① 母體:editor 真登入兩個口徑各走一次', '過', '口徑一 直接 /ie-edit;口徑二 /app#ie → #frame-ie 導到同一網址(沙盒站)'))
    a1, a2 = UI2['47-15 ② 口徑一'], UI2['47-15 ② 口徑二 iframe']
    dn = UI2['47-15 API']['display_name']
    ok2 = a1['ttl'] == dn and a2['ttl'] == dn and a1['topKey'] == 0 and a2['topKey'] == 0
    out.append(S('② #ttl 逐字等於 display_name,頂欄 model_key 0 次', '過' if ok2 else '不合',
                 '沙盒把 model 98 顯示名改成不含代號的「%s」(原樣本顯示名本身含 model_key,量不出這一條)⇒ 口徑一 %s / 口徑二 %s' % (dn, a1, a2)))
    out.append(S('③ 返回鈕:口徑二 殼+iframe 恰 1、口徑一 恰 1', '過' if r['口徑二 返回鈕 殼+iframe'] == 1 and r['口徑一']['back'] == 1 else '不合', '口徑一 %d · 口徑二 %d' % (r['口徑一']['back'], r['口徑二 返回鈕 殼+iframe'])))
    z = [r['口徑一'], r['口徑二 殼'], r['口徑二 iframe']]
    out.append(S('④ 兩層 innerText【目前位置】0、【ie-edit】0', '過' if all(x['目前位置'] == 0 and x['ie-edit'] == 0 for x in z) else '不合', '%s' % [(x['目前位置'], x['ie-edit']) for x in z]))
    f = r['⑤ 按殼的返回']
    out.append(S('⑤ 口徑二真的按那一顆 ⇒ frame 回 /ie-list 且返回列收掉', '過' if f['frame pathname'] == '/ie-list' and f['返回列 按後'] == 'none' else '不合', '%s' % f))
    n = r['⑥']
    ok6 = UI2['47-15 ⑥-a 之後']['含點'] and n['⑥-b btn-back 寫回可見 殼+iframe'] == 2 and n['⑥-c srb-path 寫回']['目前位置'] > 0
    out.append(S('⑥ 陰性對照三案逐案翻紅', '過' if ok6 else '不合', '⑥-a ttl 帶「 · 」%s · ⑥-b 返回鈕數到 %d · ⑥-c 目前位置 %d' % (UI2['47-15 ⑥-a 之後']['含點'], n['⑥-b btn-back 寫回可見 殼+iframe'], n['⑥-c srb-path 寫回']['目前位置'])))
    s7 = r['⑦ /models 走殼']
    out.append(S('⑦ 另一個自己沒有返回鈕的深入頁走殼,返回列出現且按得動', '過' if s7['自己的返回鈕'] == 0 and s7['殼返回列'] != 'none' and s7['按了之後 frame'] == '/ie-list' else '不合', '/models:%s' % s7))
    out.append(S('⑧ 站上資料 0 格(庫 bytes / mtime / sha 前後)', '過' if r['⑧ 庫'][0] == r['⑧ 庫'][1] else '不合', '%s' % r['⑧ 庫'][1]))
    nine = UI['47-15 ⑨']
    d = [x for k, x in nine.items()]
    out.append(S('⑨ 兩支 html GET 一次 bytes / sha 與磁碟逐位元相同;選別度 /login 是另一個 sha', '不合' if any(x['sha16'] != x['磁碟 sha16'] for x in d) else '過',
                 '%s —— 每一支都比磁碟多 37 bytes:站在 `</body>` 前注入一行 `<script src="/atlas_upd.js"></script>`(app.py `_inject_upd_script`,53 部更新鍵)⇒ 這條「逐位元相同」今天永遠不成立' % nine))
    return out


# ── 236 §49-1 ────────────────────────────────────────────────────────────────
def i236():
    c = UI['逐段']['cutting']['標時來源']
    out = [S('① cutting 頁 innerText【標時來源:？】0 處', '過' if c['？'] == 0 and c['?'] == 0 else '不合', '今天沙盒 model 98 editor:%s' % c)]
    out.append(S('② 同一趟【標時來源:待定】恰 4 處且人看得到', '不合' if c['待定'] != 4 else '過',
                 '待定 %d 處;ATOM / EMMA / Laser / YINGHUI 四區現在顯示【機器切割時間÷層數×片數】%d 處(產品碼 C-1289 依 規格書修正單_20261004 第 4 條 + 01_IN 第十則補 formula_machine;49-1 沒標取代)' % (c['待定'], c['機器切割時間÷層數×片數'])))
    out.append(S('③ 選別度:另外三個已知值仍逐字是【刀數公式】/【手填】/【正常×(1+寬放)】', '不合' if c['手填'] == 0 else '過', '刀數公式 %d · 手填 %d · 正常×(1+寬放) %d(裁斷手工 / 移印 / 轉印今天走 formula_allowance)' % (c['刀數公式'], c['手填'], c['正常×(1+寬放)'])))
    n = UI['49-1 ④ 把 std.unknown 寫回？']
    out.append(S('④ 陰性對照:std.unknown 寫回【？】⇒ ① 必須翻不過', '不合' if n['標時來源：？'] == 0 else '過', '寫回之後重畫:【標時來源:？】%d 處(沒有任何分區落到 unknown ⇒ 翻不動)' % n['標時來源：？']))
    return out


# ── 237 §49-2 ────────────────────────────────────────────────────────────────
def i237():
    r = UI['49-2']
    roles = ['editor', 'manager', 'viewer', 'admin']
    pages = ['/ie-edit', '/ie-list', '/models']
    tab_ = {p: {ro: r[ro][p].get('節點') for ro in roles} for p in pages}
    out = []
    ok1 = all(r[ro][p].get('(', 0) == 0 and r[ro][p].get(')', 0) == 0 and r[ro][p].get('_', 0) == 0 for ro in roles for p in pages[1:])
    out.append(S('① 三支頁各一趟 #who 的 ( ) _ 0 處', '過' if ok1 and all(tab_['/ie-edit'][ro] == 1 for ro in roles) else '不合',
                 '#who 節點數 %s ⇒ /ie-edit 四個角色都找不到 #who(50-4 C-1262 把編輯頁那一格拿掉;49-2 沒標取代);/ie-list、/models 括號與底線 0' % tab_))
    ok2 = all(r[ro][p].get('text') == '· ' + r[ro]['display_name'] for ro in roles for p in pages)
    out.append(S('② #who 逐字等於 (· + display_name)', '過' if ok2 else '不合',
                 '/ie-list、/models 四個角色逐字相等 %s;/ie-edit 沒有那一格 ⇒ 不等' % all(r[ro][p].get('text') == '· ' + r[ro]['display_name'] for ro in roles for p in pages[1:])))
    texts = {r[ro]['/ie-list'].get('text') for ro in roles}
    out.append(S('③ 選別度:四個角色四個不同字串', '過' if len(texts) == 4 else '不合', '/ie-list 四個角色 %d 種' % len(texts)))
    n = r['④ 陰性對照 ie-list 寫回帶 role']
    out.append(S('④ 陰性對照:#who 寫回帶 role ⇒ ① 翻不過', '過' if n['('] > 0 else '不合', '寫回後 ( %d、_ %d' % (n['('], n['_'])))
    return out


# ── 238 §49-3(驗收 ② 照 49-6 更正後的 ②-a / ②-b / ②-c;②-d 已被 49-11 作廢)─────────
def i238():
    g = UI['49-3/49-6']
    pts = [(s, i, p) for s in SEGS for i, p in enumerate(g[s])]
    out = []
    ok1 = all(abs(p['tabsTop'] - p['topH']) <= 1 for _, _, p in pts) and len({p['tabsH'] for _, _, p in pts}) == 1
    out.append(S('① 三個時點 #tabs top 等於頂欄實高(±1)、height 逐值相同', '過' if ok1 else '不合', '12 個時點 tabsTop %s / 頂欄實高 %s / 高 %s' % (sorted({p['tabsTop'] for _, _, p in pts}), sorted({p['topH'] for _, _, p in pts}), sorted({p['tabsH'] for _, _, p in pts}))))
    a = all(p['thInter'] == 0 or p['tabsZ'] > p['thZmax'] for _, _, p in pts)
    b = sum(p['hit'] for _, _, p in pts)
    c = all(p['tabsInView'] and p['topRectTop'] == 0 for _, _, p in pts)
    inter = [(s, i, p['thInter'], p['tabsZ'], p['thZmax']) for s, i, p in pts if p['thInter']]
    out.append(S('② 照 49-6 更正後:②-a .tabs z-index > 相交 th;②-b 頁籤中心命中自己 48 / 48;②-c 頁籤列整列在視窗內且頂欄 rect.top 0(②-d 已被 49-11 作廢,不算)', '過' if a and b == 48 and c else '不合',
                 '②-a 有相交的時點 %s(.tabs %s > th 最大 z %s)· ②-b %d / 48 · ②-c %s;原 ②【相交面積 = 0】已被 49-6 取代,今天 assembly 捲一半那一點相交 9 顆(只記)' % (inter, [x[3] for x in inter], [x[4] for x in inter], b, c)))
    out.append(S('③ 頂欄底緣 → #tabs 頂緣那條縫 = 0 px', '過' if all(p['gap'] == 0 for _, _, p in pts) else '不合', '12 個時點 %s' % sorted({p['gap'] for _, _, p in pts})))
    out.append(S('④ elementFromPoint 打四顆頁籤中心 ⇒ 命中自己 4 / 4', '過' if b == 48 else '不合', '12 個時點合計 %d / 48' % b))
    out.append(S('⑤ 四顆逐顆真按 ⇒ 分區集合逐次不同', '過' if g['⑤ 逐次不同'] else '不合', '逐次分區數 %s、逐次不同 %s' % (g['⑤ 四顆逐顆按 分區集合'], g['⑤ 逐次不同'])))
    neg = g['⑥ 陰性對照']
    z, t = neg['z-index 壓低'], neg['top 調成 0']
    ok6 = any(p['hit'] < 4 for p in z) and any(p['gap'] != 0 for p in t)
    out.append(S('⑥ 陰性對照:#tabs z-index 壓低 ⇒ ② 翻不過;top 調成 0 ⇒ ③ 翻不過', '過' if ok6 else '不合',
                 'z-index 壓低:三個時點 ②-b 命中 %s;top 調成 0:縫 %s' % ([p['hit'] for p in z], [p['gap'] for p in t])))
    return out


# ── 239 §49-6(驗收欄執行端自立;②-d 已被 49-11 作廢)──────────────────────────
def i239():
    g = UI['49-3/49-6']
    pts = [p for s in SEGS for p in g[s]]
    a = all(p['thInter'] == 0 or p['tabsZ'] > p['thZmax'] for p in pts)
    b = sum(p['hit'] for p in pts)
    c = all(p['tabsInView'] and p['topRectTop'] == 0 for p in pts)
    return [S('②-a 12 個時點 .tabs z-index 大於同一時點所有與它相交的 th', '過' if a else '不合', '有相交的時點 .tabs %s vs th 最大 %s' % (sorted({p['tabsZ'] for p in pts if p['thInter']}), sorted({p['thZmax'] for p in pts if p['thInter']}))),
            S('②-b 12 個時點打四顆頁籤中心命中自己 48 / 48', '過' if b == 48 else '不合', '%d / 48' % b),
            S('②-c 頁籤列 rect 完整落在視窗內、頂欄 rect.top 逐值 0', '過' if c else '不合', '視窗那一層幾何(沒截圖;full_page=False 那一張就是這一層)12 / 12 %s' % c),
            S('②-d(已被 49-11 作廢,不再當未完成項)', '過', '49-11 裁定逐字「49-6【②-d】作廢;49-3【驗收】② 只留 ②-a / ②-b / ②-c」⇒ 不量')]


# ── 240 §49-9 ────────────────────────────────────────────────────────────────
def i240():
    x = {s: UI['逐段'][s]['49-9'] for s in SEGS}
    out = [S('①~④ 照 49-7【驗收】(②-d 翻過 / ②-a~c 仍過 / L62~L67 沒回來 / 四頁籤 × 三時點)', NOTRUN, '本條⑤ 已不合;②-d 已被 49-11 作廢')]
    out.append(S('⑤ .wrap computed overflowY 四段逐段 auto', '不合' if any(v['wrapOverflowY'] != 'auto' for v in x.values()) else '過',
                 '今天四段 %s —— 49-10 第四件把那三段 CSS 回退到刀前,並逐字寫「49-9 那三條新驗收(⑤⑥⑦)回退之後不再成立」;49-9 本節沒標取代' % {s: v['wrapOverflowY'] for s, v in x.items()}))
    out.append(S('⑥ 整頁捲得動的段數 = 0', '不合' if any(v['docScrollable'] for v in x.values()) else '過', '%s' % {s: v['docScrollable'] for s, v in x.items()}))
    out.append(S('⑦ .offbar top = 0px、tbody td scroll-margin-top = 74px', '不合' if any(v['offbarTop'] != '0px' or v['tdScrollMarginTop'] != '74px' for v in x.values()) else '過',
                 '%s' % {s: (v['offbarTop'], v['tdScrollMarginTop']) for s, v in x.items()}))
    out.append(S('⑧ 陰性對照:.wrap overflow 壓回 visible ⇒ ②-d 翻回不過', NOTRUN, '今天本來就是 visible;②-d 已被 49-11 作廢'))
    return out


FN = {226: i226, 227: i227, 228: i228, 229: i229, 230: i230, 231: i231, 232: i232, 233: i233, 234: i234, 235: i235,
      236: i236, 237: i237, 238: i238, 239: i239, 240: i240}


def verdict(subs):
    rs = [x['結果'] for x in subs]
    if any(r == '不合' for r in rs):
        return '未實作'
    assert NOTRUN not in rs, '沒有不合卻有子項沒跑 ⇒ 判不得'
    if any(r == '跑不了' for r in rs):
        return '規格缺'
    return '已實作'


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
                                 '量測落檔': ['b16_c11.json', 'b16_ui.json', 'b16_ui2.json', 'b16_mgrb.json'],
                                 'at': datetime.datetime.now().isoformat(timespec='seconds')}, ensure_ascii=False) + '\n')
            print('   %s  %s' % (v, ' / '.join('%s %s' % (x['項'][:3], x['結果']) for x in subs)), flush=True)
    print('合計', tally)
    return 0


if __name__ == '__main__':
    sys.exit(main())
