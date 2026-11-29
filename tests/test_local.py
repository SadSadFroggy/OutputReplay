import json
import unittest
from unittest.mock import patch

from outputreplay.cases import MAX_BYTES
from outputreplay.cli import bundled_suite
from outputreplay.local import read_completion, request_completion


class LocalTests(unittest.TestCase):
    @patch("outputreplay.local.HTTPConnection")
    def test_sends_a_single_schema_request_only_to_loopback(self, connection):
        case = bundled_suite().cases[0]
        false_server = connection.return_value
        response = false_server.getresponse.return_value.__enter__.return_value
        response.status = 200
        response.read.return_value = json.dumps({"choices": [{"finish_reason": "stop", "message": {
            "content": json.dumps(case.expected), "reasoning": "not the final answer",
        }}]}).encode()
        result = request_completion(8080, "unit-test", case, max_tokens=512, timeout=1)
        self.assertEqual(result.status, "completed")
        self.assertEqual(json.loads(result.content), case.expected)
        connection.assert_called_once_with("127.0.0.1", 8080, timeout=1)
        false_server.request.assert_called_once()
        args, kwargs = false_server.request.call_args
        self.assertEqual(args, ("POST", "/v1/chat/completions"))
        self.assertEqual(set(kwargs["headers"]), {"Accept", "Content-Type", "Connection"})
        response.read.assert_called_once_with(MAX_BYTES + 1)
        payload = json.loads(kwargs["body"])
        self.assertEqual(payload["response_format"]["json_schema"]["schema"], case.schema)
        self.assertTrue(payload["response_format"]["json_schema"]["strict"])
        self.assertNotIn("tools", payload)
        self.assertNotIn("expected", payload)

    @patch("outputreplay.local.HTTPConnection")
    def test_does_not_follow_redirect_or_read_error_body(self, connection):
        response = connection.return_value.getresponse.return_value.__enter__.return_value
        response.status = 307
        result = request_completion(8080, "unit-test", bundled_suite().cases[0], max_tokens=512, timeout=1)
        self.assertEqual((result.status, result.http_status), ("http_error", 307))
        connection.return_value.request.assert_called_once()
        response.read.assert_not_called()

    @patch("outputreplay.local.HTTPConnection")
    def test_timeouts_are_distinct(self, connection):
        connection.return_value.request.side_effect = TimeoutError
        result = request_completion(8080, "unit-test", bundled_suite().cases[0], max_tokens=512, timeout=1)
        self.assertEqual(result.status, "timeout")

    def test_bad_envelope_and_refusal(self):
        self.assertEqual(read_completion({"choices": []}).status, "protocol_error")
        self.assertEqual(read_completion({"choices": [{"finish_reason": "stop", "message": {"refusal": "No."}}]}).status,
                         "refused")
