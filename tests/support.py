"""Shared local HTTP mock for the unit tests.

The mock speaks only the endpoints of the public Jikeyan API, so the whole
suite runs offline and deterministically.
"""

from __future__ import annotations

import json
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


class MockState:
    def __init__(self) -> None:
        self.last: dict | None = None
        self.calls: list[dict] = []

    def reset(self) -> None:
        self.last = None
        self.calls.clear()


class _Handler(BaseHTTPRequestHandler):
    server_version = "JikeyanMock/1.0"

    def log_message(self, fmt: str, *args) -> None:  # noqa: A003
        return

    def _send(self, status: int, payload, content_type: str = "application/json") -> None:
        if isinstance(payload, (dict, list)):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        elif isinstance(payload, str):
            body = payload.encode("utf-8")
        else:
            body = payload
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)
        query = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        state: MockState = self.server.state  # type: ignore[attr-defined]
        state.last = {
            "path": path,
            "query": query,
            "headers": {key.lower(): value for key, value in self.headers.items()},
        }
        state.calls.append(state.last)

        if path == "/api/v1/health":
            self._send(
                200,
                {
                    "status": "ok",
                    "mode": "test",
                    "version": "test-pack",
                    "data_date": "2026-12-12",
                    "counts": {
                        "mesh_terms": 30956,
                        "clinical_mesh": 5000,
                        "study_designs": 6,
                        "oa_journals": 27063,
                        "oa_papers": 300000,
                        "shift_templates": 21,
                        "countries": 20,
                    },
                    "urls": {"total": 6775536},
                    "memory": {"alloc_mb": 1.0},
                },
            )
            return

        if path == "/api/v1/openapi.json":
            self._send(200, {"openapi": "3.1.0", "info": {"title": "mock"}})
            return

        if path == "/api/v1/oa-papers/search":
            q = query.get("q", [""])[0]
            year = int(query.get("year", ["0"])[0] or 0)
            if not q and not year:
                self._send(400, {"error": "q or year is required"})
                return
            self._send(
                200,
                {
                    "query": q,
                    "year": year,
                    "count": 1,
                    "items": [
                        {
                            "slug": "oa-w4415907988",
                            "title": "A synthetic paper title",
                            "year": 2026,
                            "topic": "Health Informatics",
                            "study_tag": "clinical",
                            "url": "https://global.jikeyan.cn/oa-papers/oa-w4415907988/",
                            "doi": "10.0000/synthetic",
                            "pmid": "",
                            "journal": "Synthetic Journal",
                            "authors_short": "Doe J; et al.",
                            "oa_url": "https://example.org/oa",
                            "bibtex": "@article{oa-w4415907988,\n  title = {A synthetic paper title}\n}\n",
                            "ris": "TY  - JOUR\r\nTI  - A synthetic paper title\r\nER  - \r\n",
                        }
                    ],
                },
            )
            return

        if path.startswith("/api/v1/oa-papers/") and path.endswith((".bib", ".ris")):
            slug = path[len("/api/v1/oa-papers/") :].rsplit(".", 1)[0]
            if slug == "missing":
                self._send(404, {"error": "paper not found", "slug": slug})
                return
            if path.endswith(".bib"):
                self._send(
                    200,
                    "@article{"
                    + slug
                    + ",\n  title = {A synthetic paper title}\n}\n",
                    "application/x-bibtex; charset=utf-8",
                )
            else:
                self._send(
                    200,
                    "TY  - JOUR\r\nTI  - A synthetic paper title\r\nER  - \r\n",
                    "application/x-research-info-systems; charset=utf-8",
                )
            return

        if path == "/api/v1/mesh/search":
            q = query.get("q", [""])[0]
            if not q:
                self._send(400, {"error": "q is required"})
                return
            if q == "server-error":
                self._send(500, {"error": "backend exploded"})
                return
            self._send(
                200,
                {
                    "query": q,
                    "count": 1,
                    "items": [
                        {
                            "ui": "D003920",
                            "term": "Diabetes Mellitus",
                            "slug": "d003920-diabetes-mellitus",
                            "tree": ["C18.452.394.750", "C19.246"],
                            "scope": "A synthetic scope note.",
                            "entries": [],
                            "url": "https://global.jikeyan.cn/mesh/d003920-diabetes-mellitus/",
                            "pubmed_query": '("Diabetes Mellitus"[MeSH Terms])',
                        }
                    ],
                },
            )
            return

        if path == "/api/v1/oa-journals/search":
            q = query.get("q", [""])[0]
            country = query.get("country", [""])[0]
            no_apc = query.get("no_apc", ["false"])[0]
            if not q and not country and no_apc not in ("true", "1"):
                self._send(400, {"error": "q, country or no_apc is required"})
                return
            self._send(
                200,
                {
                    "query": q,
                    "country": country,
                    "no_apc": no_apc in ("true", "1"),
                    "count": 1,
                    "items": [
                        {
                            "title": "SYNTHETIC OPEN JOURNAL",
                            "slug": "synthetic-open-journal",
                            "issn_l": "1234-5678",
                            "issn": ["1234-5678"],
                            "publisher": "Synthetic Press",
                            "country": country or "Testland",
                            "country_code": "TL",
                            "apc_status": "no_apc" if no_apc in ("true", "1") else "undisclosed",
                            "apc_usd": None,
                            "fields": ["Medicine"],
                            "homepage": "https://example.org/journal",
                            "url": "https://global.jikeyan.cn/oa-directory/synthetic-open-journal/",
                        }
                    ],
                },
            )
            return

        if path == "/api/v1/calculators/sample-size":
            typ = query.get("type", [""])[0]
            if typ not in ("two_means", "two_proportions", "schoenfeld"):
                self._send(400, {"error": "type must be two_means, two_proportions or schoenfeld"})
                return
            self._send(
                200,
                {
                    "type": typ,
                    "alpha": float(query.get("alpha", ["0.05"])[0]),
                    "power": float(query.get("power", ["0.8"])[0]),
                    "z_alpha_two_sided": 1.959964,
                    "z_power": 0.841621,
                    "dropout": float(query.get("dropout", ["0"])[0]),
                    "n_per_group": 64,
                    "n_group_2": 64,
                    "n_total": 128,
                    "formula": "mock formula",
                    "assumptions": ["mock assumption"],
                },
            )
            return

        if path == "/api/v1/calculators/table2x2":
            values = {name: int(query.get(name, ["0"])[0]) for name in ("tp", "fp", "fn", "tn")}
            if sum(values.values()) == 0:
                self._send(400, {"error": "the 2x2 table must contain at least one observation"})
                return
            self._send(
                200,
                {
                    **values,
                    "prevalence": 0.25,
                    "sensitivity": 0.8,
                    "specificity": 0.933333,
                    "ppv": 0.8,
                    "npv": 0.933333,
                    "lr_positive": 12.0,
                    "lr_negative": 0.214286,
                    "dor": 56.0,
                    "kappa": 0.733333,
                    "accuracy": 0.9,
                    "formula": "mock formula",
                },
            )
            return

        if path == "/api/v1/calculators/grade-risk":
            self._send(
                200,
                {
                    "measure": query.get("measure", [""])[0],
                    "effect": float(query.get("effect", ["0"])[0]),
                    "ci_low": float(query.get("ci_low", ["0"])[0]),
                    "ci_high": float(query.get("ci_high", ["0"])[0]),
                    "assumed_control_risk": float(query.get("acr", ["0"])[0]),
                    "risk_control": 0.15,
                    "risk_intervention": 0.112735,
                    "risk_intervention_ci_low": 0.088472,
                    "risk_intervention_ci_high": 0.142281,
                    "per_1000_control": 150.0,
                    "per_1000_intervention": 112.73,
                    "per_1000_intervention_ci_low": 88.47,
                    "per_1000_intervention_ci_high": 142.28,
                    "absolute_risk_reduction": 0.037265,
                    "nnt": 26.83,
                    "nnt_ci_low": 16.25,
                    "nnt_ci_high": 129.54,
                    "direction": "benefit",
                    "formula": "mock formula",
                },
            )
            return

        self._send(404, {"error": "unknown endpoint", "path": path})


class MockAPI:
    """Threaded mock server bound to an ephemeral localhost port."""

    def __init__(self) -> None:
        self.state = MockState()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.httpd.state = self.state  # type: ignore[attr-defined]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        host, port = self.httpd.server_address[:2]
        return f"http://{host}:{port}"

    def start(self) -> "MockAPI":
        self.thread.start()
        return self

    def stop(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)

    def __enter__(self) -> "MockAPI":
        return self.start()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop()
