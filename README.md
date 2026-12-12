# jikeyan-open-api-sdk

**Zero-dependency Python and TypeScript/Node SDKs for the Jikeyan zero-auth open research API — 750,000 open-access papers, 30,956 MeSH descriptors, a 30,956 × 10 MeSH × design matrix, 27,063 × 2 OA journal kits, 609,758 shift pages, 20,431,056 indexable URLs and clinical calculators behind one small client.**

[![CI](https://github.com/871922384/jikeyan-open-api-sdk/actions/workflows/ci.yml/badge.svg)](https://github.com/871922384/jikeyan-open-api-sdk/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue.svg)](pyproject.toml)
[![Node 20+](https://img.shields.io/badge/node-%3E%3D20-brightgreen.svg)](js/package.json)
[![Runtime dependencies: 0](https://img.shields.io/badge/runtime%20dependencies-0-brightgreen.svg)](pyproject.toml)

The Jikeyan public API is a read-only, key-free REST surface over a large
open research reference set. This repository packages it twice with the same
method names and the same behaviour:

- **Python** — `jikeyan_api`, standard library only (`urllib.request`), CLI `jikeyan-api`.
- **TypeScript / Node.js** — ESM, native `fetch`, complete `.d.ts` declarations, CLI `jikeyan-api`.

Both clients are thin: they validate parameters locally, encode URLs correctly,
map HTTP failures to typed errors, and return the API's JSON unchanged. No API
key, account, cookie, telemetry or `.env` file is involved.

> **Scope.** Bibliographic and methodological reference only. This is not a
> clinical decision-making tool. It carries no patient-level records, performs
> no access-control circumvention, publishes no commercial citation metrics or
> journal ordering, and implies no institutional endorsement. The calculators
> are research-methods utilities, not medical guidance.

---

## Contents

- [What the API covers](#what-the-api-covers)
- [Install](#install)
- [Quick start: Python](#quick-start-python)
- [Quick start: Node.js](#quick-start-nodejs)
- [Endpoint reference](#endpoint-reference)
- [Command line](#command-line)
- [Eight-language MeSH × design links](#eight-language-mesh--design-links)
- [OA journal kits and shift comparisons](#oa-journal-kits-and-shift-comparisons)
- [Errors and timeouts](#errors-and-timeouts)
- [Tests and CI](#tests-and-ci)
- [Ecosystem](#ecosystem)
- [Data sources and release boundaries](#data-sources-and-release-boundaries)
- [中文摘要](#中文摘要)
- [License](#license)

---

## What the API covers

| Surface | Records | Public entry point |
| --- | ---: | --- |
| Open-access biomedical papers | **750,000** | `https://global.jikeyan.cn/en/oa-papers/` |
| NLM MeSH descriptors | **30,956** | `https://global.jikeyan.cn/en/mesh/` |
| MeSH × study-design matrix | **30,956 × 10 designs × 8 locales** | `https://global.jikeyan.cn/en/mesh/` |
| Deduplicated DOAJ + OpenAlex OA journals | **27,063** | `https://global.jikeyan.cn/en/oa-directory/` |
| OA journal kits | **27,063 × 2** (checklist + submission kit) | `https://global.jikeyan.cn/en/oa-directory/` |
| Shift-schedule pages | **609,758** (40 countries, 2026–2028) | `https://jipaiban.junshian.cn/en/shift-hub/` |
| Indexable URLs across the four public domains | **20,431,056** | static 133,888 + dynamic Go SSR 20,297,168 |

The REST surface is described by its own OpenAPI 3.1 document at
`https://global.jikeyan.cn/api/v1/openapi.json`. The API is zero-auth and
CORS-enabled for `GET`, `HEAD` and `OPTIONS`.

## Install

### Python

```bash
python3 -m pip install .            # from this checkout
# or, once the package is on PyPI:
python3 -m pip install jikeyan-open-api-sdk
```

The distribution is `jikeyan-open-api-sdk`, the import package is
`jikeyan_api`, and the console script is `jikeyan-api`. Python 3.10 or newer;
no runtime dependencies.

### Node.js

```bash
npm install ./js                    # from this checkout
# or, once the package is on npm:
npm install jikeyan-open-api-sdk
```

Node.js 20 or newer. The package is pure ESM and has no dependencies.

## Quick start: Python

```python
from jikeyan_api import JikeyanClient

client = JikeyanClient()                     # https://global.jikeyan.cn, 15 s timeout
# client = JikeyanClient("http://127.0.0.1:8080")   # any compatible deployment

health = client.health()
print(health["counts"]["oa_papers"])         # 300000

papers = client.search_oa_papers("heart failure", limit=5)
for paper in papers["items"]:
    print(paper["year"], paper["title"], paper["url"])
    print(paper["bibtex"])                   # ready-to-paste citation

bib = client.paper_bibtex("oa-w4415907988")  # plain BibTeX text
ris = client.paper_ris("oa-w4415907988")     # plain RIS text

mesh = client.search_mesh("diabetes", limit=5)
print(mesh["items"][0]["pubmed_query"])      # ("Diabetes Mellitus"[MeSH Terms])

journals = client.search_oa_journals(country="Italy", no_apc=True, limit=10)
print(journals["items"][0]["apc_status"])

print(client.sample_size(type="two_means", delta=10, sd=20))
print(client.table2x2(tp=40, fp=10, fn=10, tn=140))
print(client.grade_risk(measure="OR", effect=0.72, ci_low=0.55, ci_high=0.94, acr=0.15))
```

Every method returns the decoded JSON object except `paper_bibtex()` and
`paper_ris()`, which return text.

## Quick start: Node.js

```js
import { JikeyanClient } from "jikeyan-open-api-sdk";

const client = new JikeyanClient();          // 15 s timeout, native fetch
const health = await client.health();
console.log(health.counts.oa_papers);        // 300000

const papers = await client.searchOaPapers({ q: "heart failure", limit: 5 });
for (const paper of papers.items) {
  console.log(paper.year, paper.title);
  console.log(paper.bibtex);
}

const bib = await client.paperBibtex("oa-w4415907988");
const mesh = await client.searchMesh({ q: "diabetes", limit: 5 });
const journals = await client.searchOaJournals({ country: "Italy", noApc: true });
const sample = await client.sampleSize({ type: "two_means", delta: 10, sd: 20 });
const table = await client.table2x2({ tp: 40, fp: 10, fn: 10, tn: 140 });
const grade = await client.gradeRisk({
  measure: "OR", effect: 0.72, ci_low: 0.55, ci_high: 0.94, acr: 0.15,
});
```

JavaScript uses camelCase (`searchOaPapers`, `noApc`, `gradeRisk`) while the
wire parameters remain exactly the API's snake_case names. TypeScript
definitions ship in `js/index.d.ts`.

## Endpoint reference

| Python | Node.js | HTTP |
| --- | --- | --- |
| `health()` | `health()` | `GET /api/v1/health` |
| `openapi()` | `openapi()` | `GET /api/v1/openapi.json` |
| `search_oa_papers(q, limit=20, year=None)` | `searchOaPapers({ q, limit, year })` | `GET /api/v1/oa-papers/search` |
| `paper_bibtex(slug)` | `paperBibtex(slug)` | `GET /api/v1/oa-papers/{slug}.bib` |
| `paper_ris(slug)` | `paperRis(slug)` | `GET /api/v1/oa-papers/{slug}.ris` |
| `search_mesh(q, limit=20)` | `searchMesh({ q, limit })` | `GET /api/v1/mesh/search` |
| `search_oa_journals(q=None, limit=20, country=None, no_apc=False)` | `searchOaJournals({ q, limit, country, noApc })` | `GET /api/v1/oa-journals/search` |
| `sample_size(**params)` | `sampleSize(params)` | `GET /api/v1/calculators/sample-size` |
| `table2x2(**params)` | `table2x2(params)` | `GET /api/v1/calculators/table2x2` |
| `grade_risk(**params)` | `gradeRisk(params)` | `GET /api/v1/calculators/grade-risk` |

`limit` is always `1..100` (default 20). Paper search needs `q` or `year`
(1990–2027). Journal search needs `q`, `country` or `no_apc=true`.

### Calculators

| `type` | Required parameters | Optional |
| --- | --- | --- |
| `two_means` | `delta`, `sd` | `alpha`, `power`, `ratio`, `dropout` |
| `two_proportions` | `p1`, `p2` | `alpha`, `power`, `ratio`, `dropout` |
| `schoenfeld` | `hr` | `alpha`, `power`, `ratio`, `event_rate` |

`table2x2` requires `tp`, `fp`, `fn`, `tn`. `grade_risk` requires `measure`
(`OR`/`RR`/`HR`), `effect`, `ci_low`, `ci_high` and `acr` (`0 < acr < 1`).

## Command line

The same script name is installed by both packages.

```bash
jikeyan-api health
jikeyan-api papers "heart failure" --limit 5
jikeyan-api --json papers cancer --year 2024
jikeyan-api bibtex oa-w4415907988
jikeyan-api ris oa-w4415907988
jikeyan-api mesh diabetes --limit 5
jikeyan-api journals --country Italy --no-apc
jikeyan-api sample-size --type two_means --delta 10 --sd 20
jikeyan-api table2x2 --tp 40 --fp 10 --fn 10 --tn 140
jikeyan-api grade-risk --measure OR --effect 0.72 \
  --ci-low 0.55 --ci-high 0.94 --acr 0.15
```

Global flags: `--json`, `--base-url`, `--timeout` (seconds), `--version`.

Exit codes: `0` success, `1` API or connection failure, `2` invalid input.
`--json` emits the full response with stable key ordering.

## Eight-language MeSH × design links

`build_mesh_design_url()` is offline and needs no HTTP request. It returns all
eight locale URLs plus a best-effort PubMed search link:

```python
from jikeyan_api import build_mesh_design_url

links = build_mesh_design_url("d003920-diabetes-mellitus", "rct", lang="ja")
print(links.url)
# https://global.jikeyan.cn/ja/mesh/d003920-diabetes-mellitus/design/rct/
print(links.urls["zh"])   # unprefixed Chinese default
print(links.urls["en"])
print(links.pubmed)       # https://pubmed.ncbi.nlm.nih.gov/?term=...
```

```js
import { buildMeshDesignUrl } from "jikeyan-open-api-sdk";

const links = buildMeshDesignUrl("d003920-diabetes-mellitus", "rct", { lang: "ja" });
console.log(links.url, links.urls.zh, links.pubmed);
```

Locales: `zh`, `en`, `ja`, `es`, `de`, `ko`, `fr`, `pt`.
Designs: `rct`, `meta-analysis`, `systematic-review`, `cohort`,
`case-control`, `cross-sectional`, `diagnostic`, `survival`,
`prediction-model`, `case-report`. The PubMed link is a convenience query
derived from the slug; for the exact NLM query use `pubmed_query` from
`search_mesh()`.

## OA journal kits and shift comparisons

Two more offline helpers cover the journal-kit pages and the shift comparison
matrix. Both return all eight locales and need no HTTP request.

```python
from jikeyan_api import build_oa_journal_kit_url, build_shift_compare_url

kit = build_oa_journal_kit_url("synthetic-open-journal", "checklist", "en")
print(kit.url)
# https://global.jikeyan.cn/en/oa-directory/synthetic-open-journal/checklist/

comparison = build_shift_compare_url(
    "two_shift_12h_2on2off", "three_shift_8h", year=2027, lang="en"
)
print(comparison.url)
# https://jipaiban.junshian.cn/en/shift-hub/compare/two_shift_12h_2on2off-vs-three_shift_8h/2027/
```

```js
import { buildOaJournalKitUrl, buildShiftCompareUrl } from "jikeyan-open-api-sdk";

const kit = buildOaJournalKitUrl("synthetic-open-journal", "submission-kit", { lang: "de" });
const compared = buildShiftCompareUrl("two_shift_12h_2on2off", "three_shift_8h", { year: 2027 });
```

`kit` accepts `checklist` or `submission-kit`. Shift patterns use the public
`[a-z0-9_]` slugs and the year must be 2026, 2027 or 2028.

## Errors and timeouts

Python:

```python
from jikeyan_api import JikeyanAPIError, JikeyanConnectionError

try:
    client.paper_bibtex("not-a-paper")
except JikeyanAPIError as exc:
    print(exc.status, exc.message, exc.payload)
except JikeyanConnectionError as exc:
    print("offline:", exc)
```

Node.js:

```js
import { JikeyanAPIError, JikeyanConnectionError } from "jikeyan-open-api-sdk";

try {
  await client.paperBibtex("not-a-paper");
} catch (error) {
  if (error instanceof JikeyanAPIError) console.log(error.status, error.detail);
  else if (error instanceof JikeyanConnectionError) console.log("offline");
  else throw error;
}
```

Both clients accept a custom origin and timeout, so they can be pointed at a
staging deployment or a local mock. No retries are performed automatically;
callers decide their own backoff.

## Tests and CI

Both suites run against a local `http.server` / `node:http` mock and never
touch the public internet.

```bash
python3 -m unittest discover -s tests -v
(cd js && npm test)                 # node --test
```

The Python suite covers every endpoint, URL encoding, local validation, error
status propagation, CLI output and exit codes, the eight-language link builder,
the journal-kit and shift-comparison builders, repository red lines and the
public URL allowlist. The Node suite mirrors the
same behaviour with `node:test`.

CI runs Python 3.10–3.13 and Node.js 20/22, then builds a wheel and
smoke-tests the console script.

## Ecosystem

This SDK is the 26th repository in the Jikeyan open-source series; the local
build is complete and publication is pending. The wider ecosystem:

- [`jikeyan-research-mcp`](https://github.com/871922384/jikeyan-research-mcp) —
  25 no-auth MCP tools, 8 CC-BY-4.0 datasets, 151 tests.
- [`jikeyan-agent-skills`](https://github.com/871922384/jikeyan-agent-skills) —
  17 cross-platform `SKILL.md` agent skills.
- 24 public tool repositories and a GitHub profile hub already cover
  biostatistics CLIs, reporting checklists, OA journal and shift-schedule data.

The SDK deliberately stays small: if you need the data as files or as MCP
tools, use those repositories; if you need typed HTTP access, use this one.

## Data sources and release boundaries

Upstream metadata: DOAJ (CC0), OpenAlex (CC0), Europe PMC public metadata and
NLM MeSH (public domain). Bibliographic fields are returned as the API
publishes them; no values are invented or re-scored locally.

Hard boundaries enforced by the test suite:

- No commercial citation metrics, journal partitioning or ordering claims.
- No subscription or access-control circumvention.
- No patient-level records and no collection of personal health information.
- No institutional endorsement and no medical guidance.
- No payroll or settlement calculations; shift data is scheduling metadata only.

The package license is MIT. Upstream data keeps its own licenses.

## 中文摘要

`jikeyan-open-api-sdk` 是极科研开放科研 REST API 的零依赖 Python 与
TypeScript/Node SDK，同时提供同名 CLI。直连
`https://global.jikeyan.cn/api/v1/*`，无需 API Key、账号或 Cookie。

- 覆盖 **750,000** 篇开放获取生物医学文献、**30,956** 条 NLM MeSH
  描述词、**30,956 × 10** 研究设计矩阵、**27,063** 本 DOAJ + OpenAlex
  去重 OA 期刊及其 **27,063 × 2** 期刊套件、**609,758** 条排班页与
  **40 国 2026–2028** 倒班日历；四域名线上可索引 URL 共
  **20,431,056** 条（动态 20,297,168 + 静态 133,888）。
- Python 仅用标准库（`urllib.request`），Node 使用原生 `fetch`；两边均为
  零运行时依赖，方法名一一对应。
- 支持健康检查、OpenAPI、文献检索、BibTeX/RIS 下载、MeSH 检索、期刊
  检索、样本量、2×2 表与 GRADE 绝对风险计算。
- `build_mesh_design_url()` 离线生成 8 语种 MeSH × 研究设计链接与 PubMed
  检索直链。
- 全部测试使用本地 mock HTTP 服务，CI 不依赖外网；Python 与 Node 测试
  套件均覆盖错误码、URL 编码、CLI 退出码与合规红线。
- 仅用于文献与方法学参考，不构成诊疗建议；不含患者级数据，不做访问控制
  规避，不提供商业引文指标或期刊排序。

## License

MIT © 2026 Rex. See [LICENSE](LICENSE).
