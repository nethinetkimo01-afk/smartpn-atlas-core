#!/usr/bin/env python3
"""Analyze MP allocation for an ART family: schedule orders vs result table MP.

真實料號/鞋型/人數一律不寫死（入規27）。執行時由環境變數提供：
  SMARTPN_SCHEDULE   進度表 xlsx 路徑（本機，不進 repo）
  SMARTPN_ART_FAMILY 目標 ART 家族，逗號分隔（例：2碼英文+4碼數字，多筆以逗號分隔）
  SMARTPN_ART_PROBE  單一代表性 ART（預設取家族第一筆）
"""
import sys, os, re
from datetime import date

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SCHEDULE = os.environ.get('SMARTPN_SCHEDULE', '')
OUTPUT = os.path.join(os.path.dirname(__file__), 'test_output', 'mp_allocation_analysis.txt')

_ART_RE = re.compile(r'[A-Z]{2}\d{4,6}')
_QTY_RE = re.compile(r'--(\d+)\s*\(')

FAMILY = {a.strip().upper() for a in os.environ.get('SMARTPN_ART_FAMILY', '').split(',') if a.strip()}
PROBE = os.environ.get('SMARTPN_ART_PROBE', '').strip().upper() or (sorted(FAMILY)[0] if FAMILY else '')


def parse_order_cell(val):
    s = str(val or '').strip()
    arts = _ART_RE.findall(s)
    m = _QTY_RE.search(s)
    qty = int(m.group(1)) if m else 0
    if not arts:
        return []
    per = qty // len(arts)
    rem = qty % len(arts)
    return [(a, per + (rem if i == 0 else 0)) for i, a in enumerate(arts)]


def extract_schedule_orders(wb):
    results = {}
    for ws in wb.worksheets:
        title = ws.title.strip()
        orders = {}
        for row in ws.iter_rows(values_only=True):
            for cell in row:
                s = str(cell or '').strip()
                if _ART_RE.search(s) and '--' in s:
                    for art, qty in parse_order_cell(s):
                        orders[art] = orders.get(art, 0) + qty
        if orders:
            results[title] = orders
    return results


def main():
    import database as db
    import openpyxl

    if not FAMILY or not SCHEDULE:
        print('需要 SMARTPN_ART_FAMILY 與 SMARTPN_SCHEDULE 環境變數（真實料號/路徑不寫死於 repo）')
        return 2

    db.init_db()
    conn = db.get_conn()

    lines = []
    lines.append('=== MP 分配邏輯分析報告 ===')
    lines.append(f'生成時間: {date.today()}')
    lines.append('')
    lines.append('--- 問題描述 ---')
    lines.append('ob_epph 存的是整條產線 MP（No.of Operators），')
    lines.append('但結果表（廠務組織編制表）是按各組訂單量比例分配的份額。')
    lines.append('需要 Jim 確認正確的分配公式。')
    lines.append('')

    probe_row = conn.execute(
        '''SELECT a.art, h.eolr, h.season, e.cutting, e.stitching, e.assembly, e.stock
           FROM ob_header h JOIN ob_epph e ON e.header_id=h.id
           JOIN ob_articles a ON a.header_id=h.id
           WHERE a.art=? ORDER BY h.id DESC LIMIT 1''', (PROBE,)
    ).fetchone()

    lines.append('=== 案例：代表性 ART（由 SMARTPN_ART_PROBE 指定） ===')
    if probe_row:
        lines.append(f'ob_epph: ART={probe_row[0]} EOLR={probe_row[1]} Season={probe_row[2]}')
        lines.append(f'  裁斷(Cutting) = {probe_row[3]}')
        lines.append(f'  針車(Stitching) = {probe_row[4]}')
        lines.append(f'  成型(Assembly) = {probe_row[5]}')
        lines.append(f'  大底(Stock) = {probe_row[6]}')
    lines.append('')

    lines.append('--- 進度表訂單分析（目標家族） ---')
    try:
        wb = openpyxl.load_workbook(SCHEDULE, data_only=True, read_only=True)
        schedule = extract_schedule_orders(wb)
        wb.close()

        family_by_sheet = {}
        for sheet, orders in schedule.items():
            fam_orders = {art: qty for art, qty in orders.items() if art in FAMILY}
            if fam_orders:
                family_by_sheet[sheet] = fam_orders

        lines.append('')
        lines.append('各進度表 sheet 的目標家族訂單:')
        total_family = 0
        for sheet, orders in sorted(family_by_sheet.items()):
            subtotal = sum(orders.values())
            total_family += subtotal
            lines.append(f'  {sheet}: {subtotal:,} prs')
            for art, qty in sorted(orders.items()):
                lines.append(f'    {art}: {qty:,}')
        lines.append(f'  總計: {total_family:,} prs')
        lines.append('')

        probe_qty = 0
        for sheet, orders in schedule.items():
            if PROBE in orders:
                probe_qty = orders[PROBE]
                lines.append(f'代表性 ART 所在 sheet: {sheet}')
                break

        lines.append(f'代表性 ART 訂單量: {probe_qty:,} prs')
        if total_family > 0:
            lines.append(f'占家族總量比例: {probe_qty/total_family*100:.1f}%')
        lines.append('')

        if total_family > 0 and probe_row and probe_row[3]:
            full_cut = probe_row[3]
            alloc = full_cut * probe_qty / total_family
            lines.append('--- 假說：按訂單比例分配 ---')
            lines.append('公式: 分配MP = 整條產線MP × (本組訂單 / 總訂單)')
            lines.append(f'裁斷: {full_cut} × ({probe_qty}/{total_family}) = {alloc:.1f}')
            lines.append('比對基準值請對照結果表該組實際值（真值不寫入 repo）。')
            lines.append('')
    except Exception as e:
        lines.append(f'讀取進度表失敗: {e}')

    lines.append('--- 目標家族 ob_epph 一覽 ---')
    rows = conn.execute(
        'SELECT a.art, h.eolr, e.cutting, e.stitching, e.assembly '
        'FROM ob_header h JOIN ob_epph e ON e.header_id=h.id '
        'JOIN ob_articles a ON a.header_id=h.id '
        'WHERE a.art IN ({}) ORDER BY a.art, h.eolr'.format(
            ','.join(['?' for _ in FAMILY])),
        tuple(FAMILY)
    ).fetchall()

    lines.append(f"{'ART':12} {'EOLR':6} {'Cut':>6} {'Stitch':>8} {'Asm':>6}")
    lines.append('-' * 45)
    for r in rows:
        lines.append(f"{r[0]:12} {r[1]:6} {r[2]:>6.1f} {r[3]:>8.1f} {r[4]:>6.1f}")

    lines.append('')
    lines.append('--- mp_mismatch 分析 ---')
    lines.append('所有計算值 > 結果表的案例，原因相同：')
    lines.append('  ob_epph 存的是整條產線人數，結果表是各組分配值。')
    lines.append('')
    lines.append('可能的分配邏輯（等 Jim 確認）：')
    lines.append('  1. 按訂單比例: MP × (本組訂單 / 全部組訂單)')
    lines.append('  2. 按 LEAN 組數平均: MP / N組（固定分配）')
    lines.append('  3. 依 Jim 手工指定（每款每組各自設定）')
    lines.append('')
    lines.append('建議確認:')
    lines.append('  a) 目標家族在各 LEAN 組的訂單比例是否與結果表相符？')
    lines.append('  b) 是否所有款式都用同一公式？')
    lines.append('  c) 確認後修正 analyze_result_table.py 的 MP 計算邏輯。')

    conn.close()

    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print(f'Written to: {OUTPUT}')
    for line in lines:
        print(line)
    return 0


if __name__ == '__main__':
    sys.exit(main())
