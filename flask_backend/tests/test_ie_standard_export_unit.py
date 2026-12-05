# -*- coding: utf-8 -*-
"""Unit smoke for IE standard export · CHG-20261205-01 (no DB wipe)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestIeStandardExportHelpers(unittest.TestCase):
    def test_sheet_order_no_trailing_space(self):
        import ie_standard_export as iex
        for name in iex.SHEET_ORDER:
            self.assertEqual(name, name.rstrip(), f'tab trailing space: {name!r}')
        self.assertEqual(len(iex.SHEET_ORDER), 9)
        self.assertIn('PREPARE', iex.SHEET_ORDER)
        self.assertNotIn('PREPARE ', iex.SHEET_ORDER)

    def test_filename_stem_parts(self):
        import ie_standard_export as iex
        self.assertEqual(iex._safe_filename_part('ADIPOW'), 'ADIPOW')
        self.assertEqual(iex._safe_filename_part('V3/a'), 'V3-a')
        self.assertEqual(iex._short_shoe('ADIPOWER 26 SL Target Output 120'), 'ADIPOWER 26 SL')

    def test_build_xlsx_empty_payload_shape(self):
        import ie_standard_export as iex
        meta = {
            'shoe': 'SIM015',
            'stage_name': 'V1',
            'audit_status': '未審核',
            'art': 'SIMART01',
            'eolr': 60,
            'tt': 30,
            'season': 'FW26',
            'category': '',
            'material': '',
            'filename_stem': 'SIM015_V1_未審核',
        }
        sheets = {}
        for name in iex.SHEET_ORDER:
            sheets[name] = {
                'title': name,
                'header': iex._hdr_block(meta),
                'columns': ['序号', '流程名稱'],
                'rows': [],
            }
        payload = {'ok': True, 'meta': meta, 'sheets': sheets}
        data = iex.build_xlsx_bytes(payload)
        self.assertGreater(len(data), 100)
        # audit visible in header block
        audit_labels = [k for k, _ in iex._hdr_block(meta)]
        self.assertIn('審核狀態', audit_labels)
        self.assertEqual(dict(iex._hdr_block(meta))['審核狀態'], '未審核')


if __name__ == '__main__':
    unittest.main()
