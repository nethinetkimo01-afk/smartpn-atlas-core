# -*- coding: utf-8 -*-
"""IE 標準輸出（唯一鍵：Model + ART + EOLR）· CHG-20261205-01 / WD-ME129-PACK-01

規格：docs/ie-export-button-spec-v2-20261205.md（#15/#16）
+ docs/ie-export-print-pdf-same-as-excel-ruling-20261212.md（列印／PDF＝Excel 金樣外形）
+ docs/ie-export-print-exact-gold-typography-20261212.md（字體／字級＝金樣逐格；禁自創加大）
+ docs/ie-export-print-layout-polish-20261212.md（直式／金樣格線；字號段已廢）
+ docs/ie-export-per-version-ruling-20261212.md（版本頁必帶眼前 stage_id）
+ docs/ie-export-unique-key-one-pack-20261214.md（唯一值一包；版本＝頁尾淺灰；禁右上黑字版本行）
- 一檔＝一唯一鍵；九頁；禁 tab 尾空白
- 檔名 {鞋型}_{版本}_{審核|未審核}
- 檔內可見審核|未審核；IE master；xlsx 填值不發明公式
- 列印／PDF／Excel 同源：填 `ie-standard-export-template.xlsx`（Jim「標準輸出格式.xlsx」）
- 禁止列印另造三欄直表 HTML 冒充標準
- 列印／PDF：portrait；格線跟金樣；字體／字級逐格跟金樣（標題 28／SUM 14／流程 12）
- 版本名＝頁尾淺灰字（三通道）；禁頁首／右上黑字版本行
- 不冒充舊 /api/ie/export/<header_id>
- tip：ie_process 空時讀 model_ie_process（同 API；不另開端點）
"""
from __future__ import annotations

import io
import re
from html import escape as _esc

import database as db

# #9：tab 名禁尾空白（範本「PREPARE 」→「PREPARE」）
SHEET_ORDER = [
    'SUM C2B',
    'CUTTING',
    'AC',
    'CS',
    'STITCHING',
    'ASSEMBLLY',
    'SUM STOCK',
    'PREPARE',
    'STOCK',
]

AC_ZONES = {'ATOM', 'Laser', 'EMMA', 'YINGHUI', '移印', '轉印'}
CUTTING_MACHINE = {'裁斷機', '裁斷手工'}
CS_ZONE = '電腦針車'
PREPARE_ZONES = {'打粗', '照射', '水洗'}
STOCK_ZONES = {'貼底'}

_PROCESS_SELECT = '''
        id, zone, seq, process_name, part_name, flag, art,
        normal_time, allowance_pct, standard_time, tct,
        actual_operators, machine, cut_per_hour, qty_per_pair,
        layers_per_cut, process_name_vi, process_name_zh, mat_cat,
        equipment_type, interlock_cut,
        post_marking_std, post_marking_ops,
        post_skiving_std, post_skiving_ops,
        post_attach_std, post_attach_ops,
        post_edge_std, post_edge_ops,
        post_heat_std, post_heat_ops,
        post_polish_std, post_polish_ops,
        value_type, is_locked, source_sheet, formula
'''


def _short_shoe(model_name: str) -> str:
    if not model_name:
        return '未命名'
    s = re.sub(r'\s+Target Output.*$', '', model_name, flags=re.I)
    s = re.sub(r'\s{2,}', ' ', s).strip()
    return s or '未命名'


def _safe_filename_part(s: str) -> str:
    s = (s or '').strip()
    s = re.sub(r'[\\/:*?"<>|\r\n\t]+', '-', s)
    s = re.sub(r'\s+', '', s)
    return s or 'X'


def _audit_label(conn, header_id: int, stage_id) -> str:
    """審核＝該版本 manager 已按確認（ie_review.status=approved）；否則未審核。"""
    if not stage_id:
        return '未審核'
    row = conn.execute(
        "SELECT 1 FROM ie_review WHERE header_id=? AND stage_id=? AND status='approved' LIMIT 1",
        (header_id, stage_id),
    ).fetchone()
    return '審核' if row else '未審核'


def _audit_label_model(conn, model_id: int, stage_id, eolr: int, art: str) -> str:
    """Model 路審核：model_ie_stage_approved 或 ie_review.model_stage_id。"""
    if not stage_id:
        return '未審核'
    row = conn.execute(
        '''
        SELECT 1 FROM model_ie_stage_approved
         WHERE model_id=? AND stage_id=? AND eolr=?
           AND (art IS NULL OR art='' OR art=?)
         LIMIT 1
        ''',
        (model_id, stage_id, int(eolr or 0), art or ''),
    ).fetchone()
    if row:
        return '審核'
    row = conn.execute(
        "SELECT 1 FROM ie_review WHERE model_stage_id=? AND status='approved' LIMIT 1",
        (stage_id,),
    ).fetchone()
    return '審核' if row else '未審核'


def _load_process_rows(conn, header_id: int, art: str, stage_id, segment: str):
    stage_filter = ' AND stage_id=?' if stage_id else ''
    params = [header_id, segment, art]
    if stage_id:
        params.append(stage_id)
    # art 過濾：列屬該 ART，或 art 空白（header 共用列）
    rows = conn.execute(
        '''
        SELECT ''' + _PROCESS_SELECT + '''
        FROM ie_process
        WHERE header_id=? AND segment=?
          AND (flag IS NULL OR flag != 'deleted')
          AND (art IS NULL OR art='' OR art=?)
        ''' + stage_filter + '''
        ORDER BY zone, seq ASC, id
        ''',
        params,
    ).fetchall()
    return [dict(r) for r in rows]


def _load_model_process_rows(conn, model_id: int, stage_id, segment: str):
    """tip Model 路：內容在 model_ie_process（無 art 欄；一 Model 版共用）。"""
    if not stage_id:
        return []
    rows = conn.execute(
        '''
        SELECT id, zone, seq, process_name, part_name,
               NULL AS flag, NULL AS art,
               normal_time, allowance_pct, standard_time, NULL AS tct,
               actual_operators, machine, cut_per_hour, qty_per_pair,
               layers_per_cut, process_name_vi, process_name_zh, mat_cat,
               equipment_type, interlock_cut,
               post_marking_std, post_marking_ops,
               post_skiving_std, post_skiving_ops,
               post_attach_std, post_attach_ops,
               post_edge_std, post_edge_ops,
               post_heat_std, post_heat_ops,
               post_polish_std, post_polish_ops,
               NULL AS value_type, NULL AS is_locked,
               NULL AS source_sheet, NULL AS formula
          FROM model_ie_process
         WHERE model_id=? AND segment=? AND stage_id=?
         ORDER BY zone, seq ASC, id
        ''',
        (model_id, segment, stage_id),
    ).fetchall()
    return [dict(r) for r in rows]


def _resolve_model_stage(conn, model_id: int, header_id: int, want_stage):
    """Resolve model_ie_stage row. Accepts model stage id, or ie_stage id (name map)."""
    if want_stage:
        stage_row = conn.execute(
            'SELECT id, stage_name, COALESCE(is_approved,0) AS is_approved '
            'FROM model_ie_stage WHERE id=? AND model_id=?',
            (want_stage, model_id),
        ).fetchone()
        if stage_row:
            return stage_row
        ie_st = conn.execute(
            'SELECT stage_name FROM ie_stage WHERE id=? AND header_id=?',
            (want_stage, header_id),
        ).fetchone()
        if ie_st:
            stage_row = conn.execute(
                'SELECT id, stage_name, COALESCE(is_approved,0) AS is_approved '
                'FROM model_ie_stage WHERE model_id=? AND stage_name=? '
                'ORDER BY id DESC LIMIT 1',
                (model_id, ie_st['stage_name']),
            ).fetchone()
            if stage_row:
                return stage_row
        return None
    sid = db._model_active_stage(conn, model_id)
    if not sid:
        return None
    return conn.execute(
        'SELECT id, stage_name, COALESCE(is_approved,0) AS is_approved '
        'FROM model_ie_stage WHERE id=?',
        (sid,),
    ).fetchone()


def resolve_export_context(
    header_id: int,
    art: str,
    eolr: int | None = None,
    stage_id: int | None = None,
) -> dict:
    """Resolve meta for one unique key. Returns ok/error + fields for filename/header.

    stage_id：版本頁傳眼前版（Jim 2026-12-12 per-version）；缺則用 effective stage。
    tip：若 ie_process 無列且 ART 已掛 model → 走 model_ie_*（同 API）。
    """
    conn = db.get_conn()
    try:
        h = conn.execute('SELECT * FROM ob_header WHERE id=?', (header_id,)).fetchone()
        if not h:
            return {'ok': False, 'error': '鞋型不存在'}
        art = (art or '').strip()
        if not art:
            return {'ok': False, 'error': 'art required'}
        art_ok = conn.execute(
            'SELECT model_id FROM ob_articles WHERE header_id=? AND art=? LIMIT 1',
            (header_id, art),
        ).fetchone()
        if not art_ok:
            return {'ok': False, 'error': f'ART 不屬於此鞋型：{art}'}
        model_id = art_ok['model_id'] if art_ok['model_id'] is not None else None
        use_eolr = int(eolr) if eolr is not None else int(h['eolr'] or 0)
        if use_eolr and int(h['eolr'] or 0) and use_eolr != int(h['eolr']):
            return {'ok': False, 'error': f'EOLR 不符（列={use_eolr}，header={h["eolr"]}）'}
        use_eolr = int(h['eolr'] or use_eolr or 0)

        n_ie = conn.execute(
            'SELECT COUNT(*) FROM ie_process WHERE header_id=?', (header_id,)
        ).fetchone()[0]
        use_model = (n_ie == 0) and (model_id is not None)

        want_stage = int(stage_id) if stage_id else None
        stage_row = None
        source = 'header'
        if use_model:
            source = 'model'
            stage_row = _resolve_model_stage(conn, model_id, header_id, want_stage)
            if want_stage and not stage_row:
                return {'ok': False, 'error': f'版本不屬於此鞋型：{want_stage}'}
            stage_id = stage_row['id'] if stage_row else None
            audit = _audit_label_model(conn, model_id, stage_id, use_eolr, art)
            ct = None
        else:
            if want_stage:
                stage_row = conn.execute(
                    'SELECT id, stage_name, COALESCE(is_approved,0) AS is_approved '
                    'FROM ie_stage WHERE id=? AND header_id=?',
                    (want_stage, header_id),
                ).fetchone()
                if not stage_row:
                    return {'ok': False, 'error': f'版本不屬於此鞋型：{want_stage}'}
                stage_id = want_stage
            else:
                stage_id = db._effective_stage_id(conn, header_id)
                if stage_id:
                    stage_row = conn.execute(
                        'SELECT id, stage_name, COALESCE(is_approved,0) AS is_approved '
                        'FROM ie_stage WHERE id=?',
                        (stage_id,),
                    ).fetchone()
            audit = _audit_label(conn, header_id, stage_id)
            ct_row = conn.execute(
                '''
                SELECT tct FROM ie_process
                WHERE header_id=? AND (art IS NULL OR art='' OR art=?)
                  AND tct IS NOT NULL AND tct > 0
                  AND (flag IS NULL OR flag != 'deleted')
                ''' + (' AND stage_id=?' if stage_id else '') + '''
                ORDER BY id LIMIT 1
                ''',
                ([header_id, art, stage_id] if stage_id else [header_id, art]),
            ).fetchone()
            ct = ct_row['tct'] if ct_row else None

        stage_name = (stage_row['stage_name'] if stage_row else None) or '無版本'
        shoe = _short_shoe(h['model_name'] or '')
        fname = f'{_safe_filename_part(shoe)}_{_safe_filename_part(stage_name)}_{audit}'

        # Jim 2026-12-12 四欄：颜色／楦号手填（model_art_info）；底模＝LC tooling；IE編號＝公式
        model_key = ''
        color = ''
        last_no = ''
        outsole_tooling = ''
        if model_id is not None:
            mk_row = conn.execute(
                'SELECT model_key FROM model WHERE id=?', (model_id,)
            ).fetchone()
            model_key = (mk_row['model_key'] if mk_row else '') or ''
            try:
                info = conn.execute(
                    'SELECT color, last_no FROM model_art_info WHERE model_id=? AND art=?',
                    (model_id, art),
                ).fetchone()
                if info:
                    color = (info['color'] or '') if 'color' in info.keys() else ''
                    last_no = (info['last_no'] or '') if 'last_no' in info.keys() else ''
            except Exception:
                pass
            outsole_tooling = db.lc_outsole_tooling(conn, model_key, art) or ''
        # header 路也可能有 season/material 以外的 category；鞋型資訊手填優先於空
        ie_number = db.compose_ie_number(model_key, art, use_eolr, stage_name)

        return {
            'ok': True,
            'header_id': header_id,
            'art': art,
            'eolr': use_eolr,
            'model_name': h['model_name'] or '',
            'model_key': model_key,
            'shoe': shoe,
            'season': h['season'] or '',
            'material': h['material'] or '',
            'category': (h['category'] if 'category' in h.keys() else '') or '',
            'color': color or '',
            'last_no': last_no or '',
            'outsole_tooling': outsole_tooling or '',
            'ie_number': ie_number,
            'stage_id': stage_id,
            'stage_name': stage_name,
            'audit_status': audit,
            'filename_stem': fname,
            'ct': ct,
            'tt': ct,  # #13 TT＝CT
            'source': source,
            'model_id': model_id,
        }
    finally:
        conn.close()


def build_export_payload(
    header_id: int,
    art: str,
    eolr: int | None = None,
    stage_id: int | None = None,
) -> dict:
    meta = resolve_export_context(header_id, art, eolr, stage_id=stage_id)
    if not meta.get('ok'):
        return meta
    conn = db.get_conn()
    try:
        stage_id = meta['stage_id']
        if meta.get('source') == 'model' and meta.get('model_id'):
            mid = meta['model_id']
            cutting = _load_model_process_rows(conn, mid, stage_id, 'cutting')
            stitching = _load_model_process_rows(conn, mid, stage_id, 'stitching')
            assembly = _load_model_process_rows(conn, mid, stage_id, 'assembly')
            stf = _load_model_process_rows(conn, mid, stage_id, 'stf')
        else:
            cutting = _load_process_rows(conn, header_id, art, stage_id, 'cutting')
            stitching = _load_process_rows(conn, header_id, art, stage_id, 'stitching')
            assembly = _load_process_rows(conn, header_id, art, stage_id, 'assembly')
            stf = _load_process_rows(conn, header_id, art, stage_id, 'stf')

        sheets = {
            'SUM C2B': _sheet_sum_c2b(meta, cutting, stitching, assembly, stf),
            'CUTTING': _sheet_cutting(meta, cutting),
            'AC': _sheet_zone_filter(meta, cutting, AC_ZONES, title='自動化'),
            'CS': _sheet_zone_filter(meta, stitching, {CS_ZONE}, title='电脑針車'),
            'STITCHING': _sheet_zone_exclude(meta, stitching, {CS_ZONE}, title='針車'),
            'ASSEMBLLY': _sheet_generic(meta, assembly, title='成型'),
            'SUM STOCK': _sheet_sum_stock(meta, stf),
            'PREPARE': _sheet_zone_filter(meta, stf, PREPARE_ZONES, title='准备'),
            'STOCK': _sheet_zone_filter(meta, stf, STOCK_ZONES, title='贴底'),
        }
        return {'ok': True, 'meta': meta, 'sheets': sheets}
    finally:
        conn.close()


def _hdr_block(meta: dict) -> list[tuple[str, object]]:
    return [
        ('鞋型名称', meta['shoe']),
        ('版本', meta['stage_name']),
        ('審核狀態', meta['audit_status']),
        ('IE編號', meta.get('ie_number') or ''),
        ('Article', meta['art']),
        ('EOLR', meta['eolr']),
        ('TT(秒/双)', meta.get('tt') if meta.get('tt') is not None else ''),
        ('产量(双/H)', meta['eolr']),
        ('生产季度', meta.get('season') or ''),
        ('鞋型系列', meta.get('category') or ''),
        ('材料类', meta.get('material') or ''),
        ('颜色', meta.get('color') or ''),
        ('楦号', meta.get('last_no') or ''),
        ('底模模号', meta.get('outsole_tooling') or ''),
    ]


def _txt(v) -> str:
    if v is None:
        return ''
    return str(v)


def _num(v):
    if v is None or v == '':
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _sum_ops(rows, zones=None, exclude=None):
    total = 0.0
    any_v = False
    for r in rows:
        z = r.get('zone') or ''
        if zones is not None and z not in zones:
            continue
        if exclude and z in exclude:
            continue
        v = _num(r.get('actual_operators'))
        if v is None:
            continue
        any_v = True
        total += v
    return round(total, 4) if any_v else ''


def _sum_std(rows, zones=None, exclude=None):
    total = 0.0
    any_v = False
    for r in rows:
        z = r.get('zone') or ''
        if zones is not None and z not in zones:
            continue
        if exclude and z in exclude:
            continue
        v = _num(r.get('standard_time'))
        if v is None:
            continue
        any_v = True
        total += v
    return round(total, 4) if any_v else ''


def _template_path():
    """Resolve standard template（repo tip／pack 皆可）。"""
    from pathlib import Path
    here = Path(__file__).resolve()
    candidates = [
        here.parent / 'standards' / 'ie-standard-export-template.xlsx',
        here.parents[1] / 'docs' / 'standards' / 'ie-standard-export-template.xlsx',
        here.parents[1] / 'flask_backend' / 'standards' / 'ie-standard-export-template.xlsx',
    ]
    for p in candidates:
        if p.is_file():
            return str(p)
    return None


def _set_cell(ws, row, col, value):
    from openpyxl.cell.cell import MergedCell
    cell = ws.cell(row, col)
    if isinstance(cell, MergedCell):
        # write into the top-left of the merge that owns this cell
        for mr in ws.merged_cells.ranges:
            if cell.coordinate in mr:
                ws.cell(mr.min_row, mr.min_col).value = value
                return
        return
    cell.value = value


def _clear_block(ws, r1, r2, c1, c2):
    """Clear sample data/formula cells in a detail block (layout labels outside range stay)."""
    from openpyxl.cell.cell import MergedCell
    for r in range(r1, r2 + 1):
        for c in range(c1, c2 + 1):
            cell = ws.cell(r, c)
            if isinstance(cell, MergedCell):
                continue
            cell.value = None


def _shoe_line(meta: dict) -> str:
    return f"Tên hình thể  鞋型名称 :  {meta.get('shoe') or ''}"


def _eolr_line(meta: dict) -> str:
    return f"EOLR : {meta.get('eolr') if meta.get('eolr') is not None else ''}"


def _tt_line(meta: dict) -> str:
    tt = meta.get('tt')
    if tt is None or tt == '':
        return 'TT :  (秒/双 )'
    return f'TT : {tt} (秒/双 )'


def _apply_cutting_post_headers(ws):
    """#14：涂边≠洪毛邊；範本缺印线/画线、打磨、連刀、後製實際 → 加欄。"""
    # R5 group titles
    _set_cell(ws, 5, 22, '涂边\n涂边')  # was 洪毛邊
    # Expand after 热压 (24-25): 印线/画线、打磨、連刀（標時／實際）
    _set_cell(ws, 5, 26, '印线/画线')
    _set_cell(ws, 5, 28, '打磨')
    _set_cell(ws, 5, 30, '連刀')
    for col, label in (
        (26, '標准時間 (秒/双)'),
        (27, '實際\n(人)'),
        (28, '標准時間 (秒/双)'),
        (29, '實際\n(人)'),
        (30, '連刀'),
    ):
        _set_cell(ws, 7, col, label)
    # 後製實際：在各組理論旁加實際欄（#14 系統有則出）
    # 削皮 18-19 → 加 實際於既有結構：用 19 作理論仍可；另在列寫 ops 到新欄困難
    # 實務：削皮/贴补强/涂边/热压 的「理論」欄改接受實際人數（系統 post_*_ops），
    # 標時仍寫 post_*_std；不發明理論公式。
    _set_cell(ws, 6, 19, '實際\n(人)')
    _set_cell(ws, 7, 19, '實際\n(人)')
    _set_cell(ws, 6, 21, '實際\n(人)')
    _set_cell(ws, 7, 21, '實際\n(人)')
    _set_cell(ws, 6, 23, '實際\n(人)')
    _set_cell(ws, 7, 23, '實際\n(人)')
    _set_cell(ws, 6, 25, '實際\n(人)')
    _set_cell(ws, 7, 25, '實際\n(人)')


def _sheet_sum_c2b(meta, cutting, stitching, assembly, stf):
    rows = [
        {'區段': '裁断', '产量(双/H)': meta['eolr'], '人员': _sum_ops(cutting, CUTTING_MACHINE | {'裁斷手工'})},
        {'區段': '电脑针车', '产量(双/H)': meta['eolr'], '人员': _sum_ops(stitching, {CS_ZONE})},
        {'區段': '针车', '产量(双/H)': meta['eolr'], '人员': _sum_ops(stitching, exclude={CS_ZONE, '水蜘蛛'})},
        {'區段': '成型', '产量(双/H)': meta['eolr'], '人员': _sum_ops(assembly, exclude={'水蜘蛛'})},
        {'區段': '大底课', '产量(双/H)': meta['eolr'], '人员': _sum_ops(stf, exclude={'水蜘蛛'})},
    ]
    packing = _sum_ops(cutting, {'包裝', '包装'}) or _sum_ops(assembly, {'包裝', '包装'}) or _sum_ops(stf, {'包裝', '包装'})
    return {
        'title': '生产流程 IE 分析表',
        'header': _hdr_block(meta),
        'columns': ['區段', '产量(双/H)', '人员'],
        'rows': rows,
        'rollup': {
            'cutting_ops': _sum_ops(cutting, CUTTING_MACHINE | {'裁斷手工'}),
            'cs_ops': _sum_ops(stitching, {CS_ZONE}),
            'stitch_ops': _sum_ops(stitching, exclude={CS_ZONE, '水蜘蛛'}),
            'assy_ops': _sum_ops(assembly, exclude={'水蜘蛛'}),
            'stf_ops': _sum_ops(stf, exclude={'水蜘蛛'}),
            'cutting_tct': _sum_std(cutting, CUTTING_MACHINE | {'裁斷手工'} | AC_ZONES),
            'cs_tct': _sum_std(stitching, {CS_ZONE}),
            'stitch_tct': _sum_std(stitching, exclude={CS_ZONE, '水蜘蛛'}),
            'assy_tct': _sum_std(assembly, exclude={'水蜘蛛'}),
            'stf_tct': _sum_std(stf, exclude={'水蜘蛛'}),
            'packing_ops': packing,  # #11 Packing＝包裝
            'prepare_ops': _sum_ops(stf, PREPARE_ZONES),
            'stock_ops': _sum_ops(stf, STOCK_ZONES),
            'prepare_tct': _sum_std(stf, PREPARE_ZONES),
            'stock_tct': _sum_std(stf, STOCK_ZONES),
        },
    }


def _cutting_row(r: dict) -> dict:
    return {
        '材料类别': r.get('mat_cat') or '',
        '序号': r.get('seq') if r.get('seq') is not None else '',
        '部件名称': r.get('part_name') or r.get('process_name') or '',
        '层数': r.get('layers_per_cut') if r.get('layers_per_cut') is not None else '',
        '片数': r.get('qty_per_pair') if r.get('qty_per_pair') is not None else '',
        '刀数/H': r.get('cut_per_hour') if r.get('cut_per_hour') is not None else '',
        '操作時間': r.get('normal_time') if r.get('normal_time') is not None else '',
        '寬放%': r.get('allowance_pct') if r.get('allowance_pct') is not None else '',
        '標時': r.get('standard_time') if r.get('standard_time') is not None else '',
        '理論': '',
        '實際': r.get('actual_operators') if r.get('actual_operators') is not None else '',
        '印线/画线標時': r.get('post_marking_std') if r.get('post_marking_std') is not None else '',
        '印线/画线實際': r.get('post_marking_ops') if r.get('post_marking_ops') is not None else '',
        '削皮標時': r.get('post_skiving_std') if r.get('post_skiving_std') is not None else '',
        '削皮實際': r.get('post_skiving_ops') if r.get('post_skiving_ops') is not None else '',
        '贴补强標時': r.get('post_attach_std') if r.get('post_attach_std') is not None else '',
        '贴补强實際': r.get('post_attach_ops') if r.get('post_attach_ops') is not None else '',
        '涂边標時': r.get('post_edge_std') if r.get('post_edge_std') is not None else '',
        '涂边實際': r.get('post_edge_ops') if r.get('post_edge_ops') is not None else '',
        '热压標時': r.get('post_heat_std') if r.get('post_heat_std') is not None else '',
        '热压實際': r.get('post_heat_ops') if r.get('post_heat_ops') is not None else '',
        '打磨標時': r.get('post_polish_std') if r.get('post_polish_std') is not None else '',
        '打磨實際': r.get('post_polish_ops') if r.get('post_polish_ops') is not None else '',
        '連刀': r.get('interlock_cut') if r.get('interlock_cut') is not None else '',
        '分区': r.get('zone') or '',
    }


def _sheet_cutting(meta, cutting):
    rows = [_cutting_row(r) for r in cutting if (r.get('zone') or '') in CUTTING_MACHINE or (r.get('zone') or '') == '裁斷手工']
    if not rows:
        # IE master：若無裁斷機分區，仍出全部 cutting（除 AC 自動化區）
        rows = [_cutting_row(r) for r in cutting if (r.get('zone') or '') not in AC_ZONES]
    cols = list(rows[0].keys()) if rows else list(_cutting_row({}).keys())
    return {
        'title': '裁斷流程 IE 分析表',
        'header': _hdr_block(meta),
        'columns': cols,
        'rows': rows,
    }


def _generic_row(r: dict) -> dict:
    return {
        '序号': r.get('seq') if r.get('seq') is not None else '',
        '流程名稱': r.get('process_name') or '',
        '部件': r.get('part_name') or '',
        '操作時間': r.get('normal_time') if r.get('normal_time') is not None else '',
        '寬放%': r.get('allowance_pct') if r.get('allowance_pct') is not None else '',
        '標時': r.get('standard_time') if r.get('standard_time') is not None else '',
        '實際': r.get('actual_operators') if r.get('actual_operators') is not None else '',
        '机器名稱': r.get('machine') or r.get('equipment_type') or '',
        '分区': r.get('zone') or '',
    }


def _sheet_zone_filter(meta, rows, zones, title=''):
    data = [_generic_row(r) for r in rows if (r.get('zone') or '') in zones]
    cols = list(data[0].keys()) if data else list(_generic_row({}).keys())
    return {'title': title, 'header': _hdr_block(meta), 'columns': cols, 'rows': data}


def _sheet_zone_exclude(meta, rows, exclude, title=''):
    data = [_generic_row(r) for r in rows if (r.get('zone') or '') not in exclude]
    cols = list(data[0].keys()) if data else list(_generic_row({}).keys())
    return {'title': title, 'header': _hdr_block(meta), 'columns': cols, 'rows': data}


def _sheet_generic(meta, rows, title=''):
    data = [_generic_row(r) for r in rows]
    cols = list(data[0].keys()) if data else list(_generic_row({}).keys())
    return {'title': title, 'header': _hdr_block(meta), 'columns': cols, 'rows': data}


def _sheet_sum_stock(meta, stf):
    return _sheet_generic(meta, stf, title='组底生产流程 IE 分析表')


def _fill_sum_c2b(ws, meta, sheet):
    roll = sheet.get('rollup') or {}
    _set_cell(ws, 5, 11, meta.get('season') or '')
    _set_cell(ws, 5, 18, meta.get('category') or '')  # #7 鞋型系列
    _set_cell(ws, 6, 11, meta.get('shoe') or '')
    _set_cell(ws, 6, 19, meta.get('art') or '')  # #1 一檔一 ART
    _set_cell(ws, 6, 20, None)
    _set_cell(ws, 6, 21, None)
    _set_cell(ws, 7, 11, meta.get('material') or '')
    _set_cell(ws, 7, 18, meta.get('color') or None)  # 颜色 · 鞋型資訊手填
    _set_cell(ws, 8, 11, meta.get('last_no') or None)  # 楦号 · 手填
    _set_cell(ws, 8, 18, meta.get('outsole_tooling') or None)  # 底模＝LC Update Outsole Tooling
    # Jim 2026-12-12：S2＝IE編號（Model+ART+EOLR+版本號）；#16 審核另可見（同列左側）
    _set_cell(ws, 2, 19, meta.get('ie_number') or '')
    _set_cell(ws, 2, 2, meta.get('audit_status') or '')
    eolr = meta.get('eolr')
    for col in (5, 8, 11, 14, 17, 20):
        _set_cell(ws, 11, col, eolr)  # #13 产量＝EOLR
    _set_cell(ws, 12, 5, roll.get('cutting_ops') if roll.get('cutting_ops') != '' else None)
    _set_cell(ws, 12, 8, roll.get('cs_ops') if roll.get('cs_ops') != '' else None)
    _set_cell(ws, 12, 11, roll.get('stitch_ops') if roll.get('stitch_ops') != '' else None)
    _set_cell(ws, 12, 14, roll.get('assy_ops') if roll.get('assy_ops') != '' else None)
    _set_cell(ws, 12, 17, roll.get('stf_ops') if roll.get('stf_ops') != '' else None)
    _set_cell(ws, 14, 5, roll.get('cutting_tct') if roll.get('cutting_tct') != '' else None)
    _set_cell(ws, 14, 8, roll.get('cs_tct') if roll.get('cs_tct') != '' else None)
    _set_cell(ws, 14, 11, roll.get('stitch_tct') if roll.get('stitch_tct') != '' else None)
    _set_cell(ws, 14, 14, roll.get('assy_tct') if roll.get('assy_tct') != '' else None)
    _set_cell(ws, 14, 17, roll.get('stf_tct') if roll.get('stf_tct') != '' else None)
    # #11 Packing；Costing labor＝Labor count（系統無則留空，不發明）
    _set_cell(ws, 21, 6, roll.get('packing_ops') if roll.get('packing_ops') != '' else None)
    _set_cell(ws, 16, 6, meta.get('labor_count') if meta.get('labor_count') not in (None, '') else None)


def _cutting_data_rows(sheet):
    return list(sheet.get('rows') or [])


def _fill_cutting(ws, meta, sheet):
    _set_cell(ws, 3, 2, _shoe_line(meta))
    _set_cell(ws, 3, 10, _eolr_line(meta))
    _set_cell(ws, 3, 18, _tt_line(meta))
    _set_cell(ws, 3, 22, f"{meta.get('audit_status') or ''}")  # #16 可見
    _apply_cutting_post_headers(ws)
    _clear_block(ws, 8, 80, 1, 32)
    rows = _cutting_data_rows(sheet)
    for i, row in enumerate(rows[:70]):
        r = 8 + i
        _set_cell(ws, r, 2, row.get('材料类别') or None)
        _set_cell(ws, r, 5, row.get('序号') if row.get('序号') != '' else None)
        _set_cell(ws, r, 6, row.get('部件名称') or None)
        _set_cell(ws, r, 10, row.get('层数') if row.get('层数') != '' else None)
        _set_cell(ws, r, 11, row.get('片数') if row.get('片数') != '' else None)
        _set_cell(ws, r, 12, row.get('刀数/H') if row.get('刀数/H') != '' else None)
        _set_cell(ws, r, 13, row.get('操作時間') if row.get('操作時間') != '' else None)
        _set_cell(ws, r, 14, row.get('寬放%') if row.get('寬放%') != '' else None)
        _set_cell(ws, r, 15, row.get('標時') if row.get('標時') != '' else None)
        _set_cell(ws, r, 17, row.get('實際') if row.get('實際') != '' else None)
        # 削皮
        _set_cell(ws, r, 18, row.get('削皮標時') if row.get('削皮標時') != '' else None)
        _set_cell(ws, r, 19, row.get('削皮實際') if row.get('削皮實際') != '' else None)
        # 贴补强
        _set_cell(ws, r, 20, row.get('贴补强標時') if row.get('贴补强標時') != '' else None)
        _set_cell(ws, r, 21, row.get('贴补强實際') if row.get('贴补强實際') != '' else None)
        # 涂边（#14；非洪毛邊）
        _set_cell(ws, r, 22, row.get('涂边標時') if row.get('涂边標時') != '' else None)
        _set_cell(ws, r, 23, row.get('涂边實際') if row.get('涂边實際') != '' else None)
        # 热压
        _set_cell(ws, r, 24, row.get('热压標時') if row.get('热压標時') != '' else None)
        _set_cell(ws, r, 25, row.get('热压實際') if row.get('热压實際') != '' else None)
        # #14 加欄
        _set_cell(ws, r, 26, row.get('印线/画线標時') if row.get('印线/画线標時') != '' else None)
        _set_cell(ws, r, 27, row.get('印线/画线實際') if row.get('印线/画线實際') != '' else None)
        _set_cell(ws, r, 28, row.get('打磨標時') if row.get('打磨標時') != '' else None)
        _set_cell(ws, r, 29, row.get('打磨實際') if row.get('打磨實際') != '' else None)
        _set_cell(ws, r, 30, row.get('連刀') if row.get('連刀') != '' else None)


def _fill_ac(ws, meta, sheet):
    _set_cell(ws, 3, 2, _shoe_line(meta))
    _set_cell(ws, 3, 8, _eolr_line(meta))
    _set_cell(ws, 3, 14, _tt_line(meta))
    _set_cell(ws, 3, 18, meta.get('audit_status') or '')
    _clear_block(ws, 7, 40, 1, 20)
    for i, row in enumerate(sheet.get('rows') or []):
        r = 7 + i
        # AC 用 generic 列：材料缺則空；序號／部件／操作／寬放／標時／實際／機器
        _set_cell(ws, r, 4, row.get('序号') if row.get('序号') != '' else None)
        _set_cell(ws, r, 5, row.get('部件') or row.get('流程名稱') or None)
        _set_cell(ws, r, 10, row.get('操作時間') if row.get('操作時間') != '' else None)
        _set_cell(ws, r, 11, row.get('寬放%') if row.get('寬放%') != '' else None)
        _set_cell(ws, r, 12, row.get('標時') if row.get('標時') != '' else None)
        _set_cell(ws, r, 15, row.get('實際') if row.get('實際') != '' else None)
        _set_cell(ws, r, 16, row.get('机器名稱') or row.get('分区') or None)


def _fill_cs(ws, meta, sheet):
    _set_cell(ws, 3, 2, _shoe_line(meta))
    _set_cell(ws, 3, 8, _eolr_line(meta))
    _set_cell(ws, 3, 14, _tt_line(meta))
    _set_cell(ws, 3, 18, meta.get('audit_status') or '')
    _clear_block(ws, 9, 40, 1, 19)
    for i, row in enumerate(sheet.get('rows') or []):
        r = 9 + i
        _set_cell(ws, r, 2, row.get('序号') if row.get('序号') != '' else None)
        _set_cell(ws, r, 3, row.get('流程名稱') or None)
        _set_cell(ws, r, 13, row.get('操作時間') if row.get('操作時間') != '' else None)
        _set_cell(ws, r, 14, row.get('寬放%') if row.get('寬放%') != '' else None)
        _set_cell(ws, r, 15, row.get('標時') if row.get('標時') != '' else None)
        _set_cell(ws, r, 18, row.get('實際') if row.get('實際') != '' else None)


def _fill_generic_process(ws, meta, sheet, data_start_row, nt_col=9, allow_col=10, std_col=11, act_col=14, mach_col=15):
    _set_cell(ws, 3, 2, _shoe_line(meta))
    # EOLR / TT cell positions vary slightly; callers set before or we try common
    _clear_block(ws, data_start_row, data_start_row + 80, 1, 21)
    for i, row in enumerate(sheet.get('rows') or []):
        r = data_start_row + i
        _set_cell(ws, r, 2, row.get('序号') if row.get('序号') != '' else None)
        _set_cell(ws, r, 3, row.get('流程名稱') or row.get('部件') or None)
        _set_cell(ws, r, nt_col, row.get('操作時間') if row.get('操作時間') != '' else None)
        _set_cell(ws, r, allow_col, row.get('寬放%') if row.get('寬放%') != '' else None)
        _set_cell(ws, r, std_col, row.get('標時') if row.get('標時') != '' else None)
        _set_cell(ws, r, act_col, row.get('實際') if row.get('實際') != '' else None)
        _set_cell(ws, r, mach_col, row.get('机器名稱') or None)


def _fill_stitching(ws, meta, sheet):
    _set_cell(ws, 3, 2, _shoe_line(meta))
    _set_cell(ws, 3, 9, _eolr_line(meta))
    _set_cell(ws, 3, 15, _tt_line(meta))
    _set_cell(ws, 3, 18, meta.get('audit_status') or '')
    _fill_generic_process(ws, meta, sheet, 8)


def _fill_assembly(ws, meta, sheet):
    _set_cell(ws, 3, 2, _shoe_line(meta))
    _set_cell(ws, 3, 9, _eolr_line(meta))
    _set_cell(ws, 3, 15, _tt_line(meta))
    _set_cell(ws, 3, 18, meta.get('audit_status') or '')
    _fill_generic_process(ws, meta, sheet, 8)


def _fill_prepare(ws, meta, sheet):
    _set_cell(ws, 3, 2, _shoe_line(meta))
    _set_cell(ws, 3, 9, _eolr_line(meta))
    _set_cell(ws, 3, 15, _tt_line(meta))
    _set_cell(ws, 3, 18, meta.get('audit_status') or '')
    _clear_block(ws, 7, 50, 1, 21)
    # zone group headers + rows
    rows = sheet.get('rows') or []
    r = 7
    last_zone = None
    for row in rows:
        zone = row.get('分区') or ''
        if zone and zone != last_zone:
            _set_cell(ws, r, 2, zone)
            r += 1
            last_zone = zone
        _set_cell(ws, r, 2, row.get('序号') if row.get('序号') != '' else None)
        _set_cell(ws, r, 3, row.get('流程名稱') or None)
        _set_cell(ws, r, 8, row.get('操作時間') if row.get('操作時間') != '' else None)
        _set_cell(ws, r, 9, row.get('寬放%') if row.get('寬放%') != '' else None)
        _set_cell(ws, r, 10, row.get('標時') if row.get('標時') != '' else None)
        _set_cell(ws, r, 13, row.get('實際') if row.get('實際') != '' else None)
        _set_cell(ws, r, 14, row.get('机器名稱') or None)
        r += 1


def _fill_stock(ws, meta, sheet):
    _set_cell(ws, 3, 2, _shoe_line(meta))
    _set_cell(ws, 3, 8, _eolr_line(meta))
    _set_cell(ws, 3, 13, _tt_line(meta))
    _set_cell(ws, 3, 16, meta.get('audit_status') or '')
    _clear_block(ws, 7, 50, 1, 19)
    for i, row in enumerate(sheet.get('rows') or []):
        r = 8 + i
        _set_cell(ws, r, 2, row.get('序号') if row.get('序号') != '' else None)
        _set_cell(ws, r, 3, row.get('流程名稱') or None)
        _set_cell(ws, r, 7, row.get('操作時間') if row.get('操作時間') != '' else None)
        _set_cell(ws, r, 8, row.get('寬放%') if row.get('寬放%') != '' else None)
        _set_cell(ws, r, 9, row.get('標時') if row.get('標時') != '' else None)
        _set_cell(ws, r, 12, row.get('實際') if row.get('實際') != '' else None)
        _set_cell(ws, r, 13, row.get('机器名稱') or None)


def _fill_sum_stock_full(ws, meta, c2b_sheet):
    roll = (c2b_sheet or {}).get('rollup') or {}
    _set_cell(ws, 5, 10, meta.get('season') or '')
    _set_cell(ws, 5, 17, meta.get('category') or '')
    _set_cell(ws, 6, 10, meta.get('shoe') or '')
    _set_cell(ws, 6, 17, meta.get('art') or '')
    _set_cell(ws, 6, 18, None)
    _set_cell(ws, 6, 19, None)
    _set_cell(ws, 7, 10, meta.get('material') or '')
    _set_cell(ws, 7, 17, meta.get('color') or None)
    _set_cell(ws, 8, 10, meta.get('last_no') or None)
    _set_cell(ws, 8, 17, meta.get('outsole_tooling') or None)
    _set_cell(ws, 2, 18, meta.get('ie_number') or '')
    _set_cell(ws, 2, 2, meta.get('audit_status') or '')
    eolr = meta.get('eolr')
    for col in (6, 9, 12, 15, 18):
        _set_cell(ws, 11, col, eolr)
    _set_cell(ws, 12, 6, roll.get('prepare_ops') if roll.get('prepare_ops') != '' else None)
    # 水洗／照射 split not always available — leave blank if only prepare aggregate
    _set_cell(ws, 12, 15, roll.get('stock_ops') if roll.get('stock_ops') != '' else None)
    _set_cell(ws, 14, 6, roll.get('prepare_tct') if roll.get('prepare_tct') != '' else None)
    _set_cell(ws, 14, 15, roll.get('stock_tct') if roll.get('stock_tct') != '' else None)


def _version_footer_text(meta: dict) -> str:
    """Jim 2026-12-14：版本＝頁尾淺灰字（非右上黑字版本行）。"""
    name = _txt(meta.get('stage_name') or '')
    return f'版本：{name}' if name else '版本：'


def _apply_version_footer(wb, meta: dict) -> None:
    """Excel 各頁 odd/even Footer 置中淺灰版本字；不寫進右上格。"""
    text = _version_footer_text(meta)
    for name in list(wb.sheetnames):
        ws = wb[name]
        for footer in (ws.oddFooter, ws.evenFooter):
            footer.center.text = text
            footer.center.size = 8
            footer.center.color = '999999'


def _build_filled_workbook(payload: dict):
    """同源金樣殼：複製 `ie-standard-export-template.xlsx` 再填值（#9／#14／#16）。

    金樣原名：Jim「標準輸出格式.xlsx」→ `docs/standards/ie-standard-export-template.xlsx`
    （runtime：`flask_backend/standards/ie-standard-export-template.xlsx`）。
    Excel／列印／PDF 皆由此 workbook 出發，禁止另造三欄直表。
    """
    from openpyxl import Workbook, load_workbook

    meta = payload['meta']
    sheets = payload['sheets']
    tpl = _template_path()
    if not tpl:
        wb = Workbook()
        wb.remove(wb.active)
        for name in SHEET_ORDER:
            ws = wb.create_sheet(name)
            ws.append([sheets[name].get('title') or name])
            for label, val in sheets[name]['header']:
                # 版本不進頁首黑字列；改走頁尾淺灰（_apply_version_footer）
                if label == '版本':
                    continue
                ws.append([label, val])
            ws.append(sheets[name]['columns'])
            for row in sheets[name]['rows']:
                ws.append([row.get(c, '') for c in sheets[name]['columns']])
        _apply_version_footer(wb, meta)
        return wb

    wb = load_workbook(tpl)
    if 'PREPARE ' in wb.sheetnames:
        ws = wb['PREPARE ']
        ws.title = 'PREPARE'
    missing = [n for n in SHEET_ORDER if n not in wb.sheetnames]
    if missing:
        raise RuntimeError(f'template missing sheets: {missing}')

    _fill_sum_c2b(wb['SUM C2B'], meta, sheets['SUM C2B'])
    _fill_cutting(wb['CUTTING'], meta, sheets['CUTTING'])
    _fill_ac(wb['AC'], meta, sheets['AC'])
    _fill_cs(wb['CS'], meta, sheets['CS'])
    _fill_stitching(wb['STITCHING'], meta, sheets['STITCHING'])
    _fill_assembly(wb['ASSEMBLLY'], meta, sheets['ASSEMBLLY'])
    _fill_sum_stock_full(wb['SUM STOCK'], meta, sheets['SUM C2B'])
    _fill_prepare(wb['PREPARE'], meta, sheets['PREPARE'])
    _fill_stock(wb['STOCK'], meta, sheets['STOCK'])

    for i, name in enumerate(SHEET_ORDER):
        wb.move_sheet(name, offset=i - wb.sheetnames.index(name))
    _apply_version_footer(wb, meta)
    return wb


def build_xlsx_bytes(payload: dict) -> bytes:
    """依標準範本外形填值（表數／表名／欄序）；#9 去 PREPARE 尾空白；不發明公式。"""
    wb = _build_filled_workbook(payload)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _display_cell_value(value) -> str:
    """Print/PDF 顯示值：已填值照出；殘留公式不發明計算結果（空白）。"""
    if value is None:
        return ''
    if isinstance(value, bool):
        return 'TRUE' if value else 'FALSE'
    if isinstance(value, (int, float)):
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)
    s = str(value).strip()
    if s.startswith('='):
        return ''
    return s


def _sheet_render_bounds(name: str, sheet: dict, ws) -> tuple[int, int]:
    """列印／PDF 裁切範圍：金樣外形＋本檔資料列；避開範本殘列。"""
    n_rows = len(sheet.get('rows') or [])
    if name in ('SUM C2B', 'SUM STOCK'):
        max_row = 28
        max_col = 22
    elif name == 'CUTTING':
        max_row = max(12, 8 + n_rows + 1)
        max_col = 32
    elif name in ('AC', 'CS'):
        max_row = max(12, 9 + n_rows + 1)
        max_col = 20
    elif name in ('STITCHING', 'ASSEMBLLY'):
        max_row = max(12, 8 + n_rows + 1)
        max_col = 20
    elif name == 'PREPARE':
        max_row = max(12, 7 + n_rows * 2 + 2)
        max_col = 18
    else:  # STOCK
        max_row = max(12, 8 + n_rows + 1)
        max_col = 18
    max_row = min(max_row, ws.max_row or max_row)
    max_col = min(max_col, ws.max_column or max_col)
    return max_row, max_col


def _merge_span_maps(ws, max_row: int, max_col: int):
    """回傳 top-left → (rowspan, colspan)，以及被 merge 覆蓋而應跳過的格子。"""
    spans = {}
    skip = set()
    for mr in ws.merged_cells.ranges:
        r1, c1, r2, c2 = mr.min_row, mr.min_col, mr.max_row, mr.max_col
        if r1 > max_row or c1 > max_col:
            continue
        r2 = min(r2, max_row)
        c2 = min(c2, max_col)
        rs = r2 - r1 + 1
        cs = c2 - c1 + 1
        if rs <= 1 and cs <= 1:
            continue
        spans[(r1, c1)] = (rs, cs)
        for r in range(r1, r2 + 1):
            for c in range(c1, c2 + 1):
                if (r, c) != (r1, c1):
                    skip.add((r, c))
    return spans, skip


_BORDER_WIDTH = {
    'hair': '0.5px',
    'thin': '1px',
    'medium': '1.5px',
    'thick': '2px',
    'double': '3px',
}

# Excel 欄寬（字元寬）→ CSS：約 1 字寬 ≈ 7px（Arial 預設）
_EXCEL_COL_PX = 7.0


def _border_side_css(side) -> str | None:
    """openpyxl BorderSide → CSS border value；無 style＝不畫線。"""
    if side is None or not getattr(side, 'style', None):
        return None
    style = side.style
    width = _BORDER_WIDTH.get(style, '1px')
    if style in ('dotted', 'dashDot', 'dashDotDot'):
        line = 'dotted'
    elif style in ('dashed', 'mediumDashed', 'slantDashDot'):
        line = 'dashed'
    elif style == 'double':
        line = 'double'
    else:
        line = 'solid'
    return f'{width} {line} #222'


def _pick_border_side(sides):
    for side in sides:
        if side is not None and getattr(side, 'style', None):
            return side
    return None


def _outer_border_sides(ws, r: int, c: int, rs: int = 1, cs: int = 1):
    """金樣必要線：merge／單格外框四邊（跟 Excel cell border，禁全表 GRID）。"""
    top = _pick_border_side(ws.cell(r, cc).border.top for cc in range(c, c + cs))
    bottom = _pick_border_side(
        ws.cell(r + rs - 1, cc).border.bottom for cc in range(c, c + cs)
    )
    left = _pick_border_side(ws.cell(rr, c).border.left for rr in range(r, r + rs))
    right = _pick_border_side(
        ws.cell(rr, c + cs - 1).border.right for rr in range(r, r + rs)
    )
    return {'top': top, 'right': right, 'bottom': bottom, 'left': left}


def _font_family_css(name: str | None) -> str:
    """金樣主字＝Arial；零星宋体照出；CJK 後備不覆寫字級。

    單引號包字名：style=\"...\" 內禁再嵌雙引號，否則瀏覽器截斷字級。
    """
    n = (name or '').strip()
    low = n.lower()
    if n and ('宋' in n or low in ('simsun', 'nsimsun', 'stsong')):
        return "SimSun,'宋体',Arial,sans-serif"
    return "Arial,'Helvetica Neue',Helvetica,'Microsoft YaHei',sans-serif"


def _rgb_css(color) -> str | None:
    """openpyxl Color → #RRGGBB；theme／缺值略過（跟 Excel 預設黑／白）。"""
    if color is None:
        return None
    rgb = getattr(color, 'rgb', None)
    if not rgb or not isinstance(rgb, str):
        return None
    # openpyxl 常見 AARRGGBB
    if len(rgb) == 8 and rgb.upper().startswith('FF'):
        rgb = rgb[2:]
    if len(rgb) != 6:
        return None
    return f'#{rgb.upper()}'


def _default_body_pt(sheet_name: str) -> float:
    """金樣缺字級時後備：SUM 系 14pt；流程表 12pt（禁自創加大）。"""
    if sheet_name in ('SUM C2B', 'SUM STOCK'):
        return 14.0
    return 12.0


def _cell_font_size_pt(cell, sheet_name: str) -> float:
    size = getattr(cell.font, 'size', None) if cell.font else None
    try:
        if size is not None:
            return float(size)
    except (TypeError, ValueError):
        pass
    return _default_body_pt(sheet_name)


def _col_width_css(ws, col_idx: int) -> str:
    from openpyxl.utils import get_column_letter

    letter = get_column_letter(col_idx)
    dim = ws.column_dimensions.get(letter)
    width = dim.width if dim and dim.width is not None else 8.43
    px = max(8, round(float(width) * _EXCEL_COL_PX))
    return f'{px}px'


def _row_height_css(ws, row_idx: int) -> str | None:
    dim = ws.row_dimensions.get(row_idx)
    if dim is None or dim.height is None:
        return None
    return f'{float(dim.height)}pt'


def _cell_style_css(ws, r: int, c: int, rs: int = 1, cs: int = 1, sheet_name: str = '') -> str:
    """金樣逐格：邊框＋字體／字級／粗體／對齊／字色（禁 CSS 一律加大覆寫）。"""
    cell = ws.cell(r, c)
    parts = []
    sides = _outer_border_sides(ws, r, c, rs, cs)
    for name in ('top', 'right', 'bottom', 'left'):
        css = _border_side_css(sides[name])
        if css:
            parts.append(f'border-{name}:{css}')

    f = cell.font
    parts.append(f'font-family:{_font_family_css(getattr(f, "name", None) if f else None)}')
    pt = _cell_font_size_pt(cell, sheet_name)
    parts.append(f'font-size:{pt:g}pt')
    if f and f.bold:
        parts.append('font-weight:700')
    else:
        parts.append('font-weight:400')
    fg = _rgb_css(getattr(f, 'color', None) if f else None)
    if fg and fg.upper() not in ('#000000', '#000'):
        parts.append(f'color:{fg}')

    a = cell.alignment
    h = getattr(a, 'horizontal', None) if a else None
    if h in ('left', 'center', 'right', 'justify'):
        parts.append(f'text-align:{h}')
    v = getattr(a, 'vertical', None) if a else None
    if v == 'center':
        parts.append('vertical-align:middle')
    elif v in ('top', 'bottom'):
        parts.append(f'vertical-align:{v}')

    return f' style="{";".join(parts)}"'


def _sheet_to_html_table(ws, name: str, sheet: dict) -> str:
    max_row, max_col = _sheet_render_bounds(name, sheet, ws)
    spans, skip = _merge_span_maps(ws, max_row, max_col)
    parts = ['<table class="shell"><colgroup>']
    for c in range(1, max_col + 1):
        parts.append(f'<col style="width:{_col_width_css(ws, c)}">')
    parts.append('</colgroup>')
    for r in range(1, max_row + 1):
        rh = _row_height_css(ws, r)
        tr_attr = f' style="height:{rh}"' if rh else ''
        parts.append(f'<tr{tr_attr}>')
        for c in range(1, max_col + 1):
            if (r, c) in skip:
                continue
            rs, cs = spans.get((r, c), (1, 1))
            text = _display_cell_value(ws.cell(r, c).value)
            attrs = []
            if rs > 1:
                attrs.append(f'rowspan="{rs}"')
            if cs > 1:
                attrs.append(f'colspan="{cs}"')
            attr = (' ' + ' '.join(attrs)) if attrs else ''
            style_attr = _cell_style_css(ws, r, c, rs, cs, sheet_name=name)
            parts.append(f'<td{attr}{style_attr}>{_esc(text)}</td>')
        parts.append('</tr>')
    parts.append('</table>')
    return ''.join(parts)


def build_print_html(payload: dict) -> str:
    """列印＝金樣外形（填好的 workbook 格子＋merge），禁三欄直表另殼。

    HARD：字體／字級／欄寬／列高／對齊／邊框＝金樣逐格；禁自創加大字。
    """
    meta = payload['meta']
    wb = _build_filled_workbook(payload)
    parts = [
        '<!DOCTYPE html><html lang="zh-TW"><head><meta charset="UTF-8">',
        f'<title>{_esc(_txt(meta["filename_stem"]))}</title>',
        '<style>',
        # 金樣：Arial；字級由 td inline（28／16／14／12）決定，禁一律加大
        'body{font-family:Arial,"Helvetica Neue",Helvetica,"Microsoft YaHei",sans-serif;'
        'font-size:12pt;color:#111;margin:12px;line-height:1.25}',
        'h1.chrome{font-family:Arial,sans-serif;font-size:12pt;font-weight:700;margin:0 0 6px}',
        'h2.chrome{font-family:Arial,sans-serif;font-size:12pt;font-weight:700;'
        'margin:16px 0 6px;border-bottom:1px solid #333;page-break-before:always}',
        'h2.chrome:first-of-type{page-break-before:avoid}',
        '.meta.chrome{font-size:10pt;margin:0 0 8px;color:#333}',
        'table.shell{border-collapse:collapse;width:100%;margin:6px 0 14px;table-layout:fixed}',
        # 預設無格線／無字級；必要線＋字級由 td inline（跟金樣）畫上
        'table.shell td{border:none;padding:1px 2px;vertical-align:middle;'
        'word-wrap:break-word;white-space:pre-wrap;line-height:1.2}',
        '.audit{font-weight:700;color:#0a5}',
        '.note.chrome{font-size:9pt;color:#555;margin-top:8px}',
        # Jim 2026-12-14：版本＝頁尾淺灰；禁右上／頁首黑字版本行
        '.ver-footer{font-size:9pt;color:#999;margin:18px 0 0;text-align:center}',
        '@media print{.noprint{display:none} h2.chrome{page-break-before:always} body{margin:0}'
        ' .ver-footer{position:fixed;bottom:6mm;left:0;right:0}}',
        '@page{size:A4 portrait;margin:10mm}',
        '</style></head><body>',
        '<div class="noprint"><button onclick="window.print()">列印</button>',
        '<span style="margin-left:12px;color:#555">版面＝標準輸出格式.xlsx（金樣）· 直式 · 字級＝金樣逐格</span></div>',
        f'<h1 class="chrome">{_esc(_txt(meta["shoe"]))} · '
        f'<span class="audit">{_esc(_txt(meta["audit_status"]))}</span></h1>',
        f'<div class="meta chrome">IE編號：{_esc(_txt(meta.get("ie_number") or ""))}　'
        f'颜色：{_esc(_txt(meta.get("color") or ""))}　'
        f'楦号：{_esc(_txt(meta.get("last_no") or ""))}　'
        f'底模模号：{_esc(_txt(meta.get("outsole_tooling") or ""))}</div>',
    ]
    for name in SHEET_ORDER:
        sheet = payload['sheets'][name]
        parts.append(f'<h2 class="chrome">{_esc(_txt(name))}</h2>')
        parts.append(_sheet_to_html_table(wb[name], name, sheet))
    parts.append(
        f'<div class="note chrome">狀態：{_esc(_txt(meta["audit_status"]))}　'
        f'外形金樣：標準輸出格式.xlsx → ie-standard-export-template.xlsx</div>'
    )
    parts.append(
        f'<div class="ver-footer">{_esc(_version_footer_text(meta))}</div>'
    )
    parts.append('</body></html>')
    return ''.join(parts)


def _register_pdf_font():
    """金樣字族＝Arial；缺字形時退 CJK 後備（字級仍跟金樣逐格）。"""
    import os
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    candidates = (
        ('C:/Windows/Fonts/arial.ttf', 'ArialGold', None),
        ('C:/Windows/Fonts/ARIAL.TTF', 'ArialGold', None),
        ('/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf', 'ArialGold', None),
        ('C:/Windows/Fonts/msyh.ttc', 'MicrosoftYaHei', 0),
        ('C:/Windows/Fonts/simsun.ttc', 'SimSun', 0),
        ('/usr/share/fonts/truetype/wqy/wqy-microhei.ttc', 'WQYMicroHei', 0),
        ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 'DejaVuSans', None),
    )
    for path, name, sub in candidates:
        if not os.path.exists(path):
            continue
        try:
            if sub is None:
                pdfmetrics.registerFont(TTFont(name, path))
            else:
                pdfmetrics.registerFont(TTFont(name, path, subfontIndex=sub))
            return name
        except Exception:
            continue
    try:
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont
        pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
        return 'STSong-Light'
    except Exception:
        return 'Helvetica'


_PDF_BORDER_PT = {
    'hair': 0.4,
    'thin': 0.7,
    'medium': 1.1,
    'thick': 1.6,
    'double': 1.6,
}


def _pdf_border_weight(side) -> float | None:
    if side is None or not getattr(side, 'style', None):
        return None
    return _PDF_BORDER_PT.get(side.style, 0.7)


def _sheet_to_pdf_table(ws, name: str, sheet: dict, font_name: str, styles_by_pt: dict, Paragraph):
    """同源金樣格子 → reportlab Table（含 SPAN＝merge；格線／字級跟金樣）。"""
    from reportlab.platypus import Table, TableStyle
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from openpyxl.utils import get_column_letter

    max_row, max_col = _sheet_render_bounds(name, sheet, ws)
    spans, skip = _merge_span_maps(ws, max_row, max_col)
    data = []
    font_sizes = []  # parallel to data cells (only non-skip tops)
    for r in range(1, max_row + 1):
        row = []
        size_row = []
        for c in range(1, max_col + 1):
            cell = ws.cell(r, c)
            text = _display_cell_value(cell.value)
            pt = _cell_font_size_pt(cell, name)
            size_row.append(pt)
            style = styles_by_pt.get(pt) or styles_by_pt[min(styles_by_pt.keys(), key=lambda k: abs(k - pt))]
            row.append(Paragraph(_pdf_escape(text, font_name), style) if text else '')
        data.append(row)
        font_sizes.append(size_row)

    # 欄寬跟金樣比例，縮放進直式 A4 可用寬
    page_w = A4[0] - 36
    raw = []
    for c in range(1, max_col + 1):
        letter = get_column_letter(c)
        dim = ws.column_dimensions.get(letter)
        w = float(dim.width) if dim and dim.width is not None else 8.43
        raw.append(max(0.5, w))
    total = sum(raw) or 1.0
    col_widths = [page_w * (w / total) for w in raw]

    row_heights = []
    for r in range(1, max_row + 1):
        dim = ws.row_dimensions.get(r)
        if dim is not None and dim.height is not None:
            row_heights.append(float(dim.height))
        else:
            row_heights.append(None)

    t = Table(
        data,
        colWidths=col_widths,
        rowHeights=row_heights if any(h is not None for h in row_heights) else None,
        repeatRows=0,
    )
    # 預設字級＝該頁正文；逐格 FONTSIZE 覆寫（禁一律 12 壓平 28／14）
    default_pt = _default_body_pt(name)
    style_cmds = [
        ('FONTNAME', (0, 0), (-1, -1), font_name),
        ('FONTSIZE', (0, 0), (-1, -1), default_pt),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 1),
        ('RIGHTPADDING', (0, 0), (-1, -1), 1),
        ('TOPPADDING', (0, 0), (-1, -1), 1),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
    ]
    for r in range(max_row):
        for c in range(max_col):
            pt = font_sizes[r][c]
            if abs(pt - default_pt) > 0.01:
                style_cmds.append(('FONTSIZE', (c, r), (c, r), pt))
            cell = ws.cell(r + 1, c + 1)
            a = cell.alignment
            h = getattr(a, 'horizontal', None) if a else None
            if h == 'center':
                style_cmds.append(('ALIGN', (c, r), (c, r), 'CENTER'))
            elif h == 'right':
                style_cmds.append(('ALIGN', (c, r), (c, r), 'RIGHT'))
            elif h == 'left':
                style_cmds.append(('ALIGN', (c, r), (c, r), 'LEFT'))
            if cell.font and cell.font.bold:
                style_cmds.append(('FONTNAME', (c, r), (c, r), font_name))

    for (r1, c1), (rs, cs) in spans.items():
        # reportlab: (col, row) 0-index
        style_cmds.append(('SPAN', (c1 - 1, r1 - 1), (c1 - 1 + cs - 1, r1 - 1 + rs - 1)))

    # 金樣必要線：只畫有 border 的外框邊
    drawn = set()
    for r in range(1, max_row + 1):
        for c in range(1, max_col + 1):
            if (r, c) in skip:
                continue
            rs, cs = spans.get((r, c), (1, 1))
            sides = _outer_border_sides(ws, r, c, rs, cs)
            c0, r0 = c - 1, r - 1
            c1i, r1i = c - 1 + cs - 1, r - 1 + rs - 1
            mapping = (
                ('top', 'LINEABOVE', (c0, r0), (c1i, r0)),
                ('bottom', 'LINEBELOW', (c0, r1i), (c1i, r1i)),
                ('left', 'LINEBEFORE', (c0, r0), (c0, r1i)),
                ('right', 'LINEAFTER', (c1i, r0), (c1i, r1i)),
            )
            for side_name, cmd, start, end in mapping:
                w = _pdf_border_weight(sides[side_name])
                if w is None:
                    continue
                key = (cmd, start, end)
                if key in drawn:
                    continue
                drawn.add(key)
                style_cmds.append((cmd, start, end, w, colors.HexColor('#222222')))
    t.setStyle(TableStyle(style_cmds))
    return t


def build_pdf_bytes(payload: dict) -> bytes:
    """PDF＝與 Excel 同源金樣版面（填好的 workbook＋merge），禁三欄直表另殼。

    HARD：A4 portrait；格線＝金樣；字級＝金樣逐格（28／16／14／12）。
    """
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
    except ImportError as e:
        raise RuntimeError('reportlab not installed') from e

    font_name = _register_pdf_font()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,  # portrait（金樣 page_setup.orientation＝portrait）
        leftMargin=18, rightMargin=18, topMargin=18, bottomMargin=18,
    )
    from reportlab.lib.colors import HexColor
    styles = getSampleStyleSheet()
    # chrome 註腳用小字；表內字級走 styles_by_pt
    styles.add(ParagraphStyle(name='CJKTitle', fontName=font_name, fontSize=12, leading=14, spaceAfter=4))
    styles.add(ParagraphStyle(name='CJKBody', fontName=font_name, fontSize=9, leading=11))
    # Jim 2026-12-14：版本＝頁尾淺灰；禁標題黑字版本行
    styles.add(ParagraphStyle(
        name='VerFooter', fontName=font_name, fontSize=8, leading=10,
        textColor=HexColor('#999999'), alignment=1,
    ))
    styles_by_pt = {}
    for pt in (9, 10, 11, 12, 14, 16, 18, 20, 24, 28):
        styles_by_pt[float(pt)] = ParagraphStyle(
            name=f'GoldCell{pt}',
            fontName=font_name,
            fontSize=pt,
            leading=max(pt + 1, round(pt * 1.15)),
        )
    story = []
    meta = payload['meta']
    wb = _build_filled_workbook(payload)
    # 頁首 chrome：鞋型＋審核；版本不進黑字標題
    title = f'{meta["shoe"]} | {meta["audit_status"]}'
    story.append(Paragraph(_pdf_escape(title, font_name), styles['CJKTitle']))
    story.append(Paragraph(
        _pdf_escape(
            '外形金樣：標準輸出格式.xlsx → ie-standard-export-template.xlsx（直式·字級逐格）',
            font_name,
        ),
        styles['CJKBody'],
    ))
    story.append(Spacer(1, 6))

    ver_text = _version_footer_text(meta)

    def _draw_ver_footer(canvas, _doc):
        canvas.saveState()
        canvas.setFillColor(HexColor('#999999'))
        canvas.setFont(font_name, 8)
        canvas.drawCentredString(A4[0] / 2.0, 10, ver_text)
        canvas.restoreState()

    for i, name in enumerate(SHEET_ORDER):
        if i:
            story.append(PageBreak())
        sheet = payload['sheets'][name]
        story.append(Paragraph(_pdf_escape(name, font_name), styles['CJKTitle']))
        story.append(_sheet_to_pdf_table(
            ws=wb[name], name=name, sheet=sheet,
            font_name=font_name, styles_by_pt=styles_by_pt, Paragraph=Paragraph,
        ))
        story.append(Spacer(1, 6))
        story.append(Paragraph(
            _pdf_escape(f'狀態：{meta["audit_status"]}', font_name),
            styles['CJKBody'],
        ))
    doc.build(story, onFirstPage=_draw_ver_footer, onLaterPages=_draw_ver_footer)
    return buf.getvalue()


def _cell(v) -> str:
    return _txt(v)


def _pdf_escape(text: str, font_name: str) -> str:
    s = _txt(text)
    s = s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    if font_name == 'Helvetica':
        s = ''.join(ch if ord(ch) < 128 else '?' for ch in s)
    return s
