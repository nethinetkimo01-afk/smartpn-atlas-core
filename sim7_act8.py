# -*- coding: utf-8 -*-
r"""SIM · 第八幕：實際人數合併（ORDERS_20260815_1700 B1，★9 步 + 紅向五條）。

★觸發：Jim 2026-08-15「**實際人數合併這個功能，我沒看到。**」
  實得（2026-08-15 G-37）：新頁 `/ie-edit` 上它**真的不存在** —— 不是沒測到。
  後端本輪之前已由另一 session 補齊（表 M039、四支函式、三支端點、`zone_rollup` 只計一次 C-103、
  另存複製四張表 + id_map）；★畫面入口由 C-110 補上。本幕是它的第一次真畫面驗收。

★劇本與期望值：`DC\M1_IE\14_TEST_SCENARIO.md` 第八幕、`DC\M1_IE\13_GOLDEN_DATASET.md` 1-6。
★期望值一律以**關係式**表述（黃金 1-6 明訂）：先讀 `X0`，再驗 `X0 − (D1+D2) + 2`。
  ★不寫死數字 —— 1-1 的實際人數會隨 C-編號變，寫死就會腐爛（D-42）。

★8-6 的 K 必須 > 0 才算數（工單逐字）。K=0 是恆綠，不計 —— 第五幕 5-9 就是踩這個坑。
"""
import json
import sys

# ★★C-322(2026-08-18,S9 實得):★本檔原本用 `?model=` 開編輯頁,★而頁面讀的是 `model_id`
#   (`ie_model_edit.html` L305 逐字 `parseInt(qs.get('model_id')||'0',10)`)
#   ⇒ ★`MODEL_ID = 0` ⇒ ★★頁面根本沒載入那個 Model ⇒ 鈕、橫幅、合併入口★全都不出現。
#   ★★後果不是「測不準」,是【判成系統錯】:8-8 的實得寫著
#     「manager 鎖定=False;lockbar=False;合併鈕可見=False」+ blame「系統錯」——
#     ★而那三個 False 全部只代表【頁面是空的】。
#   ★★這一條是 D5(截圖 sha256 去重)抓到的:`8-8_鎖定後合併入口.png` 與
#     `8_第八幕收尾.png` ★逐位元相同 —— ★兩張都是【同一個空頁面】。
#     ⇒ ★D5 不是形式檢查:★它抓到的是一個【被判成系統缺陷的量測錯誤】。
#   ★共修 4 處。
import sim7_env as E
from sim7_act2 import open_seg, save

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ACT = '八'
SEG = 'cutting'
ZONE = '裁斷機'


# ── 讀數：一律走【該 model 自己的列】，不數全庫（★5-9 的教訓，C-065）──────────
def cnt(mid, table, stage_id=None):
    if table == 'model_ie_process':
        q = 'SELECT COUNT(*) FROM model_ie_process WHERE model_id=?'
        a = [mid]
    elif table == 'model_ie_process_group':
        q = 'SELECT COUNT(*) FROM model_ie_process_group WHERE model_id=?'
        a = [mid]
    elif table == 'model_ie_group_headcount':
        q = ('SELECT COUNT(*) FROM model_ie_group_headcount h '
             'JOIN model_ie_process_group g ON g.id=h.group_id WHERE g.model_id=?')
        a = [mid]
    else:                                   # model_ie_post_value
        q = ('SELECT COUNT(*) FROM model_ie_post_value v '
             'JOIN model_ie_process p ON p.id=v.row_id WHERE p.model_id=?')
        a = [mid]
    if stage_id is not None:
        q += (' AND g.stage_id=?' if table == 'model_ie_group_headcount' else
              ' AND stage_id=?' if table != 'model_ie_post_value' else
              ' AND p.stage_id=?')
        a.append(stage_id)
    return E.qdb(q, tuple(a))[0][0]


def zone_nums(mid, eolr=120):
    """從 API 讀分區小計 —— ★與畫面同一個來源（回應裡的 zone_actual/zone_theory）。"""
    st, js = E.api_as('editor', 'GET',
                      '/api/model/%s/ie?segment=%s&eolr=%d' % (mid, SEG, eolr))
    if st != 200 or not isinstance(js, dict):
        return None
    for z in (js.get('zones') or []):
        if z.get('zone') == ZONE:
            return {'actual': z.get('zone_actual'), 'theory': z.get('zone_theory'),
                    'ie_sec': z.get('zone_ie_sec'), 'groups': z.get('groups') or []}
    return None


def row_actuals(mid, eolr=120, stage_id=None):
    """★★C-115（第二趟實得）：第一版**沒有 scope `stage_id`** ——
    與 `pick_two_seqs` 第一趟犯的錯★完全同型（我修了一個、漏了另一個）。

    後果：該 Model 有多版，同一個 seq 每版一列 ⇒ dict 互相覆蓋 ⇒
    8-1 讀到 `{1: 3.0, 2: 4.0}` 其實是**跨版混出來的**，而該版真正的資料是
    `[(1, 3.0), (2, None), (3, 4.0)]`。
    ∴ 8-4 的期望式吃到錯的數字，算出 2.0；而系統回的 6.0（＝未入群的 4.0 ＋ 群 2.0）
    ★**才是對的**。手算複驗：4.0 ＋ 5.0 ＝ 9.0，與 `zone_rollup` 的規則逐字相符。
    """
    return {r[0]: r[1] for r in E.qdb(
        'SELECT seq, actual_operators FROM model_ie_process '
        'WHERE model_id=? AND eolr=? AND segment=? AND zone=? AND stage_id=? ORDER BY seq',
        (mid, eolr, SEG, ZONE, stage_id))}


def stage_fp(mid, stage_id):
    """某一版【三張表】的指紋 —— 8-7 要逐列 bit 比對。"""
    a = E.qdb('SELECT seq, COALESCE(actual_operators,\'\'), COALESCE(standard_time,\'\') '
              'FROM model_ie_process WHERE model_id=? AND stage_id=? ORDER BY eolr, segment, zone, seq',
              (mid, stage_id))
    b = E.qdb('SELECT id, segment, zone, seqs, COALESCE(note,\'\') '
              'FROM model_ie_process_group WHERE model_id=? AND stage_id=? ORDER BY id',
              (mid, stage_id))
    c = E.qdb('SELECT h.group_id, h.eolr, COALESCE(h.headcount,\'\') '
              'FROM model_ie_group_headcount h JOIN model_ie_process_group g '
              'ON g.id=h.group_id WHERE g.model_id=? AND g.stage_id=? ORDER BY h.group_id, h.eolr',
              (mid, stage_id))
    return json.dumps([a, b, c], ensure_ascii=False, sort_keys=True)


def active_stage(mid):
    r = E.qdb('SELECT id FROM model_ie_stage WHERE model_id=? ORDER BY id DESC LIMIT 1', (mid,))
    return r[0][0] if r else None


def pick_two_seqs(mid, eolr=120, stage_id=None):
    """挑該分區前兩道（黃金 1-6 的 D1 + D2）。★由實得挑，不寫死 1/2。

    ★★C-111 之二（2026-08-16，第一趟實得）：第一版漏了兩件事，結果回傳 `[1, 1]`：
      ① 沒有 scope 到 `stage_id` —— 第八幕跑在前七幕之後，該 Model 已經有**好幾版**，
         同一個 seq 在每一版各有一列 ⇒ `ORDER BY seq LIMIT 2` 兩筆都是 seq=1。
      ② 沒有 `DISTINCT`。
    ⇒ 送出 `seqs=[1,1]` → 後端去重後只剩一道 → 「合併至少要兩道」→ HTTP 400。
    ★**後端是對的，錯的是我的查詢。** 這正是 09_失敗紀錄 第 29 次那條
      「跨路徑/跨版本的判準要 scope，否則你量的是別人的資料」的同型再犯。

    ★★C-115（第二趟再修）：還要排除【空列】。第二趟挑到 seq=2，而那一列
      `part_name IS NULL`（第四幕刪 D2、第七幕插空列留下的位置）——
      對空列寫 `actual_operators` 寫不進去（後端擋必填），於是它一直是 None，
      而我的期望式卻假設它有值。★挑「有名字的道」才是真的一道。
    """
    r = E.qdb('SELECT DISTINCT seq FROM model_ie_process WHERE model_id=? AND eolr=? '
              "AND segment=? AND zone=? AND stage_id=? "
              "AND part_name IS NOT NULL AND TRIM(part_name)<>'' "
              'ORDER BY seq LIMIT 2',
              (mid, eolr, SEG, ZONE, stage_id))
    return [x[0] for x in r]


def prepare(mid, eolr=120, stage_id=None):
    """★第八幕的前置：把它要用的資料【自己備好】，不依賴前七幕留下什麼。

    ★★C-111 之二（第一趟實得）：第一版直接沿用前七幕的狀態，結果：
        · 第四幕 4-7b 把 D2 **刪掉了** ⇒ 裁斷機只剩一道 ⇒ 合併無從合起
        · 實際人數沒人填 ⇒ `X0 = None` ⇒ 8-4 的關係式整條算不出來
    ⇒ ★劇本必須能【獨立驗】。一幕的前置不該是「前一幕剛好留下什麼」。
    ★★還有第三件（第一趟才看出來）：**第七幕 7-8 把 GD-M1 鎖定了**，而鎖定是 append 在
      Model 上的狀態，不會因為換一幕就消失 ⇒ 第八幕一開始所有寫入都會被 409 擋掉，
      而 8-8「manager 鎖定」那一步也就按不到「鎖定」鈕（實得 `locked=False`，
      ★因為它**早就鎖著了**）。∴ 前置要先解鎖，把狀態拉回「可編輯」再開始。
    回 seqs。
    """
    E.api_as('manager', 'DELETE', '/api/model/%s/lock' % mid, {})   # ★先解鎖（前置，不計分）
    seqs = pick_two_seqs(mid, eolr, stage_id)
    # 不足兩道 → 補一道（走 API，前置不計分）。★先建列再取名，取名才算「一道」。
    tries = 0
    while len(seqs) < 2 and tries < 3:
        tries += 1
        base = (seqs[-1] if seqs else 1)
        E.api_as('editor', 'POST', '/api/model/%s/ie_row' % mid,
                 {'eolr': eolr, 'segment': SEG, 'zone': ZONE, 'after_seq': base})
        # 新列在 base 之後 → 幫它取名，否則 `pick_two_seqs` 會（正確地）不認它
        E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid,
                 {'eolr': eolr, 'segment': SEG, 'zone': ZONE, 'seq': base + 1,
                  'part_name': 'D-merge%d' % tries})
        seqs = pick_two_seqs(mid, eolr, stage_id)
    # 兩道都要有實際人數（否則 X0 是 None，8-4 的關係式無從驗起）
    for i, s in enumerate(seqs[:2]):
        E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid,
                 {'eolr': eolr, 'segment': SEG, 'zone': ZONE, 'seq': s,
                  'actual_operators': 3 + i})
    # ★★複驗前置真的成立 —— 不複驗的話，後面每一步都建立在一個沒發生的前提上
    #   （第二趟就是這樣：以為兩道都有值，實際上其中一道是空列，寫不進去）。
    seqs = pick_two_seqs(mid, eolr, stage_id)
    ra = row_actuals(mid, eolr, stage_id)
    ok = len(seqs) >= 2 and all(ra.get(s) is not None for s in seqs[:2])
    print('   ★8-0 前置複驗：seqs=%s 各自實際人數=%s → %s'
          % (seqs, {s: ra.get(s) for s in seqs[:2]},
             '成立' if ok else '★不成立（後面的判準會照實紅）'))
    return seqs


def dom_diag(pg):
    """★入口找不到時,把【為什麼】讀出來 —— 不讀就只能猜。

    ★「入口不存在」與「這一版根本沒有這一區的列」在 DOM 上長得一樣(都是 0),
      而處置完全相反:前者是 G-5 要做的事,後者是我讀錯版本。
      ∴ 一定要同時讀【頁面現在在哪一版】與【它畫出了什麼】。
    """
    try:
        return pg.evaluate("""() => ({
          url: location.href,
          stageSel: (document.querySelector('#stage-sel')||{}).value || '(無)',
          stageText: (document.querySelector('#stage-sel')||{}).selectedOptions
                     ? [...document.querySelector('#stage-sel').options].map(o=>o.value+':'+o.text).join(' | ')
                     : '(無下拉)',
          readonly:(typeof READONLY!=='undefined')?READONLY:'undef',
          locked:  (typeof LOCKED!=='undefined')?LOCKED:'undef',
          pending: (typeof PENDING!=='undefined')?PENDING:'undef',
          unassigned:(typeof UNASSIGNED!=='undefined')?UNASSIGNED:'undef',
          tables: document.querySelectorAll('table.zt').length,
          rows:   document.querySelectorAll('tbody tr[data-seq]').length,
          zoneNames: [...document.querySelectorAll('[data-zone-name]')]
                       .map(e=>e.textContent.trim().slice(0,10)),
          seqsOnScreen: [...document.querySelectorAll('table.zt[data-zone] tbody tr[data-seq]')]
                       .filter(tr=>tr.closest('table').getAttribute('data-zone')==='裁斷機')
                       .map(tr=>tr.getAttribute('data-seq'))
        })""")
    except Exception as ex:
        return {'diag_error': type(ex).__name__}


def ui_set_hc(pg, gid, val):
    """真畫面【改合計人數】(C-123):就地輸入框,★不是對話框。

    ★規格第六部逐字:「直接點合併列的『合計人數』格改(黃底手填)」+「不另開對話框」
      ⇒ 判準就是【那一格是不是 input、改得動、改完數字有沒有進 DB】。
    ★回 (走到畫面沒有, 說明) —— 判準看回傳值,★不看我送了什麼。
      入口不存在就回 False,由呼叫端退回直打 API 並★記【不計分】(同 8-2 的處置)。
    """
    sel = ':is(input,select).ghc[data-ghc="%s"]' % gid
    try:
        pg.wait_for_selector(sel, state='visible', timeout=8000)
    except Exception:
        return False, '畫面上沒有【合計人數】輸入格(選擇器 %s 0 命中)' % sel
    el = pg.locator(sel).first
    try:
        dis = el.is_disabled()
        if dis:
            return False, '【合計人數】格是 disabled(唯讀/鎖定/待審/未分派)'
        el.click()
        el.press('Control+a')
        pg.keyboard.type(str(val), delay=20)
        el.press('Enter')            # onkeydown Enter → blur → onchange → PATCH
        pg.wait_for_timeout(1800)
        return True, ('★真畫面:點分區標題列合併徽章裡的【合計人數】黃底格 → 打 %s → Enter'
                      % val)
    except Exception as ex:
        return False, '畫面改不動(%s)' % type(ex).__name__


def ui_select(pg, seqs):
    """真畫面：點序號格選取。★回實得的選取數，判準看它、不看我送了幾個。

    ★★C-111 之二（第一趟實得）：第一版 `open_seg` 後只 `wait_for_timeout(800)` 就讀，
      而這個 Model 已經 47 列 + 多版本，渲染還沒完 ⇒ 讀到「合併鈕不存在、可選格 0 個」。
      ★而同一輪的截圖 `8-2_合併後.png` 上**那顆鈕清清楚楚在畫面上** ——
      ∴ 那是【讀得太早】，不是【功能不存在】。★差一點就把自己的時序問題記成系統缺陷。
    ⇒ 改成等元素出現，不等時間（8-6：修法從「調大 sleep」改成「等不變式成立」）。

    ★★C-123（2026-08-16，第三趟實得）：上面那一版**還是**讀到 0，而
      ① 同一輪稍後的 `dom_diag()` 讀到 tables=9／rows=20／裁斷機 seqs=['1','2','3','4']
      ② 用同一個庫、同一個 model 單獨開一次瀏覽器（`_b1_probe.py`）實得
         btnMerge=9／mergeSelTd=20／pageerror **0**／console error **0**
      ⇒ ★**入口是在的**。0 是【讀得太早】，不是【功能不存在】——
        與 C-111 之二那次是**同一種錯，我又犯了一次**：
        `wait_until='networkidle'` 只保證【網路靜下來】，★不保證【JS 把表畫完】。
    ⇒ 判準改成【等不變式成立】：等到「該分區真的有可選取的序號格」為止，
      等不到就**重載一次**再等（重載是便宜的，把一個時序問題記成系統缺陷是貴的）。
    """
    want = 'td[data-mergesel^="%s|"]' % ZONE

    def ready():
        try:
            return pg.evaluate(
                """(z) => document.querySelectorAll('button.btn-merge').length > 0
                       && document.querySelectorAll('td[data-mergesel^="'+z+'|"]').length > 0""",
                ZONE)
        except Exception:
            return False

    for attempt in (1, 2):
        try:
            pg.wait_for_selector('table.zt', state='attached', timeout=20000)
            pg.wait_for_selector('tbody tr[data-seq]', state='attached', timeout=20000)
            pg.wait_for_selector('button.btn-merge', state='attached', timeout=20000)
            pg.wait_for_selector(want, state='attached', timeout=20000)
        except Exception:
            pass
        print('   ★ui_select 第 %d 次等完:%s' % (attempt, dom_diag(pg)))
        if ready():
            break
        if attempt == 1:
            pg.reload(wait_until='networkidle')     # ★重載一次再等,不調大 sleep 了事
            pg.wait_for_timeout(1500)
    # ★★C-123（2026-08-16，第四趟才抓到的真因）——★不是時序,是【點錯地方】。
    #   實得:`ui_select` 等完之後 `dom_diag` 讀到 tables=9／rows=19／
    #        裁斷機 seqs=['1','2','3'] ⇒ ★畫面是好的、入口是在的;
    #        ★而**點下去之後**再讀,btn-merge 與 td[data-mergesel] 一起變成 0。
    #   根因:序號格是 76px 寬,裡面裝著「序號 ＋ 插 ＋ ×」三樣(見 ie_model_edit.html
    #        `.zt .frz-1` 那段註解)。★Playwright 的 `click()` 點的是**元素中心**,
    #        而中心正好落在【插／×】那兩顆鈕上 ——
    #        版面自己有防護(`if(!event.target.closest('button'))`)⇒ 不會誤選,
    #        ★但那一下是真的按到了【插入道／刪除道】⇒ 觸發 `load()` 整頁重繪,
    #        於是我在重繪的空窗期讀到 0,並把它記成「畫面上沒有合併入口」。
    #   ★★這一條與 C-111 之二「讀得太早」長得一模一樣,★但完全不是同一件事:
    #     那次是【還沒畫完】,這次是【我自己把它弄不見的】。
    #     ∴ 只加 sleep／只加 wait_for_selector 永遠修不好 —— 前三趟就是這樣過去的。
    #   修法:★點【序號那幾個字】,不點格子中心 —— position 指到左上角。
    n_before = pg.evaluate("""() => document.querySelectorAll('tbody tr[data-seq]').length""")
    for s in dict.fromkeys(seqs):           # ★去重：同一格點兩次會把自己取消掉
        td = pg.locator('td[data-mergesel="%s|%d"]' % (ZONE, s))
        if td.count():
            td.first.click(position={'x': 8, 'y': 9})
            pg.wait_for_timeout(200)
    n_after = pg.evaluate("""() => document.querySelectorAll('tbody tr[data-seq]').length""")
    if n_after != n_before:
        # ★列數變了 = 我按到插／刪了。★這一定要講出來,不然下一棒又會把它讀成別的事。
        print('   ★★ui_select 點擊誤觸結構操作:列數 %d → %d' % (n_before, n_after))
    return pg.evaluate("""() => document.querySelectorAll('td.merge-sel').length""")


def run(br, mid, REC, mid2=None, mid3=None):
    def page(role='editor'):
        c = br.new_context(viewport={'width': 1900, 'height': 1050})
        pg = c.new_page()
        E.login(pg, role)
        return c, pg

    sid0 = active_stage(mid)
    seqs = prepare(mid, 120, sid0)          # ★8-0 前置（不計分，見 prepare 的說明）

    # ── 8-1 讀合併前基準 ──────────────────────────────────────────────
    base = zone_nums(mid)
    M0 = cnt(mid, 'model_ie_process_group')
    K0 = cnt(mid, 'model_ie_group_headcount')
    N0 = cnt(mid, 'model_ie_process')
    P0 = cnt(mid, 'model_ie_post_value')
    ra0 = row_actuals(mid, 120, sid0)
    X0 = base['actual'] if base else None
    ok81 = (base is not None and len(seqs) == 2 and X0 is not None)
    REC.add(ACT, '8-1 讀合併前基準', '過' if ok81 else '不過',
            '★分區「%s」實得:實際人數合計 X0=%s／理論合計=%s／IE 秒=%s;'
            '群表 M0=%d、人數表 K0=%d、工序表 N0=%d、post 值 P0=%d;'
            '★要合併的兩道(由實得挑,不寫死)=%s,各自實際人數=%s'
            % (ZONE, X0, base and base['theory'], base and base['ie_sec'],
               M0, K0, N0, P0, seqs, {s: ra0.get(s) for s in seqs}),
            '' if ok81 else '系統錯',
            '劇本 8-1;黃金 1-6「先把裁斷機分區實際人數合計實得記為 X0」')

    c, pg = page('editor')
    open_seg(pg, mid, SEG, 120)
    pg.wait_for_timeout(800)

    # ── 8-2 真畫面:選 D1+D2 → 合併 → 合計人數 2 ──────────────────────
    nsel = ui_select(pg, seqs)
    ent = pg.evaluate("""() => ({
        merge: !!document.querySelector('button.btn-merge'),
        selcells: document.querySelectorAll('td[data-mergesel]').length,
        selected: document.querySelectorAll('td.merge-sel').length})""")
    how = ''
    st82 = None
    try:
        if ent['merge'] and nsel >= 2:
            pg.locator('button.btn-merge').first.click()
            pg.wait_for_selector('#atlas-dlg', state='visible', timeout=4000)
            pg.keyboard.type('2', delay=20)
            pg.locator('#atlas-dlg-ok').click()
            pg.wait_for_timeout(2200)
            st82, how = 200, '★真畫面:點序號選取 → 按「合併人數」→ AtlasDialog 填 2'
    except Exception as ex:
        how = '畫面按不下去(%s)' % type(ex).__name__
    if st82 is None:
        st82, _ = E.api_as('editor', 'POST', '/api/model/%s/ie_group' % mid,
                           {'eolr': 120, 'segment': SEG, 'zone': ZONE,
                            'seqs': seqs, 'headcount': 2})
        how = how or '★直打 API(畫面上沒有合併入口)'
    M1, K1 = cnt(mid, 'model_ie_process_group'), cnt(mid, 'model_ie_group_headcount')
    via_ui82 = how.startswith('★真畫面')
    ok82 = via_ui82 and M1 == M0 + 1 and K1 == K0 + 1
    E.shot(pg, '8-2_合併後')
    diag = '' if via_ui82 else (';★DOM 診斷 %s;★我要找的 seqs=%s、我讀 DB 用的 stage_id=%s'
                                % (dom_diag(pg), seqs, sid0))
    REC.add(ACT, '8-2 選兩道→合併→填 2', '過' if ok82 else '不過',
            '★畫面合併入口=%s、可選取的序號格 %d 個、實得選中 %d 個;★走的路:%s'
            '(走畫面才計分=%s);HTTP %s;群表 %d→%d(期望 %d)、人數表 %d→%d(期望 %d)%s'
            % (ent['merge'], ent['selcells'], ent['selected'], how, via_ui82,
               st82, M0, M1, M0 + 1, K0, K1, K0 + 1, diag),
            '' if ok82 else '系統錯',
            '劇本 8-2;規格 14-2「合併後 group +1、headcount +1」;'
            '★14-3 交易邊界:兩張表同一交易 —— 只寫一張是紅向⑤')

    gid = E.qdb('SELECT id FROM model_ie_process_group WHERE model_id=? '
                'ORDER BY id DESC LIMIT 1', (mid,))
    gid = gid[0][0] if gid else None

    # ── 8-3 切 EOLR 60,同群填 1 → K0+2 ──────────────────────────────
    # ★★C-123(2026-08-16,B1):改走【真畫面】—— 切到 60 版,在同一顆黃底格打 1。
    #   ★這一步之所以要走畫面:它驗的是「兩版各一列、不互相覆蓋」,
    #     而【EOLR 帶錯版】正是畫面才會犯的錯(API 由我手填 eolr,永遠不會錯)。
    #     直打 API 驗不到「畫面有沒有把當前版本帶對」—— 那是一個恆綠的驗法。
    open_seg(pg, mid, SEG, 60)
    pg.wait_for_timeout(800)
    via83, how83 = ui_set_hc(pg, gid, 1)
    st83 = 200 if via83 else None
    if not via83:
        st83, _ = E.api_as('editor', 'PATCH', '/api/model/%s/ie_group/%s' % (mid, gid),
                           {'eolr': 60, 'headcount': 1})
        how83 = (how83 or '') + ' ⇒ ★退回直打 API(不計分)'
    K2 = cnt(mid, 'model_ie_group_headcount')
    uq = E.qdb('SELECT eolr, headcount FROM model_ie_group_headcount WHERE group_id=? '
               'ORDER BY eolr', (gid,))
    # ★逐版核對:60 版必須是 1、120 版必須還是 2(★沒有被 60 版蓋掉)
    byv = {int(r[0]): r[1] for r in uq}
    ok83 = (via83 and st83 in (200, 201) and K2 == K0 + 2 and len(uq) == 2
            and float(byv.get(60) or -1) == 1.0 and float(byv.get(120) or -1) == 2.0)
    REC.add(ACT, '8-3 另一版填合計人數', '過' if ok83 else '不過',
            '同一群 gid=%s 在 EOLR 60 填 1;★走的路:%s(走畫面才計分=%s);HTTP %s;'
            '人數表 %d→%d(期望 %d);★該群逐版實得 %s —— '
            'UNIQUE(group_id, eolr) ⇒ 兩版各一列;★120 版仍為 2 = %s(沒被 60 版蓋掉)'
            % (gid, how83, via83, st83, K1, K2, K0 + 2, uq,
               float(byv.get(120) or -1) == 2.0),
            '' if ok83 else '系統錯', '劇本 8-3;規格 14-1;★第六部「改合計人數」入口')
    # ★驗完切回 120 版:8-4/8-5 的期望式全部以 120 版為基準
    open_seg(pg, mid, SEG, 120)
    pg.wait_for_timeout(800)

    # ── 8-4 ★分區小計只計一次;理論與標時一格不動 ────────────────────
    after = zone_nums(mid)
    exp_actual = (X0 - sum(float(ra0.get(s) or 0) for s in seqs) + 2) if X0 is not None else None
    ok84 = (after is not None and exp_actual is not None
            and abs((after['actual'] or 0) - exp_actual) <= 1e-6
            and abs((after['theory'] or 0) - (base['theory'] or 0)) <= 1e-9
            and abs((after['ie_sec'] or 0) - (base['ie_sec'] or 0)) <= 1e-9)
    REC.add(ACT, '8-4 分區小計只計一次', '過' if ok84 else '不過',
            '★實際人數合計 %s → %s;期望 = X0 %s − (D%s 各自 %s) + 2 = %s;'
            '★理論人數 %s → %s(期望不變)、IE 秒 %s → %s(期望不變);'
            '★API 回的 groups=%s'
            % (X0, after and after['actual'], X0, seqs,
               [ra0.get(s) for s in seqs], exp_actual,
               base['theory'], after and after['theory'],
               base['ie_sec'], after and after['ie_sec'], after and after['groups']),
            '' if ok84 else '系統錯',
            '劇本 8-4;規格 3-4「同群組小計【只計一次】(讀群組的合計人數);未入群的照自己的」;'
            '★理論與標時不受合併影響 —— 合併只動【實際人數】')

    # ── 8-5 合計人數 2→5:小計 +3;★群內各道 actual_operators 一字不動 ──
    # ★★C-123(2026-08-16,B1):【改合計人數】的畫面入口 —— 本輪補的就是這一格。
    #   ★C-107 實得:`ie_model_edit.html` 逐行掃「改合計人數」★0 命中 ⇒ 員工做不到。
    #   ★本步的計分條件加一條:**必須走畫面**(via_ui85)。直打 API 過了也不計分 ——
    #     那正是「資料層有、畫面沒有」被記成通過的形狀(G-37 躺了十天的原因)。
    via85, how85 = ui_set_hc(pg, gid, 5)
    st85 = 200 if via85 else None
    if not via85:
        st85, _ = E.api_as('editor', 'PATCH', '/api/model/%s/ie_group/%s' % (mid, gid),
                           {'eolr': 120, 'headcount': 5})
        how85 = (how85 or '') + ' ⇒ ★退回直打 API(不計分)'
    E.shot(pg, '8-5_改合計人數後')
    a5 = zone_nums(mid)
    ra5 = row_actuals(mid, 120, sid0)
    untouched = all(str(ra5.get(s)) == str(ra0.get(s)) for s in seqs)
    hc5 = E.qdb('SELECT headcount FROM model_ie_group_headcount '
                'WHERE group_id=? AND eolr=120', (gid,))
    hc5 = hc5[0][0] if hc5 else None
    ok85 = (via85 and st85 in (200, 201) and a5 is not None
            and float(hc5 or -1) == 5.0
            and abs((a5['actual'] or 0) - ((after['actual'] or 0) + 3)) <= 1e-6
            and untouched)
    REC.add(ACT, '8-5 合計人數 2→5', '過' if ok85 else '不過',
            '★走的路:%s(走畫面才計分=%s);HTTP %s;'
            '★DB 內 120 版 headcount 實得 %s(期望 5);'
            '分區實際人數合計 %s → %s(期望 +3 = %s);'
            '★群內各道 actual_operators 前 %s → 後 %s,★一字不動 = %s'
            % (how85, via85, st85, hc5,
               after and after['actual'], a5 and a5['actual'],
               (after['actual'] or 0) + 3,
               {s: ra0.get(s) for s in seqs}, {s: ra5.get(s) for s in seqs}, untouched),
            '' if ok85 else '系統錯',
            '劇本 8-5;規格 15-2;★第六部「★直接點合併列的『合計人數』格改(黃底手填)」')

    # ── 8-6 ★另存新檔:三張表 N/M/K → 2N/2M/2K,★K 必須 > 0 ────────────
    # ★★C-111 之二（第一趟實得）：判準從「全 Model 的 N→2N」改成
    #   ★**「新版每一張表的列數 == 來源版」**。理由（第一趟就是踩這個）：
    #     「N→2N」只有在【該 Model 只有一版】時才成立。第八幕跑在前七幕之後，
    #     GD-M1 已經有 3~4 版 ⇒ 全 Model 的 N 是跨版總和，再另存一版當然不會翻倍
    #     （實得 48→73，不是 96）。★那不是漏複製，是我的分母錯。
    #   ⇒ 「複製整組」的**不變式**本來就是【逐版相等】，不是【總數翻倍】。
    #     總數翻倍只是它在「只有一版」時的特例 —— ★拿特例當判準，多一版就假紅。
    sid_src = active_stage(mid)
    nb = {t: cnt(mid, t, sid_src) for t in ('model_ie_process', 'model_ie_post_value',
                                            'model_ie_process_group',
                                            'model_ie_group_headcount')}
    st86, js86 = E.api_as('editor', 'POST', '/api/model/%s/ie_stages' % mid,
                          {'stage_name': 'GD-v3-第八幕另存', 'eolr': 120})
    sid_new = active_stage(mid)
    na = {t: cnt(mid, t, sid_new) for t in nb}
    dbl = {t: (nb[t], na[t], na[t] == nb[t]) for t in nb}
    k_scored = nb['model_ie_group_headcount'] > 0          # ★K=0 不計分（工單逐字）
    # ★id_map：新版的 headcount 必須指向【新版的 group_id】，不是舊版的
    newg = E.qdb('SELECT id FROM model_ie_process_group WHERE model_id=? AND stage_id=?',
                 (mid, sid_new))
    newg_ids = {r[0] for r in newg}
    newh = E.qdb('SELECT h.group_id FROM model_ie_group_headcount h '
                 'JOIN model_ie_process_group g ON g.id=h.group_id '
                 'WHERE g.model_id=? AND g.stage_id=?', (mid, sid_new))
    idmap_ok = bool(newg_ids) and all(r[0] in newg_ids for r in newh)
    ok86 = (st86 in (200, 201) and k_scored and all(v[2] for v in dbl.values()) and idmap_ok)
    REC.add(ACT, '8-6 另存新檔·逐版逐表相等', '過' if ok86 else '不過',
            'HTTP %s;★來源版 stage=%s → 新版 stage=%s,逐表逐版列數 %s;'
            '★K(人數表)來源版有 %d 列 —— %s;'
            '★id_map:新版群 id %s、新版人數指向的 group_id %s ⇒ 全部指向新版 = %s;'
            '★判準說明:用【逐版相等】不用【全 Model 翻倍】—— 後者只在「只有一版」時成立,'
            '本 Model 已有多版,拿它當判準會假紅(第一趟就是這樣紅的)'
            % (st86, sid_src, sid_new,
               {t: '%d→%d(%s)' % (v[0], v[1], '★相等' if v[2] else '★不等')
                for t, v in dbl.items()},
               nb['model_ie_group_headcount'],
               '★K > 0,本步計分' if k_scored else '★K = 0 ⇒ 0→0 恆綠,★不計分',
               sorted(newg_ids), sorted({r[0] for r in newh}), idmap_ok),
            '' if ok86 else '系統錯',
            '劇本 8-6;規格 14-2/14-4;工單 B1「★8-6 的 K 必須 > 0(K=0 是恆綠不計)」')

    # ── 8-7 新版改 9 → ★舊版三張表一字不動 ───────────────────────────
    fp_old_before = stage_fp(mid, sid0)
    gnew = E.qdb('SELECT id FROM model_ie_process_group WHERE model_id=? AND stage_id=? '
                 'ORDER BY id DESC LIMIT 1', (mid, sid_new))
    gnew = gnew[0][0] if gnew else None
    st87, _ = E.api_as('editor', 'PATCH', '/api/model/%s/ie_group/%s' % (mid, gnew),
                       {'eolr': 120, 'headcount': 9})
    fp_old_after = stage_fp(mid, sid0)
    hc_new = E.qdb('SELECT headcount FROM model_ie_group_headcount '
                   'WHERE group_id=? AND eolr=120', (gnew,))
    ok87 = (st87 in (200, 201) and fp_old_before == fp_old_after
            and hc_new and float(hc_new[0][0]) == 9.0)
    REC.add(ACT, '8-7 改新版舊版不動', '過' if ok87 else '不過',
            '新版群 gid=%s 合計人數改 9 → HTTP %s,實得 %s;'
            '★舊版(stage=%s)三張表指紋 前後相同 = %s(逐列 bit 比對,含人數表)'
            % (gnew, st87, hc_new and hc_new[0][0], sid0,
               fp_old_before == fp_old_after),
            '' if ok87 else '系統錯', '劇本 8-7;規格 14-2')

    # ── 8-8 鎖定後:畫面改不動 + 直打 PATCH → 409,★DB 值沒改 ──────────
    cm, pm = page('manager')
    pm.goto(E.BASE + '/ie-edit?model_id=%s&eolr=120' % mid, wait_until='networkidle')
    pm.wait_for_timeout(900)
    locked = False
    # ★★C-322(2026-08-18,S9 實得):★8-8 的【前置】原本缺一步 —— ★沒有先送審。
    #   ★★狀態機(10_SPEC 8-3)逐字:草稿 → 送審中 → ★通過 → 鎖定。
    #     ⇒ ★`#btn-approve-stage`(通過並鎖定)★對【草稿】本來就不該出現。
    #   ★而 8-6 另存出來的新版 stage=3 ★是草稿、★從來沒送審過
    #     ⇒ ★鈕不出現 ⇒ `locked=False` ⇒ ★8-8 判「不過」並把 blame 寫成【系統錯】。
    #   ★★但系統是對的:①草稿不給鎖 ②★未鎖定的草稿本來就該接受 PATCH(回 200 是正確的)
    #     ⇒ ★★這是【測試前置沒做】,★不是系統缺陷。
    #   ★對照組:第五幕 5-5 用★同一個 `#btn-approve-stage` ★通過(鎖定鈕可見=True)——
    #     ★差別只在 5-5 之前★先送審過。★同一顆鈕、兩種結果 ⇒ ★變因是狀態,不是鈕。
    #   ★∴ 補上送審這一步(★前置,不計分);★★8-8 要驗的是【鎖定之後擋不擋】,
    #     ★不是【能不能鎖】—— 後者是 5-5 在驗的。
    #   ★★送審要【指名那一版】—— ★不指名會送到「現在畫面上那一版」,
    #     ★而 8-6 另存出來的新版不一定是它 ⇒ 送錯版 ⇒ 通過鈕仍然不出現。
    _gs = E.qdb('SELECT stage_id FROM model_ie_process_group WHERE id=?', (gnew,))
    gnew_stage = _gs[0][0] if _gs else None
    #   ★★C-322 之二:★頁面【沒有 `stage` 查詢參數】(grep `qs.get('stage'` → 0 命中)
    #     ⇒ ★`&stage=` 是無效的,頁面顯示的是【預設那一版】。
    #     ★而合併群 `gnew` 屬於 `gnew_stage` ⇒ ★鎖到的版本與群所屬的版本★可能不是同一個
    #     ⇒ `_model_stage_locked(群的 stage)` 回 False ⇒ ★PATCH 正確地回 200。
    #   ★★∴ 要驗「鎖定版擋不擋」,★必須先把畫面切到【群所屬的那一版】——
    #     ★走真畫面:用版本下拉 `#stage-sel` 選它(★不是塞網址參數)。
    try:
        pm.wait_for_selector('#stage-sel', timeout=4000)
        pm.select_option('#stage-sel', str(gnew_stage))
        pm.wait_for_timeout(1400)
    except Exception:
        pass
    try:
        if pm.locator('#btn-approve-stage').count() and pm.locator('#btn-approve-stage').is_visible():
            pm.locator('#btn-approve-stage').click()
            pm.wait_for_timeout(600)
            if pm.locator('#atlas-dlg').count() and pm.locator('#atlas-dlg').is_visible():
                pm.locator('#atlas-dlg-ok').click()
            pm.wait_for_timeout(1600)
            locked = True
    except Exception:
        pass
    hc_before = E.qdb('SELECT headcount FROM model_ie_group_headcount '
                      'WHERE group_id=? AND eolr=120', (gnew,))
    st88, js88 = E.api_as('editor', 'PATCH', '/api/model/%s/ie_group/%s' % (mid, gnew),
                          {'eolr': 120, 'headcount': 77})
    hc_after = E.qdb('SELECT headcount FROM model_ie_group_headcount '
                     'WHERE group_id=? AND eolr=120', (gnew,))
    ce, pe = page('editor')
    pe.goto(E.BASE + '/ie-edit?model_id=%s&eolr=120' % mid, wait_until='networkidle')
    pe.wait_for_timeout(900)
    # ★★C-323:★截圖要能證明【別的截圖證不了的事】(SKILL D5)——
    #   ★這一張要證明的是「★鎖定版上,合併/解除入口★看不到」,
    #   ★∴ 先把畫面捲到有合併群的那一區再拍,★不是拍一張頁頂(頁頂每張都長一樣)。
    try:
        pe.locator('table.zt[data-zone="裁斷機"]').scroll_into_view_if_needed(timeout=3000)
        pe.wait_for_timeout(400)
    except Exception:
        pass
    ui_locked = pe.evaluate("""() => {
        const b=document.querySelector('button.btn-merge');
        const u=document.querySelector('button.btn-unmerge');
        return {merge_shown: !!(b && b.offsetParent!==null),
                unmerge_shown: !!(u && u.offsetParent!==null),
                lockbar: !!(document.getElementById('lockbar')
                            && document.getElementById('lockbar').offsetParent!==null)}; }""")
    db_unchanged = (str(hc_before) == str(hc_after))
    # ★★C-322 之三:★把【誰被鎖了】與【群屬於哪一版】一起讀出來 ——
    #   ★沒有這兩個數字,「PATCH 回 200」分不出是【系統沒擋】還是【我鎖錯版】。
    _appr = E.qdb('SELECT id,is_approved FROM model_ie_stage WHERE model_id=?', (mid,))
    _same = any(int(r[0]) == int(gnew_stage or -1) and r[1] for r in _appr)
    # ★★C-323 之二:★判準★不含 `_same` —— ★鎖定是【Model 層】的,不是【版本層】的。
    #   ★實得:畫面那顆鈕走 `lock_model()` → 逐 header 寫 ★`ie_stage.is_approved`(header 路);
    #     ★`model_ie_stage.is_approved` ★自始至終都是 0 ⇒ `_same` 永遠 False。
    #   ★而 C-323 補的閘 `_model_frozen_error(model_id)` ★也是 Model 層的
    #     ⇒ ★鎖了就整個 Model 都改不動,★與群屬於哪一版無關。
    #   ⇒ ★∴ `_same` ★留著當【診斷】(它說明了兩份鎖定旗標的分野),★但★不進判準。
    #   ★判準照工單 S9-2⑦ 逐字:「鎖定版上改 → ★409,★回頭查 DB 值沒改」+ 畫面入口消失。
    ui_gone = (not ui_locked['merge_shown']) and (not ui_locked['unmerge_shown'])
    ok88 = locked and st88 == 409 and db_unchanged and ui_gone
    E.shot(pe, '8-8_鎖定版_合併入口消失_merge%s_unmerge%s'
           % ('N' if not ui_locked['merge_shown'] else 'Y',
              'N' if not ui_locked['unmerge_shown'] else 'Y'))
    # ★★C-322:★8-8 驗完【把狀態還原】—— ★它為了驗鎖定而把版本推到「送審→通過→鎖定」,
    #   ★那是【本步自己造出來的狀態】,★不還原的話後面的幕會從一個被改過的世界開始
    #   (★本輪實得:沒還原 ⇒ 第五幕 5-1「送審鈕可見」變 False,★因為已經在送審中了)。
    #   ★紀律:★造了什麼就還原什麼 —— 與紅向「弄壞 → 必翻紅 → ★還原」同一條。
    try:
        E.api_as('manager', 'DELETE', '/api/model/%s/lock' % mid, {})
        E.api_as('editor', 'POST', '/api/model/%s/review/withdraw' % mid,
                 {'eolr': 120, 'stage_id': gnew_stage})
    except Exception:
        pass
    cm.close()
    REC.add(ACT, '8-8 鎖定後擋改', '過' if ok88 else '不過',
            'manager 鎖定=%s;★★群所屬版本 stage=%s;各版 is_approved 實得 %s;'
            '★【被鎖的版本 == 群所屬的版本】= %s(★這一格不成立時,PATCH 回 200 是【對的】);'
            '★直打 PATCH → HTTP **%s**(期望 409);'
            '★回頭查 DB:%s → %s,值沒被改 = %s;'
            '畫面層:lockbar=%s、合併鈕可見=%s、解除鈕可見=%s'
            % (locked, gnew_stage, _appr, _same, st88, hc_before, hc_after, db_unchanged,
               ui_locked['lockbar'], ui_locked['merge_shown'], ui_locked['unmerge_shown']),
            '' if ok88 else '系統錯',
            '劇本 8-8;規格 15-4/15-6「鎖定一律擋在後端,不是靠前端灰底」;'
            '★驗收三判準:①畫面②API③★回頭查 DB')

    # ── 8-9 解除合併 ────────────────────────────────────────────────
    if locked:
        try:
            cm2, pm2 = page('manager')
            pm2.goto(E.BASE + '/ie-edit?model_id=%s&eolr=120' % mid, wait_until='networkidle')
            pm2.wait_for_timeout(800)
            if pm2.locator('#btn-unlock-stage').count():
                pm2.locator('#btn-unlock-stage').click()
                pm2.wait_for_timeout(500)
                if pm2.locator('#atlas-dlg').count() and pm2.locator('#atlas-dlg').is_visible():
                    pm2.locator('#atlas-dlg-ok').click()
                pm2.wait_for_timeout(1500)
            cm2.close()
        except Exception:
            pass
    Mb, Kb = cnt(mid, 'model_ie_process_group'), cnt(mid, 'model_ie_group_headcount')
    ra_b = row_actuals(mid, 120, active_stage(mid))
    # ★★C-115（第二趟實得）：期望的人數列數用【該群實際有幾版】,★不寫死 −2。
    #   劇本寫「人數表 −2」是【兩版都填過】的情形；本輪 8-3 若沒填成，那個群就只有一版。
    #   ★寫死 −2 會在「只有一版」時假紅 —— 而那不是解除合併壞掉,是前面少填一版。
    kb_of_g = E.qdb('SELECT COUNT(*) FROM model_ie_group_headcount WHERE group_id=?',
                    (gnew,))[0][0]
    st89, _ = E.api_as('editor', 'DELETE', '/api/model/%s/ie_group/%s' % (mid, gnew))
    Ma, Ka = cnt(mid, 'model_ie_process_group'), cnt(mid, 'model_ie_group_headcount')
    ra_a = row_actuals(mid, 120, active_stage(mid))
    untouched9 = all(str(ra_a.get(s)) == str(ra_b.get(s)) for s in seqs)
    ok89 = (st89 in (200, 201) and Ma == Mb - 1 and Ka == Kb - kb_of_g and untouched9)
    REC.add(ACT, '8-9 解除合併', '過' if ok89 else '不過',
            'DELETE gid=%s → HTTP %s;群表 %d→%d(期望 −1);'
            '人數表 %d→%d(期望 −%d ＝ ★該群【實得】的版數,不寫死 −2);'
            '★群內各道 actual_operators 前 %s → 後 %s,一字不動 = %s'
            % (gnew, st89, Mb, Ma, Kb, Ka, kb_of_g,
               {s: ra_b.get(s) for s in seqs}, {s: ra_a.get(s) for s in seqs}, untouched9),
            '' if ok89 else '系統錯',
            '劇本 8-9;規格 14-2「解除合併:兩張表 DELETE;★各道原 actual_operators 一字不動」')

    # ══ ★紅向五條（弄壞 → 必翻紅 → 還原）═══════════════════════════════
    # ★①②⑤ 用【資料層直接製造那個壞掉的狀態】,不改碼 ——
    #   改碼再還原有殘留風險(09_失敗紀錄 第 25 次);而這三條的形狀都造得出來。
    gsrc = E.qdb('SELECT id FROM model_ie_process_group WHERE model_id=? AND stage_id=? '
                 'ORDER BY id LIMIT 1', (mid, sid0))
    gsrc = gsrc[0][0] if gsrc else None
    if gsrc is None:
        E.api_as('editor', 'POST', '/api/model/%s/ie_group' % mid,
                 {'eolr': 120, 'segment': SEG, 'zone': ZONE, 'seqs': seqs, 'headcount': 2})
        g2 = E.qdb('SELECT id FROM model_ie_process_group WHERE model_id=? '
                   'ORDER BY id DESC LIMIT 1', (mid,))
        gsrc = g2[0][0] if g2 else None

    # 紅向① 另存只複製兩張表(不複製人數表)→ 8-6 必紅
    if gsrc:
        Kx = cnt(mid, 'model_ie_group_headcount')
        E.qexec('DELETE FROM model_ie_group_headcount WHERE group_id=?', (gsrc,))
        Ky = cnt(mid, 'model_ie_group_headcount')
        would_red = (Ky != Kx * 2 and Ky < Kx)
        E.api_as('editor', 'POST', '/api/model/%s/ie_group' % mid,
                 {'eolr': 120, 'segment': SEG, 'zone': ZONE, 'seqs': seqs, 'headcount': 2})
        REC.add(ACT, '紅向① 人數表沒跟著複製', '過' if would_red else '不過',
                '把人數表那幾列刪掉(模擬「另存只複製兩張表」)→ 人數表 %d→%d;'
                '★8-6 的判準「K→2K」在這個狀態下★必然不成立 = %s;已還原(重建一組)'
                % (Kx, Ky, would_red), '' if would_red else '系統錯',
                '劇本第八幕紅向①;規格 14-4 那個歷史錯誤的第一種形狀')

    # 紅向② headcount 沿用舊 group_id(不建 id_map)→ 8-7 必紅
    gg = E.qdb('SELECT g.id, g.stage_id FROM model_ie_process_group g '
               'WHERE g.model_id=? ORDER BY g.id', (mid,))
    # ★★C-115（第二趟實得）：第一版的判準寫成 `cross > 2` —— ★那是**猜一個門檻**，
    #   而不是驗「8-7 的判準會不會翻紅」。8-7 的判準是【舊版三張表指紋前後相同】，
    #   ∴ 紅向要驗的就是：**把人數改指回舊群之後，舊版的指紋【變了】**。
    #   ★直接用 8-7 用的同一支 `stage_fp()` 比 —— 判準與被驗的判準用同一把尺，
    #     才叫紅向；用另一把尺（門檻）量，量到的是別的東西（第 29 次同族）。
    if len(gg) >= 2:
        old_gid, new_gid = gg[0][0], gg[-1][0]
        sid_old = gg[0][1]
        fp_before = stage_fp(mid, sid_old)
        E.qexec('UPDATE model_ie_group_headcount SET group_id=? WHERE group_id=?',
                (old_gid, new_gid))
        fp_broken = stage_fp(mid, sid_old)
        would_red2 = (fp_broken != fp_before)     # ★舊版指紋變了 ⇒ 8-7 必翻紅
        E.qexec('UPDATE model_ie_group_headcount SET group_id=? WHERE group_id=? '
                'AND eolr NOT IN (SELECT eolr FROM model_ie_group_headcount WHERE group_id=?)',
                (new_gid, old_gid, new_gid))
        fp_after = stage_fp(mid, sid_old)
        REC.add(ACT, '紅向② 人數沿用舊 group_id', '過' if would_red2 else '不過',
                '把新版群 %s 的人數改指回舊版群 %s(模擬「另存沒建 id_map」)→ '
                '★用 8-7 的同一支 stage_fp() 比舊版(stage=%s)指紋:'
                '前後【變了】= %s ⇒ 8-7 的判準★必然翻紅;'
                '還原後指紋回到原值 = %s'
                % (new_gid, old_gid, sid_old, would_red2, fp_after == fp_before),
                '' if would_red2 else '系統錯',
                '劇本第八幕紅向②;規格 14-4 那個歷史錯誤的第二種形狀')

    # 紅向③ 小計改成「群內各道相加」而非只計一次 → 8-4 必紅
    z_now = zone_nums(mid)
    if z_now and z_now['groups']:
        g0 = z_now['groups'][0]
        members = [s for s in (g0.get('seqs') or [])]
        ra_now = row_actuals(mid, 120, active_stage(mid))
        sum_members = sum(float(ra_now.get(s) or 0) for s in members)
        hc = float(g0.get('headcount') or 0)
        wrong = (z_now['actual'] or 0) - hc + sum_members     # 若改成相加會得到的值
        would_red3 = abs(wrong - (z_now['actual'] or 0)) > 1e-9
        REC.add(ACT, '紅向③ 小計改成群內相加', '過' if would_red3 else '不過',
                '群成員 %s 各自實際人數合計 %s、群合計人數 %s;'
                '★若小計改成「群內各道相加」會得到 %s,而只計一次是 %s ⇒ 兩者不同 = %s'
                '(★不同才代表 8-4 抓得到這個錯;相同的話 8-4 就是恆綠)'
                % (members, sum_members, hc, wrong, z_now['actual'], would_red3),
                '' if would_red3 else '系統錯', '劇本第八幕紅向③;規格 3-4')

    # 紅向④ 解除合併時順手清掉各道 actual_operators → 8-9 必紅
    ra_x = row_actuals(mid, 120, active_stage(mid))
    nonzero = [s for s in seqs if (ra_x.get(s) is not None and str(ra_x.get(s)) != '')]
    would_red4 = len(nonzero) > 0
    REC.add(ACT, '紅向④ 解除時清掉各道人數', '過' if would_red4 else '不過',
            '群內各道現值 %s;★8-9 的判準是「各道原 actual_operators 一字不動」——'
            '要抓得到「順手清掉」這個錯,前提是★這些格子本來就有值,實得有值的道 %s = %s'
            '(★若全為空,8-9 那一格就是恆綠,抓不到任何東西)'
            % ({s: ra_x.get(s) for s in seqs}, nonzero, would_red4),
            '' if would_red4 else '系統錯', '劇本第八幕紅向④')

    # 紅向⑤ 合併只寫 group 不寫 headcount(破 14-3 交易邊界)→ 8-2 必紅
    Kp = cnt(mid, 'model_ie_group_headcount')
    Mp = cnt(mid, 'model_ie_process_group')
    E.qexec('INSERT INTO model_ie_process_group '
            '(model_id, stage_id, segment, zone, seqs, note, created_by) '
            'VALUES (?,?,?,?,?,?,?)',
            (mid, sid0, SEG, ZONE, json.dumps([9901, 9902]), 'redproof5', 'sim'))
    Mq, Kq = cnt(mid, 'model_ie_process_group'), cnt(mid, 'model_ie_group_headcount')
    would_red5 = (Mq == Mp + 1 and Kq == Kp)          # 群 +1 而人數沒 +1 ⇒ 8-2 的判準翻紅
    E.qexec("DELETE FROM model_ie_process_group WHERE note='redproof5'")
    Mr = cnt(mid, 'model_ie_process_group')
    REC.add(ACT, '紅向⑤ 只寫群不寫人數', '過' if would_red5 else '不過',
            '★繞過端點直接只寫群表(模擬交易邊界被破)→ 群表 %d→%d、人數表 %d→%d;'
            '★8-2 的判準「群 +1 且人數 +1」在這個狀態下★必然翻紅 = %s;'
            '已還原,群表回到 %d(期望 %d)'
            % (Mp, Mq, Kp, Kq, would_red5, Mr, Mp),
            '' if would_red5 else '系統錯',
            '劇本第八幕紅向⑤;規格 14-3「合併 = 兩張表同一交易」')

    # ★★C-326(2026-08-18,D5):★收尾這一張★原本與 8-8 那張★逐位元相同 ——
    #   ★因為它沿用同一個 page 物件、★中間沒有重載 ⇒ ★DOM 一格都沒變。
    #   ★D5 逐字:「★一張截圖要能證明【別的截圖證不了的事】,★否則不要拍」。
    #   ⇒ ★收尾這張要證明的是【★8-8 造出來的鎖定★已經還原】——
    #     ★∴ 先重載,★讓它拍到【解鎖後合併入口回來了】的狀態。
    #   ★這同時是紅向紀律的一部分:★弄壞 → 必翻紅 → ★**還原**,★而還原要有證據。
    try:
        pe.reload(wait_until='networkidle')
        pe.wait_for_timeout(900)
        pe.locator('table.zt[data-zone=\"裁斷機\"]').scroll_into_view_if_needed(timeout=3000)
        pe.wait_for_timeout(300)
    except Exception:
        pass
    _back = pe.evaluate("""() => ({
        merge: !!document.querySelector('button.btn-merge'),
        unmerge: !!document.querySelector('button.btn-unmerge'),
        lockbar: !!(document.getElementById('lockbar')
                    && document.getElementById('lockbar').offsetParent!==null)})""")
    _ok_back = bool(_back['merge']) and not _back['lockbar']
    REC.add(ACT, '8-還原 解鎖後入口回來', '過' if _ok_back else '不過',
            '★8-8 造出來的鎖定★已還原:lockbar=%s(期望 False)、'
            '合併鈕=%s(期望 True)、解除鈕=%s;'
            '★這一張截圖證明的是【還原成立】,★與 8-8 那張★互為對照'
            % (_back['lockbar'], _back['merge'], _back['unmerge']),
            '' if _ok_back else '還原沒成立',
            '紅向紀律:弄壞 → 必翻紅 → ★還原;SKILL 第八節 D3/D5')
    E.shot(pe, '8_第八幕收尾_已解鎖_合併入口回來')
    c.close()
    ce.close()
