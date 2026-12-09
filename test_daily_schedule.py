"""Exercise the actual workflow's schedule gate without making network calls."""
import contextlib
from datetime import datetime, timezone
import io
import os
from pathlib import Path
import tempfile
import textwrap
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
WORKFLOW = (ROOT / ".github/workflows/daily.yml").read_text()
STEP = WORKFLOW.split("      - name: Check schedule config\n", 1)[1].split("\n      - name:", 1)[0]
SCRIPT = textwrap.dedent(STEP.split("        run: |\n", 1)[1])
CODE = compile(SCRIPT.split("\n", 1)[1].rsplit("\nPY", 1)[0], "daily.yml schedule gate", "exec")

class DailyScheduleTests(unittest.TestCase):
    def gate(self, hour, minute, period="evening", event="workflow_dispatch", cron=""):
        now = datetime(2026,12,9,hour-8,minute,tzinfo=timezone.utc)
        class FrozenDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return now.astimezone(tz) if tz else now.replace(tzinfo=None)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            summary = Path(directory) / "summary"
            env = dict(GITHUB_EVENT_NAME=event, MANUAL_PERIOD=period, TRIGGER_SCHEDULE=cron,
                       GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(summary))
            captured = io.StringIO()
            status = 0
            with patch.dict(os.environ, env, clear=True), patch("datetime.datetime", FrozenDateTime), contextlib.redirect_stdout(captured):
                try:
                    exec(CODE, {"__name__": "__main__"})
                except SystemExit as exc:
                    status = exc.code
            outputs = dict(line.split("=", 1) for line in output.read_text().splitlines())
            return status, outputs, captured.getvalue(), summary.read_text()

    def test_1604_explicit_and_auto_evening_proceed(self):
        for period in ("evening", "auto"):
            with self.subTest(period=period):
                status, outputs, _, summary = self.gate(16,4,period)
                self.assertEqual(status, 0)
                self.assertEqual(outputs["run"], "true")
                self.assertEqual(outputs["date"], "2026-12-09")
                self.assertEqual(outputs["slot"], "1630")
                self.assertIn("manual evening production publish", summary)

    def test_premature_manual_request_fails_with_explanation(self):
        status, outputs, stdout, summary = self.gate(15,59)
        self.assertEqual(status, 1)
        self.assertEqual(outputs["run"], "false")
        self.assertIn("::error::Manual publication did not run", stdout)
        self.assertIn("16:00 (Asia/Taipei)", stdout)
        self.assertIn("premature", summary)

    def test_early_cron_probe_still_skips_without_failure(self):
        status, outputs, _, summary = self.gate(16,4,event="schedule",cron="30 7 * * *")
        self.assertEqual(status, 0)
        self.assertEqual(outputs["run"], "false")
        self.assertIn("early evening recovery probe exited safely", summary)

    def test_cron_probe_can_publish_at_original_recovery_time(self):
        status, outputs, _, _ = self.gate(16,25,event="schedule",cron="30 7 * * *")
        self.assertEqual(status, 0)
        self.assertEqual(outputs["run"], "true")
        self.assertEqual(outputs["slot"], "1630")

if __name__ == "__main__":
    unittest.main()
