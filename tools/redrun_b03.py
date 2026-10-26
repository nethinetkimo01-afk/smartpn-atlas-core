# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 3 批(第 21~30 條;「查 · 已實作退回」判已實作的先跑)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py。
量測借「查 · 已實作退回」第 4、5 批那一支(acc_032_recheck_b04 / b05 的 segNN)。它們讀的落檔(HTTP 層 b04/b05_http_main.json、
真畫面 b04_saveas / roles / flow、b05_review_main.json)一律在 HEAD 樹複本(基線)與破壞過的樹複本上**重新量**
(tools\\redrun_probe.py 另起一個行程跑原 probe / http 工具,樹與落檔夾換成 `9_待刪\\redrun\\b03\\<tag>\\`),不沿用第 4、5 批舊落檔。
病一律下在樹複本上;http 工具自己的病案(R01~R04 / BR01~BR04 / CR01~CR04)走它自己的 red_tree(assert 恰好改到 1 處),
本批另加的病(REDRUN_PATCH)同一條路。改前快照(_待Jim刪除 的 *_ORIG)只在記憶體內換成破壞過的複本。
要開瀏覽器的段(22、25、26、28、29、30)經 heavy.py run 4 起;HTTP 層不開瀏覽器、不起服務(Flask test_client)。
用法:python tools\\redrun_b03.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import copy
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
import acc_032_recheck_b04 as B4        # noqa: E402
import acc_032_recheck_b05 as B5        # noqa: E402

P, F, X = R.P, R.F, R.X
SPEC = R.SPEC
PY = sys.executable
CACHE = {}


def box(tag):
    d = os.path.join(R.BOX, 'b03', tag)
    return d


def cleanup(*ps):
    for p in ps:
        if p and os.path.isdir(p):
            R.rmtree(p)
        elif p and os.path.isfile(p):
            os.remove(p)


def probe(mod, fn, tag, mutate=None, args=(), patch=None, rename=None):
    """在 HEAD 樹複本(mutate 過)上另起一個行程跑原 probe;同一趟同一 tag 只跑一次。回 (落檔夾, 造上去的實得)。
    patch = {案名: [檔, 原句, 改成]}(走 http 工具自己的 red_tree);rename = {產出檔名: 判定段讀的檔名}。"""
    if tag in CACHE:
        return CACHE[tag]
    d = box(tag)
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    t = R.tree('b03_' + tag)
    made = mutate(t) if mutate else '原樣'
    env = dict(os.environ)
    env.pop('DOORBELL_CHILD', None)
    if patch:
        env['REDRUN_PATCH'] = json.dumps(patch, ensure_ascii=False)
    a = [x.replace('<D>', d) for x in args]
    r = subprocess.run([PY, os.path.join(HERE, 'redrun_probe.py'), mod, fn, t, d] + a, env=env,
                       capture_output=True, encoding='utf-8', errors='replace', timeout=3000)
    io.open(os.path.join(d, '_probe.log'), 'w', encoding='utf-8').write('rc=%s\n%s\n--- stderr\n%s' % (r.returncode, r.stdout[-6000:], r.stderr[-6000:]))
    for src, dst in (rename or {}).items():
        if src != dst and os.path.exists(os.path.join(d, src)):     # 基線 case=None 時 src = dst(同一檔),不拷
            shutil.copyfile(os.path.join(d, src), os.path.join(d, dst))
    print('   probe %s %s %s → rc=%s(%s)' % (mod, fn, tag, r.returncode, made if isinstance(made, str) else made[1][:60]), flush=True)
    cleanup(t)
    for x in os.listdir(d):                           # http 工具 red_tree 拷出來的樹(b04_red_* / b05_red_*)與沙盒庫,判定段用不到
        p = os.path.join(d, x)
        if os.path.isdir(p) and re.match(r'b0[45]_(red|tree)_', x):
            R.rmtree(p)
    CACHE[tag] = (d, made)
    return CACHE[tag]


def judged(mod, fn, d, **kw):
    with R.swap(mod, BOX=d, **kw):
        return R.run(fn)


def edit_f(rel, old, new, count=1):
    return lambda t: R.edit(os.path.join(t, rel), old, new, count)


def bak_swap(mod, name, fn_text):
    """mod.bak(name) 換成破壞過的那一份(記憶體內);其他名字照原樣。"""
    real = mod.bak

    def f(n):
        s = real(n)
        return fn_text(s) if n == name and s else s
    return f


def _anyflip(name, how, base, broken):
    """驗收欄沒有對應子項的那一道:照跑全部子項,任一子項 基線過 → 不合 = 有效翻紅;全部仍過 = 不翻紅(這一條的驗收看不到這種病)。"""
    if base[0] is None or broken[0] is None:
        return R.cant(name, how, '量測程式例外:%s' % (base[1] or broken[1]))
    fl = [i + 1 for i, s in enumerate(base[0]) if s[1] == P and i < len(broken[0]) and broken[0][i][1] == F]
    return {'道': name + '(本條驗收欄沒有直接對應的子項,照跑全部子項)', '造法': how, '造上去': how, '指定子項': ['任一'],
            '判': R.OK if fl else R.NOFLIP, '理由': '翻成不合的子項 %s' % (fl or '無 ⇒ 本條驗收看不到這種病'),
            '各子項 基線→破壞後': R.flips(base, broken), '破壞後 指定子項實得': []}


# ───────────── HTTP 層(b04 / b05 http)─────────────
def h4(tag, patch=None, case=None):
    args = ['--out', '<D>\\b04_http_main.json'] + (['--patch', case] if case else [])
    return probe('acc_032_recheck_b04_http', 'main', 'h4_' + tag, args=args, patch=patch)


def h5(tag, patch=None, case=None):
    args = ['--out', '<D>\\b05_http_main.json'] + (['--patch', case] if case else [])
    return probe('acc_032_recheck_b05_http', 'main', 'h5_' + tag, args=args, patch=patch)


def r5(tag, case=None, patch=None):
    """b05 review 真畫面;病案 case 走 b05_http 的 red_tree。產出 b05_review_<case or main>.json → 改名 b05_review_main.json。"""
    return probe('acc_032_recheck_b05_probe', 'review:%s' % case if case else 'review', 'r5_' + tag, patch=patch,
                 rename={'b05_review_%s.json' % (case or 'main'): 'b05_review_main.json'})


def both5(tag, case=None, patch=None, front_only=False):
    """b05 判定段要 http + review 兩份放同一夾;front_only 的病(只動 review_queue.html)http 用基線那一份。"""
    dh, _ = h5('main') if front_only else h5(tag, patch=patch, case=case)
    dr, _ = r5(tag, case=case, patch=patch)
    d = box('b5j_' + tag)
    os.makedirs(d, exist_ok=True)
    shutil.copyfile(os.path.join(dh, 'b05_http_main.json'), os.path.join(d, 'b05_http_main.json'))
    if os.path.exists(os.path.join(dr, 'b05_review_main.json')):
        shutil.copyfile(os.path.join(dr, 'b05_review_main.json'), os.path.join(d, 'b05_review_main.json'))
    return d


# ───────────── 21 · SPEC §5-10-6(b04 seg02;不開瀏覽器)─────────────
def seg01():
    base = R.run(B4.seg02)
    out = []
    sp = R.spec_copy('b03s21a', '\n### 5-10-6 ', '\n### 5-10-6x ')
    with R.swap(B4, SPEC=sp), R.swap(B4.REG, SPEC=sp):
        out.append(R.dao('M1 節次表拿掉 5-10-6', '10_SPEC.md 複本「### 5-10-6 」標題改掉', base, R.run(B4.seg02), [0], '5-10-6 → 5-10-6x'))
    cleanup(sp)
    s = R.rd(SPEC)
    a, b = R.sec_span(s, r'5-9-13-10 ')
    row = [ln for ln in s[a:b].split('\n') if '| `5-10-6` |' in ln][0]
    sp = R.spec_copy_sec('b03s21b', r'5-9-13-10 ', row, row.replace('**可登記**', '**不可登記**', 1))
    with R.swap(B4, SPEC=sp), R.swap(B4.REG, SPEC=sp):
        out.append(R.dao('M2 節次 = 5-10-6 的列裁改成非【可登記】', '10_SPEC.md 複本 5-9-13-10 第一列 5-10-6 裁 可登記 → 不可登記', base, R.run(B4.seg02), [1], '可登記 → 不可登記'))
    cleanup(sp)
    o = '不得共用同一句'
    n = R.rd(SPEC)[slice(*R.sec_span(R.rd(SPEC), r'^### 5-10-6 '))].count(o)
    sp = R.spec_copy_sec('b03s21c', r'^### 5-10-6 ', o, '(redrun 拿掉)', count=n)
    with R.swap(B4, SPEC=sp), R.swap(B4.REG, SPEC=sp):
        out.append(R.dao('M3 本節【一】三條規則之一從本文拿掉', '10_SPEC.md 複本 5-10-6 本文「不得共用同一句」拿掉(%d 處)' % n, base, R.run(B4.seg02), [2], '拿掉一條'))
    cleanup(sp)
    sp = os.path.join(R.BOX, 'spec_b03s21d.md')
    shutil.copyfile(SPEC, sp)
    t = R.rd(sp)
    a, b = R.sec_span(t, r'^### 5-10-6 ')
    i = t.index('\n', a) + 1
    R.wr(sp, t[:i] + '命中 = 0(redrun 預先寫)\n' + t[i:])
    with R.swap(B4, SPEC=sp), R.swap(B4.REG, SPEC=sp):
        out.append(R.dao('M4 本節預先寫命中 0', '10_SPEC.md 複本 5-10-6 標題下一行插「命中 = 0」', base, R.run(B4.seg02), [3], '+ 命中 = 0'))
    cleanup(sp)
    return out, ''


# ───────────── 22 · SPEC §2-3(重複號 #2)(b04 seg04;瀏覽器 saveas)─────────────
def seg02():
    d0, _ = probe('acc_032_recheck_b04_probe', 'saveas', 'sa_base')
    base = judged(B4, B4.seg04, d0)
    out = []
    for tag, name, mut, idx in (
            ('sa_hide', '① #btn-save-as 藏起來(offsetParent = null)', edit_f('ie_model_edit.html', '</head>', '<style>#btn-save-as{display:none!important}</style>\n</head>'), [0]),
            ('sa_en', '③ 三語之一(en)另存鈕字清空', edit_f('atlas_i18n.js', "'btn.saveas':    { zh: '另存新版',  en: 'Save as new version',",
                                                           "'btn.saveas':    { zh: '另存新版',  en: '',"), [1]),
            ('sa_noprompt', '④ 按【另存新檔】不跳輸入框', edit_f('ie_model_edit.html', "  const name = await AtlasDialog.prompt({\n    title: AtlasI18n.t('btn.saveas'),",
                                                                  "  const name = 'redrun不跳框' || ({\n    title: AtlasI18n.t('btn.saveas'),"), [2]),
            ('sa_stay', '⑤ 新版改一格,舊版跟著變(另存後不切到新版)', edit_f('ie_model_edit.html', '    STAGE_ID = r.stage_id || r.id || STAGE_ID;     // ★切到新版',
                                                                       '    STAGE_ID = STAGE_ID;     // redrun 破壞⑤:不切到新版'), [3])):
        d, made = probe('acc_032_recheck_b04_probe', 'saveas', tag, mutate=mut)
        out.append(R.dao(name, 'HEAD 樹複本:%s;沙盒站 editor 走殼真畫面(probe saveas 原樣)' % name, base, judged(B4, B4.seg04, d), idx, made))
    out.append(R.cant('② 分母 = 0(可編輯的版一顆都沒有)', '—', 'probe saveas 自己用產品 API 造母體(分派給 editor、開一版);要讓分母 = 0 得改量表的造母體那一段,不是對受測物下病 ⇒ 本道沒造'))
    return out, '基線用同一支 probe saveas 在 HEAD 樹複本上重量'


# ───────────── 23 · SPEC §8-2-b-1(b04 seg06;HTTP 層 + 改前快照)─────────────
K1A = ('flask_backend/app.py', "                _any = (None if _e else\n                        db.model_stage_approved_any_at(model_id, s['id']))",
       "                _any = None")
STAGE_LABEL = 'function stageLabel(s){'


def seg03():
    d0, _ = h4('main')
    base = judged(B4, B4.seg06, d0)
    out = []
    d, _ = h4('k1a', patch={'XK1A': K1A}, case='XK1A')
    out.append(R.dao('① K1a 不帶 eolr 時不再問任何一個 EOLR', 'HEAD 樹複本 app.py api_model_ie_stages:_any 一律 None(http 工具 red_tree,assert 恰好 1 處)', base, judged(B4, B4.seg06, d), [0], 'XK1A'))
    # ② ③:本條驗收欄(K1a / 條 4 / 條 5)沒有量這兩點 ⇒ 照樣下病、照跑本條驗收,看它翻不翻(不只寫「沒有子項」)
    for tag, name, case, pt in (('k7', '② badge 與綠字不一致(approved_eolr 一律 True)', 'XK7', K7P),
                                ('k2', '③ badge_date 取 submitted_at', 'XK2', K2P),
                                ('k5', '③ was_approved 的 badge_date 回空', 'XK5', K5P)):
        d, _ = h4(tag, patch={case: pt}, case=case)
        out.append(_anyflip(name, 'http 工具病案 %s' % case, base, judged(B4, B4.seg06, d)))
    with R.swap(B4, bak=bak_swap(B4, '20260915__C987_ORIG__ie_model_edit.html',
                                 lambda s: s.replace(STAGE_LABEL, STAGE_LABEL + "if(s&&s.is_approved)return 'approved';", 1))):
        out.append(R.dao('④ 前端 stageLabel() 自己重判', 'C987_ORIG(收尾後)ie_model_edit.html 快照(記憶體內)stageLabel() 開頭多一句自己判 approved', base, judged(B4, B4.seg06, d0), [1], '+ 自判一句'))
    d, _ = h4('r04', case='R04')
    out.append(R.dao('⑤ 條 5 補寫 is_approved(R04)', 'http 工具病案 R04(api_model_ie_stages 回 approved 時 UPDATE model_ie_stage SET is_approved=1)', base, judged(B4, B4.seg06, d), [2], 'R04'))
    key = "s['can_delete'] = not db.model_stage_ever_approved(model_id, s['id'])"
    with R.swap(B4, bak=bak_swap(B4, '20260915__C984_RED_ORIG__app.py', lambda s: s.replace(key, "s['can_delete'] = True", 1))):
        out.append(R.dao('⑤ 條 5 不動清單 can_delete 被改', 'C984_RED_ORIG(收尾後)app.py 快照(記憶體內)can_delete 那一行改成 True', base, judged(B4, B4.seg06, d0), [3], 'can_delete → True'))
    return out, '基線 = http 工具在 HEAD 樹複本上重量的 b04_http_main.json'


# ───────────── 24 · SPEC §8-2-b-2(b04 seg07;HTTP 層)─────────────
K2P = ('flask_backend/app.py', "                s['badge'], s['badge_date'] = 'approved', (_arow or {}).get('approved_at')",
       "                s['badge'], s['badge_date'] = 'approved', (_arow or {}).get('submitted_at')")
K5P = ('flask_backend/app.py', "                        s['badge'], s['badge_date'] = 'was_approved', _was",
       "                        s['badge'], s['badge_date'] = 'was_approved', None")
K7P = ('flask_backend/app.py', "            s['approved_eolr'] = bool(_appr and int(s['id']) == int(_appr))",
       "            s['approved_eolr'] = True")
KI = {k: i for i, k in enumerate(['K0', 'K1', 'K1a', 'K2', 'K3', 'K4', 'K5', 'K6', 'K7', 'K8', 'K9'])}


def seg04():
    d0, _ = h4('main')
    base = judged(B4, B4.seg07, d0)
    out = []
    for tag, name, case, patch, ks in (
            ('r01', 'K1 通過版 badge 不再是 approved(R01:改讀 is_approved)', 'R01', None, ['K1', 'K2', 'K6']),
            ('k1a', 'K1a 不帶 eolr 時改讀 model_ie_stage(_any 一律 None)', 'XK1A', {'XK1A': K1A}, ['K1a']),
            ('k2', 'K2 badge_date 取 submitted_at', 'XK2', {'XK2': K2P}, ['K2']),
            ('r03', 'K3 三態一律回 approved(R03)', 'R03', None, ['K3', 'K6']),
            ('r02', 'K4 反審核後回 draft(R02)', 'R02', None, ['K4', 'K5', 'K6']),
            ('k5', 'K5 反審核那一顆 badge_date 回空', 'XK5', {'XK5': K5P}, ['K5']),
            ('k7', 'K7 approved_eolr 一律 True', 'XK7', {'XK7': K7P}, ['K7']),
            ('r04', 'K8 修法改成補寫 is_approved(R04)', 'R04', None, ['K8'])):
        d, _ = h4(tag, patch=patch, case=case)
        out.append(R.dao(name, 'http 工具病案 %s(樹複本只改一處,assert 改到);同一支量表重跑' % case, base, judged(B4, B4.seg07, d), [KI[k] for k in ks], case))
    line = None
    with R.swap(B4, bak=bak_swap(B4, '20260915__C987_ORIG__ie_model_edit.html', lambda s: s.replace(STAGE_LABEL, STAGE_LABEL + ' ', 1))):
        out.append(R.dao('K9 stageLabel() 那一行改一字', 'C987_ORIG 快照(記憶體內)stageLabel 那一行多一個空白', base, judged(B4, B4.seg07, d0), [KI['K9']], line or '+空白'))
    out.append(R.cant('K0 沙盒只留通過版或只留沒通過過的版', '—', 'K0 的母體是量表自己用產品 API 造的(分派 → 送審 → 通過 → 另存 / 反審核);要讓母體只剩一種得改量表的造母體步驟,不是對受測物下病 ⇒ 本道沒造'))
    return out, '各病案只比指定的 K;其他 K 跟著翻見「各子項 基線→破壞後」'


# ───────────── 25 · SPEC §8-4(b04 seg10;瀏覽器 roles)─────────────
def seg05():
    d0, _ = probe('acc_032_recheck_b04_probe', 'roles', 'ro_base')
    base = judged(B4, B4.seg10, d0)
    out = []
    names = [s[0] for s in (base[0] or [])]
    vi = [i for i, n in enumerate(names) if n == 'viewer · 按得動什麼']
    d, made = probe('acc_032_recheck_b04_probe', 'roles', 'ro_viewer',
                    mutate=edit_f('ie_model_edit.html', "READONLY = !me.user || !['data_entry'].includes(me.user.role);",
                                  "READONLY = !me.user || !['data_entry','read_only'].includes(me.user.role);"))
    out.append(R.dao('① viewer 多出可改入口(編輯頁可填)', 'HEAD 樹複本 ie_model_edit.html READONLY 判斷把 read_only 也當成可編輯;四角色真畫面(probe roles 原樣)', base,
                     judged(B4, B4.seg10, d), vi, made))
    s = R.rd(SPEC)
    row = '| **admin(Jim)** | 系統預設 | 建 manager |'
    sp = R.spec_copy_sec('b03s25', r'^## 8-4 權限', row, row.replace('建 manager', '建 manage'))
    with R.swap(B4, SPEC=sp):
        out.append(R.dao('③ 10_SPEC 複本改本表一個字', '10_SPEC.md 複本 8-4 表 admin 那一列「建 manager」刪一字;對版本線逐行比', base, judged(B4, B4.seg10, d0), [0], '建 manager → 建 manage'))
    cleanup(sp)
    g = R.patched(B4.seg10, [("    for role in ('admin', 'manager', 'editor', 'viewer'):", "    for role in ('admin', 'manager'):")])
    wk = judged(B4, g, d0)
    allp = wk[0] is not None and all(x[1] == P for x in wk[0])
    out.append({'道': '① 只量一兩個角色 ⇒ 必判不算數', '造法': '量測函式複本:四角色迴圈只留 admin / manager(判準破壞)', '造上去': '四角色 → 兩角色',
                '指定子項': ['整條'], '判': R.NOFLIP if allp else R.OK,
                '理由': '少量兩個角色之後整條子項 %s(%d 項)⇒ %s' % ('全過' if allp else '有不合', len(wk[0] or []), '判準抓不到少量 = 不翻紅' if allp else '有翻'),
                '各子項 基線→破壞後': None, '破壞後 指定子項實得': ['子項數 %d → %d' % (len(base[0] or []), len(wk[0] or []))]})
    out.append(R.cant('② 判準拿本表(不以 8-4-12 為準)去判【看得到什麼】', '—', '【看得到什麼】的期望值寫在 probe roles 裡(照 8-4-12);8-4 表與 8-4-12 在哪一格不同,執行端這一輪沒逐格量 ⇒ 造不出單一破壞'))
    return out, ''


# ───────────── 26 · SPEC §2-4(重複號 #2)(b04 seg14;瀏覽器 flow)─────────────
def seg06():
    d0, _ = probe('acc_032_recheck_b04_probe', 'flow', 'fl_base')
    base = judged(B4, B4.seg14, d0)
    out = []
    for tag, name, mut, idx in (
            ('fl_btn', '① 拿掉 #btn-review-queue 的字', edit_f('atlas_i18n.js', "'list.reviewq':  { zh: '🗂 審核佇列',", "'list.reviewq':  { zh: '',"), [0]),
            ('fl_401', '② /ie/reviews 回 401', edit_f('flask_backend/app.py', "    return send_from_directory('..', 'review_queue.html')\n\n@app.route('/ie/matrix')",
                                                    "    return ('', 401)\n\n@app.route('/ie/matrix')"), [1]),
            ('fl_editor', '③ editor 看得見那一顆', edit_f('ie_list.html', "rq.style.display = CAN_MANAGE()? '':'none';", "rq.style.display = '';"), [2]),
            ('fl_en', '④ 三語之一(en)那一顆字清空', edit_f('atlas_i18n.js', "en: '🗂 Review queue',", "en: '',"), [3]),
            ('fl_noreason', '⑤ 駁回不填原因也送得出去', edit_f('review_queue.html', "    okText:'駁回'});", "    okText:'駁回', allowEmpty:true});"), [4])):
        d, made = probe('acc_032_recheck_b04_probe', 'flow', tag, mutate=mut)
        out.append(R.dao(name, 'HEAD 樹複本:%s;沙盒站整條真畫面(probe flow 原樣)' % name, base, judged(B4, B4.seg14, d), idx, made))
    return out, '基線用同一支 probe flow 在 HEAD 樹複本上重量'


# ───────────── 27 · SPEC §8-4-8-b-1(b04 seg15;HTTP 層 + 改前快照)─────────────
VOID_BLIND = ('flask_backend/database.py', "            void = False\n            if r.get('status') == 'approved' and r.get('model_stage_id') is not None:",
              "            void = r.get('model_stage_id') is None\n            if r.get('status') == 'approved' and r.get('model_stage_id') is not None:")
UPD_ROW = ('flask_backend/database.py', "        new_id = cur.lastrowid\n",
           "        new_id = cur.lastrowid\n        conn.execute(\"UPDATE ie_review SET status='unapproved' WHERE id=?\", (review_id,))\n")


def seg07():
    d0, _ = h4('main')
    base = judged(B4, B4.seg15, d0)
    out = []
    d, _ = h4('blind', patch={'XBLIND': VOID_BLIND}, case='XBLIND')
    out.append(R.dao('條 5 model_stage_id 空的列 approval_void = True', 'HEAD 樹複本 database.py get_reviews:盲區列 void 改 True(http 工具 red_tree)', base, judged(B4, B4.seg15, d), [0], 'XBLIND'))
    d, _ = h4('upd', patch={'XUPD': UPD_ROW}, case='XUPD')
    out.append(R.dao('條 3 反審核時 UPDATE 原那一列', 'HEAD 樹複本 database.py unapprove_review 插一句 UPDATE 原列(同 b05 BR04)', base, judged(B4, B4.seg15, d), [1], 'XUPD'))
    nm = '20260915__C986_ORIG__review_queue.html'
    with R.swap(B4, bak=bak_swap(B4, nm, lambda s: '\n'.join(ln.replace('反審核', '反審核 ', 1) if ('反審核' in ln and ('<button' in ln or 'onclick' in ln)) else ln
                                                              for ln in s.split('\n')))):
        out.append(R.dao('條 6 順手改到反審核鈕那一行', 'C986_ORIG(收尾後)review_queue.html 快照(記憶體內)反審核鈕那幾行多一個空白', base, judged(B4, B4.seg15, d0), [2], '+空白'))
    with R.swap(B4, bak=bak_swap(B4, nm, lambda s: s.replace('</style>', '.st-unapproved{color:#999}\n</style>', 1))):
        out.append(R.dao('條 6 補了 .st-unapproved', 'C986_ORIG 快照(記憶體內)加一支 .st-unapproved CSS', base, judged(B4, B4.seg15, d0), [3], '+ .st-unapproved'))
    with R.swap(B4, bak=bak_swap(B4, nm, lambda s: s.replace('function loadQueue(', 'function loadQueue( ', 1) if 'function loadQueue(' in s
                                       else s.replace('async function loadQueue(', 'async function loadQueue( ', 1))):
        out.append(R.dao('條 6 動了 loadQueue()', 'C986_ORIG 快照(記憶體內)loadQueue 定義行多一個空白', base, judged(B4, B4.seg15, d0), [4], '+空白'))
    with R.swap(B4, bak=bak_swap(B4, '20260915__C986_ORIG_flask_backend__app.py', lambda s: s.replace("s['approved_eolr'] = bool(", "s['approved_eolr'] =  bool(", 1))):
        out.append(R.dao('條 6 動了 8-2-b 那一支', 'C986_ORIG app.py 快照(記憶體內)api_model_ie_stages 裡多一個空白', base, judged(B4, B4.seg15, d0), [5], '+空白'))
    # 條 1 / 2 / 4(畫面層):本條驗收欄抄的是條 5 後半與條 6 ⇒ 照樣在樹複本下病、重跑本條量測(http 層 + 改前快照),看翻不翻
    for tag, name, rel, a, b in (
            ('void_green', '條 1 / 2 已不是通過版仍畫綠', 'review_queue.html', "${r.approval_void?' st-approved-void':''}", ''),
            ('void_text', '條 2 動作欄字改掉', 'review_queue.html', "${stName[r.status]||esc(r.status)}</span>", "${r.approval_void?'已作廢':(stName[r.status]||esc(r.status))}</span>"),
            ('void_self', '條 4 review_queue.html 自己判綠灰', 'review_queue.html', "${r.approval_void?' st-approved-void':''}", "${(r.status==='approved'&&!r.reviewed_at)?' st-approved-void':''}")):
        d, _ = h4(tag, patch={'X' + tag.upper(): [rel, a, b]}, case='X' + tag.upper())
        out.append(_anyflip(name, 'HEAD 樹複本 %s(http 工具 red_tree)' % rel, base, judged(B4, B4.seg15, d)))
    return out, ''


# ───────────── 28 · SPEC §8-4-8-b-2(b05 seg01;HTTP 層 + 真畫面 review)─────────────
KB = {k: i for i, k in enumerate(['K0', 'K1', 'K2', 'K3', 'K4', 'K5', 'K6', 'K7', 'K8', 'K9'])}


def seg08():
    d0 = both5('main')
    base = judged(B5, B5.seg01, d0)
    out = []
    sets = {}
    for case, front in (('BR01', False), ('BR02', False), ('BR03', True), ('BR04', False)):
        d = both5(case.lower(), case=case, front_only=front)
        broken = judged(B5, B5.seg01, d)
        exp = sorted(B5.EXP_B[case])
        out.append(R.dao('%s 紅向清單應翻 %s' % (case, exp), 'b05 http 工具病案 %s(%s);同一支量表重跑 http + 真畫面' % (case, '只動 review_queue.html,http 用基線' if front else 'http 與真畫面同一顆病'),
                         base, broken, [KB[k] for k in exp], case))
        if broken[0]:
            sets[case] = sorted(k for k, i in KB.items() if i < len(broken[0]) and base[0] and base[0][i][1] == P and broken[0][i][1] == F)
    same = sets.get('BR01') is not None and sets.get('BR01') == sets.get('BR02')
    out.append({'道': 'R01 與 R02 翻出的 K 集合不得相同(相同 = 那一格沒被讀到)', '造法': '比上面兩案實際翻紅的集合', '造上去': '—', '指定子項': [],
                '判': R.NOFLIP if same else R.OK, '理由': 'BR01 實際翻 %s / BR02 實際翻 %s' % (sets.get('BR01'), sets.get('BR02')),
                '各子項 基線→破壞後': None, '破壞後 指定子項實得': [json.dumps(sets, ensure_ascii=False)]})
    with R.swap(B5, bak=bak_swap(B5, '20260915__C986_ORIG__review_queue.html', lambda s: '\n'.join(ln.replace('反審核', '反審核 ', 1) if ('反審核' in ln and ('<button' in ln or 'onclick' in ln)) else ln
                                                                                    for ln in s.split('\n')))):
        out.append(R.dao('K9 review_queue.html 反審核鈕那一行改一字', 'C986_ORIG 快照(記憶體內)那幾行多一個空白', base, judged(B5, B5.seg01, d0), [KB['K9']], '+空白'))
    out.append(R.cant('K0 母體造成只剩一種', '—', 'K0 母體由量表用產品 API 造(A 通過、W 通過後反審核);要只剩一種得改量表造母體步驟,不是對受測物下病 ⇒ 本道沒造'))
    return out, '基線 = 同一支 http + review 在 HEAD 樹複本上重量'


# ───────────── 29 · SPEC §8-4-8-c-1(b05 seg04;HTTP 層 + 真畫面 review)─────────────
COND = "(CAN_AUDIT_C1032() && r.status==='approved' && !r.approval_void)"


def seg09():
    d0 = both5('main')
    base = judged(B5, B5.seg04, d0)
    out = []
    for tag, name, case, patch, front, idx in (
            ('c1_nobtn', '① 仍是通過版的 approved 列沒有反審核鈕', 'XNOBTN', {'XNOBTN': ['review_queue.html', COND, '(false)']}, True, [0]),
            ('cr03', '② 其它列也有那一格(CR03:前端只讀 status)', 'CR03', None, True, [1]),
            ('cr01', '③ 後端對已不是通過版的列不擋(CR01)', 'CR01', None, False, [2]),
            ('cr04', '③ 擋下仍 INSERT 一列(CR04)', 'CR04', None, False, [2]),
            ('c1_blind', '④ model_stage_id 空的列那顆鈕消失', 'XBLINDBTN', {'XBLINDBTN': ['review_queue.html', COND, COND[:-1] + ' && r.model_stage_id!=null)']}, True, [3])):
        d = both5(tag, case=case, patch=patch, front_only=front)
        out.append(R.dao(name, 'b05 http 工具 red_tree 病案 %s(%s)' % (case, '只動 review_queue.html,http 用基線' if front else 'http 與真畫面同一顆病'),
                         base, judged(B5, B5.seg04, d), idx, case))
    return out, '③ CR04:驗收欄要另量 ie_review 真的多一列 —— 第 ③ 子項本身比的就是 ie_review 前後列數(見破壞後實得)'


# ───────────── 30 · SPEC §8-4-8-c-2(b05 seg05;HTTP 層 + 真畫面 review)─────────────
MI = {k: i for i, k in enumerate(['M0', 'M1', 'M2', 'M3', 'M4', 'M5', 'M6', 'M7', 'M8', 'M9'])}


def seg10():
    d0 = both5('main')
    base = judged(B5, B5.seg05, d0)
    out = []
    for case, front in (('CR01', False), ('CR02', False), ('CR03', True), ('CR04', False)):
        d = both5(case.lower(), case=case, front_only=front)
        exp = sorted(B5.EXP_C[case])
        out.append(R.dao('%s 紅向清單應翻 %s' % (case, exp), 'b05 http 工具病案 %s;同一支量表重跑' % case, base, judged(B5, B5.seg05, d), [MI[k] for k in exp], case))
    with R.swap(B5, bak=bak_swap(B5, '20260915__C986_RED_ORIG__review_queue.html', lambda s: s.replace('<span class="st st-$', '<span  class="st st-$', 1))):
        out.append(R.dao('M9 徽章那一行改一字', 'C986_RED_ORIG 快照(記憶體內)徽章那一行多一個空白', base, judged(B5, B5.seg05, d0), [MI['M9']], '+空白'))
    out.append(R.cant('M0 母體造成只剩一種', '—', '同第 28 條 K0:母體由量表造,不是對受測物下病 ⇒ 本道沒造'))
    return out, 'CR03 依 8-4-8-c-5 更正二改用只讀探針:本批沿用 b05 probe review 的 M7(按下去之後同一列鈕);那一按只在沙盒庫'


SEGS = {1: (seg01, False), 2: (seg02, True), 3: (seg03, False), 4: (seg04, False), 5: (seg05, True),
        6: (seg06, True), 7: (seg07, False), 8: (seg08, True), 9: (seg09, True), 10: (seg10, True)}

if __name__ == '__main__':
    sys.exit(R.main(3, SEGS, sys.argv[1:]))
