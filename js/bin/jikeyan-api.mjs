#!/usr/bin/env node
/** CLI for the Jikeyan zero-auth public research API. */

import { parseArgs } from "node:util";
import {
  DEFAULT_BASE_URL,
  DEFAULT_TIMEOUT,
  DEFAULT_TOOL_BASE_URL,
  JikeyanAPIError,
  JikeyanClient,
  JikeyanConnectionError,
  JikeyanError,
  JikeyanToolKeyError,
  MESH_DESIGNS,
  MESH_LANGUAGES,
  buildMeshDesignUrl,
} from "../index.mjs";

const VERSION = "1.4.0";

const OPTIONS = {
  version: { type: "boolean", short: "V" },
  json: { type: "boolean" },
  "base-url": { type: "string" },
  timeout: { type: "string" },
  "tool-api-key": { type: "string" },
  "tool-base-url": { type: "string" },
  text: { type: "string" },
  format: { type: "string" },
  "max-points": { type: "string" },
  "idempotency-key": { type: "string" },
  "confirm-spend": { type: "boolean" },
  service: { type: "string", multiple: true },
  "private-upload-consent": { type: "boolean" },
  "study-type": { type: "string" },
  "reporting-standard": { type: "string" },
  limit: { type: "string" },
  year: { type: "string" },
  country: { type: "string" },
  "no-apc": { type: "boolean" },
  type: { type: "string" },
  alpha: { type: "string" },
  power: { type: "string" },
  ratio: { type: "string" },
  dropout: { type: "string" },
  delta: { type: "string" },
  sd: { type: "string" },
  p1: { type: "string" },
  p2: { type: "string" },
  hr: { type: "string" },
  "event-rate": { type: "string" },
  tp: { type: "string" },
  fp: { type: "string" },
  fn: { type: "string" },
  tn: { type: "string" },
  measure: { type: "string" },
  effect: { type: "string" },
  "ci-low": { type: "string" },
  "ci-high": { type: "string" },
  acr: { type: "string" },
  lang: { type: "string" },
};

function number(value, name) {
  if (value === undefined) return undefined;
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) throw new Error(`${name} must be a number`);
  return parsed;
}

function integer(value, name, fallback) {
  if (value === undefined) return fallback;
  const parsed = Number(value);
  if (!Number.isInteger(parsed)) throw new Error(`${name} must be an integer`);
  return parsed;
}

function dump(payload) {
  process.stdout.write(`${JSON.stringify(payload, null, 2)}\n`);
}

async function readStdin() {
  const chunks = [];
  for await (const chunk of process.stdin) chunks.push(chunk);
  return Buffer.concat(chunks).toString("utf8");
}

function printQuote(payload) {
  for (const name of [
    "quote_id",
    "total_rows",
    "checkable_count",
    "duplicate_count",
    "insufficient_count",
    "max_points",
    "price_version",
    "expires_at",
  ]) {
    if (payload[name] !== undefined) console.log(`${name}: ${payload[name]}`);
  }
}

function printJobCreated(payload) {
  for (const name of ["job_id", "status", "max_points", "frozen_points", "created_at"]) {
    if (payload[name] !== undefined) console.log(`${name}: ${payload[name]}`);
  }
}

function printJob(payload) {
  for (const name of [
    "job_id",
    "status",
    "total_rows",
    "processed_rows",
    "charged_points",
    "released_points",
    "frozen_points",
    "created_at",
    "updated_at",
  ]) {
    if (payload[name] !== undefined) console.log(`${name}: ${payload[name]}`);
  }
}

function printCredits(payload) {
  for (const name of ["available_points", "frozen_points", "free_trial_used"]) {
    if (payload[name] !== undefined) console.log(`${name}: ${payload[name]}`);
  }
  const ledger = payload.ledger ?? [];
  if (ledger.length > 0) console.log(`ledger_entries: ${ledger.length}`);
}

function printMsQuote(payload) {
  for (const name of [
    "quote_id",
    "total_blocks",
    "checkable_count",
    "services",
    "max_points",
    "price_version",
    "expires_at",
  ]) {
    if (payload[name] === undefined) continue;
    const value = Array.isArray(payload[name]) ? payload[name].join(",") : payload[name];
    console.log(`${name}: ${value}`);
  }
}

function printMsDeleted(payload) {
  for (const name of ["artifact_id", "deleted"]) {
    if (payload[name] !== undefined) console.log(`${name}: ${payload[name]}`);
  }
}

function printHealth(payload) {
  const counts = payload.counts ?? {};
  const urls = payload.urls ?? {};
  console.log(`status: ${payload.status ?? "unknown"}`);
  console.log(`version: ${payload.version ?? ""}`);
  console.log(`data_date: ${payload.data_date ?? ""}`);
  for (const name of ["oa_papers", "mesh_terms", "clinical_mesh", "oa_journals", "study_designs"]) {
    if (counts[name] !== undefined) console.log(`${name}: ${counts[name]}`);
  }
  if (urls.total !== undefined) console.log(`total_dynamic_urls: ${urls.total}`);
}

function printPapers(payload) {
  for (const item of payload.items ?? []) {
    console.log(`${item.slug ?? ""}\t${item.year ?? ""}\t${item.title ?? ""}`);
  }
  console.log(`count: ${payload.count ?? 0}`);
}

function printMesh(payload) {
  for (const item of payload.items ?? []) {
    console.log(`${item.ui ?? ""}\t${item.term ?? ""}\t${item.slug ?? ""}`);
  }
  console.log(`count: ${payload.count ?? 0}`);
}

function printJournals(payload) {
  for (const item of payload.items ?? []) {
    console.log(
      `${item.issn_l ?? ""}\t${item.title ?? ""}\t${item.country ?? ""}\t${item.apc_status ?? ""}`,
    );
  }
  console.log(`count: ${payload.count ?? 0}`);
}

function printSample(payload) {
  for (const name of [
    "type",
    "alpha",
    "power",
    "dropout",
    "n_per_group",
    "n_group_2",
    "n_total",
    "events",
  ]) {
    if (payload[name] !== undefined) console.log(`${name}: ${payload[name]}`);
  }
}

function printTable(payload) {
  for (const name of [
    "sensitivity",
    "specificity",
    "ppv",
    "npv",
    "lr_positive",
    "lr_negative",
    "dor",
    "kappa",
    "accuracy",
  ]) {
    if (payload[name] !== undefined) console.log(`${name}: ${payload[name]}`);
  }
}

function printGrade(payload) {
  for (const name of [
    "measure",
    "risk_control",
    "risk_intervention",
    "per_1000_control",
    "per_1000_intervention",
    "absolute_risk_reduction",
    "nnt",
    "direction",
  ]) {
    if (payload[name] !== undefined) console.log(`${name}: ${payload[name]}`);
  }
}

async function main() {
  const { values, positionals } = parseArgs({
    args: process.argv.slice(2),
    allowPositionals: true,
    options: OPTIONS,
  });
  if (values.version) {
    console.log(`jikeyan-api ${VERSION}`);
    return 0;
  }
  const command = positionals[0];
  if (!command) throw new Error("a command is required (try --help)");

  const client = new JikeyanClient({
    baseUrl: values["base-url"] ?? process.env.JIKEYAN_API_BASE ?? DEFAULT_BASE_URL,
    timeout: number(values.timeout, "timeout") ?? DEFAULT_TIMEOUT,
    toolApiKey: values["tool-api-key"] ?? process.env.JIKEYAN_TOOL_API_KEY,
    toolBaseUrl:
      values["tool-base-url"] ?? process.env.JIKEYAN_TOOL_BASE_URL ?? DEFAULT_TOOL_BASE_URL,
  });
  const asJson = Boolean(values.json);
  const limit = integer(values.limit, "limit", 20);

  switch (command) {
    case "health": {
      const payload = await client.health();
      asJson ? dump(payload) : printHealth(payload);
      return 0;
    }
    case "papers": {
      const payload = await client.searchOaPapers({
        q: positionals[1],
        limit,
        year: integer(values.year, "year", undefined),
      });
      asJson ? dump(payload) : printPapers(payload);
      return 0;
    }
    case "bibtex": {
      const slug = positionals[1];
      if (!slug) throw new Error("bibtex requires a paper slug");
      const text = await client.paperBibtex(slug);
      if (asJson) dump({ slug, bibtex: text });
      else process.stdout.write(text.endsWith("\n") ? text : `${text}\n`);
      return 0;
    }
    case "ris": {
      const slug = positionals[1];
      if (!slug) throw new Error("ris requires a paper slug");
      const text = await client.paperRis(slug);
      if (asJson) dump({ slug, ris: text });
      else process.stdout.write(text.endsWith("\n") ? text : `${text}\n`);
      return 0;
    }
    case "mesh": {
      const q = positionals[1];
      if (!q) throw new Error("mesh requires a query");
      const payload = await client.searchMesh({ q, limit });
      asJson ? dump(payload) : printMesh(payload);
      return 0;
    }
    case "journals": {
      const payload = await client.searchOaJournals({
        q: positionals[1],
        limit,
        country: values.country,
        noApc: Boolean(values["no-apc"]),
      });
      asJson ? dump(payload) : printJournals(payload);
      return 0;
    }
    case "sample-size": {
      if (!values.type) throw new Error("sample-size requires --type");
      const params = {
        type: values.type,
        alpha: number(values.alpha, "alpha"),
        power: number(values.power, "power"),
        ratio: number(values.ratio, "ratio"),
        dropout: number(values.dropout, "dropout"),
        delta: number(values.delta, "delta"),
        sd: number(values.sd, "sd"),
        p1: number(values.p1, "p1"),
        p2: number(values.p2, "p2"),
        hr: number(values.hr, "hr"),
        event_rate: number(values["event-rate"], "event-rate"),
      };
      const payload = await client.sampleSize(params);
      asJson ? dump(payload) : printSample(payload);
      return 0;
    }
    case "table2x2": {
      const payload = await client.table2x2({
        tp: integer(values.tp, "tp", undefined),
        fp: integer(values.fp, "fp", undefined),
        fn: integer(values.fn, "fn", undefined),
        tn: integer(values.tn, "tn", undefined),
      });
      asJson ? dump(payload) : printTable(payload);
      return 0;
    }
    case "grade-risk": {
      const payload = await client.gradeRisk({
        measure: values.measure,
        effect: number(values.effect, "effect"),
        ci_low: number(values["ci-low"], "ci-low"),
        ci_high: number(values["ci-high"], "ci-high"),
        acr: number(values.acr, "acr"),
      });
      asJson ? dump(payload) : printGrade(payload);
      return 0;
    }
    case "mesh-design-url": {
      const slug = positionals[1];
      const design = positionals[2];
      if (!slug || !design) throw new Error("mesh-design-url requires SLUG and DESIGN");
      if (!MESH_DESIGNS.includes(design)) {
        throw new Error(`design must be one of: ${MESH_DESIGNS.join(", ")}`);
      }
      const lang = values.lang ?? "en";
      if (!MESH_LANGUAGES.includes(lang)) {
        throw new Error(`lang must be one of: ${MESH_LANGUAGES.join(", ")}`);
      }
      const links = buildMeshDesignUrl(slug, design, {
        lang,
        baseUrl: values["base-url"] ?? DEFAULT_BASE_URL,
      });
      asJson ? dump(links) : console.log(links.url);
      return 0;
    }
    case "ref-quote": {
      let text = values.text ?? positionals[1];
      if (!text) {
        if (process.stdin.isTTY) throw new Error("ref-quote requires TEXT or piped stdin");
        text = await readStdin();
      }
      if (!text.trim()) throw new Error("reference text is empty");
      const payload = await client.quoteReferenceCheck(text, {
        format: values.format ?? "auto",
      });
      asJson ? dump(payload) : printQuote(payload);
      return 0;
    }
    case "ref-run": {
      if (!values["confirm-spend"]) {
        throw new Error("ref-run freezes credits; re-run with --confirm-spend to continue");
      }
      const quoteId = positionals[1];
      if (!quoteId) throw new Error("ref-run requires a QUOTE_ID");
      if (values["max-points"] === undefined) throw new Error("ref-run requires --max-points");
      const payload = await client.createReferenceCheckJob({
        quoteId,
        maxPoints: integer(values["max-points"], "max-points", undefined),
        idempotencyKey: values["idempotency-key"],
      });
      asJson ? dump(payload) : printJobCreated(payload);
      return 0;
    }
    case "ref-job": {
      const jobId = positionals[1];
      if (!jobId) throw new Error("ref-job requires a JOB_ID");
      const payload = await client.getReferenceCheckJob(jobId, {
        outputFormat: values.format ?? "json",
      });
      if (typeof payload === "string") {
        if (asJson) dump({ job_id: jobId, csv: payload });
        else process.stdout.write(payload.endsWith("\n") ? payload : `${payload}\n`);
      } else {
        asJson ? dump(payload) : printJob(payload);
      }
      return 0;
    }
    case "ref-credits": {
      const payload = await client.getToolCredits();
      asJson ? dump(payload) : printCredits(payload);
      return 0;
    }
    case "ms-quote": {
      let text = values.text ?? positionals[1];
      if (!text) {
        if (process.stdin.isTTY) throw new Error("ms-quote requires TEXT or piped stdin");
        text = await readStdin();
      }
      if (!text.trim()) throw new Error("manuscript text is empty");
      const payload = await client.quoteManuscriptReview(text, values.service ?? [], {
        privateUploadConsent: Boolean(values["private-upload-consent"]),
        studyType: values["study-type"],
        reportingStandard: values["reporting-standard"],
      });
      asJson ? dump(payload) : printMsQuote(payload);
      return 0;
    }
    case "ms-run": {
      if (!values["confirm-spend"]) {
        throw new Error("ms-run freezes credits; re-run with --confirm-spend to continue");
      }
      const quoteId = positionals[1];
      if (!quoteId) throw new Error("ms-run requires a QUOTE_ID");
      if (values["max-points"] === undefined) throw new Error("ms-run requires --max-points");
      const payload = await client.createManuscriptReviewJob({
        quoteId,
        maxPoints: integer(values["max-points"], "max-points", undefined),
        confirmSpend: true,
        idempotencyKey: values["idempotency-key"],
      });
      asJson ? dump(payload) : printJobCreated(payload);
      return 0;
    }
    case "ms-recheck": {
      if (!values["confirm-spend"]) {
        throw new Error("ms-recheck freezes credits; re-run with --confirm-spend to continue");
      }
      const parentJobId = positionals[1];
      if (!parentJobId) throw new Error("ms-recheck requires a PARENT_JOB_ID");
      let text = values.text ?? positionals[2];
      if (!text) {
        if (process.stdin.isTTY) throw new Error("ms-recheck requires TEXT or piped stdin");
        text = await readStdin();
      }
      if (!text.trim()) throw new Error("manuscript text is empty");
      const payload = await client.recheckManuscriptReview(parentJobId, text, {
        confirmSpend: true,
      });
      asJson ? dump(payload) : printJobCreated(payload);
      return 0;
    }
    case "ms-delete": {
      const artifactId = positionals[1];
      if (!artifactId) throw new Error("ms-delete requires an ARTIFACT_ID");
      const payload = await client.deleteManuscriptArtifact(artifactId);
      asJson ? dump(payload) : printMsDeleted(payload);
      return 0;
    }
    default:
      throw new Error(`unknown command: ${command}`);
  }
}

main()
  .then((code) => {
    process.exitCode = code;
  })
  .catch((error) => {
    const invalidInput = error instanceof JikeyanToolKeyError;
    const known =
      invalidInput ||
      error instanceof JikeyanAPIError ||
      error instanceof JikeyanConnectionError ||
      error instanceof JikeyanError;
    process.stderr.write(`jikeyan-api: ${error.message}\n`);
    process.exitCode = invalidInput ? 2 : known ? 1 : 2;
  });
