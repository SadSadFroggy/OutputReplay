import copy
import json
import unittest
from importlib.resources import files

from outputreplay.cases import InputError, decode_json, equal_json, load_suite


def raw_suite():
    return json.loads(files("outputreplay").joinpath("demo_cases.json").read_bytes())


class CaseTests(unittest.TestCase):
    def test_strict_json_parsing(self):
        for raw in ('{"x":1,"x":2}', '{"x": NaN}', '{"x":1e999}', '```json\n{}\n```', '.{}', b'\xff'):
            with self.subTest(raw=raw), self.assertRaises(InputError):
                decode_json(raw)
        self.assertEqual(decode_json(' \n {"x":1} \n '), {"x": 1})

    def test_mismatch_and_duplicate_rejected(self):
        doc = raw_suite()
        doc["cases"][0]["expected"]["quantity"] = "two"
        with self.assertRaisesRegex(InputError, "expected answer"):
            load_suite(doc)
        doc = raw_suite()
        doc["cases"].append(copy.deepcopy(doc["cases"][0]))
        with self.assertRaisesRegex(InputError, "unique"):
            load_suite(doc)

    def test_references_and_other_dialects_are_rejected(self):
        doc = raw_suite()
        schema = doc["cases"][0]["schema"]
        schema["properties"]["sku"]["$ref"] = "https://example.invalid/ref"
        with self.assertRaisesRegex(InputError, "keyword"):
            load_suite(doc)
        del schema["properties"]["sku"]["$ref"]
        schema["$schema"] = "http://json-schema.org/draft-07/schema#"
        with self.assertRaisesRegex(InputError, "dialect"):
            load_suite(doc)

    def test_suite_fingerprint_preserves_property_order_but_ignores_whitespace(self):
        doc = raw_suite()
        a = load_suite(doc)
        b = load_suite(decode_json(json.dumps(doc, indent=4)))
        self.assertEqual(a.digest, b.digest)
        properties = doc["cases"][0]["schema"]["properties"]
        doc["cases"][0]["schema"]["properties"] = dict(reversed(list(properties.items())))
        c = load_suite(doc)
        self.assertNotEqual(a.digest, c.digest)

    def test_json_comparison_distinguishes_boolean_and_array_order(self):
        self.assertFalse(equal_json({"x": [True, 2]}, {"x": [1, 2]}))
        self.assertFalse(equal_json(["a", "b"], ["b", "a"]))
        self.assertTrue(equal_json({"x": 2.0, "y": "text"}, {"y": "text", "x": 2}))
