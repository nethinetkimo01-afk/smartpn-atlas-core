# -*- coding: utf-8 -*-
"""Q7 追加：**員工現在能不能手動填完一份 IE 表** —— 真點真打，只量測不修。

以【編輯者帳號 demo_ed】真實登入 → 進 Model 編輯頁 → 逐分區把
`IE_對帳基準_原始值.csv`（檔4）該分區**道1 的值**用鍵盤打進去 → 按【儲存】→
重新載入 → 讀回來，逐分區回報四個數：

    分頁 | 分區 | 應填手填欄數 | 畫面上實際找得到幾欄 | 打得進去幾欄 | 存檔後留住幾欄

★「找不到」與「打得進去」分開算：前者是**畫面上沒有這一欄**，後者是**有欄但輸入框鎖住**，
  兩者原因不同、要修的地方也不同（F-116 的同一條理由：落單的都要指名）。
★**不用 API 灌**：值一律用 Playwright 的鍵盤事件打進輸入框，再點畫面上的【儲存】鈕。
★畫面欄 → 系統欄名：從 **input 的 class 反推**（前端 `SRC_CLASS`／`s-<col>`／`d-<col>`／
  `DER_CLASS`），不靠表頭中文字比對 —— 表頭有群組列，中文字會對錯欄。
★截圖每分區至少一張，存 `D:\\smartpn-secrets\\shots_q7_manualfill\\`，**不進 repo**。

跑法（需先起 5010 沙盤）：
    python tools\\ie_q7_manual_fill_probe.py [model_id] [eolr]
"""
import csv
import io
import json
import os
import re
import sys
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from playwright.sync_api import sync_playwright                  # noqa: E402

BASE = os.environ.get('ATLAS_BASE', 'http://127.0.0.1:5010')
PWD = os.environ.get('ATLAS_DEMO_PW', 'jimdemo2026')
USER = 'demo_ed'
MODEL = sys.argv[1] if len(sys.argv) > 1 else '3'
EOLR = sys.argv[2] if len(sys.argv) > 2 else '60'
SHOTS = r'D:\smartpn-secrets\shots_q7_manualfill'
SYSLIST = os.path.join(ROOT, '00_HANDOFF', 'IE_系統欄位清單.csv')
BASELINE = os.path.join(ROOT, '00_HANDOFF', 'IE_對帳基準_原始值.csv')
SEGS = ['cutting', 'stitching', 'assembly', 'stf']

# input class → 系統欄名。★出處＝前端 `SRC_CLASS`（舊式短名）與
#   `s-<col>`／`d-<col>`／`DER_CLASS`（F-179 後改成從 class 反推的新式）。
SHORT = {'nt': 'normal_time', 'ap': 'allowance_pct', 'ac': 'actual_operators',
         'part': 'part_name', 'cat': 'mat_cat', 'pn': 'process_name',
         'lay': 'layers_per_cut', 'qty': 'qty_per_pair', 'cph': 'cut_per_hour',
         'il': 'interlock_cut', 'eq': 'equipment_type', 'mc': 'machine',
         'mq': 'machine_qty', 'rm': 'remark', 'pnvi': 'process_name_vi',
         'st-out': 'standard_time', 'tg-out': 'production_target',
         'th-out': 'theory_operators'}

# 逐格抓：分區名、第一筆資料列每一格的 input class 與可否輸入。
JS_DUMP = r"""
() => [...document.querySelectorAll('.ztwrap')].map((w, zi) => {
  const tbl = w.querySelector('table');
  if (!tbl) return null;
  const dz = w.querySelector('[data-zone]');
  const rows = [...tbl.querySelectorAll('tbody tr')];
  const cells = [];
  if (rows.length) [...rows[0].children].forEach((td, ci) => {
    const inp = td.querySelector('input,select,textarea');
    if (!inp) return;
    cells.push({ci: ci, cls: inp.className || '',
                ro: !!inp.readOnly, dis: !!inp.disabled,
                val: inp.value == null ? '' : String(inp.value)});
  });
  return {zi: zi, zone: dz ? dz.getAttribute('data-zone') : '',
          nRow: rows.length, cells: cells};
}).filter(Boolean)
"""


def col_of_class(cls):
    """input class → 系統欄名。認不出來回 None（**不猜**）。"""
    for tok in str(cls).split():
        if tok in SHORT:
            return SHORT[tok]
        if tok.startswith('s-'):
            return tok[2:]
        if tok.startswith('d-'):
            return tok[2:]
    return None


def load_syslist():
    by = OrderedDict()
    for r in csv.DictReader(io.open(SYSLIST, encoding='utf-8-sig')):
        by.setdefault((r['分頁'], r['分區']), []).append(r)
    return by


def load_baseline_row1():
    """檔4 每個 (分頁,分區) 的道1 值：{(seg,zone): {欄: 值}}。"""
    out = {}
    for r in csv.DictReader(io.open(BASELINE, encoding='utf-8-sig')):
        if r['道序'] != '1':
            continue
        out.setdefault((r['分頁'], r['分區']), {})[r['欄位名(系統)']] = r['值']
    return out


def login(pg):
    pg.goto(BASE + '/login', wait_until='domcontentloaded')
    pg.locator('#username').fill(USER)
    pg.locator('#password').fill(PWD)
    pg.locator('#btnLogin').click()
    pg.wait_for_url(re.compile(r'/(app|allocation)'), timeout=20000)
    pg.wait_for_load_state('networkidle')


def open_seg(pg, seg):
    pg.goto('%s/ie-edit?model_id=%s&eolr=%s&segment=%s' % (BASE, MODEL, EOLR, seg),
            wait_until='networkidle')
    pg.wait_for_timeout(2200)


def main():
    os.makedirs(SHOTS, exist_ok=True)
    sysby = load_syslist()
    base1 = load_baseline_row1()
    report, walls = [], []

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 1900, 'height': 1400})
        login(pg)
        print('登入：%s（%s）' % (USER, pg.url.replace(BASE, '')))

        for seg in SEGS:
            open_seg(pg, seg)
            zones = pg.evaluate(JS_DUMP)
            print('\n段 %s：畫面上 %d 張分區表' % (seg, len(zones)))
            for z in zones:
                zone = z['zone'] or '(無 data-zone)'
                metas = sysby.get((seg, zone), [])
                manual = [m['欄位名(系統)'] for m in metas
                          if m['性質(手工/公式/下拉/來源)'] == '手工']
                on_screen, editable = {}, {}
                for c in z['cells']:
                    col = col_of_class(c['cls'])
                    if col is None:
                        continue
                    on_screen[col] = c
                    if not c['ro'] and not c['dis']:
                        editable[col] = c
                found = [c for c in manual if c in on_screen]
                can = [c for c in manual if c in editable]
                miss = [c for c in manual if c not in on_screen]
                locked = [c for c in manual if c in on_screen and c not in editable]

                # ── 真打：把檔4 道1 的值用鍵盤打進去 ─────────────────────
                vals = base1.get((seg, zone), {})
                typed = {}
                for col in can:
                    v = vals.get(col)
                    if v is None or str(v).strip() == '':
                        continue
                    # ★`.ztwrap:nth-of-type(n)` **不是**「第 n 個 .ztwrap」——
                    #   `:nth-of-type` 數的是同層同 tag 的序位，與 class 無關。
                    #   實得：每一格都選不到、各等滿 30 秒逾時（cutting 一段就要半小時）。
                    #   ∴ 改用 index-based 的 `.nth(zi)`，並把逾時壓到 4 秒，
                    #   選不到就記成撞牆點，不讓它把整輪拖死。
                    try:
                        loc = (pg.locator('.ztwrap').nth(z['zi'])
                                 .locator('tbody tr').first
                                 .locator('td').nth(editable[col]['ci'])
                                 .locator('input').first)
                        loc.click(timeout=4000)
                        loc.press('Control+a')
                        loc.type(str(v), delay=6)
                        loc.press('Tab')
                        typed[col] = str(v)
                    except Exception as e:
                        walls.append((seg, zone, col, '打字失敗：%s' % repr(e)[:70]))
                report.append(dict(seg=seg, zone=zone, manual=manual, found=found,
                                   can=can, miss=miss, locked=locked, typed=typed,
                                   nRow=z['nRow'], zi=z['zi']))
                print('  分區 %-8s 手填欄 %2d｜畫面找得到 %2d｜打得進去 %2d｜實際打了 %2d｜資料列 %d'
                      % (zone, len(manual), len(found), len(can), len(typed), z['nRow']))
                if miss:
                    print('      ★畫面上沒有這幾欄：%s' % '、'.join(miss))
                if locked:
                    print('      ★有欄但輸入框鎖住：%s' % '、'.join(locked))

            # ── 存檔 ────────────────────────────────────────────────────
            pg.screenshot(path=os.path.join(SHOTS, 'seg_%s_before_save.png' % seg),
                          full_page=True)
            saved = ''
            try:
                pg.locator('#btn-save').click()
                pg.wait_for_timeout(2500)
                saved = 'clicked'
            except Exception as e:
                saved = 'FAIL %s' % repr(e)[:70]
                walls.append((seg, '-', '儲存鈕', saved))
            print('  【儲存】：%s' % saved)
            pg.screenshot(path=os.path.join(SHOTS, 'seg_%s_after_save.png' % seg),
                          full_page=True)

            # ── 重新載入讀回 ─────────────────────────────────────────────
            open_seg(pg, seg)
            after = pg.evaluate(JS_DUMP)
            amap = {}
            for z in after:
                d = {}
                for c in z['cells']:
                    col = col_of_class(c['cls'])
                    if col:
                        d[col] = c['val']
                amap[z['zone'] or '(無 data-zone)'] = d
            for r in report:
                if r['seg'] != seg or 'kept' in r:
                    continue
                back = amap.get(r['zone'], {})
                kept = [c for c, v in r['typed'].items()
                        if str(back.get(c, '')).strip() == str(v).strip()]
                r['kept'] = kept
                r['lost'] = [c for c in r['typed'] if c not in kept]
                print('  分區 %-8s 存檔後留住 %d/%d%s'
                      % (r['zone'], len(kept), len(r['typed']),
                         ('　★掉了：' + '、'.join(r['lost'])) if r['lost'] else ''))
                pg.screenshot(path=os.path.join(SHOTS, 'zone_%s_%s.png' % (seg, r['zone'])),
                              full_page=False)

        b.close()

    out = os.path.join(ROOT, '00_HANDOFF', 'IE_手填實況_逐分區.csv')
    with io.open(out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['分頁', '分區', '應填手填欄數', '畫面上實際找得到幾欄', '打得進去幾欄',
                    '實際打了幾欄', '存檔後留住幾欄', '畫面上沒有的欄', '有欄但鎖住的欄', '畫面資料列數'])
        for r in report:
            w.writerow([r['seg'], r['zone'], len(r['manual']), len(r['found']), len(r['can']),
                        len(r['typed']), len(r.get('kept', [])),
                        '、'.join(r['miss']), '、'.join(r['locked']), r['nRow']])
    print('\n✅ 產出 %s（%d 列）' % (out, len(report)))
    print('截圖：%s' % SHOTS)
    if walls:
        print('\n撞牆點：')
        for x in walls:
            print('   ', x)


if __name__ == '__main__':
    main()
