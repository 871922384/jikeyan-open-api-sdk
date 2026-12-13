/**
 * Zero-dependency ESM client for the Jikeyan open research API.
 * Requires Node.js 20 or newer (native fetch).
 */

export const DEFAULT_BASE_URL = "https://global.jikeyan.cn";
export const DEFAULT_TOOL_BASE_URL = "https://api.jikeyan.cn";
export const DEFAULT_SHIFT_BASE_URL = "https://jipaiban.junshian.cn";
export const DEFAULT_TIMEOUT = 15000;
export const USER_AGENT =
  "jikeyan-open-api-sdk/1.4.0 (+https://github.com/871922384/jikeyan-open-api-sdk)";

export const TOOL_API_KEY_ENV = "JIKEYAN_TOOL_API_KEY";
export const TOOL_BASE_URL_ENV = "JIKEYAN_TOOL_BASE_URL";
export const QUOTE_FORMATS = Object.freeze(["auto", "text", "ris", "bibtex", "csv"]);
export const TOOL_OUTPUT_FORMATS = Object.freeze(["json", "csv"]);

export const MESH_LANGUAGES = Object.freeze(["zh", "en", "ja", "es", "de", "ko", "fr", "pt"]);

export const LANGUAGE_PREFIXES = Object.freeze({
  zh: "",
  en: "/en",
  ja: "/ja",
  es: "/es",
  de: "/de",
  ko: "/ko",
  fr: "/fr",
  pt: "/pt",
});

export const MESH_DESIGNS = Object.freeze([
  "rct",
  "meta-analysis",
  "systematic-review",
  "cohort",
  "case-control",
  "cross-sectional",
  "diagnostic",
  "survival",
  "prediction-model",
  "case-report",
]);

export const OA_JOURNAL_KITS = Object.freeze(["checklist", "submission-kit"]);

export const DESIGN_QUERIES = Object.freeze({
  rct: 'Randomized Controlled Trial[ptyp] OR "randomized controlled trial"[tiab] OR randomised[tiab] OR "random allocation"[tiab] OR placebo[tiab]',
  "meta-analysis":
    'Meta-Analysis[ptyp] OR Systematic Review[ptyp] OR "meta-analysis"[tiab] OR "systematic review"[tiab]',
  "systematic-review":
    '"Systematic Review"[ptyp] OR "systematic review"[tiab] OR "systematic reviews as topic"[MeSH Terms] OR PRISMA[tiab] OR "scoping review"[tiab]',
  cohort:
    "Cohort Studies[MeSH Terms] OR cohort[tiab] OR longitudinal[tiab] OR prospective[tiab] OR retrospective[tiab]",
  "case-control":
    'Case-Control Studies[MeSH Terms] OR "case-control"[tiab] OR "odds ratio"[tiab] OR "matched controls"[tiab]',
  "cross-sectional":
    '"Cross-Sectional Studies"[MeSH Terms] OR "cross-sectional"[tiab] OR "prevalence study"[tiab] OR "cross-sectional study"[tiab]',
  diagnostic:
    '"Diagnostic Techniques and Procedures"[MeSH Terms] OR "Sensitivity and Specificity"[MeSH Terms] OR "diagnostic accuracy"[tiab] OR sensitivity[tiab] OR specificity[tiab]',
  survival:
    '"Survival Analysis"[MeSH Terms] OR "Kaplan-Meier"[tiab] OR "hazard ratio"[tiab] OR "proportional hazards"[tiab] OR survival[tiab]',
  "prediction-model":
    '"Models, Statistical"[MeSH Terms] OR "prediction model"[tiab] OR "clinical prediction rule"[tiab] OR "risk prediction"[tiab] OR "risk score"[tiab] OR nomogram[tiab]',
  "case-report":
    '"Case Reports"[ptyp] OR "case report"[tiab] OR "case series"[tiab] OR "case reports as topic"[MeSH Terms]',
});

export class JikeyanError extends Error {
  constructor(message) {
    super(message);
    this.name = "JikeyanError";
  }
}

export class JikeyanAPIError extends JikeyanError {
  constructor(status, message, { path, payload } = {}) {
    super(`${status == null ? "" : `HTTP ${status}: `}${message}`);
    this.name = "JikeyanAPIError";
    this.status = status ?? null;
    this.detail = message;
    this.path = path ?? null;
    this.payload = payload ?? null;
  }
}

export class JikeyanConnectionError extends JikeyanError {
  constructor(message) {
    super(message);
    this.name = "JikeyanConnectionError";
  }
}

export class JikeyanToolKeyError extends JikeyanError {
  constructor(message) {
    super(message);
    this.name = "JikeyanToolKeyError";
  }
}

/** Replace every occurrence of a secret so it can never reach logs or errors. */
export function scrubSecret(value, secret) {
  if (!secret) return value;
  if (typeof value === "string") return value.split(secret).join("***");
  if (Array.isArray(value)) return value.map((item) => scrubSecret(item, secret));
  if (value && typeof value === "object") {
    const out = {};
    for (const [key, item] of Object.entries(value)) out[key] = scrubSecret(item, secret);
    return out;
  }
  return value;
}

function cleanParams(params) {
  const out = {};
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value === undefined || value === null) continue;
    out[key] = typeof value === "boolean" ? (value ? "true" : "false") : String(value);
  }
  return out;
}

function checkLimit(limit) {
  if (!Number.isInteger(limit)) throw new Error("limit must be an integer");
  if (limit < 1 || limit > 100) throw new Error("limit must be between 1 and 100");
  return limit;
}

function checkSlug(slug) {
  const value = String(slug ?? "").trim();
  if (!/^[a-z0-9][a-z0-9-]{0,119}$/.test(value) || value.endsWith("-")) {
    throw new Error("slug may contain only lowercase letters, digits and hyphens");
  }
  return value;
}

function checkNumber(value, name, minimum, maximum) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error(`${name} must be a number`);
  }
  if (minimum !== undefined && value < minimum) throw new Error(`${name} must be >= ${minimum}`);
  if (maximum !== undefined && value > maximum) throw new Error(`${name} must be <= ${maximum}`);
  return value;
}

function checkInteger(value, name, minimum) {
  if (!Number.isInteger(value)) throw new Error(`${name} must be an integer`);
  if (minimum !== undefined && value < minimum) throw new Error(`${name} must be >= ${minimum}`);
  return value;
}

function requireFields(params, names) {
  const missing = names.filter((name) => params[name] === undefined || params[name] === null);
  if (missing.length > 0) {
    throw new Error(`missing required parameter(s): ${missing.join(", ")}`);
  }
}

function scrubAll(value, secrets) {
  let out = value;
  for (const secret of secrets) out = scrubSecret(out, secret);
  return out;
}

function checkOptionalText(value, name, limit = 120) {
  if (value === undefined || value === null) return undefined;
  const text = String(value).trim();
  if (!text) return undefined;
  if (text.length > limit) throw new Error(`${name} must be at most ${limit} characters`);
  return text;
}

function checkServices(services) {
  if (!Array.isArray(services) || services.length === 0) {
    throw new Error("services must be a non-empty array of service names");
  }
  return services.map((service, index) => {
    if (typeof service !== "string") throw new Error(`service ${index} must be a string`);
    const name = service.trim();
    if (!/^[A-Za-z0-9_-]{1,128}$/.test(name)) {
      throw new Error(`service ${index} must be a non-empty identifier`);
    }
    return name;
  });
}

function manuscriptContent(blocksOrText) {
  if (typeof blocksOrText === "string") {
    const text = blocksOrText.trim();
    if (!text) throw new Error("manuscript text is required");
    return { body: { text }, secrets: [text] };
  }
  if (Array.isArray(blocksOrText)) {
    if (blocksOrText.length === 0) {
      throw new Error("at least one manuscript block is required");
    }
    const blocks = [];
    const secrets = [];
    blocksOrText.forEach((block, index) => {
      if (block === null || typeof block !== "object" || Array.isArray(block)) {
        throw new Error(`manuscript block ${index} must be an object`);
      }
      const record = { ...block };
      blocks.push(record);
      for (const value of Object.values(record)) {
        if (typeof value === "string" && value.trim()) secrets.push(value.trim());
      }
    });
    return { body: { blocks }, secrets };
  }
  throw new Error("blocksOrText must be a string or an array of blocks");
}

export class JikeyanClient {
  #toolApiKey;

  /**
   * @param {{baseUrl?: string, timeout?: number, userAgent?: string, fetchImpl?: typeof fetch, toolApiKey?: string, toolBaseUrl?: string}} [options]
   */
  constructor(options = {}) {
    const {
      baseUrl = DEFAULT_BASE_URL,
      timeout = DEFAULT_TIMEOUT,
      userAgent = USER_AGENT,
      fetchImpl = globalThis.fetch,
      toolApiKey = process.env[TOOL_API_KEY_ENV],
      toolBaseUrl = process.env[TOOL_BASE_URL_ENV] ?? DEFAULT_TOOL_BASE_URL,
    } = options;
    if (!/^https?:\/\//.test(baseUrl)) {
      throw new Error("baseUrl must start with http:// or https://");
    }
    if (!/^https?:\/\//.test(toolBaseUrl)) {
      throw new Error("toolBaseUrl must start with http:// or https://");
    }
    if (!(timeout > 0)) throw new Error("timeout must be positive");
    if (typeof fetchImpl !== "function") {
      throw new JikeyanError("global fetch is unavailable; pass options.fetchImpl");
    }
    this.baseUrl = baseUrl.replace(/\/+$/, "");
    this.toolBaseUrl = toolBaseUrl.replace(/\/+$/, "");
    this.timeout = Number(timeout);
    this.userAgent = userAgent;
    this.fetchImpl = fetchImpl;
    this.#toolApiKey = String(toolApiKey ?? "").trim();
  }

  /** Whether a hosted tool API key is configured (never the key itself). */
  get toolKeyConfigured() {
    return this.#toolApiKey.length > 0;
  }

  toString() {
    return `JikeyanClient(baseUrl=${this.baseUrl}, toolBaseUrl=${this.toolBaseUrl}, toolKeyConfigured=${this.toolKeyConfigured})`;
  }

  async request(path, params = {}, { accept = "application/json" } = {}) {
    const url = new URL(this.baseUrl + path);
    for (const [key, value] of Object.entries(cleanParams(params))) {
      url.searchParams.set(key, value);
    }
    let response;
    try {
      response = await this.fetchImpl(url, {
        headers: { Accept: accept, "User-Agent": this.userAgent },
        signal: AbortSignal.timeout(this.timeout),
      });
    } catch (error) {
      throw new JikeyanConnectionError(`cannot reach ${this.baseUrl}: ${error.message}`);
    }
    const body = await response.text();
    if (!response.ok) {
      let payload = null;
      try {
        payload = JSON.parse(body);
      } catch {
        payload = null;
      }
      const message =
        payload && typeof payload === "object"
          ? String(payload.error ?? payload.message ?? body.slice(0, 300))
          : body.slice(0, 300) || response.statusText;
      throw new JikeyanAPIError(response.status, message, { path, payload });
    }
    return body;
  }

  async requestJson(path, params = {}) {
    const body = await this.request(path, params);
    let payload;
    try {
      payload = JSON.parse(body);
    } catch {
      throw new JikeyanAPIError(null, "response is not valid JSON", { path, payload: body });
    }
    if (payload === null || typeof payload !== "object" || Array.isArray(payload)) {
      throw new JikeyanAPIError(null, "response JSON is not an object", { path, payload });
    }
    return payload;
  }

  health() {
    return this.requestJson("/api/v1/health");
  }

  openapi() {
    return this.requestJson("/api/v1/openapi.json");
  }

  searchOaPapers({ q, limit = 20, year } = {}) {
    const query = String(q ?? "").trim();
    if (year !== undefined) {
      checkInteger(year, "year");
      if (year < 1990 || year > 2027) throw new Error("year must be between 1990 and 2027");
    }
    if (!query && year === undefined) throw new Error("q or year is required");
    return this.requestJson("/api/v1/oa-papers/search", {
      q: query || undefined,
      year,
      limit: checkLimit(limit),
    });
  }

  paperBibtex(slug) {
    return this.request(`/api/v1/oa-papers/${encodeURIComponent(checkSlug(slug))}.bib`, {}, {
      accept: "application/x-bibtex, text/plain;q=0.9",
    });
  }

  paperRis(slug) {
    return this.request(`/api/v1/oa-papers/${encodeURIComponent(checkSlug(slug))}.ris`, {}, {
      accept: "application/x-research-info-systems, text/plain;q=0.9",
    });
  }

  searchMesh({ q, limit = 20 } = {}) {
    const query = String(q ?? "").trim();
    if (!query) throw new Error("q is required");
    return this.requestJson("/api/v1/mesh/search", { q: query, limit: checkLimit(limit) });
  }

  searchOaJournals({ q, limit = 20, country, noApc = false } = {}) {
    const query = String(q ?? "").trim();
    const countryValue = String(country ?? "").trim();
    if (!query && !countryValue && !noApc) throw new Error("q, country or noApc is required");
    return this.requestJson("/api/v1/oa-journals/search", {
      q: query || undefined,
      country: countryValue || undefined,
      no_apc: Boolean(noApc),
      limit: checkLimit(limit),
    });
  }

  sampleSize(params = {}) {
    const type = params.type;
    if (!["two_means", "two_proportions", "schoenfeld"].includes(type)) {
      throw new Error("type must be two_means, two_proportions or schoenfeld");
    }
    const required = {
      two_means: ["delta", "sd"],
      two_proportions: ["p1", "p2"],
      schoenfeld: ["hr"],
    }[type];
    requireFields(params, required);
    const values = { ...params };
    for (const name of ["alpha", "power"]) {
      if (values[name] !== undefined) {
        values[name] = checkNumber(values[name], name, 0.0001, 0.9999);
      }
    }
    if (values.ratio !== undefined) values.ratio = checkNumber(values.ratio, "ratio", 0.01, 100);
    if (values.dropout !== undefined) values.dropout = checkNumber(values.dropout, "dropout", 0, 0.9);
    return this.requestJson("/api/v1/calculators/sample-size", values);
  }

  table2x2(params = {}) {
    requireFields(params, ["tp", "fp", "fn", "tn"]);
    const values = {
      tp: checkInteger(params.tp, "tp", 0),
      fp: checkInteger(params.fp, "fp", 0),
      fn: checkInteger(params.fn, "fn", 0),
      tn: checkInteger(params.tn, "tn", 0),
    };
    if (values.tp + values.fp + values.fn + values.tn === 0) {
      throw new Error("the 2x2 table must contain at least one observation");
    }
    return this.requestJson("/api/v1/calculators/table2x2", values);
  }

  gradeRisk(params = {}) {
    requireFields(params, ["measure", "effect", "ci_low", "ci_high", "acr"]);
    const measure = String(params.measure).trim().toUpperCase();
    if (!["OR", "RR", "HR"].includes(measure)) throw new Error("measure must be OR, RR or HR");
    const values = { measure };
    for (const name of ["effect", "ci_low", "ci_high"]) {
      values[name] = checkNumber(params[name], name, 0.000001);
    }
    values.acr = checkNumber(params.acr, "acr", 0.000001, 0.999999);
    if (values.ci_low > values.ci_high) throw new Error("ci_low must be <= ci_high");
    return this.requestJson("/api/v1/calculators/grade-risk", values);
  }

  #toolHeaders(extra = {}) {
    const key = this.#toolApiKey;
    if (!key) {
      throw new JikeyanToolKeyError(
        "a hosted tool API key is required; pass options.toolApiKey or set " +
          `${TOOL_API_KEY_ENV}. The zero-auth read methods need no key.`,
      );
    }
    return {
      Accept: "application/json",
      Authorization: `Bearer ${key}`,
      "User-Agent": this.userAgent,
      ...extra,
    };
  }

  async toolRequest(
    method,
    path,
    { body, params = {}, headers = {}, accept = "application/json" } = {},
  ) {
    const url = new URL(this.toolBaseUrl + path);
    for (const [key, value] of Object.entries(cleanParams(params))) {
      url.searchParams.set(key, value);
    }
    const requestHeaders = this.#toolHeaders(headers);
    requestHeaders.Accept = accept;
    const init = { method, headers: requestHeaders, signal: AbortSignal.timeout(this.timeout) };
    if (body !== undefined) {
      init.body = JSON.stringify(body);
      requestHeaders["Content-Type"] = "application/json";
    }
    let response;
    try {
      response = await this.fetchImpl(url, init);
    } catch (error) {
      throw new JikeyanConnectionError(
        `cannot reach ${this.toolBaseUrl}: ${scrubSecret(String(error.message), this.#toolApiKey)}`,
      );
    }
    const text = await response.text();
    if (!response.ok) {
      let payload = null;
      try {
        payload = JSON.parse(text);
      } catch {
        payload = null;
      }
      const message =
        payload && typeof payload === "object"
          ? String(payload.error ?? payload.message ?? text.slice(0, 300))
          : text.slice(0, 300) || response.statusText;
      throw new JikeyanAPIError(response.status, scrubSecret(message, this.#toolApiKey), {
        path,
        payload: scrubSecret(payload, this.#toolApiKey),
      });
    }
    return text;
  }

  async toolRequestJson(method, path, options = {}) {
    const text = await this.toolRequest(method, path, options);
    let payload;
    try {
      payload = JSON.parse(text);
    } catch {
      throw new JikeyanAPIError(null, "response is not valid JSON", {
        path,
        payload: text.slice(0, 300),
      });
    }
    if (payload === null || typeof payload !== "object" || Array.isArray(payload)) {
      throw new JikeyanAPIError(null, "response JSON is not an object", { path, payload });
    }
    return payload;
  }

  quoteReferenceCheck(itemsOrText, { format = "auto" } = {}) {
    const value = String(format ?? "auto").trim().toLowerCase();
    if (!QUOTE_FORMATS.includes(value)) {
      throw new Error(`format must be one of: ${QUOTE_FORMATS.join(", ")}`);
    }
    const body = { format: value };
    if (typeof itemsOrText === "string") {
      const text = itemsOrText.trim();
      if (!text) throw new Error("reference text is required");
      body.text = text;
    } else if (Array.isArray(itemsOrText)) {
      if (itemsOrText.length === 0) throw new Error("at least one reference item is required");
      body.items = itemsOrText.map((item, index) => {
        if (item === null || typeof item !== "object" || Array.isArray(item)) {
          throw new Error(`reference item ${index} must be an object`);
        }
        return { ...item };
      });
    } else {
      throw new Error("itemsOrText must be a string or an array of items");
    }
    return this.toolRequestJson("POST", "/api/v1/tools/reference-check/quotes", { body });
  }

  createReferenceCheckJob({ quoteId, maxPoints, idempotencyKey } = {}) {
    const quote = String(quoteId ?? "").trim();
    if (!/^[A-Za-z0-9_-]{1,128}$/.test(quote)) {
      throw new Error("quoteId must be a non-empty identifier");
    }
    const points = checkInteger(maxPoints, "maxPoints", 1);
    const key = String(idempotencyKey ?? "").trim() || crypto.randomUUID();
    if (key.length > 200 || /\s/.test(key)) {
      throw new Error("idempotencyKey must be 1-200 characters without spaces");
    }
    return this.toolRequestJson("POST", "/api/v1/tools/reference-check/jobs", {
      body: { quote_id: quote, max_points: points },
      headers: { "Idempotency-Key": key },
    });
  }

  getReferenceCheckJob(jobId, { outputFormat = "json" } = {}) {
    const job = String(jobId ?? "").trim();
    if (!/^[A-Za-z0-9_-]{1,128}$/.test(job)) {
      throw new Error("jobId must be a non-empty identifier");
    }
    const format = String(outputFormat ?? "json").trim().toLowerCase();
    if (!TOOL_OUTPUT_FORMATS.includes(format)) {
      throw new Error("outputFormat must be json or csv");
    }
    const path = `/api/v1/tools/jobs/${encodeURIComponent(job)}`;
    if (format === "csv") {
      return this.toolRequest("GET", path, {
        params: { format: "csv" },
        accept: "text/csv, text/plain;q=0.9",
      });
    }
    return this.toolRequestJson("GET", path, { params: { format: "json" } });
  }

  getToolCredits() {
    return this.toolRequestJson("GET", "/api/v1/tools/credits");
  }

  async #manuscriptJson(method, path, { body, secrets = [], headers } = {}) {
    try {
      return await this.toolRequestJson(method, path, { body, headers });
    } catch (error) {
      if (!(error instanceof JikeyanAPIError)) throw error;
      throw new JikeyanAPIError(error.status, scrubAll(error.detail, secrets), {
        path: error.path,
        payload: scrubAll(error.payload, secrets),
      });
    }
  }

  quoteManuscriptReview(
    blocksOrText,
    services,
    { privateUploadConsent = false, studyType, reportingStandard } = {},
  ) {
    const { body, secrets } = manuscriptContent(blocksOrText);
    body.services = checkServices(services);
    body.private_upload_consent = Boolean(privateUploadConsent);
    const study = checkOptionalText(studyType, "studyType");
    if (study) body.study_type = study;
    const standard = checkOptionalText(reportingStandard, "reportingStandard");
    if (standard) body.reporting_standard = standard;
    return this.#manuscriptJson("POST", "/api/v1/tools/manuscript-review/quotes", {
      body,
      secrets,
    });
  }

  createManuscriptReviewJob({ quoteId, maxPoints, confirmSpend = false, idempotencyKey } = {}) {
    if (confirmSpend !== true) {
      throw new Error(
        "createManuscriptReviewJob freezes credits; pass confirmSpend: true to continue",
      );
    }
    const quote = String(quoteId ?? "").trim();
    if (!/^[A-Za-z0-9_-]{1,128}$/.test(quote)) {
      throw new Error("quoteId must be a non-empty identifier");
    }
    const points = checkInteger(maxPoints, "maxPoints", 1);
    const key = String(idempotencyKey ?? "").trim() || crypto.randomUUID();
    if (key.length > 200 || /\s/.test(key)) {
      throw new Error("idempotencyKey must be 1-200 characters without spaces");
    }
    return this.#manuscriptJson("POST", "/api/v1/tools/manuscript-review/jobs", {
      body: { quote_id: quote, max_points: points },
      headers: { "Idempotency-Key": key },
    });
  }

  recheckManuscriptReview(parentJobId, blocksOrText, { confirmSpend = false } = {}) {
    if (confirmSpend !== true) {
      throw new Error(
        "recheckManuscriptReview freezes credits; pass confirmSpend: true to continue",
      );
    }
    const parent = String(parentJobId ?? "").trim();
    if (!/^[A-Za-z0-9_-]{1,128}$/.test(parent)) {
      throw new Error("parentJobId must be a non-empty identifier");
    }
    const { body, secrets } = manuscriptContent(blocksOrText);
    body.parent_job_id = parent;
    return this.#manuscriptJson("POST", "/api/v1/tools/manuscript-review/recheck", {
      body,
      secrets,
    });
  }

  async deleteManuscriptArtifact(artifactId) {
    const artifact = String(artifactId ?? "").trim();
    if (!/^[A-Za-z0-9_-]{1,128}$/.test(artifact)) {
      throw new Error("artifactId must be a non-empty identifier");
    }
    const path = `/api/v1/tools/manuscript-review/artifacts/${encodeURIComponent(artifact)}`;
    const text = await this.toolRequest("DELETE", path);
    if (!text.trim()) return { artifact_id: artifact, deleted: true };
    let payload;
    try {
      payload = JSON.parse(text);
    } catch {
      throw new JikeyanAPIError(null, "response is not valid JSON", {
        path,
        payload: text.slice(0, 300),
      });
    }
    if (payload === null || typeof payload !== "object" || Array.isArray(payload)) {
      throw new JikeyanAPIError(null, "response JSON is not an object", { path, payload });
    }
    return payload;
  }
}

function slugTerm(slug) {
  const parts = slug.split("-");
  if (
    parts.length > 1 &&
    parts[0].length === 7 &&
    /^[a-z]\d{6}$/.test(parts[0])
  ) {
    parts.shift();
  }
  return parts.join(" ");
}

/**
 * Build canonical links for one MeSH x study-design page in all eight locales.
 *
 * @param {string} slug MeSH descriptor slug.
 * @param {string} design One of MESH_DESIGNS.
 * @param {{lang?: string, baseUrl?: string}} [options]
 * @returns {{slug: string, design: string, lang: string, url: string, urls: Record<string, string>, pubmed: string, query: string}}
 */
export function buildMeshDesignUrl(slug, design, { lang = "en", baseUrl = DEFAULT_BASE_URL } = {}) {
  const slugValue = checkSlug(slug);
  if (!MESH_DESIGNS.includes(design)) {
    throw new Error(`design must be one of: ${MESH_DESIGNS.join(", ")}`);
  }
  if (!MESH_LANGUAGES.includes(lang)) {
    throw new Error(`lang must be one of: ${MESH_LANGUAGES.join(", ")}`);
  }
  const origin = baseUrl.replace(/\/+$/, "");
  const urls = {};
  for (const code of MESH_LANGUAGES) {
    urls[code] = `${origin}${LANGUAGE_PREFIXES[code]}/mesh/${slugValue}/design/${design}/`;
  }
  const term = slugTerm(slugValue);
  const query = `("${term}"[MeSH Terms]) AND (${DESIGN_QUERIES[design]})`;
  return {
    slug: slugValue,
    design,
    lang,
    url: urls[lang],
    urls,
    pubmed: `https://pubmed.ncbi.nlm.nih.gov/?term=${encodeURIComponent(query)}`,
    query,
  };
}

/**
 * Build canonical links for one OA journal checklist or submission kit.
 *
 * @param {string} slug OA journal slug.
 * @param {"checklist"|"submission-kit"} [kit]
 * @param {{lang?: string, baseUrl?: string}} [options]
 * @returns {{slug: string, kit: string, lang: string, url: string, urls: Record<string, string>}}
 */
export function buildOaJournalKitUrl(
  slug,
  kit = "checklist",
  { lang = "en", baseUrl = DEFAULT_BASE_URL } = {},
) {
  const slugValue = checkSlug(slug);
  if (!OA_JOURNAL_KITS.includes(kit)) {
    throw new Error(`kit must be one of: ${OA_JOURNAL_KITS.join(", ")}`);
  }
  if (!MESH_LANGUAGES.includes(lang)) {
    throw new Error(`lang must be one of: ${MESH_LANGUAGES.join(", ")}`);
  }
  const origin = baseUrl.replace(/\/+$/, "");
  const urls = {};
  for (const code of MESH_LANGUAGES) {
    urls[code] = `${origin}${LANGUAGE_PREFIXES[code]}/oa-directory/${slugValue}/${kit}/`;
  }
  return { slug: slugValue, kit, lang, url: urls[lang], urls };
}

function checkPattern(value) {
  const pattern = String(value ?? "").trim().toLowerCase();
  if (!/^[a-z0-9_]{1,80}$/.test(pattern)) {
    throw new Error("pattern may contain only lowercase letters, digits and underscores");
  }
  return pattern;
}

/**
 * Build canonical links for one two-pattern shift comparison page.
 *
 * @param {string} pattern1
 * @param {string} pattern2
 * @param {{year?: number, lang?: string, baseUrl?: string}} [options]
 * @returns {{pattern1: string, pattern2: string, year: number, lang: string, url: string, urls: Record<string, string>}}
 */
export function buildShiftCompareUrl(
  pattern1,
  pattern2,
  { year = 2027, lang = "en", baseUrl = DEFAULT_SHIFT_BASE_URL } = {},
) {
  const first = checkPattern(pattern1);
  const second = checkPattern(pattern2);
  if (first === second) throw new Error("pattern1 and pattern2 must differ");
  if (!Number.isInteger(year) || year < 2026 || year > 2028) {
    throw new Error("year must be 2026, 2027 or 2028");
  }
  if (!MESH_LANGUAGES.includes(lang)) {
    throw new Error(`lang must be one of: ${MESH_LANGUAGES.join(", ")}`);
  }
  const origin = baseUrl.replace(/\/+$/, "");
  const urls = {};
  for (const code of MESH_LANGUAGES) {
    urls[code] = `${origin}${LANGUAGE_PREFIXES[code]}/shift-hub/compare/${first}-vs-${second}/${year}/`;
  }
  return { pattern1: first, pattern2: second, year, lang, url: urls[lang], urls };
}
