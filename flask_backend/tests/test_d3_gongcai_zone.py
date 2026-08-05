# -*- coding: utf-8 -*-
r"""D-3 守衛：**同材共裁**分區真的建出來了（中樞 2026-08-05）。

## 這支在守什麼

`同材共裁` 先前是 **D-1 的 GHOST 之一** —— 中樞規格表有、系統沒有
（真庫 `zone`／`process_name`／`process_name_vi` 三欄全 0 命中，
`CUTTING_ZONE_TYPE`／`ZONES_FALLBACK` 也都沒有）。
D-3 把它**真的建出來**，本檔守三件事：

  1. **它存在**且分區總數回到定版 19 個（裁斷 9 ＋ 針車 4 ＋ 成型 2 ＋ STF 4）
  2. **14 欄逐欄同名同序**（不是「數量對就好」——欄名錯了照樣判紅）
  3. **前後端不分岔**：`CUTTING_ZONE_TYPE`／欄清單／標時公式三處各有一份在前端，
     兩邊各自看都正常、合起來對不上，是本 repo 最難查的形狀（R18 實得）

## 口徑（R10）

本檔**不連真庫**：`get_zone_cols`／`row_std`／`known_zone` 都是純函式，
斷言跑在**結構**上而非資料上。真形狀資料的驗收在 T-1（一組數據建滿）。

## 紅向

`--redproof`：分別實體抽掉①`CUTTING_ZONE_TYPE['同材共裁']`②`row_std` 的同材共裁分支，
看對應斷言是否轉紅；還原後 sha256 逐位元複驗。
"""
import hashlib
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
DB_PY = os.path.join(FB, 'database.py')
CELL_HTML = os.path.join(ROOT, 'ie_cell_detail.html')
sys.path.insert(0, FB)
os.environ.setdefault('SKIP_SCHEMA_GUARD', '1')

R = []
ZONE = '同材共裁'

# ★14 欄的**權威清單**寫在這裡（不是從被測物讀出來再比對自己 —— 那是自我一致，
#   PR-110 點名過的盲區形狀）。每一欄的出處見 database.py get_zone_cols type G 註解。
WANT14 = ['seq', 'mat_cat', 'part_name', 'interlock_cut', 'layers_per_cut',
          'qty_per_pair', 'cut_per_hour', 'normal_time', 'allowance_pct',
          'standard_time', 'production_target', 'theory_operators',
          'actual_operators', 'machine']


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(65536), b''):
            h.update(b)
    return h.hexdigest()


def js_zone_type(html):
    """把前端的 CUTTING_ZONE_TYPE 物件字面量解出來（不 eval，用 JSON 轉譯）。"""
    m = re.search(r"const\s+CUTTING_ZONE_TYPE\s*=\s*(\{[^}]*\})", html)
    if not m:
        return None
    return json.loads(m.group(1).replace("'", '"'))


def side_std(lay, qty, cph, il, ap):
    """側算（獨立實作，不呼叫被測物）：兩步鏈。"""
    nt = 3600.0 / cph / lay * qty * 1.0 / il
    return nt * (1.0 + ap / 100.0)


def main():
    redproof = '--redproof' in sys.argv[1:]
    print('=' * 92)
    print('D-3 同材共裁分區%s' % ('（★紅向模式）' if redproof else ''))
    print('=' * 92)

    with open(DB_PY, 'rb') as f:
        orig = f.read()
    sha_before = sha256(DB_PY)
    try:
        if redproof:
            t = orig.decode('utf-8')
            nl = '\r\n' if '\r\n' in t else '\n'
            # ①抽掉 type 對映 → 會 fallback 成 type A（10 欄），G-3 必紅
            m1 = "                     '同材共裁': 'G'}"
            assert m1 in t, '找不到 CUTTING_ZONE_TYPE 注入點'
            t = t.replace(m1, '                     }', 1)
            # ②抽掉 row_std 的兩步鏈分支 → 標時變 None，G-5/G-6 必紅
            m2 = "        if zone == '同材共裁':"
            assert m2 in t, '找不到 row_std 注入點'
            t = t.replace(m2, "        if False and zone == '同材共裁':", 1)
            with open(DB_PY, 'wb') as f:
                f.write(t.encode('utf-8'))

        for mod in [m for m in list(sys.modules) if m == 'database']:
            del sys.modules[mod]
        import database as db

        html = open(CELL_HTML, encoding='utf-8').read()
        # ★本尊（MP-on-Model 新編輯頁，資料驅動）—— G-14 驗它，不是驗 legacy 那頁（D-51）
        html2 = open(os.path.join(ROOT, 'ie_model_edit.html'), encoding='utf-8').read()

        # ── G-1 分區清單：9 個，且分區定版合計 19（F-121／F-125 之二）──────────
        spec = list(db.CUTTING_ZONES_SPEC)
        n_cut = len(spec)
        n_sew = len(db.ZONES_FALLBACK.get('stitching') or [])
        n_asm = len(db.ZONES_FALLBACK.get('assembly') or [])
        n_stf = len(db.ZONES_FALLBACK.get('stf') or [])
        total = n_cut + n_sew + n_asm + n_stf
        ck('G-1 ★★分區定版 19 個（裁斷 9＋針車 4＋成型 2＋STF 4），同材共裁在裁斷清單裡',
           ZONE in spec and n_cut == 9 and total == 19,
           '實得 裁斷%d／針車%d／成型%d／STF%d ＝ %d；同材共裁在清單=%s'
           % (n_cut, n_sew, n_asm, n_stf, total, ZONE in spec))

        # ── G-2 D-1 fail-loud：它不再是 GHOST ──────────────────────────────────
        ck('G-2 known_zone(cutting,同材共裁) ＝ True（D-1 的 GHOST 名單少一個）',
           db.known_zone('cutting', ZONE) is True,
           '實得 %r' % (db.known_zone('cutting', ZONE),))

        # ── G-3 14 欄逐欄同名同序 ──────────────────────────────────────────────
        got = db.get_zone_cols('cutting', ZONE)
        ck('G-3 ★★14 欄**逐欄同名同序**（不是數量對就好）',
           got == WANT14,
           '實得 %d 欄：%s' % (len(got or []), got))

        # ── G-4 前後端 CUTTING_ZONE_TYPE 逐鍵相同 ──────────────────────────────
        fe = js_zone_type(html)
        ck('G-4 ★前後端 CUTTING_ZONE_TYPE **逐鍵相同**（分岔是安靜的）',
           fe is not None and fe == db.CUTTING_ZONE_TYPE,
           '前端 %s／後端 %s' % (fe, db.CUTTING_ZONE_TYPE))

        # ── G-5 標時走兩步鏈，且與側算逐位元相同 ───────────────────────────────
        #   前提斷言：先確認這組輸入真的算得出東西（否則 G-5 是空的綠燈，R6）
        row = {'layers_per_cut': 4, 'qty_per_pair': 2, 'cut_per_hour': 300,
               'interlock_cut': 2, 'allowance_pct': 10}
        want = side_std(4, 2, 300, 2, 10)
        ck('G-5a 前提斷言：側算值 > 0（否則下一條是空的綠燈）', want > 0, '側算 %.10f' % want)
        gotstd = db.row_std(row, 'cutting', ZONE)
        ck('G-5 ★★標時走**兩步鏈**且與側算逐位元相同（＝ 3600÷刀÷層×片÷連刀 ×(1+寬放/100)）',
           gotstd is not None and abs(gotstd - want) < 1e-12,
           '實得 %r／側算 %.10f' % (gotstd, want))

        # ── G-6 衍生鏈接得上：生産目標與理論人數都算得出來 ─────────────────────
        d = db.ie_row_derive(row, 120, 'cutting', ZONE)
        st = d['standard_time_calc']
        ok6 = (st is not None and d['theory_operators'] is not None
               and d['production_target'] is not None
               and abs(d['production_target'] - 3600.0 / st) < 1e-12
               and abs(d['theory_operators'] - st / (3600.0 / 120)) < 1e-12)
        ck('G-6 ★衍生鏈接得上：生産目標 ＝3600÷標時（F-104）、理論人數 ＝標時÷(3600÷EOLR)（F-004）',
           ok6, '標時 %r／生産目標 %r／理論人數 %r'
           % (st, d['production_target'], d['theory_operators']))

        # ── G-7 寬放率真的有作用（否則那一欄是死欄）─────────────────────────────
        a0 = db.row_std(dict(row, allowance_pct=0), 'cutting', ZONE)
        a20 = db.row_std(dict(row, allowance_pct=20), 'cutting', ZONE)
        ck('G-7 ★寬放率**真的參與計算**（0% 與 20% 必須不同；相同＝該欄是死欄）',
           a0 is not None and a20 is not None and abs(a20 - a0 * 1.2) < 1e-12,
           '0%%→%r／20%%→%r' % (a0, a20))

        # ── G-8 前端三處都有 G 分支（靜態，防「後端做了前端沒做」）───────────────
        fe_head = "type === 'G'" in html
        fe_rowstd = "zone === '同材共裁'" in html
        fe_recalc = 'recalcGongcaiByPid' in html and 'cutting-std-g' in html
        ck('G-8 ★前端三處都有 G 分支：_cutHead 表頭／_rowStd 公式／即時重算',
           fe_head and fe_rowstd and fe_recalc,
           '表頭=%s 公式=%s 重算=%s' % (fe_head, fe_rowstd, fe_recalc))

        # ── G-9 表頭格數與資料列格數對齊（錯位會讓總計落在錯的欄）───────────────
        m = re.search(r"\}\s*else if \(type === 'G'\) \{(.+?)\} else \{", html, re.S)
        seg = m.group(1) if m else ''
        colspan = sum(int(x) for x in re.findall(r"G\((\d+),", seg))
        n_rowspan = seg.count('rowspan="4"')          # 序號欄
        ck('G-9 ★表頭欄數 ＝ 14（序號 rowspan 1 ＋ B3 的 2 ＋ 主分組 colspan 11）',
           colspan == 11 and n_rowspan == 1 and (n_rowspan + 2 + colspan) == 14,
           'colspan 合計 %d／rowspan4 欄 %d／總計 %d' % (colspan, n_rowspan, n_rowspan + 2 + colspan))

        # ── G-10 無 post 欄群（保守預設，PR-116 待裁）─────────────────────────
        ck('G-10 同材共裁**無 post 欄群**（保守預設；它是裁斷本工序的配對，非後製）',
           (db.post_fields_of('G') or []) == [],
           '實得 %r' % (db.post_fields_of('G'),))

        # ── G-12/G-13 ★正常時間也是衍生欄（D-3 補漏，2026-08-05）──────────────
        #   本輪實查抓到的漏洞：14 欄裡 `normal_time` 標為衍生，但 `ie_row_derive`
        #   先前**沒有任何正常時間的衍生鍵** → 本尊（資料驅動）會渲染 DB 的源頭欄（None）
        #   → 畫面出現「標準時間 6.6 有值、正常時間空白」，
        #   且該格是**黃底可填的源頭欄** ＝ **違反 D-25 第一原則**（衍生欄可手改）。
        rowg = {'layers_per_cut': 5, 'qty_per_pair': 3, 'cut_per_hour': 360,
                'interlock_cut': 1, 'allowance_pct': 10}
        dg = db.ie_row_derive(rowg, 120, 'cutting', ZONE)
        want_nt = 3600.0 / 360 / 5 * 3 / 1                      # ＝ 6.0
        # ★None-safe：紅向模式下 `standard_time_calc` 會是 None ——
        #   直接做算術會**擲例外而不是判紅**，那是「測試自己壞掉」，不是紅向。
        def near(v, want):
            return v is not None and abs(v - want) < 1e-12
        ck('G-12 ★★同材共裁的**正常時間是衍生值**（＝3600÷刀數÷層數×片數÷連刀）',
           near(dg.get('normal_time_calc'), want_nt)
           and near(dg.get('standard_time_calc'), want_nt * 1.1),
           '正常時間 %r（側算 %.4f）／標準時間 %r（側算 %.4f）'
           % (dg.get('normal_time_calc'), want_nt,
              dg.get('standard_time_calc'), want_nt * 1.1))

        #   ★反向：手填分區的正常時間**必須回 None**（回存值會讓「衍生」與「手填」
        #     長得一模一樣 —— D-25 要防的正是這個）
        dm = db.ie_row_derive({'normal_time': 12.0, 'allowance_pct': 10},
                              120, 'stitching', '主流')
        ck('G-13 ★反向：手填分區（針車主流）的 `normal_time_calc` 必須是 None（不覆蓋人填的）',
           dm.get('normal_time_calc') is None,
           '實得 %r（非 None ＝ 系統在覆蓋源頭欄）' % dm.get('normal_time_calc'))

        #   ★前端：本尊必須把它渲染成灰底鎖死的衍生格，且取 `_calc` 不取存值
        fe_der = ("c==='normal_time' && r.normal_time_calc" in html2
                  or 'normal_time_calc' in html2)
        fe_map = 'normal_time_calc' in html2 and 'DER_SRC' in html2
        ck('G-14 ★本尊 `ie_model_edit.html` 把正常時間翻成衍生格並取 `_calc`（D-25 灰底鎖死）',
           fe_der and fe_map,
           '翻 der=%s／取 _calc=%s' % (fe_der, fe_map))

    finally:
        with open(DB_PY, 'wb') as f:
            f.write(orig)

    ck('G-11 還原後 database.py sha256 與動手前逐位元相同',
       sha256(DB_PY) == sha_before, '前 %s／後 %s' % (sha_before[:12], sha256(DB_PY)[:12]))

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 92)
    print('D-3 同材共裁分區： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 92)
    if redproof:
        print('★紅向模式：G-3（欄清單）與 G-5／G-6／G-7（兩步鏈）**應該要紅**。')
        print('  全綠反而代表這支測試沒在測東西（R6）。')
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
