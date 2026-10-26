# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 3 批 15 條(第 31~45 條):逐條照驗收方式欄真的跑(分段,一條一段)。

判法先寫死(第 1 批那一份,本批沿用、一字不改):DC\\5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md
清單:第03批_清單.json(tools/recheck_326_list.py --batch 3)。
結果:第03批_結果.jsonl(append;已跑完的段不重跑,除非產品碼 HEAD 變了)。

本批 15 條是 10_SPEC 5-9-8-3 ~ 5-10-1(C-953 / C-954 / C-955 / C-957 / C-973 / C-975 那幾圈 + 5-10-1 四層)。
要開瀏覽器的量測先經 tools/acc_032_recheck_b03_probe.py(label3 / mp / c2b / smoke / red975 / empty,heavy 類 4)
在沙盒量好落檔到 9_待刪\\032_recheck\\,本支只讀那幾份落檔 + 規格 + 產品碼 + DC 版本線,不開瀏覽器、不寫產品樹。

用法:python tools/acc_032_recheck_b03.py [--seg N ...] [--redo]
"""
import argparse
import datetime
import hashlib
import io
import json
import os
import py_compile
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
DC = r'D:\smartpn-datacenter\DC'
DCROOT = r'D:\smartpn-datacenter'
TOOLS = os.path.join(DC, '3_過程', '工具')
sys.path.insert(0, TOOLS)
OUT = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
LIST = os.path.join(OUT, '第03批_清單.json')
RES = os.path.join(OUT, '第03批_結果.jsonl')
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
BAK = os.path.join(DCROOT, '_待Jim刪除_20261024', '9_待刪')
SPEC = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
ARCH = os.path.join(DC, '3_過程', '封存', '落檔_202609')
HIST = os.path.join(DC, '9_歸檔', '歷史實得_C編號')
JIM_NOW = os.path.join(DC, '4_參考', '_ARCHIVE', '20260906', '01_IN_2026-09-04_說明文字判準改白名單.md')
P, F, X = '過', '不合', '跑不了'
ORDER = ['editor', 'manager', 'viewer', 'admin']

import _c975_reg as REG                  # noqa: E402  只讀:norm / heads / section_body(5-9-13-11 那一把尺)
import acc_032_recheck_b02 as B2         # noqa: E402  只借 rd / dc_show / open_table_rows


def head():
    r = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8')
    return r.stdout.strip()


rd = B2.rd
dc_show = B2.dc_show


def spec():
    return io.open(SPEC, encoding='utf-8', newline='').read()


def sec(code, text=None):
    return REG.section_body(text if text is not None else spec(), code) or ''


def rows_of(body, ncol=None):
    """區段裡的表格資料列(去表頭與分隔列;表頭 = 分隔列的上一列);同一區段多張表全收。"""
    res, lines = [], body.split('\n')
    for i, ln in enumerate(lines):
        if not ln.startswith('|'):
            continue
        cells = [c.strip() for c in ln.strip().strip('|').split('|')]
        if set(''.join(cells)) <= set('-: '):
            continue
        nxt = lines[i + 1] if i + 1 < len(lines) else ''
        if nxt.startswith('|') and set(''.join(c.strip() for c in nxt.strip().strip('|').split('|'))) <= set('-: '):
            continue                                        # 這一列是表頭
        if ncol is None or len(cells) == ncol:
            res.append(cells)
    return res


def jbox(name):
    p = os.path.join(BOX, name)
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def jarch(name):
    return json.load(io.open(os.path.join(ARCH, name), encoding='utf-8'))


def jhist(name, rel):
    """9_歸檔\\歷史實得_C編號 那一份;另比它與 DC 版本線 HEAD 上 3_過程 那一份是否逐位元相同。"""
    p = os.path.join(HIST, name)
    b = open(p, 'rb').read() if os.path.exists(p) else None
    g = subprocess.run(['git', 'show', 'HEAD:' + rel], cwd=DCROOT, capture_output=True)
    same = (b is not None and g.returncode == 0 and g.stdout == b)
    d = json.loads((b or g.stdout).decode('utf-8')) if (b or g.returncode == 0) else None
    return d, same


def git_prod(rev, path):
    r = subprocess.run(['git', 'show', '%s:%s' % (rev, path)], cwd=ROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None


def git_dc(rev, rel):
    r = subprocess.run(['git', 'show', '%s:%s' % (rev, rel)], cwd=DCROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None


def bak(name):
    p = os.path.join(BAK, name)
    return rd(p) if os.path.exists(p) else None


OLD_MP = '<label>MP（舊層 · 已被 IE 秒衍生取代）→</label>'
SIX_NAMES = ['Stockfitting', 'Stitching', 'Model 唯一鍵', 'Assembly', 'Category', 'Material']


# ───────────────────────── 31 · §5-9-8-3 ─────────────────────────
def seg01():
    s = spec()
    s953 = sec('5-9-5-3', s)
    row = [ln for ln in s953.split('\n') if ln.startswith('| `MP(舊層 · 已被 IE 秒衍生取代)→` | B 堆 |')]
    subs = [('① 5-9-5-3 原文一個字不刪 ⇒ 那一列現 grep 得到', P if len(row) == 1 and '照舊命中' in row[0] else F,
             '10_SPEC 5-9-5-3 以「| `MP(舊層 · 已被 IE 秒衍生取代)→` | B 堆 |」開頭的列 %d 列;含「照舊命中」%s' % (len(row), bool(row) and '照舊命中' in row[0]))]
    s983 = sec('5-9-8-3', s)
    t = rows_of(s983, 2)
    who = [r for r in t if '分句' in r[0] and '放行' in r[0]]
    lab = [ln for ln in sec('5-9-5-1', s).split('\n') if ln.startswith('| **2 欄位名(欄頭)** |') and '<label>' in ln]
    three = bool(lab) and all(k in lab[0] for k in ('①`for=`', '②或它自己就包著控制項', '③或它的直接父層裡有控制項'))
    b2 = jarch('C953_白名單掃描_實得_before2.json')
    mpb = [x for x in b2['盲區字面'] if x['字面'] == 'MP（舊層 · 已被 IE 秒衍生取代）→']
    subs.append(('② 四列【量什麼 / 實得】齊,【是哪一條分句放行的】指名分句 ③;回頭現查 5-9-5-1 那一列真的寫了三條分句',
                 P if len(t) == 4 and all(r[1] for r in t) and who and '分句 ③' in who[0][1] and three else F,
                 '5-9-8-3 表 %d 列、實得欄空的 %d 列;放行那一列:%s;5-9-5-1 label 那一列三條分句(①for= ②自己包著 ③直接父層)都在:%s;'
                 'C-953 開場帶分句的落檔 before2 那一句落在 %s'
                 % (len(t), sum(1 for r in t if not r[1]), who[0][1][:60] if who else '(沒有)', three,
                    [(x['被判成哪一類'], x['出現在']) for x in mpb])))
    origs = {'C948_ORIG(20260918_C1074)': bak('20260918_C1074__DC_3_過程_C948_ORIG_models.html'),
             'C948_ORIG(20260919)': bak('20260919_3_過程_C948_ORIG_models.html'),
             'C953_RED_ORIG': bak('20260918_C1074__DC_3_過程_工具__C953_RED_ORIG_models.html')}
    cnt = {k: (None if v is None else v.count(OLD_MP)) for k, v in origs.items()}
    # 第 1 次用 .* 不跨行 ⇒ mpCell( 在下一行(原檔 L130)就判成 False;改成跨行、限 200 字內
    ctx = {k: (None if v is None else bool(re.search(r'<div class="mps">' + re.escape(OLD_MP) + r'.{0,200}?mpCell\(', v, re.S))) for k, v in origs.items()}
    now = rd(os.path.join(ROOT, 'models.html')).count(OLD_MP)
    have = [k for k, v in cnt.items() if v]
    subs.append(('③ 憑據 models.html 那一行拿字面 grep 改前的原檔(C948_ORIG / C953_ORIG)',
                 P if have and all(ctx[k] for k in have) else F,
                 '原檔逐字「%s」命中 %s;同一行是 <div class="mps"> 而且後面有 mpCell( %s;現檔(HEAD)命中 %d(已被 5-9-8-4 改掉,不算憑據寫錯)'
                 % (OLD_MP, cnt, ctx, now)))
    c3 = [x['字面'] for x in b2['盲區字面'] if '分句3父層' in (x.get('被判成哪一類') or '')]
    names = [x for x in c3 if x != 'MP（舊層 · 已被 IE 秒衍生取代）→']
    lb = jbox('b03_label3.json')
    flip = {}
    for role, v in (lb or {}).get('角色', {}).items():
        for u, pgd in v['pages'].items():
            for txt, x in pgd['分句③放行(原樣)'].items():
                if txt in SIX_NAMES:
                    flip.setdefault(txt, set()).add((role, u, x['原樣命中'], x['砍掉分句③命中']))
    ok_flip = (lb is not None and all(n in flip for n in SIX_NAMES)
               and all(any(not a and b for (_, _, a, b) in flip[n]) for n in SIX_NAMES)
               and all(all(b for (_, _, a, b) in flip[n]) for n in SIX_NAMES))
    subs.append(('④ 分句 ③ 放行 7 種 = 真欄位名 6 + 說明句 1(現數);對照組:真的砍一次分句 ③ ⇒ 那 6 個欄位名必須翻成命中(不合)',
                 P if len(c3) == 7 and sorted(names) == sorted(SIX_NAMES) and ok_flip else F,
                 'C-953 開場落檔 before2 分句 ③ 放行 %d 種:%s;沙盒(HEAD 樹複本 + 5140 複本)四角色 /ds03、/models 原樣 vs 砍掉分句 ③ 那一行(掃描器 JS 其餘一字不改):'
                 '%s' % (len(c3), c3, {n: sorted('%s%s 原樣命中=%s→砍掉=%s' % (r, u, a, b) for (r, u, a, b) in flip.get(n, set()))[:2] for n in SIX_NAMES})))
    jim = rd(JIM_NOW)
    jk = {k: jim.count(k) for k in ('label', '控制項', '綁')}
    c911 = (bool(lab) and lab[0].rstrip().endswith('★★**C-911 新增** |'), 'C-911' in s953.split('\n')[0])
    subs.append(('⑤ 兩節都是 C-911、都是中樞的呈現決定 ⇒ 逐節指得到;任何一節其實是 Jim 說的 ⇒ 中樞不得自裁',
                 P if all(c911) and not any(jk.values()) else F,
                 '5-9-5-1 label 那一列【誰補的】= C-911:%s;5-9-5-3 標題帶 C-911:%s;Jim 09-04 判準原文(歸檔那一份)「label / 控制項 / 綁」命中 %s ⇒ 不是 Jim 的話'
                 % (c911[0], c911[1], jk)))
    return subs, '④ 的對照組在沙盒量:label3 落檔 9_待刪\\032_recheck\\b03_label3.json(掃描器 _c953_whitelist.py 原樣,只把站與帳號指沙盒)'


# ───────────────────────── 32 · §5-9-8-4 ─────────────────────────
def seg02():
    CUT = 'e1ead51'
    before = git_prod(CUT + '^', 'models.html')
    after = git_prod(CUT, 'models.html')
    red_orig = bak('20260918_C1074__DC_3_過程_工具__C953_RED_ORIG_models.html')
    now = io.open(os.path.join(ROOT, 'models.html'), encoding='utf-8', newline='').read()
    nb = before.count(OLD_MP) if before else None
    nr = red_orig.count(OLD_MP) if red_orig else None
    subs = [('① ㈠ C953_ORIG 原檔裡那一段 grep 得到(改前真的有)', P if (nr or 0) >= 1 or (nb or 0) >= 1 else F,
             '3_過程\\C953_ORIG 不在原處;_待Jim刪除_20261024\\9_待刪\\…C953_RED_ORIG_models.html 命中 %s;產品 git %s^:models.html(那一刀的上一版)命中 %s' % (nr, CUT, nb))]
    subs.append(('① ㈡ 產品樹現檔 grep 命中 0', P if now.count(OLD_MP) == 0 and '已被 IE 秒衍生取代' not in now else F,
                 'models.html(HEAD)逐字命中 %d、「已被 IE 秒衍生取代」%d' % (now.count(OLD_MP), now.count('已被 IE 秒衍生取代'))))
    keep = {'<label>MP</label>': now.count('<label>MP</label>'), 'mpCell(': now.count('mpCell('),
            'saveMp(': now.count('saveMp('), '存 MP</button>': now.count('存 MP</button>')}
    i = now.find('<label>MP</label>')
    blk = now[max(0, i - 600):i]
    cm3 = [ln.strip() for ln in blk.split('\n') if ln.strip().startswith('//') and ('舊層' in ln or '已被' in ln or 'PENDING_RELEASE' in ln)]
    subs.append(('① ㈢ 該留著的仍在(MP、mpCell()、saveMp()、存 MP 鈕、同一段 3 行 // 註解)', P if all(keep.values()) and len(cm3) == 3 else F,
                 '%s;<label>MP</label> 前面同一段 // 註解(舊層 / 已被 / PENDING_RELEASE)%d 行' % (keep, len(cm3))))
    subs.append(('② 下刀前先量命中幾段,恰好 1 段才下', P if nb == 1 else F, '改前(%s^)命中 %s 段' % (CUT, nb)))
    s984 = sec('5-9-8-4')
    why = REG.norm('`→` 一併拿掉:★它是【整句命中字元】之一,★★而它★不是欄位名')
    subs.append(('③ → 一併拿掉的理由要寫著(它是整句命中字元之一,而它不是欄位名)', P if why in REG.norm(s984) else F,
                 '5-9-8-4 程式碼區塊「→ 一併拿掉:它是【整句命中字元】之一,而它不是欄位名」正規化後在節內:%s' % (why in REG.norm(s984))))
    m = jbox('b03_mp.json')
    subs.append(('④ 對照組:那顆【存 MP】鈕按下去仍存得住', (P if m['存得住'] else F) if m else X,
                 '沙盒 /models manager:model %s 填 %s 按存 MP ⇒ 庫裡 cutting_mp %s → %s(b03_mp.json)'
                 % (m.get('model_id'), m.get('填'), m.get('按之前 cutting_mp'), m.get('按之後 cutting_mp')) if m else '沒有 b03_mp.json'))

    def eol(t):
        c = t.count('\r\n')
        return c, t.count('\n') - c
    raw_b = subprocess.run(['git', 'show', '%s^:models.html' % CUT], cwd=ROOT, capture_output=True).stdout
    raw_a = subprocess.run(['git', 'show', '%s:models.html' % CUT], cwd=ROOT, capture_output=True).stdout
    eb, ea = eol(raw_b.decode('utf-8', 'replace')), eol(raw_a.decode('utf-8', 'replace'))
    subs.append(('⑤ models.html 改前改後行尾兩個數(CRLF, 裸LF)相同', P if eb == ea else F,
                 '版本線 blob:改前 %s^ %s / 改後 %s %s' % (CUT, eb, CUT, ea)))
    return subs, ''


# ───────────────────────── 33 · §5-9-8-6 ─────────────────────────
def seg03():
    s = spec()
    s986 = sec('5-9-8-6', s)
    t = rows_of(s986, 4)
    kinds = {r[0]: int(r[1]) for r in t if r[1].isdigit()}
    s982 = sec('5-9-8-2', s)
    n11 = '不同命中字面 ★★11 種' in s982
    subs = [('① 甲 5 + 乙 5 + 丙 1 = 11 種,與 5-9-8-2 不同命中字面 11 種對得起來',
             P if sum(kinds.values()) == 11 and n11 else F, '5-9-8-6 表各堆種數 %s 合計 %d;5-9-8-2 寫 11 種:%s' % (kinds, sum(kinds.values()), n11))]
    b2 = jarch('C953_白名單掃描_實得_before2.json')
    lits = [x['字面'] for x in b2['命中字面']]
    want = []
    for r in t:
        want += re.findall(r'`([^`]+)`', r[2])

    # 第 1 次逐位元比 ⇒ 4 種找不到;實查是兩件寫法差,不是字不同:
    #   ① 落檔記的是畫面上那一段 JSON 原文,中文是 \uXXXX 跳脫(jsonify 預設),表上寫的是解開後的中文
    #   ② 表上用半形「:」「()」,落檔是全形「：」「（）」
    # ⇒ 改成兩邊都解 \u 跳脫、全半形括號冒號同化、去空白再比(同第 2 批 nz 那一把);逐位元比的結果照樣印出來
    def un(x):
        return re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), x)

    def nz(x):
        return re.sub(r'\s+', '', un(x).replace('（', '(').replace('）', ')').replace('：', ':'))
    nl = [nz(x) for x in lits]
    miss, raw_miss = [], []
    for w in want:
        if w.endswith('…'):
            pre = w[:-1].rstrip(':：')
            ok = any(x.startswith(nz(pre)) for x in nl)
            raw = any(nm.startswith(pre) for nm in lits)
        else:
            ok = nz(w) in nl
            raw = w in lits
        if not ok:
            miss.append(w)
        if not raw:
            raw_miss.append(w)
    subs.append(('② 逐種字面要在那一趟落檔的命中字面清單裡找得到', P if len(want) == 11 and not miss else F,
                 '表上字面 %d 種;C-953 開場落檔(before2)命中字面 %d 種;解 \\u 跳脫 + 全半形括號冒號同化後找不到 %s;'
                 '逐位元比找不到 %d 種 %s(表上寫法與畫面原文不同:JSON 中文落檔是 \\u 跳脫、冒號括號表上半形落檔全形);「…」那一種比開頭'
                 % (len(want), len(lits), miss or '0', len(raw_miss), raw_miss)))
    hs = REG.heads(s)
    has_tab, hit = B2.open_table_rows()
    yi = [r for r in t if r[0].startswith('**乙')]
    bing = [r for r in t if r[0].startswith('**丙')]
    jia = [r for r in t if r[0].startswith('**甲')]
    c_yi = bool(yi) and '5-10-1' in yi[0][3] and '5-10-1' in hs
    c_bing = bool(bing) and '16-4-a' in bing[0][3] and '3-3-b' in bing[0][3] and '16-4-a' in hs and '3-3-b' in hs
    # 第 1 次只看現行 02_OUT 與 10-08 整理前全文、而且拿 fail-loud / 說明文字 當鑰匙 ⇒ 判甲指不到;
    # 實查:開放問題狀態表歷次【搬,不刪】進 3_過程\回覆歷史.md,甲那一列(JSON 原文要不要改成一句話)在那裡
    jia_rows = ['%s L%d %s' % (f, i, ln[:90]) for f, i, ln in B2.open_rows_all() if 'JSON 原文' in ln and '一句話' in ln]
    c_jia = bool(jia) and '02_OUT' in jia[0][3] and bool(jia_rows)
    subs.append(('③ 每一堆的【現在為什麼在畫面上】指得到另一節規格:乙 → 5-10-1、丙 → 16-4-a / 3-3-b、甲 → 02_OUT 開放問題表上那一列',
                 P if c_yi and c_bing and c_jia else F,
                 '乙指 5-10-1 且節次在:%s;丙指 16-4-a / 3-3-b 且節次在:%s;甲寫「02_OUT 已問【要不要改成一句話】」,'
                 '02_OUT 開放問題狀態表(現行 02_OUT 有表 %s;歷次搬進 3_過程\\回覆歷史.md 的表也收)上「JSON 原文 … 一句話」那一列 %s'
                 % (c_yi, c_bing, has_tab, jia_rows or '0 列')))
    n986 = REG.norm(s986)
    orig = REG.norm('★★這一題★★只有 Jim 裁得了(★02_OUT 已寫):★★白名單要不要加★★第 7 類') in n986 and \
        REG.norm('【★狀態 / 錯誤 / fail-loud 訊息】—— ★★加了才有【命中 = 0】那條路') in n986
    s13 = sec('5-9-13-14', s)
    c994 = bool(s13) and 'C-994' in s13.split('\n')[0] and ('裁:加' in REG.norm(s13) or '裁：加' in REG.norm(s13))
    subs.append(('④ ㈠ 原文仍在 ㈡ C-994 的全文在 5-9-13-14 找得到', P if orig and c994 else F,
                 '5-9-8-6 那一句原文(正規化後)在:%s;5-9-13-14 標題帶 C-994、節內有 Jim「裁:加」:%s(節長 %d 字)' % (orig, c994, len(s13))))
    mp_hit = any('MP（舊層' in x or 'MP(舊層' in x for x in lits)
    mp_tab = any('MP' in w and '舊層' in w for w in want)
    mp_blind = [x['被判成哪一類'] for x in b2['盲區字面'] if x['字面'].startswith('MP（舊層')]
    subs.append(('⑤ 對照組:把第 7 類套上去重判 ⇒ 那一句 MP 說明句仍不在這 11 種裡', P if not mp_hit and not mp_tab else F,
                 'MP 說明句在 before2 命中字面:%s、在表上 11 種:%s;它在 before2 落在盲區 %s(第 7 類只排除命中,不會把盲區的字搬進這 11 種)'
                 % (mp_hit, mp_tab, mp_blind)))
    return subs, ('② 表上 4 種的寫法與畫面原文逐位元不同(JSON 中文落檔是 \\u 跳脫;冒號括號表上半形、落檔全形),同化後 11 之 11;'
                  '③ 甲那一列不在現行 02_OUT,在 3_過程\\回覆歷史.md(開放問題狀態表歷次搬,不刪)')


# ───────────────────────── 34 · §5-9-9-6 ─────────────────────────
def seg04():
    d, same = jhist('C954_按下去那一路_實得.json', 'DC/3_過程/C954_按下去那一路_實得.json')
    rows = [r for v in d['角色'].values() for r in v['rows']]
    k_drift = '母體漂移(那一顆不見了/文字變了)'
    no_drift = sum(1 for r in rows if k_drift not in r)
    hits = [h for r in rows for h in (r.get('按出來的新命中') or [])] + [h for r in rows for h in (r.get('按出來的新盲區') or [])]
    no_land = sum(1 for h in hits if '按完人在哪一頁' not in h)
    seg_n = d['合計'].get('按出來的新命中合計')
    kinds = len(d.get('★按出來的命中字面') or [])
    subs = [('① 落檔逐頁次帶【母體漂移】與【按完人在哪一頁】兩欄,且同時印【段數】與【不同字面的種數】',
             P if rows and no_drift == 0 and hits and no_land == 0 and seg_n is not None and kinds else F,
             'C-954 全量落檔(9_歸檔\\歷史實得_C編號 那一份,與 DC 版本線 HEAD 3_過程 那一份逐位元相同:%s):頁次 %d、缺母體漂移欄 %d;'
             '按出來的字(命中 + 盲區)%d 段、缺【按完人在哪一頁】%d(這一欄掛在每一段字上,不是頁次那一層);段數 %s、命中字面 %d 種'
             % (same, len(rows), no_drift, len(hits), no_land, seg_n, kinds))]
    a, b = jbox('b03_smoke_viewer_1.json'), jbox('b03_smoke_viewer_2.json')
    if not a or not b:
        subs.append(('② 同一支連跑兩趟種數相同', X, '沒有 b03_smoke_viewer_1 / _2.json'))
    else:
        ka = sorted(x['字面'] for x in a['★按出來的命中字面'])
        kb = sorted(x['字面'] for x in b['★按出來的命中字面'])
        ba = sorted(x['字面'] for x in a['★按出來的盲區字面'])
        bb = sorted(x['字面'] for x in b['★按出來的盲區字面'])
        subs.append(('② 不可重現那一條已治:同一支連跑兩趟種數相同', P if (len(ka), len(ba)) == (len(kb), len(bb)) and ka == kb else F,
                     '沙盒 _c954_click.py 原樣連跑兩趟(/ie-list × viewer,同一站同一庫):命中字面 %d / %d 種(字面逐個相同 %s)、盲區字面 %d / %d 種;'
                     '段數 命中 %s / %s、盲區 %s / %s;母體漂移 %s / %s'
                     % (len(ka), len(kb), ka == kb, len(ba), len(bb), a['合計']['按出來的新命中合計'], b['合計']['按出來的新命中合計'],
                        a['合計']['按出來的新盲區合計'], b['合計']['按出來的新盲區合計'], a['合計']['母體漂移合計'], b['合計']['母體漂移合計'])))
    return subs, '② 只跑 5-9-9-6 ① 實得那一格(/ie-list × viewer)兩趟,不是 23 頁 × 4 角色全量兩趟(全量一趟 2,184.8 秒)'


# ───────────────────────── 35 · §5-9-9-9-d ─────────────────────────
def seg05():
    return [('驗收方式欄是【驗收缺(執行端補 · 執行端自立 · 待中樞追認)— 要 Jim 裁】,沒有可跑的判準', X,
             '驗收欄逐字:本條沒有寫這 8 條在畫面上該是什麼樣子(留著 / 拿掉 / 改字),推不出單一判準')], \
        '判法表第 4 列:驗收方式欄是「驗收缺…要 Jim 裁」⇒ 規格缺'


# ───────────────────────── 36 · §5-9-10 / 37 · §5-9-10-2 ─────────────────────────
def c2b_func():
    t = rd(os.path.join(ROOT, 'flask_backend', 'database.py'))
    lines = t.split('\n')
    k = next(i for i, ln in enumerate(lines) if "pending.append('Block2 大底課三欄" in ln)
    st = max(i for i in range(k + 1) if lines[i].startswith('def '))
    en = next((i for i in range(k + 1, len(lines)) if lines[i].startswith('def ')), len(lines))
    return t, lines[st].split('(')[0][4:], '\n'.join(lines[st:en]), st + 1


def c2b_common():
    t, fname, body, ln = c2b_func()
    named = 'def get_ie_sum_c2b' in t
    hist = subprocess.run(['git', 'log', '--oneline', '-S', 'def get_ie_sum_c2b', '--', 'flask_backend/database.py'],
                          cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
    n1, n2 = t.count('依中樞裁定'), body.count('JIM_QUESTIONS')
    sub = ('① 產品樹 database.py 全檔「依中樞裁定」= 0、該函式內「JIM_QUESTIONS」= 0', P if n1 == 0 and n2 == 0 else F,
           'database.py(HEAD)全檔「依中樞裁定」%d;待定義清單那一段所在函式 %s(L%d 起)內「JIM_QUESTIONS」%d。'
           '另記:5-9-10-2 寫的函式名 get_ie_sum_c2b 在現檔 %s、產品版本線 git log -S 命中 %s ⇒ 從來沒有這個函式名,本子項以【待定義清單那一段】所在函式量'
           % (n1, fname, ln, n2, '有' if named else '沒有', hist or '0 顆'))
    d = jbox('b03_c2b.json')
    return sub, d


def seg06():
    sub1, d = c2b_common()
    subs = [sub1]
    if not d:
        return subs + [('② 重起站後真瀏覽器按 SUM_C2B,逐條抓 <li> ⇒ 條數 = 7', X, '沒有 b03_c2b.json')], ''
    cnt = {r: v.get('條數') for r, v in d['角色'].items()}
    bad = {r: v.get('病字串整頁命中') for r, v in d['角色'].items()}
    fresh = d['起站時刻'] > d['database.py mtime']
    subs.append(('② 重起站後真瀏覽器按 SUM_C2B,逐條抓 <li> ⇒ 條數仍 = 7',
                 P if fresh and all(v == 7 for v in cnt.values()) and len(cnt) == 4 else F,
                 '沙盒站(樹複本,pid %s)起站時刻晚於樹複本 database.py mtime:%s;%s 四角色 SUM_C2B 候選 %s、待定義清單條數 %s;整頁病字串 %s'
                 % (d['站 pid'], fresh, d['頁'], {r: v.get('SUM_C2B 候選顆數') for r, v in d['角色'].items()}, cnt, bad)))
    keep = {r: len(v.get('對照組 5 條逐字在') or []) for r, v in d['角色'].items()}
    subs.append(('③ 另外那 5 條【待定義】逐字仍在(對照組)', P if all(v == 5 for v in keep.values()) else F,
                 '四角色對照組 5 條逐字在的條數 %s(5 條取自 C-955 量表 _c955_uat.py 的 KEEP,不手打);改後 2 條逐字在 %s'
                 % (keep, {r: len(v.get('改後 2 條逐字在') or []) for r, v in d['角色'].items()})))
    return subs, '頁換成 /ie/%s/detail:5140 複本 ob_header 沒有 id 1' % (d['頁'].split('/')[2])


def seg07():
    sub1, d = c2b_common()
    subs = [sub1]
    if not d:
        return subs + [('② 待定義清單條數仍 = 7', X, '沒有 b03_c2b.json')], ''
    cnt = {r: v.get('條數') for r, v in d['角色'].items()}
    subs.append(('② 改後【待定義清單】條數仍 = 7', P if all(v == 7 for v in cnt.values()) and len(cnt) == 4 else F,
                 '沙盒 %s 四角色按 SUM_C2B 後條數 %s(b03_c2b.json)' % (d['頁'], cnt)))
    return subs, ''


# ───────────────────────── 38 · §5-9-12-5 ─────────────────────────
def seg08():
    p = os.path.join(TOOLS, '_c954_click.py')
    ct = io.open(p, encoding='utf-8').read()
    m = re.search(r'\ndef judge_text\(.*?(?=\ndef |\nclass )', ct, re.S)
    h = hashlib.sha256(m.group(0).encode('utf-8')).hexdigest() if m else None
    want = '21639359df9a0df4a5d55e81720f10bd606b3c43c3a01ed48118187478a47298'
    subs = [('① judge_text 的 sha256 改前 = 改後(判準一個字沒動)', P if h == want else F,
             '現檔 _c954_click.py judge_text(同 C-957 _c957_spec3.py 那一把切法)sha256 = %s;本節寫 %s' % (h, want))]
    e = jbox('b03_smoke_editor_1.json')
    if not e:
        return subs + [('② 對照組 ③ alert 撈得到', X, '沒有 b03_smoke_editor_1.json')], ''
    r = [x for v in e['角色'].values() for x in v['rows']][0]
    cg = r.get('對照組') or {}
    vals = [cg.get(k) for k in cg if k.startswith(('①', '②', '③'))]
    subs.append(('② 對話框那一條腿真的活著:對照組 ③(alert)撈得到,不是 0', P if len(vals) == 3 and vals[2] == 1 and cg.get('合') else F,
                 '沙盒 smoke /ie-list × editor(_c954_click.py 原樣):對照組 %s' % json.dumps(cg, ensure_ascii=False)))
    same = (r.get('對照鈕在母體裡') == 3 and r.get('母體漂移(那一顆不見了/文字變了)') == 0 and vals == [1, 1, 1] and cg.get('合') is True)
    subs.append(('③ 不是回歸:同一頁與修之前那一趟逐項相同(對照鈕在母體裡 3 · 母體漂移 0 · 對照組 ①1 ②1 ③1 合 true)', P if same else F,
                 '本次:對照鈕在母體裡 %s · 母體漂移 %s · 對照組 %s 合 %s' % (r.get('對照鈕在母體裡'), r.get('母體漂移(那一顆不見了/文字變了)'), vals, cg.get('合'))))
    try:
        py_compile.compile(p, cfile=os.path.join(BOX, 'b03_c954_click.pyc'), doraise=True)
        syn = True
    except py_compile.PyCompileError:
        syn = False
    crlf = open(p, 'rb').read().count(b'\r\n')
    subs.append(('④ 整支語法過 + CRLF = 0', P if syn and crlf == 0 else F, '_c954_click.py py_compile %s;CRLF %d' % ('過' if syn else '不過', crlf)))
    return subs, ''


# ───────────────────────── 39 · §5-9-13 ─────────────────────────
def seg09():
    import _c953_whitelist as W
    rule = W.read_rule()
    c973, same = jhist('C953_白名單掃描_實得_c973.json', 'DC/3_過程/C953_白名單掃描_實得_c973.json')
    old = c973['判準']
    keys = ('六類逐字', '長度門檻', '整句命中字元')
    diff = {k: (old.get(k), rule.get(k)) for k in keys if old.get(k) != rule.get(k)}
    sc_old = git_dc('78f0a91b', 'DC/3_過程/工具/_c953_whitelist.py') or ''
    sc_now = rd(os.path.join(TOOLS, '_c953_whitelist.py'))

    def wl(t):
        m = re.search(r"const WL = \{(.*?)\};", t, re.S)
        return re.sub(r'\s+', '', m.group(1)) if m else None

    def rx(t):
        return [ln.strip() for ln in t.split('\n') if ("re.search(r'只要長度" in ln or "另外不論長短" in ln or '畫面上只准出現這六類文字' in ln)]
    subs = [('【白名單六類】【長度門檻 8】【那五個字元】三處對 C-972 那一版逐字比 ⇒ 加 0 刪 0',
             P if not diff and wl(sc_old) and wl(sc_old) == wl(sc_now) and rx(sc_old) == rx(sc_now) and rule['來源sha256'] == old.get('來源sha256') else F,
             '判準(現讀 read_rule)vs C-973 開場那一趟落檔(C-972 收尾 78f0a91b 那一版掃描器量的;9_歸檔 那一份與版本線逐位元相同 %s)三件不同 %s;'
             '判準來源檔 sha256 現 %s / 當時 %s;掃描器 const WL(六類對 tag)78f0a91b 版 vs 現檔逐字相同 %s;read_rule 撈判準那三行相同 %s'
             % (same, diff or '0', rule['來源sha256'][:16], (old.get('來源sha256') or '')[:16], wl(sc_old) == wl(sc_now), rx(sc_old) == rx(sc_now)))]
    return subs, '031 抽驗時這一條判「不可執行」(找不到 C-972 那一版);本批在 DC 版本線 78f0a91b(C-972 收尾)與 9_歸檔\\歷史實得_C編號 找到'


# ───────────────────────── 40 · §5-9-13-1-a ─────────────────────────
CH5 = ['→', ';', '=', '(', '【']


def seg10():
    c973, same = jhist('C953_白名單掃描_實得_c973.json', 'DC/3_過程/C953_白名單掃描_實得_c973.json')
    lits = [x['字面'] for x in c973['命中字面']]
    t = rows_of(sec('5-9-13-1-a'), 5)
    found, why = [], []
    for r in t:
        w = re.findall(r'`([^`]+)`', r[1])[0]
        if '…' in w:
            a, b = w.split('…', 1)
            m = [x for x in lits if x.startswith(a.rstrip('、')) and x.endswith(b.lstrip('、'))]
        else:
            m = [x for x in lits if x == w]
        found.append(bool(m))
        real = m[0] if m else w
        n = len(real)
        by_len, by_ch = n >= 8, any(c in real for c in CH5)
        tab = r[4]
        mnum = re.search(r'長度\s*(\d+)', tab)
        why.append({'#': r[0], '表上': tab, '重算長度': n, '長度中': by_len, '字元中': by_ch,
                    '表上數字對': (int(mnum.group(1)) == n) if mnum else '(表上沒寫數字)',
                    '理由類相同': ('長度' in tab) == by_len and (('字元' in tab or '含' in tab) == by_ch)})
    r5 = next((x for x in why if '5' in x['#']), None)
    w5 = re.findall(r'`([^`]+)`', [r for r in t if '5' in r[0]][0][1])[0]
    full = ('（' in w5 and '）' in w5 and '(' not in w5)
    subs = [('① 七列原文逐字在落檔的字面表裡找得到 ⇒ 7 之 7', P if len(t) == 7 and all(found) else F,
             'C-973 那一趟落檔 C953_白名單掃描_實得_c973.json(9_歸檔 那一份,與版本線逐位元相同 %s)命中字面 %d 種;表 %d 列,找得到 %d 列'
             % (same, len(lits), len(t), sum(found)))]
    cat_ok = all(x['理由類相同'] for x in why)
    num_bad = [(x['#'], x['表上'], x['重算長度']) for x in why if x['表上數字對'] is False]
    subs.append(('② 每一列命中理由機械重算(長度 ≥ 8 / 那五個字元)與表上相同;第 5 種括號判全形,不算踩到字元',
                 P if cat_ok and not num_bad and full and r5 and not r5['字元中'] else F,
                 '理由類(長度 / 字元)七列與表上相同 %s;表上寫的長度數字與重算不同 %s;第 5 種括號全形 %s、踩字元 %s'
                 % (cat_ok, num_bad or '0 列', full, r5['字元中'] if r5 else None)))
    return subs, ''


# ───────────────────────── 41 · §5-9-13-3 ─────────────────────────
def seg11():
    r = jbox('b03_red975.json')
    m = jbox('b03_red975_meta.json')
    if not r or not m:
        return [('紅向落檔', X, '沒有 b03_red975.json / b03_red975_meta.json')], ''
    cs = {c['案'][:2]: c for c in r['案']}

    def ok(*ks):
        return all(cs.get(k, {}).get('過') for k in ks)
    subs = [('① data-c6="7" 只認直接父層(祖先容器上的不算)', P if ok('R3') else F,
             '_c975_red.py 原樣重跑 R3【data-c6=7 寫在祖先容器】要命中、實得 %s' % cs.get('R3', {}).get('實得')),
            ('② data-c7 的節次在 10_SPEC 查得到(登記表三件)', P if ok('R1', 'R5', 'R6', 'R7', 'R8', 'R9') else F,
             'R1 指不到登記表 %s · R5 沒帶 data-c7 %s · R6 節次不存在 %s · R7 逐字亂寫 %s · R8 可登記列全拿掉 %s · R9 允許清單換假 %s'
             % tuple(cs.get(k, {}).get('實得') for k in ('R1', 'R5', 'R6', 'R7', 'R8', 'R9'))),
            ('③ 那一段不含半形或全形括號', P if ok('R2') else F, 'R2【合法 data-c7 而含全形括號】要命中、實得 %s' % cs.get('R2', {}).get('實得'))]
    o, d = m['第④條']['原樣'], m['第④條']['拿掉第④條']
    subs.append(('④ 量表另外印出【第 7 類排除掉的逐條原文】', P if o['第7類排除字面 種數'] > 0 and o['合計']['C975 第7類排除數'] == o['第7類排除字面 種數'] else F,
                 '沙盒 /bianche × admin 掃描器原樣:第 7 類排除 %s 段,逐條原文 %d 種 %s' % (o['合計']['C975 第7類排除數'], o['第7類排除字面 種數'], o['第7類排除字面'])))
    flipped = (d['rc'] != o['rc']) or (d['判'] != o['判'])
    subs.append(('紅向:拿掉四條裡任一條 ⇒ 必須翻紅(①②③ 看 R 案;④ 拿掉逐條原文那一格)',
                 P if ok('R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7', 'R8', 'R9') and flipped else F,
                 '_c975_red.py 9 案過 %s / 9(①②③ 拿掉各自翻紅);④ 拿掉逐條原文那一格:掃描器 rc %s → %s、頁判 %s → %s、印出的第 7 類排除 %d → %d 種'
                 ' ⇒ %s(沒有任何一處因為它不見而報錯,只是安靜變成 0)'
                 % (sum(1 for c in r['案'] if c['過']), o['rc'], d['rc'], o['判'], d['判'], o['第7類排除字面 種數'], d['第7類排除字面 種數'],
                    '翻紅' if flipped else '沒翻紅')))
    return subs, '10_SPEC 紅向前後 sha256 相同 %s(R6~R8 只動沙盒複本)' % (m['10_SPEC sha256 改前'] == m['10_SPEC sha256 收尾'])


# ───────────────────────── 42 · §5-9-13-4 ─────────────────────────
def seg12():
    s = spec()
    c973, same = jhist('C953_白名單掃描_實得_c973.json', 'DC/3_過程/C953_白名單掃描_實得_c973.json')
    lits = [x['字面'] for x in c973['命中字面']]
    t = rows_of(sec('5-9-13-4', s), 5)
    hs = REG.heads(s)
    rec, ok_all = [], True
    for r in t:
        w = re.findall(r'`([^`]+)`', r[1])[0]
        code = re.findall(r'`([0-9][0-9a-z\-]*)`', r[4])
        has = w in lits
        brk = bool(re.search(r'[()（）]', w))
        cal = '容得下' if (code and code[0] in hs and not brk) else '容不下'
        tab = '容不下' if '容不下' in r[3] else ('容得下' if '容得下' in r[3] else '?')
        rec.append((r[0], has, code[:1], brk, cal, tab))
        ok_all = ok_all and has and cal == tab
    r3 = [x for x in rec if '三' in x[0]]
    subs = [('三列原文從落檔撈(不手打),【容不容得下】逐列重算與表上相同;實例三必須仍判【容不下】',
             P if len(t) == 3 and ok_all and r3 and r3[0][4] == '容不下' else F,
             'C-973 落檔(與版本線逐位元相同 %s)命中字面 %d 種;逐列(實例, 在落檔, 節次, 含括號, 重算, 表上)%s;'
             '重算 = 節次在 10_SPEC 標題枚舉裡 且 那一段不含半形 / 全形括號(5-9-13-3 ② 原條 + ③)' % (same, len(lits), rec))]
    return subs, ''


# ───────────────────────── 43 · §5-9-13-8 ─────────────────────────
def seg13():
    s = spec()
    t = rows_of(sec('5-9-13-8', s), 6)
    rec, bad = [], []
    for r in t:
        q = r[4]
        if '沒有一節在要它' in q:
            rec.append((r[0], r[3], '寫著沒有一節在要它', True))
            continue
        m = re.search(r'逐字[:：]\s*【(.*)】', q)
        quote = m.group(1) if m else ''
        body = REG.section_body(s, REG.norm(r[3]))
        hit = bool(quote) and body is not None and REG.norm(quote) in REG.norm(body)
        why = ''
        if not hit and quote and body:
            alt = REG.norm(quote).replace('，', ',')
            why = '(全形逗號換半形後:%s)' % (alt in REG.norm(body))
        rec.append((r[0], r[3], '逐字「%s」正規化後在 %s 本文:%s%s' % (quote[:40], r[3], hit, why), hit))
        if not hit:
            bad.append(r[0])
    subs = [('每一列【那一節哪一句要它】:要麼正規化後在指名那一節本文逐字找得到,要麼逐字寫著【沒有一節在要它】',
             P if len(t) == 7 and not bad else F,
             '5-9-13-8 表 %d 列;正規化用 5-9-13-11 一那一把(去 ★ * 反引號 空白),母體切法同 5-9-13-11 (c);逐列 %s;不合的列 %s'
             % (len(t), [(x[0], x[2]) for x in rec], bad or '0'))]
    cai = [r[5] for r in t]
    allreg = all(('可登記' in c and '不得登記' not in c and '仍是命中' not in c) for c in cai)
    subs.append(('【裁】那一欄不得七列全是【可登記】', P if not allreg and len(cai) == 7 else F,
                 '裁欄:可登記 %d · 不得登記 %d · 登記了仍是命中 %d' % (sum(1 for c in cai if '**可登記**' in c), sum(1 for c in cai if '不得登記' in c),
                                                           sum(1 for c in cai if '仍是命中' in c))))
    return subs, ''


# ───────────────────────── 44 · §5-9-13-10 ─────────────────────────
def seg14():
    reg = rd(os.path.join(TOOLS, '_c975_reg.py'))
    wl = rd(os.path.join(TOOLS, '_c953_whitelist.py'))
    code = {'_c975_reg.py TABLE_SEC': re.findall(r"TABLE_SEC = '([^']+)'", reg),
            '_c975_reg.py 含 5-9-13-8': reg.count('5-9-13-8'), '_c953_whitelist.py 含 5-9-13-8': wl.count('5-9-13-8'),
            '_c953_whitelist.py 含 5-9-13-10': wl.count('5-9-13-10')}
    subs = [('量表原始碼裡 grep 得到的節次逐字是 5-9-13-10,不是 5-9-13-8',
             P if code['_c975_reg.py TABLE_SEC'] == ['5-9-13-10'] and not code['_c975_reg.py 含 5-9-13-8'] and not code['_c953_whitelist.py 含 5-9-13-8'] else F,
             '%s' % code)]
    s = spec()
    now8 = sec('5-9-13-8', s)
    old_spec = git_dc('75c04c20', 'DC/1_規格/M1_IE/10_SPEC.md')
    old8 = REG.section_body(old_spec, '5-9-13-8') if old_spec else None
    gone = [ln for ln in (old8 or '').split('\n') if ln.strip() and ln not in now8.split('\n')]
    has10 = bool(sec('5-9-13-10', s))
    subs.append(('兩張表同時存在 —— 5-9-13-8 仍在 10_SPEC 裡一個字都沒刪', P if old8 and has10 and not gone else F,
                 '5-9-13-10 在:%s;5-9-13-8 立節那一版(DC 版本線 75c04c20 · C-973)%d 行,現檔不見的行 %d %s'
                 % (has10, len((old8 or '').split('\n')), len(gone), [g[:40] for g in gone[:3]])))
    return subs, ''


# ───────────────────────── 45 · §5-10-1 ─────────────────────────
def seg15():
    d = jbox('b03_empty.json')
    if not d:
        return [('四層真畫面', X, '沒有 b03_empty.json')], ''
    g = d['格層與分區層']
    v = g['畫面']
    subs = [('格層:無值顯「—」,不顯 0 / undefined / NaN', P if v['dash'] > 0 and v['bad'] == 0 else F,
             '沙盒 /ie-edit Model %s cutting(manager):「—」%d 格、undefined/NaN/null %d 格' % (g['model_id'], v['dash'], v['bad'])),
            ('分區層(0 列):仍顯示、收合成 ▶ 一行、小計「(無資料)」', P if v['empty_rows'] and v['tri'] > 0 else F,
             '同一頁,複本刪光【%s】分區 %d 列造 0 列分區:含(無資料)的列 %s、▶ %d 個、▼ %d 個' % (g['刪光的分區'], g['刪掉幾列'], v['empty_rows'][:3], v['tri'], v['down']))]
    b = d['區塊層']
    subs.append(('區塊層:一句【尚無資料】,不得顯 0 / undefined', P if b['stats-bar 文字'] and '尚無資料' in b['stats-bar 文字'] and not b['stats-bar 含數字 0'] and not b['undefined/NaN/null'] else F,
                 '沙盒 /ie/matrix(5-10-3 已落地清單那一處 renderStats;複本 sheet_types %d 列)統計列文字「%s」、含數字 0 %s、undefined/NaN/null %s'
                 % (b['sheet_types 列數'], b['stats-bar 文字'], b['stats-bar 含數字 0'], b['undefined/NaN/null'])))
    pgl = d['頁層']
    subs.append(('頁層(整張總表 0 列):骨架與入口照常顯示,且有那一句話', P if pgl['model 列數'] == 0 and pgl['骨架 #grid'] and pgl['可見按鈕'] > 0 and pgl['說明句'] and not pgl['undefined/NaN/null'] else F,
                 '複本 Model %d 個;/ie-list #grid %s、可見按鈕 %d、說明句 %s、undefined/NaN/null %s' % (pgl['model 列數'], pgl['骨架 #grid'], pgl['可見按鈕'], pgl['說明句'], pgl['undefined/NaN/null'])))
    return subs, '截圖:9_待刪\\032_recheck\\b03_empty_ie-edit.png / b03_empty_ie-matrix.png / b03_empty_ie-list.png'


SEGS = {i: f for i, f in enumerate([seg01, seg02, seg03, seg04, seg05, seg06, seg07, seg08, seg09, seg10,
                                    seg11, seg12, seg13, seg14, seg15], 1)}


def verdict(subs):
    rs = [s[1] for s in subs]
    if F in rs:
        return '未實作'
    if X in rs:
        return '規格缺'
    return '已實作'


def done_map():
    m = {}
    if os.path.exists(RES):
        for ln in io.open(RES, encoding='utf-8'):
            if ln.strip():
                d = json.loads(ln)
                m[d['seg']] = d
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seg', type=int, nargs='*')
    ap.add_argument('--redo', action='store_true')
    a = ap.parse_args()
    items = json.load(io.open(LIST, encoding='utf-8'))['items']
    h = head()
    done = done_map()
    for k in a.seg or sorted(SEGS):
        if not a.redo and k in done and done[k].get('head') == h and done[k]['verdict'] != '檢查程式錯(不計)':
            print('第 %d 段 / 共 %d 段:已跑過(%s),不重跑' % (k, len(items), done[k]['verdict']))
            continue
        it = items[k - 1]
        print('第 %d 段 / 共 %d 段:%s' % (k, len(items), it['id']), flush=True)
        try:
            subs, note = SEGS[k]()
        except Exception as e:
            subs, note = [('檢查程式', '程式錯', '%s: %s' % (type(e).__name__, str(e)[:400]))], ''
        v = verdict(subs) if all(s[1] in (P, F, X) for s in subs) else '檢查程式錯(不計)'
        rec = {'seg': k, 'n': it['n'], 'id': it['id'], 'line': it['line'], 'verdict': v, 'head': h,
               'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'subs': [{'k': s[0], 'r': s[1], 'got': s[2]} for s in subs], 'note': note}
        for s in subs:
            print('   %s %s —— %s' % (s[1], s[0], s[2][:900]))
        print('   ⇒ %s%s' % (v, ('  註:' + note) if note else ''), flush=True)
        io.open(RES, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
