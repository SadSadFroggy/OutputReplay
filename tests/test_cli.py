import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from outputreplay.cli import main
from outputreplay.local import Completion


class CliTests(unittest.TestCase):
    def invoke(self, *args):
        output, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
            code = main(args)
        return code, output.getvalue(), error.getvalue()

    @patch("outputreplay.cli.request_completion")
    def test_demo_never_makes_a_request(self, complete):
        code, output, error = self.invoke("demo")
        self.assertEqual((code, error), (0, ""))
        self.assertIn("Simulation only", output)
        complete.assert_not_called()

    @patch("outputreplay.cli.request_completion")
    def test_cli_writes_and_compares_summaries(self, complete):
        with tempfile.TemporaryDirectory() as work:
            before, after = (str(Path(work) / name) for name in ("before.json", "after.json"))
            def answer(_port, _model, case, **_):
                return Completion("completed", json.dumps(case.expected))
            complete.side_effect = answer
            common = ["run", "--model", "test-model", "--trials", "2"]
            code, out, _ = self.invoke(*common, "--label", "baseline", "--out", before)
            self.assertEqual(code, 0)
            self.assertEqual(complete.call_count, 8)
            self.assertIn("8/8 trials passed", out)
            complete.side_effect = None
            complete.return_value = Completion("completed", '{"do_not_log":"private_value"}')
            code, _, _ = self.invoke(*common, "--label", "candidate", "--out", after)
            self.assertEqual(code, 1)
            raw_report = Path(after).read_text(encoding="utf-8")
            self.assertNotIn("private_value", raw_report)
            self.assertNotIn("prompt", raw_report)
            code, out, _ = self.invoke("diff", before, after)
            self.assertEqual(code, 1)
            self.assertIn("Observed regressions: 4", out)

    @patch("outputreplay.cli.request_completion")
    def test_validation_precedes_network_and_never_overwrites(self, complete):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "report.json"
            path.write_text("keep this", encoding="utf-8")
            args = ["run", "--model", "test", "--label", "name", "--out", str(path)]
            code, _, error = self.invoke(*args)
            self.assertEqual(code, 2)
            self.assertIn("already exists", error)
            self.assertEqual(path.read_text(encoding="utf-8"), "keep this")
            complete.assert_not_called()
