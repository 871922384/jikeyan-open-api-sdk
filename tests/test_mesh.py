from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import support  # noqa: E402,F401

from jikeyan_api.mesh import (  # noqa: E402
    DESIGN_QUERIES,
    LANGUAGE_PREFIXES,
    MESH_DESIGNS,
    MESH_LANGUAGES,
    build_mesh_design_url,
)

SLUG = "d003920-diabetes-mellitus"


class MeshDesignTest(unittest.TestCase):
    def test_english_url(self) -> None:
        links = build_mesh_design_url(SLUG, "rct")
        self.assertEqual(
            links.url,
            "https://global.jikeyan.cn/en/mesh/d003920-diabetes-mellitus/design/rct/",
        )

    def test_all_eight_locales(self) -> None:
        links = build_mesh_design_url(SLUG, "cohort", lang="pt")
        self.assertEqual(len(links.urls), 8)
        self.assertEqual(
            links.urls["zh"],
            "https://global.jikeyan.cn/mesh/d003920-diabetes-mellitus/design/cohort/",
        )
        self.assertEqual(
            links.urls["en"],
            "https://global.jikeyan.cn/en/mesh/d003920-diabetes-mellitus/design/cohort/",
        )
        self.assertEqual(
            links.urls["pt"],
            "https://global.jikeyan.cn/pt/mesh/d003920-diabetes-mellitus/design/cohort/",
        )
        self.assertEqual(links.url, links.urls["pt"])

    def test_locale_table_is_complete(self) -> None:
        self.assertEqual(set(MESH_LANGUAGES), set(LANGUAGE_PREFIXES))
        self.assertEqual(len(MESH_LANGUAGES), 8)
        self.assertEqual(len(MESH_DESIGNS), 8)
        self.assertEqual(set(MESH_DESIGNS), set(DESIGN_QUERIES))

    def test_phase4_designs_are_supported(self) -> None:
        for design in ("cross-sectional", "prediction-model"):
            with self.subTest(design=design):
                links = build_mesh_design_url(SLUG, design)
                self.assertEqual(links.design, design)
                self.assertIn(design, links.url)
                self.assertIn(DESIGN_QUERIES[design], links.query)
                self.assertTrue(links.query.startswith('("diabetes mellitus"[MeSH Terms])'))

    def test_pubmed_link_is_encoded(self) -> None:
        links = build_mesh_design_url(SLUG, "rct")
        self.assertTrue(links.pubmed.startswith("https://pubmed.ncbi.nlm.nih.gov/?term="))
        self.assertIn("%22diabetes%20mellitus%22", links.pubmed)
        self.assertIn("%5BMeSH%20Terms%5D", links.pubmed)

    def test_query_contains_exact_design_fragment(self) -> None:
        links = build_mesh_design_url(SLUG, "survival")
        self.assertIn(DESIGN_QUERIES["survival"], links.query)
        self.assertTrue(links.query.startswith('("diabetes mellitus"[MeSH Terms])'))

    def test_unknown_design_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_mesh_design_url(SLUG, "case-series")

    def test_unknown_language_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_mesh_design_url(SLUG, "rct", lang="it")

    def test_invalid_slug_rejected(self) -> None:
        for slug in ("", "UPPER", "-leading", "trailing-", "has space"):
            with self.subTest(slug=slug):
                with self.assertRaises(ValueError):
                    build_mesh_design_url(slug, "rct")

    def test_base_url_is_normalized(self) -> None:
        links = build_mesh_design_url(SLUG, "rct", base_url="https://example.org/")
        self.assertEqual(
            links.url, "https://example.org/en/mesh/d003920-diabetes-mellitus/design/rct/"
        )

    def test_as_dict_round_trip(self) -> None:
        links = build_mesh_design_url(SLUG, "diagnostic", lang="de")
        payload = links.as_dict()
        self.assertEqual(payload["slug"], SLUG)
        self.assertEqual(payload["design"], "diagnostic")
        self.assertEqual(payload["lang"], "de")
        self.assertEqual(len(payload["urls"]), 8)
        self.assertIn("query", payload)
        self.assertIn("pubmed", payload)

    def test_slug_without_ui_prefix_keeps_words(self) -> None:
        links = build_mesh_design_url("breast-neoplasms", "cohort")
        self.assertIn('"breast neoplasms"[MeSH Terms]', links.query)


if __name__ == "__main__":
    unittest.main()
