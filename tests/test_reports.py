import copy
import json
import unittest

from outputreplay.cases import InputError
from outputreplay.cli import bundled_suite, demo_reports
from outputreplay.local import Completion, read_completion
from outputreplay.reports import Settings, capture, checked_report, compare, score, summary


class ReportTests(unittest.TestCase):
    def test_demo_captures_distinct_regressions_and_one_pass(self):
        before, after = demo_reports()
        lines, code = compare(before, after)
        self.assertEqual(code, 1)
        self.assertIn("Observed regressions: 3. Inconclusive cases: 0.", lines)
        self.assertIn("  order_quantity: REGRESSION | passed -> valid shape, wrong value", lines)
        self.assertIn("  ticket_priority: REGRESSION | passed -> not valid JSON", lines)
        self.assertIn("  ticket_label: REGRESSION | passed -> schema mismatch (enum)", lines)
        self.assertIn("  item_list: PASSED BOTH | passed -> passed", lines)
        self.assertFalse(summary(after)[1])

    def test_transport_failure_is_inconclusive(self):
        before, _ = demo_reports()
        after = copy.deepcopy(before)
        after["cases"][0]["trials"] = [{"status": "http_error", "http_status": 400}]
        lines, code = compare(before, after)
        self.assertEqual(code, 2)
        self.assertIn("  order_quantity: INCONCLUSIVE | passed -> HTTP error (400)", lines)

    def test_diff_rejects_mixed_origins_and_changed_suites_or_settings(self):
        before, _ = demo_reports()
        for key, value in (("kind", "live"), ("suite_sha256", "0" * 64),
                           ("settings", {**before["settings"], "max_tokens": 1024})):
            with self.subTest(key=key), self.assertRaises(InputError):
                compare(before, {**before, key: value})
        with self.assertRaises(InputError):
            checked_report({**before, "cases": [before["cases"][0]] * 2})

    def test_repeated_trials_compare_counts(self):
        settings = Settings(trials=3)
        suite = bundled_suite()
        def ok(case):
            return Completion("completed", json.dumps(case.expected))

        before = capture(suite, ok, kind="live", label="before", model="test", settings=settings)
        after = copy.deepcopy(before)
        after["cases"][0]["trials"][2] = {"status": "wrong_value"}
        lines, code = compare(before, after)
        self.assertEqual(code, 1)
        self.assertIn("  order_quantity: REGRESSION | 3x passed -> 2x passed, 1x valid shape, wrong value", lines)
        reverse, code = compare(after, before)
        self.assertEqual(code, 0)
        self.assertTrue(any("IMPROVED" in line for line in reverse))

    def test_reports_never_store_sensitive_output_values(self):
        case = bundled_suite().cases[0]
        result = score(case, Completion("completed", '{"sku":"private_value","quantity":"private_value"}'))
        self.assertEqual(result, {"status": "schema_mismatch", "keyword": "type"})

    def test_truncation_not_a_pass_even_if_content_looks_valid(self):
        case = bundled_suite().cases[0]
        truncated = read_completion({"choices": [{"finish_reason": "length",
                                                   "message": {"content": json.dumps(case.expected)}}]})
        self.assertEqual(score(case, truncated), {"status": "truncated"})
