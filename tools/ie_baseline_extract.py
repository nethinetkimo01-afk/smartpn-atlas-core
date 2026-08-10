# -*- coding: utf-8 -*-
"""D-2：產 `IE_對帳基準_原始值.csv`（Jim 2026-08-10）。

輸出欄位：分頁 | 分區 | 道序 | 欄位名(系統) | 值

★★**代號化只動兩類文字，數值一格不改**（Jim 原文）：
    · 鞋名 → `MODEL-1`／`MODEL-2`…（來源＝`D:\\smartpn-secrets\\leak_vocab.txt` 279 key）
    · ART  → `ART-01`／`ART-02`…（形狀＝2 碼英文 + 4 碼數字，同 leak gate L1）
  **任何數字（int/float）原樣輸出，一位小數都不改** —— 對帳基準靠的就是數字。
  代號化是穩定映射（同一個真值永遠對到同一個代號），中樞才對得起來。

★英文表頭 → `欄位名(系統)` 的映射**先看證據再對映**（F-162 第 2 條：不編）：
  36 個英文表頭名由 `d2_headers.py` 從六份真檔實際掃出，逐一對映；
  其中 16 個由 `IE_標準格式.csv` 的「來源」欄直接記載（`真檔 <英文名>`），
  其餘為 base 欄，逐一標註出處。**兩處歧義用越文列的欄位置解**，不用猜：
    · `No.of Operators`：裁斷機＝`cut_machine_operators`（標準格式該分區這樣記），
      其餘分區＝`actual_operators`（越文 `Số người thực tế IE sắp đặt`）。
    · 電腦針車有兩個都叫 Machine time 的欄 —— 越文列實得
      idx7 `Thời gian máy`＝`machine_time`、idx8 `Tổng thời gian của máy`＝`total_machine_time`。
"""
import csv
import os
import re
import sys

import openpyxl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import ie_baseline_cover as C     # noqa: E402  複用分頁→分區與表頭偵測（單一表述，D-42）

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '00_HANDOFF', 'IE_對帳基準_原始值.csv')
VOCAB = r'D:\smartpn-secrets\leak_vocab.txt'
ART_RE = re.compile(r'\b[A-Z]{2}\d{4}\b')

# 英文表頭（正規化後）→ 欄位名(系統)。`(zone-conditional)` 的兩項在 `col_of()` 處理。
COLMAP = [
    (r'^seq\.?\s*no\.?$',                      'seq'),
    (r'^operations? name$',                    'process_name'),
    (r'^name of parts$',                       'part_name'),
    (r'^classification material$',             'mat_cat'),
    (r'^no\.of layer$',                        'layers_per_cut'),
    (r'^quantity of parts \(1 prs?\)$',        'qty_per_pair'),
    (r'^standard number of knives',            'cut_per_hour'),
    (r'^cycle time',                           'normal_time'),
    (r'^allowance \(\d+%\)$',                  'allowance_pct'),
    (r'^standard time',                        'standard_time'),
    (r'^target ou[tp]{2}ut',                   'production_target'),
    (r'^operators in theory$',                 'theory_operators'),
    (r'^remarks$',                             'note'),
    (r'^(machines|tool) 所用工具$',              'machine_type'),
    (r'^machine speed$',                       'machine_speed'),
    (r'^cutting machine time$',                'machine_cut_time'),
    (r'^machine productivity',                 'machine_efficiency'),
    (r'^prs/time$',                            'pairs_per_bobbin'),
    (r'^change bobbin time',                   'bobbin_change_time'),
    (r'^manual time$',                         'manual_time'),
    (r'^clamp change-over$',                   'clamp_change_time'),
    (r'^machine time \(sec ?/ ?prs\)$',        'total_machine_time'),   # 越文＝Tổng thời gian
    (r'^machine time$',                        'machine_time'),         # 越文＝Thời gian máy
]


def norm(s):
    return re.sub(r'\s+', ' ', str(s)).strip().lower().replace('）', ')').replace('（', '(')


def col_of(name, zone):
    n = norm(name)
    if n == 'no.of operators':
        # 裁斷機這一欄標準格式記為「裁斷機所需人數」；其餘分區是實際人數。
        return 'cut_machine_operators' if zone == '裁斷機' else 'actual_operators'
    for pat, col in COLMAP:
        if re.match(pat, n):
            return col
    return None


class Masker:
    """鞋名／ART → 穩定代號。**只動文字，數字原樣**。"""

    def __init__(self):
        with open(VOCAB, 'rb') as f:
            raw = f.read().decode('utf-8', 'replace')
        # ★長的先比對：短鞋名是長鞋名的前綴時（真庫確實有這種成對的），
        #   短的先命中會把長的切成「代號 + 殘留字尾」，殘留的那一截就是漏出去的真值。
        # ★★這一行原本舉了一個**真鞋名**當例子，被 data_leak_gate L2 當場擋下
        #   （exit 1，指名本檔）。註解裡的例子和資料一樣會外流 —— 已改成不舉真例。
        self.vocab = sorted((w.strip() for w in raw.splitlines() if w.strip()),
                            key=len, reverse=True)
        self.model, self.art = {}, {}

    def __call__(self, v):
        if v is None:
            return ''
        if isinstance(v, bool):
            return str(v)
        if isinstance(v, (int, float)):
            return v                      # ★數值一格不改
        s = str(v)
        for w in self.vocab:
            if w and w.lower() in s.lower():
                code = self.model.setdefault(w, 'MODEL-%d' % (len(self.model) + 1))
                s = re.sub(re.escape(w), code, s, flags=re.I)

        def art(m):
            return self.art.setdefault(m.group(0), 'ART-%02d' % (len(self.art) + 1))
        return ART_RE.sub(art, s)


def extract(path):
    """回 {(seg, zone): [ {系統欄名: 值}, … ]}，道序即 list 順序（F-119 合併重排）。"""
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    out = {}
    for sn in wb.sheetnames:
        z, known = C.zone_of(sn)
        if not known or z is None:
            continue
        ws = wb[sn]
        hrow, cols, lang = C.header_row(ws)
        if hrow is None:
            continue
        idx = {}
        for name, i in cols.items():
            c = col_of(name, z[1])
            if c and c not in idx:            # 同名重複取最左那欄
                idx[c] = i
        key = idx.get('process_name', idx.get('part_name'))
        if key is None:
            continue
        width = max(idx.values()) + 1
        for row in ws.iter_rows(min_row=hrow + 1, max_col=width, values_only=True):
            if len(row) <= key or row[key] is None or not str(row[key]).strip():
                continue
            rec = {c: (row[i] if i < len(row) else None) for c, i in idx.items()}
            rec.pop('seq', None)              # 序號＝渲染層列序，不落資料欄（中樞 1-3 裁）
            out.setdefault(z, []).append(rec)
    wb.close()
    return out


def score(data):
    """能驗到多少欄 ＝ 有至少一格非空值的 (分區, 欄) 對數。"""
    n = 0
    for z, rows in data.items():
        cols = {c for r in rows for c, v in r.items()
                if v is not None and str(v).strip() != ''}
        n += len(cols)
    return n


def main():
    files = sorted(os.listdir(C.SRC))
    alldata, rank = {}, []
    print('── 步驟①之二：能驗到多少「(分區,欄)」對 ────────────────────────')
    for i, fn in enumerate(files, 1):
        d = extract(os.path.join(C.SRC, fn))
        alldata[i] = d
        s = score(d)
        rows = sum(len(v) for v in d.values())
        print('  檔%d  分區 %2d｜道 %3d｜**可驗欄對 %3d**' % (i, len(d), rows, s))
        rank.append((s, rows, i))
    # ★決勝順序：**可驗欄對 → 道數**。Jim 的判準是「能驗到最多欄」，
    #   欄對打平時再看道數 —— 同一組欄，道數多的可驗的實例多（公式鏈驗得比較穩）。
    #   ★平手不隱藏：打平時把打平的檔一起印出來，不讓「選了哪一份」看起來是唯一解。
    rank.sort(reverse=True)
    best, rows_best, picked = rank[0]
    tied = [i for s, r, i in rank if s == best]
    print('\n★選定：檔 %d（可驗欄對 %d，道 %d）' % (picked, best, rows_best))
    if len(tied) > 1:
        print('  ★可驗欄對打平的有：%s → 以**道數**決勝（%s）'
              % ('、'.join('檔%d' % t for t in sorted(tied)),
                 '、'.join('檔%d=%d道' % (i, r) for s, r, i in rank if s == best)))

    mask = Masker()
    data = alldata[picked]
    # ★★推之前的預掃（同 F-166／F-167 的做法）：詞庫逐 key 掃**原始值**，
    #   先知道要不要代號化。判生死的仍是 `data_leak_gate.py` 的 exit code，預掃只是先看。
    raw_txt = '\n'.join(str(v) for rs in data.values() for r in rs for v in r.values()
                        if isinstance(v, str))
    hit_vocab = [w for w in mask.vocab if w and w.lower() in raw_txt.lower()]
    hit_art = sorted(set(ART_RE.findall(raw_txt)))
    print('  預掃（原始值，詞庫 %d key）：鞋型詞命中 %d、ART 形狀命中 %d'
          % (len(mask.vocab), len(hit_vocab), len(hit_art)))
    n = 0
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['分頁', '分區', '道序', '欄位名(系統)', '值'])
        for (seg, zone), rows in sorted(data.items()):
            for si, rec in enumerate(rows, 1):          # 道序＝1..n，同分區多分頁已合併
                for col in sorted(rec):
                    v = rec[col]
                    if v is None or (isinstance(v, str) and not v.strip()):
                        continue
                    w.writerow([seg, zone, si, col, mask(v)])
                    n += 1
    print('\n✅ 產出 %s' % os.path.basename(OUT))
    print('   資料格 %d｜鞋名代號 %d 個｜ART 代號 %d 個'
          % (n, len(mask.model), len(mask.art)))
    if mask.model:
        print('   鞋名映射：%s' % '、'.join('%s→%s' % (k[:4] + '…', v)
                                        for k, v in mask.model.items()))
    if mask.art:
        print('   ART 映射：%d 個（真值不印）' % len(mask.art))


if __name__ == '__main__':
    main()
