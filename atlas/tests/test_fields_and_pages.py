"""Self-test: 37 form-labels + 15 KEEP page jobs + route skeleton."""

import unittest

from atlas.fields import DEMO_FORM_LABELS, field_count, label_at, labels_by_view
from atlas.page_jobs import KEEP_PAGE_JOBS, coverage_counts, get_page_job, page_job_count
from atlas.routes import ROUTE_SKELETON, resolve_page_job, route_for_page_job


class TestFields(unittest.TestCase):
    def test_exactly_37(self):
        self.assertEqual(field_count(), 37)
        self.assertEqual(len(DEMO_FORM_LABELS), 37)

    def test_indices_contiguous(self):
        self.assertEqual([f.index for f in DEMO_FORM_LABELS], list(range(1, 38)))

    def test_customs_correction_12(self):
        f12 = label_at(12)
        self.assertIn("Customs", f12.section)
        self.assertNotIn("Financial", f12.section)

    def test_requests_33_37(self):
        for i in range(33, 38):
            self.assertEqual(label_at(i).view_id, "view-requests")

    def test_source_cite(self):
        self.assertTrue(
            all(f.source_file_id.startswith("1Q_PXU") for f in DEMO_FORM_LABELS)
        )

    def test_view_company_has_basic(self):
        company = labels_by_view("view-company")
        self.assertGreaterEqual(len(company), 15)


class TestPageJobs(unittest.TestCase):
    def test_exactly_15(self):
        self.assertEqual(page_job_count(), 15)

    def test_coverage_4_11_0(self):
        self.assertEqual(coverage_counts(), {"齊": 4, "半齊": 11, "無": 0})

    def test_find_same_job_mentions_plain_cut(self):
        job = get_page_job("journey.find_same")
        self.assertIn("找同", job.job_plain)
        self.assertIn("找相似", job.job_plain)

    def test_private_default_in_permissions(self):
        job = get_page_job("journey.permissions")
        self.assertIn("預設不公開", job.job_plain)

    def test_create_id_is_supplier_surface(self):
        job = get_page_job("journey.create_material_id")
        self.assertIn("供應商面", job.job_plain)
        self.assertIn("view-raw", job.job_plain)
        self.assertIn("view-secondary", job.job_plain)
        self.assertIn("≠客人", job.job_plain)


class TestRoutes(unittest.TestCase):
    def test_skeleton_matches_page_jobs(self):
        self.assertEqual(len(ROUTE_SKELETON), page_job_count())
        keys = {r.page_job_key for r in ROUTE_SKELETON}
        self.assertEqual(keys, {j.key for j in KEEP_PAGE_JOBS})

    def test_no_http_path_invented(self):
        for r in ROUTE_SKELETON:
            self.assertTrue(r.route_key.startswith("atlas.page."))
            self.assertNotIn("http", r.route_key.lower())
            self.assertNotIn("/", r.route_key)
            self.assertIn("【規格缺】", r.note)

    def test_resolve_roundtrip(self):
        route = route_for_page_job("journey.create_material_id")
        job = resolve_page_job(route.route_key)
        self.assertEqual(job.key, "journey.create_material_id")


if __name__ == "__main__":
    unittest.main()
