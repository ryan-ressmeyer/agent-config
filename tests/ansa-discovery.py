# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Exercise the real discovery entry points with offline JSON fixtures."""
import io
import json
import os
import runpy
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/knowledge/ansa-literature-review/scripts"
sys.path.insert(0, str(SCRIPTS))


class Discovery(unittest.TestCase):
    def run_script(self, script, *args, failure=None, count=3):
        dois = [f"10.1234/{i}" for i in range(count)] + [None]
        calls = []

        def send(req, **kwargs):
            if req.full_url.startswith("http://fixture/api/"):
                body = json.loads(req.data)
                calls.append((req.full_url, body))
                if failure:
                    raise failure
                payload = [
                    {"id": uid, "properties": {"doi": doi, "citekey": "key"}}
                    for uid, doi in [("a", "DOI:10.1234/0"), ("b", "10.1234/1"), ("c", "10.1234/1")]
                ] if len(calls) == 1 else []
            elif "semanticscholar.org" in req.full_url:
                payload = {"recommendedPapers": [{"externalIds": {"DOI": d}} for d in dois]}
            elif "works/" in req.full_url:
                payload = {"id": "W1", "display_name": "Seed"}
            elif "openalex.org" in req.full_url:
                payload = {"results": [{"doi": d} for d in dois]}
            else:
                raise AssertionError(f"unexpected request {req.full_url}")
            return io.BytesIO(json.dumps(payload).encode())

        output = io.StringIO()
        with (patch.dict(os.environ, ANSA_URL="http://fixture"),
              patch.object(sys, "argv", [script, *args]),
              patch("urllib.request.urlopen", side_effect=send),
              patch("time.sleep"), redirect_stdout(output), redirect_stderr(io.StringIO())):
            runpy.run_path(str(SCRIPTS / script), run_name="__main__")
        return [json.loads(line) for line in output.getvalue().splitlines()], calls

    def test_batch_and_new_only(self):
        for args in [("openalex_search.py", "example"),
                     ("openalex_neighbors.py", "--openalex-id", "W1", "--mode", "cited-by"),
                     ("s2_recommendations.py", "--doi", "10.1234/seed")]:
            with self.subTest(script=args[0]):
                found, calls = self.run_script(*args, "--new-only")
                self.assertEqual(len(calls), 1)
                self.assertIn("fields=doi,citekey", calls[0][0])
                self.assertEqual([rec["doi"] for rec in found], ["10.1234/2"])

    def test_no_first_hit_on_conflicts_or_guess_for_missing_doi(self):
        records, calls = self.run_script("openalex_search.py", "sample", count=501)
        self.assertEqual(len(calls), 2)
        self.assertEqual(records[0]["ansa_id"], "a")
        self.assertTrue(records[1]["in_graph"])
        self.assertIsNone(records[1]["ansa_id"])
        self.assertIsNone(records[-1]["in_graph"])

    def test_uses_selected_remote_without_url_override(self):
        import _common

        config = {"default": "other", "remotes": {"test": {"url": "http://fixture/"}}}
        with patch.dict(os.environ, ANSA_URL="", ANSA_REMOTE="test"), patch(
            "subprocess.check_output", return_value=json.dumps(config)
        ):
            self.assertEqual(_common.ansa_url(), "http://fixture")

    def test_outage_is_not_absence(self):
        with self.assertRaisesRegex(SystemExit, "ANSA"):
            self.run_script("openalex_search.py", "sample", "--new-only", failure=TimeoutError("offline"))


if __name__ == "__main__":
    unittest.main()
