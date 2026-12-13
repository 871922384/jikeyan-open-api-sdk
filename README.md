# jikeyan-open-api-sdk

**Zero-dependency Python and TypeScript/Node SDKs for the Jikeyan open research API — 750,000 open-access papers, 30,956 MeSH descriptors, a 30,956 × 10 MeSH × design matrix, 27,063 × 2 OA journal kits, 609,758 shift pages, 20,431,056 indexable URLs and clinical calculators behind one small client. Version 1.4.0 adds opt-in hosted manuscript-review tools on top of the reference-check client.**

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
map HTTP failures to typed errors, and return the API's JSON unchanged. The
public read methods need no API key, account, cookie, telemetry or `.env` file.
The optional reference-check tools described below are the only methods that
use a credential, and they never run unless you supply one explicitly.

> **Scope.** Bibliographic and methodological reference only. This is not a
> clinical decision-making tool. It carries no patient-level records, performs
> no access-control circumvention, publishes no commercial citation metrics or
> journal ordering, and implies no institutional endorsement. The calculators
> are research-methods utilities, not medical guidance. The hosted tools check
> bibliographic metadata only; they do not judge whether a paper supports a
> manuscript's claim.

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
- [Hosted reference-check tools](#hosted-reference-check-tools)
- [Hosted manuscript review](#hosted-manuscript-review)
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
CORS-enabled for `GET`, `HEAD` and `OPTIONS`. The optional hosted
reference-check endpoints live on a separate origin, `https://api.jikeyan.cn`.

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
| `quote_reference_check(items_or_text, format="auto")` | `quoteReferenceCheck(itemsOrText, { format })` | `POST /api/v1/tools/reference-check/quotes` |
| `create_reference_check_job(quote_id, max_points, idempotency_key=None)` | `createReferenceCheckJob({ quoteId, maxPoints, idempotencyKey })` | `POST /api/v1/tools/reference-check/jobs` |
| `get_reference_check_job(job_id, output_format="json")` | `getReferenceCheckJob(jobId, { outputFormat })` | `GET /api/v1/tools/jobs/{job_id}` |
| `get_tool_credits()` | `getToolCredits()` | `GET /api/v1/tools/credits` |
| `quote_manuscript_review(blocks_or_text, services, private_upload_consent=False, study_type=None, reporting_standard=None)` | `quoteManuscriptReview(blocksOrText, services, { privateUploadConsent, studyType, reportingStandard })` | `POST /api/v1/tools/manuscript-review/quotes` |
| `create_manuscript_review_job(quote_id, max_points, confirm_spend=False, idempotency_key=None)` | `createManuscriptReviewJob({ quoteId, maxPoints, confirmSpend, idempotencyKey })` | `POST /api/v1/tools/manuscript-review/jobs` |
| `recheck_manuscript_review(parent_job_id, blocks_or_text, confirm_spend=False)` | `recheckManuscriptReview(parentJobId, blocksOrText, { confirmSpend })` | `POST /api/v1/tools/manuscript-review/recheck` |
| `delete_manuscript_artifact(artifact_id)` | `deleteManuscriptArtifact(artifactId)` | `DELETE /api/v1/tools/manuscript-review/artifacts/{artifact_id}` |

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

Global flags: `--json`, `--base-url`, `--timeout` (seconds), `--version`,
plus `--tool-api-key` and `--tool-base-url` for the hosted tools.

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

## Hosted reference-check tools

The methods above are zero-auth and free. The four methods below call the
hosted reference-check service instead (`https://api.jikeyan.cn` by default)
and need a tool API key. They are opt-in: without a key the client raises
before sending any request, and the public read methods keep working.

```python
client = JikeyanClient("http://127.0.0.1:8080")       # public reads, no key
hosted = JikeyanClient(tool_api_key="...")           # or JIKEYAN_TOOL_API_KEY
```

```js
const hosted = new JikeyanClient({ toolApiKey: process.env.JIKEYAN_TOOL_API_KEY });
```

Configuration:

| Setting | Python | Node.js |
| --- | --- | --- |
| Key | `tool_api_key=` or `JIKEYAN_TOOL_API_KEY` | `toolApiKey` or `JIKEYAN_TOOL_API_KEY` |
| Origin | `tool_base_url=` or `JIKEYAN_TOOL_BASE_URL` | `toolBaseUrl` or `JIKEYAN_TOOL_BASE_URL` |

### Quote, run, read

```python
quote = hosted.quote_reference_check(pasted_bibliography)         # format="auto"
quote = hosted.quote_reference_check([{"title": "...", "year": 2024}], format="csv")

job = hosted.create_reference_check_job(quote["quote_id"], quote["max_points"])
report = hosted.get_reference_check_job(job["job_id"])            # dict
table = hosted.get_reference_check_job(job["job_id"], "csv")      # raw CSV text
credits = hosted.get_tool_credits()
```

```js
const quote = await hosted.quoteReferenceCheck(pastedBibliography, { format: "auto" });
const job = await hosted.createReferenceCheckJob({
  quoteId: quote.quote_id,
  maxPoints: quote.max_points,
});
const report = await hosted.getReferenceCheckJob(job.job_id);
const table = await hosted.getReferenceCheckJob(job.job_id, { outputFormat: "csv" });
const credits = await hosted.getToolCredits();
```

- **`quote_reference_check`** parses and deduplicates the input locally on the
  service, returns `quote_id`, `total_rows`, `checkable_count`,
  `duplicate_count`, `insufficient_count`, `max_points` and `expires_at`, and
  spends nothing.
- **`create_reference_check_job`** freezes `max_points` and returns a
  `job_id`. It spends credits, so call it only after the user confirms the
  quote. When `idempotency_key` is omitted the client generates a UUID, so a
  retried call cannot create a second job.
- **`get_reference_check_job`** is free and repeatable. `json` returns the
  decoded object; `csv` returns the raw export and is best kept as a file.
- **`get_tool_credits`** is free and returns available and frozen points plus
  the recent ledger.

`format` accepts `auto`, `text`, `ris`, `bibtex` or `csv`. `output_format`
accepts `json` or `csv`. Credits are metered by the service: rows it can
evidence are charged, while insufficient fields, missing results and upstream
timeouts are released. Rejected calls surface as `JikeyanAPIError` with status
`402` (insufficient points), `403` (quote or job owned by another account) or
`410` (expired quote).

### Command line

```bash
export JIKEYAN_TOOL_API_KEY=...                      # or pass --tool-api-key

jikeyan-api ref-quote "Doe J. 2020. Title. Journal."
jikeyan-api ref-quote --format ris < references.ris   # stdin is accepted
jikeyan-api ref-run quote_0001 --max-points 46 --confirm-spend
jikeyan-api ref-job job_0001                          # json progress
jikeyan-api ref-job job_0001 --format csv
jikeyan-api ref-credits
```

`ref-run` refuses to spend credits unless `--confirm-spend` is present.
Exit code `2` covers a missing key or a missing confirmation. Neither client
ever prints the key: it stays out of `repr()`, `toString()`, error messages and
the mocked responses used in the tests, and any value an upstream service
echoes back is replaced with `***`.

## Hosted manuscript review

The manuscript-review service uses the same hosted origin and tool API key as
the reference-check tools. It prices a manuscript, starts a metered review,
rechecks a revised draft against an earlier job, and deletes stored artifacts.
The manuscript is sent only to the hosted origin; the public read methods stay
zero-auth.

```python
hosted = JikeyanClient(tool_api_key="...")           # or JIKEYAN_TOOL_API_KEY

quote = hosted.quote_manuscript_review(
    manuscript_text,
    ["clarity", "consistency"],
    private_upload_consent=True,
    study_type="rct",
    reporting_standard="CONSORT",
)
job = hosted.create_manuscript_review_job(
    quote["quote_id"], quote["max_points"], confirm_spend=True
)
revised = hosted.recheck_manuscript_review(
    job["job_id"], revised_text, confirm_spend=True
)
hosted.delete_manuscript_artifact("art_0001")
```

```js
const quote = await hosted.quoteManuscriptReview(
  manuscriptText,
  ["clarity", "consistency"],
  {
    privateUploadConsent: true,
    studyType: "rct",
    reportingStandard: "CONSORT",
  },
);
const job = await hosted.createManuscriptReviewJob({
  quoteId: quote.quote_id,
  maxPoints: quote.max_points,
  confirmSpend: true,
});
const revised = await hosted.recheckManuscriptReview(job.job_id, revisedText, {
  confirmSpend: true,
});
await hosted.deleteManuscriptArtifact("art_0001");
```

`blocks_or_text` accepts either the full manuscript text (string) or a
sequence of mapping blocks. `services` is a non-empty list of service
identifiers. `private_upload_consent` must be set when the caller allows the
hosted service to store the manuscript; it defaults to `False`.

Both spending methods refuse to run unless `confirm_spend=True` (Python) or
`confirmSpend: true` (Node.js) is passed, and that check happens before any
network call. `create_manuscript_review_job` also generates a UUID
`Idempotency-Key` when none is supplied, so a retry cannot create a second
job.

### Command line

```bash
jikeyan-api ms-quote --service clarity --service consistency < manuscript.txt
jikeyan-api ms-quote "Doe J. manuscript text" --service clarity --private-upload-consent
jikeyan-api ms-run msquote_0001 --max-points 12 --confirm-spend
jikeyan-api ms-recheck msjob_0001 --confirm-spend < revised.txt
jikeyan-api ms-delete art_0001
```

`ms-run` and `ms-recheck` freeze credits and exit with code `2` unless
`--confirm-spend` is present. Neither the tool key nor the submitted
manuscript is echoed in errors or CLI output; any value the service reflects
back is replaced with `***`.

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

Hosted tool calls add one error type: `JikeyanToolKeyError` (both languages) is
raised locally before any request when no tool key is configured, so it never
reaches the network. The CLI reports it as invalid input (exit code `2`), while
`402`, `403`, `410` and connection failures arrive as `JikeyanAPIError` or
`JikeyanConnectionError` (exit code `1`).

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

The hosted tools add offline mock tests in both languages for the bearer header,
the generated and explicit `Idempotency-Key`, JSON and CSV job retrieval, the
`402`/`403`/`410` paths, the zero-key error message, and key redaction in
`repr()`, `toString()`, CLI stderr and API error payloads. The manuscript-review
suite adds the four `ms-*` commands, the `--confirm-spend` gate before any
request, the `private_upload_consent` flag, artifact deletion, and redaction of
both the tool key and the submitted manuscript.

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
TypeScript/Node SDK，同时提供同名 CLI。当前版本 **1.4.0**。公开读取接口直连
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
- 可选托管核验：`quote_reference_check()` 免费报价，
  `create_reference_check_job()` 冻结点数建任务（默认自动生成 UUID
  `Idempotency-Key`），`get_reference_check_job()` 免费读取 JSON/CSV 结果，
  `get_tool_credits()` 查询余额。需显式提供 `tool_api_key` 或
  `JIKEYAN_TOOL_API_KEY`，默认域名为 `https://api.jikeyan.cn`；未配置密钥时
  在发出请求前即报错，公开读取接口完全不受影响。
- CLI 另增 `ref-quote`、`ref-run`、`ref-job`、`ref-credits` 四个子命令，
  `ref-run` 必须显式 `--confirm-spend` 才会扣点；密钥不会出现在 `repr`、
  日志、错误信息或命令行输出中，上游回显的值统一替换为 `***`。
- 托管稿件评审：`quote_manuscript_review()` 免费报价，
  `create_manuscript_review_job()` 与 `recheck_manuscript_review()` 冻结
  点数建任务（均须显式 `confirm_spend=True`），
  `delete_manuscript_artifact()` 删除已存产物；CLI 对应
  `ms-quote`、`ms-run`、`ms-recheck`、`ms-delete`，`ms-run` 与
  `ms-recheck` 同样必须 `--confirm-spend`。工具密钥与稿件正文都不会出现在
  错误或输出中，上游回显内容统一替换为 `***`。
- `build_mesh_design_url()` 离线生成 8 语种 MeSH × 研究设计链接与 PubMed
  检索直链。
- 全部测试使用本地 mock HTTP 服务，CI 不依赖外网；Python 与 Node 测试
  套件均覆盖错误码、URL 编码、CLI 退出码、鉴权头、幂等键与合规红线。
- 仅用于文献与方法学参考，不构成诊疗建议；不含患者级数据，不做访问控制
  规避，不提供商业引文指标或期刊排序。

## License

MIT © 2026 Rex. See [LICENSE](LICENSE).
