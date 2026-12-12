import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { createServer } from "node:http";
import { after, before, beforeEach, test } from "node:test";
import { promisify } from "node:util";
import { fileURLToPath } from "node:url";

import {
  DESIGN_QUERIES,
  JikeyanAPIError,
  JikeyanClient,
  buildMeshDesignUrl,
  buildOaJournalKitUrl,
  buildShiftCompareUrl,
} from "../index.mjs";

const execFileAsync = promisify(execFile);
const CLI_PATH = fileURLToPath(new URL("../bin/jikeyan-api.mjs", import.meta.url));

async function runCli(args) {
  try {
    const { stdout, stderr } = await execFileAsync(process.execPath, [CLI_PATH, ...args], {
      encoding: "utf8",
    });
    return { status: 0, stdout, stderr };
  } catch (error) {
    return { status: error.code ?? 1, stdout: error.stdout ?? "", stderr: error.stderr ?? "" };
  }
}

let server;
let baseUrl;
let client;
let last = null;

function send(res, status, payload, contentType = "application/json") {
  const body = typeof payload === "string" ? payload : JSON.stringify(payload);
  res.writeHead(status, { "Content-Type": contentType, "Content-Length": Buffer.byteLength(body) });
  res.end(body);
}

function route(req, res) {
  const url = new URL(req.url, "http://localhost");
  const path = decodeURIComponent(url.pathname);
  last = { path, query: url.searchParams, headers: req.headers };

  if (path === "/api/v1/health") {
    return send(res, 200, {
      status: "ok",
      mode: "test",
      version: "test-pack",
      data_date: "2026-12-12",
      counts: { mesh_terms: 30956, clinical_mesh: 5000, study_designs: 6, oa_journals: 27063, oa_papers: 300000 },
      urls: { total: 6775536 },
    });
  }
  if (path === "/api/v1/openapi.json") {
    return send(res, 200, { openapi: "3.1.0", info: { title: "mock" } });
  }
  if (path === "/api/v1/oa-papers/search") {
    const q = url.searchParams.get("q") ?? "";
    const year = Number(url.searchParams.get("year") ?? 0);
    if (!q && !year) return send(res, 400, { error: "q or year is required" });
    return send(res, 200, {
      query: q,
      year,
      count: 1,
      items: [
        {
          slug: "oa-w4415907988",
          title: "A synthetic paper title",
          year: 2026,
          url: "https://global.jikeyan.cn/oa-papers/oa-w4415907988/",
          doi: "10.0000/synthetic",
          bibtex: "@article{oa-w4415907988,\n  title = {A synthetic paper title}\n}\n",
          ris: "TY  - JOUR\r\nTI  - A synthetic paper title\r\nER  - \r\n",
        },
      ],
    });
  }
  if (path.startsWith("/api/v1/oa-papers/") && (path.endsWith(".bib") || path.endsWith(".ris"))) {
    const slug = path.slice("/api/v1/oa-papers/".length).replace(/\.(bib|ris)$/, "");
    if (slug === "missing") return send(res, 404, { error: "paper not found", slug });
    if (path.endsWith(".bib")) {
      return send(res, 200, `@article{${slug},\n  title = {A synthetic paper title}\n}\n`, "application/x-bibtex; charset=utf-8");
    }
    return send(res, 200, "TY  - JOUR\r\nTI  - A synthetic paper title\r\nER  - \r\n", "application/x-research-info-systems; charset=utf-8");
  }
  if (path === "/api/v1/mesh/search") {
    const q = url.searchParams.get("q") ?? "";
    if (!q) return send(res, 400, { error: "q is required" });
    if (q === "server-error") return send(res, 500, { error: "backend exploded" });
    return send(res, 200, {
      query: q,
      count: 1,
      items: [
        {
          ui: "D003920",
          term: "Diabetes Mellitus",
          slug: "d003920-diabetes-mellitus",
          tree: ["C18.452.394.750", "C19.246"],
          url: "https://global.jikeyan.cn/mesh/d003920-diabetes-mellitus/",
          pubmed_query: '("Diabetes Mellitus"[MeSH Terms])',
        },
      ],
    });
  }
  if (path === "/api/v1/oa-journals/search") {
    const q = url.searchParams.get("q") ?? "";
    const country = url.searchParams.get("country") ?? "";
    const noApc = url.searchParams.get("no_apc") === "true";
    if (!q && !country && !noApc) return send(res, 400, { error: "q, country or no_apc is required" });
    return send(res, 200, {
      query: q,
      country,
      no_apc: noApc,
      count: 1,
      items: [
        {
          title: "SYNTHETIC OPEN JOURNAL",
          slug: "synthetic-open-journal",
          issn_l: "1234-5678",
          issn: ["1234-5678"],
          country: country || "Testland",
          apc_status: noApc ? "no_apc" : "undisclosed",
          url: "https://global.jikeyan.cn/oa-directory/synthetic-open-journal/",
        },
      ],
    });
  }
  if (path === "/api/v1/calculators/sample-size") {
    const type = url.searchParams.get("type") ?? "";
    if (!["two_means", "two_proportions", "schoenfeld"].includes(type)) {
      return send(res, 400, { error: "type must be two_means, two_proportions or schoenfeld" });
    }
    return send(res, 200, {
      type,
      alpha: Number(url.searchParams.get("alpha") ?? 0.05),
      power: Number(url.searchParams.get("power") ?? 0.8),
      z_alpha_two_sided: 1.959964,
      z_power: 0.841621,
      dropout: Number(url.searchParams.get("dropout") ?? 0),
      n_per_group: 64,
      n_group_2: 64,
      n_total: 128,
      formula: "mock formula",
      assumptions: ["mock assumption"],
    });
  }
  if (path === "/api/v1/calculators/table2x2") {
    const values = {
      tp: Number(url.searchParams.get("tp") ?? 0),
      fp: Number(url.searchParams.get("fp") ?? 0),
      fn: Number(url.searchParams.get("fn") ?? 0),
      tn: Number(url.searchParams.get("tn") ?? 0),
    };
    if (Object.values(values).reduce((a, b) => a + b, 0) === 0) {
      return send(res, 400, { error: "the 2x2 table must contain at least one observation" });
    }
    return send(res, 200, {
      ...values,
      prevalence: 0.25,
      sensitivity: 0.8,
      specificity: 0.933333,
      ppv: 0.8,
      npv: 0.933333,
      lr_positive: 12,
      lr_negative: 0.214286,
      dor: 56,
      kappa: 0.733333,
      accuracy: 0.9,
      formula: "mock formula",
    });
  }
  if (path === "/api/v1/calculators/grade-risk") {
    return send(res, 200, {
      measure: url.searchParams.get("measure"),
      effect: Number(url.searchParams.get("effect") ?? 0),
      ci_low: Number(url.searchParams.get("ci_low") ?? 0),
      ci_high: Number(url.searchParams.get("ci_high") ?? 0),
      assumed_control_risk: Number(url.searchParams.get("acr") ?? 0),
      risk_control: 0.15,
      risk_intervention: 0.112735,
      per_1000_control: 150,
      per_1000_intervention: 112.73,
      absolute_risk_reduction: 0.037265,
      nnt: 26.83,
      direction: "benefit",
      formula: "mock formula",
    });
  }
  return send(res, 404, { error: "unknown endpoint", path });
}

before(async () => {
  server = createServer(route);
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  baseUrl = `http://127.0.0.1:${server.address().port}`;
  client = new JikeyanClient({ baseUrl, timeout: 2000 });
});

after(() => {
  server.close();
});

beforeEach(() => {
  last = null;
});

test("health returns counts", async () => {
  const payload = await client.health();
  assert.equal(payload.status, "ok");
  assert.equal(payload.counts.oa_papers, 300000);
  assert.equal(last.path, "/api/v1/health");
});

test("openapi returns the document", async () => {
  const payload = await client.openapi();
  assert.equal(payload.openapi, "3.1.0");
});

test("paper search encodes unicode and ampersands", async () => {
  const q = "heart failure & β-blockers";
  const payload = await client.searchOaPapers({ q, limit: 5 });
  assert.equal(payload.query, q);
  assert.equal(last.query.get("q"), q);
  assert.equal(last.query.get("limit"), "5");
});

test("paper search supports year only", async () => {
  const payload = await client.searchOaPapers({ year: 2024 });
  assert.equal(payload.year, 2024);
  assert.equal(last.query.get("year"), "2024");
});

test("paper search requires q or year", async () => {
  assert.throws(() => client.searchOaPapers({}), /q or year is required/);
});

test("bibtex returns text with the bibtex accept header", async () => {
  const text = await client.paperBibtex("oa-w4415907988");
  assert.match(text, /^@article\{oa-w4415907988/);
  assert.equal(last.path, "/api/v1/oa-papers/oa-w4415907988.bib");
  assert.match(last.headers.accept, /bibtex/);
});

test("missing paper raises a typed 404", async () => {
  await assert.rejects(
    () => client.paperBibtex("missing"),
    (error) => error instanceof JikeyanAPIError && error.status === 404 && /paper not found/.test(error.detail),
  );
});

test("ris returns text", async () => {
  const text = await client.paperRis("oa-w4415907988");
  assert.match(text, /^TY {2}- JOUR/);
  assert.equal(last.path, "/api/v1/oa-papers/oa-w4415907988.ris");
});

test("invalid slug is rejected before any request", async () => {
  assert.throws(() => client.paperBibtex("Bad Slug"), /lowercase/);
  assert.equal(last, null);
});

test("mesh search", async () => {
  const payload = await client.searchMesh({ q: "diabetes", limit: 5 });
  assert.equal(payload.items[0].ui, "D003920");
  assert.equal(last.query.get("q"), "diabetes");
});

test("mesh search requires a query", async () => {
  assert.throws(() => client.searchMesh({ q: "  " }), /q is required/);
});

test("API 500 is wrapped with status and message", async () => {
  await assert.rejects(
    () => client.searchMesh({ q: "server-error" }),
    (error) => error instanceof JikeyanAPIError && error.status === 500 && /backend exploded/.test(error.detail),
  );
});

test("journal search by country and noApc", async () => {
  const payload = await client.searchOaJournals({ country: "Italy", noApc: true });
  assert.equal(payload.no_apc, true);
  assert.equal(last.query.get("country"), "Italy");
  assert.equal(last.query.get("no_apc"), "true");
});

test("journal search requires a filter", async () => {
  assert.throws(() => client.searchOaJournals({}), /q, country or noApc/);
});

test("sample size two means", async () => {
  const payload = await client.sampleSize({ type: "two_means", delta: 10, sd: 20 });
  assert.equal(payload.type, "two_means");
  assert.equal(payload.n_per_group, 64);
  assert.equal(last.query.get("delta"), "10");
});

test("sample size requires delta and sd", async () => {
  assert.throws(() => client.sampleSize({ type: "two_means", delta: 10 }), /sd/);
});

test("table2x2", async () => {
  const payload = await client.table2x2({ tp: 40, fp: 10, fn: 10, tn: 140 });
  assert.equal(payload.sensitivity, 0.8);
  assert.equal(last.query.get("tn"), "140");
});

test("table2x2 rejects an empty table", async () => {
  assert.throws(() => client.table2x2({ tp: 0, fp: 0, fn: 0, tn: 0 }), /at least one observation/);
});

test("grade risk", async () => {
  const payload = await client.gradeRisk({ measure: "or", effect: 0.72, ci_low: 0.55, ci_high: 0.94, acr: 0.15 });
  assert.equal(payload.measure, "OR");
  assert.equal(payload.nnt, 26.83);
});

test("grade risk rejects an unknown measure", () => {
  assert.throws(
    () => client.gradeRisk({ measure: "XX", effect: 1, ci_low: 0.5, ci_high: 1.5, acr: 0.1 }),
    /measure must be OR, RR or HR/,
  );
});

test("buildMeshDesignUrl returns eight locales and a pubmed link", () => {
  const links = buildMeshDesignUrl("d003920-diabetes-mellitus", "rct", { lang: "ja" });
  assert.equal(links.url, "https://global.jikeyan.cn/ja/mesh/d003920-diabetes-mellitus/design/rct/");
  assert.equal(links.urls.zh, "https://global.jikeyan.cn/mesh/d003920-diabetes-mellitus/design/rct/");
  assert.equal(Object.keys(links.urls).length, 8);
  assert.match(links.pubmed, /^https:\/\/pubmed\.ncbi\.nlm\.nih\.gov\/\?term=/);
});

test("buildMeshDesignUrl rejects invalid input", () => {
  assert.throws(() => buildMeshDesignUrl("d003920-diabetes-mellitus", "case-series"), /design/);

  for (const design of ["cross-sectional", "prediction-model", "systematic-review", "case-report"]) {
    const phase4 = buildMeshDesignUrl("d003920-diabetes-mellitus", design);
    assert.equal(phase4.design, design);
    assert.ok(phase4.url.includes(`/design/${design}/`));
    assert.ok(phase4.query.includes(DESIGN_QUERIES[design]));
  }
  assert.throws(() => buildMeshDesignUrl("d003920-diabetes-mellitus", "rct", { lang: "it" }), /lang/);
  assert.throws(() => buildMeshDesignUrl("UPPER", "rct"), /lowercase/);
});

test("CLI health --json exits zero", async () => {
  const result = await runCli(["--base-url", baseUrl, "--json", "health"]);
  assert.equal(result.status, 0, result.stderr);
  assert.equal(JSON.parse(result.stdout).counts.oa_papers, 300000);
});

test("CLI missing paper exits one", async () => {
  const result = await runCli(["--base-url", baseUrl, "bibtex", "missing"]);
  assert.equal(result.status, 1);
  assert.match(result.stderr, /404/);
});

test("CLI invalid limit exits two", async () => {
  const result = await runCli(["--base-url", baseUrl, "papers", "cancer", "--limit", "0"]);
  assert.equal(result.status, 2);
  assert.match(result.stderr, /limit/);
});


test("buildOaJournalKitUrl returns eight locales", () => {
  const links = buildOaJournalKitUrl("synthetic-open-journal");
  assert.equal(links.url, "https://global.jikeyan.cn/en/oa-directory/synthetic-open-journal/checklist/");
  assert.equal(links.urls.zh, "https://global.jikeyan.cn/oa-directory/synthetic-open-journal/checklist/");
  assert.equal(Object.keys(links.urls).length, 8);

  const kit = buildOaJournalKitUrl("synthetic-open-journal", "submission-kit", { lang: "de" });
  assert.equal(kit.url, "https://global.jikeyan.cn/de/oa-directory/synthetic-open-journal/submission-kit/");
});

test("buildOaJournalKitUrl rejects invalid input", () => {
  assert.throws(() => buildOaJournalKitUrl("synthetic-open-journal", "poster"), /kit/);
  assert.throws(() => buildOaJournalKitUrl("UPPER"), /slug/);
  assert.throws(() => buildOaJournalKitUrl("synthetic-open-journal", "checklist", { lang: "it" }), /lang/);
});

test("buildShiftCompareUrl returns eight locales", () => {
  const links = buildShiftCompareUrl("two_shift_12h_2on2off", "three_shift_8h");
  assert.equal(
    links.url,
    "https://jipaiban.junshian.cn/en/shift-hub/compare/two_shift_12h_2on2off-vs-three_shift_8h/2027/",
  );
  assert.equal(Object.keys(links.urls).length, 8);
  assert.equal(links.urls.zh, "https://jipaiban.junshian.cn/shift-hub/compare/two_shift_12h_2on2off-vs-three_shift_8h/2027/");
});

test("buildShiftCompareUrl rejects invalid input", () => {
  assert.throws(() => buildShiftCompareUrl("a", "a"), /differ/);
  assert.throws(() => buildShiftCompareUrl("a", "b", { year: 2029 }), /year/);
  assert.throws(() => buildShiftCompareUrl("Two Shift", "b"), /pattern/);
});
