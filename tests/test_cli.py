from __future__ import annotations

import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import support  # noqa: E402

from jikeyan_api.cli import main  # noqa: E402


class CLITest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.api = support.MockAPI().start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.api.stop()

    def setUp(self) -> None:
        self.api.state.reset()

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--base-url", self.api.base_url, *argv])
        return code, out.getvalue(), err.getvalue()

    def test_health_human_output(self) -> None:
        code, out, err = self.run_cli("health")
        self.assertEqual(code, 0, err)
        self.assertIn("status: ok", out)
        self.assertIn("oa_papers: 300000", out)
        self.assertIn("mesh_terms: 30956", out)

    def test_health_json_output(self) -> None:
        code, out, err = self.run_cli("--json", "health")
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["urls"]["total"], 6775536)

    def test_papers_json(self) -> None:
        code, out, err = self.run_cli("--json", "papers", "cancer", "--limit", "1")
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["query"], "cancer")
        self.assertEqual(payload["items"][0]["slug"], "oa-w4415907988")

    def test_bibtex_plain_text(self) -> None:
        code, out, err = self.run_cli("bibtex", "oa-w4415907988")
        self.assertEqual(code, 0, err)
        self.assertTrue(out.startswith("@article{oa-w4415907988"))
        self.assertNotIn("{", err)

    def test_ris_plain_text(self) -> None:
        code, out, err = self.run_cli("ris", "oa-w4415907988")
        self.assertEqual(code, 0, err)
        self.assertTrue(out.startswith("TY  - JOUR"))

    def test_mesh_json(self) -> None:
        code, out, err = self.run_cli("--json", "mesh", "diabetes")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["items"][0]["ui"], "D003920")

    def test_journals_no_apc(self) -> None:
        code, out, err = self.run_cli(
            "--json", "journals", "--no-apc", "--country", "Italy"
        )
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertTrue(payload["no_apc"])
        self.assertEqual(self.api.state.last["query"]["country"][0], "Italy")

    def test_sample_size_json(self) -> None:
        code, out, err = self.run_cli(
            "--json", "sample-size", "--type", "two_means", "--delta", "10", "--sd", "20"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["n_per_group"], 64)

    def test_table2x2(self) -> None:
        code, out, err = self.run_cli(
            "--json", "table2x2", "--tp", "40", "--fp", "10", "--fn", "10", "--tn", "140"
        )
        self.assertEqual(code, 0, err)
        self.assertAlmostEqual(json.loads(out)["sensitivity"], 0.8)

    def test_grade_risk(self) -> None:
        code, out, err = self.run_cli(
            "--json",
            "grade-risk",
            "--measure",
            "OR",
            "--effect",
            "0.72",
            "--ci-low",
            "0.55",
            "--ci-high",
            "0.94",
            "--acr",
            "0.15",
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["nnt"], 26.83)

    def test_missing_paper_exits_one(self) -> None:
        code, out, err = self.run_cli("bibtex", "missing")
        self.assertEqual(code, 1)
        self.assertIn("404", err)
        self.assertEqual(out, "")

    def test_invalid_limit_exits_two(self) -> None:
        code, out, err = self.run_cli("papers", "cancer", "--limit", "0")
        self.assertEqual(code, 2)
        self.assertIn("limit", err)

    def test_papers_without_query_exits_two(self) -> None:
        code, out, err = self.run_cli("papers")
        self.assertEqual(code, 2)
        self.assertIn("q or year", err)

    def test_invalid_timeout_exits_two(self) -> None:
        code, out, err = self.run_cli("--timeout", "0", "health")
        self.assertEqual(code, 2)
        self.assertIn("timeout", err)

    def test_version_exits_zero(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit) as raised:
            main(["--version"])
        self.assertEqual(raised.exception.code, 0)
        self.assertIn("jikeyan-api 1.4.0", out.getvalue())

    def test_mesh_design_url_human(self) -> None:
        code, out, err = self.run_cli(
            "mesh-design-url", "d003920-diabetes-mellitus", "rct", "--lang", "ja"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(
            out.strip(),
            f"{self.api.base_url}/ja/mesh/d003920-diabetes-mellitus/design/rct/",
        )

    def test_mesh_design_url_json(self) -> None:
        code, out, err = self.run_cli(
            "--json", "mesh-design-url", "d003920-diabetes-mellitus", "cohort"
        )
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(len(payload["urls"]), 8)
        self.assertIn("pubmed.ncbi.nlm.nih.gov", payload["pubmed"])

    def test_unknown_command_exits_two(self) -> None:
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            main(["not-a-command"])
        self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
