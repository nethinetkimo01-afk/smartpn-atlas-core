"""Find-same / find-similar judgment — Jim plain cut (no scores)."""

import unittest

from atlas.find_match import MatchKind, classify_match, is_find_same, is_find_similar


class TestFindSame(unittest.TestCase):
    def test_identical_all_fields(self):
        a = {"Color": "Black", "Width": "150", "Weight": "200", "Name": "Mesh"}
        b = {"Color": "Black", "Width": "150", "Weight": "200", "Name": "Mesh"}
        self.assertEqual(classify_match(a, b), MatchKind.IDENTICAL)
        self.assertTrue(is_find_same(a, b))
        self.assertFalse(is_find_similar(a, b))

    def test_identical_with_compare_keys(self):
        a = {"Color": "Black", "Width": "150", "Price": "9"}
        b = {"Color": "Black", "Width": "150", "Price": "12"}
        # Price never unified (CLEAN B #4) — exclude from compare scope
        kind = classify_match(a, b, compare_keys={"Color", "Width"})
        self.assertEqual(kind, MatchKind.IDENTICAL)


class TestFindSimilar(unittest.TestCase):
    def test_partial_different(self):
        a = {"Color": "Black", "Width": "150", "Weight": "200"}
        b = {"Color": "Black", "Width": "150", "Weight": "180"}
        self.assertEqual(classify_match(a, b), MatchKind.SIMILAR)
        self.assertTrue(is_find_similar(a, b))
        self.assertFalse(is_find_same(a, b))

    def test_extra_key_on_one_side(self):
        a = {"Color": "Black", "Width": "150"}
        b = {"Color": "Black", "Width": "150", "Composition": "RPET"}
        self.assertEqual(classify_match(a, b), MatchKind.SIMILAR)

    def test_subset_overlap(self):
        a = {"Name": "Mesh", "Category": "Knit", "Version": "1"}
        b = {"Name": "Mesh", "Category": "Woven", "Version": "1"}
        self.assertEqual(classify_match(a, b), MatchKind.SIMILAR)


class TestUnrelated(unittest.TestCase):
    def test_no_overlap(self):
        a = {"Color": "Black"}
        b = {"Width": "150"}
        self.assertEqual(classify_match(a, b), MatchKind.UNRELATED)

    def test_all_values_differ_same_keys(self):
        a = {"Color": "Black", "Width": "150"}
        b = {"Color": "White", "Width": "160"}
        self.assertEqual(classify_match(a, b), MatchKind.UNRELATED)


class TestNoScoreInvented(unittest.TestCase):
    def test_result_is_categorical_only(self):
        kind = classify_match({"a": 1}, {"a": 1, "b": 2})
        self.assertIn(kind, list(MatchKind))
        # No numeric score attribute on enum members
        self.assertFalse(hasattr(kind, "score"))
        self.assertFalse(hasattr(kind, "weight"))


if __name__ == "__main__":
    unittest.main()
