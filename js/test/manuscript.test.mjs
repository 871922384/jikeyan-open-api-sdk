import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { createServer } from "node:http";
import { after, before, beforeEach, test } from "node:test";
import { promisify } from "node:util";
import { fileURLToPath } from "node:url";

import { JikeyanAPIError, JikeyanClient, JikeyanToolKeyError } from "../index.mjs";

const execFileAsync = promisify(execFile);
const CLI_PATH = fileURLToPath(new URL("../bin/jikeyan-api.mjs", import.meta.url));
const KEY = "sk-test-tool-key-0001";
const TEXT = "Introduction. Methods. Results.";

async function runCli(args) {
  try {
    const { stdout, stderr } = await execFileAsync(process.execPath, [CLI_PATH, ...args], {
      encoding: "utf8",
      env: { ...process.env, JIKEYAN_TOOL_API_KEY: "" },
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

async function readBody(req) {
  const chunks = [];
  for await (const chunk of req) chunks.push(chunk);
  return Buffer.concat(chunks).toString("utf8");
}

function findEcho(parsed) {
  if (typeof parsed.text === "string") {
    return parsed.text.includes("echo-me") ? parsed.text : null;
  }
  if (Array.isArray(parsed.blocks)) {
    for (const block of parsed.blocks) {
      for (const value of Object.values(block)) {
        if (typeof value === "string" && value.includes("echo-me")) return value;
      }
    }
  }
  return null;
}

async function route(req, res) {
  const url = new URL(req.url, "http://localhost");
  const path = decodeURIComponent(url.pathname);
  const raw = await readBody(req);
  let parsed = null;
  try {
    parsed = raw ? JSON.parse(raw) : null;
  } catch {
    parsed = null;
  }
  last = { method: req.method, path, query: url.searchParams, headers: req.headers, body: parsed };

  const authorization = req.headers.authorization ?? "";
  if (path.startsWith("/api/v1/tools/")) {
    if (!authorization.startsWith("Bearer ")) return send(res, 401, { error: "missing tool key" });
    if (authorization === "Bearer revoke-me") {
      return send(res, 401, { error: "invalid tool key: revoke-me" });
    }
  }

  if (path === "/api/v1/tools/manuscript-review/quotes" && req.method === "POST") {
    if (!parsed || typeof parsed !== "object") return send(res, 400, { error: "invalid body" });
    const services = parsed.services;
    if (!Array.isArray(services) || services.length === 0) {
      return send(res, 400, { error: "services must be a non-empty array" });
    }
    let rows;
    if (typeof parsed.text === "string") {
      rows = parsed.text.split("\n").filter((line) => line.trim());
    } else if (Array.isArray(parsed.blocks)) {
      rows = parsed.blocks;
    } else {
      return send(res, 400, { error: "text or blocks is required" });
    }
    const echo = findEcho(parsed);
    if (echo) return send(res, 422, { error: `manuscript rejected: ${echo}` });
    const checkable = Math.max(0, rows.length - 1);
    return send(res, 200, {
      quote_id: "msquote_0001",
      total_blocks: rows.length,
      checkable_count: checkable,
      services,
      max_points: checkable,
      price_version: "2026-12-13",
      expires_at: "2026-12-13T12:00:00Z",
      private_upload_consent: Boolean(parsed.private_upload_consent),
    });
  }

  if (path === "/api/v1/tools/manuscript-review/jobs" && req.method === "POST") {
    if (!req.headers["idempotency-key"]) {
      return send(res, 400, { error: "Idempotency-Key header is required" });
    }
    const quoteId = parsed?.quote_id;
    const maxPoints = parsed?.max_points;
    if (typeof quoteId !== "string" || !quoteId) return send(res, 400, { error: "quote_id is required" });
    if (!Number.isInteger(maxPoints)) return send(res, 400, { error: "max_points must be an integer" });
    if (quoteId === "expired") return send(res, 410, { error: "quote expired" });
    if (quoteId === "poor") return send(res, 402, { error: "insufficient points" });
    return send(res, 202, {
      job_id: "msjob_0001",
      quote_id: quoteId,
      status: "queued",
      max_points: maxPoints,
      frozen_points: maxPoints,
    });
  }

  if (path === "/api/v1/tools/manuscript-review/recheck" && req.method === "POST") {
    const parent = parsed?.parent_job_id;
    if (typeof parent !== "string" || !parent) {
      return send(res, 400, { error: "parent_job_id is required" });
    }
    if (parent === "missing") return send(res, 404, { error: "parent job not found" });
    if (typeof parsed?.text !== "string" && !Array.isArray(parsed?.blocks)) {
      return send(res, 400, { error: "text or blocks is required" });
    }
    return send(res, 202, {
      job_id: "msjob_0002",
      parent_job_id: parent,
      status: "queued",
      max_points: 3,
      frozen_points: 3,
    });
  }

  if (path.startsWith("/api/v1/tools/manuscript-review/artifacts/") && req.method === "DELETE") {
    const artifactId = path.slice("/api/v1/tools/manuscript-review/artifacts/".length);
    if (artifactId === "missing") return send(res, 404, { error: "artifact not found" });
    return send(res, 200, { artifact_id: artifactId, deleted: true });
  }

  return send(res, 404, { error: "unknown endpoint", path });
}

before(async () => {
  server = createServer(route);
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  baseUrl = `http://127.0.0.1:${server.address().port}`;
  client = new JikeyanClient({ baseUrl, toolBaseUrl: baseUrl, toolApiKey: KEY, timeout: 2000 });
});

after(() => {
  server.close();
});

beforeEach(() => {
  last = null;
});

test("quote sends bearer auth, text and options", async () => {
  const payload = await client.quoteManuscriptReview(TEXT, ["clarity", "consistency"], {
    privateUploadConsent: true,
    studyType: "rct",
    reportingStandard: "CONSORT",
  });
  assert.equal(payload.quote_id, "msquote_0001");
  assert.equal(last.method, "POST");
  assert.equal(last.path, "/api/v1/tools/manuscript-review/quotes");
  assert.equal(last.headers.authorization, `Bearer ${KEY}`);
  assert.match(last.headers["content-type"], /application\/json/);
  assert.equal(last.body.text, TEXT);
  assert.deepEqual(last.body.services, ["clarity", "consistency"]);
  assert.equal(last.body.private_upload_consent, true);
  assert.equal(last.body.study_type, "rct");
  assert.equal(last.body.reporting_standard, "CONSORT");
});

test("quote accepts blocks and omits absent options", async () => {
  const blocks = [
    { kind: "intro", text: "Alpha" },
    { kind: "methods", text: "Beta" },
  ];
  const payload = await client.quoteManuscriptReview(blocks, ["clarity"]);
  assert.equal(payload.total_blocks, 2);
  assert.deepEqual(last.body.blocks, blocks);
  assert.equal(last.body.private_upload_consent, false);
  assert.equal(last.body.text, undefined);
  assert.equal(last.body.study_type, undefined);
  assert.equal(last.body.reporting_standard, undefined);
});

test("quote rejects bad input before any request", () => {
  assert.throws(() => client.quoteManuscriptReview("   ", ["clarity"]), /manuscript text is required/);
  assert.throws(() => client.quoteManuscriptReview([], ["clarity"]), /at least one manuscript block/);
  assert.throws(
    () => client.quoteManuscriptReview([{ text: "A" }, "row"], ["clarity"]),
    /must be an object/,
  );
  assert.throws(() => client.quoteManuscriptReview(TEXT, []), /services must be/);
  assert.throws(() => client.quoteManuscriptReview(TEXT, "clarity"), /services must be/);
  assert.throws(() => client.quoteManuscriptReview(TEXT, ["bad service"]), /service 0/);
  assert.equal(last, null);
});

test("create job requires explicit confirmation", () => {
  assert.throws(
    () => client.createManuscriptReviewJob({ quoteId: "msquote_0001", maxPoints: 5 }),
    /confirmSpend/,
  );
  assert.throws(
    () => client.createManuscriptReviewJob({ quoteId: "msquote_0001", maxPoints: 5, confirmSpend: 1 }),
    /confirmSpend/,
  );
  assert.equal(last, null);
});

test("create job generates a UUID and forwards an explicit key", async () => {
  const payload = await client.createManuscriptReviewJob({
    quoteId: "msquote_0001",
    maxPoints: 7,
    confirmSpend: true,
  });
  assert.equal(payload.job_id, "msjob_0001");
  assert.equal(payload.status, "queued");
  assert.deepEqual(last.body, { quote_id: "msquote_0001", max_points: 7 });
  assert.match(
    last.headers["idempotency-key"],
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/,
  );

  await client.createManuscriptReviewJob({
    quoteId: "msquote_0001",
    maxPoints: 7,
    confirmSpend: true,
    idempotencyKey: "retry-7",
  });
  assert.equal(last.headers["idempotency-key"], "retry-7");
});

test("create job rejects bad arguments before any request", () => {
  assert.throws(
    () => client.createManuscriptReviewJob({ quoteId: "", maxPoints: 7, confirmSpend: true }),
    /quoteId/,
  );
  assert.throws(
    () => client.createManuscriptReviewJob({ quoteId: "q", maxPoints: 0, confirmSpend: true }),
    /maxPoints/,
  );
  assert.throws(
    () => client.createManuscriptReviewJob({ quoteId: "q", maxPoints: 7.5, confirmSpend: true }),
    /integer/,
  );
  assert.throws(
    () =>
      client.createManuscriptReviewJob({
        quoteId: "q",
        maxPoints: 7,
        confirmSpend: true,
        idempotencyKey: "has space",
      }),
    /idempotencyKey/,
  );
  assert.equal(last, null);
});

test("create job propagates 402 and 410", async () => {
  for (const [quoteId, status] of [
    ["poor", 402],
    ["expired", 410],
  ]) {
    await assert.rejects(
      () => client.createManuscriptReviewJob({ quoteId, maxPoints: 5, confirmSpend: true }),
      (error) => error instanceof JikeyanAPIError && error.status === status,
    );
  }
});

test("recheck requires explicit confirmation", () => {
  assert.throws(
    () => client.recheckManuscriptReview("msjob_0001", TEXT),
    /confirmSpend/,
  );
  assert.equal(last, null);
});

test("recheck sends the parent job and revised text", async () => {
  const payload = await client.recheckManuscriptReview("msjob_0001", TEXT, {
    confirmSpend: true,
  });
  assert.equal(payload.job_id, "msjob_0002");
  assert.equal(payload.parent_job_id, "msjob_0001");
  assert.equal(last.path, "/api/v1/tools/manuscript-review/recheck");
  assert.deepEqual(last.body, { text: TEXT, parent_job_id: "msjob_0001" });
  assert.equal(last.headers["idempotency-key"], undefined);
});

test("recheck rejects bad input before any request", () => {
  assert.throws(() => client.recheckManuscriptReview("", TEXT, { confirmSpend: true }), /parentJobId/);
  assert.throws(
    () => client.recheckManuscriptReview("msjob_0001", "   ", { confirmSpend: true }),
    /manuscript text is required/,
  );
  assert.equal(last, null);
});

test("recheck propagates 404", async () => {
  await assert.rejects(
    () => client.recheckManuscriptReview("missing", TEXT, { confirmSpend: true }),
    (error) => error instanceof JikeyanAPIError && error.status === 404,
  );
});

test("delete artifact sends DELETE", async () => {
  const payload = await client.deleteManuscriptArtifact("art_0001");
  assert.equal(payload.artifact_id, "art_0001");
  assert.equal(payload.deleted, true);
  assert.equal(last.method, "DELETE");
  assert.equal(last.path, "/api/v1/tools/manuscript-review/artifacts/art_0001");
  assert.equal(last.headers.authorization, `Bearer ${KEY}`);
});

test("delete rejects bad identifiers before any request", async () => {
  for (const value of ["", "../secrets", "bad id"]) {
    await assert.rejects(() => client.deleteManuscriptArtifact(value), /artifactId/);
  }
  assert.equal(last, null);
});

test("delete missing artifact propagates 404", async () => {
  await assert.rejects(
    () => client.deleteManuscriptArtifact("missing"),
    (error) => error instanceof JikeyanAPIError && error.status === 404,
  );
});

test("missing key raises before any request", async () => {
  const keyless = new JikeyanClient({ toolBaseUrl: baseUrl, toolApiKey: "" });
  for (const call of [
    () => keyless.quoteManuscriptReview(TEXT, ["clarity"]),
    () => keyless.createManuscriptReviewJob({ quoteId: "msquote_0001", maxPoints: 5, confirmSpend: true }),
    () => keyless.recheckManuscriptReview("msjob_0001", TEXT, { confirmSpend: true }),
    () => keyless.deleteManuscriptArtifact("art_0001"),
  ]) {
    await assert.rejects(
      call,
      (error) => error instanceof JikeyanToolKeyError && /JIKEYAN_TOOL_API_KEY/.test(error.message),
    );
  }
  assert.equal(last, null);
});

test("server error never echoes the manuscript", async () => {
  await assert.rejects(
    () => client.quoteManuscriptReview("echo-me confidential manuscript body", ["clarity"]),
    (error) => {
      assert.match(error.message, /422/);
      assert.match(error.message, /\*\*\*/);
      assert.doesNotMatch(error.message, /echo-me/);
      assert.doesNotMatch(error.message, /confidential manuscript body/);
      assert.doesNotMatch(JSON.stringify(error.payload), /echo-me/);
      return error instanceof JikeyanAPIError;
    },
  );
});

test("block echo is redacted", async () => {
  await assert.rejects(
    () => client.quoteManuscriptReview([{ kind: "body", text: "echo-me block text" }], ["clarity"]),
    (error) => {
      assert.doesNotMatch(error.message, /echo-me block text/);
      assert.match(error.message, /\*\*\*/);
      return error instanceof JikeyanAPIError;
    },
  );
});

test("CLI ms-quote prints a quote", async () => {
  const result = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "--tool-api-key",
    KEY,
    "ms-quote",
    TEXT,
    "--service",
    "clarity",
    "--service",
    "consistency",
    "--private-upload-consent",
  ]);
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stdout, /quote_id: msquote_0001/);
  assert.match(result.stdout, /services: clarity,consistency/);
  assert.equal(last.body.private_upload_consent, true);
});

test("CLI ms-run requires --confirm-spend", async () => {
  const result = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "--tool-api-key",
    KEY,
    "ms-run",
    "msquote_0001",
    "--max-points",
    "10",
  ]);
  assert.equal(result.status, 2);
  assert.match(result.stderr, /--confirm-spend/);
  assert.equal(last, null);
});

test("CLI ms-run confirms and prints the job", async () => {
  const result = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "--tool-api-key",
    KEY,
    "--json",
    "ms-run",
    "msquote_0001",
    "--max-points",
    "10",
    "--confirm-spend",
  ]);
  assert.equal(result.status, 0, result.stderr);
  assert.equal(JSON.parse(result.stdout).job_id, "msjob_0001");
  assert.ok(last.headers["idempotency-key"]);
});

test("CLI ms-recheck requires --confirm-spend and confirms", async () => {
  const blocked = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "--tool-api-key",
    KEY,
    "ms-recheck",
    "msjob_0001",
    TEXT,
  ]);
  assert.equal(blocked.status, 2);
  assert.match(blocked.stderr, /--confirm-spend/);
  assert.equal(last, null);

  const result = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "--tool-api-key",
    KEY,
    "--json",
    "ms-recheck",
    "msjob_0001",
    TEXT,
    "--confirm-spend",
  ]);
  assert.equal(result.status, 0, result.stderr);
  assert.equal(JSON.parse(result.stdout).job_id, "msjob_0002");
  assert.equal(last.body.parent_job_id, "msjob_0001");
});

test("CLI ms-delete prints the receipt", async () => {
  const result = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "--tool-api-key",
    KEY,
    "ms-delete",
    "art_0001",
  ]);
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stdout, /artifact_id: art_0001/);
  assert.match(result.stdout, /deleted: true/);
});

test("CLI without a key exits two and never leaks", async () => {
  const result = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "ms-quote",
    TEXT,
    "--service",
    "clarity",
  ]);
  assert.equal(result.status, 2);
  assert.match(result.stderr, /JIKEYAN_TOOL_API_KEY/);
  assert.equal(result.stdout, "");
  assert.equal(last, null);
});

test("CLI never echoes the key or the manuscript", async () => {
  const echoed = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "--tool-api-key",
    KEY,
    "ms-quote",
    "echo-me secret manuscript",
    "--service",
    "clarity",
  ]);
  assert.equal(echoed.status, 1);
  assert.match(echoed.stderr, /\*\*\*/);
  assert.doesNotMatch(echoed.stderr, /echo-me/);
  assert.doesNotMatch(echoed.stderr, /secret manuscript/);

  const keyEcho = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "--tool-api-key",
    "revoke-me",
    "ms-quote",
    TEXT,
    "--service",
    "clarity",
  ]);
  assert.equal(keyEcho.status, 1);
  assert.doesNotMatch(keyEcho.stderr, /revoke-me/);
  assert.match(keyEcho.stderr, /invalid tool key/);
});
