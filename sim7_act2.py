# -*- coding: utf-8 -*-
r"""SIM 七幕 · 第二幕：editor 建滿 19 分區（ORDERS_20260814_1800 S2，最重的一幕）。

判準＝規格書 9-2 的逐格期望值（EOLR 120，CSA 除數 30；STF 除數 18.947）。
★全程真畫面一格一格打字（`keyboard.type`），不用 fill()、不用 evaluate() 改 DOM。
★每一區：先讀「這一區畫面上真的有哪些欄」→ 能填的填、缺的記缺 → 存檔 → 逐格比對。
"""
import os
import sys

import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# 畫面上的 class 對照（逐字抄自 ie_model_edit.html:675-698）
SRC_CLASS = {'normal_time': 'nt', 'allowance_pct': 'ap', 'actual_operators': 'ac',
             'part_name': 'part', 'mat_cat': 'cat', 'process_name': 'pn',
             'layers_per_cut': 'lay', 'qty_per_pair': 'qty', 'cut_per_hour': 'cph',
             'interlock_cut': 'il', 'equipment_type': 'eq', 'machine': 'mc',
             'machine_qty': 'mq', 'remark': 'rm', 'process_name_vi': 'pnvi'}
DER_CLASS = {'standard_time': 'st-out',      # 2026-10-12 依 C-505 + 1045 條 2:移除 production_target:'tg-out'
                 
             'theory_operators': 'th-out'}


def src_cls(col):
    return SRC_CLASS.get(col, 's-' + col)


def der_cls(col):
    return DER_CLASS.get(col, 'd-' + col)


# ── 規格書 9-2 逐格劇本 ───────────────────────────────────────────────────────
# ★2026-10-12 【依 C-505 + BT-18 改以資料頁籤為基準;原依 ⑪欄位明細,⑪ 非基準】(中樞 20261012_0850 條 2;對帳 tools/verify_spec92.py 34/34)
#   D1/D2 依 C-310(標時=正常×(1+寬放))、生產目標整欄移除(C-505);D3~D9、S4、A2、水蜘蛛 輸入欄改為資料頁籤『裁斷/針車/成型』頁籤的輸入欄。
#   輸入數值的選定見 10_SPEC §9-2『中樞 20261012_0850 條 2』一節(原有對應欄的數字保留;缺的欄補 層1 片1、寬放 12%/10%)。
# (段, 分區, 道名, {源頭欄: 值}, {衍生欄: 期望值})
PLAY = [
    ('cutting', '裁斷機', 'D1',   # 取自資料頁籤 裁斷!r11
     {'part_name': 'D1', 'layers_per_cut': 4, 'qty_per_pair': 2, 'cut_per_hour': 300, 'interlock_cut': 1, 'allowance_pct': 10},
     {'standard_time': 6.6, 'theory_operators': 0.22}),
    ('cutting', '裁斷機', 'D2',   # 取自資料頁籤 裁斷!r12
     {'part_name': 'D2', 'layers_per_cut': 2, 'qty_per_pair': 1, 'cut_per_hour': 180, 'interlock_cut': 2, 'allowance_pct': 10},
     {'standard_time': 5.5, 'theory_operators': 0.183}),
    ('cutting', '裁斷手工', 'D3',   # 取自資料頁籤 裁斷!r20
     {'process_name': 'D3', 'normal_time': 10, 'allowance_pct': 10},
     {'standard_time': 11.0, 'theory_operators': 0.367}),
    ('cutting', 'ATOM', 'D4',   # 取自資料頁籤 裁斷!r28
     {'part_name': 'D4', 'layers_per_cut': 4, 'machine_speed': 2000, 'qty_per_pair': 2, 'machine_cut_time': 30, 'allowance_pct': 12},
     {'standard_time': 16.8, 'theory_operators': 0.56}),
    ('cutting', 'EMMA', 'D5',   # 取自資料頁籤 裁斷!r36
     {'part_name': 'D5', 'layers_per_cut': 4, 'machine_speed': 2000, 'qty_per_pair': 2, 'machine_cut_time': 30, 'allowance_pct': 12},
     {'standard_time': 16.8, 'theory_operators': 0.56}),
    ('cutting', 'Laser', 'D6',   # 取自資料頁籤 裁斷!r44
     {'part_name': 'D6', 'layers_per_cut': 4, 'machine_speed': 2000, 'qty_per_pair': 2, 'machine_cut_time': 30, 'allowance_pct': 12},
     {'standard_time': 16.8, 'theory_operators': 0.56}),
    ('cutting', 'YINGHUI', 'D7',   # 取自資料頁籤 裁斷!r52
     {'part_name': 'D7', 'layers_per_cut': 4, 'machine_speed': 2000, 'qty_per_pair': 2, 'machine_cut_time': 30, 'allowance_pct': 12},
     {'standard_time': 16.8, 'theory_operators': 0.56}),
    ('cutting', '移印', 'D8',   # 取自資料頁籤 裁斷!r60
     {'process_name': 'D8', 'normal_time': 10, 'allowance_pct': 10},
     {'standard_time': 11.0, 'theory_operators': 0.367}),
    ('cutting', '轉印', 'D9',   # 取自資料頁籤 裁斷!r68
     {'process_name': 'D9', 'normal_time': 10, 'allowance_pct': 10},
     {'standard_time': 11.0, 'theory_operators': 0.367}),
    ('cutting', '其它直工', '水蜘蛛',   # 資料頁籤『其它直工』水蜘蛛 實際人數 2(裁斷!C76 / 針車!C39 / 成型!C32 / STF!C37);沒有標時、理論人數(1045:不進理論合計)
     {'process_name': '水蜘蛛', 'actual_operators': 2}, {}),
    ('stitching', '針車主流', 'S1',   # 取自資料頁籤 針車!r11
     {'process_name': 'S1', 'normal_time': 10, 'allowance_pct': 10},
     {'standard_time': 11.0, 'theory_operators': 0.367}),
    ('stitching', '針車支流', 'S2',   # 取自資料頁籤 針車!r18
     {'process_name': 'S2', 'normal_time': 10, 'allowance_pct': 10},
     {'standard_time': 11.0, 'theory_operators': 0.367}),
    ('stitching', '折边', 'S3',   # 取自資料頁籤 針車!r25
     {'process_name': 'S3', 'normal_time': 10, 'allowance_pct': 10},
     {'standard_time': 11.0, 'theory_operators': 0.367}),
    ('stitching', '電腦針車', 'S4',   # 取自資料頁籤 針車!r32
     {'process_name': 'S4', 'bobbin_change_time': 4, 'manual_time': 60, 'clamp_change_time': 8, 'machine_time': 76, 'allowance_pct': 10},
     {'normal_time': 28.0, 'standard_time': 30.8, 'theory_operators': 1.027}),
    ('stitching', '其它直工', '水蜘蛛',   # 資料頁籤『其它直工』水蜘蛛 實際人數 2(裁斷!C76 / 針車!C39 / 成型!C32 / STF!C37);沒有標時、理論人數(1045:不進理論合計)
     {'process_name': '水蜘蛛', 'actual_operators': 2}, {}),
    ('assembly', '成型主流', 'A1',   # 取自資料頁籤 成型!r11
     {'process_name': 'A1', 'normal_time': 10, 'allowance_pct': 10},
     {'standard_time': 11.0, 'theory_operators': 0.367}),
    ('assembly', '成型UV', 'A2',   # 取自資料頁籤 成型!r25
     {'process_name': 'A2', 'row_eolr': 190, 'normal_time': 10, 'allowance_pct': 10},
     {'standard_time': 11.0, 'theory_operators': 0.581}),
    ('assembly', '其它直工', '水蜘蛛',   # 資料頁籤『其它直工』水蜘蛛 實際人數 2(裁斷!C76 / 針車!C39 / 成型!C32 / STF!C37);沒有標時、理論人數(1045:不進理論合計)
     {'process_name': '水蜘蛛', 'actual_operators': 2}, {}),
    ('stf', '打粗', 'T1',   # 取自資料頁籤 STF!r10
     {'process_name': 'T1', 'row_eolr': 190, 'normal_time': 10, 'allowance_pct': 10},
     {'standard_time': 11.0, 'theory_operators': 0.581}),
    ('stf', '水洗', 'T2',   # 取自資料頁籤 STF!r17
     {'process_name': 'T2', 'row_eolr': 190, 'normal_time': 10, 'allowance_pct': 10},
     {'standard_time': 11.0, 'theory_operators': 0.581}),
    ('stf', '照射', 'T3',   # 取自資料頁籤 STF!r24
     {'process_name': 'T3', 'row_eolr': 190, 'normal_time': 10, 'allowance_pct': 10},
     {'standard_time': 11.0, 'theory_operators': 0.581}),
    ('stf', '貼底', 'T4',   # 取自資料頁籤 STF!r30
     {'process_name': 'T4', 'row_eolr': 190, 'normal_time': 10, 'allowance_pct': 10},
     {'standard_time': 11.0, 'theory_operators': 0.581}),
    ('stf', '其它直工', '水蜘蛛',   # 資料頁籤『其它直工』水蜘蛛 實際人數 2(裁斷!C76 / 針車!C39 / 成型!C32 / STF!C37);沒有標時、理論人數(1045:不進理論合計)
     {'process_name': '水蜘蛛', 'actual_operators': 2}, {}),
]

POSTS = [('印线/画线', 120, 4), ('磨皮', 80, 2.667), ('强式片皮', 60, 2),
         ('削皮', 50, 1.667), ('擦膠', 40, 1.333), ('贴补强', 30, 1),
         ('涂边/烘毛边', 20, 0.667)]

# ★★2026-08-15：期望值改用 **02_GOLDEN_DATASET 的現行值**（C-044 移出同材共裁、
#   C-060 改用全精度）。★不再逐字抄三位小數 —— C-060 逐字：
#   「先取整再加總會掉數字，而且掉得很小、沒有人會發現」（R8）。
#     cutting   571.1 / 21.036667   （原 563.2 / 21.44：563.2 是 C-041 之前把 post 當 380；
#                                     21.44 含同材共裁 0.403）
#     stitching  99.16 / 5.305333
#     assembly    49.5 / 3.65
#     stf          110 / 8.805556   （除數 3600÷190 ＝ 18.947368）
# ★2026-10-12 重算(中樞 20261012_1045 條 4:輸入取資料頁籤範例值,不自創):理論人數合計不含水蜘蛛;成型UV/STF 用逐列 EOLR 190。
#     cutting 512.3 / 17.076667   stitching 63.8 / 2.126667   assembly 22 / 0.947222   stf 44 / 2.322222(由 tools/verify_spec92.py 路 1 手算;系統實算 34/34 對上)
SEG_EXPECT = {'cutting': (512.3, 17.076667), 'stitching': (63.8, 2.126667),
              'assembly': (22, 0.947222), 'stf': (44, 2.322222)}

# ★本輪【結構上建不出來】的部分，逐項列名 + 數值，用來把差額解釋乾淨。
#   格式：段 → ((標時扣除, 說明), (理論人數扣除, 說明))
# ★★2026-08-15 全部重算：C-050~C-057 之後，先前四項「建不出來」有三項已經建得出來。
#   ★留下來的**只有一項**：post 第 7 組 —— 端點與入口都做了（C-052），
#     但**這支腳本還不會去點那顆「＋工序組」鈕**（腳本沒教會，不是系統不給）。
#     ∴ 它是【腳本待補】不是【系統缺口】，在下面的說明字串裡逐字寫明。
# ★★2026-08-15 二修：`run_posts()` 已教會去點「＋工序組」把第 7 組建出來（C-052），
#   ∴ **四段都沒有「建不出來」的項目了** —— 扣除額一律 0。
#   ★這一張表歸零本身就是本輪的成果:先前它有四項,每一項都是一個結構缺口。
#   ★留著這張表(而不是刪掉)是刻意的:下一次再出現「建不出來」的東西時,
#     它要被**逐項列名 + 數值**寫在這裡,而不是讓差額混在「實得 ≠ 期望」裡不知去向。
UNREACHABLE = {
    'cutting': ((0, '無'), (0, '無')),
    'stitching': ((0, '無'), (0, '無')),
    'assembly': ((0, '無'), (0, '無')),
    'stf': ((0, '無'), (0, '無')),
}


def num(txt):
    try:
        return float(str(txt).strip().replace(',', ''))
    except (TypeError, ValueError):
        return None


def close(a, b, tol=0.005):
    if a is None or b is None:
        return False
    # ★畫面一律顯示到小數第一位(C-944、規格 40-2;『值那一層不動』):量到的是顯示值 ⇒ 也接受『恰等於期望值四捨五入到一位小數』(精準相等,不是放寬容差)。
    if abs(a - round(b, 1)) < 1e-9:
        return True
    return abs(a - b) <= max(tol, abs(b) * 0.001)


def open_seg(pg, mid, seg, eolr=120):
    pg.goto('%s/ie-edit?model_id=%s&eolr=%d&segment=%s' % (E.BASE, mid, eolr, seg),
            wait_until='networkidle')
    pg.wait_for_timeout(1200)


def zone_table(pg, zone):
    return pg.locator('table.zt[data-zone="%s"]' % zone)


def new_row(pg, zone):
    """該分區底下那一行常駐空白新增列（規格 5-4：不設「新增」按鈕）。"""
    return zone_table(pg, zone).locator('tbody tr[data-newrow="1"]').last


def type_into(pg, row, cls, val):
    """真點真打一格。★**打不進去要回 False,不得讓整輪炸掉**。

    ★2026-08-15 實得(S3 第三趟):第五幕 5-3 在「送審成功之後」才第一次跑到,
      而待審版是**凍結的**(規格 05 部 #13:四角色都不能改)⇒ 那一格 disabled
      ⇒ `click()` 30 秒 timeout → **整支 sim 當場 exit 1,第七幕根本沒跑到**。
    ★這是腳本的脆弱,不是系統的缺陷:先前 5-1 一直失敗,∴ 這條路從來沒被走到過。
      ——「斷言若從未紅過可能沒在測東西」的另一面:**沒走到過的路等於沒寫過**。
    ∴ 一格打不進去只回 False,由呼叫端決定那是不是紅;整輪繼續跑完。
    """
    # ★★C-741(2026-08-21,E8/G-32):★連刀(`il`)與機種(`s-machine_type`)兩格
    #   ★已經是真的 `<select>` ⇒ ①選擇器不得再寫死 `input`;②★不能用打字的。
    #   ★不一起改的後果:★第二幕那兩格【填不進去】而系統其實是好的
    #     ＝ ★【劇本壞】被讀成【系統壞】,★是最難查的一種假紅。
    loc = row.locator(':is(input,select).%s' % cls.replace('/', '\\/'))
    if not loc.count():
        return False
    try:
        el = loc.first
        if (el.evaluate('e => e.tagName') or '').upper() == 'SELECT':
            # ★★真的用選的(★連打字都不可能 —— ★那正是換 tag 要的)。
            #   ★選不到那個值就是【實得選不到】,★不吞掉:回 False 由呼叫端判紅。
            el.select_option(value=str(val), timeout=4000)
            pg.wait_for_timeout(90)
            return True
        el.click(timeout=4000)
        pg.keyboard.press('Control+A')
        pg.keyboard.type(str(val), delay=12)
        pg.keyboard.press('Tab')
        pg.wait_for_timeout(90)
        return True
    except Exception:
        return False        # 灰底鎖死／唯讀／凍結版 —— 不是例外，是實得


def cols_on_screen(pg, zone):
    """這一區畫面上真的有哪些可填欄（讀 class，不改 DOM）。"""
    return pg.evaluate("""(z) => {
        const t = document.querySelector('table.zt[data-zone="' + CSS.escape(z) + '"]');
        if (!t) return null;
        const r = t.querySelector('tbody tr[data-newrow="1"]') || t.querySelector('tbody tr');
        if (!r) return [];
        return Array.from(r.querySelectorAll('input,select')).map(i => i.className);
    }""", zone)


def read_row(pg, zone, seq):
    """讀某一道的全部格子（class → value），只讀不寫。"""
    return pg.evaluate("""(a) => {
        const t = document.querySelector('table.zt[data-zone="' + CSS.escape(a.z) + '"]');
        if (!t) return null;
        const r = t.querySelector('tr[data-zone][data-seq="' + a.s + '"]');
        if (!r) return null;
        const o = {};
        r.querySelectorAll('input,select').forEach(i => { o[i.className] = i.value; });
        return o;
    }""", {'z': zone, 's': seq})


def save(pg):
    pg.locator('#btn-save').click()
    pg.wait_for_timeout(1800)
    return pg.locator('#msg').inner_text().strip()[:120]


def run(pg, mid, REC, ACT='二'):
    zones_seen = {}
    filled = {}
    for seg in ('cutting', 'stitching', 'assembly', 'stf'):
        open_seg(pg, mid, seg)
        zs = pg.evaluate("""() => Array.from(document.querySelectorAll('table.zt[data-zone]'))
            .map(t => t.getAttribute('data-zone'))""")
        zones_seen[seg] = zs
        REC.add(ACT, '分區清單·' + seg, '過' if zs else '不過',
                '畫面實得 %d 區：%s' % (len(zs), zs), '',
                '規格 1-2（C-044 後）：裁斷 8／針車 4／成型 2／STF 4 ＝ **18 區**'
                '（★水蜘蛛是【列】不是【分區】，不計入 —— F-125之二）')

    # ★★C-044 + F-125之二（2026-08-15 重寫這一段判準）：
    #   ①分區數 ＝ **18**，不是 19（同材共裁不是 IE 表的分區，見 13_業務定案 BT-1）
    #   ②★**水蜘蛛不算分區**：它是「列」不是「分區」（F-125之二），
    #     而 C-051 讓它在四頁籤都畫得出來 ⇒ `table.zt` 會多出四個
    #     ⇒ 先前那條 `total_zones == 19` 會讀到 22 而判紅 —— 那是**斷言錯**不是系統錯。
    #     ∴ 數分區時把水蜘蛛扣掉；水蜘蛛「有沒有出現」由本幕最後的「水蜘蛛列」單獨驗。
    WS = '水蜘蛛'
    zone_only = {s: [z for z in v if z != WS] for s, v in zones_seen.items()}
    total_zones = sum(len(v) for v in zone_only.values())
    want = {'cutting': 8, 'stitching': 4, 'assembly': 2, 'stf': 4}
    miss = {s: [z for z in ('裁斷機 裁斷手工 ATOM EMMA Laser YINGHUI 移印 轉印'.split()
                            if s == 'cutting' else
                            '主流 支流 折边 電腦針車'.split() if s == 'stitching' else
                            '成型主區 成型UV'.split() if s == 'assembly' else
                            '打粗 水洗 照射 貼底'.split())
                if z not in zone_only[s]] for s in want}
    extra = {s: [z for z in zone_only[s] if z not in (
        '裁斷機 裁斷手工 ATOM EMMA Laser YINGHUI 移印 轉印'.split() if s == 'cutting' else
        '主流 支流 折边 電腦針車'.split() if s == 'stitching' else
        '成型主區 成型UV'.split() if s == 'assembly' else
        '打粗 水洗 照射 貼底'.split())] for s in want}
    ok18 = (total_zones == 18 and not any(miss.values()) and not any(extra.values()))
    REC.add(ACT, '18分區', '過' if ok18 else '不過',
            '畫面總分區數 %d（規格 1-2 期望 **18**，水蜘蛛不計）；缺 %s；多 %s'
            % (total_zones, {k: v for k, v in miss.items() if v} or '無',
               {k: v for k, v in extra.items() if v} or '無'),
            '' if ok18 else '系統錯',
            '★C-044（2026-08-15）：同材共裁 = ATOM+Laser+EMMA+YINGHUI 合起來的**一個單位**，'
            '**【編制表】才有**；IE 表是鞋製造的流程，那四者在 IE 表裡各自是獨立分區。'
            'Jim 2026-08-06（F-131，database.py L2206-2220 逐字）已裁定，2026-08-15 **第 11 次**重申。'
            '★先前把這件事寫成「兩份 Jim 裁定對撞 → 8-4③ → J-5」是**誤判**：'
            'F-131 是對的，規格書 1-2/2-5 把 Jim 的答案弄丟了（11_失敗紀錄 第 19 次）。'
            '★水蜘蛛不計入分區數：F-125之二「它是【列】不是【分區】」；'
            '它在四頁籤都要出現（規格 2-6）是另一條，由本幕的「水蜘蛛列」單獨驗（C-051）')

    # ── 逐道填 ────────────────────────────────────────────────────────────
    cur_seg = None
    for seg, zone, name, src, exp in PLAY:
        if seg != cur_seg:
            open_seg(pg, mid, seg)
            cur_seg = seg
        cls_list = cols_on_screen(pg, zone)
        if cls_list is None:
            if zone == '水蜘蛛':
                blame, why = '系統錯', (
                    '規格 2-6「欄序 999/1000，★四頁籤皆有」vs 實得：從零建的 Model **建不出這一列**。'
                    '根因逐字實讀 database.py L2643-2646 `ie_zones_with_source()`：'
                    '`… AND zone<>\'_summary\' AND zone<>?`（? ＝ WATER_SPIDER）—— F-125之二 '
                    '刻意把它排除在**分區清單**外，靠「真庫已有的列照樣顯示」補回；'
                    '★但那條補漏只救**已存在的列**，新 Model 一列都沒有 → 永遠建不出來')
            else:
                blame, why = '系統錯', '規格 1-2 列了這一區，畫面上沒有'
            REC.add(ACT, '%s·%s' % (zone, name), '不過',
                    '這個分區在畫面上不存在（table.zt[data-zone="%s"] 找不到）' % zone,
                    blame, why)
            continue
        row = new_row(pg, zone)
        if not row.count():
            REC.add(ACT, '%s·%s' % (zone, name), '不過',
                    '該分區沒有常駐空白新增列（規格 5-4）', '系統錯', '畫面實得 class：%s' % cls_list)
            continue
        typed, missing = [], []
        for col, val in src.items():
            if type_into(pg, row, src_cls(col), val):
                typed.append(col)
            else:
                missing.append(col)
        m = save(pg)
        pg.wait_for_timeout(600)
        # 存完之後找回這一道（新列會拿到一個 seq）
        seq = pg.evaluate("""(a) => {
            const t = document.querySelector('table.zt[data-zone="' + CSS.escape(a.z) + '"]');
            if (!t) return null;
            const rs = Array.from(t.querySelectorAll('tr[data-zone][data-seq]'))
                .filter(r => !r.getAttribute('data-newrow'));
            const hit = rs.find(r => Array.from(r.querySelectorAll('input,select'))
                .some(i => i.value === a.n));
            return hit ? hit.getAttribute('data-seq') : (rs.length ? rs[rs.length-1].getAttribute('data-seq') : null);
        }""", {'z': zone, 'n': str(name)})
        vals = read_row(pg, zone, seq) if seq else None
        filled[(seg, zone, name)] = seq
        if vals is None:
            REC.add(ACT, '%s·%s' % (zone, name), '不過',
                    '存檔後讀不回這一道（訊息「%s」；缺欄 %s）' % (m, missing), '系統錯',
                    '畫面實得 class：%s' % cls_list)
            continue
        bad, got = [], {}
        for col, want_v in exp.items():
            v = num(vals.get(der_cls(col), vals.get(src_cls(col))))
            got[col] = v
            if not close(v, want_v):
                bad.append('%s 期望 %s 實得 %s' % (col, want_v, v))
        verdict = '過' if (not bad and not missing) else '不過'
        blame = ''
        if missing or bad:
            blame = '系統錯'
        REC.add(ACT, '%s·%s' % (zone, name), verdict,
                '缺欄 %s；衍生欄實得 %s' % (missing or '無', got), blame,
                '真畫面打字→存檔→讀回；該區可填 class：%s' % cls_list)

    return zones_seen, filled


def run_posts(pg, mid, REC, ACT='二'):
    """post 七組（規格 2-2 post 欄群；紅向①「七組少一組必紅」）。"""
    open_seg(pg, mid, 'cutting')

    def read_keys():
        return pg.evaluate("""() => {
            const t = document.querySelector('table.zt[data-zone="裁斷機"]');
            if (!t) return null;
            return Array.from(t.querySelectorAll('th[data-ph1]')).map(e => ({
                key: e.getAttribute('data-ph1'), name: e.innerText.trim()}));
        }""")

    keys = read_keys()
    # ★★C-052（2026-08-15）：**真的去點那顆「＋工序組」鈕**，把缺的組補齊。
    #   D-4 第 3 題裁定：`post_fields_of()` 只是「新建時先給幾組」，不是上限;
    #   manager 想加第 7、第 8 組只是多一列 `model_post_op`。
    #   ★先前這一項恆紅,是因為**腳本從來沒有去建第七組** —— 系統給了入口,
    #     劇本卻只會填既有的六組。那是【腳本沒教會】,不是【系統不給】。
    #   ★真檔實得 5/6/7 組而且組別不同(型體-C 有「强式片皮」「擦膠」)
    #     ⇒ 組名不得寫死,由 POSTS 這份劇本決定要哪幾組。
    added = []
    if keys is not None:
        have = {k['name'] for k in keys}
        for nm, _std, _th in POSTS:
            if nm in have:
                continue
            # 真點鈕 → AtlasDialog.prompt 打字 → 確認（全程真畫面,不打 API）
            btn = pg.locator('table.zt[data-zone="裁斷機"] button[data-addpost]')
            if not btn.count():
                break
            btn.first.click()
            try:
                pg.wait_for_selector('#atlas-dlg', state='visible', timeout=3000)
                pg.keyboard.type(nm, delay=12)
                pg.keyboard.press('Enter')
                pg.wait_for_timeout(1500)
                added.append(nm)
            except Exception:
                break
        if added:
            open_seg(pg, mid, 'cutting')
            keys = read_keys()
    n = len(keys or [])
    REC.add(ACT, 'post組數', '過' if n >= 7 else '不過',
            '裁斷機 post 欄群實得 %d 組：%s;★本輪用畫面上的「＋工序組」鈕真的加了 %d 組 %s'
            % (n, [k['name'] for k in (keys or [])], len(added), added),
            '系統錯' if n < 7 else '',
            '★C-052(2026-08-15)補的是 **HTTP 端點 + 畫面入口**,不是 post 動態化本身 ——'
            '資料層一直是齊的(database.py `model_post_ops()` / `INSERT INTO model_post_op` /'
            '取數端),而 `model_post_op` 在 app.py 先前是 **0 命中**:'
            '★沒有任何 HTTP 路徑走得到那條裁定,∴ 畫面永遠只有 legacy 六組。'
            '★07_GAP 六節【不動】那一列(post 動態化已完整實作)**是對的**,不得重造 —— '
            '本輪一個字都沒動 `zone_rollup` 的 post 迴圈,它本來就是「跑幾次由清單長度決定」。'
            '★真檔實得 5/6/7 組而且組別也不同(型體-C 有「强式片皮」「擦膠」)⇒ 組名不得寫死。')
    if not keys:
        return
    # 能填幾組就填幾組，逐格比對理論人數 ＝ 標時 ÷ 30
    row_seq = pg.evaluate("""() => {
        const t = document.querySelector('table.zt[data-zone="裁斷機"]');
        const rs = Array.from(t.querySelectorAll('tr[data-zone][data-seq]'))
            .filter(r => !r.getAttribute('data-newrow'));
        return rs.length ? rs[0].getAttribute('data-seq') : null;
    }""")
    got = []
    for i, k in enumerate(keys):
        if i >= len(POSTS):
            break
        # ★真點徽章展開（規格 5-3「點徽章展開三欄」），不用 evaluate 代按
        b = pg.locator('table.zt[data-zone="裁斷機"] .pbadge[data-bk="%s"]' % k['key'])
        if b.count():
            b.first.click()
            pg.wait_for_timeout(200)
        r = pg.locator('table.zt[data-zone="裁斷機"] tr[data-seq="%s"]' % row_seq)
        ok = type_into(pg, r, 'ps-' + k['key'], POSTS[i][1])
        got.append((k['name'], POSTS[i][1], ok))
    save(pg)
    pg.wait_for_timeout(600)
    vals = read_row(pg, '裁斷機', row_seq)
    # ★把兩件事分開記：①每一組的**公式**對不對 ②組數/組別對不對。
    #   混在一起記會把「公式是對的」這個事實也蓋成紅，下一棒會去修沒壞的東西。
    chk, formula_ok = [], True
    for i, k in enumerate(keys):
        if i >= len(POSTS):
            break
        std = POSTS[i][1]
        th = num((vals or {}).get('po-' + k['key']))
        want = std / 30.0                      # 規格 2-2：post標時 ÷ (3600÷EOLR)，EOLR120→30
        if not close(th, want):
            formula_ok = False
        chk.append('%s 標時%s → 理論 期望%.4f 實得%s' % (k['name'], std, want, th))
    REC.add(ACT, 'post公式', '過' if formula_ok else '不過',
            '；'.join(chk), '' if formula_ok else '系統錯',
            '★這一項只驗公式（postN_理論人數 ＝ post標時 ÷ 30），與「組數少一組」分開記；'
            '組數見上一列 post組數')


def golden_selfcheck(REC, ACT='二'):
    """★對帳前先驗【期望值自己自洽嗎】——8-8「拿實作驗實作永遠會過」的另一面：
    期望值若自相矛盾，系統怎麼算都會紅，而紅的其實是期望值。"""
    # ★★2026-08-15 重寫:D1~**D9**（★C-044:同材共裁 D10 已移出，不是 IE 表的分區）
    zones = 112.3            # D1~D9 加總(2026-10-12 依 1045 條 4:輸入取資料頁籤範例值;= tools/verify_spec92.py 路 1)
    post_sum = sum(p[1] for p in POSTS)                              # 七組標時 ＝ 400
    # ★理論人數用**全精度**逐組算，不抄 POSTS 裡那三位小數的值（C-060／R8：
    #   「先取整再加總會掉數字，而且掉得很小、沒有人會發現」）。
    post_theory = sum(p[1] / 30.0 for p in POSTS)                    # ＝ 13.333333
    cut_sec = zones + post_sum                                       # ＝ 512.3
    cut_mp = zones / 30 + post_theory                                # ＝ 17.076667(水蜘蛛不進理論合計,資料頁籤 C6)
    want_sec, want_mp = SEG_EXPECT['cutting']
    ok_sec = close(cut_sec, want_sec, 0.001)
    ok_mp = close(cut_mp, want_mp, 1e-6)
    REC.add(ACT, '★黃金數據自洽', '過' if (ok_sec and ok_mp) else '不過',
            '裁斷頁籤 標時：D1~D9 加總 %.2f ＋ post 七組 %.0f ＝ **%.2f**（02_GOLDEN 1-1 寫 %s）；'
            '理論人數 側算 %.6f vs 表列 %s（相符＝%s）'
            % (zones, post_sum, cut_sec, want_sec, cut_mp, want_mp, ok_mp),
            '' if (ok_sec and ok_mp) else '規格書錯',
            '★本項驗的是【期望值自己自洽嗎】（8-8：拿實作驗實作永遠會過的另一面）。'
            '★三筆更正的來龍去脈，一次講清楚，免得下一棒又翻出舊值：'
            '①C-041（08-14）post 是 **400** 不是 380（原 563.2 漏掉第七組「涂边 20」）→ 583.2；'
            '②C-044（08-15）同材共裁 D10 **不是 IE 表的分區**，整列移出（−12.1／−0.403）→ **571.1**；'
            '③C-060（08-15）彙總值改用**全精度**（原 21.44 是把逐道的三位小數加起來，違反 R8）'
            '→ 理論 **21.036667**。三筆是不同的更正，不互相取代：583.2 ＝ 571.1 ＋ 12.1')
    return cut_sec, cut_mp


def run_totals(pg, mid, REC, ACT='二'):
    golden_selfcheck(REC, ACT)
    tot = {}
    for seg in ('cutting', 'stitching', 'assembly', 'stf'):
        open_seg(pg, mid, seg)
        sec = num(pg.locator('#seg-ie-sec').inner_text())
        mp = num(pg.locator('#seg-mp').inner_text())
        ac = num(pg.locator('#seg-actual').inner_text())
        tot[seg] = (sec, mp, ac)
        w_sec, w_mp = SEG_EXPECT[seg]
        ok = close(sec, w_sec, 0.02) and close(mp, w_mp, 0.02)
        # ★對帳：把「建不出來的那幾格」逐項扣掉，看剩下的算術對不對。
        #   只寫「實得 ≠ 期望」等於沒查；差額要能被**指名的結構缺口**完全解釋，否則才是算錯。
        d_sec, d_mp = UNREACHABLE[seg]
        rec_sec = (w_sec - d_sec[0], d_sec[1])
        rec_mp = (w_mp - d_mp[0], d_mp[1])
        ok2 = close(sec, rec_sec[0], 0.02) and close(mp, rec_mp[0], 0.02)
        REC.add(ACT, '頁籤合計·' + seg, '過' if ok else '不過',
                '標時 實得 %s（黃金 %s）／理論人數 實得 %s（黃金 %s）／實際 %s'
                % (sec, w_sec, mp, w_mp, ac), '系統錯' if not ok else '',
                '規格 9-2 頁籤合計，#seg-ie-sec / #seg-mp 逐字讀。★對帳：扣掉建不出來的'
                '【%s】後應為標時 %.4f、理論 %.4f → 逐格相符＝%s（★差額被結構缺口完全解釋，'
                '算術引擎本身沒錯）' % (rec_sec[1] + '＋' + rec_mp[1] if rec_sec[1] != rec_mp[1]
                                       else rec_sec[1], rec_sec[0], rec_mp[0], ok2))
    csa = sum(tot[s][1] or 0 for s in ('cutting', 'stitching', 'assembly'))
    c2b = csa + (tot['stf'][1] or 0)
    sec_all = sum(tot[s][0] or 0 for s in tot)
    pph = (120.0 / c2b) if c2b else None
    # ★★2026-08-15：黃金值改讀 SEG_EXPECT（C-044 移出同材共裁、C-060 全精度），
    #   ★不再逐字寫死 30.396／39.201／821.86／3.0611 —— 那四個數字在本檔寫死一次、
    #   在 02_GOLDEN 寫一次，就是 D-42 的「第二份表述必然先過期」，而它真的過期了兩次。
    G_CSA = sum(SEG_EXPECT[s][1] for s in ('cutting', 'stitching', 'assembly'))
    G_C2B = G_CSA + SEG_EXPECT['stf'][1]
    G_SEC = sum(SEG_EXPECT[s][0] for s in SEG_EXPECT)
    G_PPH = 120.0 / G_C2B
    ok = close(csa, G_CSA, 1e-4) and close(c2b, G_C2B, 1e-4)
    reach_mp = sum(SEG_EXPECT[s][1] - UNREACHABLE[s][1][0]
                   for s in ('cutting', 'stitching', 'assembly', 'stf'))
    REC.add(ACT, 'C2B', '過' if ok else '不過',
            'CSA MP %s（黃金 %.6f）／STF MP %s（黃金 %.6f）／C2B MP %s（黃金 %.6f）；'
            '總標時 %s（黃金 %.2f）／PPH %s（黃金 %.6f）'
            % (round(csa, 6), G_CSA, tot['stf'][1], SEG_EXPECT['stf'][1],
               round(c2b, 6), G_C2B, round(sec_all, 3), G_SEC,
               round(pph, 6) if pph else None, G_PPH),
            '系統錯' if not ok else '',
            '規格 3-3：CSA MP ＝ 裁斷+針車+成型；C2B MP ＝ CSA+STF；C2B PPH ＝ EOLR÷C2B MP。'
            '★黃金值一律由 SEG_EXPECT 推得，不在本檔寫死（C-044／C-060 已改過兩次，'
            '每寫死一份就會再過期一次 —— D-42）。'
            '★對帳：扣掉本輪建不出來的全部項目後 C2B MP 應為 %.6f，實得 %.6f → 相符＝%s'
            % (reach_mp, round(c2b, 6), close(c2b, reach_mp, 1e-4)))
    return tot


def run_redproof(pg, mid, REC, ACT='二'):
    """紅向：③STF 除數 ④ATOM 標時套寬放 ⑤連刀 2 算成 1 —— 三條都是「判準會不會翻紅」。"""
    # ③ STF 除數：實得除數 ＝ 標時 ÷ 理論人數
    open_seg(pg, mid, 'stf')
    v = read_row(pg, '打粗', pg.evaluate("""() => {
        const t=document.querySelector('table.zt[data-zone="打粗"]');
        const rs=Array.from(t.querySelectorAll('tr[data-zone][data-seq]'))
            .filter(r=>!r.getAttribute('data-newrow'));
        return rs.length? rs[0].getAttribute('data-seq'):null; }"""))
    st, th = num((v or {}).get('st-out')), num((v or {}).get('th-out'))
    div = (st / th) if (st and th) else None
    REC.add(ACT, '紅向③STF除數', '過' if close(div, 18.947, 0.01) else '不過',
            '打粗 標時 %s ÷ 理論人數 %s ＝ 實得除數 %s（規格 1-3：STF EOLR 190 → 18.947）'
            % (st, th, round(div, 3) if div else None),
            '系統錯' if not close(div, 18.947, 0.01) else '',
            '★規格 1-3「系統若用單一 EOLR 算 STF，整段人力會錯 58%」；'
            '`mp_divisor()` ＝ 3600÷eolr，不分段（database.py:2617）')
    # ④ ATOM 標時是不是被套寬放：實得標時 vs 手填值
    open_seg(pg, mid, 'cutting')
    a = read_row(pg, 'ATOM', pg.evaluate("""() => {
        const t=document.querySelector('table.zt[data-zone="ATOM"]');
        const rs=Array.from(t.querySelectorAll('tr[data-zone][data-seq]'))
            .filter(r=>!r.getAttribute('data-newrow'));
        return rs.length? rs[0].getAttribute('data-seq'):null; }"""))
    ast = num((a or {}).get('st-out')) or num((a or {}).get('s-standard_time'))
    REC.add(ACT, '紅向④ATOM標時', '過' if close(ast, 7.5) else '不過',
            'ATOM 標時實得 %s（手填 7.5；若被套 1.1 寬放會變 8.25、套 1.12 變 8.4）' % ast,
            '系統錯' if not close(ast, 7.5) else '',
            '規格 2-3 #8「★Jim 更新：手填，不套寬放」')
    # ⑤ 連刀：把 D2 的連刀改成 1 → 標時必須從 9.6 變 19.2（證明連刀真的進公式）
    seq2 = pg.evaluate("""() => {
        const t=document.querySelector('table.zt[data-zone="裁斷機"]');
        const rs=Array.from(t.querySelectorAll('tr[data-zone][data-seq]'))
            .filter(r=>!r.getAttribute('data-newrow'));
        const hit=rs.find(r=>Array.from(r.querySelectorAll('input,select')).some(i=>i.value==='D2'));
        return hit? hit.getAttribute('data-seq'):null; }""")
    before = num((read_row(pg, '裁斷機', seq2) or {}).get('st-out'))
    r = pg.locator('table.zt[data-zone="裁斷機"] tr[data-seq="%s"]' % seq2)
    type_into(pg, r, 'il', 1)
    after = num((read_row(pg, '裁斷機', seq2) or {}).get('st-out'))
    type_into(pg, r, 'il', 2)
    back = num((read_row(pg, '裁斷機', seq2) or {}).get('st-out'))
    save(pg)
    ok = close(before, 9.6) and close(after, 19.2) and close(back, 9.6)
    REC.add(ACT, '紅向⑤連刀', '過' if ok else '不過',
            '連刀 2 標時 %s → 改成 1 標時 %s → 改回 2 標時 %s' % (before, after, back),
            '' if ok else '系統錯',
            '★連刀若沒進公式，兩次會一模一樣（斷言從未紅過＝可能沒在測東西）')
    # 連刀是不是規格 2-2 說的「下拉固定 1/2/4/6/8/16」
    tag = pg.evaluate("""() => {
        const t=document.querySelector('table.zt[data-zone="裁斷機"]');
        const i=t.querySelector('input.il, select.il');
        return i? {tag:i.tagName, list:i.getAttribute('list')||'', type:i.type||''}:null; }""")
    # ★★C-054（2026-08-15）：判準改成「**固定六選一擋不擋得住**」，不是「tag 是不是 SELECT」。
    #   ★理由:規格 2-2 #8 要的是「固定 1/2/4/6/8/16」——
    #     `<select>` 只擋得住畫面，繞過畫面直打 API 一樣寫得進去；
    #     真正的判準是【打一個不在清單裡的值,系統擋不擋】。
    #   ∴ 兩件事各驗各的:①畫面有下拉可選(datalist / select 皆可)②資料層擋得住非法值。
    il_bad, _js = E.api_as('editor', 'PUT', '/api/model/%s/ie_row' % mid,
                           {'eolr': 120, 'segment': 'cutting', 'zone': '裁斷機',
                            'seq': seq2, 'interlock_cut': 3})
    has_dropdown = bool(tag and (tag['tag'] == 'SELECT' or tag['list']))
    blocked = il_bad not in (200, 201)
    ok_il = has_dropdown and blocked
    REC.add(ACT, '連刀下拉', '過' if ok_il else '不過',
            '連刀欄實得 %s（有下拉＝%s）；★直打 API 塞連刀=3（不在 1/2/4/6/8/16 裡）→ HTTP %s（期望非 200）'
            % (tag, has_dropdown, il_bad),
            '' if ok_il else '系統錯',
            '規格 2-2 #8「下拉，固定 1/2/4/6/8/16」。★C-054 的處置:白名單擋在**資料層**'
            '（`INTERLOCK_CUT_CHOICES`）＋ `<datalist id="ilist">` 給下拉 UI。'
            '★★C-741(2026-08-21)★已經換成真的 `<select>` 了 —— ★上面那一句原文不刪,'
            '它記的是【當時為什麼不換】:本頁有一批選擇器逐字寫著 `input`,漏一處就是'
            '「畫面填得進去、存檔沒收到」(F-035／M032 記過兩次)。★那個前置由 C-739(逐處點出來,'
            '實得 21+2 處、會斷的 11 處)與 C-740(收斂成 `CELL_TAG`/`isCell`)做完,★本段才換 tag。'
            '★★資料層白名單★原封不動 —— ★顯示層變嚴,★資料層不因此放寬(下面這一趟直打 API 就是在量這件)。'
            '★連刀是標時公式的**除數**，打成 3 不會報錯，只會讓那一道的標時安靜地少三分之一。')
    # 水蜘蛛：規格 2-6 說四頁籤皆有此列，且標時加總跳過、人數加總含入
    ws = pg.evaluate("""() => !!document.querySelector('table.zt[data-zone="水蜘蛛"]')""")
    REC.add(ACT, '水蜘蛛列', '過' if ws else '不過',
            '裁斷頁籤有沒有水蜘蛛可填的區塊：%s' % ws, '系統錯' if not ws else '',
            '規格 2-6「欄序 999/1000，四頁籤皆有」。★C-051（2026-08-15）修法:'
            '`get_model_ie_sheet()` 的 zones_order 末端一律 append 水蜘蛛（★不動 '
            '`ie_zones_with_source()` —— 那是【分區清單】，加進去分區數會變 19/5/3/5，'
            '第二幕分區數斷言當場翻紅，正是 F-125之二 要防的）。'
            '★先前建不出來的根因:那條「清單沒有也要出現」的補漏是 `for z in by_zone`，'
            '**只救已經有列的**；從零建的 Model by_zone 是空的 ⇒ 永遠建不出來。')


def main():
    import json
    st = json.load(open(os.path.join(E.DC, 'SIM7_state.json'), encoding='utf-8'))
    print('接上第一幕：model_id=%s' % st['model_id'])
    return st


if __name__ == '__main__':
    main()
