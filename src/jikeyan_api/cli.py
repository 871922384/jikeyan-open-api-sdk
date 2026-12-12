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
    JikeyanAPIError,
    JikeyanClient,
    JikeyanConnectionError,
    JikeyanError,
)
from .mesh import MESH_DESIGNS, MESH_LANGUAGES, build_mesh_design_url

__version__ = "1.1.0"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jikeyan-api",
        description=(
            "Query the Jikeyan zero-auth open research API: OA papers, MeSH "
            "descriptors, OA journals and clinical calculators."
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
    else:  # pragma: no cover - argparse enforces the command list
        raise ValueError(f"unknown command: {args.command}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        client = JikeyanClient(base_url=args.base_url, timeout=args.timeout)
        return _dispatch(args, client)
    except ValueError as exc:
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
