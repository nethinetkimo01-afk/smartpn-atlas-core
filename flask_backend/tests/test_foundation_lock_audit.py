# -*- coding: utf-8 -*-
# ======================================================================
# 【已作廢 2026-10-10,依 BT-28~BT-32(post 清單掛 Model 層、動態、不得寫死)+ C-1382(post 切換,只讀 model_post_op)+ 中樞裁示 20261010_1450 條 6,原測舊寫死六組行為】
#   範圍:僅斷言 F-002、F-021、F-024(欄位來源表把 post 欄當固定欄)、F-033。
# 【已作廢 2026-10-10,依 C-505 + BT-18】F-104(『每個分區都有生産目標欄』;含同一斷言內的 F-105 水蜘蛛子句):
#   生産目標欄已由 C-505(Jim 2026-08-18)整欄移除,且明文『舊 F 條目 F-104 / F-105 不得覆蓋 Jim 的 Excel』;中樞 20261010_1620 條 4 簽核。檔不刪。★F-006 另於 2026-10-12 作廢(見下一行)。
# 【已作廢 2026-10-12,依 C-310】F-006(『兩處手填』,cross 引用 test_c007c_role_journeys.py 的 E-8,依賴 c007c_role_result.json):
#   依賴關係:F-006 ← c007c 的產物;c007c 已於同日作廢(C-310 後 ATOM 標時不再手填,產不出該檔),前提不存在 ⇒ 連帶作廢(中樞裁示 20261012 條 3)。不得手造該檔。
#   本檔不刪(保留為歷史證據);斷言內容與判準一字未改,不得改成通過。清單見 flask_backend/tests/VOIDED_20261010.md
# ======================================================================
r"""地基對照 —— 00_FOUNDATION_LOCK.md F-001~F-035 逐條 vs 現版。

★用法（HUB_PROTOCOL「交付前必跑地基對照」）：
    python flask_backend/tests/test_foundation_lock_audit.py

★方法學：
  - MECH ＝ 真跑取數（import database 真呼叫、真算），不讀字串。
  - CODE ＝ 結構性事實（某函式/某綁定存不存在），查碼是正當證據。
  - CROSS＝ 由 test_c007c_role_journeys.py 真點覆蓋，本檔引用其斷言名，不重跑。
  - SPEC ＝ 純規格聲明，現版無對應可機械驗證的面；據實標明「不可機械驗證」
           而不假裝測得出來（R6：測不出來就不要假裝測得出來）。

★判定：MECH/CODE 任一條不符 ＝ 紅，列入結尾「少的條目」。
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, FB)

import database as db  # noqa: E402

ROWS = []          # (條目, 類別, 綠/紅, 實得)
MISSING = []       # 少的條目

# ★CROSS 條目的綠紅一律讀 test_c007c_role_journeys.py 落下的結果檔，不手抄。
#   手抄的第二份表述必然先腐爛（D-42／R25）；讀不到就標「未跑」，不猜。
import json      # noqa: E402
import tempfile  # noqa: E402

_RES_PATH = os.path.join(tempfile.gettempdir(), 'c007c_role_result.json')
try:
    with open(_RES_PATH, encoding='utf-8') as _fp:
        ROLE = json.load(_fp)
except Exception:
    ROLE = None


def cross(fid, prefixes, desc):
    """依角色動線測試的實得斷言判綠紅（prefixes ＝ 該條目由哪些斷言覆蓋）。"""
    if ROLE is None:
        rec(fid, 'CROSS', False,
            '未跑角色動線測試（先跑 test_c007c_role_journeys.py）→ %s' % desc)
        return
    hit = {n: ok for n, ok in ROLE['assertions'].items()
           if any(n.startswith(p) for p in prefixes)}
    if not hit:
        rec(fid, 'CROSS', False, '結果檔中找不到斷言 %s → %s' % (prefixes, desc))
        return
    red = [n for n, ok in hit.items() if not ok]
    rec(fid, 'CROSS', not red,
        '%s；覆蓋 %d 項斷言%s' % (desc, len(hit),
                                ('，紅：' + '／'.join(red)) if red else '全綠'))


def rec(fid, kind, ok, got):
    ROWS.append((fid, kind, ok, got))
    if kind in ('MECH', 'CODE') and not ok:
        MISSING.append((fid, got))
    tag = {'MECH': '真跑', 'CODE': '查碼', 'CROSS': '真點', 'SPEC': '規格'}[kind]
    mark = '[綠]' if ok else ('[紅]' if kind in ('MECH', 'CODE', 'CROSS') else '[--]')
    print('  %s %-7s %-6s %s' % (mark, fid, tag, got))


def head(t):
    print('\n── %s ──' % t)


def main():
    print('=' * 92)
    print('地基對照：00_FOUNDATION_LOCK.md（433460b 版）F-001~F-035 vs 現版')
    print('=' * 92)

    # ─────────────── A. IE 表結構 ───────────────
    head('A. IE 表結構')

    segs = sorted({s for s in ('cutting', 'stitching', 'assembly', 'stf')})
    rec('F-001', 'SPEC', True,
        '起點真檔 13 張分頁 vs 現版 4 個 segment（%s）；分頁↔segment 對照層未定義，'
        '無可機械比對的面' % '／'.join(segs))

    # F-002 裁斷＝橫向多工序欄群
    a_posts = db.post_fields_of('A')
    rec('F-002', 'MECH', len(a_posts) >= 5,
        '裁斷機(type A) 橫向後製工序組數 = %d（%s）'
        % (len(a_posts), '／'.join(db.POST_LABEL[k] for k in a_posts)))

    # F-003 各段每道的欄位
    st = db.get_zone_cols('stitching', '主流')
    # ★F-073（Jim 2026-08-04，依 F-062）：'production_target' 已從 IE 表**全部段全部分區**移除
    #   （月度資料不進地基）→ 從必備欄集合拿掉。這是依裁定更新期望值，不是放寬：
    #   下面 F-024 另加一條「該欄出現次數必須 ＝ 0」的正向斷言把牙齒補回來。
    need3 = {'process_name', 'normal_time', 'allowance_pct', 'standard_time',
             'theory_operators', 'actual_operators'}
    miss3 = need3 - set(st)
    rec('F-003', 'MECH', not miss3,
        '針車段欄位 %d 欄%s' % (len(st), ('，缺 %s' % sorted(miss3)) if miss3 else '，七項齊'))

    cross('F-004', ['F-026-5', 'E-5', 'E-6'], '源頭/衍生/人工可調三分類')

    # F-005 四支函式沿用（移植到後端）
    fns = ['get_zone_cols', 'post_fields_of', 'CUTTING_ZONE_TYPE', 'row_std']
    have = [f for f in fns if hasattr(db, f)]
    rec('F-005', 'CODE', len(have) == 4,
        '四支函式在後端 database.py：%s（地基版在 ie_cell_detail.html 前端；'
        '為 header_id→model_id 的移植，非重寫）' % '／'.join(have))

    # ─────────────── B. 手填紀律與權限 ───────────────
    head('B. 手填紀律與權限')
    cross('F-006', ['E-8'], '兩處手填（統計表鎖死面本輪未測，見未驗項）')
    cross('F-015', ['X-1'], '介面鐵律：同一動作入口數 ≤ 1')
    cross('F-016', ['R-2', 'R-3', 'R-4', 'R-5'], '角色可擴充：唯讀 0 個可改入口')

    # ─────────────── C. 資料模型 ───────────────
    head('C. 資料模型')
    cross('F-007', ['E-4'], 'MP 掛 Model：雙擊 model 進 /ie-edit?model_id=')
    rec('F-008', 'SPEC', True, '合併鍵(ART→Model)+外包+EOLR；本輪未觸合併路徑，無實得')
    rec('F-013', 'SPEC', True, '外包來源＝排程表「外包(永好)」分頁；本輪未觸排程匯入')
    rec('F-017', 'SPEC', True, '製令活來源；本輪未觸製令')
    rec('F-018', 'SPEC', True, '版本制；本輪未觸 DS-04 匯入')
    cross('F-019', ['E-10'], 'ART 不可獨立：新增 ART 必帶 header_id')

    # ─────────────── D. 計算基準 ───────────────
    head('D. 計算基準')
    rec('F-009', 'SPEC', True, 'EOLR＝每小時產出；現版 /ie-edit?eolr=60 走 60，非寫死 120')
    rec('F-010', 'SPEC', True, '三個小時產出各司其職；本輪未觸完成時數/排程小時排量')
    rec('F-011', 'SPEC', True, '滿載率＝機台數版；本輪未觸滿載率')
    rec('F-012', 'MECH', set(db.CUTTING_ZONE_TYPE) >= {'裁斷機', '裁斷手工', 'ATOM', 'EMMA',
                                                       'Laser', 'YINGHUI', '移印', '轉印'},
        '裁斷段分區枚舉 = %s' % '／'.join(db.CUTTING_ZONE_TYPE))
    rec('F-014', 'SPEC', True, '精度：完整精度累加、顯示層取整；本輪未觸完成時數')
    rec('F-020', 'SPEC', True, 'STF 凍結；現版 STF 欄位組沿用 assembly（地基版原註），零觸碰')

    # ─────────────── E. 2026-08-01 append ───────────────
    head('E. 2026-08-01 append（F-021~F-035）')

    # F-021 post 欄群權威枚舉：6 組 12 欄；A=6 B=5 D=2 其餘 0
    lbl = [db.POST_LABEL[k] for k in db.POST_ALL]
    want21 = ['印线/画线', '削皮', '贴补强', '涂边/烘毛边', '热压', '磨皮']
    ok21 = lbl == want21 and len(db.post_fields_of('A')) == 6 \
        and len(db.post_fields_of('D')) == 2 and len(db.post_fields_of('C')) == 0
    rec('F-021', 'MECH', ok21,
        '6 組=%s；A=%d B=%d D=%d C/E/M=%d 組（共 %d 欄）'
        % ('／'.join(lbl), len(db.post_fields_of('A')), len(db.post_fields_of('B')),
           len(db.post_fields_of('D')), len(db.post_fields_of('C')), len(db.POST_ALL) * 2))

    # F-022 三套算法（真算，不讀碼）
    cut = db.row_std({'cut_per_hour': 1, 'layers_per_cut': 1, 'qty_per_pair': 11,
                      'interlock_cut': 1}, 'cutting', '裁斷機')
    cut2 = db.row_std({'cut_per_hour': 1, 'layers_per_cut': 1, 'qty_per_pair': 11,
                       'interlock_cut': 2}, 'cutting', '裁斷機')
    sew = db.row_std({'normal_time': 12.5, 'allowance_pct': 10}, 'stitching', '針車A')
    atom = db.row_std({'standard_time': 7.5}, 'cutting', 'ATOM')
    ok22 = (cut == 39600 and cut2 == 19800 and abs(sew - 13.75) < 1e-9 and atom == 7.5)
    rec('F-022', 'MECH', ok22,
        '裁斷機連刀1=%s 連刀2=%s／針車12.5+10%%=%s／ATOM手填=%s'
        % (cut, cut2, sew, atom))

    # F-023 裁斷專屬源頭欄
    c8 = db.get_zone_cols('cutting', '裁斷機')
    need23 = {'qty_per_pair', 'layers_per_cut', 'cut_per_hour', 'interlock_cut'}
    miss23 = need23 - set(c8)
    rec('F-023', 'MECH', not miss23,
        '裁斷機四源頭欄%s' % ('齊（含連刀 interlock_cut）' if not miss23 else '缺 %s' % sorted(miss23)))

    # F-024 分區欄位數 —— ★權威＝ cea4a81 的 _cutHead 逐 type 分支（F-034：裁斷段全走
    #   _cutHead，getZoneCols 的 3 欄在裁斷段根本不生效）。F-024 記的「ATOM·移印 3 欄」
    #   取自 getZoneCols，與原碼兩者皆不符 → 以原碼為權威。
    # ★F-073（Jim 2026-08-04 裁定，依 F-062「IE 表是地基永不變」）：
    #   IE 表**全部段、全部分區移除「生産目標」欄** —— 它是排程表每月給的**月度資料**，
    #   放進 IE 表 ＝ 地基污染。它只出現在編制表側（排程表確認視窗與編制表主表）。
    #   沿革：F-049 判「裁斷段沒有這一欄」→ F-051 改判為排程表取值 → F-072 令補回四分區
    #        → **F-073 整個移出全部段**。F-072 整條失效；F-049 的方向回復並擴大到全段。
    #   ∴ 本對照的地基期望值回到 F-072 之前：**A9／C7／D7／M4／E4**，針車 8→**7**。
    #   ★這是**依裁定更新期望值，不是把斷言放寬**：欄少了照樣判紅（逐欄 list 相等比對），
    #     而且下面另加 F-073 一條「全段全分區出現次數 ＝ 0」的正向斷言 —— 加回去必紅。
    CUTHEAD = {           # type: (分區樣本, 地基版欄位清單)
        'A': ('裁斷機', ['mat_cat', 'part_name', 'interlock_cut', 'layers_per_cut',
                        'qty_per_pair', 'cut_per_hour', 'standard_time',
                        'production_target', 'theory_operators', 'actual_operators']),
        'C': ('ATOM', ['mat_cat', 'part_name', 'layers_per_cut', 'qty_per_pair',
                       'standard_time',
                       'production_target', 'theory_operators', 'actual_operators']),
        'D': ('YINGHUI', ['mat_cat', 'part_name', 'layers_per_cut', 'qty_per_pair',
                          'standard_time',
                          'production_target', 'theory_operators', 'actual_operators']),
        'M': ('裁斷手工', ['process_name', 'standard_time',
                          'production_target', 'theory_operators', 'actual_operators']),
        'E': ('移印', ['mat_cat', 'part_name', 'standard_time',
                      'production_target', 'theory_operators']),
    }
    # ★★★2026-08-10 修「假紅」（Jim 裁 ■四：稽核腳本跟著 F-170 改）。
    #
    # 這一條**從 Q1 開始就一直是紅的**，而它紅的原因不是系統壞了，是**判準過期**：
    #   它拿 `get_zone_cols()`（＝畫面實際欄清單）去對 cea4a81 的 `_cutHead` 欄組。
    #   而 Q1（A 批補欄）／Q4（B 批 M036）／PR-DER1（三個公式欄）之後，
    #   `get_zone_cols()` ＝ `_cutHead 欄組` ＋ 標準格式要求補的欄 —— **本來就不會相等**。
    #   F-170 已裁「以 F-147 為準」：標準格式是唯一基準，補欄是照裁定做的，不是缺陷。
    #
    # ★**假紅同樣有害**（CLAUDE.md 坑 #3）：一條永遠紅、而且做到完美也不會變綠的斷言，
    #   過幾天就會被當成背景噪音，最後被關掉 —— 連同它本來守得住的東西一起沒了。
    #
    # ★**這不是把斷言放寬**，是把它對到正確的那一層（牙齒反而多一顆）：
    #   F-024 記的「五 type 各有各的欄組」＝ `_cutHead` 的欄組 ＝ 現在的
    #   **`_zone_cols_base()`**（補欄是 `ZONE_EXTRA_COLS`／`ZONE_DERIVED_COLS` 疊上去的）。
    #   ∴ 改成兩層各自判：
    #     ① base 這一層**逐欄逐序全等**（少一欄／改一個順序照樣紅 —— 這是原判準的本意）
    #     ② 補上去的每一欄都要**能被那兩張表解釋**（憑空多一欄照樣紅）
    #   —— 而那兩張表各自都被「與標準格式推導結果相符」的斷言守著
    #   （`test_q1_abatch_cols` ／ `test_q5b_machine_derived`），∴ 沒有任何一層是靠人記得。
    bad24 = []
    for ty, (zone, want) in sorted(CUTHEAD.items()):
        base = db._zone_cols_base('cutting', zone) or []
        if list(base) != list(want):
            lack = [c for c in want if c not in base]
            extra = [c for c in base if c not in want]
            bad24.append('%s(%s) 地基%d欄/base %d欄%s%s'
                         % (zone, ty, len(want), len(base),
                            ('，缺 %s' % '+'.join(lack)) if lack else '',
                            ('，多 %s' % '+'.join(extra)) if extra else ''))
    for seg, zone, n in (('cutting', db.WATER_SPIDER, 2), ('stitching', '主流', 8)):
        got = len(db._zone_cols_base(seg, zone) or [])
        if got != n:        # ★F-104：針車 7→8（生産目標恢復）
            bad24.append('%s 地基%d欄/base %d欄' % (zone, n, got))
    # ② 補欄必須有出處：兩張**由標準格式推導**的表，不得有第三個來源。
    for seg, zone in ([('cutting', z) for _, (z, _) in CUTHEAD.items()]
                      + [('cutting', db.WATER_SPIDER), ('stitching', '主流')]):
        base = db._zone_cols_base(seg, zone) or []
        full = db.get_zone_cols(seg, zone) or []
        allowed = set(base) | set(db.ZONE_EXTRA_COLS.get((seg, zone), ())) \
            | set(db.ZONE_DERIVED_COLS.get((seg, zone), ()))
        orphan = [c for c in full if c not in allowed]
        if orphan:
            bad24.append('%s 多出沒有出處的欄 %s（不在 base／補欄表／公式欄表）'
                         % (zone, '+'.join(orphan)))
    rec('F-024', 'MECH', not bad24,
        ('五 type 的 base 逐欄對上 _cutHead 原碼＋F-104 生産目標（A10/C8/D8/M5/E5）'
         '＋水蜘蛛2＋針車8；補欄全部有出處（ZONE_EXTRA_COLS／ZONE_DERIVED_COLS，'
         '兩表皆由標準格式推導）'
         if not bad24 else '；'.join(bad24)))

    # ── F-073 IE 表全部段、全部分區「生産目標」出現次數 ＝ 0 ────────────────────
    # ★這一條是 F-073 的**驗收原文**（Jim）：不是「某幾個分區沒有」，是**任何一段任何一分區
    #   出現次數 ＝ 0**。用機械枚舉（全裁斷分區 + 四個段 + post 欄群），不點名、不抽樣，
    #   任何人把該欄加回**任何一處** → 這條必紅。
    pt_hits = []
    for _z in db.CUTTING_ZONE_TYPE:
        if 'production_target' in (db.get_zone_cols('cutting', _z) or []):
            pt_hits.append('cutting/%s' % _z)
    if 'production_target' in (db.get_zone_cols('cutting', db.WATER_SPIDER) or []):
        pt_hits.append('cutting/%s' % db.WATER_SPIDER)
    for _seg in ('cutting', 'stitching', 'assembly', 'stf'):
        # ★D-1（2026-08-05）：原本用 '針車A'/'X'/'成型A' 這種**捏造名**當通用探針 ——
        #   那是靠 get_zone_cols 對未知分區回預設欄組的**假象**在運作。
        #   D-1 讓未知分區一律回 None，∴ 改用該段**真實存在**的分區。
        for _z in (db.ZONES_FALLBACK.get(_seg) or ([] if _seg != 'cutting' else list(db.CUTTING_ZONES_SPEC))):
            if 'production_target' in (db.get_zone_cols(_seg, _z) or []):
                pt_hits.append('%s/%s' % (_seg, _z))
    for _ty in ('A', 'B', 'C', 'D', 'E', 'M'):
        for _p in (db.post_fields_of(_ty) or []):
            if 'production_target' in str(_p):
                pt_hits.append('post/%s/%s' % (_ty, _p))
    # ★★F-104（Jim 2026-08-05）：本條**整個反轉**。F-049／F-073 均作廢 →
    #   期望從「出現次數 ＝ 0」變成「**每一個該有的分區都要有**」，讓它消失必紅。
    #   ★水蜘蛛**刻意排除**：F-105 —— 那類列無正常時間、無標準時間、**無生產目標**，
    #     只有人數。把它算進「該有」會逼出一個結構上不該存在的欄。
    pt_missing = []
    for _z in db.CUTTING_ZONE_TYPE:
        if 'production_target' not in (db.get_zone_cols('cutting', _z) or []):
            pt_missing.append('cutting/%s' % _z)
    for _seg in ('cutting', 'stitching', 'assembly', 'stf'):
        # ★D-1（2026-08-05）：原本用 '針車A'/'X'/'成型A' 這種**捏造名**當通用探針 ——
        #   那是靠 get_zone_cols 對未知分區回預設欄組的**假象**在運作。
        #   D-1 讓未知分區一律回 None，∴ 改用該段**真實存在**的分區。
        for _z in (db.ZONES_FALLBACK.get(_seg) or ([] if _seg != 'cutting' else list(db.CUTTING_ZONES_SPEC))):
            # ★F-105：水蜘蛛那類列**無正常時間、無標準時間、無生產目標**，只有人數。
            #   D-2 把它補進 ZONES_FALLBACK（退路要與真庫一致）之後，
            #   它就落進這個迴圈了 —— 但它**本來就不該有**這一欄，
            #   把它算進「該有」會逼出一個結構上不該存在的欄。∴ 明確排除。
            if _z == db.WATER_SPIDER:
                continue
            if 'production_target' not in (db.get_zone_cols(_seg, _z) or []):
                pt_missing.append('%s/%s' % (_seg, _z))
    ws_cols = db.get_zone_cols('cutting', db.WATER_SPIDER) or []
    ws_bad = 'production_target' in ws_cols      # F-105：水蜘蛛不該有
    rec('F-104', 'MECH', bool(pt_hits) and not pt_missing and not ws_bad,
        ('IE 表全部段全部分區都有「生産目標」（枚舉 %d 個裁斷分區 ＋ 4 段，命中 %d 處、零缺漏）'
         '；水蜘蛛依 F-105 不含此欄 ✓' % (len(db.CUTTING_ZONE_TYPE), len(pt_hits))
         if (pt_hits and not pt_missing and not ws_bad)
         else '★缺漏 %d 處：%s%s' % (len(pt_missing), '、'.join(pt_missing),
                                    '；★水蜘蛛不該有卻有' if ws_bad else '')))

    # F-025 dblclick 只准綁 td.mk
    lst = open(os.path.join(os.path.dirname(FB), 'ie_list.html'), encoding='utf-8').read()
    bad_tr = 'tr.mrow\').on(\'dblclick' in lst or "mrow').addEventListener('dblclick" in lst
    has_mk = 'td.mk' in lst and 'dblclick' in lst
    rec('F-025', 'CODE', has_mk and not bad_tr,
        'dblclick 綁 td.mk=%s／綁整列 tr=%s' % (has_mk, bad_tr))

    cross('F-026', ['F-026-'], '版面語言 8 項（含收合/展開真點）')
    rec('F-027', 'SPEC', True, '已被 F-028 明文更正；條目保留在地基檔中（禁刪），不對現版斷言')
    cross('F-028', ['E-10'], '編輯者可新增 ART')
    cross('F-029', ['M-3', 'E-11'], '送審是右鍵項，非存檔即待審')
    cross('F-030', ['M-2'], '列表頁版面：固定鈕只留 3 顆+搜尋框')
    cross('F-031', ['E-2'], '編輯者看得到 manager 分派給我的型體')
    cross('F-032', ['M-4'], '分派功能已存在且未重造')

    # F-033 post_*_std 手填 / post_*_ops 衍生
    ok33 = hasattr(db, 'POST_ALL') and len(db.post_fields_of('A')) == 6
    rec('F-033', 'MECH', ok33,
        'post 6 組每組 _std(手填)+_ops(衍生)；A 區組數=%d' % len(db.post_fields_of('A')))

    # F-034 _cutHead 第二條路徑必須涵蓋
    ok34 = 'interlock_cut' in db.get_zone_cols('cutting', '裁斷機')
    rec('F-034', 'MECH', ok34,
        '_cutHead 路徑（連刀/刀數-H）已併入 get_zone_cols：連刀在=%s' % ok34)

    # F-035 std_source 決定黃底/灰底
    ok35 = hasattr(db, 'get_zone_cols') and db.row_std({'standard_time': 7.5}, 'cutting', 'ATOM') == 7.5
    rec('F-035', 'MECH', ok35, 'ATOM(std_source=manual) 手填標時取得 %s，未被公式覆寫'
        % db.row_std({'standard_time': 7.5}, 'cutting', 'ATOM'))

    # ─────────────── 結算 ───────────────
    mech = [r for r in ROWS if r[1] in ('MECH', 'CODE')]
    crossrows = [r for r in ROWS if r[1] == 'CROSS']
    spec = [r for r in ROWS if r[1] == 'SPEC']
    print('\n' + '=' * 92)
    print('條目 %d 條：真跑/查碼 %d（綠 %d）／真點覆蓋 %d（綠 %d）／規格聲明不可機械驗證 %d'
          % (len(ROWS), len(mech), sum(1 for r in mech if r[2]),
             len(crossrows), sum(1 for r in crossrows if r[2]), len(spec)))
    reds = [r for r in ROWS if r[1] in ('MECH', 'CODE', 'CROSS') and not r[2]]
    if reds:
        print('\n★少的條目（%d 條）：' % len(reds))
        for fid, kind, ok, got in reds:
            print('  紅 %s  %s' % (fid, got))
    else:
        print('\n★少的條目：0')
    print('=' * 92)
    return 1 if reds else 0


if __name__ == '__main__':
    sys.exit(main())
