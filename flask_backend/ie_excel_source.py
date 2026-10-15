# -*- coding: utf-8 -*-
r"""★IE 欄位規格的【唯一來源】＝ Jim 的 Excel,★執行期讀取。

★★依據 `ORDERS_20260818_1100` S1(Jim 2026-08-18 逐字):
   「★Excel 是【執行期讀取的唯一來源】,★系統不保留第二份欄位定義」
   「★沒有第二份,就不會有差異,也不需要比對迴圈」

★★這一支取代了先前的 `ie_excel_spec.py`(★由 Excel 機械產生的靜態表)。
   ★兩者的差別★不是「產生 vs 手寫」,★是【★系統裡還有沒有第二份定義】:
     ★靜態表就算是機械產生的,★它仍然是一份【與 Excel 並存的定義】——
     ★Jim 改了 Excel 而沒有人重跑產生器,★兩邊就分岔,★而分岔是安靜的。
   ⇒ ★改成執行期讀:★Excel 改一格 → 重整畫面就變了,★★程式碼一行都不必動。

★★快取(S1 ③):★以【檔案 mtime + 大小 + sha256】當鍵。
   ★先看 mtime/size(便宜)——沒變就直接回快取;
   ★變了才算 sha256 並重新解析 ⇒ ★檔案改了自動重載,★不必重啟。

★★讀不到 / 解析失敗(S1 ④):★fail-loud。
   ★`load_error()` 回一句話,★呼叫端要把它顯示在畫面上;
   ★★不得回退到內建定義、★不得顯示空白表格 ——
   ★「安靜地退回舊定義」正是這一輪要根治的東西。
"""
import hashlib
import os
import re
import threading

# ★來源檔解析順序(2026-10-15 工單〈安裝目標路徑與開機自啟_129實戰缺陷〉缺陷五 / 三之一):
#   ① 環境變數 ATLAS_IE_SPEC_XLSX(安裝鏈設機器層);② 本程式所在安裝目標底下的 spec\IE_spec_Jim.xlsx
#   (安裝鏈放在這裡;boot.py 也認這個位置)—— 讓 start.bat → serve.py、boot.py、看門狗重起…【任何啟動器】都讀得到;
#   ③ 開發機的 DC 那一份(只在開發機存在;129 上沒有)。
#   ★129 實戰:舊套 boot.py 會自動設①、新套 start.bat → serve.py 不經 boot.py 沒人設 → 落到③ → 員工一開編輯頁就「載入失敗」。
_INSTALLED_SPEC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'spec', 'IE_spec_Jim.xlsx')
XLSX = (os.environ.get('ATLAS_IE_SPEC_XLSX')
        or (_INSTALLED_SPEC if os.path.isfile(_INSTALLED_SPEC) else r'D:\smartpn-datacenter\DC\1_規格\IE規格書_Jim版.xlsx'))
SHEETS = ('裁斷', '針車', '成型', 'STF')
SEG = {'裁斷': 'cutting', '針車': 'stitching', '成型': 'assembly', 'STF': 'stf'}

# ★Excel 欄名 → 系統資料欄 key。★這張對照是唯一需要人判斷的部分,
#   ∴ 它逐條寫在這裡讓人看得見,★而不是散在解析邏輯裡。
#   ★★它★不是「第二份欄位定義」:★欄有哪些、叫什麼、什麼順序★全部來自 Excel;
#     ★這裡只回答「Excel 的這個中文欄名,存在資料庫的哪一個欄」。
COLMAP = {
    '序號': 'seq',
    '材料': 'mat_cat',
    '部件': 'part_name',
    '流程': 'process_name',
    '層數': 'layers_per_cut',
    '片數/雙': 'qty_per_pair',
    '標準刀數/H': 'cut_per_hour',
    '連刀': 'interlock_cut',
    '寬放率%': 'allowance_pct',
    '正常時間 (秒/雙)': 'normal_time',
    '標準時間(秒/雙)': 'standard_time',
    '理論人數': 'theory_operators',
    '實際人數': 'actual_operators',
    '機器速度': 'machine_speed',
    '機器切割時間': 'machine_cut_time',
    '所用工具/機器名稱': 'machine_type',
    '機器數量': 'machine_qty',
    '備註': 'note',
    # ★逐列 EOLR ＝ `row_eolr`,★**不是** `eolr`(那是「這一列屬於哪一版」的鍵)。
    'EOLR': 'row_eolr',
    '換線芯時間(秒/雙)': 'bobbin_change_time',
    '手工时间': 'manual_time',
    '换夹板': 'clamp_change_time',
    '机器时间': 'machine_time',
}
POST_SUFFIX = {'標準時間': 'std', '理論人數': 'theory', '實際人數': 'actual'}

# ★★2026-10-12(規格書修正單_20261012_裁斷新增品包分區與MP加總定義 條 2,依據 Jim 2026-10-12 09:45「我想在裁斷那個標籤,增加一個區塊,叫品包,
#   欄位明細跟其他直工一樣」):【品包】是系統的覆蓋層分區,★Jim 的 xlsx 裡沒有它,而 Jim 沒有授權改 IE_spec_Jim.xlsx ⇒ 不改檔,
#   讀入 xlsx 之後在這裡補一個。欄位 ＝ 照抄【其它直工】(序號/流程/實際人數三欄,沒有標時/理論人數/任何計算欄),
#   位置 ＝ 排在【其它直工】之【後】= 裁斷頁籤最後一區(v2 修正單,Jim 2026-10-12 11:33『加在裁斷的其他直工下』;v1 排在之前,排錯,已作廢)。只加在裁斷頁籤(針車/成型/STF 不加)。分區名不翻譯。
#   (段, 新分區名, 欄位照抄的分區;新分區排在該分區之後)
EXTRA_ZONES = (('cutting', '品包', '其它直工'),)

_LOCK = threading.Lock()
_CACHE = {'key': None, 'data': None, 'error': '尚未載入'}


def _norm(s):
    """欄名正規化:★去掉換行與前後空白,★但不動內部空白與全/半角。"""
    return re.sub(r'[\r\n]+', '', str(s)).strip()


def _file_key():
    st = os.stat(XLSX)
    return (XLSX, int(st.st_mtime_ns), st.st_size)


def _sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 16), b''):
            h.update(blk)
    return h.hexdigest()


def _parse():
    """★真的去讀那個 xlsx。★回 (data, error)。"""
    import openpyxl
    wb = openpyxl.load_workbook(XLSX, data_only=False)
    zone_cols, zone_order, col_fmt, page = {}, {}, {}, {}
    for sh in SHEETS:
        if sh not in wb.sheetnames:
            return None, '規格檔缺少分頁「%s」' % sh
        ws = wb[sh]
        seg = SEG[sh]
        zone_order[seg] = []
        hdr = {}
        for r in range(1, 8):
            a = _norm(ws.cell(r, 1).value or '')
            if a in ('EOLR', 'TT'):
                hdr[a] = (r, ws.cell(r, 2).value)
        page[seg] = {'eolr_row': hdr.get('EOLR', (None, None))[0],
                     'eolr_default': hdr.get('EOLR', (None, None))[1],
                     'tt_row': hdr.get('TT', (None, None))[0],
                     'tt_formula': hdr.get('TT', (None, None))[1]}
        r = 1
        while r <= ws.max_row:
            a = _norm(ws.cell(r, 1).value or '')
            m = re.match(r'^■\s*分區[:：]\s*([^\s（(]+)', a)
            if not m:
                r += 1
                continue
            zone = m.group(1)
            hrow = r + 2                       # 標題列 → 欄序列 → 欄名列
            # ★這一區的資料列範圍:到「分區合計」或下一個分區標題為止。
            #   ★不設界地往下看,會抓到【合計列】的格式(文字欄因此變成小數欄)。
            last = hrow
            rr = hrow + 1
            while rr <= ws.max_row:
                aa = _norm(ws.cell(rr, 1).value or '')
                if aa.startswith('分區合計') or aa.startswith('■'):
                    break
                last = rr
                rr += 1
            cols = []
            for c in range(1, ws.max_column + 1):
                nm = ws.cell(hrow, c).value
                if nm is None:
                    continue
                nm = _norm(nm)
                if not nm:
                    continue
                v = ws.cell(hrow + 1, c).value
                if isinstance(v, str) and v.startswith('='):
                    nature, formula = '公式', v
                else:
                    nature, formula = '手填', None
                key = COLMAP.get(nm)
                if key is None and '_' in nm:
                    g, tail = nm.rsplit('_', 1)
                    if tail in POST_SUFFIX:
                        key = 'post::%s::%s' % (g, POST_SUFFIX[tail])
                if key is None:
                    return None, '規格檔的欄名「%s」(%s／%s)沒有對應的系統欄' % (nm, sh, zone)
                nfmt = None
                for rr2 in range(hrow + 1, last + 1):
                    cc = ws.cell(rr2, c)
                    if cc.value is not None:
                        nfmt = cc.number_format
                        break
                cols.append((nm, key, nature, formula))
                col_fmt.setdefault((seg, zone), {})[key] = nfmt
            zone_cols[(seg, zone)] = cols
            zone_order[seg].append(zone)
            r = hrow + 1
    if not zone_cols:
        return None, '規格檔裡找不到任何分區'
    for seg_, nz_, clone_ in EXTRA_ZONES:
        if (seg_, clone_) not in zone_cols:
            return None, '規格檔缺少分區「%s」,無法照抄成系統分區「%s」' % (clone_, nz_)
        zone_cols[(seg_, nz_)] = list(zone_cols[(seg_, clone_)])
        col_fmt[(seg_, nz_)] = dict(col_fmt.get((seg_, clone_), {}))
        zo_ = zone_order[seg_]
        zo_.insert(zo_.index(clone_) + 1, nz_)
    return {'zone_cols': zone_cols, 'zone_order': zone_order,
            'col_fmt': col_fmt, 'page_head': page}, None


def _data():
    """★取現行規格(★檔案變了自動重載)。★回 data(dict) 或 None。"""
    with _LOCK:
        try:
            key = _file_key()
        except OSError as ex:
            _CACHE['data'] = None
            _CACHE['key'] = None
            _CACHE['error'] = '規格檔讀不到:%s(%s)' % (XLSX, ex.__class__.__name__)
            return None
        if _CACHE['key'] == key and _CACHE['data'] is not None:
            return _CACHE['data']
        try:
            key = key + (_sha(XLSX),)
            data, err = _parse()
        except Exception as ex:                     # 解析失敗一律 fail-loud
            data, err = None, '規格檔解析失敗:%s: %s' % (ex.__class__.__name__, ex)
        _CACHE['key'] = key[:3]
        _CACHE['data'] = data
        _CACHE['error'] = err
        return data


def load_error():
    """★讀不到 / 解析失敗時的那一句話(★給畫面顯示用);★正常時回 None。"""
    _data()
    return _CACHE['error']


def source_info():
    """★現在讀的是哪一個檔、什麼版本(★給畫面與證據用)。"""
    _data()
    k = _CACHE['key']
    return {'path': XLSX, 'ok': _CACHE['data'] is not None,
            'error': _CACHE['error'],
            'mtime_ns': k[1] if k else None, 'size': k[2] if k else None}


def __getattr__(name):
    """★讓 `EXCEL_ZONE_COLS` 這類名字★每次取用都是【現在的 Excel】。"""
    d = _data()
    if name == 'EXCEL_ZONE_COLS':
        return (d or {}).get('zone_cols', {})
    if name == 'EXCEL_ZONE_ORDER':
        return (d or {}).get('zone_order', {})
    if name == 'EXCEL_COL_FMT':
        return (d or {}).get('col_fmt', {})
    if name == 'EXCEL_PAGE_HEAD':
        return (d or {}).get('page_head', {})
    raise AttributeError(name)


def ok():
    return _data() is not None


def excel_cols(segment, zone):
    """該分區 Excel 上的欄清單(系統 key,含 post:: 虛擬 key)。"""
    d = _data() or {}
    return [c[1] for c in d.get('zone_cols', {}).get((segment, zone), ())]


def excel_col_label(segment, zone, key):
    """★Jim 在 Excel 上打的那個字(使用者看到什麼就顯示什麼)。"""
    d = _data() or {}
    for nm, k, _n, _f in d.get('zone_cols', {}).get((segment, zone), ()):
        if k == key:
            return nm
    return None


def excel_col_nature(segment, zone, key):
    """手填 / 公式。"""
    d = _data() or {}
    for _nm, k, n, _f in d.get('zone_cols', {}).get((segment, zone), ()):
        if k == key:
            return n
    return None


def excel_col_formula(segment, zone, key):
    d = _data() or {}
    for _nm, k, _n, f in d.get('zone_cols', {}).get((segment, zone), ()):
        if k == key:
            return f
    return None


def excel_col_dec(segment, zone, key):
    """★這一欄在 Excel 上顯示幾位小數(由 number_format 機械推出)。

    ★回 None ＝ 不是數字欄(General / 沒有格式)。
    """
    d = _data() or {}
    f = d.get('col_fmt', {}).get((segment, zone), {}).get(key)
    if not f or f == 'General':
        return None
    head = f.split(';')[0]
    if '.' not in head:
        return 0
    tail = head.split('.')[1]
    n = 0
    for ch in tail:
        if ch in ('0', '#'):
            n += 1
        else:
            break
    return n


def excel_col_zero_dash(segment, zone, key):
    """Excel 這一欄的 0 是不是顯示成「—」。"""
    d = _data() or {}
    f = d.get('col_fmt', {}).get((segment, zone), {}).get(key)
    return bool(f) and f.count(';') >= 2 and '\u2014' in f.split(';')[2]


# ══════════════════════════════════════════════════════════════════════════════
# ★★2026-10-12(中樞 20261012_1045 條 3):【分區清單與區數的唯一來源】——不得在任何腳本、程式、測試裡寫死區數或分區名清單。
#   來源 = Jim 的 xlsx『⑦對照表』分頁(逐區一列:# | 頁籤 | 分區 | 欄數 …)+ 已核准規格書修正單的覆蓋層(EXTRA_ZONES,例:品包)。
#   每個分區都帶【來源】標籤('xlsx ⑦對照表' / '修正單覆蓋層 <修正單名>'),對帳時才分得清『系統多一區』與『修正單核准的一區』(1045 條 6)。
#   加一個區塊 = 只改來源(⑦ 或 EXTRA_ZONES)一處;所有讀它的地方(對帳、驗收腳本、畫面檢查)自動跟著變。
# ══════════════════════════════════════════════════════════════════════════════
_SEG_ZH = {'裁斷': 'cutting', '針車': 'stitching', '成型': 'assembly', 'STF': 'stf'}
EXTRA_ZONE_SOURCE = {('cutting', '品包'): '修正單覆蓋層:規格書修正單_20261012_裁斷新增品包分區與MP加總定義'}


def seven_zones():
    """⑦對照表 的分區清單 [(seg, zone)](照 ⑦ 的列序)。讀不到 ⑦ ⇒ 丟 RuntimeError(不回退成寫死清單)。"""
    import openpyxl
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    name7 = next((n for n in wb.sheetnames if '對照表' in n and '⑦' in n), None)
    if not name7:
        raise RuntimeError('規格檔沒有 ⑦對照表 分頁')
    out, on = [], False
    for r in wb[name7].iter_rows(min_row=1, values_only=True):
        if r[0] == '#' and r[1] == '頁籤' and r[2] == '分區':
            on = True
            continue
        if on and isinstance(r[0], (int, float)) and r[1] in _SEG_ZH:
            out.append((_SEG_ZH[r[1]], _norm(str(r[2]))))
        elif on and r[0] is not None and not isinstance(r[0], (int, float)):
            break
    if not out:
        raise RuntimeError('⑦對照表 讀不到任何分區')
    return out


def expected_zones():
    """系統【應有】的分區清單 [(seg, zone, 來源標籤)]:⑦對照表 + 已核准修正單覆蓋層(品包等,排在其『照抄』分區之後)。
    ★區數 = len(expected_zones());沒有任何地方可以寫死『23』或『24』。"""
    base = [(sg, z, 'xlsx ⑦對照表') for sg, z in seven_zones()]
    # ⑦ 的分區名可能與資料頁籤同名;覆蓋層依 EXTRA_ZONES 的『排在誰之後』插入
    for seg_, nz_, clone_ in EXTRA_ZONES:
        i = next((k for k, x in enumerate(base) if x[0] == seg_ and x[1] == clone_), None)
        if i is None:
            raise RuntimeError('⑦ 沒有分區 %s/%s,無法插入覆蓋層分區 %s' % (seg_, clone_, nz_))
        base.insert(i + 1, (seg_, nz_, EXTRA_ZONE_SOURCE.get((seg_, nz_), '修正單覆蓋層')))
    return base
