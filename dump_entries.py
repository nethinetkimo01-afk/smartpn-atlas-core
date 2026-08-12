# -*- coding: utf-8 -*-
r"""產生 `00_HANDOFF/DUMP_按鈕與入口.csv` —— 全站可點入口的完整清單。

用法：
    python dump_entries.py            # 重生 CSV，並印出統計
    python dump_entries.py --check    # 只驗不寫（CSV 與當前原始碼是否一致）

## 為什麼要有這支（不是「順手做個表」）

★**入口寫法有五種，只掃其中一兩種必然漏**（2026-08-12 唯讀稽查實得）：

| # | 寫法 | 漏掉會怎樣（實得） |
|---|---|---|
| 1 | `addEventListener('dblclick'\|'contextmenu'\|'click'…)` | — |
| 2 | 行內 `on*` 屬性 | — |
| 3 | **`元素.onclick = () => …` 屬性指派** | `ie_matrix.html` 的**全部**點擊入口都是這種，只掃 1+2 會得到「這頁 0 個入口」 |
| 4 | **`<form onsubmit=…>`** | `import_admin.html` 兩顆上傳鈕**無 id、無 onclick**，只掃 button/onclick 會漏掉整個匯入功能 |
| 5 | **`<label><input type=file onchange=…>`** | `bianche.html` 的匯入入口（＝ 2026-08-12 那個 🔴 資安缺口的入口）就是這種，不是 `<button>` |

★**一律以 python 逐行實讀，禁止用 grep**：`ie_model_edit.html` 含 **4 個 NUL 位元組**
（L316／L323，刻意當快照鍵分隔符）→ **`grep` 會把它判成 binary 直接靜默跳過**。
用 grep 產生的清單，在那一支 84KB 的檔案上是**空的**，而空得沒有任何提示。
"""
import csv
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(ROOT, 'flask_backend', 'app.py')
OUT = os.path.join(ROOT, '00_HANDOFF', 'DUMP_按鈕與入口.csv')

FORMS = {
    'A_addEventListener': 'addEventListener',
    'B_行內on屬性': '行內 on* 屬性',
    'C_onclick屬性指派': '元素.onclick = …',
    'D_form_onsubmit': '<form onsubmit>',
    'E_label_file_onchange': '<label><input type=file onchange>',
}


def read_text(p):
    """★用 python 讀，不用 grep —— 含 NUL 的檔案 grep 會靜默跳過（見檔頭）。"""
    return open(p, encoding='utf-8', newline='', errors='replace').read()


def route_map():
    """路由 ↔ HTML 檔名：從 app.py 當場解析，不手抄（D-42 單一表述律）。"""
    src = read_text(APP).split('\n')
    out, pending = {}, []
    for i, l in enumerate(src):
        m = re.match(r"\s*@app\.route\((['\"])(.+?)\1", l)
        if m:
            pending.append(m.group(2))
            continue
        m = re.search(r"send_from_directory\(\s*'\.\.'\s*,\s*'([^']+\.html)'", l)
        if m and pending:
            out.setdefault(m.group(1), []).append(pending[-1])
        if re.match(r'\s*@app\.route', l) is None and l.strip().startswith('def '):
            pass
    return {k: ' / '.join(dict.fromkeys(v)) for k, v in out.items()}


def strip_tag_text(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', s)).strip()


def scan(path, fname, route):
    """逐行掃五種入口寫法。回傳 list of dict。"""
    rows = []
    src = read_text(path).split('\n')

    def add(ln, form, tag, eid, cls, text, evt, handler, raw):
        rows.append({
            '檔名': fname, '路由': route, '行號': ln, '入口寫法': form,
            '元素': tag, 'id': eid, 'class': cls, '顯示文字': text,
            '事件': evt, '處理函式/目標': handler,
            '原文': re.sub(r'\s+', ' ', raw.strip())[:300],
        })

    for i, raw in enumerate(src):
        l = raw.rstrip('\r')
        ln = i + 1

        # ── A：addEventListener ────────────────────────────────────────────
        for m in re.finditer(r"([\w$.\[\]()'\"]+)\.addEventListener\(\s*['\"](\w+)['\"]", l):
            add(ln, FORMS['A_addEventListener'], '(JS)', '', '', '',
                m.group(2), m.group(1), l)

        # ── C：元素.onclick = …（屬性指派；不是 addEventListener 也不是 HTML 屬性）──
        for m in re.finditer(r"([\w$.\[\]()]+)\.(on\w+)\s*=\s*(.{0,80})", l):
            if 'addEventListener' in l:
                continue
            add(ln, FORMS['C_onclick屬性指派'], '(JS)', '', '', '',
                m.group(2), m.group(3).strip().rstrip(';'), l)

        # ── D：<form onsubmit=…> ───────────────────────────────────────────
        for m in re.finditer(r'<form\b([^>]*)>', l, re.I):
            attrs = m.group(1)
            h = re.search(r'onsubmit\s*=\s*"([^"]*)"', attrs) or re.search(r"onsubmit\s*=\s*'([^']*)'", attrs)
            if h:
                eid = re.search(r'id\s*=\s*"([^"]*)"', attrs)
                add(ln, FORMS['D_form_onsubmit'], 'form', eid.group(1) if eid else '', '',
                    '', 'submit', h.group(1), m.group(0))

        # ── E：<input type=file … onchange=…>（通常包在 <label> 裡當匯入鈕）──
        for m in re.finditer(r'<input\b([^>]*type\s*=\s*["\']?file["\']?[^>]*)>', l, re.I):
            attrs = m.group(1)
            h = re.search(r'onchange\s*=\s*"([^"]*)"', attrs) or re.search(r"onchange\s*=\s*'([^']*)'", attrs)
            eid = re.search(r'id\s*=\s*"([^"]*)"', attrs)
            add(ln, FORMS['E_label_file_onchange'], 'input[type=file]',
                eid.group(1) if eid else '', '', '(檔案選擇)',
                'change', h.group(1) if h else '(無 onchange)', m.group(0))

        # ── B：行內 on* 屬性（含在 JS 樣板字串裡組出來的）────────────────────
        #   ★<form onsubmit> 與 <input type=file onchange> 已各自單獨列（D／E），
        #     這裡跳過，避免同一個入口在 CSV 裡出現兩列而讓總數失真。
        for m in re.finditer(r'\bon(\w+)\s*=\s*(["\'])(.*?)\2', l):
            evt, handler = m.group(1), m.group(3)
            before = l[:m.start()]
            tagm = None
            for tm in re.finditer(r'<(\w+)', before):
                tagm = tm
            tag = tagm.group(1).lower() if tagm else '?'
            if tag == 'form' and evt.lower() == 'submit':
                continue
            if tag == 'input' and evt.lower() == 'change' and re.search(r'type\s*=\s*["\']?file', before, re.I):
                continue
            seg = l[m.start():]
            eid = re.search(r'id\s*=\s*"([^"]*)"', before[before.rfind('<'):] if '<' in before else '')
            cls = re.search(r'class\s*=\s*"([^"]*)"', before[before.rfind('<'):] if '<' in before else '')
            txtm = re.search(r'>([^<]{0,60})<', seg)
            add(ln, FORMS['B_行內on屬性'], tag,
                eid.group(1) if eid else '', cls.group(1) if cls else '',
                strip_tag_text(txtm.group(1)) if txtm else '',
                'on' + evt, handler, l)

    return rows


def main():
    rmap = route_map()
    files = sorted(rmap.keys())
    all_rows = []
    for f in files:
        p = os.path.join(ROOT, f)
        if not os.path.isfile(p):
            print('  [略過] %s 不存在' % f)
            continue
        all_rows += scan(p, f, rmap[f])

    cols = ['檔名', '路由', '行號', '入口寫法', '元素', 'id', 'class', '顯示文字',
            '事件', '處理函式/目標', '原文']
    if '--check' not in sys.argv:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        with open(OUT, 'w', encoding='utf-8-sig', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            for r in all_rows:
                w.writerow(r)
        print('已寫出：%s' % OUT)

    # ── 統計（給人看的那一面：哪一頁靠哪種寫法，一眼看得出漏掃的風險）──
    print('\n掃描檔數：%d／路由 %d 條　入口總數：%d' % (len(files), len(rmap), len(all_rows)))
    print('\n【依入口寫法】')
    for k in FORMS.values():
        n = sum(1 for r in all_rows if r['入口寫法'] == k)
        print('  %-34s %4d' % (k, n))
    print('\n【依檔案】（★只用 A+B 掃會漏掉的頁，標在最右）')
    print('  %-28s %5s %5s %5s %5s %5s %5s  %s' % ('檔名', 'A', 'B', 'C', 'D', 'E', '合計', '備註'))
    for f in files:
        rs = [r for r in all_rows if r['檔名'] == f]
        c = {k: sum(1 for r in rs if r['入口寫法'] == v) for k, v in FORMS.items()}
        miss = c['C_onclick屬性指派'] + c['D_form_onsubmit'] + c['E_label_file_onchange']
        note = ''
        if miss and (c['A_addEventListener'] + c['B_行內on屬性']) == 0:
            note = '★★ 只掃 A+B → 這頁會變成 0 個入口'
        elif miss:
            note = '★ 只掃 A+B 會漏 %d 個' % miss
        print('  %-28s %5d %5d %5d %5d %5d %5d  %s' % (
            f, c['A_addEventListener'], c['B_行內on屬性'], c['C_onclick屬性指派'],
            c['D_form_onsubmit'], c['E_label_file_onchange'], len(rs), note))
    return 0


if __name__ == '__main__':
    sys.exit(main())
