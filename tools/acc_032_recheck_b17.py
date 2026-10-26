# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 17 批(第 241~255 條)判定工具。

判法:`5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md`(一字不改)。
輸入:`9_待刪\\032_recheck\\b17_{uiA,uiR,uiV,api6,q2}.json`(`tools\\acc_032_recheck_b17_probe.py`)
     ＋ 當場現撈:10_SPEC、2_指令\\01_IN / 02_OUT、3_過程\\指令歷史 / 回覆歷史 / 未解清單、DC 落檔與劇本證據截圖(現算 sha)、
       產品碼(HEAD)、DC git 版本線。
子項結果:過 / 不合 / 跑不了;同一條已有「不合」時,要另開大量畫面實驗才量得到的子項記「沒跑(判定已定)」(第 1 批前例)。
輸出:每條一段 append 進 `第17批_結果.jsonl`。用法:python tools/acc_032_recheck_b17.py [--dry]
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

DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
RESDIR = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
LIST = os.path.join(RESDIR, '第17批_清單.json')
JSONL = os.path.join(RESDIR, '第17批_結果.jsonl')
SPEC = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
TOOLS = os.path.join(DC, '3_過程', '工具')
SHOTS = os.path.join(DC, '3_過程', '劇本證據')
NOTRUN = '沒跑(判定已定)'
SEGS = ['cutting', 'stitching', 'assembly', 'stf']


def rd(p):
    return io.open(p, encoding='utf-8', newline='').read()


def J(name):
    return json.load(io.open(os.path.join(BOX, name), encoding='utf-8'))


def git(*a, cwd=ROOT):
    r = subprocess.run(['git'] + list(a), cwd=cwd, capture_output=True)
    return r.returncode, r.stdout.decode('utf-8', 'replace')


def dcgit(*a):
    return git(*a, cwd=r'D:\smartpn-datacenter')


def S(name, res, got):
    return {'項': name, '結果': res, 'got': got}


def fsha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()[:16]


UA, UR, UV, A6, Q2 = J('b17_uiA.json'), J('b17_uiR.json'), J('b17_uiV.json'), J('b17_api6.json'), J('b17_q2.json')
SP = rd(SPEC)
OUT2 = rd(os.path.join(DC, '2_指令', '02_OUT.md'))
OUT2A = rd(os.path.join(DC, '9_歸檔', 'autorun_已停用', '02_OUT_20261008整理前_全文.md'))
HIST = rd(os.path.join(DC, '3_過程', '回覆歷史.md'))
IN1 = rd(os.path.join(DC, '2_指令', '01_IN.md'))
INH = rd(os.path.join(DC, '3_過程', '指令歷史.md'))
UNSOLVED = rd(os.path.join(DC, '3_過程', '未解清單.md'))
ED = os.path.join(ROOT, 'ie_model_edit.html')
TOP = UA['頁首 四頁籤×三時點']
NEG = UA['頁首 陰性對照 .top z-index 壓回 5']
HEADS = UR['頁首 四角色×四頁']
ROLES = ['editor', 'manager', 'viewer', 'admin']


def sec(head, nxt, src=None):
    src = SP if src is None else src
    i = src.index(head)
    return src[i:src.index(nxt, i + len(head))]


def bottoms(d):
    return {sg: d[sg][-1] for sg in SEGS}


# ── 241 §49-10 ──────────────────────────────────────────────────────────────
def i241():
    b = open(ED, 'rb').read()
    sha, cr = hashlib.sha256(b).hexdigest()[:16], b.count(b'\r')
    dif = git('diff', 'HEAD', '--', 'ie_model_edit.html')[1]
    one = S('① ie_model_edit.html sha256[:16] = dcc792cc5eacfe05 且 CR 0 且 git diff HEAD 空', '過' if (sha == 'dcc792cc5eacfe05' and cr == 0 and not dif) else '不合',
            '今天 HEAD 那一份 sha256[:16] `%s`、%d bytes、CR %d、git diff HEAD 空 %s —— 49-10 回退之後,50-1(.top z-index 22)/ 50-3(--frz-w、.plabel sticky)/ 50-6(#floathead)都動過這支檔,49-10 本節沒標被取代'
            % (sha, len(b), cr, not dif))
    k = ('ztwrap', '真的捲')
    hits = {nm: [x for x in k if x in t] for nm, t in (('2_指令\\02_OUT.md', OUT2), ('9_歸檔\\autorun_已停用\\02_OUT_20261008整理前_全文.md', OUT2A), ('3_過程\\回覆歷史.md', HIST))}
    three = S('③ 02_OUT 那一則【要中樞裁 · .ztwrap 要不要真的捲】在檔', '過' if any(hits.values()) else '不合',
              '「ztwrap」「真的捲」兩個字面:今天 02_OUT / 10-08 整理前全文 / 回覆歷史(02_OUT 搬出去的都在這裡)命中 %s;回覆歷史 10-03 19:3x 那一則是「要你知道的」,講的是欄頭被切一半是捲動本身的性質,不是要中樞裁' % hits)
    return [one, S('② 49-9 量表重跑一趟(revert)12 條與 before 逐條相同', NOTRUN, '① 已不合(產品碼已不是刀前那一份)'),
            three, S('④ 49-6 ②-d 仍然不過', NOTRUN, '①③ 已不合;另:②-d 已被 49-11 作廢')]


# ── 242 §49-11 ──────────────────────────────────────────────────────────────
def i242():
    s = sec('### 49-11 ', '### 49-12 ')
    need = ['**7 → 10**', '**11.5**', '**127**', '**94**', '**80**', '**720**', '**L62~L67**']
    got = {k: (k in s) for k in need}
    cut = os.path.exists(os.path.join(TOOLS, '_c1259_cut_a.json'))
    one = S('① 四條路逐條都有現量的數字(甲 7→10 / 11.5;丁 127/94/80 / 720;乙丙指回 L62~L67)', '過' if all(got.values()) and cut else '不合',
            '49-11 那張表現撈:%s;甲的落檔 `3_過程\\工具\\_c1259_cut_a.json` 在 %s' % (got, cut))
    pend = {nm: [ln.strip()[:80] for ln in t.split('\n') if '②-d' in ln and '49-6' in ln]
            for nm, t in (('3_過程\\未解清單.md', UNSOLVED), ('00_未完事項.md', rd(os.path.join(DC, '00_未完事項.md'))),
                          ('00_現在狀態.md', rd(os.path.join(DC, '00_現在狀態.md'))), ('00_任務順序.md', rd(os.path.join(DC, '00_任務順序.md'))))}
    two = S('② 49-6 ②-d 在本節之後不得再被當成未完成項', '過' if not any(pend.values()) else '不合',
            '未解清單 / 未完事項 / 現在狀態 / 任務順序 裡同時寫「49-6」「②-d」的行:%s(00_未完事項 A11 那一個 ②-d 是 c007b 測試的子項,不是 49-6)' % pend)
    a02 = os.path.join(SHOTS, 'shots_20261003_C1262_第九則〇', 'A02_editor_cutting_bottom_viewport.png')
    q9 = '看 `A02_editor_cutting_bottom_viewport.png`' in SP
    three = S('③ 下一棒給 Jim 的那一批圖裡,裁斷頁【捲到底】那一張是 _viewport 那一張', '過' if (os.path.exists(a02) and q9) else '不合',
              '下一批圖(第九則〇,C-1262)`劇本證據\\shots_20261003_C1262_第九則〇\\A02_editor_cutting_bottom_viewport.png` 在 %s(sha256 前 16 `%s`);中樞第九則〇逐字「看 A02_editor_cutting_bottom_viewport.png」(第 50 部引文)在 %s'
              % (os.path.exists(a02), fsha(a02) if os.path.exists(a02) else None, q9))
    return [one, two, three]


# ── 243 §49-12(031 已抽:重跑,不沿用)────────────────────────────────────────
def i243():
    d1 = os.path.join(SHOTS, 'shots_20261003_C1260_reshot_第1趟')
    d3 = os.path.join(SHOTS, 'shots_20261003_C1260_reshot_第3趟')
    a = {f: fsha(os.path.join(d1, f)) for f in os.listdir(d1) if f.endswith('.png')}
    c = {f: fsha(os.path.join(d3, f)) for f in os.listdir(d3) if f.endswith('.png')}
    v1 = (a.get('44重截_步驟4_manager_駁回後審核記錄_viewport.png'), a.get('51重截_步驟4_manager_核准後審核記錄_viewport.png'))
    v3 = (c.get('44重截_步驟4_manager_駁回後審核記錄_viewport.png'), c.get('51重截_步驟4_manager_核准後審核記錄_viewport.png'))
    one = S('① 重截那兩張(_viewport)sha256 不同', '過' if (v1[0] and v1[1] and v1[0] != v1[1] and v3[0] != v3[1] and v1 == ('740dc6ceb2ffa020', '463c1b856cabb954')) else '不合',
            '今天現算:第 1 趟(49-12 那一刀)%s;第 3 趟(49-13 ⑤ 再重截)%s —— 第 1 趟與本節寫的 740dc6ce… / 463c1b85… 逐值相同' % (list(v1), list(v3)))
    R = json.load(io.open(os.path.join(TOOLS, '_c1260_reshot_out.json'), encoding='utf-8'))
    ok2 = ('駁回' in R['hist_text_reject'] and R['reason'] in R['hist_text_reject'] and '通過' in R['hist_text_approve'])
    two = S('② 兩張各自的 innerText 分別含【駁回】與【通過】,駁回那一張上駁回原因原文逐字在', '過' if ok2 and UV['49-14 ③ 駁回原因看得到']['原文在'] else '不合',
            '落檔 `_c1260_reshot_out.json`(只留第 3 趟;第 1 趟那一份被同名覆寫,DC git 也只有第 3 趟那一版 ac4d26cb):駁回頁 innerText 含【駁回】且含駁回原因原文 %s、核准頁含【通過】%s;'
            '今天沙盒同一頁(/ie/reviews 審核記錄,manager)重量:駁回原因原文在畫面上 %s' % ('駁回' in R['hist_text_reject'] and R['reason'] in R['hist_text_reject'], '通過' in R['hist_text_approve'], UV['49-14 ③ 駁回原因看得到']['原文在']))

    def pairs(m):
        scr = {}
        for f, h in m.items():
            scr.setdefault(re.sub(r'_(viewport|fullpage)\.png$', '', f), []).append(h)
        diff_same = sum(1 for i, x in enumerate(sorted(scr)) for y in sorted(scr)[i + 1:] if set(scr[x]) & set(scr[y]))
        same_scr = [k for k, v in scr.items() if len(v) == 2 and v[0] == v[1]]
        return diff_same, same_scr
    ds3, ss3 = pairs(c)
    geo = {x['screen']: (x['sh'], x['ch']) for x in R['shots_all']}
    ss_ok = all(k in geo and geo[k][0] <= geo[k][1] for k in ss3 if not k.startswith('_選別度'))
    ds1, ss1 = pairs(a)
    three = S('③ 不同畫面之間 sha 相同的對數 = 0;同一畫面那一對相同 ⇒ 必須同時量得出 scrollHeight <= clientHeight', '過' if (ds3 == 0 and ss_ok and ds1 == 0) else '不合',
              '今天現算第 3 趟 6 張:不同畫面相同 %d 對、同一畫面相同 %s;那兩個畫面落檔的 scrollHeight / clientHeight %s;第 1 趟 8 張:不同畫面相同 %d 對、同一畫面相同 %s(第 1 趟的 scrollHeight 落檔不在 —— 被第 3 趟覆寫;本節寫的 1000 <= 1000)'
              % (ds3, ss3, {k: geo.get(k) for k in ss3}, ds1, ss1))
    tall = R['tall']
    t3 = (c.get('_選別度_高頁_審核記錄全部_viewport.png'), c.get('_選別度_高頁_審核記錄全部_fullpage.png'))
    t1 = (a.get('_fp對照_高頁_全部_viewport.png'), a.get('_fp對照_高頁_全部_fullpage.png'))
    four = S('④ 選別度:scrollHeight > clientHeight 的畫面上兩張 sha 必須不同', '過' if (tall['geom']['sh'] > tall['geom']['ch'] and t3[0] != t3[1] and t1[0] != t1[1]) else '不合',
             '第 3 趟高頁 scrollHeight %d > clientHeight %d,今天現算兩張 %s;第 1 趟高頁兩張 %s(本節寫 11046 > 1000)' % (tall['geom']['sh'], tall['geom']['ch'], list(t3), list(t1)))
    old = set(v[:16] for v in R['old_shots'].values())
    hit = sorted(old & (set(a.values()) | set(c.values())))
    five = S('⑤ 選別度:舊 44 / 51 兩張的 sha 與本輪任何一張相同的 = 0', '過' if (old == {'50a99d9600198c7b'} and not hit) else '不合',
             '舊兩張 sha(落檔)%s;與今天現算第 1 趟 8 張 + 第 3 趟 6 張相同的 %s' % (sorted(old), hit))
    return [one, two, three, four, five]


# ── 244 §49-13 ──────────────────────────────────────────────────────────────
PAGES4 = ['/ie-edit', '/ie-list', '/models', '/ie/reviews']


def cell(role, pg):
    h = HEADS[role][pg]
    return h['who'] if h['who'].get('節點') else (h['whoami'] if h['whoami'].get('節點') else None)


def i244():
    t1 = {}
    for r in ROLES:
        for pg in PAGES4:
            x = cell(r, pg)
            t1['%s %s' % (r, pg)] = '無 #who / #whoami 節點' if x is None else (x['('] + x[')'] + x['（'] + x['）'] + x['_'] == 0 and not x['role字面'])
    n1 = sum(1 for v in t1.values() if v is True)
    one = S('① 四角色 × 四支頁 16 趟:那一格半形 / 全形括號、_、role 字面逐項 0 ⇒ 16 之 16', '過' if n1 == 16 else '不合',
            '今天沙盒真登入 16 趟:%d 之 16;/ie-edit 四趟頁首沒有 #who 也沒有 #whoami(50-4 拿掉了)⇒ 那一格字面找不到 —— 49-13 本節沒標被 50-4 取代;其餘 12 趟 %s' % (n1, {k: v for k, v in t1.items() if not k.endswith('/ie-edit')}))
    vis = {('%s %s' % (r, pg)): bool(cell(r, pg) and cell(r, pg)['可見']) for r in ROLES for pg in PAGES4}
    two = S('② 同一趟那一格人看得到 ⇒ 16 之 16', '過' if all(vis.values()) else '不合', '%d 之 16(/ie-edit 四趟沒有那一格)' % sum(vis.values()))
    txt = [cell(r, '/ie/reviews')['text'] for r in ROLES]
    three = S('③ 選別度:四個角色量到四個不同的字串', '過' if len(set(txt)) == 4 else '不合', '/ie/reviews #whoami 四角色:%s(另兩支 #who 也是四個不同)' % txt)
    neg = {r: HEADS[r]['49-13 ④ 陰性對照 #whoami 寫回帶 role'] for r in ROLES}
    flip = {r: (v['whoami']['（'] > 0 and len(v['whoami']['role字面']) > 0) for r, v in neg.items()}
    four = S('④ 陰性對照:#whoami 寫回帶 role 那一形 ⇒ ① 逐角色翻不過 4 之 4', '過' if all(flip.values()) else '不合', '只動瀏覽器那一份:%s' % {r: neg[r]['whoami']['text'] for r in ROLES})
    R = json.load(io.open(os.path.join(TOOLS, '_c1260_reshot_out.json'), encoding='utf-8'))
    j5 = [x for x in R['judges'] if x['k'] == 'J-49-13-⑤']
    five = S('⑤ 49-12 那兩張再重截一次,新兩張頁首 0 處 ( / （ / _ / role;49-4 ①②③ + 49-12【四】逐條重量', '過' if (j5 and j5[0]['v'] == '過' and os.path.isdir(os.path.join(SHOTS, 'shots_20261003_C1260_reshot_第3趟'))) else '不合',
             '第 3 趟落檔 J-49-13-⑤:%s;49-12【四】那五條今天現算見第 243 條' % (j5[0]['msg'] if j5 else None))
    return [one, two, three, four, five]


# ── 245 §49-14 ──────────────────────────────────────────────────────────────
K4 = ['已通過', '已駁回', '反審核(鈕)', '已撤回']


def i245():
    m = UV['49-14 ① ② ③']
    one = S('① manager · 審核記錄不篩 ⇒ 四顆逐顆 Range.getClientRects().length = 1 ⇒ 4 之 4', '過' if all(m.get(k, {}).get('行數') == [1] for k in K4) else '不合',
            '今天沙盒(母體:本輪走 API 造的 %d 列 —— 沙盒庫 ie_review 開場 0 筆;本節的 157 列是 10-03 5140 那一刻)逐顆 %s' % (m['列數'], {k: (m[k]['出現'], m[k]['行數']) for k in K4}))
    two = S('② 同一趟逐顆 scrollWidth <= clientWidth ⇒ 4 之 4', '過' if all(m[k]['溢出'] == 0 for k in K4) else '不合', {k: m[k]['溢出'] for k in K4})
    r3 = UV['49-14 ③ 駁回原因看得到']
    three = S('③ 表總寬 <= 容器寬、document 不長橫捲、駁回原因那一欄仍看得到原文', '過' if (m['表寬'] <= m['容器寬'] and not m['doc橫捲'] and r3['原文在'] and r3['寬'] > 0) else '不合',
              '表寬 %d / 容器 %d、doc 橫捲 %s、駁回原因原文在 %s(格寬 %d)' % (m['表寬'], m['容器寬'], m['doc橫捲'], r3['原文在'], r3['寬']))
    b = UV['49-14 ④⑤ 注入 white-space normal(兩條都改回)']
    four = S('④ 選別度:同一把尺在刀前那一版上必須量到 3 行(刀前落檔實得 3)', '跑不了',
             '刀前那一版與它的母體(10-03 5140 審核記錄 157 列、【動作】欄 55.8 px)今天查不到;今天把兩條 nowrap 都只在瀏覽器裡改回 normal ⇒ 四顆 %s 行(量得到壞,但不是 3)' % {k: b[k]['行數'] for k in K4})
    f = UV['49-14 ⑤ 只改 .st']
    fl = {k: f[k]['行數'] != [1] for k in K4}
    five = S('⑤ 陰性對照:把 .st 的 white-space 改回 normal ⇒ ① 四顆逐顆翻', '過' if all(fl.values()) else '不合',
             '只動瀏覽器那一份 `.st{white-space:normal}`:逐顆翻了沒有 %s —— 【反審核】是裸 button(本節【三】第 2 條自己寫明 .st 管不到它),它靠的是 `table.hist td button{white-space:nowrap}`,只改 .st 它不會翻;兩條都改回才四顆全翻(見 ④)' % fl)
    return [one, two, three, four, five]


# ── 246 §第50部(驗收欄 = 執行端自立)──────────────────────────────────────
def i246():
    bt = bottoms(TOP)
    out = []
    zr = {sg: [(p['topZ'], p['thTopZmax']) for p in TOP[sg]] for sg in SEGS}
    out.append(S('① .top 的 z-index 大於同一時點所有與它相交的 th', '過' if all(p['topZ'] > p['thTopZmax'] for sg in SEGS for p in TOP[sg]) else '不合', '四頁籤 × 三時點 (top z, 相交 th 最大 z):%s' % zr))
    b5 = {sg: bt[sg]['五顆命中'] for sg in SEGS}
    p5 = {sg: bt[sg]['五點命中'] for sg in SEGS}
    out.append(S('② 捲到底頁首五顆鈕 elementFromPoint 命中自己 20 之 20,頁首帶五個代表點 20 之 20', '過' if sum(b5.values()) == 20 and sum(p5.values()) == 20 else '不合', '五顆鈕 %s、五點 %s' % (b5, p5)))
    th = {sg: bt[sg]['thTop'] for sg in SEGS}
    out.append(S('③ 捲到底與頁首帶相交的 th = 0 顆', '過' if not any(th.values()) else '不合',
                 '捲到底與 .top 的 rect 相交的 th:%s —— 裁斷頁還有 11 顆(被 z-index 22 的頁首蓋在底下、人看不到,但本條量的是相交顆數,刀前 29、目標 0)' % th))
    g = UA['組頭 1600']['wraps']
    yin = [x for w in g for x in w['組'] if x['組'] == '印线/画线']
    g2 = UA['組頭 1100 補量']['wraps']
    yin2 = [x for w in g2 for x in w['組'] if x['組'] == '印线/画线']
    out.append(S('④ 拉到最右 印线/画线 組頭被凍結欄蓋 0 px、打它左 8 px 命中自己', '過' if yin and all(x['組頭被蓋px'] == 0 and x['打組頭左8px'] == '命中組頭自己' for x in yin) else '不合',
                 '1600 寬:%s(over %s —— 這一張在 1600 寬不會橫捲);補量 1100 寬(over %s、scrollLeft 推到最右):%s'
                 % ([(x['組頭被蓋px'], x['打組頭左8px']) for x in yin], [w['over'] for w in g], [w['over'] for w in g2], [(x['組頭被蓋px'], x['打組頭左8px']) for x in yin2])))
    others = sorted(set(x['組'] for w in g for x in w['組']) - {'印线/画线'})
    out.append(S('⑤ 其餘五組組頭(削皮 / 贴补强 / 涂边 / 热压 / 打磨)被蓋仍逐組 0 px', NOTRUN,
                 '③⑥ 已不合;另:重灌樣本 model 98 的裁斷表只有 %s 這一組,其餘四組這顆樣本沒有' % others))
    who = {sg: (p['who節點'], p['whoText']) for sg in SEGS for p in [TOP[sg][0]]}
    out.append(S('⑥ 四個分區 #who 的 textContent = 空字串(畫面上沒有「S7編輯」)', '過' if all(v[0] == 1 and v[1] == '' for v in who.values()) else '不合',
                 '四個分區 (#who 節點數, textContent):%s —— 50-4 把 #who 整個拿掉,驗收欄指名的 #who 字面找不到;畫面上沒有 display_name 那一半見 50-4 ①' % who))
    return out


# ── 247 §50-1 ───────────────────────────────────────────────────────────────
def i247():
    allp = [(sg, i, p) for sg in SEGS for i, p in enumerate(TOP[sg])]
    hit = sum(p['五顆命中'] for _, _, p in allp)
    bt = bottoms(TOP)
    one = S('① 頁首五顆鈕 elementFromPoint 打中心 ⇒ 命中自己 20 之 20', '過' if sum(bt[sg]['五顆命中'] for sg in SEGS) == 20 and hit == 60 else '不合',
            '捲到底四頁籤 %d 之 20;四頁籤 × 三時點 %d 之 60' % (sum(bt[sg]['五顆命中'] for sg in SEGS), hit))
    ph = sum(p['五點命中'] for _, _, p in allp)
    two = S('② 頁首帶五個代表點命中頁首自己 20/20', '過' if sum(bt[sg]['五點命中'] for sg in SEGS) == 20 and ph == 60 else '不合',
            '捲到底 %d/20;十二時點 %d/60' % (sum(bt[sg]['五點命中'] for sg in SEGS), ph))
    three = S('③ .top computed z-index 大於同一時點所有與它相交的 th', '過' if all(p['topZ'] > p['thTopZmax'] for _, _, p in allp) else '不合',
              '.top z %s;與它相交的 th 最大 z 逐時點 %s' % (sorted(set(p['topZ'] for _, _, p in allp)), [p['thTopZmax'] for _, _, p in allp]))
    ok4 = all(p['tabsZ'] == 21 and p['tabsZ'] > p['thTabsZmax'] and p['頁籤命中'] == 4 and p['頁籤數'] == 4 and p['topRectTop'] == 0 for _, _, p in allp)
    four = S('④ 49-6 ②-a/②-b/②-c 仍過:.tabs z 21 > th、四顆頁籤中心命中自己 4 之 4、頂欄 rect.top 逐點 0', '過' if ok4 else '不合',
             '十二時點:.tabs z %s、與頁籤相交 th 最大 z %s、頁籤命中 %s、頂欄 rect.top %s' % (sorted(set(p['tabsZ'] for _, _, p in allp)), sorted(set(p['thTabsZmax'] for _, _, p in allp)),
                                                                     sorted(set(p['頁籤命中'] for _, _, p in allp)), sorted(set(p['topRectTop'] for _, _, p in allp))))
    nb = sum(p['五顆命中'] for sg in SEGS for p in NEG[sg])
    np_ = sum(p['五點命中'] for sg in SEGS for p in NEG[sg])
    det = {sg: [(p['scrollY'], p['五顆命中'], p['五點命中']) for p in NEG[sg]] for sg in SEGS}
    five = S('⑤ 陰性對照:.top 的 z-index 壓回 5 ⇒ ① 與 ② 翻回不過', '過' if nb < 60 and np_ < 60 and all(p['topZ'] == 5 for sg in SEGS for p in NEG[sg]) else '不合',
             '只動瀏覽器那一份,十二時點:五顆鈕 %d 之 60、五點 %d/60(不再全中);逐點 (scrollY, 五顆, 五點):%s' % (nb, np_, det))
    return [one, two, three, four, five]


# ── 248 §50-4 ───────────────────────────────────────────────────────────────
def i248():
    one_ = {r: HEADS[r]['/ie-edit']['頁首innerText含display_name'] for r in ROLES}
    one = S('① 四個角色 /ie-edit 頁首整條 innerText 找不到 display_name(display_name 從 /api/me 現拿)4 之 4', '過' if all(v is False for v in one_.values()) else '不合',
            '頁首 .top innerText 含自己的 display_name:%s;display_name %s' % (one_, {r: HEADS[r]['display_name'] for r in ROLES}))
    two_ = {r: bool(HEADS[r]['/ie-list']['who'].get('節點') and HEADS[r]['/ie-list']['who']['可見'] and HEADS[r]['display_name'] in HEADS[r]['/ie-list']['who']['text']) for r in ROLES}
    two = S('② 選別度:同一趟 /ie-list 上 #who 仍然看得到 display_name 4 之 4', '過' if all(two_.values()) else '不合', two_)
    r5 = [x for x in Q2['R9-5a 那幾行'] if '[綠] R9-5a' in x]
    three = S('③ test_q2_five.py 那一條仍然量得到(R9-5a 過)', '過' if r5 else '不合',
              '產品樹 `flask_backend\\tests\\test_q2_five.py` 原樣跑(自建暫存庫與站,TEMP 指沙盒):%s;整支 rc %s(其餘條的紅不屬本節)' % (r5[0].strip()[:120] if r5 else Q2['R9-5a 那幾行'], Q2['rc']))
    four_ = {r: HEADS[r]['50-4 ④ 陰性對照 #who 寫回']['頁首innerText含display_name'] for r in ROLES}
    four = S('④ 陰性對照:把 #who 那一行寫回去 ⇒ ① 翻回不過', '過' if all(v is True for v in four_.values()) else '不合', '只動瀏覽器那一份:四角色頁首 innerText 含 display_name %s' % four_)
    return [one, two, three, four]


# ── 249 §50-6 ───────────────────────────────────────────────────────────────
def fh_rows(k):
    return UA['浮動欄頭'][k]['steps']


def i249():
    out = []
    w1, w2 = UA['戊 x auto / y clip'], UA['戊 選別度 x clip / y clip']
    out.append(S('一 ①② 戊:宣告 overflow-y:clip(x auto)computed 仍 hidden;選別度 x 也 clip ⇒ clip', '過' if (w1['overflowY'] == 'hidden' and w2['overflowY'] == 'clip') else '不合', '%s / %s' % (w1, w2)))
    c0, c1 = UA['丙′ 對照組(不注入)'], UA['丙′ 注入 .ztwrap overflow visible']
    C2 = J('b17_c2.json')
    d0, d1 = C2['1100 丙′ 對照組(不注入)'], C2['1100 丙′ 注入 .ztwrap overflow visible']
    out.append(S('二 ① 丙′:凍結欄【名稱】橫捲散度 > 100 px(對照組 ≤ 1 px)', '過' if (max(c1['名稱散度'], d1['名稱散度']) > 100 and c0['名稱散度'] <= 1) else '不合',
                 '1600 寬:注入 %s px(doc 寬 %d / 視窗 %d —— 樣本裁斷表在 1600 寬不橫捲,量不到)、對照組 %s px;補量 1100 寬(那一張會橫捲):注入 %s px(doc 寬 %d / %d、整頁捲到 %s)、對照組 %s px —— 本節實得 601.5'
                 % (c1['名稱散度'], c1['docScrollW'], c1['clientW'], c0['名稱散度'], d1['名稱散度'], d1['docScrollW'], d1['clientW'], max(p['docX'] for p in d1['pts']), d0['名稱散度'])))
    c1 = d1 if d1['名稱散度'] > c1['名稱散度'] else c1
    out.append(S('二 ② 丙′:資料格被擋的攔截者裡找得到 TH. 開頭的', NOTRUN, '四① 已不合'))
    vic = {n: sum(1 for s in fh_rows('長表 %d 列' % n) if s.get('受害')) for n in (3, 10, 30)}
    stick = {n: sum(1 for s in fh_rows('長表 %d 列' % n) if s.get('本尊黏住')) for n in (3, 10, 30)}
    out.append(S('三 ① 受害次數隨列數單調不減;② 本尊 thead 黏住逐列恆 0', '過' if (vic[3] <= vic[10] <= vic[30] and not any(stick.values())) else '不合',
                 '瀏覽器端 cloneNode 長表(每 40 px 一步):受害 %s、本尊黏住 %s' % (vic, stick)))
    hm = {sg: UA['浮動欄頭']['harm ' + sg] for sg in ('stitching', 'assembly', 'stf')}
    out.append(S('四 ① stitching / assembly / stf 三頁整頁 maxScrollY 逐頁 0', '過' if all(v['maxScrollY'] == 0 for v in hm.values()) else '不合',
                 '今天沙盒樣本 model 98:%s —— 本節自己寫【哪一天它們不再成立(資料變多),本節自動過期】' % {k: v['maxScrollY'] for k, v in hm.items()}))
    hs = [h for v in list(hm.values()) + [UA['浮動欄頭']['harm cutting']] for h in v['表高']]
    out.append(S('四 ② 每一張表的內容高逐值 < 視窗高 1000', '過' if all(h < 1000 for h in hs) else '不合', '四頁籤各表高 %s' % hs))
    out.append(S('五 ①②③ 三個節標題出現次數 / 那一句只在 49-11·50-2 / (d)(e) 落地', NOTRUN, '四① 已不合'))
    L30 = fh_rows('長表 30 列')

    def want(s):
        return s['cross'] >= 0 and s.get('visRows', 0) > 0
    st1 = [s for s in L30 if want(s)]
    ok1 = [s for s in st1 if s['fhDisp'] != 'none' and abs(s['fhTop'] - s['exp']) <= 2.5]
    out.append(S('六 ① 黏住(長表 30 列,七 更正後口徑 band − shift ±2.5)幾之幾全中', '過' if st1 and len(ok1) == len(st1) else '不合', '%d 之 %d' % (len(ok1), len(st1))))
    ok2 = all((s['fhSrc'] == str(s['cross'])) if s['cross'] >= 0 else (s['fhDisp'] == 'none') for s in L30)
    out.append(S('六 ② 跟著走:#floathead 的 data-src-i 與當前跨越那一張逐步相同;沒有跨越時 display:none', '過' if ok2 else '不合',
                 '長表 30 列 %d 步逐步 %s' % (len(L30), ok2)))
    worst = max([s.get('欄最差px', 0) or 0 for s in L30 + fh_rows('短表')])
    out.append(S('六 ③ 欄名對得上:複本每一欄 rect.left / width 與本尊逐欄差 ≤ 1.5 px', '過' if worst <= 1.5 else '不合', '長表 + 短表顯示的每一步,最差 %s px' % worst))
    K = fh_rows('長表 30 列 拿掉 #floathead')
    same = len(K) == len(L30) and all(a['格命中'] == b['格命中'] and a['格'] == b['格'] for a, b in zip(L30, K))
    fint = sum(s['攔截floathead'] for s in L30 + fh_rows('短表'))
    out.append(S('六 ④ 49-3 條 1 那把尺刀前刀後逐步相同,攔截者裡 #floathead 0 次', '過' if same and fint == 0 else '不合',
                 '有 / 拿掉 #floathead 兩趟(長表 30 列)資料格命中逐步相同 %s;攔截者 #floathead %d 次' % (same, fint)))
    out.append(S('六 ⑤ 既有四條不破(50-1 / 49-6 ②-a②-b / 47-12【二】② / 50-3)', NOTRUN, '四① 已不合;50-1、49-6 見第 247 條,47-12 散度見二①對照組'))
    k1 = [s for s in K if want(s)]
    out.append(S('六 ⑥ 陰性對照:拿掉 #floathead ⇒ ①②③ 翻回不過', '過' if all(s['fhDisp'] == '無節點' for s in K) and k1 else '不合', '拿掉之後 %d 步需要浮動欄頭的,0 步有' % len(k1)))
    out.append(S('六 ⑦ 一二兩條排除重量得出來', '過' if (w1['overflowY'] == 'hidden' and c1['名稱散度'] > 100) else '不合', '戊 %s;丙′ 散度 %s' % (w1['overflowY'], c1['名稱散度'])))
    SH = fh_rows('短表')
    st8 = [s for s in SH if want(s)]
    ok8 = [s for s in st8 if s['fhDisp'] != 'none' and abs(s['fhTop'] - s['exp']) <= 2.5]
    out.append(S('七 ⑧ 短表(這顆庫真正的列數)逐步捲:看得到資料列的每一步 #floathead 顯示且 rect.top = band − shift ±2.5', '過' if st8 and len(ok8) == len(st8) else '不合', '%d 之 %d' % (len(ok8), len(st8))))
    n9 = sum(1 for s in st8 if s.get('shift', 0) > 0)
    out.append(S('七 ⑨ shift > 0 的步數 > 0', '過' if n9 > 0 else '不合', '%d 步' % n9))
    s10 = [s for s in SH if s['y'] in (120, 153)]
    out.append(S('七 ⑩ _c1280_harm 那兩步(scrollY 120 / 153)逐步都有浮動欄頭', '過' if len(s10) >= 2 and all(s['fhDisp'] != 'none' for s in s10) else '不合',
                 '%s(樣本換成 model 98,那兩個 scrollY 落在表 %s)' % ([(s['y'], s['fhDisp']) for s in s10], [s['cross'] for s in s10])))
    return out


# ── 250 §51-1(031 已抽:重跑)──────────────────────────────────────────────
LOCKW = re.compile(r'^\W*(設為鎖定版|解鎖|鎖定)\W*$')


def i250():
    cnt = {}
    for r in ('manager', 'admin'):
        lk = HEADS[r]['51-1 鎖定節點']
        for pg in ('/ie-list', '/ie-list 右鍵', '/ie-edit', '/ie/<id>/detail'):
            v = lk[pg]
            vs = [t for t in (v.get('看得到的字') or []) if LOCKW.match(t.replace('🔒', '').replace('🔓', '').strip()) or '設為鎖定版' in t]
            cnt['%s %s' % (r, pg)] = len(vs)
    one = S('① manager / admin 各登一次,/ie-list(含右鍵)/ /ie-edit / /ie/<id>/detail 逐頁【設為鎖定版】/【解鎖】/ 右鍵【鎖定】/【解鎖】看得到的節點 = 0', '過' if not any(cnt.values()) else '不合',
            '%s;manager 右鍵選單的字 %s;detail 頁看得到的含「鎖定」字只有「鎖定版歷史」(不是鈕)' % (cnt, HEADS['manager']['51-1 鎖定節點'].get('/ie-list 右鍵選單字')))
    b = UV['51-1 manager 核准後 /ie-edit']
    two = S('② manager 核准一筆送審之後,那一版畫面上是鎖定版', '過' if b['已核准鎖定'] >= 1 else '不合',
            '沙盒走 API:editor 送審 → manager 核准(%s)⇒ manager 真畫面 /ie-edit 橫幅 %s;庫 model_ie_stage_approved %s' % (UV['造審核記錄']['3 通過'], b['banner'], UV['庫 通過後']['approved 列']))
    return [one, two]


# ── 251 §51-2 ───────────────────────────────────────────────────────────────
def i251():
    h = '## 2026-10-05 11:1x · 要你決定的 · C-1291'
    body = HIST[HIST.index(h):HIST.index('\n## ', HIST.index(h) + len(h))] if h in HIST else ''
    need = ['版本掛在型體上', '鎖定掛在型體加 EOLR 上', 'ART 另外一張表', '得動三張表', '第八條']
    got = {k: (k in body) for k in need}
    one = S('① 02_OUT 那一則(條 8)已寫明現況與要改哪些表', '過' if body and all(got.values()) else '不合',
            '那一則(C-1291,10-05 11:1x「要你決定的」)今天在 `3_過程\\回覆歷史.md`(10-05 中樞第十二則裁完後從 02_OUT 搬過去);現況與三張表逐句現撈 %s' % got)
    two = S('② 中樞裁完那一圈照裁定量(51-2a~51-2d)', '不合',
            '中樞已裁(51-2a);照裁定量:51-2d ①【此 Model 另有 N 個 ART 共用這份 IE】那一行今天產品碼與畫面都沒有(見第 254 條)、51-2b ③ IE 總表上同一個 Model 的兩個 ART 只有一行(見第 253 條)')
    return [one, two]


# ── 252 §51-2a ──────────────────────────────────────────────────────────────
def i252():
    s = sec('### 51-2a ', '### 51-2b ')
    qt = [ln[2:].strip() for ln in s.split('★★【驗收】')[0].split('**中樞裁定★逐字**')[1].split('\n') if ln.startswith('> ') and ln[2:].strip()]
    blk = INH[INH.index('# 2026-10-05 · 中樞【第十二則·定稿】'):]
    blk = blk[:blk.index('然後照修正單其餘條目做完。') + len('然後照修正單其餘條目做完。')]
    src = [ln.strip() for ln in blk.split('\n') if ln.strip()]
    pos = [src.index(x) if x in src else -1 for x in qt]
    in01 = '照現況結構做' in IN1
    one = S('① 本節引文與 01_IN【第十二則】【一】逐字相同(前言 1 行 + bullet 5 行)', '過' if (len(qt) == 6 and -1 not in pos) else '不合',
            '本節引文 %d 行;今天 01_IN 已沒有第十二則(含 %s)—— C-1294 把它逐字搬進 `3_過程\\指令歷史.md`【塊 F】;與那一份逐行比:找得到 %d 之 %d' % (len(qt), in01, sum(1 for p in pos if p >= 0), len(qt)))
    rc, old = dcgit('show', '2c37ff46:DC/1_規格/M1_IE/10_SPEC.md')
    res = {}
    for h, n in (('### 51-2 ', '### 51-3 '), ('### 51-10 ', None)):
        def cut(t):
            i = t.index(h)
            if n:
                nx = t.find('### 51-2a ', i)
                nx = nx if nx > 0 else t.index(n, i)
            else:
                m = re.search(r'\n#{1,3} ', t[i + 5:])
                nx = i + 5 + m.start() if m else len(t)
            return [x.rstrip('\r') for x in t[i:nx].rstrip().split('\n')]
        a, b = cut(old), cut(SP)
        lost = [x for x in a if x not in b]
        res[h.strip()] = (len(a), len(lost))
    two = S('② 51-2 與 51-10 與版本線上一版逐行相同(原文一個字都沒刪)', '過' if rc == 0 and all(v[1] == 0 for v in res.values()) else '不合',
            '上一版 = DC git `2c37ff46`(C-1291,51-2a 落地前一版);(上一版行數, 今天找不到的行):%s' % res)
    three = S('③ 51-2b ~ 51-2d 三節都在本檔查得到', '過' if all(('### 51-2%s ' % c) in SP for c in 'bcd') else '不合', {c: ('### 51-2%s ' % c) in SP for c in 'bcd'})
    return [one, two, three]


# ── 253 §51-2b ──────────────────────────────────────────────────────────────
def i253():
    t10 = sec('### 51-10 ', '★★⇒ ★★**現行結構的唯一值')
    import sqlite3
    c = sqlite3.connect('file:%s?mode=ro' % r'D:/smartpn-station/station.db', uri=True)
    cols = {t: [r[1] for r in c.execute('PRAGMA table_info(%s)' % t)] for t in ('model_ie_stage', 'ob_articles', 'model_ie_process', 'model_ie_row_actual', 'model_ie_post_value')}
    c.close()
    ref = {}
    for t in ('model_ie_stage', 'ob_articles'):
        ln = [x for x in t10.split('\n') if x.startswith('| `%s` |' % t)][0]
        ref[t] = re.findall(r'`([a-z_]+)`', ln.split('|')[2])
    one = S('① PRAGMA table_info(model_ie_stage) / (ob_articles) 刀前刀後逐欄相同', '過' if all(ref[t] == cols[t] for t in ref) else '不合',
            '刀前 = 51-10 那張表(本圈現撈 5140 那一刻)%s;今天 5140 唯讀現撈 %s' % (ref, {t: cols[t] for t in ref}))
    fam = {t: ('art' in v) for t, v in cols.items() if t.startswith('model_ie_') and t != 'model_ie_stage'}
    two = S('② 同一個 Model 下 N 個 ART,IE 格值在庫裡只有 1 份(反面:model_ie_cell 那一族列數刀前刀後相同)', NOTRUN,
            '③ 已不合;另:IE 格值那幾張(%s)今天沒有 art 欄 = %s(結構上一份);【刀前刀後列數】要的刀前那一刻列數沒落檔' % (sorted(fam), not any(fam.values())))
    b = UR['51-2b']
    three = S('③ 真畫面:從兩個不同 ART 那一行各進一次編輯頁,同一格的值逐格相同', '不合' if b.get('ie-list 該 model 的 tr.mrow 數') == 1 else ('過' if b.get('兩次同一格逐格相同') else '不合'),
              '沙盒 IE 總表(/ie-list)上底下有 2 個 ART 的 model %s:那一顆只有 %s 行(ART 格裡 %s 個 ART 擠在同一行)⇒【兩個不同 ART 那一行】今天畫面上沒有;那一行雙擊進去 %s'
              % (UR['兩個 ART 的 model'], b.get('ie-list 該 model 的 tr.mrow 數'), b.get('ie-list 該 model 的 ART 格'), b.get('逐列進編輯頁')))
    return [one, two, three]


# ── 254 §51-2d ──────────────────────────────────────────────────────────────
def i254():
    r = UR['51-2d']
    code = 0
    for dp, dn, fs in os.walk(ROOT):
        if any(x in dp for x in ('.git', 'tools', 'data', 'tests', 'node_modules', '__pycache__')):
            continue
        for f in fs:
            if f.endswith(('.html', '.js', '.py')):
                try:
                    code += rd(os.path.join(dp, f)).count('共用這份')
                except Exception:
                    pass
    one = S('① editor 進底下有 2 個 ART 的 Model 編輯頁 ⇒ 看得到那一行、逐字相同、N = 1', '過' if r.get('兩個 ART 的 model 編輯頁 含「共用這份 IE」', 0) >= 1 else '不合',
            '沙盒 model %s(2 個 ART)編輯頁 innerText 含「共用這份 IE」%s 處、含「另有」%s 處;產品碼(HEAD,排除 tools / tests / data)含「共用這份」%d 處'
            % (UR['兩個 ART 的 model'], r.get('兩個 ART 的 model 編輯頁 含「共用這份 IE」'), r.get('兩個 ART 的 model 編輯頁 含「另有」'), code))
    two = S('② 只有 1 個 ART 的 Model ⇒ 那一行節點數 = 0', '過' if r['一個 ART 的 model 編輯頁 含「共用這份 IE」'] == 0 else '不合',
            'model 98(1 個 ART)含「共用這份 IE」%d 處(那一行在哪一顆上都沒有,這一條恆過、沒有選別度)' % r['一個 ART 的 model 編輯頁 含「共用這份 IE」'])
    three = S('③ Model 同 ART 不同 EOLR 同:A 已鎖定 B 再核准不跳 51-3 提示;三者全同再核准逐字跳', NOTRUN, '① 已不合')
    return [one, two, three]


# ── 255 §51-6(沿用功能 34【驗收】①)────────────────────────────────────────
def i255():
    r6 = UV['51-6']
    one = S('真畫面:manager 按【反審核】⇒ 該行不再有鎖定版', '過' if (r6['按了'] is True and r6['按之前 approved 列數'] >= 1 and r6['按之後 approved 列數'] == 0 and r6['按之後 /ie-edit 已核准鎖定'] == 0) else '不合',
            'manager 在 /ie/reviews 審核記錄按 #btn-unapprove-%s → 確認:model_ie_stage_approved 該 model %d → %d 列;/ie-edit 鎖定橫幅「已核准鎖定」按後 %d 處' % (r6['rid'], r6['按之前 approved 列數'], r6['按之後 approved 列數'], r6['按之後 /ie-edit 已核准鎖定']))
    u = A6['反審核']
    st = (A6['通過後 ie_stage.is_approved'], A6['反審核後 ie_stage.is_approved'])
    two = S('功能 34【驗收】①:按【反審核】⇒ 200 且 unlocked 1 / unapproved_review_id → ie_stage.is_approved → 0', '過' if (u[0] == 200 and u[1]['unlocked'] == 1 and u[1]['unapproved_review_id'] and all(x['is_approved'] == 1 for x in st[0]) and all(x['is_approved'] == 0 for x in st[1])) else '不合',
            '沙盒走 API(不開瀏覽器):反審核 %s %s;ie_stage.is_approved 通過後 %s → 反審核後 %s' % (u[0], u[1], st[0], st[1]))
    return [one, two]


FN = {241: i241, 242: i242, 243: i243, 244: i244, 245: i245, 246: i246, 247: i247, 248: i248, 249: i249, 250: i250,
      251: i251, 252: i252, 253: i253, 254: i254, 255: i255}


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
                                 '量測落檔': ['b17_uiA.json', 'b17_uiR.json', 'b17_uiV.json', 'b17_api6.json', 'b17_q2.json'],
                                 'at': datetime.datetime.now().isoformat(timespec='seconds')}, ensure_ascii=False) + '\n')
            print('   %s  %s' % (v, ' / '.join('%s %s' % (x['項'][:4], x['結果']) for x in subs)), flush=True)
    print('合計', tally)
    return 0


if __name__ == '__main__':
    sys.exit(main())
