# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 11 批 15 條(第 151~165 條):逐條照驗收方式欄真的跑(分段,一條一段)。

判法先寫死(第 1 批那一份,本批沿用、一字不改):DC\\5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md
清單:第11批_清單.json(tools/recheck_326_list.py --batch 11)。
結果:第11批_結果.jsonl(append;已跑完的段不重跑,除非產品碼 HEAD 變了)。

本批 15 條:10_SPEC 第二十七部 / 27-2 / 27-4 / 27-7 / 27-9 / 28-2 / 28-5 / 28-8 / 29-2 / 31-3 功能 01 / 02 / 03 / 05 / 06 / 07。
★「第二十七部」那一條:清單把驗收欄掛在【部】那一列,而驗收欄逐字講的是前一部的【已知限制】(26-9 L-1~L-9)⇒ 照驗收欄字面對那一節(同第 10 批)。
那一刻的落檔(只讀):
  C-833 / C-834 / C-835:DC\\9_歸檔\\歷史實得_C編號\\C83x_實得_20260823.json
  C-836:DC\\3_過程\\劇本證據\\C836_實得_20260823.json
  C-834 截圖:DC\\3_過程\\劇本證據\\shots_20260823_C834\\;C-834 量測工具:DC\\3_過程\\工具\\_c834_browser.py
那一刻的碼:git(dbffc22 = C-833 / C-834 那一輪;3ff51ef = C-835 改後)。url_map 條數用 git archive 重建的樹複本在子行程 import app 量。
功能 01~07:先跑 tools/acc_032_recheck_b11_probe.py func(經 heavy.py 類 4)量成 9_待刪\\032_recheck\\b11_func.json,本支只讀那一份判。
判定以 HEAD 為準(判法第 5 條);驗收欄明文要【逐格對落檔】/【那一顆 commit】的,照它對那一份 / 那一顆,並在 got 裡附 HEAD 對照。
庫:5140 station.db 只唯讀(本支只量真庫 sha256 開場 / 收尾)。

用法:python tools/acc_032_recheck_b11.py [--seg N ...] [--redo] [--dry]
"""
import argparse
import datetime
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b04 as B4            # noqa: E402  只借 rd / sec / DC 路徑
import acc_032_recheck_b09 as B9            # noqa: E402  只借 tree / verdict / live_sha
import acc_032_recheck_b10 as B10           # noqa: E402  只借 show / showb / numstat / part_block / g79_open / js_func / i18n / shots / flat / gap

DC = B4.DC
OUT = B4.OUT
BOX = B4.BOX
LIST = os.path.join(OUT, '第11批_清單.json')
RES = os.path.join(OUT, '第11批_結果.jsonl')
FUNC = os.path.join(BOX, 'b11_func.json')
EV = {'C833': os.path.join(DC, '9_歸檔', '歷史實得_C編號', 'C833_實得_20260823.json'),
      'C834': os.path.join(DC, '9_歸檔', '歷史實得_C編號', 'C834_實得_20260823.json'),
      'C835': os.path.join(DC, '9_歸檔', '歷史實得_C編號', 'C835_實得_20260823.json'),
      'C836': os.path.join(DC, '3_過程', '劇本證據', 'C836_實得_20260823.json')}
SHOTS834 = os.path.join(DC, '3_過程', '劇本證據', 'shots_20260823_C834')
TOOLS = os.path.join(DC, '3_過程', '工具')
P, F, X = '過', '不合', '跑不了'
rd = B4.rd
WHY_MOMENT = '判準指向的那一刻查不到'
WHY_THING = '判準指向的東西查不到'
WHY_129 = '要碰 129(不碰 129,Jim 的規定)'
ROLES = ['s7ed', 's7mgr']
LANGS = ['zh', 'en', 'vi']
WHO = {'s7ed': '· S7編輯（data_entry）', 's7mgr': '· S7經理（manager）'}


def git(*a):
    r = subprocess.run(['git'] + list(a), cwd=ROOT, capture_output=True)
    return r.returncode, r.stdout.decode('utf-8', 'replace')


def head():
    return git('rev-parse', '--short', 'HEAD')[1].strip()


def ok(c):
    return P if c else F


def ev(k):
    return json.load(io.open(EV[k], encoding='utf-8'))


def ev_text(k):
    return rd(EV[k])


def sec(code):
    return B4.sec(code) or ''


def fsec(code):
    return B10.flat(sec(code))


def prod(rel):
    return rd(os.path.join(ROOT, rel)).replace('\r\n', '\n')


def func():
    if not os.path.exists(FUNC):
        raise RuntimeError('b11_func.json 不在:先跑 python tools/heavy.py run 4 b11_func -- python tools/acc_032_recheck_b11_probe.py func')
    return json.load(io.open(FUNC, encoding='utf-8'))


def succ_cells(E):
    return {'%s_%s_%s' % (r, l, k): E['cells'].get('%s_%s_%s' % (r, l, k)) for r in ROLES for l in LANGS for k in ('err', 'ok')}


def fail_cells(E):
    return {'FAIL_%s_%s' % (r, l): E['cells'].get('FAIL_%s_%s' % (r, l)) for r in ROLES for l in LANGS}


# ───────────────── 151 · 第二十七部(驗收欄 = 26-9 L-1~L-9;C-833 那一刻) ─────────────────
def seg01():
    subs = []
    L9 = B10.flat(B10.part_block('26-9', None))
    E = ev('C833')
    T = ev_text('C833')
    sc = E['screen']['cells']
    n_conf = sum(1 for v in sc.values() if isinstance(v, dict) and 'confirm_asked' in v)
    l1 = 'AtlasDialog.confirm` 是替身' in L9 or 'AtlasDialog.confirm 是替身' in L9
    subs.append(('① L-1:該輪落檔截圖 0 張 + AtlasDialog.confirm 那個替身在 1 之 1', ok(B10.shots(T) == 0 and n_conf > 0 and l1),
                 'C833_實得 截圖字樣(.png / screenshot / 截圖)%d 處;screen 格裡記著 confirm_asked(替身把 confirm 問的話記下來、沒有真的跳框)的 %d / %d 格;26-9 L-1 寫著【AtlasDialog.confirm 是替身】%s。真瀏覽器那一件由第二十七部(C-834)做,兩部口徑不混' %
                 (B10.shots(T), n_conf, len(sc), l1)))
    dc = E['dom']['cells']
    stub_keys = all(('render_calls' in v and 'applyRoleUI_calls' in v) for v in dc.values() if isinstance(v, dict))
    after_keys = [k for v in dc.values() if isinstance(v, dict) for k in v if re.search(r'after|重畫後', k)]
    l2 = bool(re.search(r'L-2[^\n]*render\(\)[^\n]*applyRoleUI\(\)', L9)) and '沒有量' in L9.split('L-3')[0].split('L-2')[-1]
    took = '26-9 L-2' in fsec('27-1') or 'L-2' in fsec('27-1')
    subs.append(('② L-2:驗的是本節落款那一刻 render() / applyRoleUI() 是替身(只記次數)、重畫後 #msg 沒有量;已被 27-1 接走', ok(stub_keys and not after_keys and l2 and took),
                 'C833_實得 dom 格 %d 格都只記 render_calls / applyRoleUI_calls(次數)%s、重畫之後的 #msg 量測鍵 %s 個;26-9 L-2 那一條寫【沒有量】%s;27-1 逐字引 26-9 L-2 %s(接走並量完是第二十七部的口徑,不混成一個數字)' %
                 (len(dc), stub_keys, len(after_keys), l2, took)))
    picks = re.findall(r'"pick":\s*\{\s*"model_id":\s*(\d+),\s*"rows":\s*(\d+),\s*"stage_id":\s*(\d+)', T)
    p3 = sorted(set(picks))
    subs.append(('③ L-3 前半三格逐格對落檔:Model id=3 / stage id=2 / model_ie_process 3 列 ⇒ 3 之 3', ok(p3 == [('3', '3', '2')]),
                 'C833_實得 pick (model_id, rows, stage_id) 出現 %d 處、相異值 %s' % (len(picks), p3)))
    subs.append(('③ L-3 後半:129 的 10,295 列 ⇒ 【可能不一樣】', X, '量不到 · %s;本格不寫成一樣、也不寫成不一樣' % WHY_129))
    n79, row79, done79 = B10.g79_open()
    subs.append(('④ L-4 / L-7 / L-8:26-7 量的是 5140 不是 129、R-4 / R-6、C-830 不得單獨上 129', X,
                 '量不到 · %s;退一步的間接證(下一格)' % WHY_129))
    subs.append(('④ 間接證:現查 07_GAP,G-79 那一件仍在清單上 1 之 1', ok(n79 == 1 and not done79),
                 '07_GAP 以 G-79 起頭的列 %d 列、有完成記號 %s' % (n79, done79)))
    s244 = B10.flat(sec('24-4'))
    t244 = bool(re.search(r'`?ok`?\s*為什麼\s*仍然是\s*`?True', s244.split('\n')[0] if s244 else ''))
    pn = E['live'].get('prod_numstat_watched')
    same_head = E.get('base_prod') == E['live'].get('prod_head')
    l5 = '沒有量' in L9.split('L-6')[0].split('L-5')[-1]
    subs.append(('⑤ L-6 拿 24-4 現查對上 1 之 1;L-9 拿該輪 numstat 對那一支 0 命中;L-5 標沒有量', ok(t244 and pn == '' and same_head and l5),
                 '24-4 標題【ok 為什麼仍然是 True】%s;C833_實得 live.prod_numstat_watched %r(空 = 產品那幾份逐位元沒動,含 ie_list.html 的 loadAll())、開場 base_prod = 收工 prod_head %s;26-9 L-5 寫【沒有量】%s(本格不讀成擋住了)' %
                 (t244, pn, same_head, l5)))
    return subs, ''


# ───────────────── 152 · 27-2 ─────────────────
def seg02():
    subs = []
    E = ev('C834')
    c = E['cells']
    login = [c.get('login_' + r, {}).get('login_status') for r in ROLES]
    page = [c.get('page_' + r, {}).get('url') for r in ROLES]
    hs = rd(os.path.join(TOOLS, '_c834_browser.py'))
    cell_js = hs.split('CELL = r"""', 1)[1].split('"""', 1)[0] if 'CELL = r"""' in hs else ''
    live = ('msg(said' in cell_js and 'await loadAll()' in cell_js and not re.search(r'function\s+(msg|loadAll|render)\s*\(', cell_js))
    S = succ_cells(E)
    rendered = sum(1 for v in S.values() if v and v['mid']['sentinel'] and not v['after']['sentinel'])
    subs.append(('① 四步逐步(登入 200 → goto /ie-list → 用那一頁上活著的 msg / loadAll / render)4 之 4,且【不是舊頁】那一格(該趟 URL 逐字)',
                 ok(login == [200, 200] and page == ['/ie-list', '/ie-list'] and live and rendered == 12),
                 'C834_實得 登入 status %s;開頁 location.pathname %s(不是 /ie);3_過程\\工具\\_c834_browser.py 量的那一段 JS 呼叫頁面上的 msg() / await loadAll()、裡面沒有自己定義 msg / loadAll / render 函式 %s;render() 真的重寫表(哨兵被蓋掉)%d / 12 格' %
                 (login, page, live, rendered)))
    who_back = sum(1 for k, v in S.items() if v and v['mid']['who_text'] == '' and v['after']['who_text'] == WHO[k.split('_')[0]])
    subs.append(('② 與 C-833 的差別:重畫真的發生了 —— 直接用 27-4 那兩個錨', ok(rendered == 12 and who_back == 12),
                 'C834_實得 錨①(哨兵重畫前在、重畫後不見)%d / 12;錨②(#who 清空後回來、字串逐字)%d / 12' % (rendered, who_back)))
    il = prod('ie_list.html')
    fn, n = B10.js_func(il, 'async function ctxLock(')
    i_msg = max(fn.rfind("msg(AtlasI18n.t('msg.lock.ok'"), fn.rfind('msg(AtlasI18n.t(j.error_key'))
    i_load = fn.find('loadAll()')
    fn0, n0 = B10.js_func(B10.show('dbffc22', 'ie_list.html'), 'async function ctxLock(')
    j_msg = max(fn0.rfind("msg(AtlasI18n.t('msg.lock.ok'"), fn0.rfind('msg(AtlasI18n.t(j.error_key'))
    j_load = fn0.find('loadAll()')
    subs.append(('③ ctxLock() 原碼裡 msg(...) 先、loadAll() 後(現查逐字)1 之 1', ok(n == 1 and 0 <= i_msg < i_load),
                 'HEAD ie_list.html ctxLock() 出現 %d 處、%d 字元;最後一個 msg(...) 在第 %d 字元、loadAll() 在第 %d 字元;★那一刻 dbffc22:%d / %d(%d 處)。另記:HEAD 右鍵選單裡【鎖定】那一項是註解(ctxLock() 本人仍在碼上)' %
                 (n, len(fn), i_msg, i_load, j_msg, j_load, n0)))
    ng = E.get('net_non_get') or []
    only_login = len(ng) == 2 and all(re.search(r'POST \S+/api/login$', x) for x in ng)
    J = B10.i18n('dbffc22', ['msg.lock.ok', 'err.spec.snapshot'], {'n': 7, 'code_dir': 'D:\\smartpn-station\\ie_spec'})
    same_ok = all(c['%s_%s_ok' % (r, l)]['said'] == J['t'][l]['msg.lock.ok'] for r in ROLES for l in LANGS)
    same_err = all(c['%s_%s_err' % (r, l)]['said'] == J['t'][l]['err.spec.snapshot'] for r in ROLES for l in LANGS)
    lock_src = ("msg(AtlasI18n.t('msg.lock.ok'" in fn0) and ('msg(AtlasI18n.t(j.error_key' in fn0)
    subs.append(('④ 它自己劃的邊界兩格:該趟非 GET 只有登入那幾筆 + 那一句與 ctxLock() 原碼會喊的那一句逐字相同', ok(only_login and same_ok and same_err and lock_src),
                 'C834_實得 net_non_get %d 筆、都是 POST /api/login %s;dbffc22 ctxLock() 兩支 msg 走 msg.lock.ok / j.error_key %s;node 跑 dbffc22 語言表 t(msg.lock.ok,{n:7}) 與落檔 6 格 said 逐字相同 %s、t(err.spec.snapshot) 與落檔 6 格逐字相同 %s' %
                 (len(ng), only_login, lock_src, same_ok, same_err)))
    sv = E.get('served_same_as_prod') or {}
    b_il = len(B10.showb('dbffc22', 'ie_list.html'))
    b_js = len(B10.showb('dbffc22', 'atlas_i18n.js'))
    sh = E['anchors']['open']['prod_sha']
    sha_il = B10.sha256b(B10.showb('dbffc22', 'ie_list.html')) == sh.get('ie_list.html')
    sha_js = B10.sha256b(B10.showb('dbffc22', 'atlas_i18n.js')) == sh.get('atlas_i18n.js')
    subs.append(('⑤ 兩份 × 三格(狀態 / bytes / sha)= 6 格,sha 那兩格不得省', X,
                 'sha 兩格:C834_實得 served_same_as_prod %s;bytes 兩格(間接):dbffc22 ie_list.html %d bytes(條文 31348)、atlas_i18n.js %d bytes(條文 78702),兩份 git blob sha256 = 落檔開場錨 prod_sha %s / %s;★狀態 200 兩格:落檔沒有記(那一輪的 c834_served.json 在 D:\\smartpn-c834tmp\\,那一夾已不在)⇒ %s' %
                 (sv, b_il, b_js, sha_il, sha_js, WHY_MOMENT)))
    return subs, ''


# ───────────────── 153 · 27-4 ─────────────────
def seg03():
    subs = []
    E = ev('C834')
    s4 = fsec('27-4')
    s3 = fsec('27-3')
    hit = '沒有這一節的話' in s4 and '長得一模一樣' in s4
    subs.append(('① 27-3 那 12 格不得單獨引用 —— 逐字用【沒有這一節的話…長得一模一樣】當判準', ok(hit and bool(s3) and E.get('anchors_moved') == 12),
                 '27-4 那一句現查在 %s;27-3 在 %s;C834_實得 把兩個母體一起落檔(cells_ok %s、anchors_moved %s、control_wiped %s)' %
                 (hit, bool(s3), E.get('cells_ok'), E.get('anchors_moved'), E.get('control_wiped'))))
    S = succ_cells(E)
    a1 = {k: (v['mid']['sentinel'], v['after']['sentinel']) for k, v in S.items() if v}
    n1 = sum(1 for x in a1.values() if x == (True, False))
    subs.append(('② 錨①:哨兵重畫之前在、之後不見 12 格逐格', ok(n1 == 12 and len(a1) == 12), 'C834_實得 (mid 哨兵, after 哨兵) = (True, False) 的 %d / %d 格' % (n1, len(a1))))
    s_who = all(w in B10.flat(sec('27-4')) or w in sec('27-4') for w in WHO.values())
    n2 = sum(1 for k, v in S.items() if v and v['mid']['who_text'] == '' and v['after']['who_text'] == WHO[k.split('_')[0]])
    subs.append(('③ 錨②:#who 清空、重畫之後回來 12 格逐格,且那兩個字串逐字相同', ok(n2 == 12 and s_who),
                 'C834_實得 mid #who 空 → after 逐字等於【%s】/【%s】的 %d / 12 格;27-4 裡兩個字串逐字在 %s' % (WHO['s7ed'], WHO['s7mgr'], n2, s_who)))
    Fc = fail_cells(E)
    pre = {'zh': '載入失敗', 'en': 'Load failed', 'vi': 'Tải thất bại'}
    n3 = sum(1 for k, v in Fc.items() if v and v['before']['msg_text'] != v['after']['msg_text'] and v['after']['msg_class'] == 'msg err'
             and v['after']['msg_text'].startswith(pre[k.split('_')[-1]]))
    files = sorted(os.listdir(SHOTS834)) if os.path.isdir(SHOTS834) else []
    n_ok = sum(1 for f in files if f.endswith('.png') and not f.startswith('C834_FAIL_'))
    n_fail = sum(1 for f in files if f.startswith('C834_FAIL_') and f.endswith('.png'))
    subs.append(('④ 對照組 6 格逐格翻(真的被沖掉);這 6 格與 27-3 那 12 格不相加,截圖 18 = 12 + 6', ok(n3 == 6 and n_ok == 12 and n_fail == 6),
                 'C834_實得 對照組 before ≠ after、after class = msg err、after 以該語【載入失敗】起頭的 %d / 6 格;shots_20260823_C834 成功路徑 %d 張 + 對照組 %d 張(兩個母體分開數)' % (n3, n_ok, n_fail)))
    return subs, '實得:`第11批_結果.jsonl` 第 3 段,%s;落檔 C834_實得_20260823.json + shots_20260823_C834' % datetime.date.today().isoformat()


# ───────────────── 154 · 27-7 ─────────────────
def seg04():
    subs = []
    E = ev('C834')
    ng = E.get('net_non_get') or []
    only_login = len(ng) == 2 and all(re.search(r'POST \S+/api/login$', x) for x in ng)
    subs.append(('① 三格(總筆數 56 / 非 GET 2 / 那 2 筆是 POST /api/login)3 之 3', ok(E.get('net_total') == 56 and len(ng) == 2 and only_login),
                 'C834_實得 net_total %s、net_non_get %d 筆、都是 POST /api/login %s' % (E.get('net_total'), len(ng), only_login)))
    lk = sum(1 for x in ng if '/lock' in x)
    ap = sum(1 for x in ng if '/approve' in x)
    subs.append(('② /lock、/approve 兩條路徑各一格、逐格 0(選別度來自 ① 的 56 筆)', ok(lk == 0 and ap == 0 and E.get('net_total') == 56),
                 'C834_實得 非 GET 清單裡 /lock %d 筆、/approve %d 筆(兩支都是寫入,會出現在非 GET 清單裡);母體 56 筆' % (lk, ap)))
    subs.append(('③ 打到的路徑只有那四條:四條逐條在 + 第五條為 0', X,
                 'C834_實得 只記了總筆數(56)與非 GET 那 2 筆,沒有逐筆路徑清單(那一輪的 c834_browser.json 在 D:\\smartpn-c834tmp\\,那一夾已不在)⇒ 四條在不在、第五條是不是 0 %s' % WHY_MOMENT))
    ce = E.get('console_errors')
    subs.append(('④ console error 0 則(逐格對落檔;對照組那一趟不混成一個 0)', ok(ce == []),
                 'C834_實得 console_errors %r;那一支工具(_c834_browser.py)成功路徑與對照組收在同一份清單 —— 整份是空的 ⇒ 兩趟各自也是 0(沒有被另一趟的數字蓋掉)' % (ce,)))
    Fc = fail_cells(E)
    rs = [v.get('restored') for v in Fc.values() if v]
    subs.append(('⑤ 對照組動過的 window.fetch 6 格全部還原(量的)', ok(rs == [True] * 6),
                 'C834_實得 對照組 6 格 restored(頁面上 window.fetch === 原本那一支,當場量)%s' % rs))
    return subs, ''


# ───────────────── 155 · 27-9 / 158 · 28-8(驗收缺) ─────────────────
def acc_missing(code):
    def _f():
        s = sec(code)
        return [('驗收欄:驗收缺(執行端補 2026-10-20 · 往來 023 第一項 ·【執行端自立 · 待中樞追認】)要 Jim 裁,沒有任何可跑的判準', X,
                 '10_SPEC %s 現查在 %s(%d 字元);條文是「這一部沒有證明的」清單,只規定不得讀成收掉了,每一條要做到什麼才算收掉沒有寫 ⇒ 判法第 4 列(驗收缺)' % (code, bool(s), len(s)))], '驗收欄是執行端自立(待中樞追認)'
    return _f


# ───────────────── 156 · 28-2 ─────────────────
def seg06():
    subs = []
    E = ev('C835')
    A = E['錨2_一列假資料']['A']
    cnt = A.get('ie_process列數')
    subs.append(('① 破壞那一格:列數 0 → 1 有斷言(塞的是 ZZ假分區丁)1 之 1', ok(cnt == {'before': 0, 'after': 1} and A.get('after_ie_zones') == ['ZZ假分區丁']),
                 'C835_實得 錨2 A ie_process 列數 %s;塞之後 /api/ie_zones 回 %s' % (cnt, A.get('after_ie_zones'))))
    two = (A.get('after_ie_zones') == ['ZZ假分區丁'] and A.get('before_ie_zones') == A.get('before_model_ie')
           and A.get('after_model_ie') == A.get('before_model_ie') and len(A.get('before_model_ie') or []) == 5)
    subs.append(('② 兩個答案並列:一邊整份清單被一列假資料換掉、另一邊一個字都沒動 2 之 2', ok(two),
                 'C835_實得 /api/ie_zones 塞前 %d 個 → 塞後 %s;/api/model/1/ie 塞前 %d 個 → 塞後 %d 個、逐格相同 %s' %
                 (len(A.get('before_ie_zones') or []), A.get('after_ie_zones'), len(A.get('before_model_ie') or []), len(A.get('after_model_ie') or []),
                  A.get('after_model_ie') == A.get('before_model_ie'))))
    hits = {p: len(re.findall(r'PRAGMA|table_info', rd(p))) for p in [EV['C835'], os.path.join(TOOLS, '_c835_check.py'), os.path.join(TOOLS, '_c835_red.py')]}
    subs.append(('③ 【NOT NULL 的欄是從 PRAGMA table_info 讀出來逐欄補的】那一格在落檔裡 1 之 1', X,
                 'PRAGMA / table_info 字樣:%s ⇒ 落檔與兩支留下來的工具裡都沒有那一格(塞列的那一支探針沒進 3_過程\\工具)⇒ %s' %
                 ({os.path.basename(k): v for k, v in hits.items()}, WHY_THING)))
    subs.append(('④ 129 上那一張表 10,295 列 ⇒ 那一邊回的會是真的舊分區名', X, '量不到 · %s;不寫成【所以那一台也一樣】' % WHY_129))
    return subs, ''


# ───────────────── 157 · 28-5 ─────────────────
URLMAP = r'''
import os, sys, json
t = sys.argv[1]
sys.path.insert(0, os.path.join(t, 'flask_backend'))
sys.path.insert(0, t)
import app as A
rules = list(A.app.url_map.iter_rules())
print(json.dumps({'n': len(rules), 'has_ie_zones': any(r.rule == '/api/ie_zones' for r in rules)}))
'''


def url_map(sha):
    t = B9.tree(sha)
    db = B9.sandbox_db('b11_urlmap_%s.db' % sha)
    tmp = os.path.join(BOX, 'b11_tmp_urlmap_%s' % sha)
    os.makedirs(tmp, exist_ok=True)
    env = dict(os.environ, ATLAS_DB=db, SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8', ATLAS_IE_SPEC_XLSX=B9.XLSX,
               ATLAS_BACKUP_DIR=tmp, ATLAS_BACKUP_SHARE=tmp, TEMP=tmp, TMP=tmp)
    env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
    r = subprocess.run([sys.executable, '-c', URLMAP, t], capture_output=True, encoding='utf-8', errors='replace', env=env, cwd=tmp, timeout=300)
    line = [ln for ln in r.stdout.strip().split('\n') if ln.startswith('{')]
    if not line:
        raise RuntimeError('url_map 子行程沒有輸出 rc=%s %s' % (r.returncode, r.stderr[-400:]))
    return json.loads(line[-1])


def seg07():
    subs = []
    ns = B10.numstat('3ff51ef')
    want = {'flask_backend/app.py': ('20', '5'), 'flask_backend/database.py': ('22', '14'), 'flask_backend/tests/test_q1_abatch_cols.py': ('4', '2')}
    rc, added = git('show', '--diff-filter=A', '--name-only', '--format=', '3ff51ef')
    added = [x.strip() for x in added.split('\n') if x.strip()]
    new = 'flask_backend/tests/test_c835_ie_zones_single_voice.py'
    cells = [ns.get(k, (None, None))[i] == want[k][i] for k in want for i in (0, 1)]
    cells += [new in added, ns.get(new, (None, None))[1] == '0']
    subs.append(('① 4 份檔 × 加 / 刪兩格 = 8 格,git show --numstat 逐份對得起來 8 之 8;恰 4 份', ok(sum(cells) == 8 and len(ns) == 4),
                 '3ff51ef numstat %s(%d 份);新增那一份在 diff-filter=A %s、刪 %s 行(表上只寫【新增】沒有寫行數 ⇒ 那兩格對的是【新增 · 刪 0】);8 格對上 %d' %
                 ({k: '/'.join(v) for k, v in ns.items()}, len(ns), new in added, ns.get(new, (None, None))[1], sum(cells))))
    rc1, _ = git('merge-base', '--is-ancestor', '3ff51ef', 'mp-on-model-fill')
    rc2, _ = git('merge-base', '--is-ancestor', '3ff51ef', 'main')
    subs.append(('② 產品庫 commit 3ff51ef 在分支 mp-on-model-fill、不在 main 1 之 1', ok(rc1 == 0 and rc2 == 1),
                 'git merge-base --is-ancestor 3ff51ef mp-on-model-fill rc %s(0 = 在)、對 main rc %s(1 = 不在)' % (rc1, rc2)))
    rc, par = git('rev-parse', '--short', '3ff51ef^')
    par = par.strip()
    u0, u1 = url_map(par), url_map('3ff51ef')
    E = ev('C835')['AB_形狀']
    subs.append(('③ url_map 總條數 218 → 217(恰少一條)1 之 1', ok(u0['n'] == 218 and u1['n'] == 217 and u0['has_ie_zones'] and not u1['has_ie_zones']),
                 '樹複本子行程 import app:%s(3ff51ef 的父)%d 條、有 /api/ie_zones %s → 3ff51ef %d 條、有 /api/ie_zones %s;C835_實得 url_map_總條數 %s' %
                 (par, u0['n'], u0['has_ie_zones'], u1['n'], u1['has_ie_zones'], E.get('url_map_總條數'))))
    r = subprocess.run(['git', '-C', DC, 'cat-file', '-e', '3ff51ef'], capture_output=True)
    subs.append(('④ 量不到 · 母體不在資料中心那一棵樹:標【量不到】,不混進【命中 0】', ok(r.returncode != 0),
                 '資料中心那一棵樹 git cat-file -e 3ff51ef rc %s(≠ 0 = 那一顆不在那一棵樹上,在那裡量就是量不到);本段 ①~③ 是在產品庫(%s)量的,不是拿資料中心那一棵樹的 0 當命中 0' % (r.returncode, ROOT)))
    return subs, '實得:`第11批_結果.jsonl` 第 7 段,%s;git 3ff51ef + 樹複本 import app' % datetime.date.today().isoformat()


# ───────────────── 159 · 29-2 ─────────────────
def seg09():
    subs = []
    E = ev('C836')['頁面口徑']
    N, Xc, Ec = E['N'], E['X'], E['E']
    dif = Xc.get('不同的格') or []
    x_ok = all(d['改前'].get('ok') is True and d['改前'].get('zones') == ['ZZ假分區戊'] and d['改後'].get('ok') is False
               and d['改後'].get('error_key') == 'err.spec.unreadable' for d in dif)
    cells24 = (N['格數'], Xc['格數'], Ec['格數'])
    subs.append(('① 母體 2 個 model × 4 段 = 8 格 × 三個情境 = 24 格,落檔逐格對得上 24 之 24', ok(cells24 == (8, 8, 8) and N['逐格相同'] == 8 and Ec['逐格相同'] == 8 and Xc['逐格相同'] == 6 and len(dif) == 2 and x_ok),
                 'C836_實得 頁面口徑 格數 N/X/E %s;N 逐格相同 %s、E %s、X %s + 不同 %d 格(改前 ok:true 分區 [ZZ假分區戊] → 改後 ok:false err.spec.unreadable %s)' %
                 (cells24, N['逐格相同'], Ec['逐格相同'], Xc['逐格相同'], len(dif), x_ok)))
    subs.append(('② N 與 E 兩組改前 / 改後 8 格逐格相同 + X 那一組改前 2 格假分區真的長到畫面上 → 改後 0 格 3 之 3',
                 ok(N['逐格相同'] == 8 and Ec['逐格相同'] == 8 and Xc['假分區上畫面_改前'] == 2 and Xc['假分區上畫面_改後'] == 0),
                 'C836_實得 N %s / 8、E %s / 8、X 假分區上畫面 改前 %s → 改後 %s' % (N['逐格相同'], Ec['逐格相同'], Xc['假分區上畫面_改前'], Xc['假分區上畫面_改後'])))
    s214 = sec('21-4')
    s288 = sec('28-8')
    h1 = 'zones_order = ie_zones_for(seg)' in s214 and '走不到' in B10.flat(s214)
    h2 = 'zones_order = ie_zones_for(seg)' in s288
    subs.append(('③ X 案打破守衛 ③ ⇒ 21-4 那一句現查 1 之 1(28-8 L-2 也指著同一行)', ok(h1 and h2),
                 '21-4 現查有【else: zones_order = ie_zones_for(seg)】與【走不到】%s;28-8 L-2 指著同一行 %s' % (h1, h2)))
    T = ev_text('C836')
    hits = {os.path.basename(p): len(re.findall(r'login|test_client', rd(p))) for p in [EV['C836'], os.path.join(TOOLS, '_c836_check.py'), os.path.join(TOOLS, '_c836_red.py')]}
    subs.append(('④ 口徑:flask test_client 真的打 HTTP、真的 POST /api/login 200 才打 2 之 2', X,
                 'login / test_client 字樣:%s ⇒ 落檔與兩支留下來的工具都沒有記那兩格(打 HTTP 的那一支探針沒進 3_過程\\工具)⇒ %s' % (hits, WHY_THING)))
    del T
    return subs, ''


# ───────────────── 160~165 · 功能 01 / 02 / 03 / 05 / 06 / 07(讀 b11_func.json) ─────────────────
def fhead(J):
    return '(量測 %s,樹 %s,真庫 sha256 不變 %s)' % (os.path.basename(FUNC), J['樹']['那一棵的 sha'], J.get('真庫 sha256 不變'))


def seg10():
    J = func()
    f = J['功能01']
    subs = []
    subs.append(('① s7mgr 登入列表頁按【新增鞋型】填名 → 列表多一列且名稱逐字相同 → 重整後仍在',
                 ok(f['按完列表格子逐字等於名字的格數'] >= 1 and f['重整後列表格子逐字等於名字的格數'] >= 1),
                 '沙盒 manager:鈕看得見 %s;按完 寫入請求 %s、列表 %d → %d 列、逐字等於【%s】的格 %d;★重整後 %d 格;#msg %r %s' %
                 (f['鈕 manager 看得見'], f['按完寫入請求'], f['列數_前'], f['列數_按完'], J['我建的名字']['鞋型'], f['按完列表格子逐字等於名字的格數'],
                  f['重整後列表格子逐字等於名字的格數'], (f['按完 #msg'] or [''])[0], fhead(J))))
    subs.append(('② 回頭查 ob_header 列數 +1,該列 name 與我打的字逐字相同', ok(f['ob_header 列數_後'] == f['ob_header 列數_前'] + 1 and f['ob_header model_name 逐字等於名字的列數'] == 1),
                 'ob_header %d → %d 列;model_name 逐字等於那個名字的 %d 列(ob_header 沒有字面叫 name 的欄,%s;最接近的是 model_name)' %
                 (f['ob_header 列數_前'], f['ob_header 列數_後'], f['ob_header model_name 逐字等於名字的列數'], f['ob_header 有沒有 name 這一欄'])))
    subs.append(('③ s7ed 同一頁【新增鞋型】鈕看不見;直打 /api/ie/create_record ⇒ 擋下且 ob_header 一列不變',
                 ok(f['鈕 editor:看得見'] is False and f['editor 直打 create_record'][0] in (401, 403) and f['editor 直打前後 ob_header 列數'][0] == f['editor 直打前後 ob_header 列數'][1]),
                 '沙盒 editor:鈕節點在 %s、看得見 %s;直打 (status, ok) %s;ob_header %s' % (f['鈕 editor:節點在'], f['鈕 editor:看得見'], f['editor 直打 create_record'], f['editor 直打前後 ob_header 列數'])))
    return subs, ''


def seg11():
    J = func()
    f = J['功能02']
    subs = []
    subs.append(('① 右鍵填名 → 該鞋型底下多一列 → 重整仍在 → model 列數 +1',
                 ok('ctx-newmodel' in f['右鍵選單項'] and f['建 Model 回應'] == 200 and f['列表:新 Model 那一列在、且在同一個鞋型底下'] == [True, True]
                    and f['重整後:新 Model 那一列在、且在同一個鞋型底下'] == [True, True] and f['model 列數_前後'][1] == f['model 列數_前後'][0] + 1),
                 '沙盒 manager 右鍵選單 %s;按【在此鞋型新增 Model】填【%s】回應 %s、寫入 %s;列表那一列在 / 同一個鞋型 %s;重整後 %s;model %s;新 model 的 display_name = 右鍵那一列的鞋型 %s %s' %
                 (f['右鍵選單項'], J['我建的名字']['Model'], f['建 Model 回應'], f['寫入請求'], f['列表:新 Model 那一列在、且在同一個鞋型底下'],
                  f['重整後:新 Model 那一列在、且在同一個鞋型底下'], f['model 列數_前後'], f['新 model 的 display_name = 右鍵那一列的鞋型'], fhead(J))))
    subs.append(('② Model 是唯一鍵 ⇒ 同名再建一次 ⇒ 擋下且 model 列數一列不變',
                 ok(f['同名再建 回應'] not in (200,) and f['同名再建 model 列數_前後'][0] == f['同名再建 model 列數_前後'][1] and f['同名的 model 列數'] == 1),
                 '同名再建 回應 %s、#msg class %s;model %s;同名的 model %d 列' % (f['同名再建 回應'], f['同名再建 #msg class'], f['同名再建 model 列數_前後'], f['同名的 model 列數'])))
    return subs, '實得:`第11批_結果.jsonl` 第 11 段,%s;量測 9_待刪\\032_recheck\\b11_func.json(沙盒站、真瀏覽器右鍵)' % datetime.date.today().isoformat()


def seg12():
    J = func()
    f = J['功能03']
    subs = []
    mid = f['這顆 Model id']
    subs.append(('① 右鍵新增 → 該 Model 底下多一個 ART → 重整仍在 → ob_articles 該列 model_id = 這顆 Model',
                 ok('ctx-addart' in f['右鍵選單項'] and f['新增 ART 回應'] == 200 and f['列表:該 Model 那一列的 ART 格含這個 ART'] is True
                    and f['重整後:該 Model 那一列的 ART 格含這個 ART'] is True and f['ob_articles 該 ART 的 model_id'] == [mid]),
                 '沙盒 manager 右鍵【新增 ART】填【%s】回應 %s、寫入 %s;列表那一列 ART 格含它 %s、重整後 %s;ob_articles %s、該 ART 的 model_id %s(這顆 Model = %s)%s' %
                 (J['我建的名字']['ART'], f['新增 ART 回應'], f['寫入請求'], f['列表:該 Model 那一列的 ART 格含這個 ART'], f['重整後:該 Model 那一列的 ART 格含這個 ART'],
                  f['ob_articles 列數_前後'], f['ob_articles 該 ART 的 model_id'], mid, fhead(J))))
    d = f['不指定 Model 直打']
    blocked = all(v[1] is not True for v in d.values())
    subs.append(('② ART 不可獨立存在 ⇒ 不指定 Model 直打該端點 ⇒ 擋下且 ob_articles 列數一列不變',
                 ok(blocked and f['直打前後 ob_articles 列數'][0] == f['直打前後 ob_articles 列數'][1] and f['直打那個 ART 在 ob_articles 的列數'] == 0),
                 '直打 (status, ok):%s(model_id=0 那一支回 200 但 ok:false、沒有寫入 —— 擋下了;HTTP 狀態碼不是本條判準);ob_articles %s;那個 ART 在 ob_articles %d 列' %
                 (d, f['直打前後 ob_articles 列數'], f['直打那個 ART 在 ob_articles 的列數'])))
    return subs, '實得:`第11批_結果.jsonl` 第 12 段,%s;量測 9_待刪\\032_recheck\\b11_func.json' % datetime.date.today().isoformat()


def seg13():
    J = func()
    f = J['功能05']
    subs = []
    t = f['照判準直打 transfer_art(勾 2 個)']
    ui = f['那一頁可勾的框(checkbox)數'] > 0
    subs.append(('① 勾 N 個 ART 移到 Model B ⇒ 回應的移轉筆數 = 我勾的筆數', ok(ui and t['回應裡的數字格'].get('count') == t['勾的筆數']),
                 '沙盒 manager 右鍵【批次移轉 ART】(%s)→ 落在 %s;那一頁可勾的框 %d 個、id / class 含 transfer 的節點 %d 個、【移轉 / 搬】字樣的鈕 %d 顆 ⇒ 【勾 N 個】那一步畫面上沒有(判法:字面找不到 ⇒ 不合);'
                 '照判準直打 /api/ie/transfer_art 勾 %d 個:status %s、回應 count %s ⇒ 後端那一半對得上 %s' %
                 ('ctx-transfer' in f['右鍵選單項(A)'], f['按下去之後落在'], f['那一頁可勾的框(checkbox)數'], f['那一頁 id / class 含 transfer 的節點數'], f['那一頁【移轉 / 搬】字樣的按鈕數'],
                  t['勾的筆數'], t['status'], t['回應裡的數字格'].get('count'), fhead(J))))
    b, a = f['重整後 /models:那 2 個在 B 底下 / 在 A 底下']
    subs.append(('② 重整後那 N 個 ART 出現在 B 底下、且不在 A 底下(兩邊都要看)', ok(b == t['勾的筆數'] and a == 0),
                 '重整後 /models:在 B 底下 %d / %d、在 A 底下 %d;ob_articles (A, B) 前 %s → 後 %s' % (b, t['勾的筆數'], a, f['ob_articles A / B 列數_前後'][0], f['ob_articles A / B 列數_前後'][1])))
    m0, m1 = f['model_ie_process A / B(列數, 逐格 sha)_前後']
    subs.append(('③ A 與 B 的 model_ie_process 一格都沒被改到', ok(m0 == m1 and m0[0][0] > 0),
                 'model_ie_process (列數, 逐格 sha) A:%s → %s;B:%s → %s(A 有 %d 列,不是空表)' % (m0[0], m1[0], m0[1], m1[1], m0[0][0])))
    return subs, ''


def seg14():
    J = func()
    f = J['功能06']
    subs = []
    L = f.get('① 分派框清單') or {}
    mine = dict(L.get('我的帳號在清單(逐字)') or [])
    subs.append(('① 分派框可分派清單逐行取帳號逐字比 ⇒ 恰好只有 editor 角色的帳號,manager / admin / viewer 一個都不在(不得用 in)',
                 ok(L.get('逐字比:清單 = 庫裡 editor 集合') is True and L.get('清單裡非 editor 帳號數(逐字比)') == 0 and mine.get('b11_ed') and mine.get('b11_ed2')
                    and not mine.get('b11_mgr') and not mine.get('b11_adm') and not mine.get('b11_view')),
                 '沙盒 manager 右鍵【分派】(disabled %s)→ 框裡清單 %s 行、庫裡 editor %s 個、逐字比集合相同 %s、非 editor %s 個、不在庫裡 %s 個;沙盒帳號在不在 %s(b11_ed 是 b11_ed2 的前綴,用 in 比會誤中 %s,逐字比沒有)%s' %
                 (f.get('分派那一項是 disabled'), L.get('清單行數'), L.get('庫裡 editor 帳號數'), L.get('逐字比:清單 = 庫裡 editor 集合'), L.get('清單裡非 editor 帳號數(逐字比)'),
                  L.get('清單裡不在庫裡的帳號數'), mine, L.get('用 in 比會誤中的(b11_ed 在 b11_ed2 字串裡)'), fhead(J))))
    g2 = f.get('② 打不在清單裡的帳號:框仍開著 / 錯誤字不空 / assign POST 筆數') or [None, None, None]
    subs.append(('② 打一個不在清單裡的帳號 ⇒ 按不下去、框仍開著、該支 POST 0 筆', ok(g2[0] is True and g2[1] is True and g2[2] == 0),
                 '框仍開著 %s、框裡錯誤字不空 %s、/assign POST %s 筆' % tuple(g2)))
    g3 = f.get('③ 打清單內的帳號:回應 / #msg 含顯示名 / #msg class') or [None, None, None]
    subs.append(('③ 打清單內的帳號 ⇒ 200 且訊息含該人顯示名', ok(g3[0] == 200 and g3[1] is True),
                 '打 b11_ed:回應 %s、#msg 含顯示名【B11編輯甲】%s、class %s' % tuple(g3)))
    g4 = f.get('④ ie_assignments 該 (header, b11_ed) 列在') or {}
    subs.append(('④ 回頭查分派表:改看該 (header, user) 那一列在不在(INSERT OR IGNORE ⇒ 列數不變不等於沒生效)', ok(bool(g4) and all(v == 1 for v in g4.values())),
                 'B 的 header %s 個;ie_assignments 該 (header, b11_ed) 那一列逐 header %s;總列數 %s' % (f.get('B 的 header 數'), list(g4.values()), f.get('④ ie_assignments 總列數_前後'))))
    return subs, '實得:`第11批_結果.jsonl` 第 14 段,%s;量測 9_待刪\\032_recheck\\b11_func.json(沙盒帳號,庫複本裡的帳號名不落檔)' % datetime.date.today().isoformat()


def seg15():
    J = func()
    f = J['功能07']
    subs = []
    subs.append(('① 改名 → 列表那一格逐字變成新名 → 重整仍是新名 → model 該列 name 逐字相同',
                 ok('ctx-manage' in f['右鍵選單項(C)'] and f.get('改鍵 回應') == 200 and f['列表那一格(td.mk)逐字 = 新名'] is True
                    and f['重整後列表那一格逐字 = 新名'] is True and f['model 該列 model_key 逐字 = 新名'] is True),
                 '沙盒 manager 右鍵【Model 管理】→ 落在 %s → 那一塊【改鍵】鈕 %d 顆 → 填【%s】回應 %s;列表 td.mk 逐字 = 新名 %s、重整後 %s;model 該列 model_key 逐字相同 %s(model 沒有字面叫 name 的欄 %s;改的那一個名字就是 model_key)%s' %
                 (f['按下去之後落在'], f['那一頁 C 那一塊的【改鍵】鈕數'], J['我建的名字']['改鍵'], f.get('改鍵 回應'), f['列表那一格(td.mk)逐字 = 新名'],
                  f['重整後列表那一格逐字 = 新名'], f['model 該列 model_key 逐字 = 新名'], f['model 有沒有 name 這一欄'], fhead(J))))
    m0, m1 = f['model_ie_process C(列數, 逐格 sha)_前後']
    subs.append(('② model_ie_process 列數與逐格一格不變', ok(m0 == m1 and m0[0] > 0), 'model_ie_process C (列數, 逐格 sha) %s → %s(有 %d 列,不是空表)' % (m0, m1, m0[0])))
    return subs, '實得:`第11批_結果.jsonl` 第 15 段,%s;量測 9_待刪\\032_recheck\\b11_func.json' % datetime.date.today().isoformat()


SEGS = {i: f for i, f in enumerate([seg01, seg02, seg03, seg04, acc_missing('27-9'), seg06, seg07, acc_missing('28-8'), seg09,
                                    seg10, seg11, seg12, seg13, seg14, seg15], 1)}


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
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    items = json.load(io.open(LIST, encoding='utf-8'))['items']
    h = head()
    done = done_map()
    ls0 = B9.live_sha()
    for k in a.seg or sorted(SEGS):
        if not a.redo and not a.dry and k in done and done[k].get('head') == h and done[k]['verdict'] != '檢查程式錯(不計)':
            print('第 %d 段 / 共 %d 段:已跑過(%s),不重跑' % (k, len(items), done[k]['verdict']))
            continue
        it = items[k - 1]
        print('第 %d 段 / 共 %d 段:%s' % (k, len(items), it['id']), flush=True)
        try:
            subs, note = SEGS[k]()
        except Exception as e:
            import traceback
            subs, note = [('檢查程式', '程式錯', '%s: %s | %s' % (type(e).__name__, str(e)[:300], traceback.format_exc()[-900:]))], ''
        v = B9.verdict(subs) if all(s[1] in (P, F, X) for s in subs) else '檢查程式錯(不計)'
        rec = {'seg': k, 'n': it['n'], 'id': it['id'], 'line': it['line'], 'verdict': v, 'head': h,
               'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'subs': [{'k': s[0], 'r': s[1], 'got': s[2] if isinstance(s[2], str) else json.dumps(s[2], ensure_ascii=False, default=str)} for s in subs], 'note': note}
        for s in subs:
            print('   %s %s —— %s' % (s[1], s[0], str(s[2])[:1200]))
        print('   ⇒ %s%s' % (v, ('  註:' + note) if note else ''), flush=True)
        if not a.dry:
            io.open(RES, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
    ls1 = B9.live_sha()
    print('5140 真庫 sha256 前 16:開場 %s / 收尾 %s(不變 = %s)' % (ls0, ls1, ls0 == ls1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
