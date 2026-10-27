# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 11 批(第 151~165 條 / 共 225)判定。判法 = `判法_先寫死_20261027.md`(一字不改)。

讀量表落檔(`D:\\smartpn-station\\沙盒\\p225\\b11\\b11_*.json`,`tools\\pending_225_b11_probe.py` 三段 pure / ui / ui2),
逐條拆子項記 過 / 不合 / 跑不了 → 判定;寫 `第11批_結果.jsonl`;另跑量表自檢紅向(記憶體複本,不動任何檔)。
158 (a)(f)(g)(h)(i)(j)(m)(n) 判準行照抄「查 · 已實作退回」第 21 批 `acc_032_recheck_b21.py` 第 301 條那一段(資料換成本輪重跑的 base 落檔)。
151 子項照抄本線第 10 批第 149 條那一筆(同一份驗收節、同一棵沙盒樹;產品碼 4e71533 → HEAD 0 檔變,pure 段現量)。
用法:python tools/pending_225_b11.py [--show]
"""
import copy
import io
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DC = r'D:\smartpn-datacenter\DC'
OUTD = os.path.join(DC, '5_產出', '031_往來', '查狀態待查')
LIST = json.load(io.open(os.path.join(OUTD, '第11批_清單.json'), encoding='utf-8'))
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b11')
DAY = '2026-10-27'
P, F, X, N = '過', '不合', '跑不了', '沒跑(判定已定)'
GITHEAD = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
PRODHEAD = subprocess.run(['git', 'log', '-1', '--format=%h', '--', '.', ':!tools'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
LIVE0 = 'f07dd7e3384179f2'
GROUP = {151: 'G', 152: 'H', 153: 'I', 154: 'I', 155: 'I', 156: 'I', 157: 'I', 158: 'J',
         159: 'K', 160: 'K', 161: 'K', 162: 'K', 163: 'L', 164: 'M', 165: 'M'}
FIRST = {'G': 151, 'H': 152, 'I': 153, 'J': 158, 'K': 159, 'L': 163, 'M': 164}


def jl(p):
    return json.load(io.open(p, encoding='utf-8'))


def load():
    D = {k: jl(os.path.join(BOX, 'b11_%s.json' % k)) for k in ('pure', 'ui', 'ui2')}
    D['b21'] = jl(os.path.join(BOX, 'b11_from_b21_base.json'))
    return D


def pf(ok):
    return P if ok else F


def judge(D):
    pu, ui, u2, b21 = D['pure'], D['ui'], D['ui2'], D['b21']
    o = {}
    # ── G · 151(更新流程驗收與逾時 §四):驗收節 = 第 10 批 149 同一份 ──
    r149 = pu['151 引第 10 批 149']
    o['G'] = [(k, v[0], '引本線第 10 批第 149 條(同一份驗收節;同一棵沙盒樹 tree_4e71533,產品碼 4e71533 → HEAD 0 檔變):' + v[1])
              for k, v in r149['子項'].items()]
    # ── H · 152(§五 Jim 的五分鐘驗收步驟):第 4 步「完成後重整 → 右上角批次 = 新批次」──
    C = ui['152 / 164 (c) 右上角']
    nb = sum(1 for v in C.values() if v['右上角含「批」'])
    o['H'] = [
        ('第 4 步 完成後重整,右上角批次 = 新批次', pf(nb > 0),
         '沙盒站 manager 5 頁(%s)右上角字含「批」%d 頁 —— 右上角沒有批次可比(第 20 批 JS_CORNER 原樣;/ie-list 右上角字 %s)'
         % (' / '.join(C), nb, C.get('/ie-list', {}).get('右上角字'))),
        ('第 1~3、5~7 步', N, '第 2、3 步的畫面歷程第 10 批 upd / upd2 段已量(149 (b) 過、(c) 卡住包畫面停在「更新中:回滾」,見 151)')]
    # ── I · 153~157(舊系統封存與關閉入口 (1)):(j) 第 20 批 300 (j) 原樣 ──
    hit = pu['153~157 (j) CHANGE_LOG 標題列含 舊系統 / 129 封存']
    exe = [h for h in hit if '封存' in h[2] and '補編' not in h[2]]
    wl = pu['153~157 (j) 08_CHANGE_LOG 含「白名單」且含「新埠 / 5001」的行']
    o['I'] = [
        ('(j) 08_CHANGE_LOG.md 查得到這一筆', pf(len(exe) > 0 or wl > 0),
         '`3_過程\\08_CHANGE_LOG.md` + 封存 %d 份:標題含舊系統 / 129 封存的 %d 筆(%s),含「封存」而不是【補編】的 0 筆 —— C-1351 是修正單補編帳;含「白名單」且含新埠的行 %d'
         % (pu['153~157 (j) CHANGE_LOG 份數'], len(hit), ' / '.join(h[2].split(' · ')[0][3:] for h in hit), wl)),
        ('(a)~(i)', X, '封存包、封存說明、還原、129 的 5000 埠、防火牆、重開機都在 129 或共享上(不碰 129)')]
    # ── J · 158(舊系統遷移範圍與帳號 §六):第 21 批 301 判準行原樣 ──
    M = b21['301~305']
    a, f, g, h, i_, j, n_ = M['(a)'], M['(f)'], M['(g)'], M['(h)'], M['(i) 在的數 / 角色對的數'], M['(j)'], M['(n)']
    miss_rows = M['(a) 沒進的 header:原始工序列數']
    o['J'] = [
        ('(a) header 121 筆扣掉 1609 之後一筆不少', pf(a['應進而系統沒有的 header 數'] == 0),
         '原始撈回 %d 筆、1609 佔 %d ⇒ 應進 %d;系統 ob_header %d 筆;**應進而沒有 %d 筆**(原始 id %s,原始工序列數 %s)'
         % (a['原始撈回 header 數'], a['其中 1609'], a['應進新系統(121 扣 1609)'], a['系統 ob_header 數'],
            a['應進而系統沒有的 header 數'], a['應進而系統沒有的 header(原始 id)'], ' / '.join(str(miss_rows[str(x)]) for x in a['應進而系統沒有的 header(原始 id)']))),
        ('(f) 1609 那一款不在新系統、原始檔還在', pf(f['系統 ob_header 名稱含 1609'] == 0 and f['系統 model 名稱含 1609'] == 0 and f['原始撈回檔 1609 的 header 資料夾都在']),
         '系統 ob_header / model 名稱含 1609 各 %d / %d;原始撈回檔 %d 個 1609 header 資料夾都在 %s' % (f['系統 ob_header 名稱含 1609'], f['系統 model 名稱含 1609'], a['其中 1609'], f['原始撈回檔 1609 的 header 資料夾都在'])),
        ('(g) 鞋型名沒有 Target Output 尾巴、EOLR 進欄位', pf(g['ob_header 名稱含 Target Output'] == 0 and g['model 名稱含 Target Output'] == 0 and g['ob_header eolr 空'] == 0),
         '名稱含 Target Output:ob_header %d、model %d;ob_header eolr 空 %d(60 / 120 = %s)' % (g['ob_header 名稱含 Target Output'], g['model 名稱含 Target Output'], g['ob_header eolr 空'], g['ob_header eolr 分布'])),
        ('(h) 每個鞋型一個同名 Model、ART 全掛上、沒有 ART 掛兩個 Model', pf(h['沒有恰好一個同名 Model 的鞋型數'] == 0 and h['鞋型的 ART 沒掛在同名 Model 上的列數'] == 0 and h['ART 掛兩個以上 Model 的 ART 數'] == 0),
         '鞋型 %d 個、model %d 顆;沒有同名 Model %d、ART 沒掛在同名 Model %d 列、ART 掛兩個 Model %d' % (h['鞋型數(ob_header 不同名稱)'], h['model 數'], h['沒有恰好一個同名 Model 的鞋型數'], h['鞋型的 ART 沒掛在同名 Model 上的列數'], h['ART 掛兩個以上 Model 的 ART 數'])),
        ('(i) 15 個帳號都在、角色對得上', pf(i_ == [15, 15]), '修正單第四節 15 個帳號:**在 %d、角色對 %d**;系統帳號共 %d' % (i_[0], i_[1], M['(i) 系統帳號總數'])),
        ('(j) 指派關係一條不少', pf(j['系統少的條數'] == 0), '比 %d 個 header:原始指派 %d 條,**系統少 %d 條**、多 %d 條(有差的 header %d 個)'
         % (j['比的 header 數'], j['原始指派條數'], j['系統少的條數'], j['系統多的條數'], j['有差的 header 數'])),
        ('(m) 固定外移單位那三個帳號是 viewer、有密碼;全庫沒有免密碼帳號', pf(all(x[1] and x[2] and x[3] for x in M['(m) 序號 13~15 是 viewer 且有密碼'])),
         '表上第 13~15 個帳號 [在, viewer, 有密碼] = %s;全庫 password_hash 空 %d 個' % ([x[1:] for x in M['(m) 序號 13~15 是 viewer 且有密碼']], M['(m) 全庫 password_hash 空的帳號數'])),
        ('(n) epph 四欄沒進新系統任何欄位、原始檔保留', pf(all(x[2] == 0 for x in n_['名稱含 epph 的表 / 欄(表, 欄, 列數)']) and n_['原始 epph四欄_畫面原值.json 在']),
         '系統名稱含 epph 的只有 %s,列數 %s;原始 `epph四欄_畫面原值.json` 在 %s' % ([x[0] for x in n_['名稱含 epph 的表 / 欄(表, 欄, 列數)']], [x[2] for x in n_['名稱含 epph 的表 / 欄(表, 欄, 列數)']], n_['原始 epph四欄_畫面原值.json 在'])),
        ('(l) 全庫、全日誌掃不到舊系統密碼與取資料憑證', X, '判準指向的東西查不到:修正單規定舊系統密碼與取資料憑證一律不落檔,執行端沒有那幾個字串可掃(同第 21 批 301 (l))'),
        ('(b)(c)(d)(e)(k)', N, '(c) 第 21 批 api 段已量(312 格裡兩個都不等 214 格);本批由 (a)(i)(j)(m) 定')]
    # ── K · 159~162(表格對齊基準):/ie-list 五個頁簽 + /ie-edit 四段 ──
    AL = ui['159~162 對齊']
    L = {k: v for k, v in AL.items() if k.startswith('/ie-list')}
    tbad = sum(v['(a) 文字欄頭身不是都靠左'] for v in L.values())
    tn = sum(v['(a) 文字欄數'] for v in L.values())
    nbad = sum(v['(a) 數字欄頭身不是都靠右'] for v in L.values())
    nn = sum(v['(a) 數字欄數'] for v in L.values())
    hd = {}
    vd = {}
    for v in L.values():
        for k2, c in v['(a) 數字欄表頭對齊分布'].items():
            hd[k2] = hd.get(k2, 0) + c
        for k2, c in v['(a) 數字欄值對齊分布'].items():
            vd[k2] = vd.get(k2, 0) + c
    dn = sum(v['(c) 有「—」的數字欄'] for v in L.values())
    dbad = sum(v['(c) 「—」不是靠右的數字欄'] for v in L.values())
    tab_bad = sum(v['(b) 數字欄有數字格、不是 tabular-nums'] for v in L.values())
    E = AL.get('/ie-edit cutting', {})
    o['K'] = [
        ('(a) 表頭與其底下的值同向(文字欄頭身都靠左、數字欄頭身都靠右)', pf(tn + nn > 0 and tbad == 0 and nbad == 0),
         '沙盒站 manager /ie-list 五個頁簽:文字欄(季度 / 鞋名 / ART)%d 欄次裡頭身不是都靠左 %d(表頭置中、值靠左);數字欄 %d 欄次裡頭身不是都靠右 %d(表頭對齊 %s、值對齊 %s)'
         % (tn, tbad, nn, nbad, hd, vd)),
        ('(b) 數字欄個位對齊、小數點同一直線', N, '另記:/ie-list 有數字格的數字欄,font-variant-numeric 不是 tabular-nums 的 %d 欄次;值置中時小數點是否同線沒量' % tab_bad),
        ('(c) 「—」與數字一樣靠右', pf(dn > 0 and dbad == 0), '/ie-list 五個頁簽:有「—」的數字欄 %d 欄次,「—」不是靠右 %d(都置中)' % (dn, dbad)),
        ('(d) 勾選框、序號、插入 / 刪除鈕置中', P if E.get('(d) 操作欄數', 0) > 0 and E.get('(d) 操作欄頭身不是都置中', 1) == 0 else X,
         '/ie-edit 裁斷段:操作欄(序號)%s 欄,頭身不是都置中 %s;/ie-list 沒有操作欄' % (E.get('(d) 操作欄數'), E.get('(d) 操作欄頭身不是都置中'))),
        ('(e)(f)', N, '(e) 並排看;(f) number_consistency 改前備份 —— 判定由 (a)(c) 定')]
    # ── L · 163(頁簽位置 §二)──
    T = ui['163']
    t0 = T['(a)(d)(e) 開頁']
    b = T['(b) 捲到第 100 列(不足 100 列則捲到底)']
    w = [u2[k] for k in u2 if k.startswith('寬 ')]
    dmax = max(abs(x['(c) 捲前 / 捲 400 / 捲到最右'][i]['頁簽列left'] - x['(c) 捲前 / 捲 400 / 捲到最右'][0]['頁簽列left']) for x in w for i in (1, 2))
    gap = t0['選中頁簽下緣 − 表頭上緣']
    o['L'] = [
        ('(a) 頁簽列左緣與第一個變動欄切齊;固定區上方是空的', pf(t0['第一個變動欄左緣'] is not None and abs(t0['頁簽列左緣'] - t0['第一個變動欄左緣']) <= 1
                                                   and t0['固定區上方那一格的字'] == '' and t0['固定區上方那一格子節點數'] == 0),
         '寬 1600:頁簽列左緣 %s、第一個變動欄左緣 %s;固定區上方那一格字「%s」、子節點 %s' % (t0['頁簽列左緣'], t0['第一個變動欄左緣'], t0['固定區上方那一格的字'], t0['固定區上方那一格子節點數'])),
        ('(b) 捲到第 100 列,頁簽列還在畫面上', pf(T['列數'] >= 100 and b['scrollTop'] > 0 and b['在容器可見範圍內'] and b['該點最上層是頁簽']),
         '共 %d 列,捲到第 100 列(scrollTop %d):頁簽列 top %d、容器 %d~%d、該點最上層是頁簽 %s' % (T['列數'], b['scrollTop'], b['頁簽列top'], b['容器top'], b['容器bottom'], b['該點最上層是頁簽'])),
        ('(c) 變動欄區往右捲,頁簽列不動', pf(len(w) > 0 and all(x['(c) 容器真的捲了'] for x in w) and dmax <= 1),
         '寬 1600 時容器沒有橫向可捲(不算);寬 %s:容器真的捲了(scrollLeft %s),頁簽列左緣前後最大差 %.1f px(%s)'
         % (' / '.join(k[2:] for k in u2 if k.startswith('寬 ')), [x['(c) 捲前 / 捲 400 / 捲到最右'][2]['scrollLeft'] for x in w], dmax,
            [[y['頁簽列left'] for y in x['(c) 捲前 / 捲 400 / 捲到最右']] for x in w])),
        ('(d) 選中的頁簽與底下的表頭連成一塊;沒選中的較淡', pf(t0['選中頁簽底色'] == t0['表頭底色'] and gap is not None and abs(gap) <= 1
                                                   and all(c != t0['選中頁簽底色'] for c in t0['沒選中頁簽底色'])
                                                   and all(c != t0['選中頁簽字色'] for c in t0['沒選中頁簽字色'])),
         '選中頁簽底色 %s = 表頭底色 %s;選中頁簽下緣到表頭上緣 %s px;沒選中頁簽底色 %s、字色 %s(選中字色 %s)'
         % (t0['選中頁簽底色'], t0['表頭底色'], gap, sorted(set(t0['沒選中頁簽底色'])), sorted(set(t0['沒選中頁簽字色'])), t0['選中頁簽字色'])),
        ('(e) 五個頁簽的字都在一行', pf(t0['頁簽數'] == 5 and all(x == 1 for x in t0['每個頁簽的行數'])),
         '頁簽 %d 個(%s),每個的行數 %s' % (t0['頁簽數'], ' / '.join(t0['頁簽字']), t0['每個頁簽的行數'])),
        ('(f) 切換頁簽時列不動', pf(T['(f) 比的列數'] > 0 and all(T['(f) 切每個頁簽後列順序與開頁相同'].values())),
         '比前 %d 列:切每個頁簽後列順序與開頁相同 %s' % (T['(f) 比的列數'], T['(f) 切每個頁簽後列順序與開頁相同']))]
    # ── M · 164 / 165(驗收要在上線版上做)──
    nv = sum(1 for v in C.values() if v['右上角含「版本」或版本碼'])
    hh = ui['164 (c) 沙盒 /api/health']
    o['M'] = [
        ('(a) 每一批的驗收表上寫明 5140 第幾批 / 129 第幾批 / 差哪幾批 / 這一批 129 會不會有', pf(pu['164 / 165 (a) 驗收表數'] > 0 and pu['164 / 165 (a) 四項都寫的份數'] == pu['164 / 165 (a) 驗收表數']),
         '`5_產出\\更新包` 檔名含「驗收」的驗收表 %d 份(第 10 批 136 (a) 同一母體):四項都寫 %d 份;含 5140 第N批 %d、129 第N批 %d、差哪幾批 %d、129 會不會有 %d(另記:第 16 批 `驗收範圍.md` 標題寫「不給 129」)'
         % (pu['164 / 165 (a) 驗收表數'], pu['164 / 165 (a) 四項都寫的份數'], pu['164 / 165 (a) 含「5140 第N批」的份數'], pu['164 / 165 (a) 含「129 第N批」的份數'],
            pu['164 / 165 (a) 含「差哪幾批」的份數'], pu['164 / 165 (a) 含「129 會不會有」的份數'])),
        ('(c) 畫面右上角與健康頁的版本一致', pf(nv > 0 and nv == len(C)),
         '沙盒站 manager 5 頁右上角含版本字樣或版本碼 %d 頁;沙盒 /api/health version %s、release_version 「%s」、batch %s' % (nv, hh['version'], hh['release_version'], hh['batch'])),
        ('(b)(d)', N, '(b) 要比 129 上線的版本(不碰 129);(d) 判定已由 (a)(c) 定')]
    return o


def verdict(subs):
    if any(s[1] == F for s in subs):
        return '未實作'
    if any(s[1] == X for s in subs):
        return '規格缺'
    return '已實作'


def selfcheck(D):
    base = judge(D)
    res = []

    def flip(tag, mut, g, idx, want):
        d2 = copy.deepcopy(D)
        mut(d2)
        got = judge(d2)[g][idx][1]
        res.append((tag, g, base[g][idx][1], got, got == want))

    def r1(d):
        p = d['pure']
        p['164 / 165 (a) 四項都寫的份數'] = p['164 / 165 (a) 驗收表數']
    flip('R1 每份驗收表四項都寫', r1, 'M', 0, P)

    def r2(d):
        for v in d['ui']['152 / 164 (c) 右上角'].values():
            v['右上角含「版本」或版本碼'] = True
    flip('R2 每頁右上角都有版本', r2, 'M', 1, P)

    def r3(d):
        d['ui']['152 / 164 (c) 右上角']['/ie-list']['右上角含「批」'] = True
    flip('R3 右上角有批次', r3, 'H', 0, P)

    def r4(d):
        d['pure']['153~157 (j) CHANGE_LOG 標題列含 舊系統 / 129 封存'].append(['08_CHANGE_LOG.md', 1, '## C-9999 · 舊系統封存執行'])
    flip('R4 CHANGE_LOG 有封存執行那一筆', r4, 'I', 0, P)

    def r5(d):
        d['b21']['301~305']['(a)']['應進而系統沒有的 header 數'] = 0
    flip('R5 header 一筆不少', r5, 'J', 0, P)

    def r6(d):
        d['b21']['301~305']['(i) 在的數 / 角色對的數'] = [15, 15]
    flip('R6 15 個帳號都在', r6, 'J', 4, P)

    def r7(d):
        for k, v in d['ui']['159~162 對齊'].items():
            v['(a) 文字欄頭身不是都靠左'] = 0
            v['(a) 數字欄頭身不是都靠右'] = 0
    flip('R7 頭身都同向', r7, 'K', 0, P)

    def r8(d):
        for v in d['ui']['159~162 對齊'].values():
            v['(c) 「—」不是靠右的數字欄'] = 0
    flip('R8 「—」都靠右', r8, 'K', 2, P)

    def r9(d):
        d['ui']['163']['(a)(d)(e) 開頁']['頁簽列左緣'] += 30
    flip('R9 頁簽列左緣差 30 px', r9, 'L', 0, F)

    def r10(d):
        d['ui']['163']['(b) 捲到第 100 列(不足 100 列則捲到底)']['在容器可見範圍內'] = False
    flip('R10 捲到第 100 列頁簽不見', r10, 'L', 1, F)

    def r11(d):
        d['ui2']['寬 900']['(c) 捲前 / 捲 400 / 捲到最右'][1]['頁簽列left'] -= 50
    flip('R11 往右捲頁簽跟著動 50 px', r11, 'L', 2, F)

    def r12(d):
        d['ui']['163']['(a)(d)(e) 開頁']['選中頁簽底色'] = 'rgb(255, 255, 255)'
    flip('R12 選中頁簽底色與表頭不同', r12, 'L', 3, F)

    def r13(d):
        d['ui']['163']['(a)(d)(e) 開頁']['每個頁簽的行數'][3] = 2
    flip('R13 一個頁簽折行', r13, 'L', 4, F)

    def r14(d):
        d['ui']['163']['(f) 切每個頁簽後列順序與開頁相同']['eff'] = False
    flip('R14 切頁簽後列順序變', r14, 'L', 5, F)

    def r15(d):
        for x in d['ui2'].values():
            if isinstance(x, dict) and '(c) 容器真的捲了' in x:
                x['(c) 容器真的捲了'] = False
    flip('R15 容器沒有真的捲(空比對)', r15, 'L', 2, F)
    return res


def main():
    D = load()
    for k in ('pure', 'ui', 'ui2', 'b21'):
        assert D[k]['5140 開場']['station.db'][1] == LIVE0 and D[k]['5140 收尾']['station.db'][1] == LIVE0, k
    assert D['pure']['產品碼 4e71533(第 9、10 批沙盒樹)→ HEAD 有變的檔'] == [] and D['pure']['本工作樹產品碼未提交改動'] == []
    assert D['b21']['沙盒樹 vs HEAD 產品碼']['去掉行尾差仍不同數'] == 0 and D['b21']['沙盒樹 vs HEAD 產品碼']['沙盒樹沒有數'] == 0
    o = judge(D)
    sc = selfcheck(D)
    print('量表自檢紅向:')
    for t in sc:
        print('  %s ⇒ %s 組:基線 %s → 破壞後 %s %s' % (t[0], t[1], t[2], t[3], '有效' if t[4] else '★無效'))
    print('  有效 %d / %d' % (sum(1 for t in sc if t[4]), len(sc)))
    rows, tally = [], {}
    for it in LIST['items']:
        n = int(it['n'])
        g = GROUP[n]
        subs = o[g]
        v = verdict(subs)
        tally[v] = tally.get(v, 0) + 1
        rows.append({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '子項': {s[0]: [s[1], s[2]] for s in subs},
                     '同一份驗收節': None if n == FIRST[g] else '同 %d' % FIRST[g],
                     '量表落檔': '沙盒 p225\\b11\\b11_<pure|ui|ui2|from_b21_base>.json(tools\\pending_225_b11_probe.py)',
                     '自立驗收欄': False, 'HEAD': PRODHEAD, 'git HEAD': GITHEAD, '日期': DAY})
        print('%3d %-44s %s  %s' % (n, it['id'][-44:], v, ' / '.join(s[1] for s in subs)))
    print('合計', tally)
    if '--show' in sys.argv:
        for g in sorted(o):
            print('==', g)
            for s in o[g]:
                print('  ', s[1], s[0], '|', s[2])
        return 0
    p = os.path.join(OUTD, '第11批_結果.jsonl')
    if os.path.exists(p):
        os.remove(p)
    with io.open(p, 'a', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    io.open(os.path.join(BOX, 'selfcheck.json'), 'w', encoding='utf-8').write(json.dumps({'自檢': sc}, ensure_ascii=False, indent=1, default=str))
    print('落檔', p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
