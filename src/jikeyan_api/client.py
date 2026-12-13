"""HTTP client for the Jikeyan open research API.

Only the Python standard library is used. Public metadata and calculator
methods are zero-auth and map one-to-one to endpoints of
``https://global.jikeyan.cn/api/v1/``. The optional hosted reference-check
methods use a separate origin (``https://api.jikeyan.cn`` by default) and a
tool API key supplied by the caller.
"""

from __future__ import annotations

import gzip
import json
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any, Mapping

DEFAULT_BASE_URL = "https://global.jikeyan.cn"
DEFAULT_TOOL_BASE_URL = "https://api.jikeyan.cn"
DEFAULT_TIMEOUT = 15.0
USER_AGENT = (
    "jikeyan-open-api-sdk/1.4.0 "
    "(+https://github.com/871922384/jikeyan-open-api-sdk)"
)

TOOL_API_KEY_ENV = "JIKEYAN_TOOL_API_KEY"
TOOL_BASE_URL_ENV = "JIKEYAN_TOOL_BASE_URL"
QUOTE_FORMATS = ("auto", "text", "ris", "bibtex", "csv")
TOOL_OUTPUT_FORMATS = ("json", "csv")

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


class JikeyanToolKeyError(JikeyanError):
    """A hosted tool call was attempted without a configured tool API key."""


def _scrub(value: Any, secret: str) -> Any:
    """Return ``value`` with every occurrence of ``secret`` replaced.

    API keys must never reach a log, a ``repr`` or an error string, even when
    an upstream service echoes the credential back in its body.
    """
    if not secret:
        return value
    if isinstance(value, str):
        return value.replace(secret, "***")
    if isinstance(value, dict):
        return {key: _scrub(item, secret) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_scrub(item, secret) for item in value]
    return value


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


def _validate_identifier(value: Any, name: str) -> str:
    text = str(value or "").strip()
    if not text or len(text) > 128:
        raise ValueError(f"{name} must be a non-empty identifier")
    for char in text:
        if not (char.isalnum() or char in "-_"):
            raise ValueError(f"{name} may contain only letters, digits, hyphens and underscores")
    return text


def _require(params: Mapping[str, Any], names: tuple[str, ...]) -> None:
    missing = [name for name in names if params.get(name) is None]
    if missing:
        raise ValueError("missing required parameter(s): " + ", ".join(missing))


def _scrub_all(value: Any, secrets: list[str]) -> Any:
    """Return ``value`` with every supplied secret replaced by ``***``."""
    for secret in secrets:
        value = _scrub(value, secret)
    return value


def _optional_text(value: Any, name: str, *, limit: int = 120) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if len(text) > limit:
        raise ValueError(f"{name} must be at most {limit} characters")
    return text


def _manuscript_services(services: Any) -> list[str]:
    if isinstance(services, (str, bytes)) or not isinstance(services, (list, tuple)):
        raise ValueError("services must be a non-empty sequence of service names")
    if not services:
        raise ValueError("services must be a non-empty sequence of service names")
    cleaned: list[str] = []
    for index, service in enumerate(services):
        if not isinstance(service, str):
            raise ValueError(f"service {index} must be a string")
        cleaned.append(_validate_identifier(service, f"service {index}"))
    return cleaned


def _manuscript_content(blocks_or_text: Any) -> tuple[dict[str, Any], list[str]]:
    """Split manuscript input into a request body fragment and scrub secrets."""
    if isinstance(blocks_or_text, str):
        text = blocks_or_text.strip()
        if not text:
            raise ValueError("manuscript text is required")
        return {"text": text}, [text]
    if isinstance(blocks_or_text, (list, tuple)):
        if not blocks_or_text:
            raise ValueError("at least one manuscript block is required")
        blocks: list[dict[str, Any]] = []
        secrets: list[str] = []
        for index, block in enumerate(blocks_or_text):
            if not isinstance(block, Mapping):
                raise ValueError(f"manuscript block {index} must be an object")
            record = dict(block)
            blocks.append(record)
            for value in record.values():
                if isinstance(value, str) and value.strip():
                    secrets.append(value.strip())
        return {"blocks": blocks}, secrets
    raise ValueError("blocks_or_text must be a string or a sequence of blocks")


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
    tool_api_key:
        Optional key for the hosted reference-check tools. When omitted the
        ``JIKEYAN_TOOL_API_KEY`` environment variable is used.
    tool_base_url:
        Origin of the hosted tool service. The trailing slash is optional.
    """

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        user_agent: str = USER_AGENT,
        tool_api_key: str | None = None,
        tool_base_url: str | None = None,
    ) -> None:
        if not base_url.startswith(("http://", "https://")):
            raise ValueError("base_url must start with http:// or https://")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        tool_origin = (tool_base_url or os.environ.get(TOOL_BASE_URL_ENV) or DEFAULT_TOOL_BASE_URL).strip()
        if not tool_origin.startswith(("http://", "https://")):
            raise ValueError("tool_base_url must start with http:// or https://")
        self.base_url = base_url.rstrip("/")
        self.timeout = float(timeout)
        self.user_agent = user_agent
        self.tool_base_url = tool_origin.rstrip("/")
        self._tool_api_key = (tool_api_key or os.environ.get(TOOL_API_KEY_ENV) or "").strip()

    def __repr__(self) -> str:
        return (
            f"JikeyanClient(base_url={self.base_url!r}, "
            f"tool_base_url={self.tool_base_url!r}, "
            f"tool_key_configured={self.has_tool_api_key})"
        )

    @property
    def has_tool_api_key(self) -> bool:
        """Whether a hosted tool API key is configured (never the key itself)."""
        return bool(self._tool_api_key)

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
    # Hosted tool transport
    # ------------------------------------------------------------------ #
    def _tool_headers(
        self, extra: Mapping[str, str] | None = None
    ) -> dict[str, str]:
        key = self._tool_api_key
        if not key:
            raise JikeyanToolKeyError(
                "a hosted tool API key is required; pass tool_api_key=... or set "
                f"{TOOL_API_KEY_ENV}. The zero-auth read methods need no key."
            )
        headers = {
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
            "Authorization": f"Bearer {key}",
            "User-Agent": self.user_agent,
        }
        headers.update(extra or {})
        return headers

    def _tool_request(
        self,
        method: str,
        path: str,
        *,
        body: Mapping[str, Any] | None = None,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        accept: str = "application/json",
    ) -> str:
        query = _clean_params(params or {})
        url = self.tool_base_url + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        request_headers = self._tool_headers(headers)
        request_headers["Accept"] = accept
        data: bytes | None = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            request_headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            url, data=data, headers=request_headers, method=method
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
            body_text = exc.read().decode("utf-8", "replace")
            payload: Any = None
            try:
                payload = json.loads(body_text)
            except json.JSONDecodeError:
                payload = None
            if isinstance(payload, dict):
                message = str(
                    payload.get("error") or payload.get("message") or body_text[:300]
                )
            else:
                message = body_text[:300] or exc.reason
            raise JikeyanAPIError(
                exc.code,
                _scrub(message, self._tool_api_key),
                path=path,
                payload=_scrub(payload, self._tool_api_key),
            ) from exc
        except urllib.error.URLError as exc:
            raise JikeyanConnectionError(
                f"cannot reach {self.tool_base_url}: {_scrub(str(exc.reason), self._tool_api_key)}"
            ) from exc
        except TimeoutError as exc:
            raise JikeyanConnectionError(
                f"request to {self.tool_base_url} timed out after {self.timeout:g}s"
            ) from exc

    def _tool_json(
        self,
        method: str,
        path: str,
        *,
        body: Mapping[str, Any] | None = None,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        text = self._tool_request(
            method, path, body=body, params=params, headers=headers
        )
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise JikeyanAPIError(
                None, "response is not valid JSON", path=path, payload=text[:300]
            ) from exc
        if not isinstance(payload, dict):
            raise JikeyanAPIError(
                None, "response JSON is not an object", path=path, payload=payload
            )
        return payload

    def _manuscript_json(
        self,
        method: str,
        path: str,
        *,
        body: Mapping[str, Any],
        secrets: list[str] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        """Hosted manuscript call whose errors never echo the manuscript."""
        try:
            return self._tool_json(method, path, body=body, headers=headers)
        except JikeyanAPIError as exc:
            hidden = secrets or []
            raise JikeyanAPIError(
                exc.status,
                _scrub_all(exc.message, hidden),
                path=exc.path,
                payload=_scrub_all(exc.payload, hidden),
            ) from exc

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

    # ------------------------------------------------------------------ #
    # Hosted reference-check tools (optional tool API key)
    # ------------------------------------------------------------------ #
    def quote_reference_check(
        self, items_or_text: Any, format: str = "auto"
    ) -> dict[str, Any]:
        """Parse and deduplicate a bibliography for a free, non-binding quote.

        ``items_or_text`` is either the raw pasted bibliography (string) or a
        sequence of mapping rows. ``format`` is ``auto``, ``text``, ``ris``,
        ``bibtex`` or ``csv``. No points are spent by this call.
        """
        fmt = str(format or "auto").strip().lower()
        if fmt not in QUOTE_FORMATS:
            raise ValueError("format must be one of: " + ", ".join(QUOTE_FORMATS))
        body: dict[str, Any] = {"format": fmt}
        if isinstance(items_or_text, str):
            text = items_or_text.strip()
            if not text:
                raise ValueError("reference text is required")
            body["text"] = text
        elif isinstance(items_or_text, (list, tuple)):
            if not items_or_text:
                raise ValueError("at least one reference item is required")
            items: list[dict[str, Any]] = []
            for index, item in enumerate(items_or_text):
                if not isinstance(item, Mapping):
                    raise ValueError(f"reference item {index} must be an object")
                items.append(dict(item))
            body["items"] = items
        else:
            raise ValueError("items_or_text must be a string or a sequence of items")
        return self._tool_json(
            "POST", "/api/v1/tools/reference-check/quotes", body=body
        )

    def create_reference_check_job(
        self,
        quote_id: str,
        max_points: int,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Freeze ``max_points`` and start a hosted reference-check job.

        When ``idempotency_key`` is omitted a random UUID is generated so that
        a retried call cannot create a second job. The call spends credits:
        only invoke it after an explicit user confirmation.
        """
        quote = _validate_identifier(quote_id, "quote_id")
        points = _as_int(max_points, "max_points", minimum=1)
        key = str(idempotency_key or "").strip() or str(uuid.uuid4())
        if len(key) > 200 or any(char.isspace() for char in key):
            raise ValueError("idempotency_key must be 1-200 characters without spaces")
        return self._tool_json(
            "POST",
            "/api/v1/tools/reference-check/jobs",
            body={"quote_id": quote, "max_points": points},
            headers={"Idempotency-Key": key},
        )

    def get_reference_check_job(
        self, job_id: str, output_format: str = "json"
    ) -> dict[str, Any] | str:
        """Read a job's progress and item-by-item evidence for free.

        ``output_format`` is ``json`` (default, returns a dict) or ``csv``
        (returns the raw CSV text). Repeated reads never spend credits.
        """
        job = _validate_identifier(job_id, "job_id")
        fmt = str(output_format or "json").strip().lower()
        if fmt not in TOOL_OUTPUT_FORMATS:
            raise ValueError("output_format must be json or csv")
        path = f"/api/v1/tools/jobs/{urllib.parse.quote(job, safe='')}"
        if fmt == "csv":
            return self._tool_request(
                "GET",
                path,
                params={"format": "csv"},
                accept="text/csv, text/plain;q=0.9",
            )
        return self._tool_json("GET", path, params={"format": "json"})

    def get_tool_credits(self) -> dict[str, Any]:
        """Return available and frozen points plus recent ledger entries."""
        return self._tool_json("GET", "/api/v1/tools/credits")

    # ------------------------------------------------------------------ #
    # Hosted manuscript-review tools (optional tool API key)
    # ------------------------------------------------------------------ #
    def quote_manuscript_review(
        self,
        blocks_or_text: Any,
        services: Any,
        private_upload_consent: bool = False,
        study_type: str | None = None,
        reporting_standard: str | None = None,
    ) -> dict[str, Any]:
        """Price a manuscript review for the requested services for free.

        ``blocks_or_text`` is either the manuscript text (string) or a
        sequence of mapping blocks. ``services`` is a non-empty sequence of
        service identifiers. ``private_upload_consent`` must be set when the
        caller allows the manuscript to be stored by the hosted service. No
        points are spent by this call.
        """
        body, secrets = _manuscript_content(blocks_or_text)
        body["services"] = _manuscript_services(services)
        body["private_upload_consent"] = bool(private_upload_consent)
        study = _optional_text(study_type, "study_type")
        if study:
            body["study_type"] = study
        standard = _optional_text(reporting_standard, "reporting_standard")
        if standard:
            body["reporting_standard"] = standard
        return self._manuscript_json(
            "POST",
            "/api/v1/tools/manuscript-review/quotes",
            body=body,
            secrets=secrets,
        )

    def create_manuscript_review_job(
        self,
        quote_id: str,
        max_points: int,
        confirm_spend: bool = False,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Freeze ``max_points`` and start a hosted manuscript-review job.

        The call refuses to run unless ``confirm_spend=True`` because it
        spends credits. When ``idempotency_key`` is omitted a random UUID is
        generated so that a retried call cannot create a second job.
        """
        if confirm_spend is not True:
            raise ValueError(
                "create_manuscript_review_job freezes credits; "
                "pass confirm_spend=True to continue"
            )
        quote = _validate_identifier(quote_id, "quote_id")
        points = _as_int(max_points, "max_points", minimum=1)
        key = str(idempotency_key or "").strip() or str(uuid.uuid4())
        if len(key) > 200 or any(char.isspace() for char in key):
            raise ValueError("idempotency_key must be 1-200 characters without spaces")
        return self._manuscript_json(
            "POST",
            "/api/v1/tools/manuscript-review/jobs",
            body={"quote_id": quote, "max_points": points},
            headers={"Idempotency-Key": key},
        )

    def recheck_manuscript_review(
        self,
        parent_job_id: str,
        blocks_or_text: Any,
        confirm_spend: bool = False,
    ) -> dict[str, Any]:
        """Re-run a review against a parent job after a manuscript revision.

        The call refuses to run unless ``confirm_spend=True`` because it
        spends credits.
        """
        if confirm_spend is not True:
            raise ValueError(
                "recheck_manuscript_review freezes credits; "
                "pass confirm_spend=True to continue"
            )
        parent = _validate_identifier(parent_job_id, "parent_job_id")
        body, secrets = _manuscript_content(blocks_or_text)
        body["parent_job_id"] = parent
        return self._manuscript_json(
            "POST",
            "/api/v1/tools/manuscript-review/recheck",
            body=body,
            secrets=secrets,
        )

    def delete_manuscript_artifact(self, artifact_id: str) -> dict[str, Any]:
        """Delete one hosted manuscript artifact and return the receipt."""
        artifact = _validate_identifier(artifact_id, "artifact_id")
        path = (
            "/api/v1/tools/manuscript-review/artifacts/"
            + urllib.parse.quote(artifact, safe="")
        )
        text = self._tool_request("DELETE", path)
        if not text.strip():
            return {"artifact_id": artifact, "deleted": True}
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise JikeyanAPIError(
                None, "response is not valid JSON", path=path, payload=text[:300]
            ) from exc
        if not isinstance(payload, dict):
            raise JikeyanAPIError(
                None, "response JSON is not an object", path=path, payload=payload
            )
        return payload
