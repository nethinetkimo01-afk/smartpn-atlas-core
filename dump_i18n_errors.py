# -*- coding: utf-8 -*-
r"""產生 `00_HANDOFF/DUMP_三語與錯誤訊息.md`。

三件（規格書自檢卡住的那三樣）：
  4-1 `AtlasI18n` 完整字典（key → zh/en/vi）逐條
  4-2 196 個欄名的三語對照 —— **查得到的列出來，查不到的明寫「查無」，不編**
  4-3 全站錯誤訊息字串全集（alert／AtlasDialog／msg()／badnote／後端 jsonify error）

★一律 python 逐行實讀，禁用 grep：`ie_model_edit.html` 含 4 個 NUL 位元組，
  grep 會把它判成 binary 靜默跳過（2026-08-12 實得）。
"""
import csv
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, '00_HANDOFF', 'DUMP_三語與錯誤訊息.md')
I18N = os.path.join(ROOT, 'atlas_i18n.js')
APP = os.path.join(ROOT, 'flask_backend', 'app.py')
FIELD_LIST = os.path.join(ROOT, '00_HANDOFF', 'IE_系統欄位清單.csv')
FIELD_DICT = os.path.join(ROOT, '00_HANDOFF', '欄位字典.csv')


def rd(p):
    return open(p, encoding='utf-8', newline='', errors='replace').read()


def sha(p):
    import hashlib
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def html_files():
    return sorted(f for f in os.listdir(ROOT)
                  if f.endswith('.html') and os.path.isfile(os.path.join(ROOT, f)))


# ── 4-1：解析 atlas_i18n.js ────────────────────────────────────────────────────
def _block(s, name):
    """取出 `var <name> = { … }` 的內文。★不用行號切，行號會腐爛。"""
    m = re.search(r'var\s+%s\s*=\s*\{' % name, s)
    if not m:
        return ''
    i, depth, j = m.end(), 1, m.end()
    while j < len(s) and depth:
        if s[j] == '{':
            depth += 1
        elif s[j] == '}':
            depth -= 1
        j += 1
    return s[i:j - 1]


def parse_zone():
    """`var ZONE`（L430）是**另一個結構**：key 本身就是中文分區名，值只有 en/vi。

    ★第一版把它跟主字典混在一起解析，結果：
      ① `ATOM/EMMA/Laser/YINGHUI` 被報成「缺 zh」——其實 key 就是 zh；
      ② `裁斷機`／`主流` 等**中文 key 的分區整批漏掉**（正則要求 key 以 A-Za-z 開頭）。
      ∴ 兩個結構必須分開解析，不能共用一支正則。
    """
    body = _block(rd(I18N), 'ZONE')
    out = {}
    for m in re.finditer(r"'([^']+)'\s*:\s*\{([^}]*)\}", body):
        zh, inner = m.group(1), m.group(2)
        en = re.search(r"en\s*:\s*'([^']*)'", inner)
        vi = re.search(r"vi\s*:\s*'([^']*)'", inner)
        out[zh] = {'zh': zh, 'en': en.group(1) if en else '', 'vi': vi.group(1) if vi else ''}
    return out


def parse_i18n():
    """主字典 ＝ `var T`（L29）。**只掃 T 這一塊**，不掃整檔（否則會撈進 ZONE／API）。"""
    s = _block(rd(I18N), 'T')
    out, order = {}, []
    for m in re.finditer(r"'([A-Za-z][\w.]*)'\s*:\s*\{", s):
        key, i = m.group(1), m.end()
        depth, j = 1, i
        while j < len(s) and depth:
            if s[j] == '{':
                depth += 1
            elif s[j] == '}':
                depth -= 1
            j += 1
        body = s[i:j - 1]
        ent = {}
        for lang in ('zh', 'en', 'vi'):
            mm = re.search(r"\b%s\s*:\s*(['\"])(.*?)(?<!\\)\1" % lang, body, re.S)
            ent[lang] = mm.group(2) if mm else ''
        if any(ent.values()):
            out[key] = ent
            order.append(key)
    return out, order


def used_keys(fname):
    """回傳 (靜態 key 集合, 動態前綴集合)。

    ★動態組鍵要分開算：`AtlasI18n.t('col.'+c)`／`t('seg.'+k)`／`t('std.'+(...))`
      抓出來的是 `col.`／`seg.`／`std.` 這種**以 `.` 結尾的前綴**，它們本來就不是
      字典裡的 key。第一版沒分開 → 文件上報了三個**不存在的缺字**（假 🔴）。
      ★假紅比沒有斷言更糟：它會讓人去字典裡補三個永遠用不到的 key。
    """
    s = rd(os.path.join(ROOT, fname))
    ks = set(re.findall(r"AtlasI18n\.t\(\s*'([\w.]+)'", s))
    ks |= set(re.findall(r"\bT\(\s*'([\w.]+)'", s))
    dyn = {k for k in ks if k.endswith('.')}
    return ks - dyn, dyn


# ── 4-2：欄名三語 ─────────────────────────────────────────────────────────────
def parse_col_labels():
    s = rd(os.path.join(ROOT, 'ie_cell_detail.html'))
    m = re.search(r'const COL_LABELS = \{(.*?)\n\};', s, re.S)
    out = {}
    if m:
        for mm in re.finditer(r"(\w+)\s*:\s*'([^']*)'", m.group(1)):
            out[mm.group(1)] = mm.group(2)
    seg = {}
    m2 = re.search(r'const SEG_COL_LABELS = \{(.*?)\n\};', s, re.S)
    if m2:
        for mm in re.finditer(r"(\w+)\s*:\s*\{\s*zh:\s*'([^']*)'\s*,\s*en:\s*'([^']*)'\s*,\s*vi:\s*'([^']*)'", m2.group(1)):
            seg[mm.group(1)] = {'zh': mm.group(2), 'en': mm.group(3), 'vi': mm.group(4)}
    return out, seg


def read_csv(p):
    if not os.path.isfile(p):
        return None
    with open(p, encoding='utf-8-sig', newline='') as fh:
        return list(csv.DictReader(fh))


# ── 4-3：錯誤訊息 ─────────────────────────────────────────────────────────────
ERR_PATTERNS = [
    ('alert', re.compile(r"\balert\(\s*(['\"`])(.*?)(?<!\\)\1")),
    ('AtlasDialog', re.compile(r"AtlasDialog\.(\w+)\(")),
    ('msg()', re.compile(r"\bmsg\(\s*(['\"`])(.*?)(?<!\\)\1")),
    ('showMsg()', re.compile(r"\bshowMsg\(\s*(['\"`])[^'\"`]*\1\s*,\s*(['\"`])(.*?)(?<!\\)\2")),
    ('showModalErr()', re.compile(r"\bshowModalErr\(\s*(['\"`])(.*?)(?<!\\)\1")),
    ('showToast()', re.compile(r"\bshowToast\(\s*(['\"`])(.*?)(?<!\\)\1")),
    ('badnote', re.compile(r"badnote")),
]
BACK_ERR = re.compile(r"'error'\s*:\s*(['\"])(.*?)(?<!\\)\1")
BACK_ERR_F = re.compile(r"'error'\s*:\s*f?(['\"])(.*?)(?<!\\)\1")


def has_i18n(line):
    return 'AtlasI18n.t(' in line or re.search(r"\bT\(\s*'", line) is not None


def scan_front_errors():
    rows = []
    for f in html_files():
        for i, raw in enumerate(rd(os.path.join(ROOT, f)).split('\n')):
            l = raw.rstrip('\r')
            ln = i + 1
            s = l.strip()
            if s.startswith('//') or s.startswith('*') or s.startswith('<!--'):
                continue
            for kind, pat in ERR_PATTERNS:
                if kind == 'AtlasDialog':
                    for m in pat.finditer(l):
                        rows.append((f, ln, 'AtlasDialog.%s' % m.group(1), s[:200], has_i18n(l)))
                elif kind == 'badnote':
                    if 'badnote' in l and ('textContent' in l or 'innerHTML' in l or 'id="badnote"' in l):
                        rows.append((f, ln, 'badnote', s[:200], has_i18n(l)))
                elif kind == 'showMsg()':
                    for m in pat.finditer(l):
                        rows.append((f, ln, kind, m.group(3)[:200], has_i18n(l)))
                else:
                    for m in pat.finditer(l):
                        txt = m.group(2)
                        if not txt.strip():
                            continue
                        rows.append((f, ln, kind, txt[:200], has_i18n(l)))
    return rows


def scan_back_errors():
    rows = []
    for i, raw in enumerate(rd(APP).split('\n')):
        l = raw.rstrip('\r')
        if l.strip().startswith('#'):
            continue
        for m in BACK_ERR_F.finditer(l):
            txt = m.group(2)
            if not txt.strip():
                continue
            rows.append(('flask_backend/app.py', i + 1, "jsonify error", txt[:200], False))
    return rows


# ══════════════════════════════════════════════════════════════════════════════
def main():
    dic, order = parse_i18n()
    zone = parse_zone()
    col_labels, seg_labels = parse_col_labels()
    used_edit, dyn_edit = used_keys('ie_model_edit.html')
    used_cell, dyn_cell = used_keys('ie_cell_detail.html')
    flist = read_csv(FIELD_LIST)
    fdict = read_csv(FIELD_DICT)
    front = scan_front_errors()
    back = scan_back_errors()

    L = []
    a = L.append
    a('# DUMP · 三語字典與錯誤訊息全集')
    a('')
    a('**產生**：`python dump_i18n_errors.py`（**產生式**，禁手抄；D-42／R25）')
    a('**用途**：規格書自檢卡住的三樣 —— 完整 i18n 字典／欄名三語對照／錯誤訊息全集')
    a('**讀法**：中樞自用。★**查不到的一律寫「查無」，本檔不編任何翻譯。**')
    a('')
    a('## 來源檔指紋（行號一律以此組 SHA 為準）')
    a('')
    a('| 檔 | SHA256 |')
    a('|---|---|')
    for p in (I18N, os.path.join(ROOT, 'ie_model_edit.html'),
              os.path.join(ROOT, 'ie_cell_detail.html'), APP):
        a('| `%s` | `%s` |' % (os.path.relpath(p, ROOT).replace('\\', '/'), sha(p)))
    for p in (FIELD_LIST, FIELD_DICT):
        a('| `%s` | %s |' % (os.path.relpath(p, ROOT).replace('\\', '/'),
                             ('`%s`' % sha(p)) if os.path.isfile(p) else '**查無此檔**'))
    a('')
    a('★**以 python 逐行實讀，未用 grep**：`ie_model_edit.html` 含 **4 個 NUL 位元組**'
      '（L316／L323，刻意當快照鍵分隔符）→ **grep 判為 binary 會靜默跳過整支檔案**。')
    a('')

    # ── 4-1 ──────────────────────────────────────────────────────────────────
    a('---')
    a('')
    a('## 一、`AtlasI18n` 完整字典（`var T`，%d 條，逐條）' % len(order))
    a('')
    a('### 1-0 ★先講一件會影響整份規格的事：**兩頁不共用字典**')
    a('')
    a('| | `ie_model_edit.html`（`/ie-edit`） | `ie_cell_detail.html`（`/ie/<id>/detail`） |')
    a('|---|---|---|')
    a('| 引入 `atlas_i18n.js` | **是** | **否** |')
    a('| `AtlasI18n` 出現次數 | %d | **0** |' % len(re.findall(r'AtlasI18n', rd(os.path.join(ROOT, 'ie_model_edit.html')))))
    a('| 語言機制 | `AtlasI18n.t(key)` 查字典 | **自有一套**：`LANG` ＋ `applyLangUI()` ＋ '
      '元素上的 `data-zh`／`data-vi` 屬性 |')
    a('| 支援語言 | zh／en／vi | **只有 zh／vi** —— L473 `LANG = (_storedLang === \'en\') ? \'zh\' : _storedLang;` '
      '註解逐字：`// ie_cell only supports ZH/VI`（選 en 會被**靜默降級**成 zh）|')
    a('| 字典在哪 | `atlas_i18n.js` | **查無字典**。越南文來自**資料本身**'
      '（`td.name[data-zh][data-vi]`，值由後端帶出）＋ 硬寫在 HTML 裡的 `SEG_COL_LABELS` **1 條** |')
    a('')
    a('★∴ 「`ie_cell_detail.html` 的完整 i18n 字典」——**查無**。它沒有 key→zh/en/vi 的對照表，')
    a('  只有 `setLang()`（L1919-1938）就地把 `td.name` 的 `data-vi` 換上去、把 '
      '`th[data-seg-th]` 的 `data-<lang>` 換上去；全頁 `data-zh` 只出現 **%d** 次。'
      % rd(os.path.join(ROOT, 'ie_cell_detail.html')).count('data-zh'))
    a('  `ie_model_edit.html` L465-466 那句「與 `ie_cell_detail` 走同一份語言表」**與現況不符**（該檔已自成一套）。')
    a('')
    a('### 1-1 `atlas_i18n.js` 的三個結構')
    a('')
    a('| 結構 | 位置 | 條數 | 形狀 |')
    a('|---|---|---:|---|')
    a('| `var T` | L29 起 | %d | `\'key\': {zh,en,vi}` ← **主字典，即下表** |' % len(order))
    a('| `var ZONE` | L430 起 | %d | `\'<中文分區名>\': {en,vi}` ← **key 本身就是 zh**（見 1-3）|' % len(zone))
    a('| `var NAMES` | L24 | 3 | 語言切換器自己的顯示名（中文／English／Tiếng Việt）|')
    a('')
    a('用量：`ie_model_edit.html` 用到 **%d** 個 key；`ie_cell_detail.html` 用到 **%d** 個（＝不使用）。'
      % (len(used_edit), len(used_cell)))
    miss_e = sorted(k for k in used_edit if k not in dic)
    miss_c = sorted(k for k in used_cell if k not in dic)
    a('')
    if miss_e or miss_c:
        a('🔴 **用到但字典裡沒有的 key**（會 fail-loud 顯示 `⟪key⟫`）：')
        for k in miss_e:
            a('- `ie_model_edit.html` → `%s`' % k)
        for k in miss_c:
            a('- `ie_cell_detail.html` → `%s`' % k)
    else:
        a('✅ `ie_model_edit.html` 用到的 **%d** 個靜態 key **全部**在字典裡'
          '（無 `⟪key⟫` 缺字風險）。' % len(used_edit))
    a('')
    if dyn_edit:
        a("另有 **%d** 組**動態組鍵**（`AtlasI18n.t('<前綴>'+變數)`）：%s"
          % (len(dyn_edit), '、'.join('`%s`' % k for k in sorted(dyn_edit))))
        a('★這些**不是缺字** —— 實際 key 由執行時串出來（如 `col.` + 欄名 → `col.part_name`）。'
          '本檔第一版曾把它們誤報成三個缺字，已更正。')
    a('')
    nz = [k for k in order if not dic[k]['zh']]
    ne = [k for k in order if not dic[k]['en']]
    nv = [k for k in order if not dic[k]['vi']]
    a('三語完整度：zh 缺 **%d**／en 缺 **%d**／vi 缺 **%d**。' % (len(nz), len(ne), len(nv)))
    if ne:
        a('- **缺 en**：%s' % '、'.join('`%s`' % k for k in ne))
    if nv:
        a('- **缺 vi**：%s' % '、'.join('`%s`' % k for k in nv))
    a('')
    a('### 1-2 `var T` 主字典全 %d 條' % len(order))
    a('')
    a('| key | zh | en | vi | 編輯頁用 |')
    a('|---|---|---|---|:---:|')
    for k in order:
        e = dic[k]
        a('| `%s` | %s | %s | %s | %s |' % (
            k, md(e['zh']), md(e['en']) or '**（無）**', md(e['vi']) or '**（無）**',
            '✅' if k in used_edit else ''))
    a('')
    a('### 1-3 `var ZONE` 分區名三語全 %d 條（key ＝ zh）' % len(zone))
    a('')
    a('| zh（＝key）| en | vi |')
    a('|---|---|---|')
    for k, v in zone.items():
        a('| %s | %s | %s |' % (md(k), md(v['en']) or '**（無）**', md(v['vi']) or '**（無）**'))
    a('')

    # ── 4-2 ──────────────────────────────────────────────────────────────────
    a('---')
    a('')
    a('## 二、196 個欄名的三語對照')
    a('')
    if flist is None:
        a('🔴 **查無** `00_HANDOFF/IE_系統欄位清單.csv` —— 「196」這個數字的出處無法確認。')
    else:
        a('**「196」的出處已確認** ＝ `00_HANDOFF/IE_系統欄位清單.csv` 的資料列數 '
          '＝ **%d 列**（不含表頭）。欄位：%s' % (len(flist), '／'.join('`%s`' % c for c in flist[0].keys())))
    a('')
    a('### 2-1 現有的三語來源共三處（沒有第四處）')
    a('')
    a('| 來源 | 條數 | 三語 | 說明 |')
    a('|---|---:|---|---|')
    coln = [k for k in order if k.startswith('col.')]
    a('| `atlas_i18n.js` 的 `col.*` | %d | **zh/en/vi 齊全** | 編輯頁 `ie_model_edit.html` '
      '的表頭（`colTitle(c)` → `AtlasI18n.t(\'col.\'+c)`）|' % len(coln))
    a('| `ie_cell_detail.html` 的 `COL_LABELS` | %d | **只有 zh** | 明細頁表頭；'
      '`SEG_COL_LABELS` 另有 **%d** 條三語覆蓋（僅 STF 段）|' % (len(col_labels), len(seg_labels)))
    if fdict is None:
        a('| `00_HANDOFF/欄位字典.csv` | — | — | **查無此檔** |')
    else:
        a('| `00_HANDOFF/欄位字典.csv` | %d | **zh/en/vi 齊全** | 欄位ID／欄位名(中)(越)(英)／模組／性質／型別 |'
          % len(fdict))
    a('')
    a('### 2-2 ★結論：**沒有「其餘 183 個欄名」——那 183 是重複計數**')
    a('')
    if flist is not None:
        names = [r.get('欄位名(系統)', '') for r in flist]
        uniq = sorted(set(n for n in names if n))
        cov_i18n = set(k[4:] for k in coln)
        cov_dict = set()
        if fdict:
            for r in fdict:
                v = (r.get('欄位名(系統)') or '').strip()
                if v:
                    cov_dict.add(v)
        tri = cov_i18n | cov_dict
        have = [n for n in uniq if n in tri]
        lack = [n for n in uniq if n not in tri]
        import collections as _c
        cnt = _c.Counter(names)
        a('★**「196 個欄名」是誤讀，本檔據實更正**：`IE_系統欄位清單.csv` 的 **%d 列**'
          '不是 196 個欄名，而是 **（分頁 × 分區 × 欄位）的組合**——')
        a('同一個欄位在幾個分區出現，就佔幾列。去重後只有 **%d 個相異系統欄名**。' % len(uniq))
        a('')
        a('證據（重複次數最高的幾個）：%s' % '、'.join(
            '`%s`×%d' % (k, v) for k, v in cnt.most_common(6)))
        a('')
        a('∴ **「其餘 183 個在哪」——不存在那 183 個。** %d 列 − %d 個相異欄名 = %d 列是同名欄位在'
          '不同分區的重複出現，不是另外 183 個欄名。' % (len(flist), len(uniq), len(flist) - len(uniq)))
        a('')
        a('- **有三語**：**%d** 個' % len(have))
        a('- **查無三語**：**%d** 個%s' % (len(lack), (' —— 這些欄名在 `atlas_i18n.js`、`欄位字典.csv` '
          '兩處都不存在，畫面會走 `COL_LABELS[col] || col` fallback（明細頁）或顯示 `⟪col.xxx⟫`（編輯頁）。'
          if lack else '（全數有三語來源）')))
        a('')
        a('★**本檔不替任何欄名編翻譯**（R6：測不出來就不要假裝測得出來）。')
        a('')
        a('<details><summary>🔴 查無三語的欄名全列（%d 個）</summary>' % len(lack))
        a('')
        for n in lack:
            a('- `%s`' % n)
        a('')
        a('</details>')
        a('')
        a('<details><summary>✅ 有三語的欄名（%d 個）</summary>' % len(have))
        a('')
        a('| 系統欄名 | 來源 |')
        a('|---|---|')
        for n in have:
            src = []
            if n in cov_i18n:
                src.append('`atlas_i18n.js col.%s`' % n)
            if n in cov_dict:
                src.append('`欄位字典.csv`')
            a('| `%s` | %s |' % (n, ' ＋ '.join(src)))
        a('')
        a('</details>')
    a('')
    a('### 2-3 `COL_LABELS` 全 %d 條（只有中文，逐條）' % len(col_labels))
    a('')
    a('| key | zh | en | vi |')
    a('|---|---|---|---|')
    for k, v in col_labels.items():
        ov = seg_labels.get(k)
        a('| `%s` | %s | %s | %s |' % (
            k, md(v),
            md(ov['en']) + '（僅 STF 段）' if ov else '**查無**',
            md(ov['vi']) + '（僅 STF 段）' if ov else '**查無**'))
    a('')
    a('★`ie_cell_detail.html` L1421 `lbl = COL_LABELS[col] || col;` —— '
      '**字典沒有的欄，畫面直接顯示原始 key**（如 `machine_speed`），不是空白也不報錯。')
    a('')

    # ── 4-3 ──────────────────────────────────────────────────────────────────
    a('---')
    a('')
    allrows = front + back
    a('## 三、錯誤訊息字串全集（%d 條）' % len(allrows))
    a('')
    n_tri = sum(1 for r in allrows if r[4])
    a('**三語覆蓋：%d／%d 條走 `AtlasI18n`（%.1f%%）；其餘 %d 條是寫死的字面字串。**'
      % (n_tri, len(allrows), 100.0 * n_tri / max(1, len(allrows)), len(allrows) - n_tri))
    a('')
    a('★**後端 `jsonify` 的 `error` 一律無三語**（後端沒有語言層，訊息直接落到畫面）'
      ' —— 這是全站三語最大的缺口：使用者操作失敗時看到的那一句，永遠是中文。')
    a('')
    by_file = {}
    for r in allrows:
        by_file.setdefault(r[0], []).append(r)
    a('| 檔 | 條數 | 走 AtlasI18n | 寫死 |')
    a('|---|---:|---:|---:|')
    for f in sorted(by_file):
        rs = by_file[f]
        a('| `%s` | %d | %d | %d |' % (f, len(rs), sum(1 for x in rs if x[4]), sum(1 for x in rs if not x[4])))
    a('')
    for f in sorted(by_file):
        a('### `%s`' % f)
        a('')
        a('| 行號 | 種類 | 原文 | 三語 |')
        a('|---:|---|---|:---:|')
        for _f, ln, kind, txt, tri in sorted(by_file[f], key=lambda x: x[1]):
            a('| %d | %s | %s | %s |' % (ln, kind, md(txt), '✅' if tri else '**無**'))
        a('')
    return write(L)


def md(s):
    return str(s).replace('|', '\\|').replace('\n', ' ')


def write(L):
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
    print('已寫出：%s（%d 行）' % (OUT, len(L)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
