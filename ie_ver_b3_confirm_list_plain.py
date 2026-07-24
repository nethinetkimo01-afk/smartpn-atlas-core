# -*- coding: utf-8 -*-
"""ie_ver_b3_confirm_list_plain.py — B3 樓面確認清單「**白話版**」（中樞令 2026-07-24 第 5 項②）。

★前置已做：`ie_ver_b3_eolr_derive_probe.py` 實測「系統能不能自己推導這 24 筆」→ **0／24 可推導**
  （四種獨立證據 E1–E4 全部拿不出明確值；E2 的前提已斷言成立＝真的算過，不是沒跑到）。
  → 依中樞令②，改出白話版：**每筆寫明「這是什麼／為何要你確認／選錯會怎樣／建議值」**，
  一頁繁中看完，**交中樞核對後才給 Jim**。

★「選錯會怎樣」不用形容詞，用**這一型自己的數字**：EOLR 直接乘進裁斷需求人數
  （裁斷理論人數 ＝ Σ標準工時 × EOLR ÷ 3600），60 與 120 差一倍 —— 本檔對每一筆**兩個都算給他看**。

★清單含真實鞋型名 → **報告落 repo 外**（`ATLAS_RECON_DIR`），不進 git（入規27）。
★本檔**不替 Jim 做決定**：`建議值` 一律標明「＝系統現在正在用的值」，並附上另一個選項的後果。

用法：
  set ATLAS_RECON_DIR=D:\\smartpn-secrets\\real_db_for_recon
  python ie_ver_b3_confirm_list_plain.py --db <庫路徑>
"""
import argparse
import os
import re
import sqlite3
import sys
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
RECON_DIR = os.environ.get('ATLAS_RECON_DIR') or os.path.join(ROOT, 'real_db_for_recon')
COND = 'actual_operators IS NOT NULL AND actual_operators <> 0'
R1 = re.compile(r'\((\d+)\s*Prs\s*/\s*Ho', re.I)
R2 = re.compile(r'(\d+)\s*Prs\s*/\s*8\s*H', re.I)


def axis_b(name):
    m = R1.search(name or '')
    if m:
        return int(m.group(1)), '標題括號寫「%s Prs / Hour」' % m.group(1)
    m = R2.search(name or '')
    if m:
        v = int(m.group(1))
        if v % 8 == 0:
            return v // 8, '標題寫「%s Prs / 8H」→ 除以 8' % v
    return None, '標題裡找不到每小時產量的寫法'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', required=True)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    out = a.out or os.path.join(RECON_DIR, 'b3_confirm_list_plain_%s.md'
                                % datetime.now().strftime('%Y%m%d'))
    c = sqlite3.connect('file:' + a.db.replace('\\', '/') + '?mode=ro', uri=True)
    c.row_factory = sqlite3.Row

    hdrs = c.execute('SELECT h.id, h.model_name, h.eolr FROM ob_header h '
                     'WHERE h.id IN (SELECT DISTINCT header_id FROM ie_process WHERE ' + COND + ') '
                     'ORDER BY h.id').fetchall()
    items = []
    for h in hdrs:
        b, why = axis_b(h['model_name'])
        col = int(h['eolr']) if h['eolr'] is not None else None
        if b is not None and col is not None and b == col:
            continue
        cut = c.execute('SELECT SUM(standard_time) s FROM ie_process WHERE header_id=? '
                        "AND segment='cutting' AND (flag IS NULL OR flag!='deleted')",
                        (h['id'],)).fetchone()['s'] or 0
        arts = [r['art'] for r in c.execute('SELECT art FROM ob_articles WHERE header_id=? ORDER BY art',
                                            (h['id'],))]
        items.append({'id': h['id'], 'name': h['model_name'], 'col': col, 'title': b, 'why': why,
                      'cut_sum': cut, 'arts': arts,
                      'mp60': round(cut * 60 / 3600.0, 1), 'mp120': round(cut * 120 / 3600.0, 1)})
    c.close()

    os.makedirs(os.path.dirname(out), exist_ok=True)
    L = []
    L.append('# 請您確認：這 %d 個鞋型，一小時做幾雙？（60 還是 120）' % len(items))
    L.append('')
    L.append('產生時間：%s　｜　來源庫：%s' % (datetime.now().strftime('%Y-%m-%d %H:%M'),
                                             os.path.basename(a.db)))
    L.append('')
    L.append('## 這是什麼')
    L.append('')
    L.append('每個鞋型在系統裡都有一個「**一小時做幾雙**」的設定（我們叫它 EOLR，工廠說法是「線速」）。')
    L.append('系統用它算**裁斷需要幾個人**：`裁斷人數 = 這型的總標準工時 × 一小時雙數 ÷ 3600`。')
    L.append('')
    L.append('## 為什麼要麻煩您')
    L.append('')
    L.append('這 %d 個鞋型，**系統裡的設定值**跟**IE 表標題上寫的**兩邊對不起來（或標題沒寫）。' % len(items))
    L.append('我們已經試過**讓系統自己判**：查了每小時產能表、用工時反推、找同一顆 ART 的其他版本、')
    L.append('翻原始表格文字——**四種方法都拿不出可信的答案**（0/%d）。所以只能請您看一眼。' % len(items))
    L.append('')
    L.append('## 選錯會怎樣')
    L.append('')
    L.append('**差一倍。** 60 改成 120，那一型的裁斷需求人數就直接乘 2（下表兩個數字都幫您算好了）。')
    L.append('人數會一路影響到編制表、滿載率、跟報價的比較——**而且不會有任何錯誤訊息**，數字看起來都很正常。')
    L.append('')
    L.append('## 怎麼回答（最省事的方式）')
    L.append('')
    L.append('在最後一欄圈一個：**60** 或 **120**。跟「建議值」一樣的可以直接跳過不用寫。')
    L.append('')
    L.append('| # | 鞋型（IE 表標題）| ART | 系統現在用 | 標題上寫 | 若 60 → 裁斷 | 若 120 → 裁斷 | **建議值** | **建議的理由** | 您的決定 |')
    L.append('|---|---|---|---|---|---|---|---|---|---|')
    for i, it in enumerate(items, 1):
        name = (it['name'] or '')[:60]
        title_txt = it['title'] if it['title'] is not None else '（沒寫）'
        # ★建議理由（中樞裁定 2026-07-24 第 3 項要求）：只講**能舉證的事實**，不替他選。
        if it['title'] is None:
            why = ('標題上沒寫每小時幾雙，只有系統裡這個值可依據；**現在的編制表就是用它算的**，'
                   '改了會動到已經在用的數字')
        else:
            why = ('系統值與標題**對不起來**（標題寫 %s）。建議先維持系統值，因為**現在的編制表'
                   '就是用它算的**；若標題才對，改過來會讓這型的裁斷人數變成 %s 人'
                   % (title_txt, it['mp60'] if it['col'] != 60 else it['mp120']))
        L.append('| %d | %s | %s | **%s** | %s | %s 人 | %s 人 | **%s**（＝系統現在用的）| %s | ☐60　☐120 |'
                 % (i, name, '、'.join(it['arts'][:3]) or '—', it['col'], title_txt,
                    it['mp60'], it['mp120'], it['col'], why))
    L.append('')
    L.append('> ★**建議值 ＝ 系統現在正在用的值**（不是我們推薦哪個對）。您圈了才算數；')
    L.append('> 沒圈的我們就維持現狀不動，並在系統裡標成「待確認」。')
    L.append('')
    L.append('## 給中樞（不用給 Jim）')
    L.append('')
    L.append('- 推導可行性實測：`ie_ver_b3_eolr_derive_probe.py` → **0/%d 可自行推導**。' % len(items))
    L.append('  E1 ob_epph 1/%d 有值但與兩軸不符；E2 裁斷反推 24/24 **算得出**但落在 7.6–23.6，'
             % len(items))
    L.append('  與 60/120 差一個量級 ⇒ 裁斷實際人數與理論式**不同口徑**（此路不通，非未計算）；')
    L.append('  E3 同 ART 旁證 0/%d；E4 原始頁面文字 0/%d。' % (len(items), len(items)))
    L.append('- 本清單**只讀不寫**，未動 `ie_eolr_confirm` 任何一列。')
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(L) + '\n')

    print('需確認筆數：%d' % len(items))
    print('白話版清單已寫到（repo 外）：%s' % out)
    print('★內含真實鞋型名 → 不進 git；交中樞核對後才給 Jim。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
