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

    def _record(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)
        query = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        body = None
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            raw = self.rfile.read(length)
            try:
                body = json.loads(raw.decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                body = raw.decode("utf-8", "replace")
        state: MockState = self.server.state  # type: ignore[attr-defined]
        state.last = {
            "method": self.command,
            "path": path,
            "query": query,
            "body": body,
            "headers": {key.lower(): value for key, value in self.headers.items()},
        }
        state.calls.append(state.last)
        return path, query, state

    def _tool_key(self) -> str | None:
        """Return the presented bearer token, or 401 when it is missing/bad."""
        authorization = self.headers.get("Authorization") or ""
        if not authorization.startswith("Bearer "):
            self._send(401, {"error": "missing tool key"})
            return None
        key = authorization[len("Bearer ") :]
        if key == "revoke-me":
            self._send(401, {"error": f"invalid tool key: {key}"})
            return None
        return key

    def do_GET(self) -> None:  # noqa: N802
        path, query, state = self._record()

        if path == "/api/v1/tools/credits":
            if self._tool_key() is None:
                return
            self._send(
                200,
                {
                    "available_points": 56,
                    "frozen_points": 46,
                    "free_trial_used": True,
                    "keys": [
                        {"key_name": "default", "jobs": 1, "charged_points": 44}
                    ],
                    "ledger": [
                        {"entry_type": "grant", "points": 100},
                        {"entry_type": "settle", "points": -44},
                    ],
                },
            )
            return

        if path.startswith("/api/v1/tools/jobs/"):
            if self._tool_key() is None:
                return
            job_id = path[len("/api/v1/tools/jobs/") :]
            if job_id == "missing":
                self._send(404, {"error": "job not found"})
                return
            if job_id == "other-account":
                self._send(403, {"error": "job belongs to another account"})
                return
            if query.get("format", ["json"])[0] == "csv":
                self._send(
                    200,
                    "row,status,verdict,charged_points\n"
                    "1,verified,match,1\n"
                    "2,conflict_detected,evidence_conflict,1\n",
                    "text/csv; charset=utf-8",
                )
                return
            self._send(
                200,
                {
                    "job_id": job_id,
                    "status": "completed",
                    "total_rows": 4,
                    "processed_rows": 4,
                    "charged_points": 2,
                    "released_points": 2,
                    "frozen_points": 0,
                    "items": [
                        {"row": 1, "status": "verified", "charged_points": 1},
                        {"row": 2, "status": "conflict_detected", "charged_points": 1},
                        {"row": 3, "status": "not_found", "charged_points": 0},
                        {"row": 4, "status": "upstream_timeout", "charged_points": 0},
                    ],
                },
            )
            return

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

    def do_POST(self) -> None:  # noqa: N802
        path, query, state = self._record()
        body = state.last.get("body") if state.last else None
        if not isinstance(body, dict):
            self._send(400, {"error": "request body must be a JSON object"})
            return

        if path == "/api/v1/tools/reference-check/quotes":
            if self._tool_key() is None:
                return
            text = body.get("text")
            items = body.get("items")
            if isinstance(text, str):
                rows = [line for line in text.splitlines() if line.strip()]
            elif isinstance(items, list):
                rows = items
            else:
                self._send(400, {"error": "text or items is required"})
                return
            total = len(rows)
            checkable = max(0, total - 2)
            self._send(
                200,
                {
                    "quote_id": "quote_0001",
                    "total_rows": total,
                    "checkable_count": checkable,
                    "duplicate_count": min(2, total),
                    "insufficient_count": min(2, total),
                    "max_points": checkable,
                    "price_version": "2026-12-13",
                    "expires_at": "2026-12-13T12:00:00Z",
                },
            )
            return

        if path == "/api/v1/tools/reference-check/jobs":
            if self._tool_key() is None:
                return
            if not self.headers.get("Idempotency-Key"):
                self._send(400, {"error": "Idempotency-Key header is required"})
                return
            quote_id = body.get("quote_id")
            max_points = body.get("max_points")
            if not isinstance(quote_id, str) or not quote_id:
                self._send(400, {"error": "quote_id is required"})
                return
            if not isinstance(max_points, int) or isinstance(max_points, bool):
                self._send(400, {"error": "max_points must be an integer"})
                return
            if quote_id == "expired":
                self._send(410, {"error": "quote expired"})
                return
            if quote_id == "foreign":
                self._send(403, {"error": "quote belongs to another account"})
                return
            if quote_id == "poor":
                self._send(402, {"error": "insufficient points"})
                return
            self._send(
                202,
                {
                    "job_id": "job_0001",
                    "quote_id": quote_id,
                    "status": "queued",
                    "max_points": max_points,
                    "frozen_points": max_points,
                },
            )
            return

        if path == "/api/v1/tools/manuscript-review/quotes":
            if self._tool_key() is None:
                return
            text = body.get("text")
            blocks = body.get("blocks")
            services = body.get("services")
            if not isinstance(services, list) or not services:
                self._send(400, {"error": "services must be a non-empty list"})
                return
            if isinstance(text, str):
                rows = [line for line in text.splitlines() if line.strip()]
                echo = text if "echo-me" in text else None
            elif isinstance(blocks, list):
                rows = blocks
                echo = None
                for block in blocks:
                    for value in block.values():
                        if isinstance(value, str) and "echo-me" in value:
                            echo = value
                            break
                    if echo:
                        break
            else:
                self._send(400, {"error": "text or blocks is required"})
                return
            if echo:
                self._send(422, {"error": f"manuscript rejected: {echo}"})
                return
            checkable = max(0, len(rows) - 1)
            self._send(
                200,
                {
                    "quote_id": "msquote_0001",
                    "total_blocks": len(rows),
                    "checkable_count": checkable,
                    "services": services,
                    "max_points": checkable,
                    "price_version": "2026-12-13",
                    "expires_at": "2026-12-13T12:00:00Z",
                    "private_upload_consent": bool(body.get("private_upload_consent")),
                },
            )
            return

        if path == "/api/v1/tools/manuscript-review/jobs":
            if self._tool_key() is None:
                return
            if not self.headers.get("Idempotency-Key"):
                self._send(400, {"error": "Idempotency-Key header is required"})
                return
            quote_id = body.get("quote_id")
            max_points = body.get("max_points")
            if not isinstance(quote_id, str) or not quote_id:
                self._send(400, {"error": "quote_id is required"})
                return
            if not isinstance(max_points, int) or isinstance(max_points, bool):
                self._send(400, {"error": "max_points must be an integer"})
                return
            if quote_id == "expired":
                self._send(410, {"error": "quote expired"})
                return
            if quote_id == "poor":
                self._send(402, {"error": "insufficient points"})
                return
            self._send(
                202,
                {
                    "job_id": "msjob_0001",
                    "quote_id": quote_id,
                    "status": "queued",
                    "max_points": max_points,
                    "frozen_points": max_points,
                },
            )
            return

        if path == "/api/v1/tools/manuscript-review/recheck":
            if self._tool_key() is None:
                return
            parent = body.get("parent_job_id")
            if not isinstance(parent, str) or not parent:
                self._send(400, {"error": "parent_job_id is required"})
                return
            if parent == "missing":
                self._send(404, {"error": "parent job not found"})
                return
            if not isinstance(body.get("text"), str) and not isinstance(
                body.get("blocks"), list
            ):
                self._send(400, {"error": "text or blocks is required"})
                return
            self._send(
                202,
                {
                    "job_id": "msjob_0002",
                    "parent_job_id": parent,
                    "status": "queued",
                    "max_points": 3,
                    "frozen_points": 3,
                },
            )
            return

        self._send(404, {"error": "unknown endpoint", "path": path})

    def do_DELETE(self) -> None:  # noqa: N802
        path, _query, _state = self._record()
        prefix = "/api/v1/tools/manuscript-review/artifacts/"
        if path.startswith(prefix):
            if self._tool_key() is None:
                return
            artifact_id = path[len(prefix) :]
            if artifact_id == "missing":
                self._send(404, {"error": "artifact not found"})
                return
            self._send(200, {"artifact_id": artifact_id, "deleted": True})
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
