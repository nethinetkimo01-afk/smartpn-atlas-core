# -*- coding: utf-8 -*-
"""往來 054 第一項結果段 → DC\\5_產出\\054_沙盒搬家\\054_兩項_結果_20261026.md(新建;第二項之後 append)。"""
import io, os, json, re

OUT_DIR = r'D:\smartpn-datacenter\DC\5_產出\054_沙盒搬家'
OUT = os.path.join(OUT_DIR, '054_兩項_結果_20261026.md')
S = r'D:\smartpn-station'
d = json.load(io.open(os.path.join(S, '_054_apply.json'), encoding='utf-8'))


def tail(name, when):
    t = io.open(os.path.join(S, '_054_%s_%s.txt' % (when, name)), encoding='utf-8-sig').read()
    return t


def count(name, when):
    t = tail(name, when)
    ok = len(re.findall(r'(?m)^\s*(✓|過|\[過\]|ok)', t))
    yx = t.count('有效')
    last = [l for l in t.splitlines() if l.strip()][-1]
    return ok, yx, last


L = []
A = L.append
A('# 往來 054 兩項 · 結果(2026-10-26)')
A('')
A('> 工單 `2_指令\\00_中樞與執行端往來\\054_中樞_沙盒搬出同步根_停住空間流失_20261026.md`。order_gate 054 第一項 exit 0(17:25)。')
A('')
A('## 一 · 第一項 · 沙盒落地位置改到同步根以外')
A('')
A('### 1-1 `00_中樞必讀.md` 二 改了哪一行')
A('')
A('- 改前(第 24 行,逐字):`- 資料中心以外不得留暫存:紅向/沙箱/比對用副本一律建在 `DC\\9_待刪\\`,不得建在 `D:\\` 根目錄`')
A('- 改後(第 24、25 行,逐字):')
A('  - `- 資料中心以外不得留暫存:紅向/沙箱/比對用副本一律建在 `D:\\smartpn-station\\沙盒\\`,不得建在 `D:\\` 根目錄、不得建在 `DC\\` 底下。`')
A('  - `  〔2026-10-26 往來 054 改;原文與理由 → `3_過程\\規定修改帳.md`〕`')
A('- byte 數:2,710 → 2,839(上限 3,000)。054 給的改後全文(含〔〕理由段)放進去會是 3,042 b ⇒ 照檔頭「超過先【搬】不先【刪】」,**搬的是 054 那段〔〕理由段本身**:逐字 append 進 `3_過程\\規定修改帳.md` 新節「2026-10-26 · 往來 054 第一項」,主檔只留第 25 行指向。原文(改前那一行)同節逐字留存。')
A('- 改前副本(主檔 + 規定修改帳):`D:\\smartpn-station\\沙盒\\054_改前_20261026_174033\\`(已在新根,不在同步根)。工具 `tools\\_054_rule.py`(原句恰好 1 處才改、寫完 assert 舊句不在主檔、在修改帳)。')
A('')
A('### 1-2 程式樹改了哪幾檔哪幾行')
A('')
A('- 程式樹 = `D:\\smartpn-mp-model-wt`(門鈴實際跑的這一棵),全樹 `.py/.bat/.ps1/.cmd/.js` 搜 `9_待刪`:**88 檔、234 處**(含註解 / docstring / 結果描述字串)。')
A('- 判法(`tools\\_054_repath.py`):只改**路徑字面**的五種寫法 —— `os.path.join(DC, \'9_待刪\', …)`、`os.path.join(DC_REAL, \'9_待刪\', …)`、`os.path.join(r\'D:\\smartpn-datacenter\\DC\', \'9_待刪\', …)`、`r\'D:\\smartpn-datacenter\\DC\\9_待刪…\'`、`r\'\\\\127.0.0.1\\D$\\smartpn-datacenter\\DC\\9_待刪…\'` → 新根 `D:\\smartpn-station\\沙盒`(UNC 改 `\\\\127.0.0.1\\D$\\smartpn-station\\沙盒`)。註解行、docstring、結果描述字串(例「複本(9_待刪)」)**不改**(不是落地路徑)。')
A('- **乾跑表第二列實數:建立落地路徑寫死 `9_待刪` 的處數 = %d 處 / %d 檔 → 改後 0**(改後再搜五種寫法,剩 1 處 `tools\\test_043_pw.py:83` 是 `os.path.join(dc, …)` 小寫 `dc` = 沙盒內的暫存 DC,測的是「9_待刪 不算受管」,不是落地路徑,不改)。' % (d['n_change'], d['n_files']))
A('- 唯讀引用留著不改(%d 行,054:唯讀引用 `9_待刪` 不改):' % len(d['kept']))
for k in d['kept']:
    A('  - `%s:%d` —— %s:`%s`' % (k['file'], k['line'], k['why'], k['text'].strip()))
A('  - 另:`tools\\preflight.py:415` 掃描略過層、`tools\\space_044.py:16` DC 分層清單、`tools\\_045_kept_today.py`、`tools\\move_045_space.py` 其餘行 —— 寫法不屬五種之一或操作對象就是 `9_待刪` 本身,沒命中、沒改。')
A('- ★連帶後果(照實寫):第二項把 `9_待刪\\` 搬到 `D:\\smartpn-station\\沙盒\\9_待刪_20261026\\` 後,上面這幾支唯讀工具指的舊路徑會讀不到(例 `_redrun_jkeys.py` 讀 `032_recheck`)。054 明文「唯讀引用不改」⇒ 沒改;要用時改指 `9_待刪_20261026\\` 底下。`acc_032_recheck_*` 的 `BOX` 是量測寫入與判定讀取共用的同一夾,改到新根 `沙盒\\032_recheck`(建立面);舊證據在 `沙盒\\9_待刪_20261026\\032_recheck\\`,判定若要讀舊落檔要先拷過去或重量。')
A('- 逐行改前改後(全 %d 行):' % d['n_change'])
A('')
A('| 檔:行 | 改前 | 改後 |')
A('|---|---|---|')
for c in d['changes']:
    A('| `%s:%d` | `%s` | `%s` |' % (c['file'], c['line'], c['before'].strip().replace('|', '\\|'), c['after'].strip().replace('|', '\\|')))
A('')
A('- 編譯:57 檔 `python -m py_compile` 全過(0 失敗)。')
A('')
A('### 1-3 回歸(改前 / 改後各跑一次,同一台、同一棵樹)')
A('')
A('| 測試 | 改前 | 改後 | exit 改前 / 改後 |')
A('|---|---|---|---|')
for n, b, a in [('test_doorbell', '正向逐條過 22 行;紅向 15 個:有效 15 / 無效 0 / 沒紅 0', None),
                ('test_035_progress', '正向 9 / 9;紅向有效 8 / 8', None),
                ('test_043_urgency', '正向 11 / 11;紅向有效 3 / 3', None),
                ('test_050_pending', '正向 13 項過;紅向有效 7;總結:全過', None),
                ('test_052_finish', '結果:2 / 2', None)]:
    ao, ay, al = count(n, 'after')
    A('| %s | %s | `%s`(過 %d 行 / 有效 %d) | 0 / 0 |' % (n, b, al.strip(), ao, ay))
A('')
A('- 改前輸出:test_doorbell、test_050_pending 全文 `D:\\smartpn-station\\_054_before_*.txt`;另三支改前只截末行(本輪 17:30~17:33 那一趟,沙盒落在 `DC\\9_待刪\\035_prog_20261026_173016`、`043_urgency_20261026_173200`,這兩個夾跟著第二項搬走)。改後輸出全文 `D:\\smartpn-station\\_054_after_*.txt`。')
A('- 改後沙盒實際落點(輸出逐字):`沙盒 D:\\smartpn-station\\沙盒\\035_prog_20261026_173822`、`沙盒 D:\\smartpn-station\\沙盒\\043_urgency_20261026_173929` ⇒ 新沙盒落在新根。')
A('')
os.makedirs(OUT_DIR, exist_ok=True)
assert not os.path.exists(OUT), '結果檔已在,不覆寫'
io.open(OUT, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print('寫好', OUT, len('\n'.join(L).encode('utf-8')), 'b')
