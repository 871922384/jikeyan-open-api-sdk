"""HTTP client for the Jikeyan zero-auth public research API.

Only the Python standard library is used. Every method maps one-to-one to an
endpoint of ``https://global.jikeyan.cn/api/v1/``.
"""

from __future__ import annotations

import gzip
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Mapping

DEFAULT_BASE_URL = "https://global.jikeyan.cn"
DEFAULT_TIMEOUT = 15.0
USER_AGENT = (
    "jikeyan-open-api-sdk/1.0.0 "
    "(+https://github.com/871922384/jikeyan-open-api-sdk)"
)

MESH_SEARCH_LIMIT = 100
SAMPLE_TYPES = ("two_means", "two_proportions", "schoenfeld")
GRADE_MEASURES = ("OR", "RR", "HR")


class JikeyanError(Exception):
    """Base class for every error raised by this package."""


class JikeyanAPIError(JikeyanError):
    """The API answered with a non-2xx status or an unreadable body."""

    def __init__(
        self,
        status: int | None,
        message: str,
        *,
        path: str | None = None,
        payload: Any = None,
    ) -> None:
        self.status = status
        self.message = message
        self.path = path
        self.payload = payload
        prefix = f"HTTP {status}: " if status is not None else ""
        super().__init__(prefix + message)


class JikeyanConnectionError(JikeyanError):
    """The API could not be reached (DNS, TCP, TLS or timeout)."""


def _clean_params(params: Mapping[str, Any]) -> dict[str, str]:
    cleaned: dict[str, str] = {}
    for key, value in params.items():
        if value is None:
            continue
        if isinstance(value, bool):
            cleaned[key] = "true" if value else "false"
        else:
            cleaned[key] = str(value)
    return cleaned


def _as_int(value: Any, name: str, minimum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return value


def _as_float(
    value: Any,
    name: str,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    number = float(value)
    if minimum is not None and number < minimum:
        raise ValueError(f"{name} must be >= {minimum:g}")
    if maximum is not None and number > maximum:
        raise ValueError(f"{name} must be <= {maximum:g}")
    return number


def _limit(value: Any) -> int:
    limit = _as_int(value, "limit")
    if not 1 <= limit <= MESH_SEARCH_LIMIT:
        raise ValueError("limit must be between 1 and 100")
    return limit


def _validate_slug(slug: str) -> str:
    value = slug.strip()
    if not value or len(value) > 120:
        raise ValueError("slug must be a non-empty paper slug")
    for char in value:
        if not (char.islower() or char.isdigit() or char == "-"):
            raise ValueError("slug may contain only lowercase letters, digits and hyphens")
    if value[0] == "-" or value.endswith("-"):
        raise ValueError("slug must start and end with a letter or digit")
    return value


def _require(params: Mapping[str, Any], names: tuple[str, ...]) -> None:
    missing = [name for name in names if params.get(name) is None]
    if missing:
        raise ValueError("missing required parameter(s): " + ", ".join(missing))


class JikeyanClient:
    """Small, typed client for the public Jikeyan metadata and calculator API.

    Parameters
    ----------
    base_url:
        API origin. The trailing slash is optional.
    timeout:
        Per-request timeout in seconds.
    user_agent:
        HTTP User-Agent. The default identifies this SDK.
    """

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        user_agent: str = USER_AGENT,
    ) -> None:
        if not base_url.startswith(("http://", "https://")):
            raise ValueError("base_url must start with http:// or https://")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self.base_url = base_url.rstrip("/")
        self.timeout = float(timeout)
        self.user_agent = user_agent

    # ------------------------------------------------------------------ #
    # Transport
    # ------------------------------------------------------------------ #
    def _request(
        self,
        path: str,
        params: Mapping[str, Any] | None = None,
        *,
        accept: str = "application/json",
    ) -> str:
        query = _clean_params(params or {})
        url = self.base_url + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        request = urllib.request.Request(
            url,
            headers={
                "Accept": accept,
                "Accept-Encoding": "gzip",
                "User-Agent": self.user_agent,
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
                if (
                    (response.headers.get("Content-Encoding") or "").lower() == "gzip"
                    or raw[:2] == b"\x1f\x8b"
                ):
                    raw = gzip.decompress(raw)
                charset = response.headers.get_content_charset() or "utf-8"
                return raw.decode(charset, "replace")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            payload: Any = None
            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                payload = None
            if isinstance(payload, dict):
                message = str(payload.get("error") or payload.get("message") or body[:300])
            else:
                message = body[:300] or exc.reason
            raise JikeyanAPIError(
                exc.code, message, path=path, payload=payload
            ) from exc
        except urllib.error.URLError as exc:
            raise JikeyanConnectionError(
                f"cannot reach {self.base_url}: {exc.reason}"
            ) from exc
        except TimeoutError as exc:
            raise JikeyanConnectionError(
                f"request to {self.base_url} timed out after {self.timeout:g}s"
            ) from exc

    def _get_json(
        self, path: str, params: Mapping[str, Any] | None = None
    ) -> dict[str, Any]:
        body = self._request(path, params)
        try:
            payload = json.loads(body)
        except json.JSONDecodeError as exc:
            raise JikeyanAPIError(
                None, "response is not valid JSON", path=path, payload=body
            ) from exc
        if not isinstance(payload, dict):
            raise JikeyanAPIError(
                None, "response JSON is not an object", path=path, payload=payload
            )
        return payload

    # ------------------------------------------------------------------ #
    # Metadata endpoints
    # ------------------------------------------------------------------ #
    def health(self) -> dict[str, Any]:
        """Return runtime status, record counts, URL inventory and memory."""
        return self._get_json("/api/v1/health")

    def openapi(self) -> dict[str, Any]:
        """Return the OpenAPI 3.1 document for the public API."""
        return self._get_json("/api/v1/openapi.json")

    def search_oa_papers(
        self,
        q: str | None = None,
        limit: int = 20,
        year: int | None = None,
    ) -> dict[str, Any]:
        """Search the open-access biomedical paper index.

        At least one of ``q`` or ``year`` is required. Results include a
        ready-to-paste BibTeX and RIS block plus a legal open-access link.
        """
        query = (q or "").strip()
        if year is not None:
            year = _as_int(year, "year")
            if not 1990 <= year <= 2027:
                raise ValueError("year must be between 1990 and 2027")
        if not query and year is None:
            raise ValueError("q or year is required")
        return self._get_json(
            "/api/v1/oa-papers/search",
            {"q": query or None, "year": year, "limit": _limit(limit)},
        )

    def paper_bibtex(self, slug: str) -> str:
        """Download one paper as standard BibTeX text."""
        return self._request(
            f"/api/v1/oa-papers/{urllib.parse.quote(_validate_slug(slug), safe='')}.bib",
            accept="application/x-bibtex, text/plain;q=0.9",
        )

    def paper_ris(self, slug: str) -> str:
        """Download one paper as standard RIS text."""
        return self._request(
            f"/api/v1/oa-papers/{urllib.parse.quote(_validate_slug(slug), safe='')}.ris",
            accept="application/x-research-info-systems, text/plain;q=0.9",
        )

    def search_mesh(self, q: str, limit: int = 20) -> dict[str, Any]:
        """Search NLM MeSH 2025 descriptors and return a PubMed query."""
        query = (q or "").strip()
        if not query:
            raise ValueError("q is required")
        return self._get_json(
            "/api/v1/mesh/search", {"q": query, "limit": _limit(limit)}
        )

    def search_oa_journals(
        self,
        q: str | None = None,
        limit: int = 20,
        country: str | None = None,
        no_apc: bool = False,
    ) -> dict[str, Any]:
        """Search the deduplicated DOAJ + OpenAlex open-access journal index."""
        query = (q or "").strip()
        country_value = (country or "").strip()
        if not query and not country_value and not no_apc:
            raise ValueError("q, country or no_apc is required")
        return self._get_json(
            "/api/v1/oa-journals/search",
            {
                "q": query or None,
                "country": country_value or None,
                "no_apc": bool(no_apc),
                "limit": _limit(limit),
            },
        )

    # ------------------------------------------------------------------ #
    # Calculators
    # ------------------------------------------------------------------ #
    def sample_size(self, **params: Any) -> dict[str, Any]:
        """Run a two-means, two-proportions or Schoenfeld sample-size calculation.

        Examples
        --------
        ``client.sample_size(type="two_means", delta=10, sd=20)``
        ``client.sample_size(type="schoenfeld", hr=0.7, event_rate=0.3)``
        """
        values = dict(params)
        typ = values.get("type")
        if typ not in SAMPLE_TYPES:
            raise ValueError("type must be two_means, two_proportions or schoenfeld")
        required = {
            "two_means": ("delta", "sd"),
            "two_proportions": ("p1", "p2"),
            "schoenfeld": ("hr",),
        }[str(typ)]
        _require(values, required)
        for name in ("alpha", "power"):
            if values.get(name) is not None:
                values[name] = _as_float(
                    values[name], name, minimum=0.0001, maximum=0.9999
                )
        if values.get("ratio") is not None:
            values["ratio"] = _as_float(
                values["ratio"], "ratio", minimum=0.01, maximum=100
            )
        if values.get("dropout") is not None:
            values["dropout"] = _as_float(
                values["dropout"], "dropout", minimum=0, maximum=0.9
            )
        return self._get_json("/api/v1/calculators/sample-size", values)

    def table2x2(self, **params: Any) -> dict[str, Any]:
        """Compute sensitivity, specificity, likelihood ratios, DOR and kappa."""
        _require(params, ("tp", "fp", "fn", "tn"))
        values = {
            name: _as_int(params[name], name, minimum=0)
            for name in ("tp", "fp", "fn", "tn")
        }
        if sum(values.values()) == 0:
            raise ValueError("the 2x2 table must contain at least one observation")
        return self._get_json("/api/v1/calculators/table2x2", values)

    def grade_risk(self, **params: Any) -> dict[str, Any]:
        """Compute GRADE absolute risk per 1,000 and NNT for OR, RR or HR."""
        _require(params, ("measure", "effect", "ci_low", "ci_high", "acr"))
        measure = str(params["measure"]).strip().upper()
        if measure not in GRADE_MEASURES:
            raise ValueError("measure must be OR, RR or HR")
        values: dict[str, Any] = {"measure": measure}
        for name in ("effect", "ci_low", "ci_high"):
            values[name] = _as_float(params[name], name, minimum=0.000001)
        values["acr"] = _as_float(
            params["acr"], "acr", minimum=0.000001, maximum=0.999999
        )
        if values["ci_low"] > values["ci_high"]:
            raise ValueError("ci_low must be <= ci_high")
        return self._get_json("/api/v1/calculators/grade-risk", values)
