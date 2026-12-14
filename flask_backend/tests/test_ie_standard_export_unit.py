# -*- coding: utf-8 -*-
"""Unit smoke for IE standard export · AHIS-117 template align + print/pdf."""
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _sample_payload():
    import ie_standard_export as iex
    meta = {
        'shoe': 'ADIPOW',
        'stage_name': 'V3',
        'audit_status': '未審核',
        'art': 'SIMART01',
        'eolr': 60,
        'tt': 30,
        'season': 'FW26',
        'category': 'Originals',
        'material': '网布',
        'color': '深藍',
        'last_no': '61BAS',
        'outsole_tooling': 'AD-68782',
        'ie_number': 'SIM015-ADIPOWSIMART0160V3',
        'model_key': 'SIM015-ADIPOW',
        'filename_stem': 'ADIPOW_V3_未審核',
        'labor_count': '',
    }
    cutting_row = iex._cutting_row({
        'mat_cat': '反毛皮', 'seq': 1, 'part_name': '前片',
        'layers_per_cut': 1, 'qty_per_pair': 2, 'cut_per_hour': 320,
        'normal_time': 10, 'allowance_pct': 10, 'standard_time': 11,
        'actual_operators': 1, 'post_edge_std': 4.2, 'post_edge_ops': 0.5,
        'post_marking_std': 1.1, 'post_polish_std': 2.2, 'interlock_cut': 1,
        'zone': '裁斷機',
    })
    sheets = {}
    for name in iex.SHEET_ORDER:
        if name == 'SUM C2B':
            sheets[name] = iex._sheet_sum_c2b(meta, [
                {'zone': '裁斷機', 'actual_operators': 1, 'standard_time': 11},
            ], [
                {'zone': '電腦針車', 'actual_operators': 2, 'standard_time': 20},
                {'zone': '針車主流', 'actual_operators': 3, 'standard_time': 30},
            ], [
                {'zone': '成型', 'actual_operators': 4, 'standard_time': 40},
            ], [
                {'zone': '打粗', 'actual_operators': 1, 'standard_time': 5},
                {'zone': '貼底', 'actual_operators': 2, 'standard_time': 8},
            ])
        elif name == 'CUTTING':
            sheets[name] = {
                'title': '裁斷',
                'header': iex._hdr_block(meta),
                'columns': list(cutting_row.keys()),
                'rows': [cutting_row],
            }
        else:
            sheets[name] = {
                'title': name,
                'header': iex._hdr_block(meta),
                'columns': ['序号', '流程名稱', '操作時間', '寬放%', '標時', '實際', '机器名稱', '分区'],
                'rows': [{'序号': 1, '流程名稱': 'demo', '操作時間': 10, '寬放%': 10,
                          '標時': 11, '實際': 1, '机器名稱': '手工', '分区': '打粗'}],
            }
    return {'ok': True, 'meta': meta, 'sheets': sheets}


class TestIeStandardExportHelpers(unittest.TestCase):
    def test_sheet_order_no_trailing_space(self):
        import ie_standard_export as iex
        for name in iex.SHEET_ORDER:
            self.assertEqual(name, name.rstrip(), f'tab trailing space: {name!r}')
        self.assertEqual(len(iex.SHEET_ORDER), 9)
        self.assertIn('PREPARE', iex.SHEET_ORDER)
        self.assertNotIn('PREPARE ', iex.SHEET_ORDER)

    def test_ie_number_compose(self):
        import database as db
        self.assertEqual(
            db.compose_ie_number('SIM015-ADIPOW', 'SIMART01', 60, 'V3'),
            'SIM015-ADIPOWSIMART0160V3',
        )

    def test_filename_stem_parts(self):
        import ie_standard_export as iex
        self.assertEqual(iex._safe_filename_part('SIM015'), 'SIM015')
        self.assertEqual(iex._safe_filename_part('V3/a'), 'V3-a')
        self.assertEqual(iex._short_shoe('SIM015 Demo Target Output 120'), 'SIM015 Demo')

    def test_template_path_exists(self):
        import ie_standard_export as iex
        path = iex._template_path()
        self.assertIsNotNone(path, 'ie-standard-export-template.xlsx missing')
        self.assertTrue(os.path.isfile(path))

    def test_build_xlsx_matches_template_shape(self):
        from openpyxl import load_workbook
        import ie_standard_export as iex
        data = iex.build_xlsx_bytes(_sample_payload())
        self.assertGreater(len(data), 1000)
        wb = load_workbook(io.BytesIO(data))
        self.assertEqual(wb.sheetnames, list(iex.SHEET_ORDER))
        self.assertNotIn('PREPARE ', wb.sheetnames)
        ws = wb['SUM C2B']
        self.assertEqual(ws['K6'].value, 'ADIPOW')
        self.assertEqual(str(ws['S6'].value), 'SIMART01')
        self.assertEqual(ws['E11'].value, 60)  # 产量＝EOLR
        # Jim 2026-12-12：S2＝IE編號（Model+ART+EOLR+版本）；颜色／楦号／底模有值
        self.assertEqual(str(ws['S2'].value or ''), 'SIM015-ADIPOWSIMART0160V3')
        self.assertEqual(str(ws['R7'].value or ''), '深藍')
        self.assertEqual(str(ws['K8'].value or ''), '61BAS')
        self.assertEqual(str(ws['R8'].value or ''), 'AD-68782')
        self.assertEqual(str(ws['B2'].value or ''), '未審核')  # #16 仍可見
        # Jim 2026-12-14：版本＝頁尾淺灰；禁右上黑字版本行
        self.assertEqual(str(ws.oddFooter.center.text or ''), '版本：V3')
        self.assertEqual(str(ws.oddFooter.center.color or '').upper(), '999999')
        cut = wb['CUTTING']
        # #14 涂边 header（非洪毛邊）
        self.assertIn('涂边', str(cut.cell(5, 22).value or ''))
        self.assertNotIn('洪毛邊', str(cut.cell(5, 22).value or ''))
        self.assertEqual(cut.cell(8, 6).value, '前片')
        self.assertEqual(cut.cell(8, 22).value, 4.2)  # 涂边標時

    def test_print_html_matches_template_shell(self):
        """列印＝金樣外形：橫向 SUM 矩陣／CUTTING 寬表 merge；禁三欄直表另殼。"""
        import ie_standard_export as iex
        html = iex.build_print_html(_sample_payload())
        self.assertIn('未審核', html)
        self.assertIn('60', html)
        self.assertIn('列印', html)
        self.assertIn('SUM C2B', html)
        self.assertIn('標準輸出格式.xlsx', html)
        self.assertIn('SIM015-ADIPOWSIMART0160V3', html)  # IE編號
        self.assertIn('61BAS', html)  # 楦号
        self.assertIn('AD-68782', html)  # 底模
        # SUM 金樣橫向區段（非 payload 三欄「區段／产量／人员」直表）
        self.assertIn('电脑针车', html)
        self.assertIn('产量', html)
        self.assertIn('colspan=', html)  # merge 意
        self.assertIn('涂边', html)
        self.assertNotIn('洪毛邊', html)
        # 舊三欄直表欄頭不得當主表 thead
        self.assertNotIn('<th>區段</th>', html)
        self.assertNotIn('<th>产量(双/H)</th>', html)
        self.assertNotIn('<th>人员</th>', html)
        # Jim 2026-12-12 HARD：直式／字級＝金樣逐格／禁全表格線／禁自創加大
        self.assertIn('portrait', html)
        self.assertNotIn('size:landscape', html)
        self.assertIn('font-family:Arial', html)
        self.assertIn('font-size:28pt', html)  # 頁標題
        self.assertIn('font-size:14pt', html)  # SUM 正文
        self.assertIn('font-size:12pt', html)  # 流程表正文
        # style="..." 內禁嵌雙引號（否則字級被截斷）
        self.assertNotRegex(html, r'style="[^"]*font-family:[^"]*"[A-Za-z]')
        self.assertIn("font-family:Arial,'Helvetica Neue'", html)
        self.assertIn('table.shell td{border:none', html)
        self.assertIn('border-top:', html)  # 金樣必要線（inline）
        self.assertGreater(html.count('<td'), html.count('border-top:'))  # 有無框空格
        self.assertIn('<colgroup>', html)  # 欄寬跟金樣
        # Jim 2026-12-14：版本＝頁尾淺灰；禁 h1 黑字版本行
        self.assertIn('class="ver-footer"', html)
        self.assertIn('版本：V3', html)
        self.assertIn('color:#999', html)
        self.assertNotIn('ADIPOW · V3 ·', html)

    def test_pdf_bytes_template_shell(self):
        import ie_standard_export as iex
        data = iex.build_pdf_bytes(_sample_payload())
        self.assertTrue(data.startswith(b'%PDF'))
        # 同源寬表 PDF 應明顯大於舊三欄簡表（~40KB）
        self.assertGreater(len(data), 20000)
        # portrait A4 MediaBox（寬 < 高）
        self.assertIn(b'/MediaBox', data)
        self.assertIn(b'595', data)  # A4 寬 pt


if __name__ == '__main__':
    unittest.main()
