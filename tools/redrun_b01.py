# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 1 批(第 1~10 條;031 第四項第 2 點:「查 · 已實作退回」判已實作的先跑)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py。
量測一律借「查 · 已實作退回」原本那一支(第 1~3 批 acc_032_recheck_b0N.segMM),只把它讀的路徑換成 `9_待刪\\redrun\\` 的複本;
破壞只在複本上(10_SPEC 複本 / HEAD 樹複本 / 落檔複本),真庫只做線上複本。要開瀏覽器的段(1、2、5、6、7)經 heavy.py run 4 起。
用法:python tools\\redrun_b01.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import copy
import io
import json
import os
import re
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R          # noqa: E402
import acc_031_sample as A          # noqa: E402
import acc_032_recheck_b01 as B1    # noqa: E402
import acc_032_recheck_b02 as B2    # noqa: E402
import acc_032_recheck_b03 as B3    # noqa: E402

P, F = R.P, R.F
ROLES = ['editor', 'manager', 'viewer', 'admin']


def box(*a):
    p = os.path.join(R.BOX, 'b01', *a)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def ui(fn, root, port):
    """量測函式裡的 A.Sandbox 起在 root(樹複本)上、埠改 port;A.BOX 改指 redrun。"""
    src_port = re.search(r'A\.Sandbox\((\d+)\)', getattr(fn, '_redrun_src', None) or R.textwrap.dedent(R.inspect.getsource(fn))).group(1)
    g = R.patched(fn, [('A.Sandbox(%s)' % src_port, 'A.Sandbox(%d)' % port)])
    with R.swap(A, ROOT=root, BOX=box('sbx')):
        return R.run(g)


def fresh_pages(root, port, urls, bianche=False):
    """樹複本起站,四角色各開 urls 取整頁可見文字(同 b02 probe 的 JS_TEXT);bianche=True 另量 b02 probe 那三格。"""
    sys.path.insert(0, B2.TOOLS)
    import _c948_whitelist as W
    W.JIM = B2.JIM_NOW
    out = {'整頁文字': {}, 'bianche': {}}
    with R.swap(A, ROOT=root, BOX=box('sbx')):
        with A.Sandbox(port) as sb:
            sb.browser()
            try:
                rule = W.read_rule() if bianche else None
                for role in ROLES:
                    ctx, pg = sb.C9.login(sb._b, sb.srv, role)
                    out['整頁文字'][role] = {'pages': {}}
                    for u in urls:
                        pg.goto(sb.srv.base + u, wait_until='domcontentloaded', timeout=20000)
                        pg.wait_for_timeout(2500)
                        txt = '\n'.join(f.evaluate("()=>document.body?document.body.innerText:''") or '' for f in pg.frames)
                        out['整頁文字'][role]['pages'][u] = {'text': txt}
                        if u == '/bianche' and bianche:
                            rows, _ = W.scan(pg, rule)
                            tgt = [r for r in rows if '單位本月未匯入' in r['text']]
                            raw = ctx.request.get(sb.srv.base + '/bianche').text()
                            out['bianche'][role] = {'畫面上含【單位本月未匯入】的文字節點': [r['text'] for r in tgt],
                                                    '每一段在不在原始 HTML 裡': [r['text'] in raw for r in tgt]}
                    ctx.close()
            finally:
                sb.close_browser()
    return out


def with_pages(fn, pages):
    """B2 的 page_text / jload('b02_scan_extra.json') 改讀 fresh_pages 量到的那一份。"""
    def page_text(role, url):
        return ((pages['整頁文字'].get(role) or {}).get('pages', {}).get(url) or {}).get('text')
    real = B2.jload

    def jload(name):
        if name == 'b02_scan_extra.json':
            d = copy.deepcopy(real(name) or {})
            d['整頁文字'] = pages['整頁文字']
            if pages.get('bianche'):
                d['bianche'] = pages['bianche']
            return d
        return real(name)
    with R.swap(B2, page_text=page_text, jload=jload):
        return R.run(fn)


def cleanup(*ps):
    for p in ps:
        if p and os.path.isdir(p):
            R.rmtree(p)
        elif p and os.path.isfile(p):
            os.remove(p)


# ───────────── 1 · SPEC §2-0-c(b01 seg05;瀏覽器)─────────────
MANUAL = "    if(c==='standard_time' && stdSrc==='manual') m={k:'src',w:m.w};\n"
NTDER = "                   || NT_FORMULA.has(z);"


def seg01():
    base_t = R.tree('s01base')
    base = ui(B1.seg05, base_t, 5961)
    cleanup(base_t)
    out = []
    t = R.tree('s01a')
    made = R.edit(os.path.join(t, 'ie_model_edit.html'), MANUAL, MANUAL + "    if(c==='standard_time' && z==='ATOM') m={k:'src',w:m.w};   // redrun 破壞①\n")
    out.append(R.dao('① 讓 standard_time 在七區之一(ATOM)變成可輸入', 'HEAD 樹複本 ie_model_edit.html rowHtml():ATOM 區標時改走源頭欄(黃底可填)',
                     base, ui(B1.seg05, t, 5962), [0], made))
    cleanup(t)
    t = R.tree('s01b')
    made = R.edit(os.path.join(t, 'ie_model_edit.html'), NTDER, "                   || NT_FORMULA.has(z) || z==='裁斷手工';   // redrun 破壞②")
    out.append(R.dao('② 讓裁斷手工的【正常時間】鎖死', 'HEAD 樹複本 ie_model_edit.html rowHtml():裁斷手工區正常時間改走衍生欄(灰底鎖死)',
                     base, ui(B1.seg05, t, 5963), [1], made))
    cleanup(t)
    return out, '紅向欄「兩種破壞各自只紅自己那一點」:另一主子項有沒有跟著翻見「各子項 基線→破壞後」(③ 是 ①② 的推論,跟著翻是預期)'


# ───────────── 2 · SPEC §5-1(b01 seg08;瀏覽器)─────────────
def seg02():
    base_t = R.tree('s02base')
    base = ui(B1.seg08, base_t, 5964)
    out = []
    t = R.tree('s02a')
    made = R.edit(os.path.join(t, 'ie_list.html'),
                  "'<td class=\"mk\"'+rs+'>'+((r.model_key||'').trim()?esc(r.model_key):'—')+'</td>'+",
                  "'<td class=\"mk\"'+rs+'>'+((r.model_key||'').trim()?esc(r.model_key):'—')+'<input class=\"redrun\"></td>'+")
    out.append(R.dao('① 列表頁 td 資料格放一個可輸入元件', 'HEAD 樹複本 ie_list.html 每一列 Model 格塞一個 <input>', base, ui(B1.seg08, t, 5965), [0], made))
    cleanup(t)
    g = R.patched(B1.seg08, [("P if li['td'] == 0 else F", "P if li['any'] == 0 else F")])
    with R.swap(A, ROOT=base_t, BOX=box('sbx')):
        b2 = R.run(R.patched(g, [('A.Sandbox(5913)', 'A.Sandbox(5966)')]))
    out.append(R.dao('① 判準母體改成【任何 input】(含搜尋框)', '量測函式複本:td 內可輸入數 → 全頁可輸入元素數(判準破壞)', base, b2, [0],
                     "li['td'] == 0 → li['any'] == 0"))
    cleanup(base_t)
    t = R.tree('s02b')
    # 第 1 次只改 srcInput / srcSelect 兩處 ⇒ 實得還剩 6 格可輸入(破壞沒造完,不算不翻紅);改成頁尾一段把 #grid 裡全部輸入元件設 disabled
    made = R.edit(os.path.join(t, 'ie_model_edit.html'), '</body>',
                  "<script>setInterval(()=>document.querySelectorAll('#grid :is(input,select,textarea)').forEach(e=>{e.disabled=true}),100)</script>\n</body>")
    out.append(R.dao('② 讓編輯頁資料格全部不可輸入', 'HEAD 樹複本 ie_model_edit.html 頁尾一段:#grid 裡全部 input/select/textarea 每 0.1 秒設 disabled', base, ui(B1.seg08, t, 5967), [1], made))
    cleanup(t)
    t = R.tree('s02c')
    made = R.edit(os.path.join(t, 'ie_list.html'), "          location.href='/ie-edit?model_id='+mid+\n", "          if(0) location.href='/ie-edit?model_id='+mid+\n")
    out.append(R.dao('③ 拿掉列表頁雙擊進編輯頁那一段', 'HEAD 樹複本 ie_list.html Model 格 dblclick 不再換頁', base, ui(B1.seg08, t, 5968), [2], made))
    cleanup(t)
    return out, ''


# ───────────── 3 · SPEC §5-9(b01 seg14;不開瀏覽器)─────────────
def dc_copy(tag):
    """b01 seg14 讀的那兩處:1_規格\\ 下全部 .md 與 3_過程\\_c809_規格掃描_20260822.md。"""
    d = box('dc_' + tag)
    if os.path.isdir(d):
        R.rmtree(d)
    src = os.path.join(R.DC, '1_規格')
    for dp, dn, fn in os.walk(src):
        for f in fn:
            if f.endswith('.md'):
                q = os.path.join(d, '1_規格', os.path.relpath(os.path.join(dp, f), src))
                os.makedirs(os.path.dirname(q), exist_ok=True)
                shutil.copyfile(os.path.join(dp, f), q)
    os.makedirs(os.path.join(d, '3_過程'))
    shutil.copyfile(os.path.join(R.DC, '3_過程', '_c809_規格掃描_20260822.md'), os.path.join(d, '3_過程', '_c809_規格掃描_20260822.md'))
    return d


H59 = '## 5-9 ★★畫面用語 —— ★畫面上不得出現【開發用語】(C-809 新增)'


def seg03():
    d0 = dc_copy('s03base')
    with R.swap(B1, DC=d0):
        base = R.run(B1.seg14)
    cleanup(d0)
    out = []
    d = dc_copy('s03a')
    made = R.edit(os.path.join(d, '1_規格', 'M1_IE', '10_SPEC.md'), H59, '## ★★畫面用語 —— ★畫面上不得出現【開發用語】(C-809 新增)')
    with R.swap(B1, DC=d):
        out.append(R.dao('① 規格複本把本節節號刪掉', '10_SPEC.md 複本 5-9 標題拿掉「5-9」', base, R.run(B1.seg14), [0], made))
    cleanup(d)
    d = dc_copy('s03b')
    made = R.edit(os.path.join(d, '1_規格', 'M1_IE', '10_SPEC.md'), H59, '## 16-5 ★★畫面用語 —— ★畫面上不得出現【開發用語】(C-809 新增)')
    with R.swap(B1, DC=d):
        out.append(R.dao('② 拿 16-5 頂替本節', '10_SPEC.md 複本 5-9 標題改成 16-5', base, R.run(B1.seg14), [1], made))
    cleanup(d)
    d = dc_copy('s03c')
    g = R.patched(B1.seg14, [("P if sec and not (s165 and not sec) else F", "P if m1 else F")])
    with R.swap(B1, DC=d):
        out.append(R.dao('② 判準改成只印「命中 > 0」不印節號', '量測函式複本:② 改成「M1_IE 命中 > 0 就過」(判準破壞)', base, R.run(g), [1],
                         "P if sec and not (s165 and not sec) else F → P if m1 else F"))
    cleanup(d)
    d = dc_copy('s03d')
    f = os.path.join(d, '3_過程', '_c809_規格掃描_20260822.md')
    made = R.edit(f, '## 組 A', '## 組 X')
    with R.swap(B1, DC=d):
        out.append(R.dao('③ 掃描輸出複本拿掉組 A 那一段', '_c809_規格掃描_20260822.md 複本「## 組 A」標題改掉', base, R.run(B1.seg14), [2], made))
    cleanup(d)
    return out, ''


# ───────────── 4 · SPEC §5-9-3(b01 seg15;不開瀏覽器)─────────────
LIT = '大底課（Stockfitting）這一段先空白：不取數、不推算、不給預設值'


def seg04():
    base = R.run(B1.seg15)
    out = []
    g = R.patched(B1.seg15, [("add = [l for l in body.split('\\n') if 'C-955 追記' in l]",
                              "add = [l for l in body.split('C-955 追記')[0].split('\\n') if 'C-955 追記' in l]")])
    out.append(R.dao('① 判準改成只讀本節上面那一塊(不讀 C-955 追記)', '量測函式複本:只取「C-955 追記」之前那一塊(判準破壞)', base, R.run(g), [0],
                     'body → body.split(C-955 追記)[0]'))
    sp = R.spec_copy('s04a', '\n### 5-9-10 ', '\n### 5-9-10x ')
    with R.swap(B1, SPEC=sp):
        out.append(R.dao('② 規格複本把 5-9-10 一節刪掉', '10_SPEC.md 複本「### 5-9-10 」標題改掉', base, R.run(B1.seg15), [1], '### 5-9-10 → ### 5-9-10x'))
    cleanup(sp)
    t = R.tree('s04b')
    made = R.edit(os.path.join(t, 'flask_backend', 'database.py'), LIT, '(redrun 刪掉)')
    with R.swap(B1, ROOT=t):
        out.append(R.dao('③ 程式碼複本把那一段字面刪掉', 'HEAD 樹複本 database.py 那一句字面換掉', base, R.run(B1.seg15), [2], made))
    cleanup(t)
    t = R.tree('s04c')
    p = os.path.join(t, 'flask_backend', 'database.py')
    s = R.rd(p)
    i = s.index(LIT)
    j = s.rfind('\n', 0, i)
    R.wr(p, s[:j] + '\n' * 40 + s[j:])
    with R.swap(B1, ROOT=t):
        b3 = R.run(B1.seg15)
    # 對照組:只挪行號 ⇒ 必須判過(拿行號找不到不算不合)
    ok = b3[0] is not None and b3[0][2][1] == P
    out.append({'道': '③ 對照組:只把行號挪開(前面插 40 行空白)、字面還在 ⇒ 必須判過', '造法': 'HEAD 樹複本 database.py 那一句前插 40 個換行',
                '造上去': '行號 +40', '指定子項': [3], '判': R.OK if ok else R.NOFLIP,
                '理由': '對照組:挪行號後第 3 子項 = %s(期望 過)' % (b3[0][2][1] if b3[0] else b3[1]),
                '各子項 基線→破壞後': R.flips(base, b3), '破壞後 指定子項實得': [b3[0][2][2][:300] if b3[0] else b3[1]]})
    cleanup(t)
    return out, ''


# ───────────── 5 · SPEC §5-9-4-3-b(b02 seg02;② 換頁那一道要瀏覽器)─────────────
ROW2 = '| 2 | 依新判準重掃全部 22 頁 × 四角色,命中 = 0 | ★★**命中 598** · ★不合 **88** 頁次 · 不同字面 **156** 種 | ★★**不過** |'


def seg05():
    base = R.run(B2.seg02)
    out = []
    sp = R.spec_copy('s05a', '★據實記【這一圈用不到】 | — |\n', '★據實記【這一圈用不到】 |  |\n')
    with R.swap(B2, SPEC=sp):
        out.append(R.dao('① 三件任一件的【過?】清空', '10_SPEC.md 複本 5-9-4-3-b 第 3 列【過?】格清空', base, R.run(B2.seg02), [0], '「| — |」→「|  |」'))
    cleanup(sp)
    with R.swap(B2, ORDER=['editor']):
        out.append(R.dao('② 只用一個角色掃 /ie-list(少三輪)', '量測模組 ORDER 四角色 → 只剩 editor', base, R.run(B2.seg02), [1], "ORDER=['editor']"))
    t = R.tree('s05b')
    made = R.edit(os.path.join(t, 'ie_list.html'), '<body>', '<body><div>移出 MP</div>')
    pages = fresh_pages(t, 5969, ['/ie-list'])
    with R.swap(B2, ROOT=t):
        out.append(R.dao('② 畫面複本放回截圖那四句之一(「移出 MP」)', 'HEAD 樹複本 ie_list.html <body> 後放一句「移出 MP」;四角色重開 /ie-list 取整頁文字',
                         base, with_pages(B2.seg02, pages), [1], made))
    cleanup(t)
    t = R.tree('s05c')
    made = R.edit(os.path.join(t, 'ie_list.html'), '</style>', '.hint{color:#888}\n</style>', count=R.rd(os.path.join(t, 'ie_list.html')).count('</style>'))
    with R.swap(B2, ROOT=t):
        out.append(R.dao('③ 只刪畫面那句、留下 .hint CSS', 'HEAD 樹複本 ie_list.html 加回 .hint 那條 CSS', base, R.run(B2.seg02), [1], made))
    cleanup(t)
    sp = R.spec_copy('s05d', '★★**命中 598**', '★★**命中 599**')
    with R.swap(B2, SPEC=sp):
        out.append(R.dao('④ 598 被改', '10_SPEC.md 複本 5-9-4-3-b 第 2 列 598 → 599', base, R.run(B2.seg02), [2], '598 → 599'))
    cleanup(sp)
    sp = R.spec_copy('s05e', ROW2, ROW2.replace('★★**不過** |', '★★**過** |'))
    with R.swap(B2, SPEC=sp):
        out.append(R.dao('④ 第 2 件據實不過時寫成過', '10_SPEC.md 複本 5-9-4-3-b 第 2 列【過?】不過 → 過', base, R.run(B2.seg02), [2], '不過 → 過'))
    cleanup(sp)
    t = R.tree('s05f')
    made = R.edit(os.path.join(t, 'ie_list.html'), '<body>', '<body><div style="color:#888">這一句是人眼看得到而掃描器撈不到的說明句</div>')
    with R.swap(B2, ROOT=t):
        out.append(R.dao('⑤ 第 3 件「人眼看得到而掃不到」仍記【這一圈用不到】', 'HEAD 樹複本 ie_list.html 放一句說明句;判準照原樣跑第 4 子項',
                         base, R.run(B2.seg02), [3], made))
    cleanup(t)
    return out, '⑤:第 4 子項只讀 C-910 落檔的命中合計,不看畫面 ⇒ 畫面怎麼放都量不到'


# ───────────── 6 · SPEC §5-9-5-2(b02 seg04;② 要瀏覽器)─────────────
ROW_TH = '| **2 欄位名(欄頭)** | `<th>` | 各表格欄頭 | — | C-910 |'


def seg06():
    base = R.run(B2.seg04)
    out = []
    sp = R.spec_copy('s06a', ROW_TH, ROW_TH + '\n| **3 資料格裡的值** | 值寫在任意 `<span>` | redrun | — | redrun |')
    with R.swap(B2, SPEC=sp):
        out.append(R.dao('① 對照表複本補進那兩條之一(值寫在任意 <span>)', '10_SPEC.md 複本 5-9-5-1 表加一列', base, R.run(B2.seg04), [0], '加一列 <span>'))
    cleanup(sp)
    t0 = R.tree('s06base')
    pb = fresh_pages(t0, 5970, ['/bianche'], bianche=True)
    cleanup(t0)
    base2 = with_pages(B2.seg04, pb)
    t = R.tree('s06b')
    p = os.path.join(t, 'bianche.html')
    made = R.edit(p, '<!-- Task S-2：', '<div>⚠ 11 單位本月未匯入：CSA、大底課、自動化、電腦針車、品包、品管、RB、印刷高周波、設備工程部、副總室、現場技轉/KTHT</div>\n<!-- Task S-2：')
    pw = fresh_pages(t, 5971, ['/bianche'], bianche=True)
    out.append(R.dao('② /bianche 那一句改成伺服器端直出', 'HEAD 樹複本 bianche.html 原始 HTML 直接寫那一句;四角色重開 /bianche 量節點與原始 HTML',
                     base2, with_pages(B2.seg04, pw), [1], made))
    cleanup(t)
    sp = R.spec_copy('s06c', '為什麼不補', '應該可以補了', count=R.rd(R.SPEC).count('為什麼不補'))
    with R.swap(B2, SPEC=sp):
        out.append(R.dao('③ 只寫一句「應該可以補了」、沒推翻②', '10_SPEC.md 複本「為什麼不補」→「應該可以補了」', base, R.run(B2.seg04), [2], '為什麼不補 → 應該可以補了'))
    cleanup(sp)
    return out, '② 的基線用同一支 fresh_pages 在 HEAD 樹複本上重量(不沿用 b02 舊落檔)'


# ───────────── 7 · SPEC §5-9-6-1(b02 seg05;④ 要瀏覽器)─────────────
R5961 = '| 1 | ★**拿掉**:★整句在解釋【怎麼用】【為什麼】【算法】【規則】的散文 —— ★它不是六類任何一類 | ★Jim【二】2-1「畫面上只准六類」 |'
R5962 = '| 2 | ★**不動**:★fail-loud 的錯誤/權限訊息 |'
R5953 = '| `MP(舊層 · 已被 IE 秒衍生取代)→` | B 堆 | ★★**沒有**綁控制項'


def seg07():
    base = R.run(B2.seg05)
    out = []
    sp = R.spec_copy('s07a', R5961, R5961.rsplit('|', 2)[0] + '|  |')
    with R.swap(B2, SPEC=sp):
        out.append(R.dao('① 五條任一條的【出處】清空', '10_SPEC.md 複本 5-9-6-1 第 1 列出處清空', base, R.run(B2.seg05), [0], '第 1 列出處 → 空'))
    cleanup(sp)
    sp = R.spec_copy('s07b', R5962, '| 2 | ★**拿掉**:★fail-loud 的錯誤/權限訊息 |')
    with R.swap(B2, SPEC=sp):
        out.append(R.dao('② 第 2 條與 5-9-6-5 說法改成不一致', '10_SPEC.md 複本 5-9-6-1 第 2 列「不動」→「拿掉」', base, R.run(B2.seg05), [1], '不動 → 拿掉'))
    cleanup(sp)
    row3 = R.spec_line(r'5-9-5-3 ', R5953)
    sp = R.spec_copy_sec('s07c', r'5-9-5-3 ', row3, '')
    with R.swap(B2, SPEC=sp):
        out.append(R.dao('③ 拿掉 5-9-5-3 第 3 列(第 5 條指不到樣本)', '10_SPEC.md 複本 5-9-5-3 節內那一整列刪掉', base, R.run(B2.seg05), [2], made_s(R5953)))
    cleanup(sp)
    t0 = R.tree('s07base')
    pb = fresh_pages(t0, 5972, ['/ie-edit'])
    cleanup(t0)
    base4 = with_pages(B2.seg05, pb)
    t = R.tree('s07d')
    made = R.edit(os.path.join(t, 'atlas_i18n.js'), "'st.nomodelid': { zh: '缺 model_id：", "'st.nomodelid': { zh: '")
    pw = fresh_pages(t, 5973, ['/ie-edit'])
    out.append(R.dao('④ 第 1 條把對照組那一句 fail-loud 也拿掉', 'HEAD 樹複本 atlas_i18n.js st.nomodelid 拿掉「缺 model_id:」;四角色重開 /ie-edit(不帶 model_id)',
                     base4, with_pages(B2.seg05, pw), [3], made))
    cleanup(t)
    return out, '④ 的基線用同一支 fresh_pages 在 HEAD 樹複本上重量'


def made_s(s):
    return '%s… → 改掉' % s[:30]


# ───────────── 8 · SPEC §5-9-6-4(b02 seg06;不開瀏覽器)─────────────
def seg08():
    sys.path.insert(0, B2.TOOLS)
    import _c947_apply as AP
    base = R.run(B2.seg06)
    out = []
    first = '| `ie_model_edit.html` | #legend 那一塊【黃底/灰底/算法/兩段版面/唯讀】整條拿掉 | 39 | ★下了 |'
    sp = R.spec_copy('s08a', first, first.replace('★下了 |', ' |'))
    with R.swap(B2, SPEC=sp):
        out.append(R.dao('① 27 列任一列【下了?】清空', '10_SPEC.md 複本 5-9-6-4 第 1 列【下了?】清空', base, R.run(B2.seg06), [0], '★下了 → 空'))
    cleanup(sp)
    f, why, mode, find, new = AP.EDITS[1]          # 第 2 刀:ie_model_edit.html bandsHtml()
    real_bak = B2.bak_file
    orig = R.rd(real_bak('C947_ORIG', f))
    n0 = orig.count(find) if mode == 'line' else len(re.findall(find, orig))

    def fake_bak(text):
        p = box('orig_' + str(abs(hash(text)) % 10 ** 8) + '.html')
        R.wr(p, text)
        return lambda tag, ff: p if ff == f and tag == 'C947_ORIG' else real_bak(tag, ff)
    no = orig.replace(find, '') if mode == 'line' else re.sub(find, '', orig)
    with R.swap(B2, bak_file=fake_bak(no)):
        out.append(R.dao('② ㈠ 改前就沒有那一段的 C947_ORIG 複本', 'C947_ORIG ie_model_edit.html 複本把第 2 刀那一段拿掉', base, R.run(B2.seg06), [1],
                         '原檔命中 %d → 0' % n0))
    two = orig + '\n' + (find if mode == 'line' else re.search(find, orig).group(0))
    with R.swap(B2, bak_file=fake_bak(two)):
        out.append(R.dao('③ 某一刀原文命中 2 段照樣下了', 'C947_ORIG ie_model_edit.html 複本把第 2 刀那一段多貼一份', base, R.run(B2.seg06), [1],
                         '原檔命中 %d → 2' % n0))
    t = R.tree('s08b')
    p = os.path.join(t, f)
    seg_txt = find if mode == 'line' else re.search(find, orig).group(0)
    R.wr(p, R.rd(p) + '\n' + seg_txt + '\n')
    with R.swap(B2, ROOT=t):
        out.append(R.dao('② ㈡ 產品樹複本放回那一段', 'HEAD 樹複本 %s 尾端放回第 2 刀那一段' % f, base, R.run(B2.seg06), [1], '現檔命中 0 → 1'))
    cleanup(t)
    t = R.tree('s08c')
    made = R.edit(os.path.join(t, f), 'function bandsHtml(', 'function _gone_bandsHtml(')
    with R.swap(B2, ROOT=t):
        out.append(R.dao('② ㈢ 連該留著的那一半一起刪(function bandsHtml)', 'HEAD 樹複本 %s 把 function bandsHtml( 也拿掉' % f, base, R.run(B2.seg06), [1], made))
    cleanup(t)
    s = R.rd(R.SPEC)
    _, sec = B2.section(s, r'5-9-6-4 ')
    rows = [ln for ln in sec.split('\n') if ln.startswith('|')][2:]
    blob = '\n'.join(rows)
    sp = R.spec_copy('s08d', blob, '| 全部 27 刀 | 都下了 | — | ★下了 |')
    with R.swap(B2, SPEC=sp):
        out.append(R.dao('④ 27 列收成一句話', '10_SPEC.md 複本 5-9-6-4 表 27 列換成 1 列', base, R.run(B2.seg06), [3], '27 列 → 1 列'))
    cleanup(sp)
    return out, '② / ③ 的病下在第 2 刀(ie_model_edit.html bandsHtml);C947_ORIG 原檔取自 b02 那一支的 bak_file()'


# ───────────── 9 · SPEC §5-9-6-6(b02 seg08;不開瀏覽器)─────────────
def tree09(tag):
    """b02 seg08 第 1 子項排除的是【它自己那一支】(os.path.abspath(__file__));樹複本裡那一份不是同一個路徑,
    不拿掉會被算成命中(第 1 次實得:樹複本 acc_032_recheck_b02.py 第 405 行註解)⇒ 樹複本裡同樣排除它。"""
    t = R.tree(tag)
    os.remove(os.path.join(t, 'tools', 'acc_032_recheck_b02.py'))
    return t


def seg09():
    base = R.run(B2.seg08)
    out = []
    t = tree09('s09ctl')
    with R.swap(B2, ROOT=t):
        ctl = R.run(B2.seg08)
    cleanup(t)
    out.append({'道': '① 對照組:樹複本沒加任何一支 ⇒ 第 1 子項必須仍過(證明翻紅是加的那一支造成的)', '造法': 'HEAD 樹複本(排除量測程式自己那一份)原樣',
                '造上去': '—', '指定子項': [1], '判': R.OK if ctl[0] and ctl[0][0][1] == P else R.CANT,
                '理由': '對照組第 1 子項 = %s(期望 過)' % (ctl[0][0][1] if ctl[0] else ctl[1]), '各子項 基線→破壞後': R.flips(base, ctl),
                '破壞後 指定子項實得': [ctl[0][0][2][:300] if ctl[0] else ctl[1]]})
    t = tree09('s09a')
    n92 = '9' + '2'                               # 本檔自己不得有「等號九十二 + 字面」同一行(會被基線那一掃算進去)
    R.wr(os.path.join(t, 'tools', '_redrun_92.py'), "lits = []\nassert len(lits) == %s  # 字面 %s 種當出口\n" % (n92, n92))
    with R.swap(B2, ROOT=t):
        out.append(R.dao('① 工具複本加一支拿那 92 種當出口', 'HEAD 樹複本 tools\\ 加一支 _redrun_92.py(len(lits) 等於九十二、講字面)', base, R.run(B2.seg08), [0], '多 1 支'))
    cleanup(t)
    sp = R.spec_copy('s09b', '`SUM_Stock`、', '`SUM_Stock_redrun_不存在`、')
    with R.swap(B2, SPEC=sp):
        out.append(R.dao('② 例改成命中清單裡沒有的字', '10_SPEC.md 複本 5-9-6-6 B 堆第一個例改字', base, R.run(B2.seg08), [1], 'SUM_Stock → SUM_Stock_redrun_不存在'))
    cleanup(sp)
    sp = R.spec_copy('s09c', '| `{"error":"需要管理員或主管權限","ok":false}` |', '|  |')
    with R.swap(B2, SPEC=sp):
        out.append(R.dao('② 處置寫成把例刪掉', '10_SPEC.md 複本 5-9-6-6 C 堆那一列的例刪掉', base, R.run(B2.seg08), [1], 'C 堆例 → 空'))
    cleanup(sp)
    sp = R.spec_copy('s09d', '| **fail-loud / 空母體那一句** | ★見 `5-9-6-5` |', '| **fail-loud / 空母體那一句** | ★還沒清的 |')
    with R.swap(B2, SPEC=sp):
        out.append(R.dao('③ fail-loud 那一堆算進【還沒清的】', '10_SPEC.md 複本 5-9-6-6 fail-loud 列不再指 5-9-6-5', base, R.run(B2.seg08), [2], '見 5-9-6-5 → 還沒清的'))
    cleanup(sp)
    t = tree09('s09e')
    hit = [p for p in [os.path.join(t, x) for x in os.listdir(t) if x.endswith(('.html', '.js'))] + [os.path.join(t, 'flask_backend', 'app.py'), os.path.join(t, 'flask_backend', 'database.py')]
           if '缺鎖定版 IE' in R.rd(p)]
    for p in hit:
        R.wr(p, R.rd(p).replace('缺鎖定版 IE', ''))
    with R.swap(B2, ROOT=t):
        out.append(R.dao('④ 欄位名夾帶說明連欄位名一起整條拿掉(缺鎖定版 IE)', 'HEAD 樹複本把「缺鎖定版 IE」字面全拿掉(%d 支檔)' % len(hit), base, R.run(B2.seg08), [3],
                         '%s' % [os.path.relpath(p, t) for p in hit]))
    cleanup(t)
    return out, ''


# ───────────── 10 · SPEC §5-9-8-3(b03 seg01;不開瀏覽器)─────────────
def seg10():
    base = R.run(B3.seg01)
    out = []
    sp = R.spec_copy('s10a', '| `MP(舊層 · 已被 IE 秒衍生取代)→` | B 堆 | ★★**沒有**綁控制項 ⇒ ★★**照舊命中**', '| `MP(舊層 · 已被 IE 秒衍生取代)→` | B 堆 | ★★**沒有**綁控制項 ⇒ ★★**照舊命**')
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('① 5-9-5-3 那一列刪一個字', '10_SPEC.md 複本 5-9-5-3 那一列「照舊命中」刪一字', base, R.run(B3.seg01), [0], '照舊命中 → 照舊命'))
    cleanup(sp)
    sp = R.spec_copy('s10b', '| 它現在落在哪 | ★★**盲區**(★被排除 ★而 句型成立;★含「(」與「→」★兩個命中字元) |', '| 它現在落在哪 |  |')
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('② 四列任一列【實得】清空', '10_SPEC.md 複本 5-9-8-3 第 1 列實得清空', base, R.run(B3.seg01), [1], '實得 → 空'))
    cleanup(sp)
    sp = R.spec_copy('s10c', '| 是哪一條分句放行的 | ★★`分句 ③【它的直接父層裡有控制項】` |', '| 是哪一條分句放行的 | ★★`分句 ②【它自己就包著控制項】` |')
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('② 放行分句寫成不是 ③', '10_SPEC.md 複本 5-9-8-3 放行分句 ③ → ②', base, R.run(B3.seg01), [1], '分句 ③ → 分句 ②'))
    cleanup(sp)
    sp = R.spec_copy('s10d', ' ③或它的直接父層裡有控制項', '')
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('② 5-9-5-1 那一列只留兩條分句', '10_SPEC.md 複本 5-9-5-1 label 那一列拿掉分句 ③', base, R.run(B3.seg01), [1], '拿掉 ③'))
    cleanup(sp)
    g = R.patched(B3.seg01, [("origs = {'C948_ORIG(20260918_C1074)'", "origs = {k: rd(os.path.join(ROOT, 'models.html')) for k in ('現檔',)}\n    _x = {'C948_ORIG(20260918_C1074)'")])
    out.append(R.dao('③ 拿現檔比得 0 就判憑據寫錯', '量測函式複本:原檔換成 HEAD 現檔(判準破壞)', base, R.run(g), [2], 'origs → 現檔'))
    real_jarch = B3.jarch

    def jarch_minus(name):
        d = copy.deepcopy(real_jarch(name))
        if name == 'C953_白名單掃描_實得_before2.json':
            k = [i for i, x in enumerate(d['盲區字面']) if '分句3父層' in (x.get('被判成哪一類') or '') and x['字面'] != 'MP（舊層 · 已被 IE 秒衍生取代）→']
            d['盲區字面'].pop(k[0])
        return d
    with R.swap(B3, jarch=jarch_minus):
        out.append(R.dao('④ 分句 ③ 放行數改成不是 7', 'C953 before2 落檔複本(記憶體內)拿掉一個分句 ③ 放行的欄位名', base, R.run(B3.seg01), [3], '7 → 6'))
    real_jbox = B3.jbox

    def jbox_noflip(name):
        d = copy.deepcopy(real_jbox(name))
        if name == 'b03_label3.json' and d:
            for role, v in d.get('角色', {}).items():
                for u, pgd in v['pages'].items():
                    for txt, x in pgd['分句③放行(原樣)'].items():
                        if txt == B3.SIX_NAMES[0]:
                            x['砍掉分句③命中'] = False
        return d
    with R.swap(B3, jbox=jbox_noflip):
        out.append(R.dao('④ 對照組:砍掉分句 ③ 後有一個欄位名沒翻', 'b03_label3.json 落檔複本(記憶體內)把 %s 的「砍掉分句③命中」改成 False' % B3.SIX_NAMES[0],
                         base, R.run(B3.seg01), [3], '不翻 1 個'))
    sp = R.spec_copy('s10e', '#### 5-9-5-3 ★★C-911 補這一條之後', '#### 5-9-5-3 ★★補這一條之後')
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('⑤ 兩節之一指不到 C-911', '10_SPEC.md 複本 5-9-5-3 標題拿掉 C-911', base, R.run(B3.seg01), [4], '拿掉 C-911'))
    cleanup(sp)
    return out, ''


SEGS = {1: (seg01, True), 2: (seg02, True), 3: (seg03, False), 4: (seg04, False), 5: (seg05, True),
        6: (seg06, True), 7: (seg07, True), 8: (seg08, False), 9: (seg09, False), 10: (seg10, False)}

if __name__ == '__main__':
    sys.exit(R.main(1, SEGS, sys.argv[1:]))
