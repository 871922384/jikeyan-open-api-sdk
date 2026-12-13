"""Command-line interface for the Jikeyan public API."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Sequence

from .client import (
    DEFAULT_BASE_URL,
    DEFAULT_TIMEOUT,
    DEFAULT_TOOL_BASE_URL,
    TOOL_API_KEY_ENV,
    TOOL_BASE_URL_ENV,
    JikeyanAPIError,
    JikeyanClient,
    JikeyanConnectionError,
    JikeyanError,
    JikeyanToolKeyError,
)
from .mesh import MESH_DESIGNS, MESH_LANGUAGES, build_mesh_design_url

__version__ = "1.4.0"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jikeyan-api",
        description=(
            "Query the Jikeyan open research API: OA papers, MeSH "
            "descriptors, OA journals, clinical calculators and the optional "
            "hosted reference-check tools."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the full JSON response instead of a compact summary",
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get("JIKEYAN_API_BASE", DEFAULT_BASE_URL),
        help="API origin (default: %(default)s)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help="request timeout in seconds (default: %(default)s)",
    )
    parser.add_argument(
        "--tool-api-key",
        default=os.environ.get(TOOL_API_KEY_ENV),
        metavar="KEY",
        help=f"hosted tool API key (default: ${TOOL_API_KEY_ENV})",
    )
    parser.add_argument(
        "--tool-base-url",
        default=os.environ.get(TOOL_BASE_URL_ENV, DEFAULT_TOOL_BASE_URL),
        help="hosted tool origin (default: %(default)s)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("health", help="service status, record counts and URL inventory")

    papers = sub.add_parser("papers", help="search the open-access paper index")
    papers.add_argument("q", nargs="?", help="title keywords")
    papers.add_argument("--year", type=int, help="publication year (1990-2027)")
    papers.add_argument("--limit", type=int, default=20, help="1-100 (default: 20)")

    bibtex = sub.add_parser("bibtex", help="download one paper as BibTeX")
    bibtex.add_argument("slug", help="paper slug")

    ris = sub.add_parser("ris", help="download one paper as RIS")
    ris.add_argument("slug", help="paper slug")

    mesh = sub.add_parser("mesh", help="search NLM MeSH descriptors")
    mesh.add_argument("q", help="MeSH term, entry term or UI")
    mesh.add_argument("--limit", type=int, default=20, help="1-100 (default: 20)")

    journals = sub.add_parser("journals", help="search the OA journal directory")
    journals.add_argument("q", nargs="?", help="title, ISSN, publisher or subject")
    journals.add_argument("--country", help="country name or ISO code")
    journals.add_argument("--no-apc", action="store_true", help="keep only journals without an APC")
    journals.add_argument("--limit", type=int, default=20, help="1-100 (default: 20)")

    sample = sub.add_parser("sample-size", help="sample-size calculator")
    sample.add_argument(
        "--type",
        required=True,
        choices=("two_means", "two_proportions", "schoenfeld"),
        help="calculation type",
    )
    sample.add_argument("--alpha", type=float)
    sample.add_argument("--power", type=float)
    sample.add_argument("--ratio", type=float)
    sample.add_argument("--dropout", type=float)
    sample.add_argument("--delta", type=float, help="two_means: mean difference")
    sample.add_argument("--sd", type=float, help="two_means: standard deviation")
    sample.add_argument("--p1", type=float, help="two_proportions: group 1 proportion")
    sample.add_argument("--p2", type=float, help="two_proportions: group 2 proportion")
    sample.add_argument("--hr", type=float, help="schoenfeld: hazard ratio")
    sample.add_argument("--event-rate", type=float, help="schoenfeld: event probability")

    table = sub.add_parser("table2x2", help="diagnostic 2x2 accuracy measures")
    for name in ("tp", "fp", "fn", "tn"):
        table.add_argument(f"--{name}", type=int, required=True)

    grade = sub.add_parser("grade-risk", help="GRADE absolute risk and NNT")
    grade.add_argument("--measure", required=True, choices=("OR", "RR", "HR"))
    grade.add_argument("--effect", type=float, required=True)
    grade.add_argument("--ci-low", type=float, required=True)
    grade.add_argument("--ci-high", type=float, required=True)
    grade.add_argument("--acr", type=float, required=True)

    links = sub.add_parser("mesh-design-url", help="build eight-language MeSH x design links")
    links.add_argument("slug", help="MeSH descriptor slug")
    links.add_argument("design", choices=MESH_DESIGNS, help="study design")
    links.add_argument("--lang", default="en", choices=MESH_LANGUAGES, help="preferred locale")

    quote = sub.add_parser("ref-quote", help="free parse, dedup and quote for a bibliography")
    quote.add_argument("text", nargs="?", help="pasted bibliography text (or pipe via stdin)")
    quote.add_argument("--text", dest="text_option", help="pasted bibliography text")
    quote.add_argument(
        "--format",
        default="auto",
        choices=("auto", "text", "ris", "bibtex", "csv"),
        help="input format (default: auto)",
    )

    run = sub.add_parser("ref-run", help="start a hosted job (spends credits)")
    run.add_argument("quote_id", help="quote_id returned by ref-quote")
    run.add_argument("--max-points", type=int, required=True, help="credit cap for this job")
    run.add_argument("--idempotency-key", help="retry-safe key (a UUID is generated by default)")
    run.add_argument(
        "--confirm-spend",
        action="store_true",
        help="required: acknowledges that this call freezes credits",
    )

    job = sub.add_parser("ref-job", help="free read of a hosted job")
    job.add_argument("job_id", help="job_id returned by ref-run")
    job.add_argument("--format", default="json", choices=("json", "csv"), help="output format")

    sub.add_parser("ref-credits", help="free credit balance and recent ledger")

    ms_quote = sub.add_parser("ms-quote", help="free quote for a manuscript review")
    ms_quote.add_argument("text", nargs="?", help="manuscript text (or pipe via stdin)")
    ms_quote.add_argument("--text", dest="text_option", help="manuscript text")
    ms_quote.add_argument(
        "--service",
        dest="services",
        action="append",
        required=True,
        metavar="NAME",
        help="review service to price (repeatable)",
    )
    ms_quote.add_argument(
        "--private-upload-consent",
        action="store_true",
        help="allow the hosted service to store the manuscript",
    )
    ms_quote.add_argument("--study-type", help="study design, for example rct")
    ms_quote.add_argument("--reporting-standard", help="reporting standard, for example CONSORT")

    ms_run = sub.add_parser("ms-run", help="start a manuscript review (spends credits)")
    ms_run.add_argument("quote_id", help="quote_id returned by ms-quote")
    ms_run.add_argument("--max-points", type=int, required=True, help="credit cap for this job")
    ms_run.add_argument("--idempotency-key", help="retry-safe key (a UUID is generated by default)")
    ms_run.add_argument(
        "--confirm-spend",
        action="store_true",
        help="required: acknowledges that this call freezes credits",
    )

    ms_recheck = sub.add_parser(
        "ms-recheck", help="recheck a revised manuscript (spends credits)"
    )
    ms_recheck.add_argument("parent_job_id", help="job_id of the earlier review")
    ms_recheck.add_argument("text", nargs="?", help="revised manuscript text (or pipe via stdin)")
    ms_recheck.add_argument("--text", dest="text_option", help="revised manuscript text")
    ms_recheck.add_argument(
        "--confirm-spend",
        action="store_true",
        help="required: acknowledges that this call freezes credits",
    )

    ms_delete = sub.add_parser("ms-delete", help="delete a hosted manuscript artifact")
    ms_delete.add_argument("artifact_id", help="artifact_id to delete")
    return parser


def _dump(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))


def _print_health(payload: dict[str, Any]) -> None:
    counts = payload.get("counts") or {}
    urls = payload.get("urls") or {}
    print(f"status: {payload.get('status', 'unknown')}")
    print(f"version: {payload.get('version', '')}")
    print(f"data_date: {payload.get('data_date', '')}")
    for name in ("oa_papers", "mesh_terms", "clinical_mesh", "oa_journals", "study_designs"):
        if name in counts:
            print(f"{name}: {counts[name]}")
    if "total" in urls:
        print(f"total_dynamic_urls: {urls['total']}")


def _print_papers(payload: dict[str, Any]) -> None:
    for item in payload.get("items") or []:
        print(f"{item.get('slug', '')}\t{item.get('year', '')}\t{item.get('title', '')}")
    print(f"count: {payload.get('count', 0)}")


def _print_mesh(payload: dict[str, Any]) -> None:
    for item in payload.get("items") or []:
        print(f"{item.get('ui', '')}\t{item.get('term', '')}\t{item.get('slug', '')}")
    print(f"count: {payload.get('count', 0)}")


def _print_journals(payload: dict[str, Any]) -> None:
    for item in payload.get("items") or []:
        print(
            f"{item.get('issn_l', '')}\t{item.get('title', '')}\t"
            f"{item.get('country', '')}\t{item.get('apc_status', '')}"
        )
    print(f"count: {payload.get('count', 0)}")


def _print_sample(payload: dict[str, Any]) -> None:
    for name in ("type", "alpha", "power", "dropout", "n_per_group", "n_group_2", "n_total", "events"):
        if name in payload:
            print(f"{name}: {payload[name]}")


def _print_table(payload: dict[str, Any]) -> None:
    for name in (
        "sensitivity",
        "specificity",
        "ppv",
        "npv",
        "lr_positive",
        "lr_negative",
        "dor",
        "kappa",
        "accuracy",
    ):
        if name in payload:
            print(f"{name}: {payload[name]}")


def _print_grade(payload: dict[str, Any]) -> None:
    for name in (
        "measure",
        "risk_control",
        "risk_intervention",
        "per_1000_control",
        "per_1000_intervention",
        "absolute_risk_reduction",
        "nnt",
        "direction",
    ):
        if name in payload:
            print(f"{name}: {payload[name]}")


def _print_quote(payload: dict[str, Any]) -> None:
    for name in (
        "quote_id",
        "total_rows",
        "checkable_count",
        "duplicate_count",
        "insufficient_count",
        "max_points",
        "price_version",
        "expires_at",
    ):
        if name in payload:
            print(f"{name}: {payload[name]}")


def _print_job_created(payload: dict[str, Any]) -> None:
    for name in ("job_id", "status", "max_points", "frozen_points", "created_at"):
        if name in payload:
            print(f"{name}: {payload[name]}")


def _print_job(payload: dict[str, Any]) -> None:
    for name in (
        "job_id",
        "status",
        "total_rows",
        "processed_rows",
        "charged_points",
        "released_points",
        "frozen_points",
        "created_at",
        "updated_at",
    ):
        if name in payload:
            print(f"{name}: {payload[name]}")


def _print_credits(payload: dict[str, Any]) -> None:
    for name in ("available_points", "frozen_points", "free_trial_used"):
        if name in payload:
            print(f"{name}: {payload[name]}")
    ledger = payload.get("ledger") or []
    if ledger:
        print(f"ledger_entries: {len(ledger)}")


def _print_ms_quote(payload: dict[str, Any]) -> None:
    for name in (
        "quote_id",
        "total_blocks",
        "checkable_count",
        "services",
        "max_points",
        "price_version",
        "expires_at",
    ):
        if name in payload:
            value = payload[name]
            if isinstance(value, list):
                value = ",".join(str(item) for item in value)
            print(f"{name}: {value}")


def _print_ms_deleted(payload: dict[str, Any]) -> None:
    for name in ("artifact_id", "deleted"):
        if name in payload:
            print(f"{name}: {payload[name]}")


def _dispatch(args: argparse.Namespace, client: JikeyanClient) -> int:
    if args.command == "health":
        payload = client.health()
        _dump(payload) if args.json else _print_health(payload)
    elif args.command == "papers":
        payload = client.search_oa_papers(args.q, limit=args.limit, year=args.year)
        _dump(payload) if args.json else _print_papers(payload)
    elif args.command == "bibtex":
        text = client.paper_bibtex(args.slug)
        if args.json:
            _dump({"slug": args.slug, "bibtex": text})
        else:
            sys.stdout.write(text if text.endswith("\n") else text + "\n")
    elif args.command == "ris":
        text = client.paper_ris(args.slug)
        if args.json:
            _dump({"slug": args.slug, "ris": text})
        else:
            sys.stdout.write(text if text.endswith("\n") else text + "\n")
    elif args.command == "mesh":
        payload = client.search_mesh(args.q, limit=args.limit)
        _dump(payload) if args.json else _print_mesh(payload)
    elif args.command == "journals":
        payload = client.search_oa_journals(
            args.q, limit=args.limit, country=args.country, no_apc=args.no_apc
        )
        _dump(payload) if args.json else _print_journals(payload)
    elif args.command == "sample-size":
        params: dict[str, Any] = {"type": args.type}
        for name in ("alpha", "power", "ratio", "dropout", "delta", "sd", "p1", "p2", "hr", "event_rate"):
            value = getattr(args, name)
            if value is not None:
                params[name] = value
        payload = client.sample_size(**params)
        _dump(payload) if args.json else _print_sample(payload)
    elif args.command == "table2x2":
        payload = client.table2x2(tp=args.tp, fp=args.fp, fn=args.fn, tn=args.tn)
        _dump(payload) if args.json else _print_table(payload)
    elif args.command == "grade-risk":
        payload = client.grade_risk(
            measure=args.measure,
            effect=args.effect,
            ci_low=args.ci_low,
            ci_high=args.ci_high,
            acr=args.acr,
        )
        _dump(payload) if args.json else _print_grade(payload)
    elif args.command == "mesh-design-url":
        links = build_mesh_design_url(
            args.slug, args.design, lang=args.lang, base_url=args.base_url
        )
        _dump(links.as_dict()) if args.json else print(links.url)
    elif args.command == "ref-quote":
        text = args.text_option or args.text
        if not text:
            if sys.stdin.isatty():
                raise ValueError("ref-quote requires TEXT or piped stdin")
            text = sys.stdin.read()
        if not text.strip():
            raise ValueError("reference text is empty")
        payload = client.quote_reference_check(text, format=args.format)
        _dump(payload) if args.json else _print_quote(payload)
    elif args.command == "ref-run":
        if not args.confirm_spend:
            raise ValueError(
                "ref-run freezes credits; re-run with --confirm-spend to continue"
            )
        payload = client.create_reference_check_job(
            args.quote_id, args.max_points, args.idempotency_key
        )
        _dump(payload) if args.json else _print_job_created(payload)
    elif args.command == "ref-job":
        payload = client.get_reference_check_job(args.job_id, output_format=args.format)
        if isinstance(payload, str):
            if args.json:
                _dump({"job_id": args.job_id, "csv": payload})
            else:
                sys.stdout.write(payload if payload.endswith("\n") else payload + "\n")
        else:
            _dump(payload) if args.json else _print_job(payload)
    elif args.command == "ref-credits":
        payload = client.get_tool_credits()
        _dump(payload) if args.json else _print_credits(payload)
    elif args.command == "ms-quote":
        text = args.text_option or args.text
        if not text:
            if sys.stdin.isatty():
                raise ValueError("ms-quote requires TEXT or piped stdin")
            text = sys.stdin.read()
        if not text.strip():
            raise ValueError("manuscript text is empty")
        payload = client.quote_manuscript_review(
            text,
            args.services,
            private_upload_consent=args.private_upload_consent,
            study_type=args.study_type,
            reporting_standard=args.reporting_standard,
        )
        _dump(payload) if args.json else _print_ms_quote(payload)
    elif args.command == "ms-run":
        if not args.confirm_spend:
            raise ValueError(
                "ms-run freezes credits; re-run with --confirm-spend to continue"
            )
        payload = client.create_manuscript_review_job(
            args.quote_id,
            args.max_points,
            confirm_spend=True,
            idempotency_key=args.idempotency_key,
        )
        _dump(payload) if args.json else _print_job_created(payload)
    elif args.command == "ms-recheck":
        if not args.confirm_spend:
            raise ValueError(
                "ms-recheck freezes credits; re-run with --confirm-spend to continue"
            )
        text = args.text_option or args.text
        if not text:
            if sys.stdin.isatty():
                raise ValueError("ms-recheck requires TEXT or piped stdin")
            text = sys.stdin.read()
        if not text.strip():
            raise ValueError("manuscript text is empty")
        payload = client.recheck_manuscript_review(
            args.parent_job_id, text, confirm_spend=True
        )
        _dump(payload) if args.json else _print_job_created(payload)
    elif args.command == "ms-delete":
        payload = client.delete_manuscript_artifact(args.artifact_id)
        _dump(payload) if args.json else _print_ms_deleted(payload)
    else:  # pragma: no cover - argparse enforces the command list
        raise ValueError(f"unknown command: {args.command}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        client = JikeyanClient(
            base_url=args.base_url,
            timeout=args.timeout,
            tool_api_key=args.tool_api_key,
            tool_base_url=args.tool_base_url,
        )
        return _dispatch(args, client)
    except ValueError as exc:
        print(f"jikeyan-api: {exc}", file=sys.stderr)
        return 2
    except JikeyanToolKeyError as exc:
        print(f"jikeyan-api: {exc}", file=sys.stderr)
        return 2
    except JikeyanAPIError as exc:
        print(f"jikeyan-api: {exc}", file=sys.stderr)
        return 1
    except JikeyanConnectionError as exc:
        print(f"jikeyan-api: {exc}", file=sys.stderr)
        return 1
    except JikeyanError as exc:  # pragma: no cover - defensive base class
        print(f"jikeyan-api: {exc}", file=sys.stderr)
        return 1
