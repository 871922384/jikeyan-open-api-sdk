export type MeshLanguage = "zh" | "en" | "ja" | "es" | "de" | "ko" | "fr" | "pt";

export type MeshDesign =
  | "rct"
  | "meta-analysis"
  | "systematic-review"
  | "cohort"
  | "case-control"
  | "cross-sectional"
  | "diagnostic"
  | "survival"
  | "prediction-model"
  | "case-report";

export type OaJournalKit = "checklist" | "submission-kit";

export type QuoteFormat = "auto" | "text" | "ris" | "bibtex" | "csv";

export type JobOutputFormat = "json" | "csv";

export const DEFAULT_BASE_URL: string;
export const DEFAULT_TOOL_BASE_URL: string;
export const DEFAULT_SHIFT_BASE_URL: string;
export const DEFAULT_TIMEOUT: number;
export const USER_AGENT: string;
export const TOOL_API_KEY_ENV: string;
export const TOOL_BASE_URL_ENV: string;
export const QUOTE_FORMATS: readonly QuoteFormat[];
export const TOOL_OUTPUT_FORMATS: readonly JobOutputFormat[];
export const MESH_LANGUAGES: readonly MeshLanguage[];
export const LANGUAGE_PREFIXES: Readonly<Record<MeshLanguage, string>>;
export const MESH_DESIGNS: readonly MeshDesign[];
export const DESIGN_QUERIES: Readonly<Record<MeshDesign, string>>;
export const OA_JOURNAL_KITS: readonly OaJournalKit[];

export interface JikeyanClientOptions {
  baseUrl?: string;
  timeout?: number;
  userAgent?: string;
  fetchImpl?: typeof fetch;
  toolApiKey?: string;
  toolBaseUrl?: string;
}

export interface HealthResponse {
  status: string;
  mode?: string;
  version: string;
  data_date?: string;
  uptime_seconds?: number;
  counts: Record<string, number>;
  urls?: Record<string, number>;
  memory?: Record<string, number>;
  [key: string]: unknown;
}

export interface OpenAPIDocument {
  openapi: string;
  info?: Record<string, unknown>;
  paths?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface PaperItem {
  slug: string;
  title: string;
  year: number;
  topic?: string;
  study_tag?: string;
  url: string;
  doi?: string;
  pmid?: string;
  journal?: string;
  authors_short?: string;
  oa_url?: string;
  bibtex?: string;
  ris?: string;
}

export interface PaperSearchResponse {
  query: string;
  year: number;
  count: number;
  items: PaperItem[];
}

export interface MeshItem {
  ui: string;
  term: string;
  slug: string;
  tree: string[];
  scope?: string;
  entries?: string[];
  url: string;
  pubmed_query: string;
}

export interface MeshSearchResponse {
  query: string;
  count: number;
  items: MeshItem[];
}

export interface JournalItem {
  title: string;
  slug: string;
  issn_l: string;
  issn: string[];
  publisher?: string;
  country?: string;
  country_code?: string;
  apc_status?: string;
  apc_usd?: number | null;
  fields?: string[];
  homepage?: string;
  url: string;
}

export interface JournalSearchResponse {
  query: string;
  country: string;
  no_apc: boolean;
  count: number;
  items: JournalItem[];
}

export interface SampleSizeParams {
  type: "two_means" | "two_proportions" | "schoenfeld";
  alpha?: number;
  power?: number;
  ratio?: number;
  dropout?: number;
  delta?: number;
  sd?: number;
  p1?: number;
  p2?: number;
  hr?: number;
  event_rate?: number;
  [key: string]: unknown;
}

export interface SampleSizeResult {
  type: string;
  alpha: number;
  power: number;
  z_alpha_two_sided: number;
  z_power: number;
  dropout: number;
  n_per_group: number;
  n_group_2: number;
  n_total: number;
  events?: number;
  formula: string;
  assumptions: string[];
}

export interface Table2x2Params {
  tp: number;
  fp: number;
  fn: number;
  tn: number;
}

export interface Table2x2Result {
  tp: number;
  fp: number;
  fn: number;
  tn: number;
  prevalence: number | null;
  sensitivity: number | null;
  specificity: number | null;
  ppv: number | null;
  npv: number | null;
  lr_positive: number | null;
  lr_negative: number | null;
  dor: number | null;
  kappa: number | null;
  accuracy: number | null;
  formula: string;
}

export interface GradeRiskParams {
  measure: "OR" | "RR" | "HR";
  effect: number;
  ci_low: number;
  ci_high: number;
  acr: number;
}

export interface GradeRiskResult {
  measure: string;
  effect: number;
  ci_low: number;
  ci_high: number;
  assumed_control_risk: number;
  risk_control: number;
  risk_intervention: number;
  risk_intervention_ci_low: number;
  risk_intervention_ci_high: number;
  per_1000_control: number;
  per_1000_intervention: number;
  per_1000_intervention_ci_low: number;
  per_1000_intervention_ci_high: number;
  absolute_risk_reduction: number;
  nnt: number;
  nnt_ci_low: number;
  nnt_ci_high: number;
  direction: string;
  formula: string;
}

export interface MeshDesignLinks {
  slug: string;
  design: MeshDesign;
  lang: MeshLanguage;
  url: string;
  urls: Record<MeshLanguage, string>;
  pubmed: string;
  query: string;
}

export interface OaJournalKitLinks {
  slug: string;
  kit: OaJournalKit;
  lang: MeshLanguage;
  url: string;
  urls: Record<MeshLanguage, string>;
}

export interface ShiftCompareLinks {
  pattern1: string;
  pattern2: string;
  year: number;
  lang: MeshLanguage;
  url: string;
  urls: Record<MeshLanguage, string>;
}

export interface ReferenceCheckQuote {
  quote_id: string;
  total_rows: number;
  checkable_count: number;
  duplicate_count: number;
  insufficient_count: number;
  max_points: number;
  price_version?: string;
  expires_at?: string;
  input_sha256?: string;
  [key: string]: unknown;
}

export interface ReferenceCheckJobItem {
  row: number;
  status: string;
  verdict?: string;
  charged_points?: number;
  evidence?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface ReferenceCheckJob {
  job_id: string;
  status: string;
  total_rows?: number;
  processed_rows?: number;
  charged_points?: number;
  released_points?: number;
  frozen_points?: number;
  items?: ReferenceCheckJobItem[];
  [key: string]: unknown;
}

export interface ToolCreditLedgerEntry {
  entry_type: string;
  points: number;
  created_at?: string;
  [key: string]: unknown;
}

export interface ToolCredits {
  available_points: number;
  frozen_points: number;
  free_trial_used?: boolean | number;
  ledger?: ToolCreditLedgerEntry[];
  keys?: Record<string, unknown>[];
  [key: string]: unknown;
}

export interface ReferenceCheckJobOptions {
  quoteId: string;
  maxPoints: number;
  idempotencyKey?: string;
}

export interface ManuscriptReviewQuote {
  quote_id: string;
  total_blocks?: number;
  checkable_count?: number;
  services?: string[];
  max_points?: number;
  price_version?: string;
  expires_at?: string;
  [key: string]: unknown;
}

export interface ManuscriptReviewJob {
  job_id: string;
  parent_job_id?: string;
  status: string;
  max_points?: number;
  frozen_points?: number;
  created_at?: string;
  [key: string]: unknown;
}

export interface ManuscriptArtifactDelete {
  artifact_id: string;
  deleted: boolean;
  [key: string]: unknown;
}

export interface ManuscriptQuoteOptions {
  privateUploadConsent?: boolean;
  studyType?: string;
  reportingStandard?: string;
}

export interface ManuscriptReviewJobOptions {
  quoteId: string;
  maxPoints: number;
  confirmSpend?: boolean;
  idempotencyKey?: string;
}

export interface ManuscriptRecheckOptions {
  confirmSpend?: boolean;
}

export interface PaperSearchOptions {
  q?: string;
  limit?: number;
  year?: number;
}

export interface MeshSearchOptions {
  q: string;
  limit?: number;
}

export interface JournalSearchOptions {
  q?: string;
  limit?: number;
  country?: string;
  noApc?: boolean;
}

export class JikeyanError extends Error {
  constructor(message: string);
}

export class JikeyanAPIError extends JikeyanError {
  constructor(status: number | null, message: string, options?: { path?: string; payload?: unknown });
  status: number | null;
  detail: string;
  path: string | null;
  payload: unknown;
}

export class JikeyanConnectionError extends JikeyanError {
  constructor(message: string);
}

export class JikeyanToolKeyError extends JikeyanError {
  constructor(message: string);
}

export function scrubSecret<T>(value: T, secret: string): T;

export class JikeyanClient {
  constructor(options?: JikeyanClientOptions);
  readonly baseUrl: string;
  readonly toolBaseUrl: string;
  readonly timeout: number;
  readonly userAgent: string;
  readonly fetchImpl: typeof fetch;
  readonly toolKeyConfigured: boolean;

  request(path: string, params?: Record<string, unknown>, options?: { accept?: string }): Promise<string>;
  requestJson(path: string, params?: Record<string, unknown>): Promise<Record<string, unknown>>;

  health(): Promise<HealthResponse>;
  openapi(): Promise<OpenAPIDocument>;
  searchOaPapers(options?: PaperSearchOptions): Promise<PaperSearchResponse>;
  paperBibtex(slug: string): Promise<string>;
  paperRis(slug: string): Promise<string>;
  searchMesh(options?: MeshSearchOptions): Promise<MeshSearchResponse>;
  searchOaJournals(options?: JournalSearchOptions): Promise<JournalSearchResponse>;
  sampleSize(params: SampleSizeParams): Promise<SampleSizeResult>;
  table2x2(params: Table2x2Params): Promise<Table2x2Result>;
  gradeRisk(params: GradeRiskParams): Promise<GradeRiskResult>;

  toolRequest(
    method: string,
    path: string,
    options?: {
      body?: unknown;
      params?: Record<string, unknown>;
      headers?: Record<string, string>;
      accept?: string;
    },
  ): Promise<string>;
  toolRequestJson(
    method: string,
    path: string,
    options?: { body?: unknown; params?: Record<string, unknown>; headers?: Record<string, string> },
  ): Promise<Record<string, unknown>>;
  quoteReferenceCheck(
    itemsOrText: string | Record<string, unknown>[],
    options?: { format?: QuoteFormat },
  ): Promise<ReferenceCheckQuote>;
  createReferenceCheckJob(options: ReferenceCheckJobOptions): Promise<ReferenceCheckJob>;
  getReferenceCheckJob(jobId: string, options?: { outputFormat?: "json" }): Promise<ReferenceCheckJob>;
  getReferenceCheckJob(jobId: string, options: { outputFormat: "csv" }): Promise<string>;
  getToolCredits(): Promise<ToolCredits>;

  quoteManuscriptReview(
    blocksOrText: string | Record<string, unknown>[],
    services: string[],
    options?: ManuscriptQuoteOptions,
  ): Promise<ManuscriptReviewQuote>;
  createManuscriptReviewJob(options: ManuscriptReviewJobOptions): Promise<ManuscriptReviewJob>;
  recheckManuscriptReview(
    parentJobId: string,
    blocksOrText: string | Record<string, unknown>[],
    options?: ManuscriptRecheckOptions,
  ): Promise<ManuscriptReviewJob>;
  deleteManuscriptArtifact(artifactId: string): Promise<ManuscriptArtifactDelete>;
}

export function buildMeshDesignUrl(
  slug: string,
  design: MeshDesign,
  options?: { lang?: MeshLanguage; baseUrl?: string },
): MeshDesignLinks;

export function buildOaJournalKitUrl(
  slug: string,
  kit?: OaJournalKit,
  options?: { lang?: MeshLanguage; baseUrl?: string },
): OaJournalKitLinks;

export function buildShiftCompareUrl(
  pattern1: string,
  pattern2: string,
  options?: { year?: number; lang?: MeshLanguage; baseUrl?: string },
): ShiftCompareLinks;
