# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 13 批(第 121~130 條;SPEC §5-7 ~ §5-9-5-4)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py;量表(瀏覽器那幾段):tools\\redrun_b13_probe.py。
借「查 · 已實作退回」現成量表的:121 §5-7 = acc_032_recheck_b01.seg13(瀏覽器,經 redrun_b01.ui 起在樹複本)、
127 §5-9-4-2 = acc_032_recheck_b02.seg01、129 §5-9-4-3-c = acc_032_recheck_b02.seg03(判法逐字照用,只把它讀的路徑換成複本)。
其餘 7 條在「查 · 已實作退回」沒有量表 ⇒ 照各條驗收方式欄逐字寫量表 j1NN(),驗收欄每一個子項怎麼量寫在 docstring。
基線那一子項本身不過 ⇒ 那一道照判法第 2 步記 跑不了(基線本身不過),不再造破壞。
破壞之後先斷言【紅向欄要的那個狀態真的出現了】,沒出現 ⇒ 那一道 跑不了(判法第 3 步)。
用法:python tools\\redrun_b13.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import copy
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402
import acc_032_recheck_b02 as B2        # noqa: E402

P, F, X = R.P, R.F, R.X
DC = R.DC
DCROOT = os.path.dirname(DC)
TOOLS = os.path.join(DC, '3_過程', '工具')
ARCH = os.path.join(DC, '3_過程', '封存', '落檔_202608')


def box(*a):
    p = os.path.join(R.BOX, 'b13', *a)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def cleanup(*ps):
    for p in ps:
        if p and os.path.isdir(p):
            R.rmtree(p)
        elif p and os.path.isfile(p):
            os.remove(p)


def pf(ok):
    return P if ok else F


def items(subs):
    """[(項, 結果, got)];got 一律轉字串(R.dao 要切片)。"""
    return [(k, v[0], v[1] if isinstance(v[1], str) else json.dumps(v[1], ensure_ascii=False, default=str)) for k, v in subs]


def frun(fn, *a):
    return R.run(lambda: (items(fn(*a)), ''))


def need_base(name, how, base, idx):
    """基線那一子項本身不是 過 ⇒ 不造破壞,直接記 跑不了(判法第 2 步)。回 None = 基線過,要造。"""
    v, why = R.judge(base, base, idx)
    if v == R.CANT:
        d = R.cant(name, how, why)
        d['基線實得'] = [(base[0][i][2][:400] if base[0] and i < len(base[0]) else base[1]) for i in idx]
        return d
    return None


def dao_need(name, how, base, broken, idx, made, need=None):
    """need = (狀態出現了沒, 實得);沒出現 ⇒ 跑不了(判法第 3 步)。"""
    nb = need_base(name, how, base, idx)
    if nb:
        return nb
    if need is not None and not need[0]:
        d = R.cant(name, how, '破壞造不上去:紅向欄要的那個狀態沒出現 —— %s' % str(need[1])[:300])
        d['造上去'] = made
        return d
    d = R.dao(name, how, base, broken, idx, made)
    if need is not None:
        d['狀態出現'] = str(need[1])[:300]
    return d


def dc_show(rel):
    r = subprocess.run(['git', 'show', 'HEAD:' + rel.replace('\\', '/')], cwd=DCROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None


def sec_text(spec, head_re):
    s = R.rd(spec)
    sp = R.sec_span(s, head_re)
    return s[sp[0]:sp[1]] if sp else ''


def prod_files(root):
    out = []
    for p in glob.glob(os.path.join(root, 'flask_backend', '*.py')):
        if not os.path.basename(p).startswith('test_'):
            out.append(p)
    out += glob.glob(os.path.join(root, '*.html')) + glob.glob(os.path.join(root, '*.js'))
    return sorted(out)


# ───────────── 122 · SPEC §5-7-a(未實作;不開瀏覽器)─────────────
RE_RANGE = re.compile(r'超界|out_of_range|outOfRange|range_warn|值域|cell-warn|warnCell|範圍外|limit_hint|超出範圍')


def j122(root):
    """驗收(照抄原文)C-997 四點。本條狀態「未實作」;量的是 HEAD 樹複本的產品碼(flask_backend\\*.py 不含 test_* + 根目錄 *.html / *.js)。
    ① 送審端點餵一格【確定超界】的值 ⇒ 不得被擋、比 #msg:要先有【值域】才造得出確定超界的值 ⇒ 產品碼裡值域 / 超界的定義 0 處 ⇒ 跑不了(造不出確定超界的值);
    ② 對照組(必填未填 ⇒ 要被擋)要與 ① 分得開:① 那一趟造不出來 ⇒ 兩件分不分得開無從量 ⇒ 跑不了;
    ③ 編輯頁那一格標紅而且格下寫得出實際限制的字:ie_model_edit.html 超界標示 / 限制字 0 處 ⇒ 不合;
    ④ manager 審核頁那一條據實記不合:review_queue.html 超界清單 0 處(驗收欄逐字「現況沒有超界清單」)⇒ 不合。"""
    hits = {}
    for p in prod_files(root):
        for i, ln in enumerate(R.rd(p).split('\n'), 1):
            if ln.strip().startswith(('//', '#', '*', '/*', '<!--')):     # 整行註解不是程式(第一趟實得:命中的 3 行全是註解)
                continue
            if RE_RANGE.search(ln):
                hits.setdefault(os.path.relpath(p, root), []).append([i, ln.strip()[:120]])
    ed = hits.get('ie_model_edit.html') or []
    rq = hits.get('review_queue.html') or []
    return [('① 送審餵一格確定超界的值 ⇒ 不得被擋(比 #msg 那一句,不只看 HTTP 200)', (X, '產品碼值域 / 超界定義命中 %d 檔 %s ⇒ 造不出確定超界的值' % (len(hits), {k: v[:3] for k, v in hits.items()}))),
            ('② 對照組:必填未填 ⇒ 要被擋;兩件要分得開', (X, '① 那一趟造不出來 ⇒ 兩件分不分得開無從量')),
            ('③ 編輯頁那一格標紅而且格下寫得出實際限制', (pf(bool(ed)), 'ie_model_edit.html 超界標示 / 限制字命中 %s' % ed[:5])),
            ('④ manager 審核頁超界清單(據實記不合)', (pf(bool(rq)), 'review_queue.html 超界清單命中 %s' % rq[:5]))]


def seg02():
    t = R.tree('b13s02')
    base = frun(j122, t)
    cleanup(t)
    out = []
    for name, how, idx in (('① 讓送審遇超界格就擋 ⇒ #msg 那一句是擋下 ⇒ 必紅;判準改成只看 HTTP 200 ⇒ 必須被抓到', '要先在樹複本上造「送審遇超界格就擋」', [0]),
                           ('② 讓必填未填也放行 ⇒ 對照組不擋 ⇒ 必紅;兩趟同一個結果 ⇒ 必須判兩條混成一條', '要先有 ① 那一趟才分得出兩條', [1]),
                           ('③ 讓超界格只變紅、格下不寫實際限制 ⇒ 必紅', '要先有超界標紅那一格才造得出「只變紅」', [2]),
                           ('④ 判準在 ①②③ 過時把整節寫成過 ⇒ manager 審核頁沒有超界清單 ⇒ 必須據實記不合', '要 ①②③ 先過', [3])):
        out.append(need_base(name, how, base, idx) or R.cant(name, how, '不該走到這裡'))
    return out, '本條狀態「未實作」(紅向欄逐字:實作前這四道無從實跑);基線 = HEAD 樹複本產品碼 grep(值域 / 超界 / 限制字)'


# ───────────── 124 · SPEC §5-9-1(不開瀏覽器;量 C-807 那一圈的落檔)─────────────
def jl(d, name):
    p = os.path.join(d, name)
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


SKEL_TXT = re.compile(r'>[^<]*<')
SKEL_STR = re.compile(r'"[^"]*"|\'[^\']*\'')


def skeleton(s):
    """改動那一句去掉【顯示用的字】之後剩下的骨架:標籤之間的文字 → 空;屬性值保留(資料欄名 / API 欄位寫在屬性與程式碼裡)。"""
    s = SKEL_TXT.sub('><', '>' + s + '<')
    return s


def j124(arch):
    """驗收(照抄原文)C-997 四點。量的是 C-807 那一圈的落檔(DC\\3_過程\\封存\\落檔_202608\\C807_*.json;C-807 = 5-9-1 第 2 條寫的那一圈實得)。
    ① 六條逐條量:#1 白名單掃(量表 條 文字含「白名單」)· #2 按下去(C807_按下去才看得到_after 在)· #3 改的只准顯示字(C807_清字改動 在)·
       #4 意思不得減少(量表 條 文字含「意思」)· #5 三分類(C807_命中分類_after 有 A / B / C 三鍵)· #6 後端產的字(量表 條 文字含「後端」)⇒ 六條都有才過;
    ② #2 對照組:DOM 掃的命中數(C807_畫面命中詞實得_after 總命中_可信頁)與按下去之後的命中數(C807_按下去才看得到_before 總命中)兩個數都有,
       而且量表兩條都印(條文字含「可信頁總命中」與「改之前」);
    ③ #3 拿 diff 逐處看:C807_清字改動 每一處 舊句 / 新句 去掉標籤之間的顯示字後骨架不同的 = 0 處(改動 > 0 處);
    ④ #5 第三類逐處印:C807_命中分類_after 的 C_都不是 是清單、每一處有 檔 / 行 / 原文(不是只吐一個數字)。"""
    gauge = jl(arch, 'C807_量表_20260822.json') or {}
    rows = gauge.get('條') or []
    txt = ' '.join('%s %s' % (r.get('條'), r.get('實得')) for r in rows)
    cls = jl(arch, 'C807_命中分類_after_20260822.json')
    six = {'#1 白名單掃': '白名單' in txt, '#2 按下去才出現的字': jl(arch, 'C807_按下去才看得到_after_20260822.json') is not None,
           '#3 改的只准顯示字': jl(arch, 'C807_清字改動_20260822.json') is not None, '#4 意思不得減少': '意思' in txt,
           '#5 三分類': bool(cls) and all(k in cls for k in ('A_在字串裡', 'B_行尾註解裡', 'C_都不是')), '#6 後端產的字': '後端' in txt}
    dom = (jl(arch, 'C807_畫面命中詞實得_after_20260822.json') or {}).get('總命中_可信頁')
    clk = (jl(arch, 'C807_按下去才看得到_before_20260822.json') or {}).get('總命中')
    pr = {'可信頁總命中': [r['#'] for r in rows if '可信頁總命中' in str(r.get('實得'))], '改之前': [r['#'] for r in rows if '改之前' in str(r.get('實得'))]}
    chg = (jl(arch, 'C807_清字改動_20260822.json') or {}).get('改動') or []
    diff = [[c.get('檔'), skeleton(c.get('舊句') or ''), skeleton(c.get('新句') or '')] for c in chg if skeleton(c.get('舊句') or '') != skeleton(c.get('新句') or '')]
    c3 = (cls or {}).get('C_都不是')
    ok4 = isinstance(c3, list) and all(isinstance(x, dict) and x.get('檔') and x.get('行') and x.get('原文') for x in c3)
    return [('① 六條逐條量(不得只跑量得到的那幾條)', (pf(all(six.values())), '逐條有沒有量 %s' % six)),
            ('② #2 對照組:DOM 掃的命中數與按下去之後的命中數兩個都要印', (pf(isinstance(dom, int) and isinstance(clk, int) and all(pr.values())),
                                                         'DOM 掃(可信頁)總命中 %s;按下去(改之前)總命中 %s;量表印的條 %s' % (dom, clk, pr))),
            ('③ #3 拿 diff 逐處看:動到資料欄名 / API 欄位 / 邏輯的 = 0 處', (pf(len(chg) > 0 and not diff), '改動 %d 處;去掉顯示字後骨架不同的 %d 處 %s' % (len(chg), len(diff), diff[:3]))),
            ('④ #5 第三類逐處印出來(吐清單,不只吐一個數字)', (pf(ok4), 'C_都不是 = %s' % (json.dumps(c3, ensure_ascii=False)[:300] if c3 is not None else None)))]


def arch_copy(tag):
    d = box('arch_' + tag)
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    for p in glob.glob(os.path.join(ARCH, 'C807_*.json')):
        shutil.copyfile(p, os.path.join(d, os.path.basename(p)))
    return d


def jedit(path, fn):
    d = json.load(io.open(path, encoding='utf-8'))
    s0 = json.dumps(d, ensure_ascii=False, sort_keys=True)
    d = fn(d) or d
    io.open(path, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, indent=1))
    assert json.dumps(d, ensure_ascii=False, sort_keys=True) != s0, '破壞造不上去:%s 沒變' % os.path.basename(path)


def seg04():
    d0 = arch_copy('s04base')
    base = frun(j124, d0)
    cleanup(d0)
    out = []
    out.append(need_base('① 只跑六條裡量得到的幾條(例:跳過 #2)⇒ 必須判不過', '落檔複本拿掉 #2 那一份', base, [0])
               or R.cant('①', '', '不該走到這裡'))
    d = arch_copy('s04b')
    p = os.path.join(d, 'C807_量表_20260822.json')
    jedit(p, lambda g: g.update({'條': [r for r in g['條'] if '改之前' not in str(r.get('實得'))]}))
    os.remove(os.path.join(d, 'C807_按下去才看得到_before_20260822.json'))
    out.append(dao_need('② 判準只印 DOM 掃那一個數(拿掉按下去之後那一個)⇒ 必須判不過', 'C-807 落檔複本:量表拿掉印「改之前」那幾條、按下去才看得到_before 那一份刪掉(只剩 DOM 掃那一個數)',
                        base, frun(j124, d), [1], '量表 條 去掉「改之前」;刪 C807_按下去才看得到_before',
                        (not any('改之前' in str(r.get('實得')) for r in (jl(d, 'C807_量表_20260822.json') or {}).get('條', [])), '量表剩 %d 條' % len(jl(d, 'C807_量表_20260822.json')['條']))))
    cleanup(d)
    d = arch_copy('s04c')
    p = os.path.join(d, 'C807_清字改動_20260822.json')
    add = {'檔': 'ie_list.html', '舊句': '<td data-col="eolr">EOLR</td>', '新句': '<td data-col="eolr2">EOLR</td>', '為什麼': 'redrun:改資料欄名', '合': True}
    jedit(p, lambda g: g['改動'].append(add))
    out.append(dao_need('③ 在 diff 複本裡加一處改資料欄名 ⇒ 動到的 ≠ 0 處 ⇒ 必紅', 'C-807 清字改動複本多一處:data-col="eolr" → data-col="eolr2"(顯示字不變)',
                        base, frun(j124, d), [2], json.dumps(add, ensure_ascii=False)[:160], (skeleton(add['舊句']) != skeleton(add['新句']), '骨架 %s → %s' % (skeleton(add['舊句']), skeleton(add['新句'])))))
    cleanup(d)
    d = arch_copy('s04d')
    p = os.path.join(d, 'C807_命中分類_after_20260822.json')
    jedit(p, lambda g: g.update({'C_都不是': len(g['C_都不是'])}))
    out.append(dao_need('④ 讓判準只吐數字(不吐清單)⇒ 必須判不過', 'C-807 命中分類複本:C_都不是 那一張清單換成一個數字', base, frun(j124, d), [3], 'C_都不是:清單 → 數字',
                        (isinstance(jl(d, 'C807_命中分類_after_20260822.json')['C_都不是'], int), jl(d, 'C807_命中分類_after_20260822.json')['C_都不是'])))
    cleanup(d)
    # ④ 另一半:放一段跨行樣板字串 ⇒ 必須落在第三類(走被測那一支 _c807_triage.classify_positions,不另寫)
    sys.path.insert(0, TOOLS)
    import _c807_triage as T
    lines = ['const h = `<div>', '  說明:這一行在樣板字串裡面 ${x}', '</div>`;']
    w = '說明'
    st = T.classify_positions(lines[1])
    kinds = {st[i] for i in range(len(lines[1])) if lines[1].startswith(w, i)}
    cls = 'A_在字串裡' if 'str' in kinds else ('B_行尾註解裡' if 'comment' in kinds else 'C_都不是')
    out.append({'道': '④ 對照:放一段跨行樣板字串 ⇒ 必須落在第三類清單裡', '造法': '三行跨行樣板字串(第 2 行含「說明」)逐行丟給 _c807_triage.classify_positions(被測那一支)',
                '造上去': ' ⏎ '.join(lines), '指定子項': [4], '判': R.OK if cls == 'C_都不是' else R.NOFLIP,
                '理由': '第 2 行「說明」那幾個位置的狀態 %s ⇒ 分到 %s(期望 C_都不是)' % (sorted(kinds), cls), '各子項 基線→破壞後': None, '破壞後 指定子項實得': [cls]})
    return out, '基線 = C-807 那一圈的落檔(封存\\落檔_202608 的 C807_*.json,拷到沙盒);① 量表沒有 #1 白名單 / #4 意思 / #6 後端那三條'


# ───────────── 126 · SPEC §5-9-4-1(不開瀏覽器)─────────────
WL_LINE1 = '     掃 DOM 命中詞:★/備註/刻意/datalist/模擬網頁版/含水蜘蛛/規格/判準/出處/'
WL_LINE2 = '       說明/注意/提示:/UNKNOWN/TODO/待補/已列/C-/F-/BT-'
RUNNERS = ['tools/preflight.py', 'tools/gate_selfcheck.py', 'tools/order_gate.py', 'tools/doorbell.py', 'tools/heavy.py',
           'hub_gate.py', 'breaker_gate.py', 'data_leak_gate.py', 'deploy_gate.py', 'handoff.py']
J2 = {'#2': ['_c807_screens', '_c807_dom_scan', '_c769_dialogs'], '#3': ['_c807_check'], '#4': [], '#6': []}


def runners(root):
    return RUNNERS + sorted(os.path.relpath(p, root).replace('\\', '/') for p in glob.glob(os.path.join(root, 'spec_gate_*.py')))


def j126(spec, root, tools, arch):
    """驗收(照抄原文)C-997 四點。
    ① 【原文不刪】:10_SPEC 5-9-0 那一節裡,① 那張命中詞表原文的開頭兩行【逐字、以行首比】仍在(不拿 `in` 整檔);
    ② 【地位改了】:全庫還拿那張詞表當現行判準在跑的工具 = 0 支,逐支列出 —— 「全庫」= 產品樹 *.py / tools\\*.py + DC 3_過程\\工具\\*.py;
       「拿那張詞表」= 原始碼同時含「模擬網頁版」與「含水蜘蛛」;「現行在跑」= 本身是閘門 / 排程那幾支(RUNNERS + spec_gate_*.py)或被它們以模組名叫到;
    ③ 5-9-1 #2 / #3 / #4 / #6 各自的判準仍在跑:各條的判準工具(#2 = C-807 按下去那幾支、#3 = _c807_check;#4 / #6 沒有判準工具)被 RUNNERS 叫到 ⇒ 四條都有才過;
    ④ 兩路都要跑:白名單那一路的實得(DC 版本線 3_過程\\C948 或 C910_白名單掃描_實得.json)+ 5-9-1 #5 靜態掃那一路的實得(C807_原始碼命中_after + C807_命中分類_after)兩份都有。"""
    body = sec_text(spec, r'5-9-0 ')
    lines = body.split('\n')
    k = [i for i, ln in enumerate(lines) if ln.startswith(WL_LINE1)]
    ok1 = bool(k) and k[0] + 1 < len(lines) and lines[k[0] + 1].startswith(WL_LINE2)
    in_whole = '命中詞' in R.rd(spec)
    cands = []
    for p in sorted(glob.glob(os.path.join(root, '*.py')) + glob.glob(os.path.join(root, 'tools', '*.py')) + glob.glob(os.path.join(tools, '*.py'))):
        s = R.rd(p)
        if '模擬網頁版' in s and '含水蜘蛛' in s:
            cands.append(p)
    rs = runners(root)
    rtxt = {r: R.rd(os.path.join(root, r)) for r in rs if os.path.exists(os.path.join(root, r))}
    running = []
    for p in cands:
        rel = os.path.relpath(p, root).replace('\\', '/') if p.startswith(root) else 'DC\\3_過程\\工具\\' + os.path.basename(p)
        mod = os.path.splitext(os.path.basename(p))[0]
        by = [r for r, s in rtxt.items() if r == rel or re.search(r'\b%s\b' % re.escape(mod), s)]
        if by:
            running.append([rel, by])
    j2 = {k2: [r for r, s in rtxt.items() if any(re.search(r'\b%s\b' % re.escape(m), s) for m in ms)] for k2, ms in J2.items()}
    wl = [n for n in ('DC/3_過程/C948_白名單掃描_實得.json', 'DC/3_過程/C910_白名單掃描_實得.json') if dc_show(n)]
    st = [n for n in ('C807_原始碼命中_after_20260822.json', 'C807_命中分類_after_20260822.json') if os.path.exists(os.path.join(arch, n))]
    return [('① 5-9-0 ① 那張命中詞表原文逐字仍在(比那一段原文的開頭,不 in 整檔)', (pf(ok1), '5-9-0 節內以「%s」開頭的行 %s、下一行以「%s」開頭 %s;(另記:in 整檔找「命中詞」= %s)'
                                                              % (WL_LINE1.strip()[:20], k, WL_LINE2.strip()[:12], ok1, in_whole))),
            ('② 全庫還拿那張詞表當現行判準在跑的工具 = 0 支(逐支列)', (pf(not running), '含那張詞表的 %d 支 %s;其中被閘門 / 排程叫到(在跑)的逐支 %s'
                                                     % (len(cands), [os.path.basename(c) for c in cands], running))),
            ('③ 5-9-1 #2 / #3 / #4 / #6 各自的判準仍在跑', (pf(all(j2.values())), '各條判準工具被閘門 / 排程叫到的 %s' % j2)),
            ('④ 兩路都要跑:白名單那一路 + 5-9-1 #5 靜態掃那一路,兩份實得都要有', (pf(bool(wl) and len(st) == 2), '白名單那一路 %s;靜態掃那一路 %s' % (wl, st)))]


def seg06():
    t = R.tree('b13s06')
    base = frun(j126, R.SPEC, t, TOOLS, ARCH)
    out = []
    sp = R.spec_copy_sec('s06a', r'5-9-0 ', WL_LINE1 + '\n' + WL_LINE2 + '\n', '')
    inw = '命中詞' in R.rd(sp)
    out.append(dao_need('① 規格複本把 5-9-0 ① 那張命中詞表原文刪掉、留下「上面是原文,不刪」那句 ⇒ 比開頭必紅(判準改成 in 整檔 ⇒ 刪掉照樣綠)',
                        '10_SPEC.md 複本 5-9-0 節內那兩行詞表刪掉(5-9-4-1 那句「上面是原文,不刪」照留)', base, frun(j126, sp, t, TOOLS, ARCH), [0],
                        '刪「%s…」兩行' % WL_LINE1.strip()[:16], (WL_LINE1 not in R.rd(sp), '複本裡詞表那一行 0 次;in 整檔找「命中詞」仍 = %s(in 整檔那一種判準刪掉照樣綠)' % inw)))
    cleanup(sp)
    t2 = R.tree('b13s06b')
    R.wr(os.path.join(t2, 'tools', '_redrun_blacklist.py'), '# redrun:還拿那張詞表當判準\nHITS = ["備註", "刻意", "datalist", "模擬網頁版", "含水蜘蛛", "規格"]\n'
                                                              'def check(t):\n    return [w for w in HITS if w in t]\n')
    p =os.path.join(t2, 'tools', 'gate_selfcheck.py')
    s = R.rd(p)
    R.wr(p, '# redrun\nimport _redrun_blacklist  # noqa\n' + s)
    out.append(dao_need('② 在工具複本加一支還拿那張詞表當判準在跑 ⇒ ≠ 0 支 ⇒ 必紅,而且要逐支列出來', 'HEAD 樹複本 tools\\ 加一支 _redrun_blacklist.py(含那張詞表),tools\\gate_selfcheck.py 開頭 import 它',
                        base, frun(j126, R.SPEC, t2, TOOLS, ARCH), [1], 'tools\\_redrun_blacklist.py + gate_selfcheck.py import',
                        (os.path.exists(os.path.join(t2, 'tools', '_redrun_blacklist.py')), '複本多一支')))
    cleanup(t2)
    out.append(need_base('③ 停掉 5-9-1 #2 / #3 / #4 / #6 任一個的判準 ⇒ 必紅', '要先四條判準都在跑', base, [2]) or R.cant('③', '', '不該走到這裡'))
    d = box('arch_s06d')
    os.makedirs(d, exist_ok=True)
    out.append(dao_need('④ 只跑白名單那一路、不跑 5-9-1 #5 靜態掃 ⇒ 只有一份實得 ⇒ 必須判不過', '靜態掃那一路的實得改指一個空的落檔夾(白名單那一路照舊)',
                        base, frun(j126, R.SPEC, t, TOOLS, d), [3], '落檔夾 → 空夾', (not os.listdir(d), '空夾')))
    cleanup(d, t)
    return out, '② 的「現行在跑」= 閘門 / 排程那幾支本身或被它們以模組名叫到(量表定義寫在 j126 docstring)'


# ───────────── 129 · SPEC §5-9-4-3-c(acc_032_recheck_b02.seg03;不開瀏覽器)─────────────
C910 = 'DC/3_過程/C910_白名單掃描_實得.json'


def c910_with(fn):
    raw = dc_show(C910)
    d = json.loads(raw)
    fn(d)
    s = json.dumps(d, ensure_ascii=False)
    assert s != json.dumps(json.loads(raw), ensure_ascii=False), '破壞造不上去:C910 落檔複本沒變'

    def show(rel):
        return s if rel.replace('\\', '/') == C910 else dc_show(rel)
    return show, d


def seg09():
    base = R.run(B2.seg03)
    out = []
    show, d = c910_with(lambda d: d['角色'].pop('viewer'))
    with R.swap(B2, dc_show=show):
        out.append(dao_need('① 拿掉四列任一列(viewer)⇒ 必紅', 'C910 落檔(DC 版本線 HEAD)的複本拿掉 viewer 那一份', base, R.run(B2.seg03), [0], '角色 viewer → 刪',
                            ('viewer' not in d['角色'], sorted(d['角色']))))
    tl = box('tools_s09b')
    os.makedirs(tl, exist_ok=True)
    s = R.rd(os.path.join(TOOLS, '_c910_whitelist.py'))
    s2 = s.replace("    with pg.expect_response(lambda r: '/api/login' in r.url, timeout=20000) as ri:\n        pg.locator('#btnLogin').click()\n",
                   "    pg.context.add_cookies(API_COOKIES)   # redrun:借 API 的 cookie,不自己登入\n    ri = None\n")
    R.wr(os.path.join(tl, '_c910_whitelist.py'), s2)
    with R.swap(B2, TOOLS=tl):
        out.append(dao_need('① 讓瀏覽器借 API 的 cookie 不自己登入 ⇒ 必紅(不得判成入口不存在)', 'DC 工具 _c910_whitelist.py 複本:login() 拿掉按 #btnLogin、改 add_cookies 借 API 的 cookie',
                            base, R.run(B2.seg03), [0], '#btnLogin 那兩行 → add_cookies', (s2 != s and 'add_cookies' in s2, '複本有 add_cookies')))
    cleanup(tl)
    show, d = c910_with(lambda d: [v.update({'命中合計': 124}) for v in d['角色'].values()])
    with R.swap(B2, dc_show=show):
        out.append(dao_need('② 讓四個角色的【命中】完全相同 ⇒ 必須判先懷疑守衛 / 借 cookie、不得判過', 'C910 落檔複本四個角色命中合計都改成 124', base, R.run(B2.seg03), [1], '命中合計 → 124 ×4',
                            (len({v['命中合計'] for v in d['角色'].values()}) == 1, [v['命中合計'] for v in d['角色'].values()])))
    show, d = c910_with(lambda d: d['角色']['admin'].update({'不合': 21}))
    with R.swap(B2, dc_show=show):
        out.append(dao_need('② 四份母體任一份 ≠ 另三份 ⇒ 必紅', 'C910 落檔複本 admin 不合頁次 22 → 21', base, R.run(B2.seg03), [1], 'admin 不合 22 → 21',
                            (len({v['不合'] for v in d['角色'].values()}) > 1, [v['不合'] for v in d['角色'].values()])))
    out.append(need_base('③ 只印 89 張或只印 54 張 ⇒ 必須判不過;放兩張 sha256 相同的截圖 ⇒ 必須刪掉不重拍', '要先 ③ 過', base, [2]) or R.cant('③', '', '不該走到這裡'))
    dd = box('dc_s09e')
    if os.path.isdir(dd):
        R.rmtree(dd)
    src = os.path.join(DC, '3_過程', '劇本證據', 'shots_20260904_C910')
    shutil.copytree(src, os.path.join(dd, '5_產出', 'shots'))
    with R.swap(B2, DC=dd):
        out.append(dao_need('④ 截圖落在 5_產出\\shots ⇒ 必判沒留證據', '沙盒 DC 複本:那 89 張截圖只放在 5_產出\\shots(3_過程\\劇本證據 底下沒有)', base, R.run(B2.seg03), [3], '截圖 → 5_產出\\shots',
                            (len(os.listdir(os.path.join(dd, '5_產出', 'shots'))) > 0 and not os.path.isdir(os.path.join(dd, '3_過程')), '5_產出\\shots %d 張' % len(os.listdir(os.path.join(dd, '5_產出', 'shots'))))))
    cleanup(dd)
    return out, '量表 = acc_032_recheck_b02.seg03 原樣(讀 DC 版本線 HEAD 的 C910 落檔 + 3_過程\\劇本證據\\shots_20260904_C910);破壞只換它讀的 dc_show / TOOLS / DC'


# ───────────── 130 · SPEC §5-9-5-4(不開瀏覽器)─────────────
H_LOOP = '    for b in HINT_BOX:\n        if b in path:\n            return \'A\', \'落在說明用的容器 %s 裡\' % b\n'
H_LAB = "    if tag == 'LABEL':\n        return 'B', '<label> —— 六類第 2(欄位名)/第 1(分區名),而它不在 <th> 裡'\n"


def corrected_counts(cls_src, hits):
    """照 5-9-5-4 的更正(先問 <label> 再問 HINT_BOX)重分一次:走被測那一支的 bucket(),只把兩問的順序對調。"""
    s = cls_src.replace('\r\n', '\n')
    assert H_LOOP + H_LAB in s, '現碼裡兩問不是相鄰的這兩段'
    s = s.replace(H_LOOP + H_LAB, H_LAB + H_LOOP)
    ns = {'__name__': 'redrun_c910_classify', '__file__': os.path.join(TOOLS, '_c910_classify.py')}
    exec(compile(s, '<redrun:_c910_classify 對調>', 'exec'), ns)
    c = {'A': 0, 'B': 0, 'C': 0, 'D': 0}
    for h in hits:
        c[ns['bucket'](h)[0]] += 1
    return c


def j130(cls_path, spec):
    """驗收(照抄原文)C-998 四點。
    ① 讀 _c910_classify.py 現碼:bucket() 裡【for b in HINT_BOX】那一問排在【if tag == 'LABEL'】之前(讀碼比位置,不憑三種字面推);
    ② 更正後 A 27 / B 28 合計仍 156:規格 5-9-5-4 寫著 27 與 28、5-9-4-3-d ② 寫著 27 + 28 + 2 + 99 與 156;
       另照更正(兩問對調)走被測那一支 bucket() 重分 C910 落檔(DC 版本線 HEAD)的命中字面 ⇒ A 27 / B 28 / 合計 156;
    ③ 5-9-5-4 寫的【命中 598 / 不合 88 頁次】一個字不改:節內有那一串、C910 落檔合計也是 598 / 88;
    ④ 三選一判逐字記著 ②指令/工具寫錯(節內有「三選一判:★②指令/工具寫錯」而且「不是規格錯」「也不是站上畫面錯」)。"""
    src = R.rd(cls_path).replace('\r\n', '\n')
    b0 = src.find('def bucket(')
    ih, il = src.find('for b in HINT_BOX', b0), src.find("if tag == 'LABEL'", b0)
    sec = sec_text(spec, r'5-9-5-4 ').split('★**驗收**')[0]     # 只讀那一則更正本身(驗收欄自己也抄了一次「命中 598 / 不合 88 頁次」,不算)
    secd = sec_text(spec, r'5-9-4-3-d ')
    d = json.loads(dc_show(C910))
    hits = d.get('命中字面') or []
    try:
        cc = corrected_counts(src, hits) if 0 <= ih < il else '現碼兩問順序不是 HINT_BOX 在前,沒有可更正的'
    except AssertionError as e:
        cc = str(e)
    ok2 = ('**30 - 3 = 27**' in sec and '**25 + 3 = 28**' in sec and '27 + 28 + 2 + 99' in secd and '156' in secd
           and isinstance(cc, dict) and cc['A'] == 27 and cc['B'] == 28 and sum(cc.values()) == 156)
    tot = d.get('合計') or {}
    return [('① 讀現碼:【落不落在 HINT_BOX】那一問排在【是不是 <label>】之前', (pf(b0 >= 0 and 0 <= ih < il), 'bucket() 起於字元 %d;HINT_BOX 那一問 %d、<label> 那一問 %d' % (b0, ih, il))),
            ('② 更正後 A 27 / B 28 ⇒ 合計仍 156', (pf(ok2), '5-9-5-4 寫 27:%s、28:%s;5-9-4-3-d ② 寫 27+28+2+99:%s;照更正重分 %s(合計 %s)'
                                              % ('**30 - 3 = 27**' in sec, '**25 + 3 = 28**' in sec, '27 + 28 + 2 + 99' in secd, cc, sum(cc.values()) if isinstance(cc, dict) else None))),
            ('③ 【命中 598 / 不合 88 頁次】一個字不改', (pf('命中 598 / 不合 88 頁次' in sec and tot.get('命中合計') == 598 and tot.get('不合') == 88),
                                                '節內有那一串 %s;C910 落檔合計 命中 %s / 不合 %s' % ('命中 598 / 不合 88 頁次' in sec, tot.get('命中合計'), tot.get('不合')))),
            ('④ 三選一判逐字記著 ②指令/工具寫錯(處置是改工具)', (pf('三選一判:★②指令/工具寫錯' in sec and '不是規格錯' in sec and '也不是站上畫面錯' in sec),
                                                    '節內「三選一判:★②指令/工具寫錯」%s、「不是規格錯」%s、「也不是站上畫面錯」%s' % ('三選一判:★②指令/工具寫錯' in sec, '不是規格錯' in sec, '也不是站上畫面錯' in sec)))]


def seg10():
    clsp = os.path.join(TOOLS, '_c910_classify.py')
    base = frun(j130, clsp, R.SPEC)
    out = []
    c2 = box('s10a', '_c910_classify.py')
    s = R.rd(clsp)
    nl = '\r\n' if '\r\n' in s else '\n'
    s2 = s.replace((H_LOOP + H_LAB).replace('\n', nl), (H_LAB + H_LOOP).replace('\n', nl))
    R.wr(c2, s2)
    # 對照(不計道):只憑三種字面推的判準 —— C910 分堆落檔裡 Stitching / Assembly / Stockfitting 在 A 堆 ⇒ 推成「HINT_BOX 在前」;它不讀碼,破壞後照樣這樣推
    heap = json.loads(dc_show('DC/3_過程/C910_命中分堆.json') or '{}')
    lit = sorted(x['字面'] for x in (heap.get('堆') or {}).get('A', []) if x['字面'] in ('Stitching', 'Assembly', 'Stockfitting'))
    out.append(dao_need('① _c910_classify.py 複本把【落不落在 HINT_BOX】那一問挪到【是不是 <label>】之後 ⇒ 讀碼對不上 ⇒ 必紅',
                        'DC 工具 _c910_classify.py 複本:bucket() 裡兩問對調', base, frun(j130, c2, R.SPEC), [0], '兩問對調',
                        (s2 != s, '複本變了;(另記:只憑三種字面推的那一種判準,分堆落檔 A 堆裡的三種 = %s ⇒ 破壞後照推「HINT_BOX 在前」,咬不到)' % lit)))
    cleanup(os.path.dirname(c2))
    for name, how, old, new, idx in (('② 把 A 27 改掉(27 → 26)⇒ 必紅', '10_SPEC.md 複本 5-9-5-4 節內「30 - 3 = 27」→「30 - 3 = 26」', '**30 - 3 = 27**', '**30 - 3 = 26**', [1]),
                                     ('③ 【命中 598 / 不合 88 頁次】改一個字 ⇒ 必紅', '10_SPEC.md 複本 5-9-5-4 那一則更正裡 88 → 89(驗收欄抄的那一次不動)', '★★而【命中 598 / 不合 88 頁次】', '★★而【命中 598 / 不合 89 頁次】', [2]),
                                     ('④ 三選一判記成「改規格」⇒ 必須判不合', '10_SPEC.md 複本 5-9-5-4 節內「②指令/工具寫錯」→「①規格寫錯」', '三選一判:★②指令/工具寫錯', '三選一判:★①規格寫錯', [3])):
        sp = R.spec_copy_sec('s10' + str(idx[0]), r'5-9-5-4 ', old, new)
        out.append(dao_need(name, how, base, frun(j130, clsp, sp), idx, '%s → %s' % (old, new), (new in sec_text(sp, r'5-9-5-4 '), '節內已是「%s」' % new)))
        cleanup(sp)
    return out, '② 照更正重分:走被測那一支 bucket()(只把兩問對調)重分 DC 版本線 HEAD 的 C910 落檔命中字面'


# ───────────── 121 · SPEC §5-7(acc_032_recheck_b01.seg13;瀏覽器)─────────────
DERVAL = "         ' value=\"'+(col?fmtCol(val,z,col):fmt(val))+'\" '+"
DERFULL = "         ' data-full=\"'+(val===null||val===undefined?'':esc(String(val)))+'\"'+"
FULLCMP = "const r=parseFloat(f).toFixed(dp);"
PUTVAL = "  el.value = (v===null||v===undefined)?'—':fmtCol(v,z,c);\n"
PUTFULL = "  el.setAttribute('data-full', (v===null||v===undefined)?'':String(v));\n"


def seg01():
    import redrun_b01 as B01
    B1 = B01.B1
    t = R.tree('b13s01base')
    base = B01.ui(B1.seg13, t, 5981)
    cleanup(t)
    out = []
    out.append(need_base('① 讓五種格態任一種消失(例:待定義格改成灰底一般字)⇒ 那一種 0 格 ⇒ 必須判母體不成立、不算過;拿其他四種頂替 ⇒ 必須被抓到',
                         '要先五種都 > 0', base, [0]) or R.cant('①', '', '不該走到這裡'))
    nb = need_base('② 讓一格該顯「—」的無值格顯成 0 ⇒ 顯 0 的格 ≥ 1 ⇒ 必紅', '', base, [1])
    if nb:
        out.append(nb)
    else:
        # 第一趟只改 derInput() ⇒ 破壞後實得「顯 0 的 0 格」:載入後 recalc() 走 putVal() 把格面重寫成「—」(破壞沒造上去,不算不翻紅)⇒ putVal() 一起改
        t = R.tree('b13s01b')
        made = R.edit(os.path.join(t, 'ie_model_edit.html'), DERVAL,
                      "         ' value=\"'+((val===null||val===undefined)?'0':(col?fmtCol(val,z,col):fmt(val)))+'\" '+   // redrun:無值顯 0")
        R.edit(os.path.join(t, 'ie_model_edit.html'), PUTVAL, PUTVAL.replace("?'—':", "?'0':"))
        br = B01.ui(B1.seg13, t, 5982)
        g = br[0][1][2] if br[0] else ''
        n0 = int((re.search(r'顯 0 的:(\d+) 格', g) or [0, 0])[1])
        out.append(dao_need('② 讓一格該顯「—」的無值格顯成 0 ⇒ 顯 0 的格 ≥ 1 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html derInput() 與 putVal():值是 null / undefined 時格面顯 0(data-full 照舊空)',
                            base, br, [1], (made[0], made[1] + ' ⏎ putVal: ?\'—\': → ?\'0\':'), (n0 > 0, g)))
        cleanup(t)
    out.append(need_base('③ 把人數 / MP 改成 2 位、PPH / 效率改成 1 位、TCT 改成 0 位、數量拿掉千分位,任一 ⇒ 逐類比字面必紅', '要先 ③ 過', base, [2]) or R.cant('③', '', '不該走到這裡'))
    nb = need_base('④ 讓 data-full 存成取整後的值 ⇒ 完整精度那一層必紅', '', base, [3])
    if nb:
        out.append(nb)
        out.append(need_base('④ 判準改成拿完整精度比格面文字 ⇒ 0.16666666666666666 對 0.1667 冤枉系統 ⇒ 必須被抓到是判準錯', '', base, [3]))
    else:
        t = R.tree('b13s01c')
        made = R.edit(os.path.join(t, 'ie_model_edit.html'), DERFULL,
                      "         ' data-full=\"'+(val===null||val===undefined?'':esc(String(col?fmtCol(val,z,col):fmt(val))))+'\"'+   // redrun:data-full 存取整後的值")
        R.edit(os.path.join(t, 'ie_model_edit.html'), PUTFULL, PUTFULL.replace(':String(v));', ':fmtCol(v,z,c));   // redrun:data-full 存取整後的值'))
        out.append(R.dao('④ 讓 data-full 存成取整後的值 ⇒ 完整精度那一層必紅', 'HEAD 樹複本 ie_model_edit.html derInput() 與 putVal()(本頁寫 data-full 只有這兩處):data-full 改存格面那個取整後的字(fmt / fmtCol)',
                         base, B01.ui(B1.seg13, t, 5983), [3], made))
        cleanup(t)
        t = R.tree('b13s01d')
        assert B1.JS_STATES.count(FULLCMP) == 1
        with R.swap(B1, JS_STATES=B1.JS_STATES.replace(FULLCMP, 'const r=String(f);   /* redrun:完整精度直接比格面 */')):
            broken = B01.ui(B1.seg13, t, 5984)
        out.append(R.dao('④ 判準改成拿完整精度比格面文字 ⇒ 0.16666666666666666 對 0.1667 冤枉系統 ⇒ 必須被抓到是判準錯',
                         '量測函式複本(JS_STATES):data-full 不照格面小數位取整,直接拿完整精度那一串比格面文字(判準破壞)', base, broken, [3], FULLCMP + ' → const r=String(f);'))
        cleanup(t)
    return out, '量表 = acc_032_recheck_b01.seg13 原樣(redrun_b01.ui 起在 HEAD 樹複本,埠 5981~5984);③ 基線本身跑不了(PPH / 效率 / TCT / 數量在畫面 B 上是哪幾欄,驗收欄沒指名)'


# ───────────── 123 · SPEC §5-8(瀏覽器)─────────────
SEVEN = ('欄位標題', '按鈕', '對話框', '錯誤訊息', '分區名', '工序名', '機種名')
CJK = re.compile(r'[一-鿿]')


def j123(J):
    """驗收(照抄原文)C-997 五點。量的是 probe i18n(沙盒站 seed 庫 C879 標準樣本;editor 開 /ie-edit 裁斷段,AtlasI18n.setLang(zh / en / vi)後重整再量)。
    ① 表頭同一格上下三行、比順序 vi → en → zh:編輯頁表頭(thead tr.hdr2 th)每一格的行數;有三行的格 = 全部格才往下比順序,否則不合;
    ② 切 zh / en / vi 三次,七類(欄位標題 / 按鈕 / 對話框 / 錯誤訊息 / 分區名 / 工序名 / 機種名)逐類抽樣、逐字比:
       每一類取 zh 那一趟【含中文字】的樣本,同一位置 en 與 vi 那一趟逐字都 ≠ zh ⇒ 那一類換了;有一類樣本 0 ⇒ 量不到(跑不了);有一類沒換 ⇒ 不合;
       (錯誤訊息 = 不帶 model_id 開 /ie-edit 畫面上 #msg 那一句;對話框 = 叫這一頁鎖定鈕那一個對話框讀完按取消)
    ③ 重整之後 localStorage('ie_lang') 還是剛設的那一個(三種都要);
    ④ 對照組:使用者輸入的文字(部件 / 材料 / 備註格的值)三語逐字相同(樣本 > 0);
    ⑤ 畫面上不得出現 fail-loud 佔位 ⟪…⟫:三語編輯頁與錯誤訊息頁 ⟪ 出現 0 次(另記降級標示個數)。"""
    L = J.get('三語') or {}
    E = J.get('錯誤訊息頁(不帶 model_id)') or {}
    th = (L.get('zh') or {}).get('th_lines') or []
    n3 = sum(1 for x in th if len(x) == 3)
    ok1 = bool(th) and n3 == len(th) and all(L[l]['th_lines'][i] == [L['vi']['th_lines'][i][0], L['en']['th_lines'][i][0], L['zh']['th_lines'][i][0]]
                                              for l in ('zh',) for i in range(len(th)))
    cls = {}
    for k in SEVEN:
        def get(l):
            return [E.get(l, {}).get('msg')] if k == '錯誤訊息' else ((L.get(l) or {}).get('cls') or {}).get(k) or []
        zh, en, vi = get('zh'), get('en'), get('vi')
        idx = [i for i, s in enumerate(zh) if s and CJK.search(s) and i < len(en) and i < len(vi)]
        same = [[zh[i], en[i], vi[i]] for i in idx if en[i] == zh[i] or vi[i] == zh[i]]
        cls[k] = {'樣本': len(idx), '沒換': same[:4], '例': [[zh[i][:30], en[i][:30], vi[i][:30]] for i in idx[:2]]}
    v2 = F if any(c['沒換'] for c in cls.values()) else (X if any(c['樣本'] == 0 for c in cls.values()) else P)
    ls = {l: ((L.get(l) or {}).get('ls'), (L.get(l) or {}).get('lang')) for l in ('zh', 'en', 'vi')}
    us = [(L.get(l) or {}).get('user') or [] for l in ('zh', 'en', 'vi')]
    ph = {l: [(L.get(l) or {}).get('ph_n'), (E.get(l) or {}).get('body_ph')] for l in ('zh', 'en', 'vi')}
    fb = {l: (L.get(l) or {}).get('fb') for l in ('zh', 'en', 'vi')}
    return [('① 表頭同一格上下三行,比順序 vi → en → zh', (pf(ok1), '表頭 %d 格,三行的 %d 格;例 %s' % (len(th), n3, th[:3]))),
            ('② 七類逐類抽樣,字真的換了(逐字比)', (v2, cls)),
            ('③ localStorage(ie_lang) 重整之後還在', (pf(all(a == l and b == l for l, (a, b) in ls.items())), '(重整後 ie_lang, AtlasI18n.lang())%s' % ls)),
            ('④ 對照組:使用者輸入的文字切語言後逐字不變', (pf(bool(us[0]) and us[0] == us[1] == us[2]), '三語樣本 %s 筆;zh %s / en %s / vi %s' % (len(us[0]), us[0][:4], us[1][:4], us[2][:4]))),
            ('⑤ 無 vi 值降級顯示 zh 並標示,畫面上不得出現 ⟪key⟫ 佔位', (pf(all(a == 0 and b == 0 for a, b in ph.values())), '⟪ 出現次數(編輯頁, 錯誤訊息頁)%s;降級標示個數 %s' % (ph, fb)))]


USER_SEL = "#grid input.part,#grid input.rm,#grid input.cat"


def seg03():
    from redrun_b13_infra import i18n13
    base = frun(j123, i18n13('base')[2])
    out = []
    out.append(need_base('① 把表頭三行順序改成 zh → en → vi(三行都在)⇒ 比順序必紅;判準改成只看三行都在 ⇒ 必須被抓到', '要先表頭三行、順序 vi → en → zh', base, [0]) or R.cant('①', '', ''))
    out.append(need_base('② 讓七類裡任一類(例:錯誤訊息)切語言不換字 ⇒ 逐字比必紅;判準改成比長度 ⇒ 等長換字時判錯 ⇒ 必須被抓到', '要先七類都換', base, [1]) or R.cant('②', '', ''))
    m = lambda t: R.edit(os.path.join(t, 'ie_model_edit.html'), '<meta charset="utf-8">', '<meta charset="utf-8"><script>try{localStorage.removeItem(\'ie_lang\')}catch(e){}  /* redrun:重整就清掉 ie_lang */</script>')   # noqa: E731
    _, made, J = i18n13('lsclr', m)
    out.append(dao_need("③ 讓 localStorage('ie_lang') 重整後被清掉 ⇒ 必紅", "HEAD 樹複本 ie_model_edit.html <head> 第一支 script:localStorage.removeItem('ie_lang')",
                        base, frun(j123, J), [2], made, (any(((J.get('三語') or {}).get(l) or {}).get('ls') is None for l in ('en', 'vi')),
                                                         {l: ((J.get('三語') or {}).get(l) or {}).get('ls') for l in ('zh', 'en', 'vi')})))
    js = ("<script>setInterval(()=>{const l=AtlasI18n.lang(); if(l==='zh') return; document.querySelectorAll('%s').forEach(i=>{if(i.value&&!i.dataset.rr){i.value=i.value+'·'+l; i.dataset.rr='1';}})},200)"
          "  /* redrun:使用者輸入的文字跟著切語言變 */</script>\n</body>") % USER_SEL
    m = lambda t: R.edit(os.path.join(t, 'ie_model_edit.html'), '</body>', js)   # noqa: E731
    _, made, J = i18n13('user', m)
    vi = ((J.get('三語') or {}).get('vi') or {}).get('user') or []
    out.append(dao_need('④ 讓使用者輸入的文字或備註內容跟著切語言變 ⇒ 對照組逐字不同 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html 頁尾一段:非 zh 時部件 / 材料 / 備註格的值後面接「·語言」',
                        base, frun(j123, J), [3], made, (any(s.endswith('·vi') for s in vi), vi[:4])))
    m = lambda t: R.edit(os.path.join(t, 'atlas_i18n.js'), "'btn.save':      { zh: '儲存',     en: 'Save',     vi: 'Lưu' },",
                         "'btn.save':      { zh: '儲存',     en: 'Save',     vi: '' },   // redrun:vi 值清空")   # noqa: E731
    _, made, J = i18n13('viclr', m)
    ph = ((J.get('三語') or {}).get('vi') or {}).get('ph') or []
    out.append(dao_need('⑤ 把一個 vi 值(btn.save)清空且改成顯示 ⟪key⟫ 佔位 ⇒ 必紅;三語清空時判準仍綠 ⇒ 必須被抓到', 'HEAD 樹複本 atlas_i18n.js btn.save 的 vi 清空(t() 缺值回 ⟪btn.save⟫)',
                        base, frun(j123, J), [4], made, (any('btn.save' in s for s in ph), ph[:4])))
    return out, '基線 = probe i18n(seed 庫 C879 標準樣本 + HEAD 樹複本沙盒站;editor 裁斷段);② 工序名 三語逐字相同(seed 樣本沒有越文工序名)而且沒有降級標示'


# ───────────── 125 / 127 / 128 · SPEC §5-9-4 / §5-9-4-2 / §5-9-4-3-a(C-948 掃描器;瀏覽器)─────────────
SUB = {'roles': ['editor'], 'pages': ['/ie-list', '/models', '/login']}
WHY0 = '  function why(el) {\n'
WLROW = "    rec['白名單內'] = sum(1 for r in rows if r.get('white'))\n"
INJ_APPEND = '  document.body.appendChild(d);\n  const b = document.createElement(\'button\');\n'
INJ_RET = '  return !!document.getElementById(o.a) && !!document.getElementById(o.b);\n'
CTRL_SCAN = "    rows, _ = scan(pg, rule)\n    mine = [r for r in rows if r['text'] == CTRL_TEXT]\n"


def rows_of(S):
    return [r for v in (S.get('角色') or {}).values() for r in v.get('rows') or []]


def j125(S, weak=False):
    """驗收(照抄原文)C-997 五點。量的是 C-948 那一支掃描器(_c948_whitelist.py:同一支 JS_SCAN / walk / controls)在沙盒站上四角色走全部頁的落檔。
    ① 六類白名單逐類圈得出元素:被測那一支 JS_SCAN 每一頁回的 white 欄位依類別號(1~6)加總 ⇒ 六類都 > 0;
    ② 命中規則兩條各印各的數:掃描器落檔(角色彙總 / 合計)有沒有【長度那一條】與【字元那一條】分開的兩個數;
    ③ 出口:命中合計 = 0;
    ④ 活性:Jim 截圖那一整條藍底說明列(逐字兩句)注回 /ie-list ⇒ 同一支掃描器兩句都命中(另記黑名單那一版對它命中幾個詞);
       weak=True = 紅向 ④:改拿【判準拿掉兩條命中規則】那一版的命中判;
    ⑤ 排除型判準量盲區:每一頁次的落檔都有【白名單內】(被排除掉的元素數)那一個數。"""
    rows = rows_of(S)
    six = {str(k): 0 for k in range(1, 7)}
    for pg in (S.get('額外') or {}).get('六類', {}).values():
        for c in pg.values():
            for k, n in c.items():
                if isinstance(n, int):
                    six[k] += n
    keys = sorted({k for v in (S.get('角色') or {}).values() for k in v if k != 'rows'} | set((S.get('合計') or {}).keys()))
    sep = [k for k in keys if '長度' in k] and [k for k in keys if '字元' in k]
    tot = (S.get('合計') or {}).get('命中合計')
    jb = (S.get('額外') or {}).get('jimbar') or {}
    hit = jb.get('判準拿掉兩條命中規則(長度門檻 10^6、整句字元空)那一版命中' if weak else '白名單這一版命中') or []
    wl = [r.get('白名單內') for r in rows]
    return [('① 六類白名單逐類在被測頁面上圈得出元素(六類都 > 0)', (pf(all(v > 0 for v in six.values())), '六類(類別號: 元素數)%s;頁次 %d' % (six, len(rows)))),
            ('② 命中規則兩條各印各的數(長度 ≥ 8 · 含「→;=(【」整句)', (pf(bool(sep)), '掃描器落檔彙總欄 %s;分開的兩個數 %s' % (keys, sep or '沒有'))),
            ('③ 出口:命中 = 0', (pf(tot == 0), '命中合計 %s(%s)' % (tot, S.get('合計')))),
            ('④ 活性:Jim 截圖那一整條藍底說明列放回去 ⇒ 白名單這一版必須咬得到', (pf(len(hit) == 2), '%s兩句命中 %d 句 %s;黑名單那一版命中的詞 %s'
                                                               % ('判準拿掉兩條命中規則那一版:' if weak else '', len(hit), [h[:16] for h in hit], jb.get('黑名單那一版命中(5-9-0 ① 那張詞表)')))),
            ('⑤ 被排除掉的元素數要印出來', (pf(bool(rows) and all(isinstance(x, int) for x in wl)), '頁次 %d;有【白名單內】那一個數的 %d;合計 %s' % (len(rows), sum(isinstance(x, int) for x in wl), sum(x for x in wl if isinstance(x, int)))))]


def seg05():
    from redrun_b13_infra import scan13
    S0 = scan13('base')[2]
    base = frun(j125, S0)
    out = []
    for name, idx in (('① 把六類白名單任一類的選擇器寫錯 ⇒ 那一類 0 個 ⇒ 必紅(判成選擇器錯,不得判成那頁沒有)', [0]),
                      ('② 判準把兩條命中規則合成一個總數印 ⇒ 必須判不過', [1]),
                      ('③ 在被測頁面複本放一句長度 ≥ 8 的非六類文字,另放一句含「→」的整句 ⇒ 各自那一條的數 ≥ 1、出口 ≠ 0 ⇒ 必紅', [2])):
        out.append(need_base(name, '要先那一子項過', base, idx) or R.cant(name, '', ''))
    jb = (S0.get('額外') or {}).get('jimbar') or {}
    out.append(dao_need('④ 把 Jim 截圖那一整條藍底說明列放回去 ⇒ 必紅;白名單這一版咬不到 ⇒ 必須判改判準白改',
                        '同一趟(基線那一趟)/ie-list 注回那兩句之後,掃描器判準拿掉兩條命中規則(長度門檻 10^6、整句字元空)再掃一次 ⇒ 改拿那一版的命中判',
                        base, frun(j125, S0, True), [3], '長度門檻 8 → 10^6、整句字元 →;=(【 → 空', (jb.get('注進去的段數') == 2, '注進去 %s 段' % jb.get('注進去的段數'))))
    _, made, S = scan13('allex', {'scanner': [[WHY0, WHY0 + "    return '5 按鈕與連結<redrun 全排除>';\n", 1], [WLROW, '', 1]]}, SUB)
    rs = rows_of(S)
    out.append(dao_need('⑤ 讓排除那一步把所有元素都排除掉 ⇒ 剩下 0 ⇒ 被排除數沒印出來 ⇒ 必須判不過',
                        '掃描器複本:JS_SCAN why() 一律回第 5 類(全部排除)、walk() 拿掉【白名單內】那一行;editor × /ie-list、/models、/login',
                        base, frun(j125, S), [4], json.dumps(S.get('變體'), ensure_ascii=False)[:160],
                        (bool(rs) and (S.get('合計') or {}).get('命中合計') == 0 and not any('白名單內' in r for r in rs), '頁次 %d、命中合計 %s' % (len(rs), (S.get('合計') or {}).get('命中合計')))))
    return out, '基線 = C-948 掃描器(_c948_whitelist.py)在 HEAD 樹複本沙盒站(seed 庫)四角色各走全部頁(母體 _c885_page_scan 當場枚舉);① 第 4 類下拉選項 0 個;② 落檔只有命中合計一個數'


def seg07():
    from redrun_b13_infra import scan13
    d0 = scan13('base')[0]
    with R.swap(B2, BOX=d0):
        base = R.run(B2.seg01)
    out = []
    out.append(need_base('① 在任一頁的複本放回一句完整的說明句 ⇒ 該頁截圖看得到 ⇒ 必紅', '要先 ① 過', base, [0]) or R.cant('①', '', ''))
    for tag, how, rm in (('s07a', '只跑三個角色:沙盒落檔複本拿掉 viewer 那一輪的截圖', lambda f: os.path.basename(f).startswith('viewer_')),
                         ('s07b', '拿掉截圖只靠 DOM:沙盒落檔複本截圖全刪', lambda f: True)):
        d = box('scan_' + tag)
        if os.path.isdir(d):
            R.rmtree(d)
        shutil.copytree(d0, d)
        fs = glob.glob(os.path.join(d, 'b02_shots', '*.png'))
        gone = [f for f in fs if rm(f)]
        for f in gone:
            os.remove(f)
        with R.swap(B2, BOX=d):
            br = R.run(B2.seg01)
        out.append(dao_need('② 只跑三個角色(少一個)或拿掉截圖只靠 DOM ⇒ 必須判不過' + ('(少一個角色)' if tag == 's07a' else '(截圖全拿掉)'), how, base, br, [1],
                            '刪 %d 張' % len(gone), (len(gone) > 0, '刪 %d / %d 張' % (len(gone), len(fs)))))
        cleanup(d)
    out.append(need_base('③ 只在某一個角色才渲染的區塊放一句說明句 ⇒ 該角色那一輪必紅、其他角色照過', '要先四個角色 ① 都過', base, [0]) or R.cant('③', '', ''))
    return out, '量表 = acc_032_recheck_b02.seg01 原樣,只把它讀的落檔夾換成本批掃描基線那一趟(scan_base)'


def j128(S, scanner):
    """驗收(照抄原文)C-998 五點。量的是 C-948 掃描器每一頁次的對照組(walk() 裡 controls():陽性注 <div>、陰性注 <button>)。
    ① 頁次母體 = 23 頁 × 4 角色 = 92,而且每一頁次陽性與陰性兩個都有實得;
    ② 【量不到】= 0 頁次;
    ③ 陰性那一個證排除那一步不是死的:每一頁次 陰性(button 該被白名單排除)= 1;
    ④ 陽性那一個證 0 不是量不到:每一頁次 陽性(div 該命中)= 1;
    ⑤ 兩個對照組都走被測那一支掃描器:掃描器原始碼 controls() 裡判對照組用的是 scan(pg, rule)(同一支 JS_SCAN),沒有另寫一份。"""
    rows = rows_of(S)
    both = [r for r in rows if '陽性(div 該命中)' in (r.get('對照組') or {}) and '陰性(button 該被白名單排除)' in (r.get('對照組') or {})]
    neg = [r['url'] for r in rows if (r.get('對照組') or {}).get('陰性(button 該被白名單排除)') != 1]
    pos = [r['url'] for r in rows if (r.get('對照組') or {}).get('陽性(div 該命中)') != 1]
    s = R.rd(scanner).replace('\r\n', '\n')
    a = s.find('def controls(')
    b = s.find('\ndef ', a + 1)
    body = s[a:b] if a >= 0 else ''
    return [('① 頁次母體 = 23 × 4 = 92,每一頁次陽性與陰性兩個都有實得', (pf(len(rows) == 92 and len(both) == len(rows)), '頁次 %d(母體 %s 頁 × %d 角色);兩個都有實得 %d'
                                                                  % (len(rows), (S.get('母體') or {}).get('本支要走的頁'), len(S.get('角色') or {}), len(both)))),
            ('② 【量不到】= 0 頁次', (pf(bool(rows) and (S.get('合計') or {}).get('量不到') == 0), '合計 %s' % S.get('合計'))),
            ('③ 陰性:排除那一步不是死的(每一頁次 = 1)', (pf(bool(rows) and not neg), '陰性 ≠ 1 的頁次 %d %s' % (len(neg), neg[:5]))),
            ('④ 陽性:注進 <div> 的那一段字同一支掃描器撈得到(每一頁次 = 1)', (pf(bool(rows) and not pos), '陽性 ≠ 1 的頁次 %d %s' % (len(pos), pos[:5]))),
            ('⑤ 兩個對照組都走被測那一支掃描器', (pf('rows, _ = scan(pg, rule)' in body), 'controls() 裡 scan(pg, rule):%s' % ('rows, _ = scan(pg, rule)' in body)))]


def seg08():
    from redrun_b13_infra import scan13
    W948 = os.path.join(TOOLS, '_c948_whitelist.py')
    S0 = scan13('base')[2]
    base = frun(j128, S0, W948)
    out = []
    out.append(need_base('① 任一頁次只量陽性不量陰性(或反過來)⇒ 那一頁的數字必須判不算數;母體少一頁 / 一角色 ⇒ ≠ 92 ⇒ 必紅', '要先 ① 過', base, [0]) or R.cant('①', '', ''))
    sub = dict(SUB, hang=['/models'])
    _, made, S = scan13('hang', None, sub)
    hm = [r for r in rows_of(S) if r['url'] == '/models']
    out.append(dao_need('② 讓一頁打不開或逾時 ⇒ 量不到 ≥ 1 ⇒ 必紅', '瀏覽器攔下 /models 的請求直接中斷(頁打不開);掃描器原樣;editor × /ie-list、/models、/login',
                        base, frun(j128, S, W948), [1], 'route /models → abort', (bool(hm) and hm[0]['判'].startswith('★量不到'), [r['判'] for r in hm])))
    _, made, S = scan13('noex', {'scanner': [[WHY0, WHY0 + '    return null;   // redrun:排除六類那一步拿掉\n', 1]]}, SUB)
    rs = rows_of(S)
    out.append(dao_need('③ 把排除六類那一步拿掉 ⇒ 陰性那一段字必須從被排除變命中 ⇒ 不變 ⇒ 判那一步本來就沒在跑',
                        '掃描器複本:JS_SCAN why() 一律回 null(六類一個都不排除);editor × /ie-list、/models、/login',
                        base, frun(j128, S, W948), [2], json.dumps(S.get('變體'), ensure_ascii=False)[:160],
                        (bool(rs) and all((r.get('對照組') or {}).get('陰性(button 該被白名單排除)') == 0 for r in rs), [(r['url'], (r.get('對照組') or {}).get('陰性(button 該被白名單排除)')) for r in rs])))
    _, made, S = scan13('shadow', {'scanner': [[INJ_APPEND, "  const host = document.createElement('div'); document.body.appendChild(host); host.attachShadow({mode:'open'}).appendChild(d);   // redrun:注進 shadow DOM\n"
                                                             "  const b = document.createElement('button');\n", 1], [INJ_RET, '  return true;\n', 1]]}, SUB)
    rs = rows_of(S)
    out.append(dao_need('④ 注進 <div> 的那一段字掃描器撈不到(放進 shadow DOM)⇒ 陽性必紅', '掃描器複本:JS_INJECT 把陽性那個 <div> 掛進一個 shadow root(陰性照舊);editor × /ie-list、/models、/login',
                        base, frun(j128, S, W948), [3], json.dumps(S.get('變體'), ensure_ascii=False)[:160],
                        (bool(rs) and all((r.get('對照組') or {}).get('陽性(div 該命中)') == 0 for r in rs), [(r['url'], (r.get('對照組') or {}).get('陽性(div 該命中)')) for r in rs])))
    c2 = box('s08e', '_c948_whitelist.py')
    s = R.rd(W948)
    nl = '\r\n' if '\r\n' in s else '\n'
    new = ("    rows = [{'text': CTRL_TEXT, 'tag': 'DIV', 'hit': True}, {'text': CTRL_TEXT, 'tag': 'BUTTON', 'white': '5 按鈕與連結'}]   # redrun:另寫一份判斷邏輯\n"
           "    mine = [r for r in rows if r['text'] == CTRL_TEXT]\n")
    assert s.count(CTRL_SCAN.replace('\n', nl)) == 1
    R.wr(c2, s.replace(CTRL_SCAN.replace('\n', nl), new.replace('\n', nl)))
    out.append(dao_need('⑤ 對照組改用另寫的判斷邏輯 ⇒ 必須判不過(要走被測那一支掃描器)', 'DC 工具 _c948_whitelist.py 複本:controls() 不叫 scan(),自己寫死兩筆對照結果',
                        base, frun(j128, S0, c2), [4], 'controls():scan(pg, rule) → 寫死', ('scan(pg, rule)' not in R.rd(c2).split('def controls(')[1].split('\ndef ')[0], '複本 controls() 不叫 scan')))
    cleanup(os.path.dirname(c2))
    return out, '基線 = 第 5 段同一趟掃描(scan_base);②③④ 的破壞那幾趟只走 editor × /ie-list、/models、/login(子集;判準照原樣讀那一份落檔)'


SEGS = {1: (seg01, True), 3: (seg03, True), 5: (seg05, True), 7: (seg07, True), 8: (seg08, True), 2: (seg02, False), 4: (seg04, False), 6: (seg06, False), 9: (seg09, False), 10: (seg10, False)}

if __name__ == '__main__':
    sys.exit(R.main(13, SEGS, sys.argv[1:]))
