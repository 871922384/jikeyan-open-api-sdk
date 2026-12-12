from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import support  # noqa: E402

from jikeyan_api import (  # noqa: E402
    JikeyanAPIError,
    JikeyanClient,
    JikeyanConnectionError,
)


class ClientTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.api = support.MockAPI().start()
        cls.client = JikeyanClient(cls.api.base_url, timeout=2.0)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.api.stop()

    def setUp(self) -> None:
        self.api.state.reset()

    def test_health_returns_counts(self) -> None:
        payload = self.client.health()
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["counts"]["oa_papers"], 300000)
        self.assertEqual(payload["counts"]["mesh_terms"], 30956)
        self.assertEqual(self.api.state.last["path"], "/api/v1/health")

    def test_openapi_returns_document(self) -> None:
        payload = self.client.openapi()
        self.assertEqual(payload["openapi"], "3.1.0")
        self.assertEqual(self.api.state.last["path"], "/api/v1/openapi.json")

    def test_paper_search_encodes_unicode_and_ampersands(self) -> None:
        query = "heart failure & β-blockers"
        payload = self.client.search_oa_papers(query, limit=5)
        self.assertEqual(payload["query"], query)
        self.assertEqual(self.api.state.last["query"]["q"][0], query)
        self.assertEqual(self.api.state.last["query"]["limit"][0], "5")

    def test_paper_search_by_year_only(self) -> None:
        payload = self.client.search_oa_papers(year=2024)
        self.assertEqual(payload["year"], 2024)
        self.assertEqual(self.api.state.last["query"]["year"][0], "2024")

    def test_paper_search_requires_query_or_year(self) -> None:
        with self.assertRaises(ValueError):
            self.client.search_oa_papers()

    def test_paper_search_rejects_year_out_of_range(self) -> None:
        with self.assertRaises(ValueError):
            self.client.search_oa_papers(year=1989)

    def test_limit_rejects_zero(self) -> None:
        with self.assertRaises(ValueError):
            self.client.search_oa_papers("cancer", limit=0)

    def test_limit_rejects_above_hundred(self) -> None:
        with self.assertRaises(ValueError):
            self.client.search_oa_papers("cancer", limit=101)

    def test_limit_rejects_string(self) -> None:
        with self.assertRaises(ValueError):
            self.client.search_mesh("diabetes", limit="5")  # type: ignore[arg-type]

    def test_bibtex_returns_text_and_accept_header(self) -> None:
        text = self.client.paper_bibtex("oa-w4415907988")
        self.assertIn("@article{oa-w4415907988", text)
        self.assertEqual(
            self.api.state.last["path"], "/api/v1/oa-papers/oa-w4415907988.bib"
        )
        self.assertIn("bibtex", self.api.state.last["headers"]["accept"])

    def test_bibtex_missing_paper_raises_api_error(self) -> None:
        with self.assertRaises(JikeyanAPIError) as raised:
            self.client.paper_bibtex("missing")
        self.assertEqual(raised.exception.status, 404)
        self.assertEqual(raised.exception.payload["error"], "paper not found")

    def test_ris_returns_text(self) -> None:
        text = self.client.paper_ris("oa-w4415907988")
        self.assertTrue(text.startswith("TY  - JOUR"))
        self.assertEqual(
            self.api.state.last["path"], "/api/v1/oa-papers/oa-w4415907988.ris"
        )

    def test_invalid_slug_is_rejected_before_request(self) -> None:
        with self.assertRaises(ValueError):
            self.client.paper_bibtex("Bad Slug")
        self.assertIsNone(self.api.state.last)

    def test_mesh_search(self) -> None:
        payload = self.client.search_mesh("diabetes", limit=5)
        self.assertEqual(payload["items"][0]["ui"], "D003920")
        self.assertEqual(self.api.state.last["query"]["q"][0], "diabetes")

    def test_mesh_search_requires_query(self) -> None:
        with self.assertRaises(ValueError):
            self.client.search_mesh("  ")

    def test_api_500_raises_with_status_and_message(self) -> None:
        with self.assertRaises(JikeyanAPIError) as raised:
            self.client.search_mesh("server-error")
        self.assertEqual(raised.exception.status, 500)
        self.assertEqual(raised.exception.message, "backend exploded")

    def test_journal_search_by_query(self) -> None:
        payload = self.client.search_oa_journals("cardio")
        self.assertEqual(payload["items"][0]["issn_l"], "1234-5678")
        self.assertEqual(self.api.state.last["query"]["q"][0], "cardio")

    def test_journal_search_by_country_and_no_apc(self) -> None:
        payload = self.client.search_oa_journals(country="Italy", no_apc=True)
        self.assertTrue(payload["no_apc"])
        self.assertEqual(self.api.state.last["query"]["country"][0], "Italy")
        self.assertEqual(self.api.state.last["query"]["no_apc"][0], "true")

    def test_journal_search_requires_a_filter(self) -> None:
        with self.assertRaises(ValueError):
            self.client.search_oa_journals()

    def test_sample_size_two_means(self) -> None:
        payload = self.client.sample_size(type="two_means", delta=10, sd=20)
        self.assertEqual(payload["type"], "two_means")
        self.assertEqual(payload["n_per_group"], 64)
        self.assertEqual(self.api.state.last["query"]["delta"][0], "10")

    def test_sample_size_two_proportions(self) -> None:
        payload = self.client.sample_size(
            type="two_proportions", p1=0.4, p2=0.3, alpha=0.05, power=0.8
        )
        self.assertEqual(payload["n_total"], 128)
        self.assertEqual(self.api.state.last["query"]["p1"][0], "0.4")

    def test_sample_size_requires_known_type(self) -> None:
        with self.assertRaises(ValueError):
            self.client.sample_size(type="unknown", delta=1, sd=1)

    def test_sample_size_requires_delta_and_sd(self) -> None:
        with self.assertRaises(ValueError):
            self.client.sample_size(type="two_means", delta=10)

    def test_sample_size_rejects_alpha_one(self) -> None:
        with self.assertRaises(ValueError):
            self.client.sample_size(type="two_means", delta=10, sd=20, alpha=1.0)

    def test_table2x2(self) -> None:
        payload = self.client.table2x2(tp=40, fp=10, fn=10, tn=140)
        self.assertAlmostEqual(payload["sensitivity"], 0.8)
        self.assertEqual(self.api.state.last["query"]["tn"][0], "140")

    def test_table2x2_requires_all_cells(self) -> None:
        with self.assertRaises(ValueError):
            self.client.table2x2(tp=40, fp=10, fn=10)

    def test_table2x2_rejects_zero_total(self) -> None:
        with self.assertRaises(ValueError):
            self.client.table2x2(tp=0, fp=0, fn=0, tn=0)

    def test_grade_risk(self) -> None:
        payload = self.client.grade_risk(
            measure="or", effect=0.72, ci_low=0.55, ci_high=0.94, acr=0.15
        )
        self.assertEqual(payload["measure"], "OR")
        self.assertEqual(self.api.state.last["query"]["measure"][0], "OR")

    def test_grade_risk_rejects_unknown_measure(self) -> None:
        with self.assertRaises(ValueError):
            self.client.grade_risk(
                measure="XX", effect=1.0, ci_low=0.5, ci_high=1.5, acr=0.1
            )

    def test_grade_risk_rejects_inverted_ci(self) -> None:
        with self.assertRaises(ValueError):
            self.client.grade_risk(
                measure="RR", effect=1.0, ci_low=1.5, ci_high=0.5, acr=0.1
            )

    def test_connection_error_is_wrapped(self) -> None:
        offline = JikeyanClient("http://127.0.0.1:1", timeout=0.5)
        with self.assertRaises(JikeyanConnectionError):
            offline.health()


if __name__ == "__main__":
    unittest.main()
