"""Offline helpers for the eight-language MeSH x study-design matrix."""

from __future__ import annotations

import urllib.parse
from dataclasses import dataclass
from typing import Mapping

from .client import DEFAULT_BASE_URL

#: The eight public UI locales, in the order used by the site.
MESH_LANGUAGES = ("zh", "en", "ja", "es", "de", "ko", "fr", "pt")

#: URL prefix for each locale. Chinese is the unprefixed default locale.
LANGUAGE_PREFIXES: Mapping[str, str] = {
    "zh": "",
    "en": "/en",
    "ja": "/ja",
    "es": "/es",
    "de": "/de",
    "ko": "/ko",
    "fr": "/fr",
    "pt": "/pt",
}

#: The eight study designs in the Phase 4 matrix.
MESH_DESIGNS = (
    "rct",
    "meta-analysis",
    "cohort",
    "case-control",
    "cross-sectional",
    "diagnostic",
    "survival",
    "prediction-model",
)

#: Exact NLM Boolean fragments used by the site for each design.
DESIGN_QUERIES: Mapping[str, str] = {
    "rct": (
        'Randomized Controlled Trial[ptyp] OR "randomized controlled trial"[tiab] '
        'OR randomised[tiab] OR "random allocation"[tiab] OR placebo[tiab]'
    ),
    "meta-analysis": (
        'Meta-Analysis[ptyp] OR Systematic Review[ptyp] OR "meta-analysis"[tiab] '
        'OR "systematic review"[tiab]'
    ),
    "cohort": (
        "Cohort Studies[MeSH Terms] OR cohort[tiab] OR longitudinal[tiab] "
        "OR prospective[tiab] OR retrospective[tiab]"
    ),
    "case-control": (
        'Case-Control Studies[MeSH Terms] OR "case-control"[tiab] '
        'OR "odds ratio"[tiab] OR "matched controls"[tiab]'
    ),
    "cross-sectional": (
        '"Cross-Sectional Studies"[MeSH Terms] OR "cross-sectional"[tiab] '
        'OR "prevalence study"[tiab] OR "cross-sectional study"[tiab]'
    ),
    "diagnostic": (
        '"Diagnostic Techniques and Procedures"[MeSH Terms] '
        'OR "Sensitivity and Specificity"[MeSH Terms] '
        'OR "diagnostic accuracy"[tiab] OR sensitivity[tiab] OR specificity[tiab]'
    ),
    "survival": (
        '"Survival Analysis"[MeSH Terms] OR "Kaplan-Meier"[tiab] '
        'OR "hazard ratio"[tiab] OR "proportional hazards"[tiab] OR survival[tiab]'
    ),
    "prediction-model": (
        '"Models, Statistical"[MeSH Terms] OR "prediction model"[tiab] '
        'OR "clinical prediction rule"[tiab] OR "risk prediction"[tiab] '
        'OR "risk score"[tiab] OR nomogram[tiab]'
    ),
}


@dataclass(frozen=True)
class MeshDesignLinks:
    """Resolved links for one MeSH descriptor and one study design."""

    slug: str
    design: str
    lang: str
    url: str
    urls: Mapping[str, str]
    pubmed: str
    query: str

    def as_dict(self) -> dict[str, object]:
        return {
            "slug": self.slug,
            "design": self.design,
            "lang": self.lang,
            "url": self.url,
            "urls": dict(self.urls),
            "pubmed": self.pubmed,
            "query": self.query,
        }


def _validate_slug(slug: str) -> str:
    value = slug.strip().strip("/")
    if not value or len(value) > 120:
        raise ValueError("slug must be a non-empty MeSH descriptor slug")
    for char in value:
        if not (char.islower() or char.isdigit() or char == "-"):
            raise ValueError("slug may contain only lowercase letters, digits and hyphens")
    if value[0] == "-" or value.endswith("-"):
        raise ValueError("slug must start and end with a letter or digit")
    return value


def _term_from_slug(slug: str) -> str:
    """Best-effort descriptor text from a slug such as ``d003920-diabetes-mellitus``."""
    parts = slug.split("-")
    if len(parts) > 1 and len(parts[0]) == 7 and parts[0][0].isalpha() and parts[0][1:].isdigit():
        parts = parts[1:]
    return " ".join(parts)


def build_mesh_design_url(
    slug: str,
    design: str,
    lang: str = "en",
    *,
    base_url: str = DEFAULT_BASE_URL,
) -> MeshDesignLinks:
    """Build canonical links for one MeSH x design page in all eight locales.

    Parameters
    ----------
    slug:
        MeSH descriptor slug, for example ``d003920-diabetes-mellitus``.
    design:
        One of ``rct``, ``meta-analysis``, ``cohort``, ``case-control``,
        ``cross-sectional``, ``diagnostic``, ``survival`` or
        ``prediction-model``.
    lang:
        One of the eight locales; the returned ``url`` uses this locale.
    base_url:
        Site origin, defaulting to the public mirror.

    The PubMed link is an offline convenience query derived from the slug.
    For the exact NLM query, use the ``pubmed_query`` field returned by
    :meth:`JikeyanClient.search_mesh`.
    """
    slug_value = _validate_slug(slug)
    if design not in DESIGN_QUERIES:
        raise ValueError("design must be one of: " + ", ".join(MESH_DESIGNS))
    if lang not in LANGUAGE_PREFIXES:
        raise ValueError("lang must be one of: " + ", ".join(MESH_LANGUAGES))
    origin = base_url.rstrip("/")
    urls = {
        code: f"{origin}{prefix}/mesh/{slug_value}/design/{design}/"
        for code, prefix in LANGUAGE_PREFIXES.items()
    }
    term = _term_from_slug(slug_value)
    query = f'("{term}"[MeSH Terms]) AND ({DESIGN_QUERIES[design]})'
    return MeshDesignLinks(
        slug=slug_value,
        design=design,
        lang=lang,
        url=urls[lang],
        urls=urls,
        pubmed="https://pubmed.ncbi.nlm.nih.gov/?term="
        + urllib.parse.quote(query, safe=""),
        query=query,
    )
