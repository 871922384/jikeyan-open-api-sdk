import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { createServer } from "node:http";
import { after, before, beforeEach, test } from "node:test";
import { promisify } from "node:util";
import { fileURLToPath } from "node:url";

import {
  JikeyanAPIError,
  JikeyanClient,
  JikeyanToolKeyError,
  scrubSecret,
} from "../index.mjs";

const execFileAsync = promisify(execFile);
const CLI_PATH = fileURLToPath(new URL("../bin/jikeyan-api.mjs", import.meta.url));
const KEY = "sk-test-tool-key-0001";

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

  if (path === "/api/v1/tools/credits" && req.method === "GET") {
    return send(res, 200, {
      available_points: 56,
      frozen_points: 46,
      free_trial_used: true,
      keys: [{ key_name: "default", jobs: 1, charged_points: 44 }],
      ledger: [
        { entry_type: "grant", points: 100 },
        { entry_type: "settle", points: -44 },
      ],
    });
  }

  if (path.startsWith("/api/v1/tools/jobs/") && req.method === "GET") {
    const jobId = path.slice("/api/v1/tools/jobs/".length);
    if (jobId === "missing") return send(res, 404, { error: "job not found" });
    if (jobId === "other-account") return send(res, 403, { error: "job belongs to another account" });
    if (url.searchParams.get("format") === "csv") {
      return send(
        res,
        200,
        "row,status,verdict,charged_points\n1,verified,match,1\n2,conflict_detected,evidence_conflict,1\n",
        "text/csv; charset=utf-8",
      );
    }
    return send(res, 200, {
      job_id: jobId,
      status: "completed",
      total_rows: 4,
      processed_rows: 4,
      charged_points: 2,
      released_points: 2,
      frozen_points: 0,
      items: [
        { row: 1, status: "verified", charged_points: 1 },
        { row: 2, status: "conflict_detected", charged_points: 1 },
        { row: 3, status: "not_found", charged_points: 0 },
        { row: 4, status: "upstream_timeout", charged_points: 0 },
      ],
    });
  }

  if (path === "/api/v1/tools/reference-check/quotes" && req.method === "POST") {
    if (!parsed || typeof parsed !== "object") return send(res, 400, { error: "invalid body" });
    const rows = typeof parsed.text === "string"
      ? parsed.text.split("\n").filter((line) => line.trim())
      : Array.isArray(parsed.items)
        ? parsed.items
        : null;
    if (!rows) return send(res, 400, { error: "text or items is required" });
    const total = rows.length;
    const checkable = Math.max(0, total - 2);
    return send(res, 200, {
      quote_id: "quote_0001",
      total_rows: total,
      checkable_count: checkable,
      duplicate_count: Math.min(2, total),
      insufficient_count: Math.min(2, total),
      max_points: checkable,
      price_version: "2026-12-13",
      expires_at: "2026-12-13T12:00:00Z",
    });
  }

  if (path === "/api/v1/tools/reference-check/jobs" && req.method === "POST") {
    if (!req.headers["idempotency-key"]) {
      return send(res, 400, { error: "Idempotency-Key header is required" });
    }
    const quoteId = parsed?.quote_id;
    const maxPoints = parsed?.max_points;
    if (typeof quoteId !== "string" || !quoteId) return send(res, 400, { error: "quote_id is required" });
    if (!Number.isInteger(maxPoints)) return send(res, 400, { error: "max_points must be an integer" });
    if (quoteId === "expired") return send(res, 410, { error: "quote expired" });
    if (quoteId === "foreign") return send(res, 403, { error: "quote belongs to another account" });
    if (quoteId === "poor") return send(res, 402, { error: "insufficient points" });
    return send(res, 202, {
      job_id: "job_0001",
      quote_id: quoteId,
      status: "queued",
      max_points: maxPoints,
      frozen_points: maxPoints,
    });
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

test("quote with text sends bearer auth and a JSON body", async () => {
  const payload = await client.quoteReferenceCheck("Doe J. 2020.\nRoe K. 2021.\n");
  assert.equal(payload.quote_id, "quote_0001");
  assert.equal(last.method, "POST");
  assert.equal(last.path, "/api/v1/tools/reference-check/quotes");
  assert.equal(last.headers.authorization, `Bearer ${KEY}`);
  assert.match(last.headers["content-type"], /application\/json/);
  assert.equal(last.body.format, "auto");
  assert.match(last.body.text, /Doe J\. 2020\./);
});

test("quote accepts items and an explicit format", async () => {
  const items = [{ title: "A" }, { title: "B" }];
  const payload = await client.quoteReferenceCheck(items, { format: "RIS" });
  assert.equal(payload.total_rows, 2);
  assert.equal(last.body.format, "ris");
  assert.deepEqual(last.body.items, items);
});

test("quote rejects bad input before any request", () => {
  assert.throws(() => client.quoteReferenceCheck("   "), /reference text is required/);
  assert.throws(() => client.quoteReferenceCheck([]), /at least one reference item/);
  assert.throws(() => client.quoteReferenceCheck([{ title: "A" }, "row"]), /must be an object/);
  assert.throws(() => client.quoteReferenceCheck("text", { format: "xml" }), /format must be/);
  assert.equal(last, null);
});

test("create job generates a UUID idempotency key", async () => {
  const payload = await client.createReferenceCheckJob({ quoteId: "quote_0001", maxPoints: 46 });
  assert.equal(payload.job_id, "job_0001");
  assert.equal(payload.status, "queued");
  assert.deepEqual(last.body, { quote_id: "quote_0001", max_points: 46 });
  assert.match(
    last.headers["idempotency-key"],
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/,
  );
  assert.equal(last.headers.authorization, `Bearer ${KEY}`);
});

test("create job forwards an explicit idempotency key", async () => {
  await client.createReferenceCheckJob({ quoteId: "quote_0001", maxPoints: 10, idempotencyKey: "retry-42" });
  assert.equal(last.headers["idempotency-key"], "retry-42");
});

test("create job rejects bad arguments before any request", () => {
  assert.throws(() => client.createReferenceCheckJob({ quoteId: "", maxPoints: 10 }), /quoteId/);
  assert.throws(() => client.createReferenceCheckJob({ quoteId: "q", maxPoints: 0 }), /maxPoints/);
  assert.throws(() => client.createReferenceCheckJob({ quoteId: "q", maxPoints: 5.5 }), /integer/);
  assert.throws(
    () => client.createReferenceCheckJob({ quoteId: "q", maxPoints: 5, idempotencyKey: "has space" }),
    /idempotencyKey/,
  );
  assert.equal(last, null);
});

test("create job propagates 402, 410 and 403", async () => {
  for (const [quoteId, status] of [
    ["poor", 402],
    ["expired", 410],
    ["foreign", 403],
  ]) {
    await assert.rejects(
      () => client.createReferenceCheckJob({ quoteId, maxPoints: 5 }),
      (error) => error instanceof JikeyanAPIError && error.status === status,
    );
  }
});

test("job JSON read is free and itemised", async () => {
  const payload = await client.getReferenceCheckJob("job_0001");
  assert.equal(payload.status, "completed");
  assert.equal(payload.items.length, 4);
  assert.equal(payload.charged_points, 2);
  assert.equal(last.query.get("format"), "json");
  assert.equal(last.headers.authorization, `Bearer ${KEY}`);
});

test("job CSV read returns raw text", async () => {
  const text = await client.getReferenceCheckJob("job_0001", { outputFormat: "CSV" });
  assert.equal(typeof text, "string");
  assert.match(text, /^row,status,verdict,charged_points/);
  assert.match(text, /conflict_detected/);
  assert.equal(last.query.get("format"), "csv");
  assert.match(last.headers.accept, /csv/);
});

test("job read rejects bad arguments before any request", () => {
  assert.throws(() => client.getReferenceCheckJob(""), /jobId/);
  assert.throws(() => client.getReferenceCheckJob("../secrets"), /jobId/);
  assert.throws(() => client.getReferenceCheckJob("job_0001", { outputFormat: "xml" }), /outputFormat/);
  assert.equal(last, null);
});

test("cross-account job read is forbidden", async () => {
  await assert.rejects(
    () => client.getReferenceCheckJob("other-account"),
    (error) => error instanceof JikeyanAPIError && error.status === 403,
  );
});

test("tool credits", async () => {
  const payload = await client.getToolCredits();
  assert.equal(payload.available_points, 56);
  assert.equal(payload.frozen_points, 46);
  assert.equal(payload.ledger.length, 2);
});

test("missing key raises before any request", async () => {
  const keyless = new JikeyanClient({ toolBaseUrl: baseUrl, toolApiKey: "" });
  for (const call of [
    () => keyless.getToolCredits(),
    () => keyless.quoteReferenceCheck("text"),
    () => keyless.createReferenceCheckJob({ quoteId: "quote_0001", maxPoints: 5 }),
    () => keyless.getReferenceCheckJob("job_0001"),
  ]) {
    await assert.rejects(call, (error) => error instanceof JikeyanToolKeyError && /JIKEYAN_TOOL_API_KEY/.test(error.message));
  }
  assert.equal(last, null);
});

test("env key is used when the option is omitted", async () => {
  process.env.JIKEYAN_TOOL_API_KEY = KEY;
  try {
    const fromEnv = new JikeyanClient({ toolBaseUrl: baseUrl });
    assert.equal(fromEnv.toolKeyConfigured, true);
    assert.equal((await fromEnv.getToolCredits()).available_points, 56);
  } finally {
    delete process.env.JIKEYAN_TOOL_API_KEY;
  }
  assert.equal(last.headers.authorization, `Bearer ${KEY}`);
});

test("toString and errors never echo the key", () => {
  assert.doesNotMatch(String(client), /sk-test-tool-key-0001/);
  assert.match(String(client), /toolKeyConfigured=true/);
  assert.match(String(new JikeyanClient({ toolApiKey: "" })), /toolKeyConfigured=false/);
});

test("a key echoed by the server is redacted", async () => {
  const leaky = new JikeyanClient({ toolBaseUrl: baseUrl, toolApiKey: "revoke-me" });
  await assert.rejects(
    () => leaky.getToolCredits(),
    (error) => {
      assert.match(error.message, /invalid tool key/);
      assert.doesNotMatch(error.message, /revoke-me/);
      assert.match(error.message, /\*\*\*/);
      assert.doesNotMatch(JSON.stringify(error.payload), /revoke-me/);
      return error instanceof JikeyanAPIError && error.status === 401;
    },
  );
});

test("scrubSecret replaces every occurrence", () => {
  assert.deepEqual(scrubSecret({ a: "x-secret-x", b: ["secret"], c: 1 }, "secret"), {
    a: "x-***-x",
    b: ["***"],
    c: 1,
  });
  assert.equal(scrubSecret("plain", ""), "plain");
});

test("public reads stay zero-auth", async () => {
  const keyless = new JikeyanClient({ baseUrl, toolApiKey: "" });
  last = null;
  await keyless.health().catch(() => {});
  assert.equal(last?.headers.authorization, undefined);
});

test("CLI ref-quote prints a quote", async () => {
  const result = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "--tool-api-key",
    KEY,
    "ref-quote",
    "Doe J. 2020.\nRoe K. 2021.",
  ]);
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stdout, /quote_id: quote_0001/);
});

test("CLI ref-run requires --confirm-spend", async () => {
  const result = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "--tool-api-key",
    KEY,
    "ref-run",
    "quote_0001",
    "--max-points",
    "10",
  ]);
  assert.equal(result.status, 2);
  assert.match(result.stderr, /--confirm-spend/);
  assert.equal(last, null);
});

test("CLI ref-run confirms and prints the job", async () => {
  const result = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "--tool-api-key",
    KEY,
    "--json",
    "ref-run",
    "quote_0001",
    "--max-points",
    "10",
    "--confirm-spend",
  ]);
  assert.equal(result.status, 0, result.stderr);
  assert.equal(JSON.parse(result.stdout).job_id, "job_0001");
  assert.ok(last.headers["idempotency-key"]);
});

test("CLI ref-job csv and ref-credits", async () => {
  const csv = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "--tool-api-key",
    KEY,
    "ref-job",
    "job_0001",
    "--format",
    "csv",
  ]);
  assert.equal(csv.status, 0, csv.stderr);
  assert.match(csv.stdout, /^row,status/);

  const credits = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "--tool-api-key",
    KEY,
    "ref-credits",
  ]);
  assert.equal(credits.status, 0, credits.stderr);
  assert.match(credits.stdout, /available_points: 56/);
});

test("CLI without a key exits two and never leaks", async () => {
  const result = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "ref-credits",
  ]);
  assert.equal(result.status, 2);
  assert.match(result.stderr, /JIKEYAN_TOOL_API_KEY/);
  assert.equal(result.stdout, "");
  assert.equal(last, null);
});

test("CLI never echoes the key", async () => {
  const result = await runCli([
    "--base-url",
    baseUrl,
    "--tool-base-url",
    baseUrl,
    "--tool-api-key",
    "revoke-me",
    "ref-credits",
  ]);
  assert.equal(result.status, 1);
  assert.doesNotMatch(result.stderr, /revoke-me/);
  assert.match(result.stderr, /invalid tool key/);
});

test("CLI --version reports 1.3.0", async () => {
  const result = await runCli(["--version"]);
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stdout, /jikeyan-api 1\.3\.0/);
});
