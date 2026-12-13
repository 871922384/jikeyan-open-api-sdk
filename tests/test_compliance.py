"""Repository-wide release gates: red lines, URL allowlist and metadata."""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

try:  # Python 3.11+
    import tomllib  # type: ignore[import-not-found]
except ModuleNotFoundError:  # Python 3.10
    tomllib = None  # type: ignore[assignment]

sys.path.insert(0, str(Path(__file__).resolve().parent))
import support  # noqa: E402,F401

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {
    ".git",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    ".venv",
    "venv",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
}
TEXT_SUFFIXES = {
    ".py",
    ".md",
    ".mjs",
    ".js",
    ".ts",
    ".json",
    ".toml",
    ".yml",
    ".yaml",
    ".txt",
    ".cff",
}

BANNED = [
    (r"\bimpact factor", "citation metric claim"),
    (r"\bjournal citation reports\b", "citation metric claim"),
    (r"\bjcr\b", "citation metric claim"),
    (r"中科院分区", "journal partition claim"),
    (r"\bcas quartile\b", "journal partition claim"),
    (r"\bpaywall\b", "access-control circumvention language"),
    (r"\bmedical advice\b", "medical advice language"),
    (r"\bclinical advice\b", "medical advice language"),
    (r"\btreatment recommendation", "treatment recommendation language"),
    (r"\bhospital endorsement\b", "institutional endorsement language"),
    (r"\bsalary\b", "payroll language"),
    (r"\bpatient-level data\b", "patient data language"),
    (r"\bprotected health information\b", "patient data language"),
    (r"\bzotero\b", "third-party endorsement language"),
    (r"\bguaranteed cure", "efficacy claim"),
    (r"\branked journals\b", "journal ranking language"),
    (r"\bjournal ranking\b", "journal ranking language"),
]

JIKEYAN_URL_RE = re.compile(r"https?://(?:(?:global|api)\.)?jikeyan\.cn[^\s)`>\"'\]]*")
ALLOWED_PREFIXES = (
    "https://global.jikeyan.cn",
    "https://api.jikeyan.cn",
    "https://jikeyan.cn",
)
ALLOWED_PATHS = (
    "/api/v1/",
    "/en/tools/",
    "/mesh/",
    "/oa-papers/",
    "/oa-directory/",
    "/en/mesh/",
    "/en/oa-papers/",
    "/en/oa-directory/",
    "/ja/oa-directory/",
    "/es/oa-directory/",
    "/de/oa-directory/",
    "/ko/oa-directory/",
    "/fr/oa-directory/",
    "/pt/oa-directory/",
    "/ja/mesh/",
    "/es/mesh/",
    "/de/mesh/",
    "/ko/mesh/",
    "/fr/mesh/",
    "/pt/mesh/",
)


def iter_files() -> list[Path]:
    files: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        if path == Path(__file__).resolve():
            continue
        if path.suffix.lower() in TEXT_SUFFIXES or path.name in {"LICENSE", ".gitignore"}:
            files.append(path)
    return files


class ComplianceTest(unittest.TestCase):
    def test_red_line_scan_is_clean(self) -> None:
        hits: list[str] = []
        for path in iter_files():
            text = path.read_text(encoding="utf-8", errors="replace")
            for pattern, reason in BANNED:
                for match in re.finditer(pattern, text, flags=re.IGNORECASE):
                    line = text.count("\n", 0, match.start()) + 1
                    hits.append(f"{path.relative_to(ROOT)}:{line}: {reason}")
        self.assertEqual(hits, [], "\n" + "\n".join(hits))

    def test_jikeyan_urls_stay_on_known_paths(self) -> None:
        bad: list[str] = []
        for path in iter_files():
            text = path.read_text(encoding="utf-8", errors="replace")
            for match in JIKEYAN_URL_RE.finditer(text):
                url = match.group(0).rstrip(".,;:`*")
                if not url.startswith(ALLOWED_PREFIXES):
                    bad.append(f"{path.relative_to(ROOT)}: {url}")
                    continue
                rest = url.split("jikeyan.cn", 1)[1]
                if rest and rest[0] not in "/?#":
                    bad.append(f"{path.relative_to(ROOT)}: {url}")
                    continue
                if rest and not any(rest.startswith(allowed) for allowed in ALLOWED_PATHS):
                    bad.append(f"{path.relative_to(ROOT)}: {url}")
        self.assertEqual(bad, [], "\n" + "\n".join(bad))

    def test_readme_states_phase_five_scale(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for token in ("750,000", "30,956", "27,063", "20,431,056", "609,758"):
            self.assertIn(token, readme)

    def test_python_package_declares_zero_runtime_dependencies(self) -> None:
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        if tomllib is None:
            self.assertIn('dependencies = []', text)
            self.assertIn('name = "jikeyan-open-api-sdk"', text)
            self.assertIn('requires-python = ">=3.10"', text)
            return
        data = tomllib.loads(text)
        project = data["project"]
        self.assertEqual(project["dependencies"], [])
        self.assertEqual(project["name"], "jikeyan-open-api-sdk")
        self.assertEqual(project["requires-python"], ">=3.10")
        self.assertEqual(project["scripts"]["jikeyan-api"], "jikeyan_api.cli:main")

    def test_node_package_is_zero_dependency_esm(self) -> None:
        data = json.loads((ROOT / "js" / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(data["type"], "module")
        self.assertNotIn("dependencies", data)
        self.assertEqual(data["engines"]["node"], ">=20")
        self.assertEqual(data["bin"]["jikeyan-api"], "./bin/jikeyan-api.mjs")

    def test_mit_license_present(self) -> None:
        text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", text)
        self.assertIn("Permission is hereby granted", text)


if __name__ == "__main__":
    unittest.main()
