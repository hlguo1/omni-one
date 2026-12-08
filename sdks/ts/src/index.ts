/**
 * Omni-One TypeScript SDK — local-first seller OS client.
 * =====================================================================
 * Fetch-based, works on node18+ and browsers. $0, offline-friendly.
 *
 * ```ts
 * import { OmniOneClient } from "@omni-one/sdk-ts";
 *
 * const client = new OmniOneClient({ baseUrl: "http://localhost:5003" });
 * const health = await client.health();            // { status: "alive", ... }
 * const briefing = await client.briefingDemo();    // GMV 274.00 / profit 169.09
 * const close = await client.close({ demo: true }); // CloseBundle (cited)
 * console.log(close.headline);                     // "Profit $169.09 ..."
 * console.log(close.kpis.true_profit);             // 169.09
 * console.log(close.kpis.money_at_risk_usd);       // > 0
 * console.log(close.reorder_sheet[0].citation);    // "inventory.csv:2" (verbatim)
 * ```
 *
 * DESIGN RULES (mirror the Python SDK in src/omni_one/client.py):
 *  - Retry with backoff: 3 tries total on 429 / 5xx, exponential backoff
 *    (400ms, 800ms) with jitter. Non-retryable 4xx throws immediately.
 *  - Timeout: per-request AbortController timeout (default 30s), surfaced
 *    as OmniOneTimeoutError.
 *  - Auth: apiKey header `X-API-Key` on every request when configured.
 *  - file:line passthrough: citation strings (e.g. "inventory.csv:2",
 *    "instagram_dm.txt:1") are NEVER stripped, lowercased, truncated, or
 *    re-mapped. JSON is parsed verbatim; helpers copy citations as-is.
 *    Tests assert citations still contain ".csv:" / ".txt:" after every
 *    transform (see tests/run.mjs).
 *  - ESM + CJS friendly: package.json dual exports (import + require),
 *    no node-only imports at module top-level (fetch is injected / global).
 *  - No dependencies: only the global fetch API (node18+ / browsers).
 *
 * CITATION CONTRACT (both SDKs must satisfy tests/unit/test_sdk_contract.py):
 *  CloseBundle fields: headline, kpis { gmv, true_profit, money_at_risk_usd },
 *  reorder_sheet[0] { product, reorder_qty, citation },
 *  reply_queue[0] { draft, citation }, po_draft.
 *  This file MUST keep those exact field names (the contract test greps for
 *  them). Do not rename without updating the Python + Go SDKs together.
 *
 * @packageDocumentation
 */

// ---------------------------------------------------------------------------
// Version + defaults
// ---------------------------------------------------------------------------

/** SDK version (mirrors package.json). */
export const SDK_VERSION = "4.1.0";

/** Default request timeout in milliseconds (30s, mirrors Python SDK). */
export const DEFAULT_TIMEOUT_MS = 30_000;

/** Max attempts per request (initial + 2 retries = 3 tries). */
export const MAX_ATTEMPTS = 3;

/** Base backoff in ms (attempt 1 -> 400ms, attempt 2 -> 800ms, + jitter). */
export const BASE_BACKOFF_MS = 400;

/** HTTP statuses worth retrying (429 + 5xx). */
export const RETRYABLE_STATUSES = new Set([408, 429, 500, 502, 503, 504]);

// ---------------------------------------------------------------------------
// Error types
// ---------------------------------------------------------------------------

/**
 * Base SDK error. Carries HTTP status + endpoint for debuggability.
 */
export class OmniOneError extends Error {
  /** HTTP status code (0 = network/timeout, no response). */
  readonly status: number;
  /** API path that failed (e.g. "/api/v1/seller/close"). */
  readonly path: string;
  /** How many attempts were made (1..MAX_ATTEMPTS). */
  readonly attempts: number;

  constructor(message: string, opts?: { status?: number; path?: string; attempts?: number }) {
    super(message);
    this.name = "OmniOneError";
    this.status = opts?.status ?? 0;
    this.path = opts?.path ?? "";
    this.attempts = opts?.attempts ?? 1;
  }
}

/**
 * Timeout error (AbortController fired before the server answered).
 */
export class OmniOneTimeoutError extends OmniOneError {
  /** Timeout budget in ms. */
  readonly timeoutMs: number;
  constructor(path: string, timeoutMs: number, attempts: number) {
    super(`omni-one request timed out after ${timeoutMs}ms (${path}, ${attempts} attempt(s))`, {
      status: 0,
      path,
      attempts,
    });
    this.name = "OmniOneTimeoutError";
    this.timeoutMs = timeoutMs;
  }
}

/**
 * Rate-limit error (HTTP 429 exhausted all retries).
 */
export class OmniOneRateLimitError extends OmniOneError {
  constructor(path: string, attempts: number) {
    super(`omni-one rate limited (429) after ${attempts} attempt(s): ${path}`, {
      status: 429,
      path,
      attempts,
    });
    this.name = "OmniOneRateLimitError";
  }
}

// ---------------------------------------------------------------------------
// Typed interfaces — the contract surface
// (FIELD NAMES ARE LOAD-BEARING: tests/unit/test_sdk_contract.py greps them)
// ---------------------------------------------------------------------------

/**
 * Best-seller summary inside KPIs.
 */
export interface BestSeller {
  /** Display name, verbatim (e.g. "Tote Bag Handmade"). */
  product: string;
  /** Units sold. */
  qty: number;
}

/**
 * KPIs — every dollar auditable to file:line via the bundle citations.
 *
 * Golden demo values (seed 42): gmv 274.00, true_profit 169.09,
 * money_at_risk_usd > 0, orders 8.
 */
export interface KPIs {
  /** Gross merchandise value (e.g. 274.00). */
  gmv: number;
  /** Marketplace fees. */
  fees: number;
  /** Shipping cost. */
  shipping: number;
  /** gmv - fees - shipping. */
  net: number;
  /** Cost of goods sold (from supplier invoices). */
  cogs: number;
  /** GOLDEN: net - cogs (e.g. 169.09). */
  true_profit: number;
  /** true_profit / gmv * 100 (e.g. 61.7). */
  margin_pct: number;
  /** Order count (golden: 8). */
  orders: number;
  /** Average order value. */
  aov: number;
  /** Best seller (product + qty). */
  best_seller: BestSeller;
  /** len(reply_queue) * aov — dollars that churn if you sleep. */
  money_at_risk_usd: number;
  /** Extra KPI keys are allowed (forward-compat). */
  [extra: string]: unknown;
}

/**
 * One briefing alert (severity + message + evidence file:line).
 */
export interface AlertItem {
  severity: string;
  message: string;
  evidence?: string[];
}

/**
 * One stockout-risk row in the briefing.
 */
export interface StockoutRow {
  product: string;
  on_hand: number;
  sold_7d: number;
  days_supply: number;
  citation: string;
}

/**
 * One at-risk message preview (DM / review snippet + citation).
 */
export interface AtRiskPreview {
  text: string;
  citation: string;
  source: string;
}

/**
 * Seller briefing bundle (briefingDemo / briefingFolder).
 */
export interface BriefingBundle {
  kpis: KPIs;
  alerts: AlertItem[];
  actions: string[];
  stockout_risk: StockoutRow[];
  at_risk_preview?: AtRiskPreview[];
  ingest_report?: Record<string, unknown>;
  [extra: string]: unknown;
}

/**
 * One ranked scenario decision.
 */
export interface ScenarioDecision {
  scenario?: string;
  scenario_id?: string;
  severity?: string;
  title?: string;
  evidence?: string[];
  action?: string;
  [extra: string]: unknown;
}

/**
 * Scenarios result (scenariosRun).
 */
export interface ScenariosResult {
  total: number;
  by_scenario?: Record<string, number>;
  decisions: ScenarioDecision[];
  ctx?: Record<string, unknown>;
  [extra: string]: unknown;
}

/**
 * Operations result (briefing KPIs + workshop stats + governance stats).
 */
export interface OperationsResult {
  briefing_kpis: KPIs;
  workshop: Record<string, unknown>;
  governance: Record<string, unknown>;
  [extra: string]: unknown;
}

/**
 * Generic analyze result.
 */
export interface AnalyzeResult {
  records_processed: number;
  metrics: Record<string, unknown>;
  [extra: string]: unknown;
}

/**
 * Health result.
 */
export interface HealthResult {
  status: string;
  mode?: string;
  service?: string;
  [extra: string]: unknown;
}

/**
 * ReorderLine — one row of the reorder sheet.
 *
 * CITATION RULE: `citation` (file:line, e.g. "inventory.csv:2") passes
 * through verbatim. Never strip / rewrite / truncate it.
 */
export interface ReorderLine {
  /** Display name, verbatim (e.g. "Tote Bag Handmade"). */
  product: string;
  /** Units on hand. */
  on_hand: number;
  /** Units sold in the last 7 days. */
  sold_7d: number;
  /** sold_7d / 7. */
  daily_velocity: number;
  /** on_hand / velocity (days of cover left). */
  days_left: number;
  /** ceil(velocity * 14 - on_hand), floored at 0. */
  reorder_qty: number;
  /** Cover window (14). */
  cover_days: number;
  /** Supplier name from inventory.csv (verbatim). */
  supplier: string;
  /** "ORDER TODAY" | "this week" | "watch". */
  urgency: string;
  /** file:line (e.g. "inventory.csv:2") — NEVER stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * ReplyItem — one copy-paste customer reply draft.
 *
 * CITATION RULE: `citation` + `draft` pass through verbatim so the owner
 * can audit which file:line each draft answers.
 */
export interface ReplyItem {
  /** "dm" | "review" | "scenario". */
  channel: string;
  /** Customer first name / handle. */
  customer: string;
  /** 120-char customer message snippet. */
  summary: string;
  /** Copy-paste draft (>40 chars, contains "2 hour" for DM urgents). */
  draft: string;
  /** file:line answered by this draft (e.g. "instagram_dm.txt:1"). */
  citation: string;
  /** "P0-reply-in-2h" | "P1-today". */
  priority: string;
  [extra: string]: unknown;
}

/**
 * Money leak with dollar amount + evidence.
 */
export interface MoneyLeak {
  leak: string;
  amount_usd: number | null;
  note: string;
  evidence: string;
  [extra: string]: unknown;
}

/**
 * Listing fix suggestion.
 */
export interface ListingFix {
  fix: string;
  title: string;
  evidence: string;
  [extra: string]: unknown;
}

/**
 * CloseBundle — the daily-close ritual bundle (close / closeCSV source).
 *
 * FIELD NAMES ARE THE CROSS-SDK CONTRACT. Required keys:
 * headline, kpis { gmv, true_profit, money_at_risk_usd },
 * reorder_sheet[0] { product, reorder_qty, citation },
 * reply_queue[0] { draft, citation }, po_draft.
 */
export interface CloseBundle {
  /** Wall-clock day "YYYY-MM-DD". */
  date: string;
  /** Shop label (verbatim). */
  shop: string;
  /** One-line owner summary, e.g. "Profit $169.09 (61.7%) · ...". */
  headline: string;
  /** Audited KPIs (see KPIs). */
  kpis: KPIs;
  /** 3 owner actions for today. */
  do_today: string[];
  /** Reorder sheet rows (see ReorderLine). */
  reorder_sheet: ReorderLine[];
  /** Dead-stock notes (title + evidence). */
  dead_stock_note: Array<{ title: string; evidence: string }>;
  /** Reply queue drafts (see ReplyItem). */
  reply_queue: ReplyItem[];
  /** Money leaks with dollar amounts. */
  money_leaks: MoneyLeak[];
  /** Listing fixes for tomorrow's sales. */
  listing_fixes: ListingFix[];
  /** Supplier PO email draft ("Subject: Reorder ..."). */
  po_draft: string;
  /** Audit pointer ("every number cites [file:line] ..."). */
  citations: string;
  /** $0 local-first flags. */
  free: boolean;
  offline: boolean;
  [extra: string]: unknown;
}

/**
 * CSV bundle for a close (closeCSV return).
 */
export interface CloseCSVBundle {
  /** close.csv content (KPIs + do_today + reorder + leaks). */
  closeCsv: string;
  /** reorder.csv content. */
  reorderCsv: string;
  /** replies.txt content (reply drafts + PO draft). */
  repliesTxt: string;
  /** po.txt content (PO email draft). */
  poTxt: string;
}

// ---------------------------------------------------------------------------
// v2.0–v4.1 Sidecar Response Interfaces
// (All citation / evidence fields pass through verbatim — never stripped.)
// ---------------------------------------------------------------------------

/** Single cryptographic check result inside a VCP verification receipt. */
export interface VerifyCheckItem {
  name: string;
  ok: boolean;
  detail?: string;
  [extra: string]: unknown;
}

/**
 * VCP v1 verification result (POST /api/v1/seller/verify).
 */
export interface VerifyCloseResult {
  verified: boolean;
  vcp_version: string;
  checks: VerifyCheckItem[];
  tampered: string[];
  close_digest: string;
  evidence_root: string;
  inputs_root?: string;
  chain_hash?: string;
  summary: string;
  [extra: string]: unknown;
}

/** Baseline or projected P&L snapshot inside a counterfactual simulation. */
export interface SimulateProfitSnapshot {
  gmv: number;
  fees: number;
  shipping: number;
  cogs: number;
  true_profit: number;
  margin_pct: number;
  money_at_risk_usd?: number;
  volume_factor?: number;
  [extra: string]: unknown;
}

/** Delta breakdown inside a counterfactual simulation. */
export interface SimulateProfitDeltas {
  profit_delta_usd: number;
  annualized_profit_delta_usd?: number;
  margin_delta_pts?: number;
  fee_savings_usd?: number;
  cogs_savings_usd?: number;
  shipping_savings_usd?: number;
  rescued_risk_usd?: number;
  [extra: string]: unknown;
}

/**
 * Counterfactual What-If profit simulator result (POST /api/v1/seller/simulate).
 */
export interface SimulateProfitResult {
  inputs: Record<string, unknown>;
  baseline: SimulateProfitSnapshot;
  projected: SimulateProfitSnapshot;
  deltas: SimulateProfitDeltas;
  reorder_plan?: Record<string, unknown>;
  deterministic?: boolean;
  free?: boolean;
  [extra: string]: unknown;
}

/** Hash-chain integrity summary inside longitudinal close history. */
export interface CloseHistoryChain {
  verified: boolean;
  length: number;
  head?: string | null;
  broken_seqs?: number[];
  [extra: string]: unknown;
}

/** Zero-risk streak counters inside longitudinal close history. */
export interface CloseHistoryStreak {
  zero_risk_current: number;
  zero_risk_best: number;
  [extra: string]: unknown;
}

/** Margin trend summary inside longitudinal close history. */
export interface CloseHistoryMarginTrend {
  direction: string;
  change_pts?: number;
  latest_margin_pct?: number | null;
  [extra: string]: unknown;
}

/**
 * Longitudinal close memory result (GET /api/v1/seller/history).
 */
export interface CloseHistoryResult {
  shop: string;
  total_closes: number;
  chain: CloseHistoryChain;
  streak: CloseHistoryStreak;
  margin_trend: CloseHistoryMarginTrend;
  series: Array<Record<string, unknown>>;
  cost_catalog?: Record<string, unknown>;
  velocity_stats?: Record<string, unknown>;
  backend?: string;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/**
 * Tax & Cash Reserve Vault result (POST /api/v1/seller/tax-reserve).
 */
export interface TaxCashReserveResult {
  shop: string;
  date: string;
  inputs?: Record<string, unknown>;
  gmv_usd: number;
  true_profit_usd: number;
  sales_tax_escrow_usd: number;
  income_tax_reserve_usd: number;
  total_tax_reserve_usd: number;
  quarterly_tax_projection_usd?: number;
  next_irs_due_date?: string;
  days_until_quarterly_due?: number;
  urgent_reorder_reserve_usd?: number;
  dispute_buffer_usd?: number;
  money_at_risk_usd?: number;
  unmatched_exposure_usd?: number;
  upcoming_bills_usd?: number;
  safe_to_spend_from_period_usd: number;
  safe_after_risk_usd?: number;
  owner_draw_from_cash_usd?: number | null;
  cash_shortfall_usd?: number;
  status: string;
  daily_transfer_note?: string;
  /** Verbatim [file:line] / [close:...] citations — never stripped. */
  citations?: string[];
  disclaimer?: string;
  deterministic?: boolean;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/** Claim leaf disclosed by a VCP selective-disclosure proof. */
export interface DisclosureClaim {
  claim_id: string;
  kind?: string;
  metric?: string;
  value?: unknown;
  /** Verbatim citation string — never stripped. */
  citation?: string;
  source_file?: string;
  line?: number | null;
  [extra: string]: unknown;
}

/** One RFC-6962 Merkle sibling step in an inclusion proof. */
export interface MerklePathStep {
  side: string;
  hash: string;
  [extra: string]: unknown;
}

/**
 * VCP selective-disclosure proof package (POST /api/v1/seller/prove).
 * Also covers `list_claims: true` responses via optional `claim_count` / `claims`.
 */
export interface SelectiveDisclosureResult {
  vcp_version?: string;
  claim?: DisclosureClaim;
  leaf_index?: number;
  leaf_hash?: string;
  merkle_path?: MerklePathStep[];
  evidence_root: string;
  close_digest?: string;
  shop: string;
  date: string;
  recipient?: string;
  issued_at?: string;
  verified?: boolean;
  total_claims_in_close?: number;
  redacted_fields?: string[];
  claim_count?: number;
  claims?: Array<Record<string, unknown>>;
  [extra: string]: unknown;
}

/** Single balanced double-entry journal line. */
export interface LedgerEntry {
  account_code: string;
  account_name: string;
  account_type: string;
  debit_usd: number;
  credit_usd: number;
  debit_cents?: number;
  credit_cents?: number;
  memo?: string;
  /** Verbatim citation string — never stripped. */
  citation?: string;
  entry_group?: string;
  [extra: string]: unknown;
}

/** VCP cryptographic anchor shared by ledger, FX, sentinel, and notify outputs. */
export interface VcpAnchor {
  evidence_root?: string;
  close_digest?: string;
  chain_hash?: string;
  [extra: string]: unknown;
}

/**
 * Balanced double-entry general ledger journal (POST /api/v1/seller/ledger).
 */
export interface AccountingLedgerResult {
  journal_id: string;
  shop: string;
  date: string;
  currency: string;
  balanced: boolean;
  total_debits_usd: number;
  total_credits_usd: number;
  total_debits_cents?: number;
  total_credits_cents?: number;
  entry_count: number;
  tax_entries_included?: boolean;
  entries: LedgerEntry[];
  vcp_anchor?: VcpAnchor;
  deterministic?: boolean;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/** Exact variance bridge between two Daily Closes. */
export interface ProfitBridge {
  gmv_a_usd: number;
  gmv_b_usd: number;
  gmv_delta_usd: number;
  fees_a_usd: number;
  fees_b_usd: number;
  fees_impact_usd: number;
  shipping_a_usd: number;
  shipping_b_usd: number;
  shipping_impact_usd: number;
  cogs_a_usd: number;
  cogs_b_usd: number;
  cogs_impact_usd: number;
  true_profit_a_usd: number;
  true_profit_b_usd: number;
  true_profit_delta_usd: number;
  [extra: string]: unknown;
}

/** SKU profit/GMV mover row inside a close diff. */
export interface SkuMoverItem {
  product: string;
  sku_norm?: string;
  gmv_a_usd?: number;
  gmv_b_usd?: number;
  gmv_delta_usd?: number;
  profit_a_usd?: number;
  profit_b_usd?: number;
  profit_delta_usd?: number;
  margin_a_pct?: number;
  margin_b_pct?: number;
  margin_delta_pct?: number;
  units_a?: number;
  units_b?: number;
  units_delta?: number;
  status?: string;
  [extra: string]: unknown;
}

/** Operational deltas (reorders, reply queue, leaks) inside a close diff. */
export interface CloseDiffOperations {
  newly_urgent_reorders?: Array<Record<string, unknown>>;
  resolved_reorders?: Array<Record<string, unknown>>;
  urgent_reorders_a?: number;
  urgent_reorders_b?: number;
  reply_queue_a?: number;
  reply_queue_b?: number;
  reply_queue_delta?: number;
  leaks_a?: number;
  leaks_b?: number;
  leaks_delta?: number;
  [extra: string]: unknown;
}

/** VCP hash-chain audit between two closes. */
export interface CloseDiffVcpChain {
  chain_status: string;
  chain_intact: boolean;
  root_a?: string;
  root_b?: string;
  digest_a?: string;
  digest_b?: string;
  chain_hash_a?: string;
  chain_prev_b?: string;
  chain_hash_b?: string;
  detail?: string;
  [extra: string]: unknown;
}

/**
 * Cryptographic Close Diff result (POST /api/v1/seller/diff).
 */
export interface CloseDiffResult {
  label_a: string;
  label_b: string;
  shop_a?: string;
  shop_b?: string;
  date_a?: string;
  date_b?: string;
  headline: string;
  profit_bridge: ProfitBridge;
  sku_movers?: {
    top_gainers?: SkuMoverItem[];
    top_decliners?: SkuMoverItem[];
    all?: SkuMoverItem[];
    added_skus?: string[];
    removed_skus?: string[];
    [extra: string]: unknown;
  };
  operations?: CloseDiffOperations;
  vcp_chain?: CloseDiffVcpChain;
  deterministic?: boolean;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/** Manifest file entry inside a CPA Audit Packet. */
export interface AuditPacketFileEntry {
  path: string;
  bytes: number;
  sha256: string;
  [extra: string]: unknown;
}

/** Embedded VCP proof metadata inside a CPA Audit Packet. */
export interface AuditPacketVcp {
  vcp_version?: string;
  close_digest?: string;
  evidence_root?: string;
  inputs_root?: string;
  chain_prev?: string;
  chain_hash?: string;
  [extra: string]: unknown;
}

/** Ledger balance summary inside a CPA Audit Packet. */
export interface AuditPacketLedgerSummary {
  balanced: boolean;
  total_debits_cents?: number;
  total_credits_cents?: number;
  total_debits_usd?: number;
  total_credits_usd?: number;
  entry_count?: number;
  [extra: string]: unknown;
}

/**
 * Self-Verifying CPA Audit Packet JSON metadata (POST /api/v1/seller/audit-packet, format="json").
 */
export interface AuditPacketResult {
  packet_version: string;
  shop: string;
  date: string;
  packet_merkle_root: string;
  vcp: AuditPacketVcp;
  disclosure_claim_id?: string;
  ledger_summary: AuditPacketLedgerSummary;
  file_count: number;
  total_bytes: number;
  files: AuditPacketFileEntry[];
  manifest?: Record<string, unknown>;
  manifest_sha256?: string;
  out_dir?: string | null;
  zip_path?: string | null;
  zip_sha256?: string | null;
  zip_size_bytes?: number | null;
  zip_b64?: string | null;
  deterministic?: boolean;
  offline?: boolean;
  free?: boolean;
  [extra: string]: unknown;
}

/**
 * Binary CPA Audit Packet .zip response (POST /api/v1/seller/audit-packet, format="zip").
 */
export interface AuditPacketZipResult {
  /** Deterministic .zip archive bytes (starts with PK\x03\x04). */
  bytes: Uint8Array;
  /** Packet Merkle root from `X-Packet-Merkle-Root` response header. */
  merkleRoot: string | null;
  /** Archive SHA-256 hex digest from `X-Packet-Zip-Sha256` or `X-Zip-Sha256` header. */
  zipSha256: string | null;
}

/** Normalized KPIs in target base currency (exact minor-unit math). */
export interface FxNormalizedKpis {
  currency: string;
  decimals: number;
  symbol?: string;
  gmv: number;
  fees: number;
  shipping: number;
  net: number;
  cogs: number;
  true_profit: number;
  margin_pct: number;
  margin_bps?: number;
  orders?: number;
  aov?: number;
  money_at_risk?: number;
  minor_units?: Record<string, number>;
  [extra: string]: unknown;
}

/** Single FX-normalized SKU P&L row (citations preserved verbatim). */
export interface FxSkuPnlRow {
  product: string;
  sku_norm?: string;
  units_sold?: number;
  currency: string;
  gmv: number;
  fees: number;
  shipping: number;
  cogs: number;
  true_profit: number;
  margin_pct: number;
  margin_bps?: number;
  quadrant?: string;
  /** Verbatim [file:line] source citation — never stripped. */
  source_citation?: string;
  /** Verbatim FX rate citations — never stripped. */
  citations?: string[];
  identity_verified?: boolean;
  [extra: string]: unknown;
}

/** Single shock scenario in the FX sensitivity matrix. */
export interface FxSensitivityRow {
  shock_pct: number;
  label: string;
  gmv?: number;
  fees?: number;
  shipping?: number;
  cogs?: number;
  true_profit: number;
  profit_delta?: number;
  margin_pct?: number;
  margin_bps?: number;
  margin_delta_bps?: number;
  [extra: string]: unknown;
}

/** Per-currency FX exposure breakdown. */
export interface FxCurrencyExposure {
  currency: string;
  is_base_currency: boolean;
  components?: string[];
  rate_to_base?: number;
  rate_to_base_str?: string;
  /** Verbatim FX rate citation — never stripped. */
  citation?: string;
  revenue_original?: number;
  cost_original?: number;
  net_original?: number;
  revenue_base?: number;
  cost_base?: number;
  net_base?: number;
  [extra: string]: unknown;
}

/** Cross-border FX exposure summary. */
export interface FxExposureSummary {
  has_fx_exposure: boolean;
  non_base_currencies: string[];
  foreign_revenue_share_pct?: number;
  foreign_cost_share_pct?: number;
  by_currency?: FxCurrencyExposure[];
  [extra: string]: unknown;
}

/**
 * Multi-Currency FX Normalization result (POST /api/v1/seller/fx).
 */
export interface FxNormalizeResult {
  schema_version?: string;
  shop: string;
  date: string;
  headline: string;
  base_currency: string;
  base_symbol?: string;
  base_decimals?: number;
  source_currency: string;
  component_currencies?: Record<string, string>;
  mode?: string;
  rates_source?: string;
  snapshot_date?: string;
  rates_used?: Record<string, unknown>;
  normalized_kpis: FxNormalizedKpis;
  components?: Record<string, unknown>;
  sku_pnl?: FxSkuPnlRow[];
  exposure?: FxExposureSummary;
  sensitivity_matrix?: FxSensitivityRow[];
  /** Verbatim FX citations — never stripped. */
  citations?: string[];
  identity_verified: boolean;
  identity_residual_minor?: number;
  vcp_anchor?: VcpAnchor;
  deterministic?: boolean;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/** Single margin/drift/risk anomaly alert emitted by Margin Sentinel (MAD/IQR). */
export interface MarginSentinelAlert {
  code: string;
  severity: string;
  metric?: string;
  baseline?: number;
  latest?: number;
  delta?: number;
  modified_z?: number;
  estimated_30d_impact_usd?: number;
  title?: string;
  message?: string;
  action?: string;
  /** Verbatim [file:line] / [sentinel:...] citation — never stripped. */
  citation?: string;
  /** Verbatim [file:line] evidence list — never stripped. */
  evidence?: string[];
  [extra: string]: unknown;
}

/**
 * Margin Sentinel anomaly & VCP chain guardrail result (POST /api/v1/seller/sentinel).
 */
export interface MarginSentinelResult {
  schema_version?: string;
  shop?: string;
  observations?: number;
  sufficient_history?: boolean;
  status: string;
  severity_score?: number;
  total_estimated_30d_impact_usd?: number;
  vcp_chain?: {
    checked?: boolean;
    links_checked?: number;
    chain_intact?: boolean;
    broken_indices?: number[];
    [extra: string]: unknown;
  };
  metrics?: Record<string, unknown>;
  alerts: MarginSentinelAlert[];
  summary?: string | Record<string, unknown>;
  /** Verbatim [file:line] citations — never stripped. */
  citations?: string[];
  deterministic?: boolean;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/**
 * Notification payload builder result (POST /api/v1/seller/notify).
 * Formats deterministic, zero-dependency payloads for Slack (`blocks`/`text`),
 * Discord (`embeds`/`content`), Microsoft Teams (`attachments`/`type`), and
 * Email (`subject`/`preheader`/`text_body`/`html_body`).
 */
export interface NotifyPayloadResult {
  channel: "slack" | "discord" | "teams" | "email" | string;
  schema_version?: string;
  /** Slack fallback text. */
  text?: string;
  /** Slack Block Kit blocks. */
  blocks?: Array<Record<string, unknown>>;
  /** Discord message content. */
  content?: string;
  /** Discord rich embeds. */
  embeds?: Array<Record<string, unknown>>;
  /** Microsoft Teams Adaptive Card wrapper type. */
  type?: string;
  /** Microsoft Teams Adaptive Card attachments. */
  attachments?: Array<Record<string, unknown>>;
  /** Email subject line. */
  subject?: string;
  /** Email preview preheader. */
  preheader?: string;
  /** Email plain-text body. */
  text_body?: string;
  /** Email HTML body. */
  html_body?: string;
  /** Verbatim [file:line] citations — never stripped. */
  citations?: string[];
  [extra: string]: unknown;
}

/** Single marketplace fee overcharge finding (citation preserved verbatim). */
export interface FeeOverchargeItem {
  order_id: string;
  channel: string;
  date?: string;
  product?: string;
  gmv_usd: number;
  expected_fee_usd: number;
  actual_fee_usd: number;
  overcharge_usd: number;
  expected_fee_cents?: number;
  actual_fee_cents?: number;
  overcharge_cents?: number;
  scheduled_bps?: number;
  actual_bps?: number;
  excess_bps?: number;
  root_cause?: string;
  root_cause_label?: string;
  /** Verbatim [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/** Minor fee variance item flagged for watch (citation preserved verbatim). */
export interface FeeWatchItem {
  order_id: string;
  channel: string;
  date?: string;
  product?: string;
  gmv_usd: number;
  expected_fee_usd: number;
  actual_fee_usd: number;
  delta_usd: number;
  delta_cents?: number;
  scheduled_bps?: number;
  actual_bps?: number;
  excess_bps?: number;
  /** Verbatim [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/** Per-channel fee reconciliation summary inside a fee audit. */
export interface FeeAuditChannelSummary {
  channel: string;
  label?: string;
  orders_audited: number;
  gmv_usd: number;
  expected_fees_usd: number;
  actual_fees_usd: number;
  overcharge_usd: number;
  overcharge_cents?: number;
  overcharged_orders?: number;
  effective_fee_pct?: number;
  scheduled_fee_pct?: number;
  schedule_rate_pct?: string;
  schedule_fixed_usd?: string;
  [extra: string]: unknown;
}

/** Root-cause aggregate entry inside a fee audit. */
export interface FeeRootCauseSummary {
  label: string;
  count: number;
  overcharge_usd: number;
  channels: string[];
  [extra: string]: unknown;
}

/**
 * Marketplace Fee Auditor & Dispute Ticket result (POST /api/v1/seller/fee-audit).
 * Audits marketplace/processor fees with exact Decimal integer-cent math,
 * classifies hidden surcharges, projects 30-day & annual cash recovery, and
 * generates per-channel copy-paste dispute tickets anchored to verbatim
 * `[file:line]` citations.
 */
export interface FeeAuditResult {
  schema_version?: string;
  shop: string;
  audit_mode?: string;
  status: "OVERCHARGED" | "WATCH" | "CLEAN" | string;
  period_days?: number;
  tolerance_usd?: number;
  tolerance_bps?: number;
  orders_audited: number;
  overcharged_orders?: number;
  skipped_orders?: number;
  skipped_reasons?: Record<string, number>;
  unknown_channels?: string[];
  total_gmv_usd: number;
  total_expected_fees_usd: number;
  total_actual_fees_usd: number;
  total_overcharge_usd: number;
  total_overcharge_cents?: number;
  estimated_30d_recoverable_usd?: number;
  estimated_annual_recoverable_usd?: number;
  by_channel?: Record<string, FeeAuditChannelSummary>;
  /** Verbatim-cited fee overcharge findings — citations never stripped. */
  overcharges: FeeOverchargeItem[];
  /** Minor fee variance items below overcharge threshold — citations verbatim. */
  watch_items?: FeeWatchItem[];
  root_cause_summary?: Record<string, FeeRootCauseSummary>;
  /** Per-channel copy-paste dispute tickets containing verbatim [file:line] citations. */
  dispute_tickets: Record<string, string>;
  /** Deduplicated verbatim [file:line] citations — never stripped. */
  citations?: string[];
  schedules_used?: Record<string, Record<string, string>>;
  summary?: string;
  deterministic?: boolean;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/** Single normalized shop record inside a consolidated multi-shop portfolio report. */
export interface PortfolioShopEntry {
  shop: string;
  local_currency: string;
  date?: string;
  orders?: number;
  fx_rate_to_base?: number;
  fx_rate_to_base_str?: string;
  /** Verbatim FX rate citation — never stripped. */
  fx_citation?: string;
  gmv_base: number;
  fees_base?: number;
  shipping_base?: number;
  net_base?: number;
  cogs_base?: number;
  true_profit_base: number;
  margin_pct: number;
  margin_bps?: number;
  money_at_risk_base?: number;
  sales_tax_escrow_base?: number;
  income_tax_reserve_base?: number;
  tax_reserve_base?: number;
  urgent_reorder_reserve_base?: number;
  safe_to_spend_base?: number;
  tax_reserve_auto_computed?: boolean;
  minor_units?: Record<string, number>;
  formatted?: Record<string, string>;
  vcp?: {
    close_digest?: string;
    evidence_root?: string;
    inputs_root?: string;
    chain_hash?: string;
    [extra: string]: unknown;
  };
  identity_verified?: boolean;
  [extra: string]: unknown;
}

/** Capital-allocation ranked shop entry inside a consolidated portfolio report. */
export interface PortfolioShopRanking {
  rank: number;
  shop: string;
  local_currency: string;
  gmv_base: number;
  gmv_base_minor?: number;
  gmv_base_formatted?: string;
  true_profit_base: number;
  true_profit_base_minor?: number;
  true_profit_base_formatted?: string;
  margin_pct: number;
  margin_bps?: number;
  margin_spread_bps?: number;
  profit_share_pct?: number;
  gmv_share_pct?: number;
  money_at_risk_base?: number;
  tax_reserve_base?: number;
  safe_to_spend_base?: number;
  orders?: number;
  capital_allocation_tag?: string;
  capital_allocation_reason?: string;
  /** Verbatim FX rate citation — never stripped. */
  fx_citation?: string;
  [extra: string]: unknown;
}

/** Single RFC-6962 Merkle leaf & inclusion proof for a child shop in the portfolio. */
export interface PortfolioMerkleLeaf {
  leaf_index: number;
  shop: string;
  currency: string;
  close_digest: string;
  evidence_root: string;
  inputs_root?: string;
  chain_hash?: string;
  true_profit_base_minor: number;
  leaf_hash: string;
  merkle_proof: MerklePathStep[];
  [extra: string]: unknown;
}

/** Consolidated P&L totals across all shops in the portfolio (exact minor-unit math). */
export interface PortfolioConsolidatedKpis {
  currency: string;
  decimals?: number;
  symbol?: string;
  gmv: number;
  fees: number;
  shipping: number;
  net: number;
  cogs: number;
  true_profit: number;
  margin_pct: number;
  margin_bps?: number;
  orders?: number;
  aov?: number;
  money_at_risk?: number;
  sales_tax_escrow_total?: number;
  income_tax_reserve_total?: number;
  tax_reserve_total?: number;
  urgent_reorder_reserve_total?: number;
  safe_to_spend_total?: number;
  eliminations_total?: number;
  minor_units?: Record<string, number>;
  formatted?: Record<string, string>;
  [extra: string]: unknown;
}

/** Intercompany elimination summary (symmetric GMV & COGS deduction, 0 profit impact). */
export interface PortfolioEliminationsSummary {
  count: number;
  total_amount_base: number;
  total_amount_base_minor?: number;
  total_amount_base_formatted?: string;
  net_profit_impact_minor?: number;
  items: Array<Record<string, unknown>>;
  [extra: string]: unknown;
}

/**
 * Multi-Shop Portfolio Consolidation result (POST /api/v1/seller/portfolio).
 * Consolidates multiple multi-currency shop closes into a unified reporting base
 * currency with exact minor-unit accounting identity verification (`identity_verified`),
 * symmetric intercompany eliminations, and an RFC-6962 `portfolio_merkle_root`
 * anchoring every constituent shop close.
 */
export interface PortfolioConsolidationResult {
  schema_version?: string;
  portfolio_name: string;
  date: string;
  headline: string;
  base_currency: string;
  base_symbol?: string;
  base_decimals?: number;
  shop_count: number;
  currencies_present?: string[];
  rates_used?: Record<string, Record<string, unknown>>;
  gross_kpis?: PortfolioConsolidatedKpis;
  consolidated_kpis: PortfolioConsolidatedKpis;
  intercompany_eliminations?: PortfolioEliminationsSummary;
  shops: PortfolioShopEntry[];
  shop_rankings?: PortfolioShopRanking[];
  currency_exposure?: Record<string, unknown>;
  /** RFC-6962 Merkle root anchoring all constituent shop closes/proofs. */
  portfolio_merkle_root: string;
  /** Per-shop RFC-6962 leaf hashes and O(log N) Merkle inclusion proofs. */
  portfolio_leaves?: PortfolioMerkleLeaf[];
  /** Optional consolidated balanced double-entry ledger (with QBO/Xero/Beancount). */
  consolidated_ledger?: (AccountingLedgerResult & {
    portfolio_merkle_root?: string;
    qbo_csv?: string;
    xero_csv?: string;
    beancount?: string;
  }) | null;
  /** Verbatim [file:line] / [fx:...] citations — never stripped. */
  citations?: string[];
  /** True iff consolidated totals equal exact sum of normalized shop components (0 drift). */
  identity_verified: boolean;
  identity_residual_minor?: number;
  deterministic?: boolean;
  llm_arithmetic?: boolean;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/** Single recurring or scheduled fixed bill input for Cash Runway simulation. */
export interface CashRunwayBillItem {
  name?: string;
  day?: number;
  due_day?: number;
  amount_usd?: number;
  amount?: number;
  [extra: string]: unknown;
}

/** Single day row in the exact integer-cent daily cash runway ledger (citation verbatim). */
export interface CashRunwayDailyEntry {
  day: number;
  date: string;
  /** Verbatim [runway:day_N] citation — never stripped. */
  citation: string;
  opening_usd: number;
  opening_cents?: number;
  inflows_usd: number;
  inflows_cents?: number;
  po_outflows_usd: number;
  po_outflows_cents?: number;
  bills_outflows_usd: number;
  bills_outflows_cents?: number;
  tax_outflows_usd: number;
  tax_outflows_cents?: number;
  total_outflows_usd: number;
  total_outflows_cents?: number;
  net_flow_usd: number;
  net_flow_cents?: number;
  closing_usd: number;
  closing_cents?: number;
  payout_settled?: boolean;
  events?: string[];
  [extra: string]: unknown;
}

/** Ranked working-capital runway alert (citation preserved verbatim). */
export interface CashRunwayAlert {
  code: string;
  severity: "CRITICAL" | "HIGH" | "MEDIUM" | "WATCH" | string;
  day: number;
  date: string;
  /** Verbatim [runway:day_N] citation — never stripped. */
  citation: string;
  amount_usd: number;
  title: string;
  detail?: string;
  action: string;
  [extra: string]: unknown;
}

/** Supplier payment-terms counterfactual scenario inside a Cash Runway report. */
export interface CashRunwayWhatIfTerm {
  supplier_terms: "NET0" | "SPLIT_50_50" | "NET15" | "NET30" | string;
  trough_balance_usd: number;
  trough_balance_cents?: number;
  trough_day: number;
  trough_date: string;
  ending_balance_usd: number;
  trough_lift_vs_net0_usd: number;
  trough_lift_vs_net0_cents?: number;
  cash_positive_all_days: boolean;
  first_negative_day: number | null;
  status: "SQUEEZE_RISK" | "TIGHT" | "COMFORTABLE" | string;
  [extra: string]: unknown;
}

/** Aggregate horizon cash-flow totals (exact integer-cent accounting). */
export interface CashRunwayTotals {
  total_inflows_usd: number;
  total_po_outflows_usd: number;
  total_bills_outflows_usd: number;
  total_tax_outflows_usd: number;
  total_outflows_usd: number;
  net_cash_change_usd: number;
  total_inflows_cents?: number;
  total_po_outflows_cents?: number;
  total_bills_outflows_cents?: number;
  total_tax_outflows_cents?: number;
  total_outflows_cents?: number;
  net_cash_change_cents?: number;
  [extra: string]: unknown;
}

/** Extracted driver assumptions used in the cash runway forecast. */
export interface CashRunwayAssumptions {
  daily_net_inflow_usd: number;
  po_commitment_usd: number;
  daily_tax_reserve_usd: number;
  quarterly_tax_day: number | null;
  fixed_bills_scheduled_count: number;
  [extra: string]: unknown;
}

/**
 * Working-Capital Cash-Flow Runway & Supplier Payment-Terms Planner result
 * (POST /api/v1/seller/runway).
 * Projects day-by-day cash balances with exact integer-cent conservation
 * (`conservation_verified`), computes `trough_balance_usd` and
 * `max_safe_owner_draw_today_usd`, evaluates `NET0`/`SPLIT_50_50`/`NET15`/`NET30`
 * what-if terms, and preserves verbatim `[runway:day_N]` citations.
 */
export interface CashRunwayResult {
  schema_version?: string;
  shop: string;
  as_of_date: string;
  horizon_days: number;
  payout_lag_days: number;
  supplier_terms: "NET0" | "SPLIT_50_50" | "NET15" | "NET30" | string;
  opening_cash_usd: number;
  opening_cash_cents?: number;
  ending_balance_usd: number;
  ending_balance_cents?: number;
  trough_balance_usd: number;
  trough_balance_cents?: number;
  trough_day: number;
  trough_date: string;
  cash_positive_all_days: boolean;
  first_negative_day: number | null;
  safety_buffer_usd: number;
  safety_buffer_cents?: number;
  max_safe_owner_draw_today_usd: number;
  max_safe_owner_draw_today_cents?: number;
  days_of_runway: number | null;
  status: "SQUEEZE_RISK" | "TIGHT" | "COMFORTABLE" | string;
  summary?: string;
  totals: CashRunwayTotals;
  what_if_terms?: Record<string, CashRunwayWhatIfTerm>;
  /** Verbatim-cited runway alerts (`[runway:day_N]`) — citations never stripped. */
  alerts: CashRunwayAlert[];
  /** Day-by-day exact-cent cash ledger (`[runway:day_N]`) — citations never stripped. */
  daily_ledger: CashRunwayDailyEntry[];
  assumptions?: CashRunwayAssumptions;
  /** True iff every day & horizon total passes exact integer-cent conservation. */
  conservation_verified: boolean;
  deterministic?: boolean;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/** Monthly acquisition cohort retention & LTV row. */
export interface CohortRetentionRow {
  cohort_month: string;
  cohort_size: number;
  total_orders: number;
  repeat_customers: number;
  total_gmv_usd: number;
  total_gmv_cents?: number;
  avg_ltv_usd: number;
  avg_ltv_gross_profit_usd?: number;
  repeat_rate_pct: number;
  retention_by_month_offset: Record<string, number>;
  [extra: string]: unknown;
}

/** Single RFM customer segment breakdown. */
export interface CohortRfmSegment {
  segment:
    | "CHAMPIONS"
    | "LOYAL"
    | "AT_RISK_WHALE"
    | "NEW_PROMISING"
    | "ONE_TIME_BUYER"
    | "HIBERNATING"
    | string;
  label?: string;
  customer_count: number;
  customer_share_pct: number;
  total_orders: number;
  gmv_usd: number;
  gmv_cents?: number;
  gmv_share_pct: number;
  avg_orders?: number;
  avg_spend_usd?: number;
  avg_recency_days?: number;
  [extra: string]: unknown;
}

/** Pseudonymized win-back priority target (citation preserved verbatim, zero PII). */
export interface CohortWinbackTarget {
  /** Irreversible SHA-256 pseudonym (`cust_<12hex>`) — never raw PII. */
  customer_hash: string;
  segment: "AT_RISK_WHALE" | "HIBERNATING" | string;
  order_count: number;
  historical_gmv_usd: number;
  days_since_last_order: number;
  favorite_product?: string;
  estimated_winback_usd: number;
  /** Verbatim [file:line] order evidence citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Privacy-Safe Customer Cohort Retention & RFM/LTV Engine result
 * (POST /api/v1/seller/cohorts).
 * Pseudonymizes every buyer (`pii_redacted: true`), computes monthly retention
 * matrices, 6-segment RFM distributions, exact LTV:CAC unit economics
 * (`ltv_to_cac_ratio`), and prioritized `winback_targets` anchored to
 * verbatim `[file:line]` citations.
 */
export interface CohortLtvResult {
  schema_version?: string;
  shop: string;
  reference_date: string;
  /** Privacy-by-design guarantee: all raw customer PII pseudonymized to `cust_<hash>`. */
  pii_redacted: boolean;
  deterministic?: boolean;
  free?: boolean;
  offline?: boolean;
  total_orders: number;
  skipped_events?: number;
  total_customers: number;
  repeat_customers: number;
  repeat_orders?: number;
  repeat_purchase_rate_pct: number;
  orders_per_customer?: number;
  total_gmv_usd: number;
  first_order_gmv_usd?: number;
  repeat_gmv_usd?: number;
  revenue_from_repeat_pct?: number;
  avg_order_value_usd?: number;
  total_fees_usd?: number;
  total_shipping_usd?: number;
  total_cogs_usd?: number;
  total_gross_profit_usd?: number;
  gross_margin_pct?: number;
  cogs_fallback_pct?: number;
  median_customer_spend_usd?: number;
  avg_ltv_revenue_usd: number;
  avg_ltv_gross_profit_usd: number;
  cac_usd: number;
  ltv_to_cac_ratio: number;
  revenue_ltv_to_cac_ratio?: number;
  payback_orders?: number;
  cohorts: CohortRetentionRow[];
  segments: Record<string, CohortRfmSegment>;
  segments_ranked?: CohortRfmSegment[];
  /** Pseudonymized win-back queue with verbatim [file:line] citations — never stripped. */
  winback_targets: CohortWinbackTarget[];
  total_winback_opportunity_usd: number;
  summary?: string;
  [extra: string]: unknown;
}

/** Itemized Schedule C Line 27b business deduction input/output (citation verbatim). */
export interface TaxSeasonDeductionItem {
  index?: number;
  name?: string;
  label?: string;
  description?: string;
  category?: string;
  schedule_c_line?: string;
  amount_cents?: number;
  amount_usd?: number;
  amount?: number;
  /** Verbatim [file:line] or [tax:schedule_c:line_27b:N] citation — never stripped. */
  citation?: string;
  [extra: string]: unknown;
}

/** Aggregated exact-cent totals across input Daily Closes. */
export interface TaxSeasonRecordedTotals {
  recorded_gmv_cents?: number;
  recorded_gmv_usd: number;
  fees_cents?: number;
  fees_usd: number;
  shipping_cents?: number;
  shipping_usd: number;
  cogs_cents?: number;
  cogs_usd: number;
  operating_net_before_other_cents?: number;
  operating_net_before_other_usd?: number;
  [extra: string]: unknown;
}

/** Form 1099-K Box 1a vs. recorded GMV reconciliation bridge (exact integer cents). */
export interface TaxSeason1099kBridge {
  form_1099k_supplied?: boolean;
  recorded_gmv_cents?: number;
  recorded_gmv_usd: number;
  sales_tax_passthrough_cents?: number;
  sales_tax_passthrough_usd: number;
  returns_allowances_cents?: number;
  returns_allowances_usd: number;
  expected_1099k_gross_cents?: number;
  expected_1099k_gross_usd: number;
  reported_1099k_gross_cents?: number;
  reported_1099k_gross_usd: number;
  unexplained_variance_cents?: number;
  unexplained_variance_usd: number;
  variance_status: "MATCHED" | "UNDERREPORTED_1099K" | "OVERREPORTED_1099K_REVIEW" | string;
  variance_explanation?: string;
  /** Verbatim citation (e.g. "[tax:1099k:box_1a]") — never stripped. */
  citation?: string;
  [extra: string]: unknown;
}

/** Single IRS Schedule C (Form 1040) line item with verbatim citation. */
export interface TaxSeasonScheduleCLine {
  line: string;
  label: string;
  amount_cents?: number;
  amount_usd: number;
  kind?: "income" | "deduction" | "subtotal" | "total" | string;
  /** Verbatim [tax:schedule_c:...] or [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/** IRS Schedule C (Form 1040) exact line-item profit-or-loss summary. */
export interface TaxSeasonScheduleC {
  line_1_gross_receipts_cents?: number;
  /** Line 1: Gross receipts or sales (Form 1099-K Box 1a). */
  line_1_gross_receipts_usd: number;
  line_2_returns_allowances_cents?: number;
  /** Line 2: Returns and allowances. */
  line_2_returns_allowances_usd?: number;
  line_3_subtotal_cents?: number;
  /** Line 3: Subtract Line 2 from Line 1. */
  line_3_subtotal_usd?: number;
  line_4_cogs_cents?: number;
  /** Line 4: Cost of goods sold (Part III). */
  line_4_cogs_usd: number;
  line_5_gross_profit_cents?: number;
  /** Line 5: Gross profit (Line 3 minus Line 4). */
  line_5_gross_profit_usd?: number;
  line_7_gross_income_cents?: number;
  /** Line 7: Gross income. */
  line_7_gross_income_usd?: number;
  line_10_commissions_fees_cents?: number;
  /** Line 10: Commissions and fees (marketplace & payment processing). */
  line_10_commissions_fees_usd?: number;
  sales_tax_passthrough_cents?: number;
  /** Line 23: Taxes and licenses (sales tax passthrough collected & remitted). */
  sales_tax_passthrough_usd?: number;
  line_27a_shipping_postage_cents?: number;
  /** Line 27a: Shipping, postage & fulfillment expenses. */
  line_27a_shipping_postage_usd?: number;
  line_27b_other_deductions_cents?: number;
  /** Line 27b: Itemized business deductions. */
  line_27b_other_deductions_usd?: number;
  line_28_total_expenses_cents?: number;
  /** Line 28: Total expenses before business use of home. */
  line_28_total_expenses_usd: number;
  line_29_tentative_profit_cents?: number;
  /** Line 29: Tentative profit or (loss). */
  line_29_tentative_profit_usd?: number;
  line_30_home_office_cents?: number;
  /** Line 30: Expenses for business use of home. */
  line_30_home_office_usd?: number;
  line_31_net_profit_cents?: number;
  /** Line 31: Net profit or (loss) (Schedule SE basis). */
  line_31_net_profit_usd: number;
  total_deductions_cents?: number;
  total_deductions_usd?: number;
  other_deductions_breakdown?: TaxSeasonDeductionItem[];
  /** Itemized Schedule C lines with verbatim citations. */
  line_items?: TaxSeasonScheduleCLine[];
  reconciliation_verified?: boolean;
  residual_cents?: number;
  [extra: string]: unknown;
}

/** Schedule SE + Federal + State estimated tax calculation & deduction savings. */
export interface TaxSeasonTaxEstimate {
  se_net_earnings_factor?: number;
  se_tax_rate?: number;
  federal_marginal_pct?: number;
  state_tax_pct?: number;
  se_taxable_earnings_cents?: number;
  se_taxable_earnings_usd?: number;
  self_employment_tax_cents?: number;
  self_employment_tax_usd: number;
  half_se_deduction_cents?: number;
  half_se_deduction_usd?: number;
  taxable_income_cents?: number;
  taxable_income_usd?: number;
  federal_income_tax_cents?: number;
  federal_income_tax_usd: number;
  state_income_tax_cents?: number;
  state_income_tax_usd: number;
  total_estimated_tax_cents?: number;
  total_estimated_tax_usd: number;
  naive_gross_tax_cents?: number;
  naive_gross_tax_usd?: number;
  reconciled_tax_cents?: number;
  reconciled_tax_usd?: number;
  deductions_tax_savings_cents?: number;
  deductions_tax_savings_usd?: number;
  effective_tax_rate_on_profit_pct?: number;
  effective_tax_rate_on_gross_pct?: number;
  [extra: string]: unknown;
}

/** Single IRS Form 1040-ES quarterly estimated tax payment voucher (Q1–Q4). */
export interface TaxSeasonQuarterlyVoucher {
  quarter: "Q1" | "Q2" | "Q3" | "Q4" | string;
  voucher_number?: number;
  period_label?: string;
  due_date: string;
  due_label?: string;
  amount_cents?: number;
  amount_usd: number;
  /** Verbatim citation (e.g. "[tax:1040es:q1]") — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/** Tax Reserve Vault coverage & funding gap analysis. */
export interface TaxSeasonVaultCoverage {
  tax_vault_balance_cents?: number;
  tax_vault_balance_usd: number;
  total_estimated_tax_cents?: number;
  total_estimated_tax_usd: number;
  vault_funding_gap_cents?: number;
  vault_funding_gap_usd: number;
  vault_surplus_cents?: number;
  vault_surplus_usd?: number;
  vault_coverage_pct: number;
  vault_status: "NO_TAX_DUE" | "FULLY_FUNDED" | "PARTIALLY_FUNDED" | "UNFUNDED" | string;
  [extra: string]: unknown;
}

/** VCP close digest anchor attached to each close rolled up into tax reconciliation. */
export interface TaxSeasonVcpAnchor {
  date?: string;
  shop?: string;
  close_digest: string;
  evidence_root?: string;
  [extra: string]: unknown;
}

/**
 * IRS Form 1099-K <-> Schedule C Reconciliation & Quarterly 1040-ES result
 * (POST /api/v1/seller/tax-season).
 * Reconciles marketplace Form 1099-K Box 1a gross receipts to audited Schedule C
 * Line 31 net profit with exact integer-cent verification (`reconciliation_verified`),
 * builds Schedule SE / federal / state tax estimates and exact 4-quarter Form 1040-ES
 * vouchers (`quarterly_vouchers`), and preserves verbatim `[tax:...]` / `[vcp:...]` /
 * `[file:line]` citations.
 */
export interface TaxSeasonResult {
  schema_version?: string;
  shop: string;
  tax_year: number;
  closes_count?: number;
  date_range?: {
    start_date: string;
    end_date: string;
    [extra: string]: unknown;
  };
  total_orders?: number;
  status:
    | "READY_FOR_CPA"
    | "ACTION_REQUIRED"
    | "REVIEW_1099K_VARIANCE"
    | "NET_LOSS_NO_TAX_DUE"
    | string;
  summary?: string;
  inputs?: Record<string, unknown>;
  recorded_totals?: TaxSeasonRecordedTotals;
  form_1099k_bridge?: TaxSeason1099kBridge;
  /** IRS Schedule C (Form 1040) exact line-item profit-or-loss summary. */
  schedule_c: TaxSeasonScheduleC;
  tax_estimate?: TaxSeasonTaxEstimate;
  /** Exact 4-quarter Form 1040-ES voucher schedule (sums penny-exactly to total tax). */
  quarterly_vouchers: TaxSeasonQuarterlyVoucher[];
  quarterly_vouchers_sum_cents?: number;
  quarterly_vouchers_sum_usd?: number;
  vault?: TaxSeasonVaultCoverage;
  /** True iff Schedule C and 1099-K bridge hold exact integer-cent conservation (0 drift). */
  reconciliation_verified: boolean;
  residual_cents?: number;
  variance_status?: "MATCHED" | "UNDERREPORTED_1099K" | "OVERREPORTED_1099K_REVIEW" | string;
  line_31_net_profit_usd?: number;
  total_estimated_tax_usd?: number;
  naive_gross_tax_usd?: number;
  reconciled_tax_usd?: number;
  deductions_tax_savings_usd?: number;
  vault_funding_gap_usd?: number;
  vault_coverage_pct?: number;
  cpa_notes?: string[];
  close_digests?: string[];
  vcp_anchors?: TaxSeasonVcpAnchor[];
  /** Verbatim [tax:...], [vcp:close:...], and [file:line] citations — never stripped. */
  citations: string[];
  disclaimer?: string;
  deterministic?: boolean;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/** Shipping-amortized multi-pack bundle economics (`bundle_2pack` / `bundle_3pack`). */
export interface PricingBundleOffer {
  pack_size: number;
  base_unit_price_usd?: number;
  bundle_price_usd: number;
  discount_pct: number;
  shipping_and_fee_saved_usd: number;
  bundle_profit_usd: number;
  bundle_margin_pct: number;
  profit_lift_vs_single_order_usd: number;
  [extra: string]: unknown;
}

/** Safe price-change guardrail band & unconstrained Lerner optimum for a SKU. */
export interface PricingGuardrailBand {
  min_price_usd: number;
  max_price_usd: number;
  lerner_unconstrained_usd: number;
  [extra: string]: unknown;
}

/** Per-SKU pricing optimization, break-even floor & 2-pack/3-pack bundle row (citation verbatim). */
export interface PricingSkuRecommendation {
  sku: string;
  product: string;
  current_price_usd: number;
  unit_cogs_usd: number;
  unit_shipping_usd: number;
  variable_fee_rate: number;
  fixed_tx_fee_usd: number;
  daily_units: number;
  elasticity: number;
  break_even_price_usd: number;
  min_floor_price_usd: number | null;
  target_margin_price_usd: number | null;
  optimal_price_usd: number;
  price_delta_usd: number;
  price_change_pct: number;
  current_unit_profit_usd: number;
  current_margin_pct: number;
  optimal_unit_profit_usd: number;
  optimal_margin_pct: number;
  projected_daily_units: number;
  current_daily_profit_usd: number;
  projected_daily_profit_usd: number;
  daily_profit_lift_usd: number;
  projected_30d_profit_lift_usd: number;
  recommended_action:
    | "FIX_UNDERWATER"
    | "RAISE_PRICE"
    | "TRIM_FOR_VOLUME"
    | "HOLD_OPTIMAL"
    | string;
  guardrail_band?: PricingGuardrailBand;
  /** Shipping-amortized 2-pack bundle economics (1 outbound label + 1 fixed tx fee). */
  bundle_2pack: PricingBundleOffer;
  /** Shipping-amortized 3-pack bundle economics (1 outbound label + 1 fixed tx fee). */
  bundle_3pack: PricingBundleOffer;
  /** Verbatim [file:line] source citation (or [pricing:<sku>] fallback) — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/** Ranked top multi-pack bundle opportunity across the catalog (citation verbatim). */
export interface PricingBundleOpportunity {
  sku: string;
  product: string;
  recommended_pack: "2-pack" | "3-pack" | string;
  pack_size: number;
  bundle_price_usd: number;
  discount_pct: number;
  shipping_and_fee_saved_usd: number;
  bundle_profit_usd: number;
  bundle_margin_pct: number;
  profit_lift_vs_single_order_usd: number;
  /** Verbatim [file:line] source citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Unit-Economics SKU Pricing & Shipping-Amortized Bundle Optimizer result
 * (POST /api/v1/seller/pricing).
 * Computes exact break-even/floor/target prices, constant-elasticity optimal charm
 * prices (`projected_30d_profit_lift_usd`), per-SKU `bundle_2pack` / `bundle_3pack`
 * shipping-amortized bundle economics, ranked `top_bundle_opportunities`, and
 * verbatim `[file:line]` citations.
 */
export interface PricingOptimizerResult {
  schema_version?: string;
  shop: string;
  as_of_date?: string;
  source_mode?: string;
  parameters?: Record<string, number>;
  sku_count: number;
  skipped_sku_count?: number;
  underwater_count: number;
  raise_candidates: number;
  trim_candidates: number;
  hold_optimal_count: number;
  current_daily_profit_usd: number;
  projected_daily_profit_usd: number;
  daily_profit_lift_usd: number;
  /** Total projected 30-day true-profit lift across all optimized SKUs. */
  projected_30d_profit_lift_usd: number;
  projected_annual_profit_lift_usd: number;
  /** Per-SKU pricing recommendations with `bundle_2pack`, `bundle_3pack` & verbatim citations. */
  skus: PricingSkuRecommendation[];
  /** Top ranked multi-pack bundle opportunities with verbatim `[file:line]` citations. */
  top_bundle_opportunities: PricingBundleOpportunity[];
  summary?: string;
  deterministic?: boolean;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/** Single shipment line input for Landed Cost & Tariff Apportionment. */
export interface LandedCostItemInput {
  sku?: string;
  product: string;
  units: number;
  factory_unit_cost_usd: number;
  retail_price_usd?: number;
  category?:
    | "textiles"
    | "ceramics"
    | "leather_bags"
    | "electronics"
    | "prints_paper"
    | "jewelry"
    | "cosmetics"
    | "general"
    | string;
  weight_kg?: number;
  volume_cbm?: number;
  tariff_pct?: number;
  /** Verbatim [file:line] source invoice citation — never stripped. */
  citation?: string;
  [extra: string]: unknown;
}

/** Shared inbound shipment cost pool (freight, insurance, brokerage, packaging, 3PL). */
export interface LandedCostSharedBreakdown {
  freight_usd: number;
  freight_cents?: number;
  insurance_usd: number;
  insurance_cents?: number;
  brokerage_usd: number;
  brokerage_cents?: number;
  packaging_usd: number;
  packaging_cents?: number;
  receiving_3pl_usd: number;
  receiving_3pl_cents?: number;
  total_shared_costs_usd: number;
  total_shared_costs_cents?: number;
  [extra: string]: unknown;
}

/** Per-SKU tariff shock stress-test row (e.g. +0%, +10%, +25%, +50%). */
export interface LandedCostItemStressTest {
  tariff_shock_pct: number;
  sku: string;
  product: string;
  base_tariff_pct: number;
  effective_tariff_pct: number;
  duty_usd: number;
  duty_cents?: number;
  total_landed_usd: number;
  total_landed_cents?: number;
  true_landed_unit_cost_usd: number;
  true_landed_margin_pct: number;
  margin_drop_bps: number;
  current_retail_price_usd?: number;
  price_required_to_defend_margin_usd?: number;
  price_increase_required_usd?: number;
  price_increase_required_pct?: number;
  below_target_margin: boolean;
  underwater: boolean;
  [extra: string]: unknown;
}

/** Portfolio-level tariff shock stress-test scenario inside a Landed Cost report. */
export interface LandedCostTariffStressTest {
  tariff_shock_pct: number;
  label?: string;
  total_factory_usd: number;
  total_shared_costs_usd: number;
  total_duty_usd: number;
  total_duty_cents?: number;
  incremental_duty_usd: number;
  incremental_duty_cents?: number;
  total_landed_usd: number;
  total_landed_cents?: number;
  weighted_avg_landed_unit_cost_usd?: number;
  overall_hidden_markup_pct?: number;
  portfolio_margin_pct: number;
  margin_drop_bps: number;
  skus_below_target_margin: number;
  skus_underwater: number;
  items?: LandedCostItemStressTest[];
  [extra: string]: unknown;
}

/** Per-SKU apportioned landed-cost breakdown (exact integer-cent math, verbatim citations). */
export interface LandedCostItemResult {
  sku: string;
  sku_norm?: string;
  product: string;
  category?: string;
  category_label?: string;
  hs_chapter?: string;
  units: number;
  weight_kg?: number;
  total_weight_kg?: number;
  volume_cbm?: number;
  total_volume_cbm?: number;
  allocation_share_pct?: number;
  factory_unit_cost_usd: number;
  factory_total_usd: number;
  factory_total_cents?: number;
  allocated_shared_usd: number;
  allocated_shared_cents?: number;
  allocated_shared_unit_usd?: number;
  tariff_pct: number;
  tariff_overridden?: boolean;
  duty_usd: number;
  duty_cents?: number;
  duty_unit_usd?: number;
  total_landed_usd: number;
  total_landed_cents?: number;
  true_landed_unit_cost_usd: number;
  hidden_cost_usd?: number;
  hidden_cost_cents?: number;
  hidden_cost_markup_pct?: number;
  retail_price_usd?: number;
  naive_margin_pct?: number;
  true_landed_margin_pct?: number;
  margin_illusion_bps?: number;
  below_target_margin?: boolean;
  underwater?: boolean;
  price_required_to_defend_margin_usd?: number;
  tariff_stress_tests?: LandedCostItemStressTest[];
  /** Verbatim [file:line] source invoice citation — never stripped. */
  citation: string;
  /** Verbatim [landed:<shipment_id>:<sku>] citation — never stripped. */
  landed_citation: string;
  [extra: string]: unknown;
}

/** Supplier cost-catalog patch entry ready for CloseMemory persistence. */
export interface LandedCostCatalogPatchEntry {
  product: string;
  sku: string;
  unit_cost: number;
  factory_unit_cost: number;
  shipment_id: string;
  /** Verbatim [landed:<shipment_id>:<sku>] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Landed Cost & Tariff Shield Apportionment Engine result
 * (POST /api/v1/seller/landed-cost).
 * Apportions inbound freight, insurance, customs brokerage, packaging, 3PL
 * receiving, and HS-chapter duties across shipment SKUs using Largest-Remainder
 * integer-cent allocation (`apportionment_verified`, `apportionment_residual_cents === 0`),
 * runs tariff shock stress tests, emits a persistent `cost_catalog_patch`, and
 * preserves verbatim `[file:line]` and `[landed:...]` citations.
 */
export interface LandedCostResult {
  schema_version?: string;
  shipment_id: string;
  shop: string;
  allocation_basis: "value" | "weight" | "units" | "volume" | string;
  parameters?: Record<string, unknown>;
  shared_cost_breakdown?: LandedCostSharedBreakdown;
  item_count: number;
  total_units: number;
  total_factory_usd: number;
  total_factory_cents?: number;
  total_shared_costs_usd: number;
  total_shared_costs_cents?: number;
  allocated_shared_costs_cents?: number;
  total_duty_usd: number;
  total_duty_cents?: number;
  total_landed_usd: number;
  total_landed_cents?: number;
  total_retail_value_usd?: number;
  total_retail_value_cents?: number;
  overall_hidden_markup_pct?: number;
  portfolio_naive_margin_pct?: number;
  portfolio_true_landed_margin_pct?: number;
  portfolio_margin_illusion_bps?: number;
  /** True iff apportioned shared-cost cents sum penny-exactly to shipment total (0c drift). */
  apportionment_verified: boolean;
  /** Exact integer-cent residual across apportioned shared costs (0 when verified). */
  apportionment_residual_cents: number;
  /** Per-SKU landed-cost breakdowns with verbatim [file:line] and [landed:...] citations. */
  items: LandedCostItemResult[];
  /** Portfolio-level tariff shock stress tests (+0%, +10%, +25%, +50%). */
  tariff_stress_tests?: LandedCostTariffStressTest[];
  /** Persistent supplier cost-catalog patch keyed by normalized SKU with [landed:...] citations. */
  cost_catalog_patch: Record<string, LandedCostCatalogPatchEntry>;
  summary?: string;
  deterministic?: boolean;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/** Single inventory SKU input for Dead-Stock & Markdown Liquidation analysis. */
export interface DeadStockItemInput {
  sku?: string;
  product: string;
  supplier?: string;
  on_hand: number;
  daily_velocity?: number;
  unit_cogs_usd?: number;
  retail_price_usd?: number;
  shop?: string;
  /** Verbatim [inventory.csv:line] source citation — never stripped. */
  citation?: string;
  [extra: string]: unknown;
}

/** Single staged clearance discount rung inside a SKU's `markdown_ladder`. */
export interface DeadStockMarkdownTier {
  discount_pct: number;
  clearance_price_cents?: number;
  clearance_price_usd: number;
  net_cash_per_unit_cents?: number;
  net_cash_per_unit_usd: number;
  velocity_uplift?: number;
  projected_daily_velocity?: number;
  projected_days_to_clear: number | null;
  units_cleared: number;
  clearance_rate_pct: number;
  total_cash_recovered_cents?: number;
  total_cash_recovered_usd: number;
  carrying_cost_avoided_cents?: number;
  carrying_cost_avoided_usd: number;
  net_economic_recovery_cents?: number;
  net_economic_recovery_usd: number;
  cash_positive: boolean;
  [extra: string]: unknown;
}

/** Aggregate inventory capital bucket summary by stock velocity classification. */
export interface DeadStockClassificationSummary {
  sku_count: number;
  units_on_hand: number;
  trapped_capital_cents?: number;
  trapped_capital_usd: number;
  retail_value_cents?: number;
  retail_value_usd: number;
  monthly_carrying_cost_cents?: number;
  monthly_carrying_cost_usd: number;
  capital_share_pct: number;
  [extra: string]: unknown;
}

/** Per-SKU inventory aging, carrying bleed, GMROI & markdown ladder (citation verbatim). */
export interface DeadStockSkuItem {
  sku: string;
  product: string;
  supplier?: string;
  on_hand: number;
  daily_velocity: number;
  days_of_supply: number | null;
  unit_cogs_cents?: number;
  unit_cogs_usd: number;
  retail_price_cents?: number;
  retail_price_usd: number;
  trapped_capital_cents?: number;
  trapped_capital_usd: number;
  retail_value_cents?: number;
  retail_value_usd: number;
  monthly_carrying_cost_cents?: number;
  monthly_carrying_cost_usd: number;
  annual_carrying_cost_cents?: number;
  annual_carrying_cost_usd?: number;
  gmroi: number;
  classification:
    | "FAST_MOVER"
    | "HEALTHY"
    | "OVERSTOCK"
    | "SLOW_MOVER"
    | "DEAD_STOCK"
    | string;
  min_cash_positive_clearance_price_cents?: number;
  min_cash_positive_clearance_price_usd?: number;
  recommended_action: "LIQUIDATE_MARKDOWN" | "BUNDLE_OR_PROMO" | "HOLD" | string;
  recommended_markdown_pct: number;
  projected_cash_freed_cents?: number;
  projected_cash_freed_usd: number;
  carrying_cost_avoided_cents?: number;
  carrying_cost_avoided_usd: number;
  /** Staged clearance discount tiers (0% / 15% / 25% / 40% / 60% markdown ladder). */
  markdown_ladder: DeadStockMarkdownTier[];
  /** Verbatim [inventory.csv:line] source citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/** Prioritized dead/slow/overstock liquidation candidate (citation verbatim). */
export interface DeadStockLiquidationCandidate {
  sku: string;
  product: string;
  classification: "OVERSTOCK" | "SLOW_MOVER" | "DEAD_STOCK" | string;
  on_hand: number;
  days_of_supply: number | null;
  trapped_capital_usd: number;
  monthly_carrying_cost_usd: number;
  recommended_action: string;
  recommended_markdown_pct: number;
  projected_cash_freed_usd: number;
  carrying_cost_avoided_usd: number;
  /** Verbatim [inventory.csv:line] source citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Dead-Stock & Working-Capital Liquidation / Markdown Ladder Engine result
 * (POST /api/v1/seller/dead-stock).
 * Quantifies trapped working capital across dead & slow-moving inventory
 * (`dead_and_slow_capital_usd`) with exact integer-cent capital conservation
 * (`capital_conservation_verified`), computes carrying-cost bleed, GMROI, and
 * per-SKU `markdown_ladder` recovery tiers, and preserves verbatim
 * `[inventory.csv:...]` citations.
 */
export interface DeadStockResult {
  schema_version?: string;
  shop: string;
  as_of_date?: string;
  source_mode?: string;
  parameters?: Record<string, unknown>;
  sku_count: number;
  total_units_on_hand: number;
  total_trapped_capital_cents?: number;
  total_trapped_capital_usd: number;
  total_retail_value_cents?: number;
  total_retail_value_usd?: number;
  dead_and_slow_capital_cents?: number;
  /** Combined working capital trapped in DEAD_STOCK and SLOW_MOVER SKUs (USD). */
  dead_and_slow_capital_usd: number;
  overstock_capital_cents?: number;
  overstock_capital_usd?: number;
  monthly_carrying_bleed_cents?: number;
  monthly_carrying_bleed_usd?: number;
  annual_carrying_bleed_cents?: number;
  annual_carrying_bleed_usd?: number;
  projected_cash_freed_cents?: number;
  projected_cash_freed_usd?: number;
  carrying_cost_avoided_cents?: number;
  carrying_cost_avoided_usd?: number;
  projected_net_economic_recovery_cents?: number;
  projected_net_economic_recovery_usd?: number;
  by_classification: Record<string, DeadStockClassificationSummary>;
  /** True iff trapped capital across all classifications & SKUs sums penny-exactly to total. */
  capital_conservation_verified: boolean;
  /** Per-SKU aging, carrying bleed, GMROI, `markdown_ladder` & verbatim `[inventory.csv:line]` citations. */
  skus: DeadStockSkuItem[];
  /** Prioritized liquidation candidates with verbatim `[inventory.csv:line]` citations. */
  liquidation_candidates: DeadStockLiquidationCandidate[];
  summary?: string;
  deterministic?: boolean;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/** Single ad campaign performance input for Ad-Spend POAS & Stop-Loss analysis. */
export interface AdRoasCampaignInput {
  campaign_id?: string;
  channel:
    | "meta"
    | "google"
    | "tiktok_ads"
    | "etsy_ads"
    | "pinterest"
    | "amazon_ppc"
    | "email_klaviyo"
    | string;
  name?: string;
  spend_usd: number;
  attributed_revenue_usd?: number;
  orders?: number;
  clicks?: number;
  shop?: string;
  /** Verbatim [ads_export.csv:line] source citation — never stripped. */
  citation?: string;
  [extra: string]: unknown;
}

/** Per-campaign POAS, ROAS, CPA, AOV & stop-loss verdict row (citation verbatim). */
export interface AdRoasCampaignResult {
  campaign_id: string;
  channel: string;
  channel_label?: string;
  name: string;
  spend_cents?: number;
  spend_usd: number;
  revenue_cents?: number;
  attributed_revenue_usd: number;
  gross_contribution_cents?: number;
  gross_contribution_usd: number;
  net_profit_after_ads_cents?: number;
  net_profit_after_ads_usd: number;
  orders: number;
  clicks: number;
  roas: number;
  poas: number;
  cpa_usd: number;
  aov_usd: number;
  max_allowable_cpa_usd: number;
  cpc_usd?: number;
  cvr_pct?: number;
  verdict: "SCALE" | "OPTIMIZE" | "CAP_BUDGET" | "PAUSE_IMMEDIATELY" | string;
  recommended_action: string;
  /** Verbatim [ads_export.csv:line] or [ads:<channel>:<id>] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/** Aggregate ad-spend bucket grouped by stop-loss verdict (`by_verdict`). */
export interface AdRoasVerdictSummary {
  count: number;
  spend_cents?: number;
  spend_usd: number;
  spend_share_pct: number;
  attributed_revenue_cents?: number;
  attributed_revenue_usd: number;
  gross_contribution_cents?: number;
  gross_contribution_usd: number;
  net_profit_after_ads_cents?: number;
  net_profit_after_ads_usd: number;
  orders: number;
  [extra: string]: unknown;
}

/** Aggregate ad-spend bucket grouped by advertising channel (`by_channel`). */
export interface AdRoasChannelSummary {
  channel: string;
  channel_label?: string;
  campaign_count: number;
  spend_cents?: number;
  spend_usd: number;
  attributed_revenue_cents?: number;
  attributed_revenue_usd: number;
  gross_contribution_cents?: number;
  gross_contribution_usd: number;
  net_profit_after_ads_cents?: number;
  net_profit_after_ads_usd: number;
  orders: number;
  roas: number;
  poas: number;
  [extra: string]: unknown;
}

/** Stop-loss budget cut row inside `reallocation_plan.shifts_out` (citation verbatim). */
export interface AdRoasShiftOut {
  campaign_id: string;
  channel: string;
  name: string;
  verdict: "PAUSE_IMMEDIATELY" | "CAP_BUDGET" | string;
  poas: number;
  current_spend_cents?: number;
  current_spend_usd: number;
  shift_cents?: number;
  shift_usd: number;
  cut_pct: number;
  new_spend_cents?: number;
  new_spend_usd: number;
  prevented_net_loss_cents?: number;
  prevented_net_loss_usd: number;
  /** Verbatim [ads_export.csv:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/** Hamilton POAS-weighted budget recipient row inside `reallocation_plan.shifts_in` (citation verbatim). */
export interface AdRoasShiftIn {
  campaign_id: string;
  channel: string;
  name: string;
  verdict: "SCALE" | "OPTIMIZE" | string;
  poas: number;
  poas_excess: number;
  allocation_share_pct: number;
  current_spend_cents?: number;
  current_spend_usd: number;
  shift_cents?: number;
  shift_usd: number;
  new_spend_cents?: number;
  new_spend_usd: number;
  projected_incremental_profit_cents?: number;
  projected_incremental_profit_usd: number;
  /** Verbatim [ads_export.csv:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/** Zero-sum Hamilton Largest-Remainder budget reallocation plan inside an Ad-ROAS report. */
export interface AdRoasReallocationPlan {
  mode: "zero_sum_reallocation" | "cash_preservation" | "hold_steady" | string;
  recipient_tier: "SCALE" | "OPTIMIZE" | "NONE" | string;
  freed_budget_cents?: number;
  freed_budget_usd: number;
  reallocated_budget_cents?: number;
  reallocated_budget_usd: number;
  cash_retained_cents?: number;
  cash_retained_usd: number;
  sum_shifts_out_cents?: number;
  sum_shifts_out_usd: number;
  sum_shifts_in_cents?: number;
  sum_shifts_in_usd: number;
  /** True iff sum(shifts_in) + cash_retained === sum(shifts_out) with exact 0c drift. */
  budget_conservation_verified: boolean;
  prevented_net_loss_cents?: number;
  prevented_net_loss_usd: number;
  incremental_recipient_profit_cents?: number;
  incremental_recipient_profit_usd: number;
  projected_period_profit_lift_cents?: number;
  projected_period_profit_lift_usd: number;
  projected_30d_profit_lift_cents?: number;
  projected_30d_profit_lift_usd: number;
  shifts_out: AdRoasShiftOut[];
  shifts_in: AdRoasShiftIn[];
  [extra: string]: unknown;
}

/**
 * Multi-Channel Ad-Spend POAS, Break-Even ROAS & Stop-Loss Budget Reallocator result
 * (POST /api/v1/seller/ad-roas).
 * Translates campaign spend & attributed revenue plus contribution margin into exact
 * `break_even_roas`, `target_roas`, `blended_poas`, per-campaign stop-loss verdicts,
 * and a penny-exact Hamilton zero-sum `reallocation_plan` (`budget_conservation_verified`),
 * preserving verbatim `[ads_export.csv:...]` citations.
 */
export interface AdRoasResult {
  schema_version?: string;
  shop: string;
  period_days: number;
  contribution_margin_pct: number;
  contribution_margin_source?: "explicit" | "daily_close" | "default" | string;
  target_profit_margin_pct: number;
  /** Exact break-even ROAS threshold (`100 / contribution_margin_pct`). */
  break_even_roas: number;
  /** Exact target ROAS threshold (`100 / (contribution_margin_pct - target_profit_margin_pct)`). */
  target_roas: number;
  scale_poas_threshold: number;
  campaign_count: number;
  total_orders: number;
  total_clicks?: number;
  total_spend_cents?: number;
  total_spend_usd: number;
  total_attributed_revenue_cents?: number;
  total_attributed_revenue_usd: number;
  total_gross_contribution_cents?: number;
  total_gross_contribution_usd: number;
  total_net_profit_after_ads_cents?: number;
  total_net_profit_after_ads_usd: number;
  blended_mer: number;
  blended_roas: number;
  /** Portfolio Profit on Ad Spend (`total_gross_contribution / total_spend`). */
  blended_poas: number;
  blended_cpa_usd?: number;
  blended_aov_usd?: number;
  wasted_spend_cents?: number;
  wasted_spend_usd: number;
  wasted_spend_pct: number;
  reallocated_budget_cents?: number;
  reallocated_budget_usd: number;
  projected_period_profit_lift_usd: number;
  projected_30d_profit_lift_usd: number;
  by_verdict: Record<string, AdRoasVerdictSummary>;
  by_channel: Record<string, AdRoasChannelSummary>;
  /** Per-campaign POAS/ROAS scorecards with verbatim `[ads_export.csv:...]` citations. */
  campaigns: AdRoasCampaignResult[];
  /** Penny-exact zero-sum Hamilton budget reallocation plan. */
  reallocation_plan: AdRoasReallocationPlan;
  /** True iff reallocation shifts_in + cash_retained === shifts_out with 0c drift. */
  budget_conservation_verified: boolean;
  summary?: string;
  format?: string;
  rendered?: string;
  deterministic?: boolean;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/** Transparent 5 x 20-pt integer CFO Health Pillars inside a CFO Decision Brief. */
export interface CfoBriefPillars {
  cash_solvency: number;
  margin_integrity: number;
  fee_cleanliness: number;
  ledger_and_proof: number;
  inventory_velocity: number;
  [extra: string]: unknown;
}

/** Consolidated executive KPI snapshot inside a CFO Decision Brief. */
export interface CfoBriefExecutiveKpis {
  gmv_usd: number;
  true_profit_usd: number;
  margin_pct: number;
  safe_to_spend_usd: number;
  tax_vault_usd: number;
  cash_trough_usd: number;
  cash_trough_day: number;
  ledger_balanced: boolean;
  opportunity_30d_usd: number;
  opportunity_30d_cents?: number;
  active_alerts_count: number;
  [extra: string]: unknown;
}

/** Globally ranked cross-engine 30-day CFO priority action (citation verbatim). */
export interface CfoPriorityAction {
  rank: number;
  engine: string;
  category:
    | "CASH_SURVIVAL"
    | "LEAKAGE_RECOVERY"
    | "MARGIN_DEFENSE"
    | "CAPITAL_LIBERATION"
    | "GROWTH_LIFT"
    | string;
  urgency: "P0_TODAY" | "P1_THIS_WEEK" | "P2_THIS_MONTH" | string;
  title: string;
  impact_30d_cents: number;
  impact_30d_usd: number;
  action: string;
  /** Verbatim [file:line] / [runway:...] / [sentinel:...] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/** Per-engine RFC-6962 cryptographic commitment and O(log M) inclusion proof. */
export interface CfoEngineCommitment {
  engine: string;
  schema_version: string;
  status: string;
  summary_sha256: string;
  leaf_hash: string;
  merkle_proof: MerklePathStep[];
  [extra: string]: unknown;
}

/** VCP cryptographic anchor binding a CFO Decision Brief to the anchor Daily Close. */
export interface CfoBriefVcpAnchor {
  vcp_version: string;
  algorithm?: string;
  close_digest: string;
  evidence_root: string;
  inputs_root?: string;
  chain_prev?: string;
  chain_hash?: string;
  claim_count?: number;
  proof_verified: boolean;
  [extra: string]: unknown;
}

/**
 * Autonomous CFO Decision Brief & Cryptographically Sealed Cross-Engine Orchestrator result
 * (POST /api/v1/seller/cfo).
 * Composes 10 deterministic Omni-One engines in one offline pass, computes the 5-pillar
 * `cfo_health_score` (0-100), synthesizes globally ranked `priority_actions` with exact
 * integer-cent conservation (`impact_conservation_verified`), seals all engine summaries
 * under an RFC-6962 SHA-256 Merkle root (`cfo_brief_merkle_root`), and preserves verbatim
 * evidence citations across every action.
 */
export interface CfoBriefResult {
  schema_version?: string;
  shop: string;
  as_of_date: string;
  mode?: "demo" | "custom_close" | string;
  seed?: number | null;
  /** Composite 5-pillar CFO Health Score (0..100). */
  cfo_health_score: number;
  /** Letter grade derived deterministically from `cfo_health_score` ("A" | "B" | "C" | "D"). */
  executive_grade: "A" | "B" | "C" | "D" | string;
  pillars: CfoBriefPillars;
  executive_kpis: CfoBriefExecutiveKpis;
  /** Globally ranked 30-day CFO priority actions with verbatim citations. */
  priority_actions: CfoPriorityAction[];
  total_30d_impact_cents: number;
  total_30d_impact_usd: number;
  /** True iff sum(priority_actions[*].impact_30d_cents) === total_30d_impact_cents (0c drift). */
  impact_conservation_verified: boolean;
  /** Compact canonical summaries for each orchestrated engine. */
  engines: Record<string, Record<string, unknown>>;
  engine_count: number;
  /** Sorted per-engine RFC-6962 commitments & O(log M) Merkle inclusion proofs. */
  engine_commitments: CfoEngineCommitment[];
  /** 64-hex-char RFC-6962 SHA-256 Merkle root sealing all orchestrated engines. */
  cfo_brief_merkle_root: string;
  vcp_anchor: CfoBriefVcpAnchor;
  summary?: string;
  html_brief?: string;
  format?: string;
  rendered?: string;
  deterministic?: boolean;
  llm_arithmetic?: boolean;
  free?: boolean;
  offline?: boolean;
  [extra: string]: unknown;
}

/**
 * Prioritized failed-payment / past-due subscriber item inside
 * `SubscriptionMetricsReport.dunning_recovery_queue` (citation verbatim).
 */
export interface DunningRecoveryItem {
  subscriber_id: string;
  plan: string;
  mrr_cents: number;
  mrr_usd: number;
  annual_value_cents?: number;
  annual_value_usd?: number;
  days_past_due: number;
  failed_payment_attempts: number;
  action: string;
  /** Verbatim [subs:line] / [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/** Per-plan MRR & retention breakdown row inside `SubscriptionMetricsReport.by_plan`. */
export interface SubscriptionPlanBreakdown {
  plan: string;
  active_count: number;
  dunning_count: number;
  mrr_cents: number;
  mrr_usd: number;
  arr_cents: number;
  arr_usd: number;
  share_pct: number;
  [extra: string]: unknown;
}

/**
 * Recurring Revenue, Exact Integer-Cent MRR Waterfall & Dunning Recovery report
 * (POST /api/v1/seller/subscriptions).
 * Enforces exact cent conservation
 * (`starting + new + expansion + reactivation - contraction - churned === ending`),
 * retention bounds (`0 <= grr_pct <= 100`, `grr_pct <= nrr_pct`), and preserves
 * verbatim `[subs:...]` / `[file:line]` citations.
 */
export interface SubscriptionMetricsReport {
  schema_version: string;
  shop: string;
  period_label: string;
  gross_margin_pct?: number;
  record_count?: number;
  starting_mrr_cents: number;
  starting_mrr_usd?: number;
  new_mrr_cents: number;
  new_mrr_usd?: number;
  expansion_mrr_cents: number;
  expansion_mrr_usd?: number;
  reactivation_mrr_cents: number;
  reactivation_mrr_usd?: number;
  contraction_mrr_cents: number;
  contraction_mrr_usd?: number;
  churned_mrr_cents: number;
  churned_mrr_usd?: number;
  net_new_mrr_cents?: number;
  net_new_mrr_usd?: number;
  ending_mrr_cents: number;
  ending_mrr_usd: number;
  arr_cents: number;
  arr_usd: number;
  mrr_growth_pct?: number;
  /**
   * True iff starting_mrr_cents + new_mrr_cents + expansion_mrr_cents +
   * reactivation_mrr_cents - contraction_mrr_cents - churned_mrr_cents ===
   * ending_mrr_cents (0c drift).
   */
  mrr_conservation_verified: boolean;
  /** Gross Revenue Retention % (0 <= grr_pct <= 100, grr_pct <= nrr_pct). */
  grr_pct: number;
  /** Net Revenue Retention % (nrr_pct >= grr_pct). */
  nrr_pct: number;
  logo_churn_pct?: number;
  revenue_churn_pct?: number;
  /** Quick Ratio: (new + expansion + reactivation) / (contraction + churned). */
  quick_ratio: number | null;
  starting_subscribers?: number;
  active_subscribers?: number;
  new_subscribers?: number;
  reactivated_subscribers?: number;
  expanded_subscribers?: number;
  contracted_subscribers?: number;
  churned_subscribers?: number;
  dunning_subscribers?: number;
  arpu_cents?: number;
  arpu_usd?: number;
  implied_ltv_cents?: number;
  implied_ltv_usd?: number;
  dunning_at_risk_mrr_cents?: number;
  dunning_at_risk_mrr_usd?: number;
  dunning_at_risk_arr_cents?: number;
  dunning_at_risk_arr_usd?: number;
  /** Prioritized failed-payment dunning recovery queue with verbatim citations. */
  dunning_recovery_queue: DunningRecoveryItem[];
  /** Nested MRR waterfall summary object. */
  waterfall?: Record<string, unknown>;
  /** Per-plan MRR & ARR breakdown rows. */
  by_plan: SubscriptionPlanBreakdown[];
  /** Per-subscriber waterfall classification rows with verbatim citations. */
  subscribers?: Array<Record<string, unknown>>;
  status: "HYPERGROWTH" | "HEALTHY" | "WATCH" | "CONTRACTING" | "CRITICAL" | string;
  summary: string;
  format?: string;
  rendered?: string;
  deterministic: boolean;
  offline: boolean;
  free: boolean;
  [extra: string]: unknown;
}

/**
 * Per-state US economic nexus evaluation row inside `NexusAuditReport.states`
 * (*South Dakota v. Wayfair*, 51-jurisdiction statutory registry: 50 states + DC).
 */
export interface StateNexusRow {
  /** Two-letter USPS jurisdiction code (e.g. "CA", "NY", "TX", "DE", "DC"). */
  state: string;
  state_name: string;
  /**
   * Statutory economic nexus rule classification:
   * - `SALES_ONLY`: gross sales threshold only
   * - `SALES_OR_TXNS`: gross sales OR transaction count threshold
   * - `SALES_AND_TXNS`: New York conjunctive test ($500k AND 100 transactions)
   * - `NO_STATE_SALES_TAX`: AK, DE, MT, NH, OR
   */
  rule:
    | "SALES_ONLY"
    | "SALES_OR_TXNS"
    | "SALES_AND_TXNS"
    | "NO_STATE_SALES_TAX"
    | string;
  threshold_spec?: string;
  sales_threshold_usd?: number | null;
  sales_threshold_cents?: number | null;
  txn_threshold?: number | null;
  avg_combined_rate_pct?: number;
  registered: boolean;
  gross_sales_cents: number;
  gross_sales_usd: number;
  taxable_sales_cents?: number;
  taxable_sales_usd?: number;
  order_count: number;
  sales_pct_of_threshold?: number | null;
  txn_pct_of_threshold?: number | null;
  max_threshold_pct?: number | null;
  effective_threshold_pct?: number | null;
  remaining_sales_cents?: number | null;
  remaining_sales_usd?: number | null;
  remaining_txns?: number | null;
  threshold_exceeded?: boolean;
  status:
    | "TRIGGERED"
    | "APPROACHING"
    | "MONITOR"
    | "REGISTERED"
    | "EXEMPT"
    | "SAFE"
    | string;
  trigger_reason?: string;
  estimated_exposure_cents: number;
  estimated_exposure_usd: number;
  /** Verbatim order-batch citations — never stripped. */
  citations?: string[];
  /** Verbatim [nexus:STATE] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Prioritized state sales-tax registration action item inside
 * `NexusAuditReport.registration_queue` (citation verbatim).
 */
export interface NexusRegistrationItem {
  priority: number;
  urgency: "IMMEDIATE" | "PREPARE" | "MONITOR" | string;
  state: string;
  state_name: string;
  status: "TRIGGERED" | "APPROACHING" | string;
  rule:
    | "SALES_ONLY"
    | "SALES_OR_TXNS"
    | "SALES_AND_TXNS"
    | "NO_STATE_SALES_TAX"
    | string;
  threshold_spec?: string;
  action: string;
  gross_sales_cents: number;
  gross_sales_usd: number;
  taxable_sales_cents?: number;
  taxable_sales_usd?: number;
  order_count: number;
  max_threshold_pct?: number | null;
  estimated_exposure_cents: number;
  estimated_exposure_usd: number;
  remaining_sales_cents?: number | null;
  remaining_sales_usd?: number | null;
  remaining_txns?: number | null;
  headroom?: string;
  trigger_reason?: string;
  /** Verbatim order-batch citations — never stripped. */
  citations?: string[];
  /** Verbatim [nexus:STATE] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * 51-Jurisdiction US Sales Tax Economic Nexus Audit report
 * (POST /api/v1/seller/nexus).
 * Evaluates all 50 US states + DC against deterministic statutory thresholds
 * (`SALES_ONLY`, `SALES_OR_TXNS`, `SALES_AND_TXNS` for NY, `NO_STATE_SALES_TAX`
 * for AK/DE/MT/NH/OR), verifies exact cross-state gross sales conservation
 * (`sales_conservation_verified`), estimates conservative back-tax exposure, and
 * emits a prioritized `registration_queue` with verbatim citations.
 */
export interface NexusAuditReport {
  schema_version: string;
  shop: string;
  /** Total US statutory jurisdictions covered (51: 50 states + DC). */
  jurisdiction_count: number;
  /** Jurisdictions with >= 1 order or positive gross sales in the audit window. */
  active_state_count: number;
  approaching_pct?: number;
  total_gross_sales_cents: number;
  total_gross_sales_usd: number;
  total_taxable_sales_cents?: number;
  total_taxable_sales_usd?: number;
  total_orders: number;
  mapped_gross_sales_cents?: number;
  mapped_gross_sales_usd?: number;
  mapped_taxable_sales_cents?: number;
  mapped_taxable_sales_usd?: number;
  mapped_order_count?: number;
  unmapped_sales_cents?: number;
  unmapped_sales_usd?: number;
  unmapped_taxable_sales_cents?: number;
  unmapped_taxable_sales_usd?: number;
  unmapped_order_count?: number;
  unmapped_destinations?: Array<Record<string, unknown>>;
  /** True iff sum(states[*].gross_sales_cents) + unmapped_sales_cents === total_gross_sales_cents (0c drift). */
  sales_conservation_verified: boolean;
  sales_residual_cents?: number;
  /** Unregistered states that crossed statutory economic nexus thresholds. */
  triggered_states: string[];
  /** Unregistered states approaching statutory economic nexus thresholds. */
  approaching_states: string[];
  monitor_states?: string[];
  /** States where the seller is already registered to collect and remit sales tax. */
  registered_states: string[];
  configured_registered_states?: string[];
  /** Active jurisdictions with no statewide general sales tax (subset of AK, DE, MT, NH, OR). */
  exempt_states: string[];
  safe_states?: string[];
  triggered_count?: number;
  approaching_count?: number;
  monitor_count?: number;
  registered_count?: number;
  exempt_count?: number;
  safe_count?: number;
  total_estimated_exposure_cents: number;
  total_estimated_exposure_usd: number;
  /** Per-state statutory nexus evaluation rows. */
  states: StateNexusRow[];
  /** Prioritized registration & compliance action queue (citations verbatim). */
  registration_queue: NexusRegistrationItem[];
  overall_status: "COMPLIANT" | "APPROACHING" | "ACTION_REQUIRED" | "EXPOSURE_ALERT" | string;
  summary: string;
  /** Verbatim [nexus:STATE] / [orders:...] audit citations — never stripped. */
  citations?: string[];
  disclaimer?: string;
  format?: string;
  rendered?: string;
  deterministic: boolean;
  offline: boolean;
  free: boolean;
  [extra: string]: unknown;
}

/**
 * One reconciled multi-processor settlement batch matched against bank deposits
 * inside `PayoutReconcileReport.batches` (`payouts-1.0`).
 * Enforces exact integer-cent settlement waterfall:
 * `expected_payout_cents = gross_sales_cents - refunds_cents - processor_fees_cents
 * - chargebacks_cents - shipping_labels_cents - reserve_held_cents + reserve_released_cents`
 * and preserves verbatim `[payout:row]` / `[bank:row]` citations.
 */
export interface PayoutBatchResult {
  payout_id: string;
  processor:
    | "shopify_payments"
    | "stripe"
    | "amazon_seller"
    | "paypal"
    | "square"
    | "etsy"
    | "tiktok_shop"
    | string;
  settlement_date: string;
  order_count: number;
  gross_sales_cents: number;
  gross_sales_usd: number;
  refunds_cents: number;
  refunds_usd: number;
  processor_fees_cents: number;
  processor_fees_usd: number;
  chargebacks_cents: number;
  chargebacks_usd: number;
  shipping_labels_cents: number;
  shipping_labels_usd: number;
  reserve_held_cents: number;
  reserve_held_usd: number;
  reserve_released_cents: number;
  reserve_released_usd: number;
  reserve_net_held_cents: number;
  reserve_net_held_usd: number;
  has_reserve_holdback: boolean;
  expected_payout_cents: number;
  expected_payout_usd: number;
  bank_deposited_cents: number;
  bank_deposited_usd: number;
  in_transit_cents: number;
  in_transit_usd: number;
  variance_cents: number;
  variance_usd: number;
  status: "MATCHED" | "SHORT_PAID" | "OVER_PAID" | "IN_TRANSIT" | string;
  match_method?: string;
  matched_deposit_ids: string[];
  /** Verbatim [bank:row] citations for matched bank deposits — never stripped. */
  matched_deposit_citations: string[];
  /** Verbatim [payout:row] / [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Deterministically prioritized payout or bank-settlement reconciliation exception
 * inside `PayoutReconcileReport.exception_queue` (citation verbatim).
 */
export interface PayoutExceptionItem {
  priority: number;
  exception_type:
    | "SHORT_PAID"
    | "UNMATCHED_DEPOSIT"
    | "OVER_PAID"
    | "IN_TRANSIT"
    | "RESERVE_HELD"
    | string;
  severity: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW" | string;
  processor: string;
  reference_id: string;
  amount_cents: number;
  amount_usd: number;
  variance_cents: number;
  variance_usd: number;
  detail: string;
  action: string;
  /** Verbatim primary [payout:row] / [bank:row] citation — never stripped. */
  citation: string;
  /** Verbatim list of corroborating citations — never stripped. */
  citations?: string[];
  [extra: string]: unknown;
}

/**
 * Per-processor settlement rollup summary inside `PayoutReconcileReport.by_processor`
 * (Shopify Payments, Stripe, Amazon Seller, PayPal, Square, Etsy, TikTok Shop).
 */
export interface PayoutProcessorSummary {
  processor: string;
  batch_count: number;
  order_count: number;
  matched_count: number;
  short_paid_count: number;
  over_paid_count: number;
  in_transit_count: number;
  unmatched_deposit_count: number;
  gross_sales_cents: number;
  gross_sales_usd: number;
  refunds_cents: number;
  refunds_usd: number;
  processor_fees_cents: number;
  processor_fees_usd: number;
  chargebacks_cents: number;
  chargebacks_usd: number;
  shipping_labels_cents: number;
  shipping_labels_usd: number;
  reserve_held_cents: number;
  reserve_held_usd: number;
  reserve_released_cents: number;
  reserve_released_usd: number;
  reserve_net_held_cents: number;
  reserve_net_held_usd: number;
  expected_payout_cents: number;
  expected_payout_usd: number;
  bank_deposited_cents: number;
  bank_deposited_usd: number;
  in_transit_cents: number;
  in_transit_usd: number;
  unmatched_deposits_cents: number;
  unmatched_deposits_usd: number;
  variance_cents: number;
  variance_usd: number;
  effective_fee_rate_pct: number;
  [extra: string]: unknown;
}

/**
 * Multi-Processor Payout ↔ Bank Settlement Reconciliation report (`payouts-1.0`,
 * POST /api/v1/seller/payouts).
 * Enforces exact integer-cent penny conservation (`reconciliation_conservation_verified`),
 * emits balanced CPA clearing-account double-entry journal tie-outs
 * (`clearing_journal_balanced === true`, `debits_cents === credits_cents`, `imbalance_cents === 0`),
 * and preserves verbatim `[payout:row]` / `[bank:row]` citations.
 */
export interface PayoutReconcileReport {
  schema_version: string;
  shop: string;
  status: "NO_DATA" | "RECONCILED" | "IN_TRANSIT_ONLY" | "DISCREPANCY_FOUND" | string;
  batch_count: number;
  deposit_count: number;
  total_order_count: number;
  matched_count: number;
  short_paid_count: number;
  over_paid_count: number;
  in_transit_count: number;
  unmatched_deposit_count: number;
  reserve_holdback_batch_count: number;
  total_gross_sales_cents: number;
  total_gross_sales_usd: number;
  total_refunds_cents: number;
  total_refunds_usd: number;
  total_processor_fees_cents: number;
  total_processor_fees_usd: number;
  total_chargebacks_cents: number;
  total_chargebacks_usd: number;
  total_shipping_labels_cents: number;
  total_shipping_labels_usd: number;
  total_reserve_held_cents: number;
  total_reserve_held_usd: number;
  total_reserve_released_cents: number;
  total_reserve_released_usd: number;
  total_reserve_net_held_cents: number;
  total_reserve_net_held_usd: number;
  total_expected_payout_cents: number;
  total_expected_payout_usd: number;
  matched_bank_deposited_cents: number;
  matched_bank_deposited_usd: number;
  unmatched_deposits_cents: number;
  unmatched_deposits_usd: number;
  total_bank_deposited_cents: number;
  total_bank_deposited_usd: number;
  total_in_transit_cents: number;
  total_in_transit_usd: number;
  short_paid_cents: number;
  short_paid_usd: number;
  over_paid_cents: number;
  over_paid_usd: number;
  net_variance_cents: number;
  net_variance_usd: number;
  reconciliation_rate_pct: number;
  effective_fee_rate_pct: number;
  /**
   * True iff exact integer-cent batch expected payouts, matched + unmatched bank
   * deposits, and net variance identities hold with 0c drift.
   */
  reconciliation_conservation_verified: boolean;
  /** True iff `clearing_journal.debits_cents === clearing_journal.credits_cents` (0c drift). */
  clearing_journal_balanced: boolean;
  /** Per-batch reconciliation rows with verbatim citations. */
  batches: PayoutBatchResult[];
  /** Orphaned bank deposits with no matching settlement batch. */
  unmatched_deposits: Array<Record<string, unknown>>;
  /** Per-processor settlement rollup summaries. */
  by_processor: PayoutProcessorSummary[];
  /** Deterministically prioritized payout/bank exception queue with verbatim citations. */
  exception_queue: PayoutExceptionItem[];
  /** Balanced CPA clearing-account double-entry journal tie-out (`debits === credits`). */
  clearing_journal: {
    balanced: boolean;
    debits_cents: number;
    credits_cents: number;
    debits_usd: number;
    credits_usd: number;
    total_debits_cents: number;
    total_credits_cents: number;
    total_debits_usd: number;
    total_credits_usd: number;
    imbalance_cents: number;
    entry_count: number;
    entries: LedgerEntry[];
    [extra: string]: unknown;
  };
  summary: string;
  format?: string;
  rendered?: string;
  deterministic: boolean;
  offline: boolean;
  free: boolean;
  [extra: string]: unknown;
}

/**
 * Prioritized open-dispute representment dossier item inside
 * `ChargebackShieldReport.representment_queue` (`chargeback-1.0`, citation verbatim).
 */
export interface ChargebackRepresentmentItem {
  event_id: string;
  /** Salted SHA-256 pseudonymized customer token (`cust_<12hex>`, zero raw PII). */
  customer_hash: string;
  sku: string;
  reason_code: string;
  dispute_status: "OPEN" | "WON" | "LOST" | string;
  principal_cents: number;
  principal_usd: number;
  fee_cents: number;
  fee_usd: number;
  recoverable_cents: number;
  recoverable_usd: number;
  has_avs_match: boolean;
  has_delivery_proof: boolean;
  win_probability_tier: "HIGH" | "MEDIUM" | "LOW" | string;
  evidence_checklist: string[];
  /** Verbatim [disputes:row] / [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Per-SKU defect, return, and chargeback loss attribution row inside
 * `ChargebackShieldReport.sku_defect_radar`.
 */
export interface SkuDefectRow {
  sku: string;
  status: "DEFECT_ALERT" | "WATCH" | "HEALTHY" | string;
  order_count: number;
  gross_sales_cents: number;
  gross_sales_usd: number;
  return_count: number;
  return_amount_cents: number;
  return_amount_usd: number;
  return_rate_pct: number;
  chargeback_count: number;
  chargeback_principal_cents: number;
  chargeback_principal_usd: number;
  chargeback_fee_cents: number;
  chargeback_fee_usd: number;
  total_chargeback_loss_cents: number;
  total_chargeback_loss_usd: number;
  combined_loss_cents: number;
  combined_loss_usd: number;
  top_reason_code: string;
  recommended_action: string;
  /** Verbatim [disputes:row] / [orders:row] citations — never stripped. */
  citations: string[];
  [extra: string]: unknown;
}

/**
 * Privacy-safe pseudonymized customer return-fraud / friendly-fraud risk row inside
 * `ChargebackShieldReport.flagged_customers` (`pii_redacted: true`).
 */
export interface CustomerRiskRow {
  /** Salted SHA-256 pseudonymized customer token (`cust_<12hex>`). */
  customer_hash: string;
  order_count: number;
  gross_sales_cents: number;
  gross_sales_usd: number;
  return_count: number;
  return_amount_cents: number;
  return_amount_usd: number;
  return_rate_pct: number;
  chargeback_count: number;
  chargeback_principal_cents: number;
  chargeback_principal_usd: number;
  chargeback_fee_cents: number;
  chargeback_fee_usd: number;
  total_loss_cents: number;
  total_loss_usd: number;
  risk_level: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW" | string;
  risk_flags: string[];
  recommended_action: string;
  /** Verbatim [orders:row] / [disputes:row] citations — never stripped. */
  citations: string[];
  [extra: string]: unknown;
}

/**
 * Visa VAMP (`0.65%` watch / `0.90%` breach) & Mastercard ECP (`1.00%` breach)
 * Chargeback & Return-Fraud Defense report (`chargeback-1.0`,
 * POST /api/v1/seller/chargebacks).
 * Enforces exact basis-point ratio tracking (`dispute_rate_bps`, `return_rate_bps`),
 * salted SHA-256 PII redaction (`pii_redacted === true`, `cust_<12hex>`), exact
 * combined-loss integer-cent conservation (`return_amount_cents +
 * chargeback_principal_cents + chargeback_fee_cents === total_combined_loss_cents`,
 * `loss_conservation_verified === true`), and verbatim evidence citations.
 */
export interface ChargebackShieldReport {
  schema_version: string;
  shop: string;
  overall_status:
    | "NO_DATA"
    | "HEALTHY"
    | "RETURN_ABUSE_ALERT"
    | "EARLY_WARNING"
    | "NETWORK_BREACH"
    | string;
  visa_vamp_status: "NO_DATA" | "COMPLIANT" | "EARLY_WARNING" | "BREACH" | "EXCESSIVE" | string;
  mastercard_ecp_status: "NO_DATA" | "COMPLIANT" | "BREACH" | "EXCESSIVE" | string;
  /** Canonical card-network thresholds in basis points (65 / 90 / 100 / 180 bps). */
  network_thresholds: {
    visa_early_warning_bps: number;
    visa_vamp_breach_bps: number;
    mastercard_ecp_breach_bps: number;
    excessive_breach_bps: number;
    [extra: string]: unknown;
  };
  total_orders: number;
  gross_sales_cents: number;
  gross_sales_usd: number;
  return_count: number;
  return_amount_cents: number;
  return_amount_usd: number;
  return_rate_bps: number;
  return_rate_pct: number;
  chargeback_count: number;
  open_chargeback_count: number;
  won_chargeback_count: number;
  lost_chargeback_count: number;
  dispute_fee_cents: number;
  dispute_fee_usd: number;
  chargeback_principal_cents: number;
  chargeback_principal_usd: number;
  chargeback_fee_cents: number;
  chargeback_fee_usd: number;
  total_chargeback_loss_cents: number;
  total_chargeback_loss_usd: number;
  total_combined_loss_cents: number;
  total_combined_loss_usd: number;
  /**
   * True iff `return_amount_cents + chargeback_principal_cents + chargeback_fee_cents
   * === total_combined_loss_cents` (exact 0c drift).
   */
  loss_conservation_verified: boolean;
  recoverable_open_cents: number;
  recoverable_open_usd: number;
  /** Exact integer basis points (`round_half_up(chargeback_count * 10000 / total_orders)`). */
  dispute_rate_bps: number;
  dispute_rate_pct: number;
  /** Exact non-negative dispute headroom before crossing Visa VAMP 90 bps breach. */
  disputes_until_visa_breach: number;
  /** Exact non-negative dispute headroom before crossing Mastercard ECP 100 bps breach. */
  disputes_until_mastercard_breach: number;
  flagged_customer_count: number;
  /** Salted SHA-256 pseudonymized repeat-returner / friendly-fraud customer risk rows. */
  flagged_customers: CustomerRiskRow[];
  defect_alert_sku_count: number;
  /** Per-SKU defect & combined-loss attribution radar with verbatim citations. */
  sku_defect_radar: SkuDefectRow[];
  /** Prioritized open-dispute representment queue with verbatim citations. */
  representment_queue: ChargebackRepresentmentItem[];
  /** Per-reason-code return & chargeback loss breakdown. */
  reason_code_breakdown: Array<Record<string, unknown>>;
  summary: string;
  /** Privacy-by-design guarantee: all raw emails/names/card PANs hashed/scrubbed. */
  pii_redacted: boolean;
  format?: string;
  rendered?: string;
  deterministic: boolean;
  offline: boolean;
  free: boolean;
  [extra: string]: unknown;
}

/**
 * Period GAAP multi-step Income Statement (`statements-1.0`, exact integer cents).
 * Enforces exact arithmetic:
 * `net_revenue_cents = gross_revenue_cents - returns_and_discounts_cents`,
 * `gross_profit_cents = net_revenue_cents - cogs_cents`,
 * `operating_income_cents = gross_profit_cents - total_opex_cents`,
 * `ebitda_cents = operating_income_cents + depreciation_cents`, and
 * `net_income_cents = pre_tax_income_cents - income_tax_expense_cents`.
 */
export interface IncomeStatement {
  gross_revenue_cents: number;
  gross_revenue_usd: number;
  returns_and_discounts_cents: number;
  returns_and_discounts_usd: number;
  net_revenue_cents: number;
  net_revenue_usd: number;
  cogs_cents: number;
  cogs_usd: number;
  gross_profit_cents: number;
  gross_profit_usd: number;
  fulfillment_shipping_cents: number;
  fulfillment_shipping_usd: number;
  marketing_ads_cents: number;
  marketing_ads_usd: number;
  payroll_and_ops_cents: number;
  payroll_and_ops_usd: number;
  software_and_rent_cents: number;
  software_and_rent_usd: number;
  depreciation_cents: number;
  depreciation_usd: number;
  operating_expenses?: {
    fulfillment_shipping_cents: number;
    fulfillment_shipping_usd: number;
    marketing_ads_cents: number;
    marketing_ads_usd: number;
    payroll_and_ops_cents: number;
    payroll_and_ops_usd: number;
    software_and_rent_cents: number;
    software_and_rent_usd: number;
    depreciation_cents: number;
    depreciation_usd: number;
    total_opex_cents: number;
    total_opex_usd: number;
    [extra: string]: unknown;
  };
  total_opex_cents: number;
  total_opex_usd: number;
  operating_income_cents: number;
  operating_income_usd: number;
  ebit_cents: number;
  ebit_usd: number;
  ebitda_cents: number;
  ebitda_usd: number;
  interest_expense_cents: number;
  interest_expense_usd: number;
  gain_loss_on_asset_sale_cents: number;
  gain_loss_on_asset_sale_usd: number;
  pre_tax_income_cents: number;
  pre_tax_income_usd: number;
  income_tax_rate_pct: number;
  effective_tax_rate_pct: number;
  income_tax_expense_cents: number;
  income_tax_expense_usd: number;
  net_income_cents: number;
  net_income_usd: number;
  [extra: string]: unknown;
}

/**
 * Comparative GAAP Balance Sheet (`statements-1.0`, exact integer cents).
 * Enforces exact accounting identity (`total_assets_cents === total_liabilities_cents + total_equity_cents`,
 * `imbalance_cents === 0`) and retained-earnings rollforward
 * (`opening_retained_earnings_cents + net_income_cents - owner_draws_cents === ending_retained_earnings_cents`).
 */
export interface BalanceSheet {
  cash_cents: number;
  cash_usd: number;
  accounts_receivable_cents: number;
  accounts_receivable_usd: number;
  inventory_cents: number;
  inventory_usd: number;
  prepaid_expenses_cents: number;
  prepaid_expenses_usd: number;
  total_current_assets_cents: number;
  total_current_assets_usd: number;
  net_ppe_cents: number;
  net_ppe_usd: number;
  total_non_current_assets_cents: number;
  total_non_current_assets_usd: number;
  total_assets_cents: number;
  total_assets_usd: number;
  accounts_payable_cents: number;
  accounts_payable_usd: number;
  accrued_liabilities_cents: number;
  accrued_liabilities_usd: number;
  tax_payable_cents: number;
  tax_payable_usd: number;
  total_current_liabilities_cents: number;
  total_current_liabilities_usd: number;
  long_term_debt_cents: number;
  long_term_debt_usd: number;
  total_non_current_liabilities_cents: number;
  total_non_current_liabilities_usd: number;
  total_liabilities_cents: number;
  total_liabilities_usd: number;
  contributed_capital_cents: number;
  contributed_capital_usd: number;
  retained_earnings_cents: number;
  retained_earnings_usd: number;
  total_equity_cents: number;
  total_equity_usd: number;
  total_liabilities_and_equity_cents: number;
  total_liabilities_and_equity_usd: number;
  imbalance_cents: number;
  balanced: boolean;
  /** Comparative opening Balance Sheet snapshot (exact integer cents). */
  opening?: Record<string, unknown>;
  /** Exact retained-earnings rollforward: `opening + net_income - owner_draws == ending`. */
  retained_earnings_rollforward: {
    opening_retained_earnings_cents: number;
    opening_retained_earnings_usd: number;
    net_income_cents: number;
    net_income_usd: number;
    owner_draws_cents: number;
    owner_draws_usd: number;
    ending_retained_earnings_cents: number;
    ending_retained_earnings_usd: number;
    [extra: string]: unknown;
  };
  /** Exact Net PP&E rollforward: `opening + capex - depreciation - disposal_nbv == ending`. */
  ppe_rollforward?: {
    opening_net_ppe_cents: number;
    opening_net_ppe_usd: number;
    capex_cents: number;
    capex_usd: number;
    depreciation_cents: number;
    depreciation_usd: number;
    asset_disposal_nbv_cents: number;
    asset_disposal_nbv_usd: number;
    ending_net_ppe_cents: number;
    ending_net_ppe_usd: number;
    [extra: string]: unknown;
  };
  [extra: string]: unknown;
}

/**
 * Indirect-method GAAP Statement of Cash Flows (`statements-1.0`, ASC 230, exact integer cents).
 * Enforces exact cash rollforward
 * (`beginning_cash_cents + operating_cash_flow_cents + investing_cash_flow_cents + financing_cash_flow_cents === ending_cash_cents`)
 * and exact cross-statement tie-out (`ending_cash_cents === balance_sheet.cash_cents`).
 */
export interface CashFlowStatement {
  net_income_cents: number;
  net_income_usd: number;
  depreciation_cents: number;
  depreciation_usd: number;
  depreciation_addback_cents: number;
  depreciation_addback_usd: number;
  gain_loss_on_asset_sale_adjustment_cents: number;
  gain_loss_on_asset_sale_adjustment_usd: number;
  delta_ar_cents: number;
  delta_ar_usd: number;
  delta_inventory_cents: number;
  delta_inventory_usd: number;
  delta_prepaids_cents: number;
  delta_prepaids_usd: number;
  delta_ap_cents: number;
  delta_ap_usd: number;
  delta_accrued_cents: number;
  delta_accrued_usd: number;
  delta_tax_payable_cents: number;
  delta_tax_payable_usd: number;
  net_working_capital_cash_impact_cents: number;
  net_working_capital_cash_impact_usd: number;
  operating_cash_flow_cents: number;
  operating_cash_flow_usd: number;
  capex_cents: number;
  capex_usd: number;
  capex_cash_flow_cents: number;
  capex_cash_flow_usd: number;
  asset_sale_proceeds_cents: number;
  asset_sale_proceeds_usd: number;
  investing_cash_flow_cents: number;
  investing_cash_flow_usd: number;
  debt_proceeds_cents: number;
  debt_proceeds_usd: number;
  debt_repayments_cents: number;
  debt_repayments_usd: number;
  debt_repayments_cash_flow_cents: number;
  debt_repayments_cash_flow_usd: number;
  equity_contributions_cents: number;
  equity_contributions_usd: number;
  owner_draws_cents: number;
  owner_draws_usd: number;
  owner_draws_cash_flow_cents: number;
  owner_draws_cash_flow_usd: number;
  financing_cash_flow_cents: number;
  financing_cash_flow_usd: number;
  net_change_in_cash_cents: number;
  net_change_in_cash_usd: number;
  beginning_cash_cents: number;
  beginning_cash_usd: number;
  ending_cash_cents: number;
  ending_cash_usd: number;
  free_cash_flow_cents: number;
  free_cash_flow_usd: number;
  cash_taxes_paid_cents?: number;
  cash_taxes_paid_usd?: number;
  interest_paid_cents?: number;
  interest_paid_usd?: number;
  [extra: string]: unknown;
}

/**
 * Lender underwriting, liquidity, leverage, and cash-conversion ratios derived
 * deterministically from the 3-statement pack (`statements-1.0`).
 * Zero/non-positive denominators safely return `null` (never `NaN`/`Infinity`).
 */
export interface FinancialRatios {
  gross_margin_pct: number | null;
  operating_margin_pct: number | null;
  ebitda_margin_pct: number | null;
  net_margin_pct: number | null;
  current_ratio: number | null;
  quick_ratio: number | null;
  debt_to_equity: number | null;
  long_term_debt_to_equity: number | null;
  working_capital_cents: number;
  working_capital_usd: number;
  return_on_equity_pct: number | null;
  interest_coverage_ratio: number | null;
  cash_conversion_pct: number | null;
  free_cash_flow_cents: number;
  free_cash_flow_usd: number;
  [extra: string]: unknown;
}

/**
 * GAAP 3-Statement Financial Package & SBA Lender Pack (`statements-1.0`,
 * POST /api/v1/seller/statements).
 * Enforces exact 4-way integer-cent mathematical tie-out (`0c` drift):
 * 1. `Assets == Liabilities + Equity` (`balance_sheet_balanced`)
 * 2. `Beginning RE + Net Income - Draws == Ending RE` (`retained_earnings_reconciled`)
 * 3. `Beginning Cash + OCF + ICF + FCF == Ending Cash` & `CF.Ending Cash == BS.Cash` (`cash_flow_reconciled`)
 * 4. All three statements + `Delta Assets == Delta Liabilities + Delta Equity` tied out (`three_statement_tied_out`)
 * Optionally emits a zero-CDN strict-CSP printable HTML lender pack (`html_report`).
 */
export interface FinancialStatementsReport {
  schema_version: string;
  shop: string;
  period_label: string;
  as_of_date: string;
  income_statement: IncomeStatement;
  balance_sheet: BalanceSheet;
  cash_flow_statement: CashFlowStatement;
  /** Structured 4-way GAAP tie-out proof table with exact cent imbalances (`0c`). */
  tie_out?: {
    opening_balance_sheet_imbalance_cents: number;
    opening_balance_sheet_balanced: boolean;
    balance_sheet_imbalance_cents: number;
    balance_sheet_balanced: boolean;
    retained_earnings_imbalance_cents: number;
    retained_earnings_reconciled: boolean;
    cash_flow_imbalance_cents: number;
    cash_flow_reconciled: boolean;
    delta_equation_imbalance_cents: number;
    ppe_rollforward_imbalance_cents?: number;
    debt_rollforward_imbalance_cents?: number;
    three_statement_tied_out: boolean;
    checks: Array<{
      id: string;
      label: string;
      formula: string;
      left_cents: number;
      right_cents: number;
      imbalance_cents: number;
      passed: boolean;
      [extra: string]: unknown;
    }>;
    [extra: string]: unknown;
  };
  /** True iff `balance_sheet.total_assets_cents === total_liabilities_cents + total_equity_cents` (0c drift). */
  balance_sheet_balanced: boolean;
  /** True iff `opening_retained_earnings_cents + net_income_cents - owner_draws_cents === ending_retained_earnings_cents`. */
  retained_earnings_reconciled: boolean;
  /** True iff `beginning_cash + OCF + ICF + FCF === ending_cash` AND `cf.ending_cash_cents === bs.cash_cents`. */
  cash_flow_reconciled: boolean;
  /** True iff all 4-way GAAP 3-statement tie-out checks pass with exact 0c residual. */
  three_statement_tied_out: boolean;
  ratios: FinancialRatios;
  /** Zero-CDN strict-CSP self-contained printable HTML lender pack when `include_html: true`. */
  html_report?: string | null;
  summary: string;
  format?: string;
  rendered?: string;
  deterministic: boolean;
  offline: boolean;
  free: boolean;
  [extra: string]: unknown;
}

/**
 * One positive-ROI inter-warehouse SKU transfer order inside
 * `WarehouseRebalanceReport.transfer_orders` (`rebalance-1.0`).
 * Every recommended transfer is strictly gated on positive unit contribution margin ROI
 * (`unit_margin_cents > unit_transfer_cost_cents`, `avoided_stockout_profit_cents > transfer_cost_cents`,
 * `net_roi_cents > 0`) and preserves verbatim `[inv:row]` source citations (`from_citation`, `to_citation`).
 */
export interface WarehouseTransferOrder {
  transfer_id: string;
  sku: string;
  sku_name: string;
  from_node: string;
  from_region: string;
  to_node: string;
  to_region: string;
  to_status: "CRITICAL_STOCKOUT" | "REORDER_NEEDED" | string;
  qty: number;
  unit_transfer_cost_cents: number;
  unit_transfer_cost_usd: number;
  unit_margin_cents: number;
  unit_margin_usd: number;
  transfer_cost_cents: number;
  transfer_cost_usd: number;
  avoided_stockout_profit_cents: number;
  avoided_stockout_profit_usd: number;
  net_roi_cents: number;
  net_roi_usd: number;
  roi_multiple: number | null;
  transit_days: number;
  lane_source: "explicit" | "default" | string;
  /** Verbatim donor `[inv:row]` citation — never stripped. */
  from_citation: string;
  /** Verbatim recipient `[inv:row]` citation — never stripped. */
  to_citation: string;
  [extra: string]: unknown;
}

/**
 * Per-warehouse node pre/post-rebalance inventory, cell-health counts, and transfer ROI
 * summary inside `WarehouseRebalanceReport.node_summaries` (`rebalance-1.0`).
 */
export interface WarehouseNodeSummary {
  node_id: string;
  region: string;
  sku_count: number;
  before_units: number;
  after_units: number;
  units_in: number;
  units_out: number;
  net_unit_change: number;
  critical_stockout_count: number;
  reorder_needed_count: number;
  healthy_count: number;
  excess_donor_count: number;
  after_critical_stockout_count: number;
  uncovered_deficit_units: number;
  transfer_in_cost_cents: number;
  transfer_in_cost_usd: number;
  avoided_profit_cents: number;
  avoided_profit_usd: number;
  [extra: string]: unknown;
}

/**
 * Multi-Warehouse Inventory Rebalancing & Statistical Safety-Stock report (`rebalance-1.0`,
 * POST /api/v1/seller/rebalance).
 * Uses exact `Decimal.sqrt()` statistical safety stock (`ceil(z * daily_std_dev * sqrt(lead_time_days))`),
 * strictly enforces exact unit conservation per SKU (`unit_conservation_verified === true`),
 * exact financial conservation (`financial_conservation_verified === true`),
 * gates every transfer order on positive contribution margin ROI
 * (`avoided_stockout_profit_cents > transfer_cost_cents`), and preserves verbatim `[inv:row]` citations.
 */
export interface WarehouseRebalanceReport {
  schema_version: string;
  shop: string;
  service_level: number;
  z_score: number;
  target_cover_days: number;
  min_donor_cover_days: number;
  default_lane_cost_cents: number;
  default_lane_cost_usd: number;
  node_count: number;
  sku_count: number;
  cell_count: number;
  critical_stockout_count: number;
  reorder_needed_count: number;
  healthy_count: number;
  excess_donor_count: number;
  after_critical_stockout_count: number;
  transfer_count: number;
  total_units_transferred: number;
  total_transfer_cost_cents: number;
  total_transfer_cost_usd: number;
  total_avoided_profit_cents: number;
  total_avoided_profit_usd: number;
  total_net_roi_cents: number;
  total_net_roi_usd: number;
  blended_roi_multiple: number | null;
  rejected_unprofitable_lanes_count: number;
  /** True iff every SKU conserves exact units (`before_total_units === after_total_units`, 0 units created/lost). */
  unit_conservation_verified: boolean;
  /** True iff transfer costs, avoided profits, and net ROI sum exactly with 0c drift. */
  financial_conservation_verified: boolean;
  /** Positive-ROI inter-warehouse SKU transfer orders with verbatim `[inv:row]` citations. */
  transfer_orders: WarehouseTransferOrder[];
  /** Per `(node_id, sku)` safety-stock, ROP, DOC & cell-health matrix. */
  cells?: Array<Record<string, unknown>>;
  /** Per-warehouse pre/post rebalance node summaries. */
  node_summaries: WarehouseNodeSummary[];
  /** Per-SKU unit conservation verification table (`delta_units === 0`, `conserved === true`). */
  sku_conservation: Array<{
    sku: string;
    sku_name?: string;
    before_total_units: number;
    after_total_units: number;
    units_transferred: number;
    delta_units: number;
    conserved: boolean;
    [extra: string]: unknown;
  }>;
  uncovered_deficit_units: number;
  status: "NO_DATA" | "REBALANCE_RECOMMENDED" | "BALANCED" | "STOCKOUT_UNCOVERED" | string;
  summary: string;
  format?: string;
  rendered?: string;
  deterministic: boolean;
  offline: boolean;
  free: boolean;
  [extra: string]: unknown;
}

/**
 * One standard B2B accounts-receivable aging bucket (`CURRENT`, `DAYS_1_30`,
 * `DAYS_31_60`, `DAYS_61_90`, `DAYS_OVER_90`) with exact integer-cent AR
 * balance and deterministic ASC 326 CECL expected credit loss allowance
 * (`ar_aging-1.0`).
 */
export interface ArAgingBucket {
  bucket: "CURRENT" | "DAYS_1_30" | "DAYS_31_60" | "DAYS_61_90" | "DAYS_OVER_90" | string;
  label: string;
  invoice_count: number;
  amount_cents: number;
  amount_usd: number;
  share_of_ar_pct: number;
  /** Deterministic ASC 326 CECL loss-rate percentage (`0.5 / 2.0 / 8.0 / 25.0 / 65.0`). */
  cecl_rate_pct: number;
  cecl_allowance_cents: number;
  cecl_allowance_usd: number;
  net_realizable_cents: number;
  net_realizable_usd: number;
  [extra: string]: unknown;
}

/**
 * Per-account B2B wholesale AR aging breakdown, credit-limit utilization, hard
 * credit-shield hold gate, and bucket rollup inside `ArAgingReport.accounts`
 * (`ar_aging-1.0`).
 */
export interface ArAccountRiskRow {
  account_id: string;
  account_name: string;
  terms: string;
  status: "CREDIT_HOLD" | "OVER_LIMIT" | "PAST_DUE_STOP" | "WATCH" | "HEALTHY" | string;
  /** True iff hard credit-limit breach, 61-90d/90+d delinquency, or manual hold blocks shipment. */
  credit_shield_hold: boolean;
  manual_credit_hold: boolean;
  credit_limit_cents: number;
  credit_limit_usd: number;
  open_ar_cents: number;
  open_ar_usd: number;
  available_credit_cents: number;
  available_credit_usd: number;
  over_limit_cents: number;
  over_limit_usd: number;
  credit_utilization_pct: number | null;
  current_ar_cents: number;
  current_ar_usd: number;
  past_due_cents: number;
  past_due_usd: number;
  open_invoice_count: number;
  paid_invoice_count: number;
  max_days_past_due: number;
  /** Exact per-account 5-bucket integer-cent breakdown (`sum === open_ar_cents`). */
  aging_buckets_cents: {
    CURRENT: number;
    DAYS_1_30: number;
    DAYS_31_60: number;
    DAYS_61_90: number;
    DAYS_OVER_90: number;
    [bucket: string]: number;
  };
  hold_reason: string | null;
  recommended_action: string;
  [extra: string]: unknown;
}

/**
 * Prioritized B2B wholesale AR collection / credit-hold action item inside
 * `ArAgingReport.collections_queue` (`ar_aging-1.0`, verbatim `[ar:row]` citation preserved).
 */
export interface ArCollectionAction {
  priority: number;
  invoice_id: string;
  account_id: string;
  account_name: string;
  account_status: "CREDIT_HOLD" | "OVER_LIMIT" | "PAST_DUE_STOP" | "WATCH" | "HEALTHY" | string;
  issue_date: string;
  due_date: string;
  terms: string;
  days_past_due: number;
  aging_bucket: "CURRENT" | "DAYS_1_30" | "DAYS_31_60" | "DAYS_61_90" | "DAYS_OVER_90" | string;
  stage: "FINAL_DEMAND_HOLD" | "FIRM_NOTICE" | "FRIENDLY_REMINDER" | string;
  open_cents: number;
  open_usd: number;
  draft_action: string;
  /** Verbatim [ar:row] / [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * B2B Wholesale AR Aging & ASC 326 CECL Credit-Risk Monitor report (`ar_aging-1.0`,
 * POST /api/v1/seller/ar-aging).
 * Enforces exact integer-cent bucket & account AR conservation
 * (`ar_conservation_verified === true`), deterministic aging-tier ASC 326 CECL
 * allowance conservation (`allowance_conservation_verified === true`,
 * `net_realizable_ar_cents === total_open_ar_cents - bad_debt_allowance_cents`),
 * hard credit-limit hold enforcement (`credit_shield_hold`, `blocked_account_count`),
 * 2/10 NET 30 early-pay APR benchmarking (`36.73%`), and verbatim `[ar:row]` citations.
 */
export interface ArAgingReport {
  schema_version: string;
  shop: string;
  as_of_date: string;
  status: "NO_DATA" | "HEALTHY" | "WATCH" | "CREDIT_RISK_ALERT" | "CREDIT_HOLD_REQUIRED" | string;
  period_days: number;
  period_credit_sales_cents: number;
  period_credit_sales_usd: number;
  account_count: number;
  total_invoice_count: number;
  open_invoice_count: number;
  paid_invoice_count: number;
  past_due_invoice_count: number;
  total_open_ar_cents: number;
  total_open_ar_usd: number;
  current_ar_cents: number;
  current_ar_usd: number;
  past_due_cents: number;
  past_due_usd: number;
  past_due_pct: number;
  bad_debt_allowance_cents: number;
  bad_debt_allowance_usd: number;
  effective_cecl_rate_pct: number;
  net_realizable_ar_cents: number;
  net_realizable_ar_usd: number;
  dso_days: number | null;
  weighted_avg_days_past_due: number;
  /** Exact implied annualized APR of 2/10 NET 30 early-pay terms (`36.73%`). */
  early_pay_2_10_net_30_apr_pct: number;
  wholesale_terms_benchmark_note?: string;
  credit_hold_count: number;
  over_limit_count: number;
  past_due_stop_count: number;
  watch_count: number;
  healthy_count: number;
  blocked_account_count: number;
  /** True iff exact integer-cent bucket sum === account sum === total_open_ar_cents (0c drift). */
  ar_conservation_verified: boolean;
  /**
   * True iff exact integer-cent bucket CECL allowance sum === bad_debt_allowance_cents
   * AND net_realizable_ar_cents === total_open_ar_cents - bad_debt_allowance_cents (0c drift).
   */
  allowance_conservation_verified: boolean;
  /** Exact 5-tier AR aging & ASC 326 CECL reserve schedule (`CURRENT` .. `DAYS_OVER_90`). */
  buckets: ArAgingBucket[];
  /** Per-account B2B wholesale credit exposure, utilization, and credit-shield hold status. */
  accounts: ArAccountRiskRow[];
  /** Blocked wholesale accounts (`CREDIT_HOLD` / `OVER_LIMIT` / `PAST_DUE_STOP`). */
  credit_holds: Array<Record<string, unknown>>;
  /** Audited invoice ledger rows with verbatim `[ar:row]` citations. */
  invoices?: Array<Record<string, unknown>>;
  /** Deterministically prioritized B2B collection & credit-hold queue with verbatim citations. */
  collections_queue: ArCollectionAction[];
  summary: string;
  format?: string;
  rendered?: string;
  deterministic: boolean;
  offline: boolean;
  free: boolean;
  [extra: string]: unknown;
}

/**
 * Per-code promo, coupon & discount-stacking margin audit row inside
 * `PromoAuditReport.by_code` (`promo-1.0`).
 * Multi-code stacked order discounts and profits are apportioned via exact
 * rational Hamilton Largest-Remainder (`discount_conservation_residual_cents === 0`,
 * `profit_conservation_residual_cents === 0`) with verbatim `[orders:row]` citations.
 */
export interface PromoCodeAuditRow {
  code: string;
  verdict:
    | "NEGATIVE_MARGIN_BLEED"
    | "LEAKED_CODE_SPIKE"
    | "STACKING_ABUSE"
    | "BELOW_MARGIN_FLOOR"
    | "HEALTHY_GROWTH"
    | string;
  flags: string[];
  /** True iff code is tagged as restricted (VIP / staff / internal). */
  is_restricted: boolean;
  order_count: number;
  stacked_order_count: number;
  negative_margin_order_count: number;
  cap_breach_order_count: number;
  gross_price_cents: number;
  gross_price_usd: number;
  /** Hamilton Largest-Remainder apportioned discount attributable to this code (cents). */
  discount_cents: number;
  discount_usd: number;
  net_revenue_cents: number;
  net_revenue_usd: number;
  /** Hamilton Largest-Remainder apportioned post-promo net profit (cents). */
  net_profit_cents: number;
  net_profit_usd: number;
  excess_discount_cents: number;
  excess_discount_usd: number;
  negative_margin_bleed_cents: number;
  negative_margin_bleed_usd: number;
  recoverable_savings_cents: number;
  recoverable_savings_usd: number;
  effective_discount_pct: number;
  net_margin_pct: number;
  stacked_with: string[];
  order_ids: string[];
  /** Verbatim [orders:row] / [file:line] citations — never stripped. */
  citations: string[];
  /** Primary verbatim [orders:row] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Deterministically prioritized promo governance & margin-recovery action item inside
 * `PromoAuditReport.action_queue` (`promo-1.0`, verbatim citations preserved).
 */
export interface PromoActionItem {
  priority: number;
  action_type: "REVOKE_LEAKED_CODE" | "DISABLE_STACKING" | "CAP_DISCOUNT" | string;
  code: string;
  codes: string[];
  verdict:
    | "NEGATIVE_MARGIN_BLEED"
    | "LEAKED_CODE_SPIKE"
    | "STACKING_ABUSE"
    | "BELOW_MARGIN_FLOOR"
    | "HEALTHY_GROWTH"
    | string;
  affected_order_count: number;
  affected_order_ids: string[];
  period_savings_cents: number;
  period_savings_usd: number;
  projected_30d_savings_cents: number;
  projected_30d_savings_usd: number;
  recommended_action: string;
  /** Verbatim [orders:row] citations — never stripped. */
  citations: string[];
  /** Primary verbatim [orders:row] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Promo, Coupon & Discount-Stacking Margin Auditor report (`promo-1.0`,
 * POST /api/v1/seller/promo-audit).
 * Uses exact rational Hamilton Largest-Remainder apportionment across stacked
 * promo codes (`discount_conservation_verified === true`,
 * `discount_conservation_residual_cents === 0`) and exact integer-cent post-promo
 * profit conservation (`profit_conservation_verified === true`,
 * `profit_conservation_residual_cents === 0`) to surface negative-margin bleed,
 * checkout stacking abuse, and leaked VIP/staff codes with verbatim `[orders:row]` citations.
 */
export interface PromoAuditReport {
  schema_version: string;
  shop: string;
  status: "NO_DATA" | "HEALTHY" | "MARGIN_WATCH" | "MARGIN_BLEED_ALERT" | string;
  period_days: number;
  max_discount_cap_pct: number;
  min_margin_floor_pct: number;
  leak_usage_threshold: number;
  parameters?: Record<string, unknown>;
  total_orders: number;
  promo_order_count: number;
  full_price_order_count: number;
  stacked_order_count: number;
  negative_margin_order_count: number;
  cap_breach_order_count: number;
  promo_penetration_pct: number;
  total_gross_price_cents: number;
  total_gross_price_usd: number;
  total_discount_cents: number;
  total_discount_usd: number;
  total_promo_discount_cents: number;
  total_promo_discount_usd: number;
  total_net_revenue_cents: number;
  total_net_revenue_usd: number;
  total_cogs_cents: number;
  total_cogs_usd: number;
  total_shipping_cents: number;
  total_shipping_usd: number;
  total_fee_cents: number;
  total_fee_usd: number;
  total_net_profit_cents: number;
  total_net_profit_usd: number;
  effective_promo_discount_pct: number;
  blended_discount_pct: number;
  blended_net_margin_pct: number;
  full_price_net_margin_pct: number | null;
  promo_net_margin_pct: number | null;
  negative_margin_bleed_cents: number;
  negative_margin_bleed_usd: number;
  excess_discount_above_cap_cents: number;
  excess_discount_above_cap_usd: number;
  recoverable_period_savings_cents: number;
  recoverable_period_savings_usd: number;
  projected_30d_margin_saved_cents: number;
  projected_30d_margin_saved_usd: number;
  /** True iff Hamilton Largest-Remainder apportioned code discounts sum exactly to total_promo_discount_cents (0c drift). */
  discount_conservation_verified: boolean;
  /** Exact Hamilton discount apportionment residual in integer cents (strictly 0). */
  discount_conservation_residual_cents: number;
  /**
   * True iff exact integer-cent P&L identity
   * `total_gross_price_cents - total_discount_cents - total_cogs_cents - total_shipping_cents - total_fee_cents === total_net_profit_cents`
   * and per-code apportioned profit conservation hold with 0c drift.
   */
  profit_conservation_verified: boolean;
  /** Exact post-promo profit conservation residual in integer cents (strictly 0). */
  profit_conservation_residual_cents: number;
  /** Verdict-level rollup summaries. */
  by_verdict?: Record<string, Record<string, unknown>>;
  /** Per-code promo attribution, margin-bleed, and leak audit rows. */
  by_code: PromoCodeAuditRow[];
  /** Multi-code stacked checkout combination summaries. */
  stacked_combinations: Array<Record<string, unknown>>;
  /** Audited order-level ledger rows with per-order Hamilton `code_apportionment` splits. */
  audited_orders?: Array<Record<string, unknown>>;
  /** Deterministically prioritized remediation queue with verbatim citations. */
  action_queue: PromoActionItem[];
  summary: string;
  format?: string;
  rendered?: string;
  deterministic: boolean;
  offline: boolean;
  free: boolean;
  [extra: string]: unknown;
}

/**
 * Single FP&A operating P&L budget-vs-actuals variance row inside
 * `BudgetVarianceReport.lines` (`budget-1.0`).
 * Exact integer-cent accounting (`raw_variance_cents === ytd_actual_cents - ytd_budget_cents`;
 * profit-impact sign via `net_income_impact_cents`, full-year reforecast roll-up,
 * verbatim `[bva:row]` citation preserved).
 */
export interface BudgetLineVariance {
  line_id: string;
  name: string;
  kind: "REVENUE" | "EXPENSE" | string;
  category: "REVENUE" | "COGS" | "OPEX" | "BELOW_LINE" | string;
  ytd_budget_cents: number;
  ytd_budget_usd: number;
  ytd_actual_cents: number;
  ytd_actual_usd: number;
  remaining_budget_cents: number;
  remaining_budget_usd: number;
  /** Raw variance (`ytd_actual_cents - ytd_budget_cents`). */
  raw_variance_cents: number;
  raw_variance_usd: number;
  /** Variance percentage (`null` when `ytd_budget_cents === 0`, never `NaN`/`Infinity`). */
  variance_pct: number | null;
  /** Signed Net Income impact (`+raw` for REVENUE, `-raw` for EXPENSE). */
  net_income_impact_cents: number;
  net_income_impact_usd: number;
  direction: "FAVORABLE" | "UNFAVORABLE" | "ON_BUDGET" | string;
  /** Exact full-year budget (`ytd_budget_cents + remaining_budget_cents`). */
  full_year_budget_cents: number;
  full_year_budget_usd: number;
  /** Exact full-year reforecast (`ytd_actual_cents + remaining_budget_cents`). */
  full_year_reforecast_cents: number;
  full_year_reforecast_usd: number;
  is_material: boolean;
  /** Verbatim [bva:row] / [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Per-SKU exact integer-cent Price / Volume revenue decomposition row
 * inside `BudgetVarianceReport.sku_pv` (`budget-1.0`).
 * Satisfies exact algebraic closure with `0c` drift:
 * `volume_variance_cents + price_variance_cents === total_variance_cents === actual_rev_cents - budget_rev_cents`.
 */
export interface SkuPriceVolumeRow {
  sku: string;
  name: string;
  budget_units: number;
  actual_units: number;
  unit_variance: number;
  budget_price_cents: number;
  budget_price_usd: number;
  actual_price_cents: number;
  actual_price_usd: number;
  price_delta_cents: number;
  price_delta_usd: number;
  budget_rev_cents: number;
  budget_rev_usd: number;
  actual_rev_cents: number;
  actual_rev_usd: number;
  /** `(actual_units - budget_units) * budget_price_cents`. */
  volume_variance_cents: number;
  volume_variance_usd: number;
  volume_direction: "FAVORABLE" | "UNFAVORABLE" | "ON_BUDGET" | string;
  /** `(actual_price_cents - budget_price_cents) * actual_units`. */
  price_variance_cents: number;
  price_variance_usd: number;
  price_direction: "FAVORABLE" | "UNFAVORABLE" | "ON_BUDGET" | string;
  /** Exact total SKU revenue variance (`actual_rev_cents - budget_rev_cents`). */
  total_variance_cents: number;
  total_variance_usd: number;
  total_variance_pct: number | null;
  direction: "FAVORABLE" | "UNFAVORABLE" | "ON_BUDGET" | string;
  /** Verbatim [pv:row] / [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * FP&A Operating Budget-vs-Actuals, Price/Volume Decomposition & Rolling
 * Full-Year Reforecast report (`budget-1.0`, POST /api/v1/seller/budget-variance).
 * Enforces exact 3-way integer-cent conservation (`0c` drift):
 * 1. `variance_conservation_verified` — `sum(line.net_income_impact_cents) === net_income_variance_cents`
 * 2. `pv_conservation_verified` — `total_volume_variance_cents + total_price_variance_cents === total_sku_pv_variance_cents`
 * 3. `reforecast_conservation_verified` — `ytd_actual_net_income_cents + remaining_budget_net_income_cents === full_year_reforecast_net_income_cents`
 */
export interface BudgetVarianceReport {
  schema_version: string;
  shop: string;
  fiscal_year: number;
  period_label: string;
  completed_months: number;
  material_threshold_pct: number;
  status: "NO_DATA" | "BEATING_PLAN" | "ON_PLAN" | "BUDGET_OVERRUN_ALERT" | string;
  line_count: number;
  sku_count: number;
  material_driver_count: number;
  favorable_line_count: number;
  unfavorable_line_count: number;
  on_budget_line_count: number;
  ytd_budget_revenue_cents: number;
  ytd_budget_revenue_usd: number;
  ytd_actual_revenue_cents: number;
  ytd_actual_revenue_usd: number;
  ytd_revenue_variance_cents: number;
  ytd_revenue_variance_usd: number;
  ytd_revenue_variance_pct: number | null;
  ytd_budget_expense_cents: number;
  ytd_budget_expense_usd: number;
  ytd_actual_expense_cents: number;
  ytd_actual_expense_usd: number;
  ytd_expense_variance_cents: number;
  ytd_expense_variance_usd: number;
  ytd_expense_variance_pct: number | null;
  ytd_budget_net_income_cents: number;
  ytd_budget_net_income_usd: number;
  ytd_actual_net_income_cents: number;
  ytd_actual_net_income_usd: number;
  net_income_variance_cents: number;
  net_income_variance_usd: number;
  net_income_variance_pct: number | null;
  ytd_budget_net_margin_pct: number | null;
  ytd_actual_net_margin_pct: number | null;
  ytd_net_margin_variance_pp: number | null;
  remaining_budget_revenue_cents: number;
  remaining_budget_revenue_usd: number;
  remaining_budget_expense_cents: number;
  remaining_budget_expense_usd: number;
  remaining_budget_net_income_cents: number;
  remaining_budget_net_income_usd: number;
  full_year_budget_revenue_cents: number;
  full_year_budget_revenue_usd: number;
  full_year_reforecast_revenue_cents: number;
  full_year_reforecast_revenue_usd: number;
  full_year_budget_expense_cents: number;
  full_year_budget_expense_usd: number;
  full_year_reforecast_expense_cents: number;
  full_year_reforecast_expense_usd: number;
  full_year_budget_net_income_cents: number;
  full_year_budget_net_income_usd: number;
  full_year_reforecast_net_income_cents: number;
  full_year_reforecast_net_income_usd: number;
  total_sku_budget_rev_cents: number;
  total_sku_budget_rev_usd: number;
  total_sku_actual_rev_cents: number;
  total_sku_actual_rev_usd: number;
  total_volume_variance_cents: number;
  total_volume_variance_usd: number;
  total_price_variance_cents: number;
  total_price_variance_usd: number;
  total_sku_pv_variance_cents: number;
  total_sku_pv_variance_usd: number;
  /** True iff `sum(line.net_income_impact_cents) === net_income_variance_cents` (0c drift). */
  variance_conservation_verified: boolean;
  /** True iff `total_volume_variance_cents + total_price_variance_cents === total_sku_pv_variance_cents` per SKU & in total (0c drift). */
  pv_conservation_verified: boolean;
  /** True iff `ytd_actual + remaining_budget === full_year_reforecast` and `reforecast_ni - full_year_budget_ni === net_income_variance_cents` (0c drift). */
  reforecast_conservation_verified: boolean;
  /** Operating P&L budget-vs-actuals variance rows with verbatim `[bva:row]` citations. */
  lines: BudgetLineVariance[];
  /** Category rollup summaries (`REVENUE`, `COGS`, `OPEX`, `BELOW_LINE`). */
  category_summary?: Array<Record<string, unknown>>;
  /** Structured full-year Net Income reforecast bridge. */
  reforecast_bridge?: Record<string, unknown>;
  /** Per-SKU Price / Volume revenue variance decomposition rows with verbatim `[pv:row]` citations. */
  sku_pv: SkuPriceVolumeRow[];
  /** Ranked material variance drivers with CFO recommendations & verbatim `[bva:row]` citations. */
  material_drivers?: Array<Record<string, unknown>>;
  summary: string;
  format?: string;
  rendered?: string;
  deterministic: boolean;
  offline: boolean;
  free: boolean;
  [extra: string]: unknown;
}

/**
 * Per-supplier OTIF, fill-rate, quality defect, unit cost-creep audit, and
 * 100-point weighted composite score row inside `SupplierScorecardReport.suppliers`
 * (`supplier-1.0`).
 * Enforces exact 100-pt component conservation
 * (`otif_pts + fill_rate_pts + quality_pts + cost_discipline_pts === score`, max `35+20+25+20=100`)
 * and exact integer-cent spend/creep/recoverable conservation
 * (`total_actual_spend_cents - total_contract_spend_cents === net_cost_creep_cents`,
 * `total_overcharge_cents + total_defect_loss_cents === recoverable_cents`).
 */
export interface SupplierScoreRow {
  supplier_id: string;
  supplier_name: string;
  po_count: number;
  skus: string[];
  on_time_po_count: number;
  in_full_po_count: number;
  otif_po_count: number;
  on_time_pct: number;
  in_full_pct: number;
  otif_pct: number;
  total_ordered_qty: number;
  total_received_qty: number;
  total_short_qty: number;
  total_defect_qty: number;
  fill_rate_pct: number;
  defect_rate_pct: number;
  avg_promised_lead_days: number;
  avg_actual_lead_days: number;
  avg_lead_variance_days: number;
  total_contract_spend_cents: number;
  total_contract_spend_usd: number;
  total_actual_spend_cents: number;
  total_actual_spend_usd: number;
  /** Exact net unit cost creep (`total_actual_spend_cents - total_contract_spend_cents`). */
  net_cost_creep_cents: number;
  net_cost_creep_usd: number;
  cost_creep_bps: number;
  cost_creep_pct: number;
  total_overcharge_cents: number;
  total_overcharge_usd: number;
  total_savings_cents: number;
  total_savings_usd: number;
  /** Exact dollar loss from defective units (`sum(defect_qty * actual_unit_cost_cents)`). */
  total_defect_loss_cents: number;
  total_defect_loss_usd: number;
  /** Exact recoverable claim (`total_overcharge_cents + total_defect_loss_cents`). */
  recoverable_cents: number;
  recoverable_usd: number;
  /** OTIF sub-score (`0..35` integer pts). */
  otif_pts: number;
  /** Fill-rate sub-score (`0..20` integer pts). */
  fill_rate_pts: number;
  /** Quality / defect-free sub-score (`0..25` integer pts). */
  quality_pts: number;
  /** Cost-discipline / anti-creep sub-score (`0..20` integer pts). */
  cost_discipline_pts: number;
  /** Structured component point map (`sum === score`). */
  component_pts: {
    otif: number;
    fill_rate: number;
    quality: number;
    cost_discipline: number;
    [pillar: string]: number;
  };
  /** Exact integer composite score (`0..100`). */
  score: number;
  grade: "A" | "B" | "C" | "D" | "F" | string;
  verdict:
    | "DUAL_SOURCE_URGENT"
    | "NEGOTIATE_REBATE"
    | "AUDIT_QUALITY"
    | "MONITOR"
    | "PREFERRED_PARTNER"
    | string;
  flags: string[];
  po_ids: string[];
  /** Verbatim [po:row] / [file:line] citations — never stripped. */
  citations: string[];
  /** Primary verbatim [po:row] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Prioritized vendor rebate negotiation, quality CAPA audit, or urgent
 * dual-sourcing action item inside `SupplierScorecardReport.action_queue`
 * (`supplier-1.0`, verbatim `[po:row]` citations preserved).
 */
export interface SupplierActionItem {
  priority: number;
  action_type:
    | "DUAL_SOURCE_URGENT"
    | "NEGOTIATE_REBATE"
    | "AUDIT_QUALITY"
    | "MONITOR"
    | "PREFERRED_PARTNER"
    | string;
  verdict:
    | "DUAL_SOURCE_URGENT"
    | "NEGOTIATE_REBATE"
    | "AUDIT_QUALITY"
    | "MONITOR"
    | "PREFERRED_PARTNER"
    | string;
  flags: string[];
  supplier_id: string;
  supplier_name: string;
  score: number;
  grade: "A" | "B" | "C" | "D" | "F" | string;
  overcharge_cents: number;
  overcharge_usd: number;
  defect_loss_cents: number;
  defect_loss_usd: number;
  recoverable_cents: number;
  recoverable_usd: number;
  affected_po_count: number;
  affected_po_ids: string[];
  recommended_action: string;
  /** Verbatim [po:row] citations — never stripped. */
  citations: string[];
  /** Primary verbatim [po:row] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Supplier OTIF Performance Scorecard & Unit Cost-Creep Auditor report
 * (`supplier-1.0`, POST /api/v1/seller/suppliers).
 * Enforces exact 100-point component score conservation
 * (`score_conservation_verified === true`: `35 + 20 + 25 + 20 = 100`) and
 * exact integer-cent unit cost-creep & defect-loss conservation
 * (`creep_conservation_verified === true`, `creep_conservation_residual_cents === 0`),
 * preserving verbatim `[po:row]` citations.
 */
export interface SupplierScorecardReport {
  schema_version: string;
  shop: string;
  status: "NO_DATA" | "SUPPLY_RISK_ALERT" | "COST_CREEP_ALERT" | "HEALTHY" | string;
  creep_alert_bps: number;
  otif_floor_pct: number;
  defect_ceiling_pct: number;
  score_weights: {
    otif: number;
    fill_rate: number;
    quality: number;
    cost_discipline: number;
    [pillar: string]: number;
  };
  parameters?: Record<string, unknown>;
  po_count: number;
  supplier_count: number;
  on_time_po_count: number;
  in_full_po_count: number;
  otif_po_count: number;
  portfolio_on_time_pct: number;
  portfolio_in_full_pct: number;
  portfolio_otif_pct: number;
  total_ordered_qty: number;
  total_received_qty: number;
  total_short_qty: number;
  total_defect_qty: number;
  portfolio_fill_rate_pct: number;
  portfolio_defect_rate_pct: number;
  avg_supplier_score: number;
  total_contract_spend_cents: number;
  total_contract_spend_usd: number;
  total_actual_spend_cents: number;
  total_actual_spend_usd: number;
  total_net_cost_creep_cents: number;
  total_net_cost_creep_usd: number;
  portfolio_cost_creep_bps: number;
  portfolio_cost_creep_pct: number;
  total_overcharge_cents: number;
  total_overcharge_usd: number;
  total_savings_cents: number;
  total_savings_usd: number;
  total_defect_loss_cents: number;
  total_defect_loss_usd: number;
  total_recoverable_cents: number;
  total_recoverable_usd: number;
  /** True iff per-supplier contract/actual spend, net cost creep, overcharges, defect losses & recoverable sums conserve with 0c drift. */
  creep_conservation_verified: boolean;
  /** Exact integer-cent conservation residual across supplier spend & creep roll-ups (strictly 0). */
  creep_conservation_residual_cents: number;
  /** True iff every supplier's `otif_pts + fill_rate_pts + quality_pts + cost_discipline_pts === score` within `[0, 100]` and weights sum to `100`. */
  score_conservation_verified: boolean;
  /** Per-supplier OTIF, fill-rate, quality, cost-creep & 100-pt scorecard rows. */
  suppliers: SupplierScoreRow[];
  /** Verdict-level supplier spend & recoverable summaries. */
  by_verdict?: Record<string, Record<string, unknown>>;
  /** Letter-grade histogram (`A`..`F`). */
  by_grade?: Record<string, number>;
  /** Audited purchase-order receipt rows with verbatim `[po:row]` citations. */
  audited_pos?: Array<Record<string, unknown>>;
  /** Deterministically prioritized vendor remediation & credit-recovery queue. */
  action_queue: SupplierActionItem[];
  summary: string;
  format?: string;
  rendered?: string;
  deterministic: boolean;
  offline: boolean;
  free: boolean;
  [extra: string]: unknown;
}

/**
 * Per-employee fully-loaded payroll burden, statutory wage-cap employer tax
 * (`$168,600` FICA Social Security OASDI / `$7,000` FUTA+SUTA), and continuous
 * marginal-bracket sales commission row inside `PayrollBurdenReport.employees`
 * (`payroll-1.0`).
 * Exact integer-cent conservation (`0c` drift):
 * - `net_commissionable_sales_cents === max(0, gross_sales_cents - refund_clawback_cents)`
 * - `clawback_saved_commission_cents === gross_commission_cents - net_commission_cents`
 * - `base_pay_cents + overtime_pay_cents + net_commission_cents === gross_pay_cents`
 * - `fica_ss_cents + fica_medicare_cents + futa_suta_cents + workers_comp_cents === employer_taxes_cents`
 * - `employer_taxes_cents + benefits_match_cents === employer_burden_cents`
 * - `gross_pay_cents + employer_burden_cents === fully_loaded_cents`
 */
export interface EmployeePayrollRow {
  employee_id: string;
  name: string;
  role: string;
  department: string;
  fte: number;
  is_direct_labor: boolean;
  base_pay_cents: number;
  base_pay_usd: number;
  overtime_pay_cents: number;
  overtime_pay_usd: number;
  gross_sales_cents: number;
  gross_sales_usd: number;
  refund_clawback_cents: number;
  refund_clawback_usd: number;
  net_commissionable_sales_cents: number;
  net_commissionable_sales_usd: number;
  gross_commission_cents: number;
  gross_commission_usd: number;
  /** Continuous piecewise marginal-bracket net commission after refund clawback (zero cliff jumps). */
  net_commission_cents: number;
  net_commission_usd: number;
  clawback_saved_commission_cents: number;
  clawback_saved_commission_usd: number;
  effective_commission_rate_pct: number;
  /** Per-tier marginal commission breakdown (`$0-$25k @ 5%`, `$25k-$75k @ 8%`, `$75k+ @ 12%`). */
  commission_brackets: Array<Record<string, unknown>>;
  gross_pay_cents: number;
  gross_pay_usd: number;
  /** Cumulative YTD wages prior to this pay period (cents). */
  ytd_wages_prior_cents: number;
  ytd_wages_prior_usd: number;
  /** Cumulative YTD wages after this pay period (`ytd_wages_prior_cents + gross_pay_cents`). */
  ytd_wages_after_cents: number;
  ytd_wages_after_usd: number;
  /** Portion of current gross pay below the `$168,600` Social Security OASDI wage cap (cents). */
  fica_ss_taxable_cents: number;
  fica_ss_taxable_usd: number;
  fica_ss_cents: number;
  fica_ss_usd: number;
  fica_ss_capped: boolean;
  /** Uncapped `1.45%` employer FICA Medicare tax (cents). */
  fica_medicare_cents: number;
  fica_medicare_usd: number;
  /** Portion of current gross pay below the `$7,000` FUTA+SUTA wage cap (cents). */
  futa_suta_taxable_cents: number;
  futa_suta_taxable_usd: number;
  futa_suta_cents: number;
  futa_suta_usd: number;
  futa_suta_capped: boolean;
  /** Employer Workers' Compensation (`1.2%` default on gross pay, cents). */
  workers_comp_cents: number;
  workers_comp_usd: number;
  employer_taxes_cents: number;
  employer_taxes_usd: number;
  benefits_match_cents: number;
  benefits_match_usd: number;
  employer_burden_cents: number;
  employer_burden_usd: number;
  effective_burden_pct: number;
  fully_loaded_cents: number;
  fully_loaded_usd: number;
  /** Verbatim [payroll:row] / [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Employer Payroll Burden, Marginal-Bracket Commissions & Balanced Accrual
 * Journal report (`payroll-1.0`, POST /api/v1/seller/payroll).
 * Enforces exact integer-cent wage-cap tax math (`$168,600` SS / `$7,000` FUTA),
 * continuous marginal-bracket commissions with refund clawback (no cliff jumps),
 * exact `0c` conservation (`payroll_conservation_verified`), and balanced
 * double-entry payroll accrual journals (`journal_balanced`, `debits_cents === credits_cents`).
 */
export interface PayrollBurdenReport {
  schema_version: string;
  shop: string;
  period_label: string;
  status: "NO_DATA" | "LABOR_RATIO_ALERT" | "WATCH" | "HEALTHY" | string;
  employee_count: number;
  direct_labor_headcount: number;
  total_fte: number;
  direct_labor_fte: number;
  net_revenue_cents: number;
  net_revenue_usd: number;
  gross_profit_cents: number;
  gross_profit_usd: number;
  total_base_pay_cents: number;
  total_base_pay_usd: number;
  total_overtime_pay_cents: number;
  total_overtime_pay_usd: number;
  total_gross_sales_cents: number;
  total_gross_sales_usd: number;
  total_refund_clawback_cents: number;
  total_refund_clawback_usd: number;
  total_net_commissionable_sales_cents: number;
  total_net_commissionable_sales_usd: number;
  total_gross_commission_cents: number;
  total_gross_commission_usd: number;
  total_net_commission_cents: number;
  total_net_commission_usd: number;
  total_clawback_saved_commission_cents: number;
  total_clawback_saved_commission_usd: number;
  total_gross_pay_cents: number;
  total_gross_pay_usd: number;
  total_fica_ss_cents: number;
  total_fica_ss_usd: number;
  total_fica_medicare_cents: number;
  total_fica_medicare_usd: number;
  total_futa_suta_cents: number;
  total_futa_suta_usd: number;
  total_workers_comp_cents: number;
  total_workers_comp_usd: number;
  total_employer_taxes_cents: number;
  total_employer_taxes_usd: number;
  total_benefits_match_cents: number;
  total_benefits_match_usd: number;
  total_employer_burden_cents: number;
  total_employer_burden_usd: number;
  total_fully_loaded_cents: number;
  total_fully_loaded_usd: number;
  direct_labor_cents: number;
  direct_labor_usd: number;
  indirect_labor_cents: number;
  indirect_labor_usd: number;
  effective_burden_pct: number;
  payroll_pct_of_revenue: number | null;
  /** Labor Efficiency Ratio (`gross_profit / direct_labor`, null if zero direct labor). */
  labor_efficiency_ratio: number | null;
  revenue_per_fte_cents: number;
  revenue_per_fte_usd: number;
  payroll_cost_per_fte_cents: number;
  payroll_cost_per_fte_usd: number;
  /** True iff per-employee, department & direct/indirect labor roll-ups conserve with 0c drift. */
  payroll_conservation_verified: boolean;
  /** True iff `accrual_journal.debits_cents === accrual_journal.credits_cents` (`imbalance_cents === 0`). */
  journal_balanced: boolean;
  /** Per-employee payroll burden & marginal-bracket commission rows with verbatim citations. */
  employees: EmployeePayrollRow[];
  /** Department-level fully-loaded labor burden roll-ups. */
  by_department: Array<Record<string, unknown>>;
  /** Aggregate marginal-bracket commission & refund clawback savings summary. */
  commission_summary: Record<string, unknown>;
  /** Wage-cap trigger events (`$168,600` FICA SS / `$7,000` FUTA+SUTA partial & full exemptions). */
  tax_cap_events: Array<Record<string, unknown>>;
  /** Balanced double-entry payroll accrual journal tie-out (`debits === credits`). */
  accrual_journal: {
    balanced: boolean;
    debits_cents: number;
    credits_cents: number;
    debits_usd: number;
    credits_usd: number;
    total_debits_cents: number;
    total_credits_cents: number;
    total_debits_usd: number;
    total_credits_usd: number;
    imbalance_cents: number;
    entry_count: number;
    entries: LedgerEntry[];
    [extra: string]: unknown;
  };
  summary: string;
  format?: string;
  rendered?: string;
  deterministic: boolean;
  offline: boolean;
  free: boolean;
  [extra: string]: unknown;
}

/**
 * Ready-to-file parcel carrier refund / dispute claim ticket inside
 * `ShippingAuditReport.carrier_claim_tickets` (`shipping-1.0`).
 * Covers Guaranteed Service Refund (GSR) late deliveries, duplicate tracking
 * charges, and erroneous accessorial surcharge disputes, preserving verbatim
 * `[ship:row]` citations and copy-paste `dispute_copy`.
 */
export interface ShippingClaimTicket {
  priority: number;
  claim_type: "GSR_LATE_DELIVERY" | "DUPLICATE_CHARGE" | "SURCHARGE_DISPUTE" | string;
  shipment_id: string;
  tracking_number: string;
  carrier: "UPS" | "FedEx" | "USPS" | "DHL" | string;
  service: string;
  billed_cents: number;
  billed_usd: number;
  /** Exact non-overlapping refundable claim amount (`0 < claimable_refund_cents <= billed_cents`). */
  claimable_refund_cents: number;
  claimable_refund_usd: number;
  delivered_late_minutes: number;
  reason: string;
  claim_deadline_days: number;
  claim_deadline_guidance: string;
  /** Ready-to-file carrier dispute message referencing tracking number and verbatim citation. */
  dispute_copy: string;
  /** Verbatim [ship:row] / [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Per-carrier parcel shipping invoice audit summary inside
 * `ShippingAuditReport.by_carrier` (`shipping-1.0`).
 * Satisfies exact non-overlapping recovery conservation:
 * `claimable_refund_cents + optimization_savings_cents === recoverable_cents <= billed_cents`.
 */
export interface ShippingCarrierSummary {
  carrier: "UPS" | "FedEx" | "USPS" | "DHL" | string;
  shipment_count: number;
  billed_cents: number;
  billed_usd: number;
  claimable_refund_cents: number;
  claimable_refund_usd: number;
  optimization_savings_cents: number;
  optimization_savings_usd: number;
  recoverable_cents: number;
  recoverable_usd: number;
  effective_recovery_pct: number;
  dim_trapped_count: number;
  claim_ticket_count: number;
  optimization_action_count: number;
  optimal_count: number;
  [extra: string]: unknown;
}

/**
 * Parcel Shipping Carrier DIM-Weight & GSR Invoice Auditor report (`shipping-1.0`,
 * POST /api/v1/seller/shipping-audit).
 * Computes exact `ROUND_CEILING` dimensional weight (`ceil(L*W*H/139)`),
 * enforces non-overlapping recovery caps (`claimable_refund + optimization_savings <= billed`,
 * `shipping_conservation_verified === true`), and emits ready-to-file
 * `carrier_claim_tickets` and `packaging_rate_actions` anchored to verbatim `[ship:row]` citations.
 */
export interface ShippingAuditReport {
  schema_version: string;
  shop: string;
  status: "NO_DATA" | "RECOVERY_ALERT" | "OPTIMIZATION_AVAILABLE" | "OPTIMAL" | string;
  /** Dimensional-weight divisor (default `139` cubic inches per pound). */
  dim_divisor: number;
  parameters?: Record<string, unknown>;
  shipment_count: number;
  carrier_count: number;
  total_billed_cents: number;
  total_billed_usd: number;
  /** Total immediate carrier claimable refunds (GSR late delivery + duplicate charges + surcharge disputes). */
  total_claimable_refund_cents: number;
  total_claimable_refund_usd: number;
  /** Non-overlapping carton right-sizing DIM & rate-shopping savings (never double-counted against refunds). */
  total_optimization_savings_cents: number;
  total_optimization_savings_usd: number;
  /** Exact combined recovery (`total_claimable_refund_cents + total_optimization_savings_cents <= total_billed_cents`). */
  total_recoverable_cents: number;
  total_recoverable_usd: number;
  /** Exact post-recovery shipping spend (`total_billed_cents - total_recoverable_cents`). */
  net_optimized_spend_cents: number;
  net_optimized_spend_usd: number;
  effective_recovery_pct: number;
  claim_ticket_count: number;
  packaging_rate_action_count: number;
  dim_trapped_count: number;
  dim_trap_action_count: number;
  rate_shop_action_count: number;
  optimal_shipment_count: number;
  total_dim_penalty_lbs: number;
  /**
   * True iff per-shipment & per-carrier roll-ups conserve with `0c` drift AND
   * `claimable_refund_cents + optimization_savings_cents <= billed_cents` holds
   * on every shipment, every carrier, and the portfolio total.
   */
  shipping_conservation_verified: boolean;
  /** Exact integer-cent conservation residual across carrier & shipment roll-ups (strictly 0). */
  shipping_conservation_residual_cents: number;
  /** Issue-category rollup summaries (`DUPLICATE_CHARGE`, `GSR_LATE_DELIVERY`, `SURCHARGE_DISPUTE`, `DIM_WEIGHT_TRAP`, `RATE_SHOP_OVERPAY`, `OPTIMAL`). */
  by_issue_category: Record<string, Record<string, unknown>>;
  /** Per-carrier invoice audit & recovery summaries. */
  by_carrier: ShippingCarrierSummary[];
  /** Ready-to-file carrier claim tickets prioritized by refund amount with verbatim `[ship:row]` citations. */
  carrier_claim_tickets: ShippingClaimTicket[];
  /** Prioritized carton right-sizing (DIM trap) & carrier rate-shopping actions with verbatim citations. */
  packaging_rate_actions: Array<Record<string, unknown>>;
  /** Audited shipment invoice rows with exact `ROUND_CEILING` DIM-weight math & citations. */
  audited_shipments: Array<Record<string, unknown>>;
  /** Verbatim [ship:row] / [file:line] citations — never stripped. */
  citations: string[];
  summary: string;
  format?: string;
  rendered?: string;
  deterministic: boolean;
  offline: boolean;
  free: boolean;
  [extra: string]: unknown;
}

/**
 * Financing round pricing, option-pool shuffle, and preference terms inside
 * `CapTableResponse.round_terms` (`captable-1.0`).
 */
export interface CapTableRoundTerms {
  pre_money_valuation_cents: number;
  pre_money_valuation_usd: number;
  new_money_cents: number;
  new_money_usd: number;
  post_money_valuation_cents: number;
  post_money_valuation_usd: number;
  /** Exact priced-round price per share in USD. */
  price_per_share_usd: number;
  total_pre_round_shares: number;
  existing_unallocated_pool_shares?: number;
  /** Non-negative pre-closing option pool top-up shares (`T >= 0`). */
  option_pool_top_up_shares: number;
  post_round_unallocated_pool_shares?: number;
  safe_conversion_shares: number;
  note_conversion_shares: number;
  new_investor_shares: number;
  total_fully_diluted_shares: number;
  founder_pre_shares?: number;
  founder_post_shares?: number;
  founder_pre_pct?: number;
  founder_post_pct?: number;
  founder_dilution_pct?: number;
  founder_relative_dilution_pct?: number;
  /** Target post-closing unallocated option pool percentage (option-pool shuffle). */
  target_option_pool_pct: number;
  actual_unallocated_pool_pct?: number;
  /** Preferred liquidation preference multiple (e.g. `1.0`, `1.5`, `2.0`). */
  liquidation_preference_multiple: number;
  /** True iff preferred shares participate pro-rata after liquidation preference. */
  participating_preferred: boolean;
  total_liquidation_preference_cents?: number;
  total_liquidation_preference_usd?: number;
  total_converting_balance_cents?: number;
  total_converting_balance_usd?: number;
  total_capital_raised_cents?: number;
  total_capital_raised_usd?: number;
  [extra: string]: unknown;
}

/**
 * Pre-round or post-round equity holder line inside `CapTableResponse` (`captable-1.0`).
 * Integer `shares` conserve identically and `ownership_bps` across all holders
 * sums to exactly `10000` bps (`100.00%`) via Hamilton Largest-Remainder apportionment.
 */
export interface CapTableHolderRow {
  holder_id: string;
  name: string;
  share_class:
    | "COMMON"
    | "OPTIONS_ISSUED"
    | "OPTION_POOL_UNALLOCATED"
    | "SAFE_PREFERRED"
    | "NOTE_PREFERRED"
    | "SERIES_A_PREFERRED"
    | string;
  category?: "FOUNDER" | "EMPLOYEE" | "OPTION_POOL" | "SAFE_INVESTOR" | "NOTE_INVESTOR" | "NEW_INVESTOR" | string;
  is_founder?: boolean;
  is_unallocated_pool?: boolean;
  is_preferred?: boolean;
  pre_round_shares?: number;
  new_shares?: number;
  /** Exact integer share count (never fractional). */
  shares: number;
  pre_ownership_bps?: number;
  pre_ownership_pct?: number;
  /** Exact integer basis points (`0..10000`, summing strictly to `10000` across holders). */
  ownership_bps: number;
  /** Ownership percentage (`ownership_bps / 100`). */
  ownership_pct: number;
  dilution_bps?: number;
  dilution_pct?: number;
  invested_cents?: number;
  invested_usd?: number;
  liquidation_preference_cents?: number;
  liquidation_preference_usd?: number;
  liquidation_preference_multiple?: number;
  participating?: boolean;
  seniority?: number;
  post_money_value_cents?: number;
  post_money_value_usd?: number;
  [extra: string]: unknown;
}

/**
 * YC Post-Money SAFE or convertible-note conversion line inside
 * `CapTableResponse.instrument_conversions` (`captable-1.0`).
 */
export interface CapTableConversionItem {
  instrument_id: string;
  instrument_type: "SAFE" | "CONVERTIBLE_NOTE" | string;
  name: string;
  post_money: boolean;
  principal_cents: number;
  principal_usd: number;
  interest_rate_pct?: number;
  days_outstanding?: number;
  accrued_interest_cents: number;
  accrued_interest_usd: number;
  converting_balance_cents: number;
  converting_balance_usd: number;
  valuation_cap_cents?: number | null;
  valuation_cap_usd?: number | null;
  discount_pct?: number | null;
  cap_price_usd?: number | null;
  discount_price_usd?: number | null;
  priced_round_price_usd?: number;
  /** Effective conversion price per share (`min(cap_price, discount_price, priced_round_price)`). */
  effective_price_usd: number;
  conversion_trigger: "VALUATION_CAP" | "DISCOUNT" | "PRICED_ROUND" | string;
  /** Exact integer shares issued upon conversion. */
  shares_issued: number;
  post_round_ownership_bps: number;
  post_round_ownership_pct: number;
  implied_value_at_round_cents?: number;
  implied_value_at_round_usd?: number;
  paper_gain_cents?: number;
  paper_gain_usd?: number;
  effective_discount_pct?: number;
  [extra: string]: unknown;
}

/**
 * Per-holder exit proceeds row inside `CapTableExitScenario.payouts` (`captable-1.0`).
 */
export interface CapTableExitPayoutRow {
  holder_id: string;
  name: string;
  share_class: string;
  category?: string;
  is_founder?: boolean;
  is_preferred?: boolean;
  shares: number;
  /** Rational convert-vs-preference Nash equilibrium election. */
  election:
    | "TAKE_PREFERENCE"
    | "CONVERT_TO_COMMON"
    | "PARTICIPATING"
    | "COMMON_PRO_RATA"
    | "UNALLOCATED_CANCELED"
    | string;
  preference_payout_cents: number;
  preference_payout_usd: number;
  residual_payout_cents: number;
  residual_payout_usd: number;
  /** Exact integer-cent exit payout (`sum(payout_cents) === exit_valuation_cents`, `0c` drift). */
  payout_cents: number;
  payout_usd: number;
  payout_bps: number;
  payout_pct: number;
  /** Multiple on invested capital (`payout_usd / invested_usd`, null for founders/pool). */
  moic: number | null;
  [extra: string]: unknown;
}

/**
 * Single exit valuation waterfall scenario inside
 * `CapTableResponse.exit_waterfall` (`captable-1.0`).
 * Satisfies exact `0c` exit conservation via iterative rational convert-vs-preference resolution.
 */
export interface CapTableExitScenario {
  scenario_label: string;
  exit_valuation_cents: number;
  exit_valuation_usd: number;
  total_payout_cents: number;
  total_payout_usd: number;
  preferred_payout_cents: number;
  preferred_payout_usd: number;
  common_payout_cents: number;
  common_payout_usd: number;
  founder_payout_cents: number;
  founder_payout_usd: number;
  founder_payout_pct: number;
  preferred_taking_preference_count: number;
  preferred_converting_count: number;
  preferred_participating_count: number;
  conservation_verified: boolean;
  payouts: CapTableExitPayoutRow[];
  [extra: string]: unknown;
}

/**
 * Cap Table, Dilution, SAFE/Note Conversion & Exit Waterfall Simulator response
 * (`captable-1.0`, POST /api/v1/seller/cap-table).
 * Enforces exact integer share conservation (`share_conservation_verified`),
 * exact Hamilton Largest-Remainder `10000` bps ownership conservation
 * (`ownership_conservation_verified`), exact `0c` iterative rational
 * convert-vs-preference exit waterfall conservation (`exit_conservation_verified`),
 * and seals the output under an RFC-6962 `cap_table_merkle_root`.
 */
export interface CapTableResponse {
  schema_version: string;
  shop_name: string;
  round_name: string;
  generated_at?: string;
  status: "HEALTHY" | "DILUTION_WATCH" | "CONTROL_ALERT" | string;
  summary: string;
  summary_text: string;
  round_terms: CapTableRoundTerms;
  pre_round_holders: CapTableHolderRow[];
  instrument_conversions: CapTableConversionItem[];
  post_round_holders: CapTableHolderRow[];
  exit_waterfall: CapTableExitScenario[];
  alerts: Array<Record<string, unknown>>;
  /** True iff `pre_round_shares + option_pool_top_up + safe_shares + note_shares + new_investor_shares === total_fully_diluted_shares`. */
  share_conservation_verified: boolean;
  /** True iff Hamilton Largest-Remainder `ownership_bps` sums to exactly `10000` bps pre- and post-round. */
  ownership_conservation_verified: boolean;
  /** True iff every exit waterfall scenario distributes `exit_valuation_cents` with `0c` residual. */
  exit_conservation_verified: boolean;
  /** 64-hex-char RFC-6962 SHA-256 Merkle root committing to the simulated cap table & waterfall. */
  cap_table_merkle_root: string;
  rendered_markdown: string;
  deterministic?: boolean;
  offline?: boolean;
  free?: boolean;
  [extra: string]: unknown;
}

/**
 * Consolidated or translated entity Income Statement (`interco-1.0`).
 */
export interface IntercompanyIncomeStatement {
  revenue_cents: number;
  revenue_usd: number;
  interco_revenue_cents: number;
  interco_revenue_usd: number;
  total_revenue_cents: number;
  total_revenue_usd: number;
  cogs_cents: number;
  cogs_usd: number;
  interco_cogs_cents: number;
  interco_cogs_usd: number;
  total_cogs_cents: number;
  total_cogs_usd: number;
  gross_profit_cents: number;
  gross_profit_usd: number;
  opex_cents: number;
  opex_usd: number;
  interco_opex_cents: number;
  interco_opex_usd: number;
  total_opex_cents: number;
  total_opex_usd: number;
  operating_income_cents: number;
  operating_income_usd: number;
  interest_tax_cents: number;
  interest_tax_usd: number;
  net_income_cents: number;
  net_income_usd: number;
  gross_margin_pct?: number;
  operating_margin_pct?: number;
  net_margin_pct?: number;
  combined_cents?: Record<string, number>;
  elimination_cents?: Record<string, number>;
  consolidated_cents?: Record<string, number>;
  [extra: string]: unknown;
}

/**
 * Consolidated or translated entity Balance Sheet (`interco-1.0`).
 */
export interface IntercompanyBalanceSheet {
  cash_cents: number;
  cash_usd: number;
  accounts_receivable_cents: number;
  accounts_receivable_usd: number;
  interco_receivable_cents: number;
  interco_receivable_usd: number;
  inventory_cents: number;
  inventory_usd: number;
  fixed_assets_cents: number;
  fixed_assets_usd: number;
  reconciling_interco_suspense_cents: number;
  reconciling_interco_suspense_usd: number;
  total_assets_cents: number;
  total_assets_usd: number;
  accounts_payable_cents: number;
  accounts_payable_usd: number;
  interco_payable_cents: number;
  interco_payable_usd: number;
  interco_debt_cents: number;
  interco_debt_usd: number;
  external_debt_cents: number;
  external_debt_usd: number;
  total_liabilities_cents: number;
  total_liabilities_usd: number;
  contributed_capital_cents: number;
  contributed_capital_usd: number;
  retained_earnings_cents: number;
  retained_earnings_usd: number;
  cta_cents: number;
  cta_usd: number;
  total_equity_cents: number;
  total_equity_usd: number;
  total_liabilities_and_equity_cents: number;
  total_liabilities_and_equity_usd: number;
  imbalance_cents: number;
  imbalance_usd: number;
  /** True iff `total_assets_cents === total_liabilities_cents + total_equity_cents` (`0c` drift). */
  balanced: boolean;
  combined_cents?: Record<string, number>;
  elimination_cents?: Record<string, number>;
  consolidated_cents?: Record<string, number>;
  [extra: string]: unknown;
}

/**
 * ASC 830 FX-translated subsidiary entity row inside
 * `IntercompanyResponse.entities` (`interco-1.0`).
 * Translates IS lines at `avg_fx_rate`, BS assets/liabilities at `closing_fx_rate`,
 * equity at `historical_fx_rate`, and isolates the exact Cumulative Translation
 * Adjustment (`cta_usd` / `cta_cents`) so every balanced local entity balances post-translation with `0c` drift.
 */
export interface IntercompanyEntityRow {
  entity_id: string;
  name: string;
  functional_currency: string;
  avg_fx_rate: number;
  closing_fx_rate: number;
  historical_fx_rate: number;
  /** Exact ASC 830 Cumulative Translation Adjustment plug (`Assets - Liabilities - Pre-CTA Equity`). */
  cta_cents: number;
  cta_usd: number;
  local_balanced: boolean;
  local_imbalance?: number;
  imbalance_cents: number;
  imbalance_usd: number;
  /** True iff translated `total_assets_cents === total_liabilities_cents + total_equity_cents` (`0c` drift). */
  balanced: boolean;
  translated_income_statement: IntercompanyIncomeStatement;
  translated_balance_sheet: IntercompanyBalanceSheet;
  local_income_statement?: Record<string, unknown>;
  local_balance_sheet?: Record<string, unknown>;
  [extra: string]: unknown;
}

/**
 * Balanced double-entry intercompany elimination journal entry inside
 * `IntercompanyResponse.eliminations` (`interco-1.0`).
 * Covers intercompany inventory sales, unrealized inventory profit deferral,
 * royalties/service fees, AR/AP, intercompany loans, and mismatch suspense reclassification.
 */
export interface IntercompanyEliminationItem {
  entry_id: string;
  pair_id: string;
  entry_type:
    | "interco_inventory_sale"
    | "unrealized_inventory_profit"
    | "interco_royalty"
    | "interco_ar_ap"
    | "interco_mismatch_suspense"
    | "interco_loan"
    | string;
  description: string;
  seller_entity_id: string;
  buyer_entity_id: string;
  debits_cents: number;
  credits_cents: number;
  debits_usd: number;
  credits_usd: number;
  balanced: boolean;
  lines: Array<Record<string, unknown>>;
  [extra: string]: unknown;
}

/**
 * Isolated reciprocal intercompany mismatch row inside
 * `IntercompanyResponse.mismatches` (`interco-1.0`).
 * Unreconciled counterparty variances are isolated and reclassified cleanly
 * to `1190 Reconciling Intercompany Suspense` for CPA action rather than silently plugged.
 */
export interface IntercompanyMismatchItem {
  pair_id: string;
  pair_type: string;
  seller_entity_id: string;
  buyer_entity_id: string;
  seller_amount_cents: number;
  seller_amount_usd: number;
  buyer_amount_cents: number;
  buyer_amount_usd: number;
  matched_amount_cents: number;
  matched_amount_usd: number;
  difference_cents: number;
  difference_usd: number;
  abs_difference_cents: number;
  abs_difference_usd: number;
  resolution: string;
  description: string;
  [extra: string]: unknown;
}

/**
 * Multi-Entity Intercompany Elimination & ASC 830 FX Consolidation response
 * (`interco-1.0`, POST /api/v1/seller/intercompany).
 * Enforces ASC 830 multi-rate translation (average IS, closing BS, historical
 * equity + exact CTA plug), balanced double-entry intercompany eliminations
 * including unrealized profit in ending inventory on both IS & BS, explicit
 * reciprocal mismatch isolation, line-by-line `0c` conservation, and an
 * RFC-6962 `consolidation_merkle_root`.
 */
export interface IntercompanyResponse {
  schema_version: string;
  group_name: string;
  reporting_currency: string;
  period: string;
  generated_at?: string;
  status: "CONSOLIDATED_CLEAN" | "RECONCILIATION_ACTION_NEEDED" | "UNBALANCED_ENTITY_ERROR" | string;
  summary: string;
  summary_text: string;
  entity_count: number;
  entities: IntercompanyEntityRow[];
  eliminations: IntercompanyEliminationItem[];
  total_eliminations_cents?: number;
  total_eliminations_usd: number;
  total_elim_debits_cents?: number;
  total_elim_credits_cents?: number;
  total_elim_debits_usd?: number;
  total_elim_credits_usd?: number;
  unrealized_inventory_profit_cents?: number;
  unrealized_inventory_profit_usd: number;
  total_cta_cents?: number;
  total_cta_usd: number;
  total_mismatch_cents?: number;
  total_mismatch_usd?: number;
  combined_income_statement?: IntercompanyIncomeStatement;
  combined_balance_sheet?: IntercompanyBalanceSheet;
  consolidated_income_statement: IntercompanyIncomeStatement;
  consolidated_balance_sheet: IntercompanyBalanceSheet;
  mismatches: IntercompanyMismatchItem[];
  alerts: Array<Record<string, unknown>>;
  /** True iff every local & ASC 830 translated entity balance sheet balances to `0c`. */
  all_entities_balanced: boolean;
  /** True iff every intercompany elimination entry and aggregate satisfies `debits_cents === credits_cents`. */
  eliminations_balanced: boolean;
  /** True iff `consolidated_balance_sheet.total_assets_cents === total_liabilities_cents + total_equity_cents` (`0c`). */
  consolidated_balanced: boolean;
  /** True iff line-by-line `sum(entities) + eliminations === consolidated` holds for EVERY IS & BS line with `0c` drift. */
  consolidation_conservation_verified: boolean;
  /** True iff `sum(entity.cta_cents) === total_cta_cents === consolidated_balance_sheet.cta_cents` (`0c` drift). */
  cta_conservation_verified: boolean;
  merkle_leaf_count?: number;
  /** 64-hex-char RFC-6962 SHA-256 Merkle root sealing entities, eliminations & consolidated statements. */
  consolidation_merkle_root: string;
  rendered_markdown: string;
  deterministic?: boolean;
  offline?: boolean;
  free?: boolean;
  [extra: string]: unknown;
}

/**
 * Portfolio-level debt balance, annual/monthly debt service, revolver availability,
 * EBITDA cushion, and coverage ratio summary inside `DebtCovenantsResponse.portfolio_summary` (`debt-1.0`).
 */
export interface DebtPortfolioSummary {
  facility_count: number;
  total_debt_cents: number;
  total_debt_usd: number;
  floating_debt_cents: number;
  floating_debt_usd: number;
  floating_debt_share_pct: number;
  fixed_debt_cents: number;
  fixed_debt_usd: number;
  weighted_avg_rate_pct: number;
  base_sofr_pct: number;
  effective_sofr_pct: number;
  annual_principal_cents: number;
  annual_principal_usd: number;
  annual_interest_cents: number;
  annual_interest_usd: number;
  annual_fees_cents: number;
  annual_fees_usd: number;
  annual_debt_service_cents: number;
  annual_debt_service_usd: number;
  monthly_debt_service_cents: number;
  monthly_debt_service_usd: number;
  revolver_commitment_cents: number;
  revolver_commitment_usd: number;
  revolver_drawn_cents: number;
  revolver_drawn_usd: number;
  revolver_availability_cents: number;
  revolver_availability_usd: number;
  revolver_overdraw_cents: number;
  revolver_overdraw_usd: number;
  ebitda_cents: number;
  ebitda_usd: number;
  capex_cents: number;
  capex_usd: number;
  cash_taxes_cents: number;
  cash_taxes_usd: number;
  fixed_charge_ebitda_cents: number;
  fixed_charge_ebitda_usd: number;
  ebitda_cushion_cents: number;
  ebitda_cushion_usd: number;
  ebitda_cushion_pct: number;
  dscr_ebitda_cushion_cents: number;
  dscr_ebitda_cushion_usd: number;
  leverage_ebitda_cushion_cents: number;
  leverage_ebitda_cushion_usd: number;
  fccr_ebitda_cushion_cents: number;
  fccr_ebitda_cushion_usd: number;
  binding_ebitda_covenant: string;
  dscr: number;
  fccr: number;
  leverage_ratio: number;
  current_ratio: number;
  cash_cents: number;
  cash_usd: number;
  current_assets_cents: number;
  current_assets_usd: number;
  current_liabilities_cents: number;
  current_liabilities_usd: number;
  monthly_gmv_cents: number;
  monthly_gmv_usd: number;
  [extra: string]: unknown;
}

/**
 * Per-facility amortization schedule summary & effective cost of capital row inside
 * `DebtCovenantsResponse.facilities` (`debt-1.0`).
 * Every amortizing facility enforces final-payment true-up so the final schedule period
 * pays off penny-exactly to `0c` (`schedule_conservation_verified: true`).
 */
export interface DebtFacilityRow {
  facility_id: string;
  name: string;
  lender: string;
  facility_type: "TERM_LOAN" | "REVOLVER" | "RBF" | "EQUIPMENT_LEASE" | string;
  rate_type: "FIXED" | "FLOATING" | "FACTOR_RATE" | string;
  is_floating: boolean;
  opening_principal_cents: number;
  opening_principal_usd: number;
  ending_12m_balance_cents: number;
  ending_12m_balance_usd: number;
  stated_rate_pct: number | null;
  /** True annualized nominal APR (exposes hidden RBF factor-fee APR traps). */
  effective_apr_pct: number;
  /** Compounded Effective Annual Rate (EAR). */
  effective_ear_pct: number;
  spread_bps: number;
  undrawn_fee_bps: number;
  commitment_cents: number | null;
  commitment_usd: number | null;
  borrowing_base_cents: number | null;
  borrowing_base_usd: number | null;
  drawn_balance_cents: number | null;
  drawn_balance_usd: number | null;
  availability_cents: number | null;
  availability_usd: number | null;
  overdraw_cents: number;
  overdraw_usd: number;
  factor_rate: number | null;
  remittance_pct_of_gmv: number | null;
  total_payback_cents: number;
  total_payback_usd: number;
  total_interest_cents: number;
  total_interest_usd: number;
  total_fee_cents: number;
  total_fee_usd: number;
  remaining_months: number;
  payoff_months: number;
  monthly_payment_cents: number;
  monthly_payment_usd: number;
  annual_principal_cents: number;
  annual_principal_usd: number;
  annual_interest_cents: number;
  annual_interest_usd: number;
  annual_fees_cents: number;
  annual_fees_usd: number;
  annual_debt_service_cents: number;
  annual_debt_service_usd: number;
  schedule_conservation_verified: boolean;
  amortization_schedule: Array<Record<string, unknown>>;
  [extra: string]: unknown;
}

/**
 * Single bank credit-agreement financial covenant evaluation inside
 * `DebtCovenantsResponse.covenant_results` (`debt-1.0`).
 * Covers DSCR, FCCR, Leverage Ratio, Minimum Liquidity, and Current Ratio
 * with deterministic headroom tracking (`PASS` / `WATCH` / `BREACH`).
 */
export interface DebtCovenantResult {
  code:
    | "DSCR"
    | "FCCR"
    | "LEVERAGE_RATIO"
    | "MIN_LIQUIDITY"
    | "CURRENT_RATIO"
    | string;
  name: string;
  operator: ">=" | "<=" | ">" | "<" | string;
  unit: "x" | "usd" | string;
  actual: number;
  threshold: number;
  headroom: number;
  headroom_pct: number;
  status: "PASS" | "WATCH" | "BREACH" | string;
  [extra: string]: unknown;
}

/**
 * Floating-rate SOFR interest shock stress-test scenario (`+0 / +100 / +200 / +300 bps`)
 * inside `DebtCovenantsResponse.rate_shock_scenarios` (`debt-1.0`).
 */
export interface DebtRateShockScenario {
  shock_bps: number;
  label: string;
  effective_sofr_pct: number;
  is_active_scenario: boolean;
  annual_interest_cents: number;
  annual_interest_usd: number;
  annual_interest_delta_cents: number;
  annual_interest_delta_usd: number;
  annual_debt_service_cents: number;
  annual_debt_service_usd: number;
  dscr: number;
  fccr: number;
  ebitda_cushion_cents: number;
  ebitda_cushion_usd: number;
  status: "COMPLIANT" | "COVENANT_WATCH" | "COVENANT_BREACH" | string;
  breached_covenants: string[];
  new_breach_covenants: string[];
  flips_to_breach: boolean;
  any_breach: boolean;
  [extra: string]: unknown;
}

/**
 * Balanced double-entry CPA monthly debt-service journal line inside
 * `DebtCovenantsResponse.journal_entries` (`debt-1.0`).
 */
export interface DebtJournalEntry {
  account_code: string;
  account_name: string;
  account_type: "ASSET" | "LIABILITY" | "EXPENSE" | string;
  debit_cents: number;
  credit_cents: number;
  debit_usd: number;
  credit_usd: number;
  memo: string;
  /** Verbatim [debt:...] / [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Debt Schedule, Bank Covenant Compliance & SOFR Rate-Shock Stress Engine response
 * (`debt-1.0`, POST /api/v1/seller/debt-covenants).
 * Enforces penny-exact final-payment amortization payoff to `0c`
 * (`amortization_conservation_verified`), exact debt-service conservation across
 * facilities and portfolio totals (`debt_service_conservation_verified`), balanced
 * CPA debt-service GL journals (`journal_balanced`, `total_debits_usd === total_credits_usd`),
 * DSCR / FCCR / Leverage / Liquidity / Current Ratio headroom & EBITDA cushion,
 * `+0/+100/+200/+300 bps` SOFR rate-shock stress testing, and an RFC-6962 `debt_merkle_root`.
 */
export interface DebtCovenantsResponse {
  schema_version: string;
  shop_name: string;
  period: string;
  generated_at?: string;
  sofr_shock_bps: number;
  status: "COMPLIANT" | "COVENANT_WATCH" | "COVENANT_BREACH" | string;
  summary: string;
  summary_text: string;
  portfolio_summary: DebtPortfolioSummary;
  facilities: DebtFacilityRow[];
  covenant_results: DebtCovenantResult[];
  rate_shock_scenarios: DebtRateShockScenario[];
  journal_entries: DebtJournalEntry[];
  total_debits_cents?: number;
  total_credits_cents?: number;
  total_debits_usd: number;
  total_credits_usd: number;
  alerts: Array<Record<string, unknown>>;
  /** True iff every amortizing facility pays down penny-exactly to `0c` ending balance. */
  amortization_conservation_verified: boolean;
  /** True iff `principal + interest + fees === debt_service` per facility and across portfolio totals (`0c` drift). */
  debt_service_conservation_verified: boolean;
  /** True iff CPA debt-service journal debits equal credits to `0c`. */
  journal_balanced: boolean;
  merkle_leaf_count?: number;
  /** 64-hex-char RFC-6962 SHA-256 Merkle root sealing facilities, covenants, rate shocks & GL entries. */
  debt_merkle_root: string;
  rendered_markdown: string;
  deterministic?: boolean;
  offline?: boolean;
  free?: boolean;
  [extra: string]: unknown;
}

/**
 * Reporting-period ASC 606 deferred revenue rollforward & ST/LT liability summary
 * inside `RevRecResponse.period_summary` (`revrec-1.0`).
 */
export interface RevRecPeriodSummary {
  report_period: string;
  horizon_start: string;
  horizon_end: string;
  horizon_months: number;
  contract_count: number;
  obligation_count: number;
  beginning_deferred_cents: number;
  beginning_deferred_usd: number;
  period_billings_cents: number;
  period_billings_usd: number;
  period_credit_memos_cents: number;
  period_credit_memos_usd: number;
  period_net_billings_cents: number;
  period_net_billings_usd: number;
  period_recognized_cents: number;
  period_recognized_usd: number;
  period_breakage_recognized_cents: number;
  period_breakage_recognized_usd: number;
  ending_deferred_cents: number;
  ending_deferred_usd: number;
  short_term_deferred_cents: number;
  short_term_deferred_usd: number;
  long_term_deferred_cents: number;
  long_term_deferred_usd: number;
  short_term_deferred_pct: number;
  long_term_deferred_pct: number;
  total_gross_contract_value_cents: number;
  total_gross_contract_value_usd: number;
  total_credit_memos_cents: number;
  total_credit_memos_usd: number;
  total_contract_value_cents: number;
  total_contract_value_usd: number;
  total_ssp_cents: number;
  total_ssp_usd: number;
  total_bundle_discount_cents: number;
  total_bundle_discount_usd: number;
  cumulative_recognized_cents: number;
  cumulative_recognized_usd: number;
  cumulative_breakage_recognized_cents: number;
  cumulative_breakage_recognized_usd: number;
  remaining_backlog_cents: number;
  remaining_backlog_usd: number;
  book_to_bill_ratio: number;
  [extra: string]: unknown;
}

/**
 * Per-contract ASC 606 Step 4 Hamilton SSP allocation & deferred-revenue status row
 * inside `RevRecResponse.contracts` (`revrec-1.0`).
 */
export interface RevRecContractRow {
  contract_id: string;
  customer_name: string;
  description: string;
  billing_period: string;
  gross_contract_value_cents: number;
  gross_contract_value_usd: number;
  credit_memos_cents: number;
  credit_memos_usd: number;
  credit_memos: Array<Record<string, unknown>>;
  net_transaction_price_cents: number;
  net_transaction_price_usd: number;
  total_ssp_cents: number;
  total_ssp_usd: number;
  bundle_discount_cents: number;
  bundle_discount_usd: number;
  bundle_discount_pct: number;
  ssp_conservation_verified: boolean;
  recognition_conservation_verified: boolean;
  period_recognized_cents: number;
  period_recognized_usd: number;
  cumulative_recognized_cents: number;
  cumulative_recognized_usd: number;
  ending_deferred_cents: number;
  ending_deferred_usd: number;
  short_term_deferred_cents: number;
  short_term_deferred_usd: number;
  long_term_deferred_cents: number;
  long_term_deferred_usd: number;
  remaining_backlog_cents: number;
  remaining_backlog_usd: number;
  obligations: Array<Record<string, unknown>>;
  [extra: string]: unknown;
}

/**
 * Single monthly deferred-revenue rollforward period inside
 * `RevRecResponse.monthly_rollforward` (`revrec-1.0`).
 * Enforces `beginning_deferred_cents + billings_cents - credit_memos_cents - recognized_cents === ending_deferred_cents` (`0c` drift).
 */
export interface RevRecRollforwardRow {
  period: string;
  is_report_period: boolean;
  beginning_deferred_cents: number;
  beginning_deferred_usd: number;
  billings_cents: number;
  billings_usd: number;
  credit_memos_cents: number;
  credit_memos_usd: number;
  net_billings_cents: number;
  net_billings_usd: number;
  recognized_cents: number;
  recognized_usd: number;
  breakage_recognized_cents: number;
  breakage_recognized_usd: number;
  ending_deferred_cents: number;
  ending_deferred_usd: number;
  rollforward_verified: boolean;
  [extra: string]: unknown;
}

/**
 * Balanced double-entry CPA ASC 606 revenue-recognition journal entry inside
 * `RevRecResponse.journal_entries` (`revrec-1.0`).
 */
export interface RevRecJournalEntry {
  entry_id: string;
  entry_type:
    | "billing"
    | "credit_memo"
    | "revenue_recognition"
    | "gift_card_breakage"
    | string;
  period: string;
  description: string;
  debits_cents: number;
  debits_usd: number;
  credits_cents: number;
  credits_usd: number;
  balanced: boolean;
  lines: Array<Record<string, unknown>>;
  [extra: string]: unknown;
}

/**
 * ASC 606 Revenue Recognition & Deferred Revenue Waterfall Engine response
 * (`revrec-1.0`, POST /api/v1/seller/rev-rec).
 * Enforces exact Step 4 Hamilton Largest-Remainder SSP allocation (`ssp_conservation_verified`),
 * exact `0c` ratable / point-in-time / milestone / gift-card breakage schedules
 * (`recognition_conservation_verified`), exact rollforward identity
 * `Beg + Bill - CM - Rec === End` (`rollforward_conservation_verified`),
 * exact Short-Term / Long-Term deferred liability split (`liability_split_verified`),
 * balanced CPA GL journals (`journal_balanced`), and an RFC-6962 `revrec_merkle_root`.
 */
export interface RevRecResponse {
  schema_version: string;
  shop_name: string;
  report_period: string;
  horizon_start?: string;
  horizon_end?: string;
  horizon_months?: number;
  generated_at?: string;
  status: "AUDIT_READY" | "REVIEW_REQUIRED" | string;
  summary: string;
  summary_text: string;
  period_summary: RevRecPeriodSummary;
  contracts: RevRecContractRow[];
  monthly_rollforward: RevRecRollforwardRow[];
  journal_entries: RevRecJournalEntry[];
  total_debits_cents?: number;
  total_credits_cents?: number;
  total_debits_usd: number;
  total_credits_usd: number;
  alerts: Array<Record<string, unknown>>;
  /** True iff Hamilton Largest-Remainder SSP allocation conserves transaction price to `0c` on every contract. */
  ssp_conservation_verified: boolean;
  /** True iff ratable, point-in-time, milestone & breakage schedules sum penny-exactly to allocated obligations. */
  recognition_conservation_verified: boolean;
  /** True iff `Beginning + Billings - CreditMemos - Recognized === Ending` holds with `0c` drift across all periods. */
  rollforward_conservation_verified: boolean;
  /** True iff `short_term_deferred_cents + long_term_deferred_cents === ending_deferred_cents` (`0c` drift). */
  liability_split_verified: boolean;
  /** True iff CPA ASC 606 journal debits equal credits to `0c`. */
  journal_balanced: boolean;
  merkle_leaf_count?: number;
  /** 64-hex-char RFC-6962 SHA-256 Merkle root sealing contracts, schedules, rollforward & GL entries. */
  revrec_merkle_root: string;
  rendered_markdown: string;
  deterministic?: boolean;
  offline?: boolean;
  free?: boolean;
  [extra: string]: unknown;
}

/**
 * Pre-sweep corporate treasury cash, FDIC coverage, uninsured exposure, liquidity
 * & baseline yield summary inside `TreasurySweepResponse.pre_sweep_summary` (`treasury-1.0`).
 */
export interface TreasuryPreSweepSummary {
  total_cash_cents: number;
  total_cash_usd: number;
  fdic_insured_cents: number;
  fdic_insured_usd: number;
  protected_cash_cents: number;
  protected_cash_usd: number;
  uninsured_exposure_cents: number;
  uninsured_exposure_usd: number;
  uninsured_pct: number;
  blended_apy_pct: number;
  tax_equivalent_apy_pct: number;
  annual_gross_yield_cents: number;
  annual_gross_yield_usd: number;
  annual_federal_tax_cents: number;
  annual_federal_tax_usd: number;
  annual_state_tax_cents: number;
  annual_state_tax_usd: number;
  annual_after_tax_yield_cents: number;
  annual_after_tax_yield_usd: number;
  t0_liquid_cash_cents: number;
  t0_liquid_cash_usd: number;
  max_single_bank_charter: string | null;
  max_single_bank_cents: number;
  max_single_bank_usd: number;
  max_single_bank_pct: number;
  account_count: number;
  [extra: string]: unknown;
}

/**
 * Post-sweep corporate treasury cash, zero-uninsured FDIC protection, T+0 liquidity,
 * T-Bill ladder WAM & state-tax-exempt US Treasury yield uplift inside
 * `TreasurySweepResponse.post_sweep_summary` (`treasury-1.0`).
 */
export interface TreasuryPostSweepSummary {
  total_cash_cents: number;
  total_cash_usd: number;
  fdic_insured_cents: number;
  fdic_insured_usd: number;
  treasury_backed_cents: number;
  treasury_backed_usd: number;
  protected_cash_cents: number;
  protected_cash_usd: number;
  uninsured_exposure_cents: number;
  uninsured_exposure_usd: number;
  uninsured_pct: number;
  uninsured_reduction_cents: number;
  uninsured_reduction_usd: number;
  blended_apy_pct: number;
  yield_pickup_bps: number;
  tax_equivalent_apy_pct: number;
  annual_gross_yield_cents: number;
  annual_gross_yield_usd: number;
  annual_federal_tax_cents: number;
  annual_federal_tax_usd: number;
  annual_state_tax_cents: number;
  annual_state_tax_usd: number;
  annual_after_tax_yield_cents: number;
  annual_after_tax_yield_usd: number;
  incremental_gross_yield_cents: number;
  incremental_gross_yield_usd: number;
  incremental_after_tax_yield_cents: number;
  incremental_after_tax_yield_usd: number;
  state_tax_saved_cents: number;
  state_tax_saved_usd: number;
  t0_liquid_cash_cents: number;
  t0_liquid_cash_usd: number;
  t0_liquid_pct: number;
  tbill_ladder_total_cents: number;
  tbill_ladder_total_usd: number;
  weighted_avg_maturity_days: number;
  total_transferred_cents: number;
  total_transferred_usd: number;
  transfer_count: number;
  [extra: string]: unknown;
}

/**
 * Single bank deposit, ICS sweep network, US Government MMF, or US T-Bill ladder row
 * inside `TreasurySweepResponse.pre_sweep_accounts` and `post_sweep_allocations` (`treasury-1.0`).
 */
export interface TreasuryAccountRow {
  account_id: string;
  name: string;
  institution: string;
  bank_charter: string;
  account_type:
    | "DEPOSITORY_CHECKING"
    | "DEPOSITORY_SAVINGS"
    | "FDIC_SWEEP_NETWORK"
    | "GOV_MMF"
    | "US_TBILL"
    | string;
  role?: string;
  gl_account_code: string;
  gl_account_name: string;
  pre_balance_cents?: number;
  pre_balance_usd?: number;
  balance_cents: number;
  balance_usd: number;
  net_change_cents?: number;
  net_change_usd?: number;
  share_pct: number;
  apy_pct: number;
  /** Tax-Equivalent APY reflecting US Treasury state-income-tax exemption (31 U.S.C. § 3124). */
  tax_equivalent_apy_pct: number;
  after_tax_apy_pct: number;
  fdic_insured: boolean;
  fdic_cap_cents: number | null;
  fdic_cap_usd: number | null;
  insured_cents: number;
  insured_usd: number;
  uninsured_cents: number;
  uninsured_usd: number;
  liquidity: "T+0" | "28D" | "91D" | "182D" | string;
  is_t0_liquid: boolean;
  state_tax_exempt: boolean;
  annual_gross_yield_cents: number;
  annual_gross_yield_usd: number;
  annual_federal_tax_cents: number;
  annual_federal_tax_usd: number;
  annual_state_tax_cents: number;
  annual_state_tax_usd: number;
  annual_after_tax_yield_cents: number;
  annual_after_tax_yield_usd: number;
  state_tax_saved_cents: number;
  state_tax_saved_usd: number;
  maturity_days?: number | null;
  maturity_date?: string | null;
  day_count_convention?: "ACT/360" | "ACT/365" | string;
  tbill_discount_price_per_100?: number | null;
  tbill_bond_equivalent_yield_pct?: number | null;
  tbill_maturity_face_value_cents?: number | null;
  tbill_maturity_face_value_usd?: number | null;
  tbill_maturity_discount_cents?: number | null;
  tbill_maturity_discount_usd?: number | null;
  [extra: string]: unknown;
}

/**
 * Directed cash sweep transfer instruction inside `TreasurySweepResponse.transfers` (`treasury-1.0`).
 * Every transfer conserves total cash identically (`pre + inflows - outflows === post`, `0c` drift).
 */
export interface TreasuryTransferRow {
  transfer_id: string;
  from_account_id: string;
  from_account_name: string;
  from_institution: string;
  from_account_type: string;
  from_gl_account_code: string;
  to_account_id: string;
  to_account_name: string;
  to_institution: string;
  to_account_type: string;
  to_gl_account_code: string;
  amount_cents: number;
  amount_usd: number;
  settlement_rail: string;
  settlement_timing: string;
  purpose: string;
  [extra: string]: unknown;
}

/**
 * Balanced double-entry CPA treasury sweep journal line inside
 * `TreasurySweepResponse.journal_entries` (`treasury-1.0`).
 */
export interface TreasuryJournalEntry {
  entry_date: string;
  account_code: string;
  account_name: string;
  account_type: "ASSET" | "LIABILITY" | "EQUITY" | "REVENUE" | "EXPENSE" | string;
  debit_cents: number;
  credit_cents: number;
  debit_usd: number;
  credit_usd: number;
  memo: string;
  /** Verbatim [treasury:...] / [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Corporate Treasury FDIC Sweep & US T-Bill Optimizer response
 * (`treasury-1.0`, POST /api/v1/seller/treasury-sweep).
 * Enforces exact `0c` total-cash sweep conservation (`sweep_conservation_verified`),
 * exact `0c` per-account transfer conservation (`transfer_conservation_verified`),
 * FDIC `$250k` per-charter cap compliance (`fdic_compliance_verified`), T+0 operating
 * liquidity floor compliance (`liquidity_floor_verified`), state-tax-exempt US Treasury
 * TEY yield optimization, balanced CPA GL entries (`journal_balanced`), and an
 * RFC-6962 `treasury_merkle_root`.
 */
export interface TreasurySweepResponse {
  schema_version: string;
  shop_name: string;
  as_of_date: string;
  generated_at?: string;
  status: "OPTIMIZED" | "SWEEP_ACTION_RECOMMENDED" | "FDIC_RISK_CRITICAL" | string;
  summary: string;
  summary_text: string;
  policy: Record<string, unknown>;
  pre_sweep_summary: TreasuryPreSweepSummary;
  post_sweep_summary: TreasuryPostSweepSummary;
  pre_sweep_accounts: TreasuryAccountRow[];
  post_sweep_allocations: TreasuryAccountRow[];
  transfers: TreasuryTransferRow[];
  journal_entries: TreasuryJournalEntry[];
  total_debits_cents?: number;
  total_credits_cents?: number;
  total_debits_usd: number;
  total_credits_usd: number;
  alerts: Array<Record<string, unknown>>;
  /** True iff total cash pre-sweep equals total cash post-sweep to exact `0c`. */
  sweep_conservation_verified: boolean;
  /** True iff `pre + inflows - outflows === post` per account and net transfer sum is `0c`. */
  transfer_conservation_verified: boolean;
  /** True iff post-sweep uninsured exposure across all FDIC bank charters is `$0.00` (`0c`). */
  fdic_compliance_verified: boolean;
  /** True iff post-sweep T+0 liquidity meets or exceeds the policy liquidity floor. */
  liquidity_floor_verified: boolean;
  /** True iff CPA treasury sweep journal debits equal credits to exact `0c`. */
  journal_balanced: boolean;
  merkle_leaf_count?: number;
  /** 64-hex-char RFC-6962 SHA-256 Merkle root sealing pre/post allocations, transfers & GL entries. */
  treasury_merkle_root: string;
  rendered_markdown: string;
  deterministic?: boolean;
  offline?: boolean;
  free?: boolean;
  [extra: string]: unknown;
}

/**
 * Portfolio-level ASC 330 inventory cost-flow totals for a single valuation method
 * (`FIFO`, `LIFO`, or `WEIGHTED_AVERAGE`) inside `InventoryCostingResponse.method_comparison`
 * and `reporting_summary` (`invcost-1.0`).
 */
export interface InventoryMethodTotals {
  method: "FIFO" | "LIFO" | "WEIGHTED_AVERAGE" | string;
  opening_units: number;
  purchased_units: number;
  gafs_units: number;
  sold_units: number;
  ending_units: number;
  opening_inventory_cents: number;
  opening_inventory_usd: number;
  purchases_cents: number;
  purchases_usd: number;
  gafs_cents: number;
  gafs_usd: number;
  cogs_cents: number;
  cogs_usd: number;
  gross_ending_inventory_cents: number;
  gross_ending_inventory_usd: number;
  lcnrv_writedown_cents: number;
  lcnrv_writedown_usd: number;
  net_ending_inventory_cents: number;
  net_ending_inventory_usd: number;
  gafs_conservation_verified: boolean;
  lcnrv_conservation_verified: boolean;
  sku_count?: number;
  writedown_sku_count?: number;
  stockout_sku_count?: number;
  lifo_reserve_cents?: number;
  lifo_reserve_usd?: number;
  lifo_tax_shield_cents?: number;
  lifo_tax_shield_usd?: number;
  marginal_tax_rate_pct?: number;
  [extra: string]: unknown;
}

/**
 * Per-SKU ASC 330 perpetual FIFO / LIFO / WAC cost-flow & ASC 330-10-35 LCNRV write-down
 * audit row inside `InventoryCostingResponse.skus` (`invcost-1.0`).
 */
export interface InventorySkuBreakdown {
  sku: string;
  name: string;
  category: string;
  reporting_method: "FIFO" | "LIFO" | "WEIGHTED_AVERAGE" | string;
  transaction_count: number;
  opening_units: number;
  purchased_units: number;
  gafs_units: number;
  sold_units: number;
  ending_units: number;
  opening_inventory_cents: number;
  opening_inventory_usd: number;
  purchases_cents: number;
  purchases_usd: number;
  gafs_cents: number;
  gafs_usd: number;
  nrv_provided: boolean;
  est_selling_price_cents: number | null;
  est_selling_price_usd: number | null;
  selling_disposal_cost_cents: number | null;
  selling_disposal_cost_usd: number | null;
  nrv_per_unit_cents: number | null;
  nrv_per_unit_usd: number | null;
  total_nrv_cents: number | null;
  total_nrv_usd: number | null;
  first_lot_unit_cost_cents: number;
  first_lot_unit_cost_usd: number;
  latest_lot_unit_cost_cents: number;
  latest_lot_unit_cost_usd: number;
  unit_cost_inflation_pct: number;
  lifo_reserve_cents: number;
  lifo_reserve_usd: number;
  cogs_cents: number;
  cogs_usd: number;
  gross_ending_inventory_cents: number;
  gross_ending_inventory_usd: number;
  lcnrv_writedown_cents: number;
  lcnrv_writedown_usd: number;
  net_ending_inventory_cents: number;
  net_ending_inventory_usd: number;
  ending_unit_cost_usd: number;
  ending_layers: Array<Record<string, unknown>>;
  methods: Record<string, Record<string, unknown>>;
  gafs_conservation_verified: boolean;
  unit_conservation_verified: boolean;
  lifo_reserve_verified: boolean;
  lcnrv_conservation_verified: boolean;
  [extra: string]: unknown;
}

/**
 * Balanced double-entry CPA ASC 330 inventory costing & LCNRV write-down journal line
 * inside `InventoryCostingResponse.journal_entries` (`invcost-1.0`).
 */
export interface InventoryJournalEntry {
  entry_type: "COGS_RECOGNITION" | "LCNRV_WRITEDOWN" | string;
  account_code: string;
  account_name: string;
  account_type: "ASSET" | "CONTRA_ASSET" | "LIABILITY" | "EQUITY" | "REVENUE" | "EXPENSE" | string;
  debit_cents: number;
  credit_cents: number;
  debit_usd: number;
  credit_usd: number;
  memo: string;
  /** Verbatim [invcost:...] / [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * ASC 330 Inventory Costing (FIFO / LIFO / WAC) & LCNRV Audit Engine response
 * (`invcost-1.0`, POST /api/v1/seller/inventory-costing).
 * Enforces exact `0c` Goods Available for Sale conservation across all 3 methods
 * (`Opening + Purchases === COGS + Ending`, `gafs_conservation_verified`), exact per-SKU
 * unit conservation (`unit_conservation_verified`), exact LIFO Reserve duality
 * (`FIFO_End - LIFO_End === LIFO_COGS - FIFO_COGS`, `lifo_reserve_verified`), exact
 * ASC 330-10-35 LCNRV carrying-value conservation (`lcnrv_conservation_verified`),
 * balanced CPA GL entries (`journal_balanced`), and an RFC-6962 `invcost_merkle_root`.
 */
export interface InventoryCostingResponse {
  schema_version: string;
  shop_name: string;
  period: string;
  reporting_method: "FIFO" | "LIFO" | "WEIGHTED_AVERAGE" | string;
  marginal_tax_rate_pct?: number;
  generated_at?: string;
  status: "AUDIT_READY" | "WRITEDOWN_ACTION_REQUIRED" | string;
  summary: string;
  summary_text: string;
  method_comparison: Record<string, InventoryMethodTotals>;
  lifo_reserve_usd: number;
  lifo_reserve_cents: number;
  lifo_tax_shield_usd: number;
  lifo_tax_shield_cents?: number;
  reporting_summary: InventoryMethodTotals;
  skus: InventorySkuBreakdown[];
  journal_entries: InventoryJournalEntry[];
  total_debits_cents?: number;
  total_credits_cents?: number;
  total_debits_usd: number;
  total_credits_usd: number;
  alerts: Array<Record<string, unknown>>;
  /** True iff `Opening + Purchases === COGS + Ending` holds to exact `0c` across FIFO, LIFO & WAC. */
  gafs_conservation_verified: boolean;
  /** True iff `opening_units + purchased_units - sold_units === ending_units` on every SKU. */
  unit_conservation_verified: boolean;
  /** True iff `FIFO_End - LIFO_End === LIFO_COGS - FIFO_COGS === lifo_reserve_cents` (`0c` drift). */
  lifo_reserve_verified: boolean;
  /** True iff `gross_ending_inventory - lcnrv_writedown === net_ending_inventory` (`0c` drift) across all SKUs & methods. */
  lcnrv_conservation_verified: boolean;
  /** True iff CPA inventory costing & LCNRV journal debits equal credits to exact `0c`. */
  journal_balanced: boolean;
  merkle_leaf_count?: number;
  /** 64-hex-char RFC-6962 SHA-256 Merkle root sealing method totals, SKU layers & GL entries. */
  invcost_merkle_root: string;
  rendered_markdown: string;
  deterministic?: boolean;
  offline?: boolean;
  free?: boolean;
  [extra: string]: unknown;
}

/**
 * Book-to-Tax Schedule M-1 reconciliation bridge inside `TaxProvisionResponse.m1_bridge`
 * (`taxprov-1.0`). Enforces exact `0c` conservation:
 * `pre_tax_book_income + net_permanent_diff + net_temporary_diff === taxable_income`,
 * and IRC §164 federal deductibility of current state income tax:
 * `federal_taxable_income === max(0, taxable_income - current_state_tax)`.
 */
export interface TaxProvisionM1Bridge {
  pre_tax_book_income_cents: number;
  pre_tax_book_income_usd: number;
  permanent_differences: Array<Record<string, unknown>>;
  net_permanent_diff_cents: number;
  net_permanent_diff_usd: number;
  temporary_differences: Array<Record<string, unknown>>;
  net_temporary_diff_cents: number;
  net_temporary_diff_usd: number;
  taxable_income_cents: number;
  taxable_income_usd: number;
  federal_taxable_income_cents: number;
  federal_taxable_income_usd: number;
  nol_generated_cents: number;
  nol_generated_usd: number;
  /** True iff Schedule M-1 bridge reconciles pre-tax book income to taxable income to exact `0c`. */
  m1_bridge_verified: boolean;
  [extra: string]: unknown;
}

/**
 * ASC 740 current, deferred, and total income tax provision summary inside
 * `TaxProvisionResponse.provision_summary` (`taxprov-1.0`). Enforces exact `0c` conservation:
 * `current_tax_net_cents + net_deferred_tax_expense_cents === total_tax_provision_cents`.
 */
export interface TaxProvisionSummary {
  federal_statutory_rate_pct: number;
  blended_state_rate_pct: number;
  net_state_rate_pct: number;
  combined_statutory_rate_pct: number;
  pre_tax_book_income_cents: number;
  pre_tax_book_income_usd: number;
  net_permanent_diff_cents: number;
  net_permanent_diff_usd: number;
  net_temporary_diff_cents: number;
  net_temporary_diff_usd: number;
  taxable_income_cents: number;
  taxable_income_usd: number;
  federal_taxable_income_cents: number;
  federal_taxable_income_usd: number;
  nol_generated_cents: number;
  nol_generated_usd: number;
  current_federal_tax_gross_cents: number;
  current_federal_tax_gross_usd: number;
  rd_credit_gross_cents: number;
  rd_credit_gross_usd: number;
  rd_credit_applied_current_cents: number;
  rd_credit_applied_current_usd: number;
  current_federal_tax_net_cents: number;
  current_federal_tax_net_usd: number;
  current_state_tax_cents: number;
  current_state_tax_usd: number;
  current_tax_gross_cents: number;
  current_tax_gross_usd: number;
  current_tax_net_cents: number;
  current_tax_net_usd: number;
  temp_dta_cents: number;
  temp_dta_usd: number;
  nol_dta_cents: number;
  nol_dta_usd: number;
  rd_credit_carryforward_dta_cents: number;
  rd_credit_carryforward_dta_usd: number;
  gross_dta_cents: number;
  gross_dta_usd: number;
  valuation_allowance_cents: number;
  valuation_allowance_usd: number;
  total_dta_cents: number;
  total_dta_usd: number;
  total_dtl_cents: number;
  total_dtl_usd: number;
  net_deferred_tax_position_cents: number;
  net_deferred_tax_position_usd: number;
  net_deferred_tax_expense_cents: number;
  net_deferred_tax_expense_usd: number;
  total_tax_provision_cents: number;
  total_tax_provision_usd: number;
  effective_tax_rate_pct: number;
  etr_vs_federal_bps: number;
  etr_vs_combined_bps: number;
  net_income_after_tax_cents: number;
  net_income_after_tax_usd: number;
  required_annual_safe_harbor_cents: number;
  required_annual_safe_harbor_usd: number;
  total_estimated_payments_ytd_cents: number;
  total_estimated_payments_ytd_usd: number;
  q4_cash_due_cents: number;
  q4_cash_due_usd: number;
  remaining_safe_harbor_due_cents: number;
  remaining_safe_harbor_due_usd: number;
  extension_true_up_due_cents: number;
  extension_true_up_due_usd: number;
  overpayment_refund_cents: number;
  overpayment_refund_usd: number;
  safe_harbor_method: string;
  is_large_corp: boolean;
  [extra: string]: unknown;
}

/**
 * Single IRC §6655 quarterly estimated corporate tax safe-harbor installment row
 * inside `TaxProvisionResponse.quarterly_schedule` (`taxprov-1.0`). Apportioned via
 * Hamilton Largest-Remainder with exact `0c` residual across Q1–Q4.
 */
export interface TaxProvisionQuarterlyRow {
  quarter: "Q1" | "Q2" | "Q3" | "Q4" | string;
  quarter_number: number;
  due_date: string;
  required_cents: number;
  required_usd: number;
  paid_cents: number;
  paid_usd: number;
  quarter_variance_cents: number;
  quarter_variance_usd: number;
  cumulative_required_cents: number;
  cumulative_required_usd: number;
  cumulative_paid_cents: number;
  cumulative_paid_usd: number;
  cumulative_shortfall_cents: number;
  cumulative_shortfall_usd: number;
  cumulative_overpayment_cents: number;
  cumulative_overpayment_usd: number;
  remaining_due_cents: number;
  remaining_due_usd: number;
  status: "PAID" | "DUE" | "SHORTFALL" | "OVERPAID" | string;
  [extra: string]: unknown;
}

/**
 * Balanced double-entry CPA ASC 740 income tax provision & DTA/DTL journal line
 * inside `TaxProvisionResponse.journal_entries` (`taxprov-1.0`).
 */
export interface TaxProvisionJournalEntry {
  entry_date?: string;
  entry_type:
    | "CURRENT_TAX_FEDERAL"
    | "CURRENT_TAX_STATE"
    | "DEFERRED_TAX"
    | "VALUATION_ALLOWANCE"
    | string;
  account_code: string;
  account_name: string;
  account_type: "ASSET" | "CONTRA_ASSET" | "LIABILITY" | "EQUITY" | "REVENUE" | "EXPENSE" | string;
  debit_cents: number;
  credit_cents: number;
  debit_usd: number;
  credit_usd: number;
  memo: string;
  /** Verbatim [taxprov:...] / [file:line] citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * ASC 740 Corporate Tax Provision, Schedule M-1, DTA/DTL & IRC §41 R&D Tax Credit
 * response (`taxprov-1.0`, POST /api/v1/seller/tax-provision).
 * Enforces exact `0c` Book-to-Tax M-1 conservation (`m1_bridge_verified`), exact `0c`
 * current + deferred provision conservation (`provision_conservation_verified`), exact
 * ASC 740-10-50-12 ETR bridge (`etr_reconciliation_verified`), IRC §41 ASC 14%/6%
 * & QSB `$500k` payroll-offset capping (`rd_credit_detail`), exact IRC §6655 Hamilton
 * quarterly safe-harbor conservation (`quarterly_schedule_verified`), balanced CPA GL
 * entries (`journal_balanced`), and an RFC-6962 `taxprov_merkle_root`.
 */
export interface TaxProvisionResponse {
  schema_version: string;
  shop_name: string;
  tax_year: number;
  generated_at?: string;
  status: "PROVISION_READY" | "ESTIMATED_PAYMENT_DUE" | "NOL_BENEFIT_POSITION" | string;
  summary: string;
  summary_text: string;
  m1_bridge: TaxProvisionM1Bridge;
  provision_summary: TaxProvisionSummary;
  etr_reconciliation: Record<string, unknown>;
  rd_credit_detail: Record<string, unknown>;
  quarterly_schedule: TaxProvisionQuarterlyRow[];
  journal_entries: TaxProvisionJournalEntry[];
  total_debits_cents: number;
  total_credits_cents: number;
  total_debits_usd: number;
  total_credits_usd: number;
  alerts: Array<Record<string, unknown>>;
  /** True iff Schedule M-1 book-to-tax bridge reconciles to exact `0c`. */
  m1_bridge_verified: boolean;
  /** True iff current + deferred tax provision equals total ASC 740 provision to exact `0c`. */
  provision_conservation_verified: boolean;
  /** True iff ASC 740-10-50-12 statutory-to-effective tax rate bridge reconciles to `0c`. */
  etr_reconciliation_verified: boolean;
  /** True iff IRC §6655 Hamilton quarterly installments sum to annual required safe harbor (`0c`). */
  quarterly_schedule_verified: boolean;
  /** True iff CPA ASC 740 tax provision journal debits equal credits to exact `0c`. */
  journal_balanced: boolean;
  merkle_leaf_count: number;
  /** 64-hex-char RFC-6962 SHA-256 Merkle root sealing M-1 bridge, DTA/DTL, ETR, R&D credit & GL entries. */
  taxprov_merkle_root: string;
  rendered_markdown: string;
  deterministic?: boolean;
  offline?: boolean;
  free?: boolean;
  [extra: string]: unknown;
}

/**
 * One live-composed corporate-finance pillar card inside `BoardPackResponse.pillars`
 * (`boardpack-1.0`), carrying the child engine's status, rubric points, KPIs, and
 * 64-hex RFC-6962 Merkle root & leaf hash.
 */
export interface BoardPackPillarCard {
  pillar_id: string;
  engine_id: string;
  pillar_name: string;
  category: string;
  schema_version: string;
  status: string;
  verified: boolean;
  verification_checks: Record<string, boolean>;
  earned_points: number;
  max_points: number;
  score_pct: number;
  alert_count: number;
  critical_alert_count: number;
  high_alert_count: number;
  /** 64-hex-char RFC-6962 SHA-256 root emitted (or canonically derived) by this child engine. */
  merkle_root: string;
  merkle_root_source: string;
  kpis: Record<string, unknown>;
  summary: string;
  used_custom_override?: boolean;
  /** Domain-separated RFC-6962 leaf hash (`SHA-256(0x00 || JCS(pillar_commitment))`). */
  merkle_leaf_hash: string;
  [extra: string]: unknown;
}

/**
 * Ranked boardroom resolution / governance motion inside `BoardPackResponse.board_resolutions`
 * (`boardpack-1.0`) with verbatim evidence citations preserved untouched.
 */
export interface BoardPackResolution {
  rank: number;
  resolution_id: string;
  pillar_id: string;
  severity: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW" | string;
  severity_rank: number;
  title: string;
  impact_usd_cents: number;
  impact_usd: number;
  recommended_motion: string;
  owner: string;
  target_timeline: string;
  /** Verbatim `[engine:code]` evidence citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * Merkle-of-Merkles RFC-6962 cryptographic provenance chain inside
 * `BoardPackResponse.merkle_chain` (`boardpack-1.0`), binding all 8 child engine
 * 64-hex Merkle roots (5 native + 3 derived canonical SHA-256) with `O(log 8) = 3`-step
 * inclusion proofs (`merkle_proof`) into a single boardroom master root.
 */
export interface BoardPackMerkleChain {
  algorithm: string;
  domain_separation: {
    leaf_prefix_hex: string;
    node_prefix_hex: string;
  };
  leaf_count: number;
  tree_depth: number;
  /** 64-hex-char RFC-6962 master Merkle root committing over all 8 child engine roots. */
  board_pack_merkle_root: string;
  native_root_count: number;
  derived_root_count: number;
  pillar_commitments: Array<Record<string, unknown>>;
  /** True iff all 8 child roots & O(log 8) inclusion proofs recompute identically to `board_pack_merkle_root`. */
  verified: boolean;
  [extra: string]: unknown;
}

/**
 * 8-Engine Board Pack Orchestrator & Merkle-of-Merkles Governance Packet response
 * (`boardpack-1.0`, POST /api/v1/seller/board-pack).
 * Composes 8 deterministic Omni-One corporate-finance engines live
 * (`financial_statements`, `subscription_metrics`, `cash_runway`, `cap_table`,
 * `debt_covenants`, `treasury_sweep`, `rev_rec`, `intercompany_consolidation`)
 * into a transparent 100-point Board Readiness rubric (`governance_score`,
 * `governance_grade`, `governance_rubric`), ranked `board_resolutions`, an 8-leaf
 * RFC-6962 Merkle-of-Merkles provenance chain (`merkle_chain`, `board_pack_merkle_root`),
 * and an optional zero-CDN strict-CSP printable HTML packet (`rendered_html`,
 * `strict_csp_html_verified`).
 */
export interface BoardPackResponse {
  schema_version: string;
  company_name: string;
  quarter: string;
  prepared_for: string;
  generated_at?: string;
  status: "BOARD_READY" | "ACTION_ITEMS_REQUIRED" | "CRITICAL_GOVERNANCE_ALERT" | string;
  governance_score: number;
  governance_grade: "A+" | "A" | "A-" | "B+" | "B" | "B-" | "C+" | "C" | "D" | "F" | string;
  summary: string;
  summary_text: string;
  pillar_count: number;
  pillars: BoardPackPillarCard[];
  governance_rubric: Array<Record<string, unknown>>;
  board_resolutions: BoardPackResolution[];
  executive_kpis: Record<string, unknown>;
  merkle_chain: BoardPackMerkleChain;
  /** 64-hex-char RFC-6962 Merkle-of-Merkles master root sealing all 8 child engines. */
  board_pack_merkle_root: string;
  /** True iff all 8 live-composed sub-engines passed every internal conservation & GL invariant. */
  all_subengines_verified: boolean;
  /** True iff the 8-leaf RFC-6962 Merkle-of-Merkles chain & all O(log 8) proofs verify identically. */
  merkle_chain_verified: boolean;
  /** True iff `governance_score` matches the exact sum of transparent 100-point rubric pillars (`0..100`). */
  governance_score_valid: boolean;
  /** True iff `rendered_html` enforces zero-CDN strict-CSP (`default-src 'none'`) or HTML was omitted. */
  strict_csp_html_verified: boolean;
  rendered_markdown: string;
  rendered_html?: string | null;
  deterministic?: boolean;
  offline?: boolean;
  free?: boolean;
  [extra: string]: unknown;
}

/**
 * Portfolio-level ASC 842 / IFRS 16 lease balance sheet, expense, maturity, and
 * weighted-average footnote summary inside `LeaseAccountingResponse.portfolio_summary`
 * (`lease842-1.0`).
 */
export interface LeasePortfolioSummary {
  lease_count: number;
  operating_lease_count: number;
  finance_lease_count: number;
  total_initial_rou_asset_cents: number;
  total_initial_rou_asset_usd: number;
  total_initial_lease_liability_cents: number;
  total_initial_lease_liability_usd: number;
  operating_initial_rou_asset_cents: number;
  operating_initial_rou_asset_usd: number;
  operating_initial_lease_liability_cents: number;
  operating_initial_lease_liability_usd: number;
  finance_initial_rou_asset_cents: number;
  finance_initial_rou_asset_usd: number;
  finance_initial_lease_liability_cents: number;
  finance_initial_lease_liability_usd: number;
  short_term_liability_cents: number;
  short_term_liability_usd: number;
  long_term_liability_cents: number;
  long_term_liability_usd: number;
  report_month_ending_rou_asset_cents: number;
  report_month_ending_rou_asset_usd: number;
  report_month_ending_liability_cents: number;
  report_month_ending_liability_usd: number;
  report_month_short_term_liability_cents: number;
  report_month_short_term_liability_usd: number;
  report_month_long_term_liability_cents: number;
  report_month_long_term_liability_usd: number;
  total_undiscounted_payments_cents: number;
  total_undiscounted_payments_usd: number;
  total_imputed_interest_cents: number;
  total_imputed_interest_usd: number;
  total_initial_direct_costs_cents: number;
  total_initial_direct_costs_usd: number;
  total_lease_incentives_cents: number;
  total_lease_incentives_usd: number;
  total_lifetime_lease_cost_cents: number;
  total_lifetime_lease_cost_usd: number;
  weighted_avg_remaining_term_months: number;
  weighted_avg_remaining_term_years: number;
  weighted_avg_discount_rate_pct: number;
  operating_weighted_avg_term_months: number;
  operating_weighted_avg_discount_rate_pct: number;
  finance_weighted_avg_term_months: number;
  finance_weighted_avg_discount_rate_pct: number;
  period_total_lease_expense_cents: number;
  period_total_lease_expense_usd: number;
  period_operating_lease_expense_cents: number;
  period_operating_lease_expense_usd: number;
  period_finance_interest_expense_cents: number;
  period_finance_interest_expense_usd: number;
  period_finance_rou_amortization_cents: number;
  period_finance_rou_amortization_usd: number;
  period_cash_outflow_cents: number;
  period_cash_outflow_usd: number;
  period_principal_reduction_cents: number;
  period_principal_reduction_usd: number;
  [extra: string]: unknown;
}

/**
 * Per-lease ASC 842 / IFRS 16 amortization, ROU asset rollforward, free-rent
 * straight-line expense, and conservation status row inside
 * `LeaseAccountingResponse.leases` (`lease842-1.0`).
 */
export interface LeaseScheduleSummary {
  lease_id: string;
  name: string;
  lessor: string;
  classification: "OPERATING" | "FINANCE" | string;
  term_months: number;
  base_monthly_rent_cents: number;
  base_monthly_rent_usd: number;
  annual_escalation_pct: number;
  free_rent_months: number[];
  free_rent_month_count: number;
  ibr_annual_pct: number;
  monthly_discount_rate_pct: number;
  initial_direct_costs_cents: number;
  initial_direct_costs_usd: number;
  lease_incentives_cents: number;
  lease_incentives_usd: number;
  initial_lease_liability_cents: number;
  initial_lease_liability_usd: number;
  initial_rou_asset_cents: number;
  initial_rou_asset_usd: number;
  short_term_liability_cents: number;
  short_term_liability_usd: number;
  long_term_liability_cents: number;
  long_term_liability_usd: number;
  report_month_short_term_liability_cents: number;
  report_month_short_term_liability_usd: number;
  report_month_long_term_liability_cents: number;
  report_month_long_term_liability_usd: number;
  total_undiscounted_payments_cents: number;
  total_undiscounted_payments_usd: number;
  total_imputed_interest_cents: number;
  total_imputed_interest_usd: number;
  total_lease_cost_cents: number;
  total_lease_cost_usd: number;
  total_principal_reduction_cents: number;
  total_principal_reduction_usd: number;
  total_rou_amortization_cents: number;
  total_rou_amortization_usd: number;
  total_expense_cents: number;
  total_expense_usd: number;
  free_rent_accretion_months: number[];
  total_accretion_cents: number;
  total_accretion_usd: number;
  has_escalation_step_up: boolean;
  period_1_snapshot: Record<string, unknown>;
  report_month_snapshot: Record<string, unknown>;
  maturity_buckets: Record<string, unknown>;
  amortization_schedule: Array<Record<string, unknown>>;
  /** True iff lease liability pays down penny-exactly to `0c` at lease end. */
  liability_conservation_verified: boolean;
  /** True iff ROU asset amortizes penny-exactly to `0c` at lease end. */
  rou_conservation_verified: boolean;
  /** True iff operating lease straight-line expense conserves total net lease cost to `0c`. */
  straight_line_verified: boolean;
  /** True iff undiscounted maturity buckets less imputed interest equal PV lease liability (`0c`). */
  maturity_tieout_verified: boolean;
  /** True iff ST (`<=12m`) + LT (`>12m`) liability equals total lease liability (`0c`). */
  liability_split_verified: boolean;
  [extra: string]: unknown;
}

/**
 * ASC 842-20-50-6 undiscounted future lease payment maturity bucket & tie-out row
 * (`Year 1`..`Year 5`, `Thereafter`, `Total Undiscounted Lease Payments`,
 * `Less: Imputed Interest`, `Total Lease Liabilities (Present Value)`) inside
 * `LeaseAccountingResponse.maturity_schedule` (`lease842-1.0`).
 */
export interface LeaseMaturityBucket {
  bucket: string;
  bucket_code: string;
  row_type: "MATURITY_BUCKET" | "SUBTOTAL" | "RECONCILIATION" | "TIE_OUT" | string;
  operating_cents: number;
  operating_usd: number;
  finance_cents: number;
  finance_usd: number;
  total_cents: number;
  total_usd: number;
  [extra: string]: unknown;
}

/**
 * Balanced double-entry CPA ASC 842 lease accounting journal line inside
 * `LeaseAccountingResponse.journal_entries` (`lease842-1.0`).
 */
export interface LeaseJournalEntry {
  entry_type:
    | "INITIAL_RECOGNITION_OPERATING"
    | "INITIAL_RECOGNITION_FINANCE"
    | "OPERATING_LEASE_PERIOD"
    | "FINANCE_LEASE_PERIOD"
    | string;
  entry_group: "INITIAL_RECOGNITION" | "PERIOD_ENTRY" | string;
  entry_date: string;
  account_code: string;
  account_name: string;
  account_type: "ASSET" | "CONTRA_ASSET" | "LIABILITY" | "EQUITY" | "REVENUE" | "EXPENSE" | string;
  debit_cents: number;
  debit_usd: number;
  credit_cents: number;
  credit_usd: number;
  memo: string;
  /** Verbatim `[lease842:...]` / `[file:line]` citation — never stripped. */
  citation: string;
  [extra: string]: unknown;
}

/**
 * ASC 842 / IFRS 16 Lease Accounting Engine response
 * (`lease842-1.0`, POST /api/v1/seller/lease-accounting).
 * Enforces 6 exact `0c` conservation proofs:
 *  1. `liability_conservation_verified`: lease liability pays down to exact `0c`
 *  2. `rou_conservation_verified`: ROU asset amortizes to exact `0c`
 *  3. `straight_line_verified`: operating lease straight-line expense conserves total net cost
 *     across free-rent abatements & rent escalations (`0c` drift)
 *  4. `maturity_tieout_verified`: ASC 842-20-50-6 maturity buckets minus imputed interest equal
 *     PV lease liability (`0c` drift)
 *  5. `liability_split_verified`: Short-Term (`<=12m`) + Long-Term (`>12m`) === total liability
 *  6. `journal_balanced`: CPA ASC 842 GL debits equal credits (`0c` drift)
 * Sealed under RFC-6962 `lease842_merkle_root`.
 */
export interface LeaseAccountingResponse {
  schema_version: string;
  shop_name: string;
  as_of_period: string;
  report_month_index: number;
  generated_at?: string;
  status: "ASC842_COMPLIANT" | "REVIEW_REQUIRED" | string;
  summary: string;
  summary_text: string;
  portfolio_summary: LeasePortfolioSummary;
  leases: LeaseScheduleSummary[];
  maturity_schedule: LeaseMaturityBucket[];
  journal_entries: LeaseJournalEntry[];
  total_debits_cents: number;
  total_credits_cents: number;
  total_debits_usd: number;
  total_credits_usd: number;
  alerts: Array<Record<string, unknown>>;
  /** True iff every lease liability amortizes penny-exactly to `0c` at lease end. */
  liability_conservation_verified: boolean;
  /** True iff every Right-of-Use (ROU) asset amortizes penny-exactly to `0c` at lease end. */
  rou_conservation_verified: boolean;
  /** True iff operating lease straight-line cost equals total net undiscounted payments + IDC - incentives (`0c`). */
  straight_line_verified: boolean;
  /** True iff ASC 842-20-50-6 maturity footnote buckets less imputed interest tie to PV lease liability (`0c`). */
  maturity_tieout_verified: boolean;
  /** True iff Short-Term (`<=12m`) + Long-Term (`>12m`) lease liability equals total liability (`0c`). */
  liability_split_verified: boolean;
  /** True iff CPA ASC 842 journal debits equal credits to exact `0c`. */
  journal_balanced: boolean;
  merkle_leaf_count: number;
  /** 64-hex-char RFC-6962 SHA-256 Merkle root sealing lease schedules, maturity footnote & GL entries. */
  lease842_merkle_root: string;
  rendered_markdown: string;
  deterministic?: boolean;
  offline?: boolean;
  free?: boolean;
  [extra: string]: unknown;
}

/**
 * CAPM Cost of Equity and Weighted Average Cost of Capital (WACC) derivation inside
 * `ValuationResponse.wacc_breakdown` (`valuation-1.0`).
 */
export interface ValuationWaccBreakdown {
  risk_free_rate_pct: number;
  equity_risk_premium_pct: number;
  beta: number;
  size_premium_pct: number;
  cost_of_equity_pct: number;
  pre_tax_cost_of_debt_pct: number;
  tax_rate_pct: number;
  after_tax_cost_of_debt_pct: number;
  equity_weight_pct: number;
  debt_weight_pct: number;
  computed_capm_wacc_pct: number;
  wacc_override_applied: boolean;
  wacc_pct: number;
  wacc_display_pct: number;
  wacc_decimal: number;
  [extra: string]: unknown;
}

/**
 * Single explicit forecast year inside `ValuationResponse.projections` (`valuation-1.0`).
 * Enforces exact `0c` Unlevered Free Cash Flow conservation:
 * `nopat_cents + da_cents - capex_cents - nwc_change_cents === ufcf_cents`.
 */
export interface ValuationYearProjection {
  year: number;
  revenue_cents: number;
  revenue_usd: number;
  revenue_growth_pct: number;
  ebitda_margin_pct: number;
  ebitda_cents: number;
  ebitda_usd: number;
  da_pct_of_rev: number;
  da_cents: number;
  da_usd: number;
  ebit_cents: number;
  ebit_usd: number;
  effective_tax_rate_pct: number;
  taxes_cents: number;
  taxes_usd: number;
  nopat_cents: number;
  nopat_usd: number;
  capex_pct_of_rev: number;
  capex_cents: number;
  capex_usd: number;
  nwc_change_cents: number;
  nwc_change_usd: number;
  ufcf_cents: number;
  ufcf_usd: number;
  discount_factor: number;
  pv_ufcf_cents: number;
  pv_ufcf_usd: number;
  /** True iff `nopat_cents + da_cents - capex_cents - nwc_change_cents === ufcf_cents` (`0c`). */
  ufcf_conservation_verified: boolean;
  [extra: string]: unknown;
}

/**
 * Dual-method 5-year DCF Enterprise Value, EV-to-Equity Value bridge, implied multiples,
 * Rule of 40 diagnostics, and weighted Football Field range inside
 * `ValuationResponse.dcf_summary` (`valuation-1.0`).
 */
export interface ValuationDcfSummary {
  forecast_years: number;
  wacc_pct: number;
  wacc_display_pct: number;
  terminal_growth_pct: number;
  exit_ebitda_multiple: number;
  ltm_revenue_cents: number;
  ltm_revenue_usd: number;
  ltm_ebitda_cents: number;
  ltm_ebitda_usd: number;
  ltm_sde_cents: number;
  ltm_sde_usd: number;
  pv_explicit_ufcf_cents: number;
  pv_explicit_ufcf_usd: number;
  gordon_tv_cents: number;
  gordon_tv_usd: number;
  pv_gordon_tv_cents: number;
  pv_gordon_tv_usd: number;
  ev_gordon_cents: number;
  ev_gordon_usd: number;
  gordon_equity_value_cents: number;
  gordon_equity_value_usd: number;
  gordon_share_price_usd: number;
  exit_mult_tv_cents: number;
  exit_mult_tv_usd: number;
  pv_exit_mult_tv_cents: number;
  pv_exit_mult_tv_usd: number;
  ev_exit_mult_cents: number;
  ev_exit_mult_usd: number;
  exit_mult_equity_value_cents: number;
  exit_mult_equity_value_usd: number;
  exit_mult_share_price_usd: number;
  pv_blended_tv_cents: number;
  pv_blended_tv_usd: number;
  blended_ev_cents: number;
  blended_ev_usd: number;
  total_debt_cents: number;
  total_debt_usd: number;
  cash_cents: number;
  cash_usd: number;
  net_debt_cents: number;
  net_debt_usd: number;
  fully_diluted_shares: number;
  blended_equity_value_cents: number;
  blended_equity_value_usd: number;
  implied_share_price_usd: number;
  tv_share_of_ev_pct: number;
  gordon_tv_share_of_ev_pct: number;
  exit_mult_tv_share_of_ev_pct: number;
  implied_ltm_ev_rev: number;
  implied_ltm_ev_ebitda: number;
  implied_ltm_ev_sde: number;
  y1_revenue_growth_pct: number;
  ltm_ebitda_margin_pct: number;
  rule_of_40_score_pct: number;
  rule_of_40_outperformer: boolean;
  rule_of_40_multiple_premium_pct: number;
  wacc_sensitivity_per_100bps_pct: number;
  recommended_ev_range_usd: Record<string, unknown>;
  [extra: string]: unknown;
}

/**
 * Multi-methodology Valuation Football Field range row (`DCF Gordon Growth`,
 * `DCF Exit Multiple`, `EV / LTM Revenue`, `EV / LTM EBITDA`, `SDE Multiple`) inside
 * `ValuationResponse.football_field` (`valuation-1.0`).
 */
export interface ValuationFootballFieldRow {
  method:
    | "DCF Gordon Growth"
    | "DCF Exit Multiple"
    | "EV / LTM Revenue"
    | "EV / LTM EBITDA"
    | "SDE Multiple"
    | string;
  category: "INTRINSIC_DCF" | "MARKET_COMPS" | string;
  basis_detail: string;
  low_ev_cents: number;
  mid_ev_cents: number;
  high_ev_cents: number;
  low_ev_usd: number;
  mid_ev_usd: number;
  high_ev_usd: number;
  low_equity_cents: number;
  mid_equity_cents: number;
  high_equity_cents: number;
  low_equity_usd: number;
  mid_equity_usd: number;
  high_equity_usd: number;
  low_share_price_usd: number;
  implied_share_price_usd: number;
  high_share_price_usd: number;
  /** True iff `ev + cash - debt === equity` holds to exact `0c` across low, mid & high. */
  ev_bridge_verified: boolean;
  [extra: string]: unknown;
}

/**
 * 5-Year DCF & Comparable Company Valuation Engine response
 * (`valuation-1.0`, POST /api/v1/seller/valuation).
 * Enforces 4 institutional mathematical invariants:
 *  1. `ufcf_conservation_verified`: exact `0c` UFCF conservation (`NOPAT + D&A - CapEx - nwc_change === UFCF`)
 *  2. `dcf_conservation_verified`: exact `0c` Gordon Growth & Exit-Multiple EV conservation
 *     (`PV(explicit UFCF) + PV(TV) === EV`)
 *  3. `ev_bridge_verified`: exact `0c` EV-to-Equity bridge (`EV - Net Debt === EV + Cash - Total Debt === Equity`)
 *  4. `sensitivity_monotonicity_verified`: strict `5x5` WACC x Terminal Growth monotonicity
 *     (`dEV/dWACC < 0` and `dEV/dg > 0` across every grid step)
 * Sealed under RFC-6962 `valuation_merkle_root`.
 */
export interface ValuationResponse {
  schema_version: string;
  company_name: string;
  valuation_date: string;
  generated_at?: string;
  status: "VALUATION_READY" | "TERMINAL_VALUE_HEAVY" | "NEGATIVE_EQUITY_ALERT" | string;
  summary: string;
  summary_text: string;
  wacc_breakdown: ValuationWaccBreakdown;
  projections: ValuationYearProjection[];
  dcf_summary: ValuationDcfSummary;
  sensitivity_matrix: Record<string, unknown>;
  football_field: ValuationFootballFieldRow[];
  alerts: Array<Record<string, unknown>>;
  /** True iff `NOPAT + D&A - CapEx - nwc_change === UFCF` holds to exact `0c` across all 5 forecast years. */
  ufcf_conservation_verified: boolean;
  /** True iff `PV(explicit UFCF) + PV(Terminal Value) === Enterprise Value` for both Gordon & Exit-Multiple (`0c`). */
  dcf_conservation_verified: boolean;
  /** True iff `EV + Cash - Total Debt === Equity Value` holds to exact `0c` across DCF & Football Field. */
  ev_bridge_verified: boolean;
  /** True iff every row/column of the `5x5` WACC x Terminal Growth grid obeys strict partial-derivative monotonicity. */
  sensitivity_monotonicity_verified: boolean;
  merkle_leaf_count: number;
  /** 64-hex-char RFC-6962 SHA-256 Merkle root sealing WACC, 5Y projections, DCF summary, sensitivity & football field. */
  valuation_merkle_root: string;
  rendered_markdown: string;
  deterministic?: boolean;
  offline?: boolean;
  free?: boolean;
  [extra: string]: unknown;
}

// ---------------------------------------------------------------------------
// Client options + fetch injection (testability)
// ---------------------------------------------------------------------------

/** Minimal fetch signature (global fetch compatible, injectable for tests). */
export type FetchFn = (
  input: string | URL | Request,
  init?: RequestInit,
) => Promise<Response>;

/**
 * Constructor options for OmniOneClient.
 */
export interface ClientOptions {
  /**
   * Base URL of the API (e.g. "http://localhost:5003").
   * Empty string = local stub mode (throws OmniOneError on network
   * methods with a helpful message — use the Python client for true
   * in-process local mode).
   */
  baseUrl?: string;
  /** API key sent as `X-API-Key` header when set. */
  apiKey?: string;
  /** Per-request timeout in ms (default 30_000). */
  timeoutMs?: number;
  /** Max attempts incl. retries (default 3). */
  maxAttempts?: number;
  /** Base backoff ms (default 400). Set 0 in tests for speed. */
  backoffMs?: number;
  /**
   * Custom fetch implementation (defaults to globalThis.fetch).
   * Inject a mock in tests to assert retry + header behaviour.
   */
  fetchFn?: FetchFn;
  /** Extra default headers merged into every request. */
  extraHeaders?: Record<string, string>;
}

/**
 * Per-call overrides (timeout / apiKey / signal chaining).
 */
export interface RequestOptions {
  /** Override timeout for this call only. */
  timeoutMs?: number;
  /** Override apiKey for this call only. */
  apiKey?: string;
  /** External AbortSignal (chained with the timeout controller). */
  signal?: AbortSignal;
}

/**
 * Options for briefingDemo.
 */
export interface BriefingDemoOptions extends RequestOptions {
  /** Demo seed (default 42 = golden KPIs). */
  seed?: number;
}

/**
 * Options for briefingFolder.
 */
export interface BriefingFolderOptions extends RequestOptions {
  /** Seller folder path (server-side path when remote). */
  folder: string;
  seed?: number;
}

/**
 * Options for scenariosRun.
 */
export interface ScenariosRunOptions extends RequestOptions {
  demo?: boolean;
  folder?: string;
  seed?: number;
}

/**
 * Options for operations.
 */
export interface OperationsOptions extends RequestOptions {
  seed?: number;
}

/**
 * Options for close.
 */
export interface CloseOptions extends RequestOptions {
  demo?: boolean;
  folder?: string;
  seed?: number;
  shop?: string;
  locale?: string;
  cash_budget_usd?: number | null;
  remember?: boolean;
  include_full_proof?: boolean;
}

/**
 * Options for analyze.
 */
export interface AnalyzeOptions extends RequestOptions {
  records: Array<Record<string, unknown>>;
}

/**
 * Options for verifyClose (POST /api/v1/seller/verify).
 */
export interface VerifyCloseOptions extends RequestOptions {
  close?: CloseBundle | Record<string, unknown>;
  proof?: Record<string, unknown>;
  close_dir?: string;
  folder?: string;
  expected_prev_chain?: string | null;
  recompute?: boolean;
}

/**
 * Options for simulateProfit (POST /api/v1/seller/simulate).
 */
export interface SimulateProfitOptions extends RequestOptions {
  demo?: boolean;
  folder?: string;
  seed?: number;
  shop?: string;
  close?: CloseBundle | Record<string, unknown>;
  price_change_pct?: number;
  cogs_reduction_pct?: number;
  channel_shift_to_direct_pct?: number;
  shipping_recovery_pct?: number;
  reply_rescue_rate?: number;
  elasticity?: number;
  cash_budget_usd?: number | null;
}

/**
 * Options for closeHistory (GET /api/v1/seller/history).
 */
export interface CloseHistoryOptions extends RequestOptions {
  shop?: string;
  limit?: number;
}

/**
 * Options for taxCashReserve (POST /api/v1/seller/tax-reserve).
 */
export interface TaxCashReserveOptions extends RequestOptions {
  demo?: boolean;
  folder?: string;
  seed?: number;
  shop?: string;
  locale?: string;
  close?: CloseBundle | Record<string, unknown>;
  close_dir?: string;
  sales_tax_rate_pct?: number;
  income_tax_rate_pct?: number;
  cash_on_hand_usd?: number | null;
  upcoming_bills_usd?: number;
  period_days?: number;
}

/**
 * Options for proveClaim (POST /api/v1/seller/prove).
 */
export interface ProveClaimOptions extends RequestOptions {
  claim_id?: string;
  recipient?: string;
  shop?: string;
  locale?: string;
  demo?: boolean;
  seed?: number;
  folder?: string;
  close?: CloseBundle | Record<string, unknown>;
  close_dir?: string;
  proof?: Record<string, unknown>;
  format?: "json" | "html";
  list_claims?: boolean;
}

/**
 * Options for accountingLedger (POST /api/v1/seller/ledger).
 */
export interface AccountingLedgerOptions extends RequestOptions {
  demo?: boolean;
  close?: CloseBundle | Record<string, unknown>;
  close_path?: string;
  close_dir?: string;
  folder?: string;
  seed?: number;
  shop?: string;
  locale?: string;
  include_tax_entries?: boolean;
  sales_tax_rate_pct?: number;
  income_tax_rate_pct?: number;
  currency?: string;
  format?: "json" | "qbo" | "xero" | "beancount";
}

/**
 * Options for diffCloses (POST /api/v1/seller/diff).
 */
export interface DiffClosesOptions extends RequestOptions {
  demo?: boolean;
  close_a?: CloseBundle | Record<string, unknown>;
  close_b?: CloseBundle | Record<string, unknown>;
  path_a?: string;
  path_b?: string;
  label_a?: string;
  label_b?: string;
  format?: "json" | "markdown" | "terminal";
}

/**
 * Options for auditPacket / auditPacketZip (POST /api/v1/seller/audit-packet).
 */
export interface AuditPacketOptions extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  locale?: string;
  folder?: string;
  close?: CloseBundle | Record<string, unknown>;
  close_dir?: string;
  proof?: Record<string, unknown>;
  disclosure_claim_id?: string;
  claim_id?: string;
  income_tax_rate_pct?: number;
  include_zip_b64?: boolean;
  format?: "json" | "zip";
}

/**
 * Options for fxNormalize (POST /api/v1/seller/fx).
 */
export interface FxNormalizeOptions extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  locale?: string;
  folder?: string;
  close?: CloseBundle | Record<string, unknown>;
  close_dir?: string;
  base_currency?: string;
  source_currency?: string;
  component_currencies?: Record<string, string>;
  rates?: Record<string, number | string>;
}

/**
 * Options for marginSentinel (POST /api/v1/seller/sentinel).
 */
export interface MarginSentinelOptions extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  locale?: string;
  folder?: string;
  close?: CloseBundle | Record<string, unknown>;
  close_dir?: string;
  series?: Array<Record<string, unknown>>;
  history?: Array<Record<string, unknown>>;
  min_history?: number;
  days?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Options for notifyPayload (POST /api/v1/seller/notify).
 */
export interface NotifyPayloadOptions extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  locale?: string;
  folder?: string;
  close?: CloseBundle | Record<string, unknown>;
  close_dir?: string;
  proof?: Record<string, unknown>;
  tax_reserve?: TaxCashReserveResult | Record<string, unknown>;
  sentinel?: MarginSentinelResult | Record<string, unknown>;
  channel?: "slack" | "discord" | "teams" | "email" | string;
  include_tax_reserve?: boolean;
  include_sentinel?: boolean;
  [extra: string]: unknown;
}

/**
 * Request options for auditFees (POST /api/v1/seller/fee-audit).
 */
export interface FeeAuditRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  locale?: string;
  folder?: string;
  close?: CloseBundle | Record<string, unknown>;
  close_dir?: string;
  events?: Array<Record<string, unknown>>;
  schedules?: Record<string, Record<string, unknown>>;
  tolerance_usd?: number;
  tolerance_bps?: number;
  period_days?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for consolidatePortfolio (POST /api/v1/seller/portfolio).
 */
export interface PortfolioConsolidationRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  portfolio_name?: string;
  shops?: Array<Record<string, unknown>>;
  base_currency?: string;
  rates?: Record<string, number | string>;
  intercompany_eliminations?: Array<Record<string, unknown>>;
  include_ledger?: boolean;
  format?: "json" | "markdown" | "terminal" | "html";
  [extra: string]: unknown;
}

/**
 * Request options for simulateCashRunway (POST /api/v1/seller/runway).
 */
export interface CashRunwayRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  close?: CloseBundle | Record<string, unknown>;
  close_dir?: string;
  opening_cash_usd?: number;
  horizon_days?: number;
  payout_lag_days?: number;
  supplier_terms?: "NET0" | "SPLIT_50_50" | "NET15" | "NET30" | string;
  fixed_bills?: CashRunwayBillItem[];
  tax_reserve?: TaxCashReserveResult | Record<string, unknown>;
  quarterly_tax_day?: number | null;
  safety_buffer_usd?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for analyzeCohorts (POST /api/v1/seller/cohorts).
 */
export interface CohortLtvRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  events?: Array<Record<string, unknown>>;
  cac_usd?: number;
  reference_date?: string | null;
  cogs_fallback_pct?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for reconcileTaxSeason (POST /api/v1/seller/tax-season).
 */
export interface TaxSeasonRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  close?: CloseBundle | Record<string, unknown>;
  closes?: Array<CloseBundle | Record<string, unknown>>;
  close_dir?: string;
  form_1099k_gross_usd?: number | null;
  tax_year?: number;
  sales_tax_passthrough_usd?: number;
  returns_allowances_usd?: number;
  other_deductions?: TaxSeasonDeductionItem[];
  home_office_usd?: number;
  federal_marginal_pct?: number;
  state_tax_pct?: number;
  tax_vault_balance_usd?: number;
  format?: "json" | "markdown" | "terminal" | "csv";
  [extra: string]: unknown;
}

/**
 * Request options for optimizePricing (POST /api/v1/seller/pricing).
 */
export interface PricingOptimizerRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  close?: CloseBundle | Record<string, unknown>;
  close_dir?: string;
  target_margin_pct?: number;
  min_margin_floor_pct?: number;
  default_elasticity?: number;
  elasticity_by_sku?: Record<string, number>;
  max_price_increase_pct?: number;
  max_price_cut_pct?: number;
  fixed_tx_fee_usd?: number;
  bundle_2pack_discount_pct?: number;
  bundle_3pack_discount_pct?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for computeLandedCosts (POST /api/v1/seller/landed-cost).
 */
export interface LandedCostRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  items?: LandedCostItemInput[];
  freight_usd?: number;
  insurance_usd?: number;
  brokerage_usd?: number;
  packaging_usd?: number;
  receiving_3pl_usd?: number;
  allocation_basis?: "value" | "weight" | "units" | "volume" | string;
  tariff_shock_pcts?: number[];
  target_margin_pct?: number;
  fee_rate_pct?: number;
  shipment_id?: string;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for analyzeDeadStock (POST /api/v1/seller/dead-stock).
 */
export interface DeadStockRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  close?: CloseBundle | Record<string, unknown>;
  close_dir?: string;
  items?: DeadStockItemInput[];
  inventory?: DeadStockItemInput[];
  monthly_carrying_cost_pct?: number;
  fee_rate_pct?: number;
  shipping_per_unit_usd?: number;
  holding_horizon_months?: number;
  markdown_tiers_pct?: number[];
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for analyzeAdRoas (POST /api/v1/seller/ad-roas).
 */
export interface AdRoasRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  close?: CloseBundle | Record<string, unknown>;
  close_dir?: string;
  campaigns?: AdRoasCampaignInput[];
  contribution_margin_pct?: number | null;
  target_profit_margin_pct?: number;
  period_days?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for cfoBrief (POST /api/v1/seller/cfo).
 */
export interface CfoBriefRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  close?: CloseBundle | Record<string, unknown>;
  close_dir?: string;
  proof?: Record<string, unknown>;
  opening_cash_usd?: number;
  income_tax_rate_pct?: number;
  include_html?: boolean;
  format?: "json" | "markdown" | "terminal" | "html";
  [extra: string]: unknown;
}

/**
 * Request options for analyzeSubscriptions (POST /api/v1/seller/subscriptions).
 */
export interface SubscriptionMetricsRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  period_label?: string;
  folder?: string;
  records?: Array<Record<string, unknown>>;
  events?: Array<Record<string, unknown>>;
  subscriptions?: Array<Record<string, unknown>>;
  gross_margin_pct?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for auditNexus (POST /api/v1/seller/nexus).
 */
export interface NexusAuditRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  orders?: Array<Record<string, unknown>>;
  state_sales?: Record<string, Record<string, unknown> | number>;
  registered_states?: string[];
  approaching_pct?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for reconcilePayouts (POST /api/v1/seller/payouts).
 */
export interface PayoutReconcileRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  batches?: Array<Record<string, unknown>>;
  bank_deposits?: Array<Record<string, unknown>>;
  payouts?: Array<Record<string, unknown>>;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for auditChargebacks (POST /api/v1/seller/chargebacks).
 */
export interface ChargebackAuditRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  events?: Array<Record<string, unknown>>;
  orders?: Array<Record<string, unknown>>;
  dispute_fee_usd?: number;
  salt?: string;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for buildFinancialStatements (POST /api/v1/seller/statements).
 */
export interface FinancialStatementsRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  period_label?: string;
  as_of_date?: string;
  folder?: string;
  period_data?: Record<string, unknown>;
  opening_balance_sheet?: Record<string, unknown>;
  income_activity?: Record<string, unknown>;
  working_capital_ending?: Record<string, unknown>;
  capital_and_financing?: Record<string, unknown>;
  include_html?: boolean;
  format?: "json" | "markdown" | "terminal" | "html";
  [extra: string]: unknown;
}

/**
 * Request options for planWarehouseRebalance (POST /api/v1/seller/rebalance).
 */
export interface WarehouseRebalanceRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  network_data?: Record<string, unknown> | Array<Record<string, unknown>>;
  nodes?: Array<Record<string, unknown>>;
  lanes?: Array<Record<string, unknown>>;
  service_level?: number;
  target_cover_days?: number;
  min_donor_cover_days?: number;
  default_lane_cost_usd?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for auditArAging (POST /api/v1/seller/ar-aging).
 */
export interface ArAgingRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  as_of_date?: string;
  folder?: string;
  ledger_data?: Record<string, unknown> | Array<Record<string, unknown>>;
  invoices?: Array<Record<string, unknown>>;
  accounts?: Array<Record<string, unknown>>;
  period_credit_sales_usd?: number | null;
  period_days?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for auditPromoMargins (POST /api/v1/seller/promo-audit).
 */
export interface PromoAuditRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  orders?: Array<Record<string, unknown>> | Record<string, unknown>;
  max_discount_cap_pct?: number;
  min_margin_floor_pct?: number;
  leak_usage_threshold?: number;
  period_days?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for analyzeBudgetVariance (POST /api/v1/seller/budget-variance).
 */
export interface BudgetVarianceRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  plan_data?: Record<string, unknown>;
  lines?: Array<Record<string, unknown>>;
  sku_pv?: Array<Record<string, unknown>>;
  fiscal_year?: number;
  period_label?: string;
  completed_months?: number;
  material_threshold_pct?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for auditSuppliers (POST /api/v1/seller/suppliers).
 */
export interface SupplierScorecardRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  pos?: Array<Record<string, unknown>> | Record<string, unknown>;
  purchase_orders?: Array<Record<string, unknown>>;
  creep_alert_bps?: number;
  otif_floor_pct?: number;
  defect_ceiling_pct?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for auditPayrollBurden (POST /api/v1/seller/payroll).
 */
export interface PayrollBurdenRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  roster_data?: Record<string, unknown> | Array<Record<string, unknown>>;
  employees?: Array<Record<string, unknown>>;
  period_label?: string;
  net_revenue_usd?: number | null;
  gross_profit_usd?: number | null;
  commission_tiers?: Array<Record<string, unknown> | unknown[]>;
  tax_defaults?: Record<string, number | string>;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for auditShippingInvoices (POST /api/v1/seller/shipping-audit).
 */
export interface ShippingAuditRequest extends RequestOptions {
  demo?: boolean;
  seed?: number;
  shop?: string;
  folder?: string;
  shipments?: Array<Record<string, unknown>> | Record<string, unknown>;
  invoices?: Array<Record<string, unknown>>;
  dim_divisor?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for simulateCapTable (POST /api/v1/seller/cap-table).
 */
export interface CapTableRequest extends RequestOptions {
  demo?: boolean;
  cap_table_payload?: Record<string, unknown>;
  shop_name?: string;
  round_name?: string;
  pre_money_valuation_usd?: number;
  new_money_usd?: number;
  target_option_pool_pct?: number;
  exit_valuations_usd?: number[];
  liquidation_preference_multiple?: number;
  participating_preferred?: boolean;
  seed?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for consolidateIntercompany (POST /api/v1/seller/intercompany).
 */
export interface IntercompanyRequest extends RequestOptions {
  demo?: boolean;
  consolidation_payload?: Record<string, unknown>;
  group_name?: string;
  reporting_currency?: string;
  period?: string;
  seed?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for auditDebtCovenants (POST /api/v1/seller/debt-covenants).
 */
export interface DebtCovenantsRequest extends RequestOptions {
  demo?: boolean;
  debt_payload?: Record<string, unknown>;
  shop_name?: string;
  period?: string;
  sofr_shock_bps?: number;
  seed?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for runRevRecWaterfall (POST /api/v1/seller/rev-rec).
 */
export interface RevRecRequest extends RequestOptions {
  demo?: boolean;
  rev_rec_payload?: Record<string, unknown>;
  shop_name?: string;
  report_period?: string;
  seed?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for optimizeTreasurySweep (POST /api/v1/seller/treasury-sweep).
 */
export interface TreasurySweepRequest extends RequestOptions {
  demo?: boolean;
  treasury_payload?: Record<string, unknown>;
  shop_name?: string;
  as_of_date?: string;
  state_tax_rate_pct?: number;
  federal_tax_rate_pct?: number;
  seed?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for auditInventoryCosting (POST /api/v1/seller/inventory-costing).
 */
export interface InventoryCostingRequest extends RequestOptions {
  demo?: boolean;
  costing_payload?: Record<string, unknown>;
  shop_name?: string;
  period?: string;
  reporting_method?: "FIFO" | "LIFO" | "WEIGHTED_AVERAGE";
  marginal_tax_rate_pct?: number;
  seed?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for computeTaxProvision (POST /api/v1/seller/tax-provision).
 */
export interface TaxProvisionRequest extends RequestOptions {
  demo?: boolean;
  tax_payload?: Record<string, unknown>;
  shop_name?: string;
  tax_year?: number;
  federal_rate_pct?: number;
  state_rate_pct?: number;
  seed?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for generateBoardPack (POST /api/v1/seller/board-pack).
 */
export interface BoardPackRequest extends RequestOptions {
  demo?: boolean;
  board_payload?: Record<string, unknown>;
  company_name?: string;
  quarter?: string;
  prepared_for?: string;
  include_html?: boolean;
  seed?: number;
  format?: "json" | "markdown" | "terminal" | "html";
  [extra: string]: unknown;
}

/**
 * Request options for auditLeases (POST /api/v1/seller/lease-accounting).
 */
export interface LeaseAccountingRequest extends RequestOptions {
  demo?: boolean;
  lease_payload?: Record<string, unknown>;
  shop_name?: string;
  as_of_period?: string;
  report_month_index?: number;
  seed?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

/**
 * Request options for runValuation (POST /api/v1/seller/valuation).
 */
export interface ValuationRequest extends RequestOptions {
  demo?: boolean;
  valuation_payload?: Record<string, unknown>;
  company_name?: string;
  valuation_date?: string;
  wacc_override_pct?: number;
  terminal_growth_pct?: number;
  exit_ebitda_multiple?: number;
  seed?: number;
  format?: "json" | "markdown" | "terminal";
  [extra: string]: unknown;
}

// ---------------------------------------------------------------------------
// Internal helpers (retry, timeout, headers, CSV)
// ---------------------------------------------------------------------------

/** Sleep helper (backoff). Overridable via backoffMs=0 in tests. */
function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/**
 * Separate per-call transport overrides (`timeoutMs`, `apiKey`, `signal`)
 * from JSON body fields so transport keys never leak into REST payloads.
 */
function splitRequestOptions<T extends RequestOptions>(
  options?: T,
): { req: RequestOptions; payload: Record<string, unknown> } {
  if (!options) {
    return { req: {}, payload: {} };
  }
  const { timeoutMs, apiKey, signal, ...rest } = options;
  const req: RequestOptions = {};
  if (timeoutMs !== undefined) req.timeoutMs = timeoutMs;
  if (apiKey !== undefined) req.apiKey = apiKey;
  if (signal !== undefined) req.signal = signal;
  return { req, payload: rest as Record<string, unknown> };
}

/** Case-insensitive header lookup supporting both Fetch Headers and plain objects. */
function getHeader(
  headers: Headers | Record<string, string> | undefined,
  name: string,
): string | null {
  if (!headers) return null;
  if (typeof (headers as Headers).get === "function") {
    return (headers as Headers).get(name);
  }
  const target = name.toLowerCase();
  for (const [k, v] of Object.entries(headers as Record<string, string>)) {
    if (k.toLowerCase() === target) return v;
  }
  return null;
}

/**
 * Compute backoff delay for attempt N (1-based retry index).
 * Exponential: base * 2^(retry-1) + jitter(0..100ms).
 */
export function backoffDelayMs(retryIndex: number, baseMs: number): number {
  const exp = baseMs * 2 ** (retryIndex - 1);
  const jitter = Math.floor(Math.random() * 100);
  return exp + jitter;
}

/**
 * True if the request should be retried (429 / 5xx / network error).
 * Non-retryable 4xx returns false (fail fast with the server message).
 */
export function isRetryableStatus(status: number): boolean {
  return RETRYABLE_STATUSES.has(status);
}

/**
 * Build request headers: JSON content-type + X-API-Key when configured.
 * The `X-API-Key` name is load-bearing (server checks it verbatim).
 */
export function buildHeaders(apiKey?: string, extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (apiKey) {
    headers["X-API-Key"] = apiKey;
  }
  if (extra) {
    for (const [k, v] of Object.entries(extra)) {
      headers[k] = v;
    }
  }
  return headers;
}

/**
 * Parse JSON verbatim (citation-preserving).
 *
 * We deliberately do NOT post-process the payload: citation strings like
 * "inventory.csv:2" pass through exactly as the server sent them. No
 * stripping, no lowercasing, no truncation. This function exists to document
 * that guarantee in one place + give a single hook for future revivers that
 * MUST keep citations intact.
 */
export function parseJsonPreservingCitations<T>(text: string): T {
  // NOTE: JSON.parse already preserves strings verbatim. Do not add a
  // reviver that touches `citation` / `evidence` keys.
  return JSON.parse(text) as T;
}

/**
 * Assert a CloseBundle has the contract shape (headline, kpis, reorder,
 * reply, po_draft). Throws OmniOneError on violation. Used by close() to
 * fail fast on server drift instead of passing phantom data downstream.
 */
export function assertCloseShape(bundle: unknown): asserts bundle is CloseBundle {
  const b = bundle as Record<string, unknown>;
  const missing: string[] = [];
  if (typeof b["headline"] !== "string") missing.push("headline");
  const kpis = b["kpis"] as Record<string, unknown> | undefined;
  if (!kpis || typeof kpis !== "object") {
    missing.push("kpis");
  } else {
    for (const k of ["gmv", "true_profit", "money_at_risk_usd"]) {
      if (!(k in kpis)) missing.push(`kpis.${k}`);
    }
  }
  const reorder = b["reorder_sheet"] as unknown[] | undefined;
  if (!Array.isArray(reorder) || reorder.length === 0) {
    missing.push("reorder_sheet[0]");
  } else {
    const r0 = reorder[0] as Record<string, unknown>;
    for (const k of ["product", "reorder_qty", "citation"]) {
      if (!(k in r0)) missing.push(`reorder_sheet[0].${k}`);
    }
  }
  const replies = b["reply_queue"] as unknown[] | undefined;
  if (!Array.isArray(replies) || replies.length === 0) {
    missing.push("reply_queue[0]");
  } else {
    const q0 = replies[0] as Record<string, unknown>;
    for (const k of ["draft", "citation"]) {
      if (!(k in q0)) missing.push(`reply_queue[0].${k}`);
    }
  }
  if (typeof b["po_draft"] !== "string") missing.push("po_draft");
  if (missing.length > 0) {
    throw new OmniOneError(`close bundle missing contract fields: ${missing.join(", ")}`, {
      status: 0,
      path: "/api/v1/seller/close",
      attempts: 1,
    });
  }
}

/**
 * Render briefing KPIs as CSV text (mirrors seller_export.briefing_to_csv).
 * Deterministic row order; citations verbatim.
 */
export function briefingToCsv(briefing: BriefingBundle): string {
  const k = briefing.kpis as Record<string, unknown>;
  const lines: string[] = [];
  lines.push("metric,value");
  for (const key of [
    "gmv",
    "fees",
    "shipping",
    "net",
    "cogs",
    "true_profit",
    "margin_pct",
    "orders",
    "aov",
    "at_risk",
    "stockout_risk",
  ]) {
    lines.push(`${key},${csvCell(k[key])}`);
  }
  const best = (k["best_seller"] as BestSeller | undefined) ?? { product: "", qty: "" };
  lines.push(`best_seller,${csvCell(`${best.product ?? ""} x${best.qty ?? ""}`)}`);
  lines.push("");
  lines.push("alert_severity,alert_message,evidence");
  for (const a of briefing.alerts ?? []) {
    const ev = (a.evidence ?? [""])[0] ?? "";
    lines.push(`${csvCell(a.severity)}${","}${csvCell(a.message)}${","}${csvCell(ev)}`);
  }
  lines.push("");
  lines.push("action_n,action");
  (briefing.actions ?? []).forEach((act, i) => {
    lines.push(`${i + 1},${csvCell(act)}`);
  });
  lines.push("");
  lines.push("stockout_product,on_hand,sold_7d,days_supply,citation");
  for (const r of briefing.stockout_risk ?? []) {
    // citation passes through verbatim (file:line preserved).
    lines.push(
      [r.product, r.on_hand, r.sold_7d, r.days_supply, r.citation].map(csvCell).join(","),
    );
  }
  return lines.join("\n") + "\n";
}

/** CSV-escape one cell (quotes when needed, "" doubled). */
function csvCell(v: unknown): string {
  if (v === null || v === undefined) return "";
  const s = String(v);
  if (s.includes(",") || s.includes('"') || s.includes("\n")) {
    return `"${s.replace(/"/g, '""')}"`;
  }
  return s;
}

/**
 * Render a CloseBundle as close.csv text (mirrors seller_close.close_to_csv).
 * Citations verbatim.
 */
export function closeToCsv(close: CloseBundle): string {
  const lines: string[] = [];
  lines.push(`DAILY CLOSE,${csvCell(close.date)},${csvCell(close.headline)}`);
  lines.push("");
  lines.push("metric,value");
  for (const [k, v] of Object.entries(close.kpis ?? {})) {
    lines.push(`${csvCell(k)},${csvCell(v as unknown)}`);
  }
  lines.push("");
  lines.push("do_today_n,do_today");
  (close.do_today ?? []).forEach((t, i) => {
    lines.push(`${i + 1},${csvCell(t)}`);
  });
  lines.push("");
  lines.push("product,on_hand,sold_7d,days_left,reorder_qty_14d,supplier,urgency,citation");
  for (const r of close.reorder_sheet ?? []) {
    lines.push(
      [
        r.product,
        r.on_hand,
        r.sold_7d,
        r.days_left,
        r.reorder_qty,
        r.supplier,
        r.urgency,
        r.citation, // verbatim file:line
      ]
        .map(csvCell)
        .join(","),
    );
  }
  lines.push("");
  lines.push("leak,amount_usd,note,evidence");
  for (const lk of close.money_leaks ?? []) {
    lines.push(
      [lk.leak, lk.amount_usd ?? "", String(lk.note ?? "").slice(0, 160), lk.evidence]
        .map(csvCell)
        .join(","),
    );
  }
  return lines.join("\n") + "\n";
}

/**
 * Render reorder sheet as reorder.csv (mirrors seller_close.reorder_to_csv).
 */
export function reorderToCsv(close: CloseBundle): string {
  const lines = [
    "product,on_hand,sold_7d,daily_velocity,days_left,reorder_qty_14d,supplier,urgency,citation",
  ];
  for (const r of close.reorder_sheet ?? []) {
    lines.push(
      [
        r.product,
        r.on_hand,
        r.sold_7d,
        r.daily_velocity,
        r.days_left,
        r.reorder_qty,
        r.supplier,
        r.urgency,
        r.citation, // verbatim
      ]
        .map(csvCell)
        .join(","),
    );
  }
  return lines.join("\n") + "\n";
}

/**
 * Render reply queue + PO draft as replies.txt (mirrors replies_to_txt).
 * Drafts + citations verbatim (copy-paste ready).
 */
export function repliesToTxt(close: CloseBundle): string {
  const risk = close.kpis?.money_at_risk_usd ?? 0;
  const out: string[] = [
    `DAILY CLOSE ${close.date} — REPLY QUEUE ($${Number(risk).toFixed(2)} at risk)`,
    "=".repeat(64),
    "",
  ];
  (close.reply_queue ?? []).forEach((q, i) => {
    out.push(
      `[${i + 1}] ${q.priority} — ${q.channel}: ${q.customer}`,
      `    customer said: ${q.summary}`,
      `    evidence: ${q.citation}`,
      `    COPY-PASTE DRAFT: ${q.draft || "(see scenario action)"}`,
      "",
    );
  });
  out.push("PO DRAFT (send to supplier):", "-".repeat(64), close.po_draft ?? "");
  return out.join("\n");
}

// ---------------------------------------------------------------------------
// OmniOneClient — the main class
// ---------------------------------------------------------------------------

/**
 * Omni-One TypeScript client (fetch-based, node18+ & browser).
 *
 * Methods (stable surface, mirrors Python OmniOneClient + FastAPI v4.0):
 *  Core: briefingDemo, briefingFolder, scenariosRun, operations, close,
 *        analyze, health, exportCSV, closeCSV.
 *  v2.0–v4.0 Sidecars: verifyClose, simulateProfit, closeHistory,
 *        taxCashReserve, proveClaim, accountingLedger, diffCloses,
 *        auditPacket, auditPacketZip, fxNormalize, marginSentinel,
 *        notifyPayload, auditFees, consolidatePortfolio,
 *        simulateCashRunway, analyzeCohorts,
 *        reconcileTaxSeason, optimizePricing,
 *        computeLandedCosts, analyzeDeadStock,
 *        analyzeAdRoas, cfoBrief,
 *        analyzeSubscriptions, auditNexus,
 *        reconcilePayouts, auditChargebacks,
 *        buildFinancialStatements, planWarehouseRebalance,
 *        auditArAging, auditPromoMargins,
 *        analyzeBudgetVariance, auditSuppliers,
 *        auditPayrollBurden, auditShippingInvoices,
 *        simulateCapTable, consolidateIntercompany,
 *        auditDebtCovenants, runRevRecWaterfall,
 *        optimizeTreasurySweep, auditInventoryCosting,
 *        computeTaxProvision, generateBoardPack.
 *
 * All network calls retry 3 tries on 429/5xx with backoff, enforce a
 * timeout via AbortController, and send `X-API-Key` when configured.
 * Citation strings in responses pass through untouched.
 */
export class OmniOneClient {
  /** Base URL sans trailing slash (""). */
  readonly baseUrl: string;
  /** API key (sent as X-API-Key). */
  readonly apiKey?: string;
  /** Default timeout ms. */
  readonly timeoutMs: number;
  /** Max attempts (default 3). */
  readonly maxAttempts: number;
  /** Base backoff ms (default 400). */
  readonly backoffMs: number;
  /** Fetch implementation. */
  private readonly fetchFn: FetchFn;
  /** Extra default headers. */
  private readonly extraHeaders: Record<string, string>;

  constructor(options: ClientOptions = {}) {
    this.baseUrl = (options.baseUrl ?? "").replace(/\/+$/, "");
    this.apiKey = options.apiKey;
    this.timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
    this.maxAttempts = options.maxAttempts ?? MAX_ATTEMPTS;
    this.backoffMs = options.backoffMs ?? BASE_BACKOFF_MS;
    const globalFetch = (globalThis as unknown as { fetch?: FetchFn }).fetch;
    if (!options.fetchFn && !globalFetch) {
      throw new OmniOneError("no fetch implementation: pass fetchFn or use node18+/browser", {
        status: 0,
        path: "",
        attempts: 0,
      });
    }
    // eslint-disable-next-line @typescript-eslint/no-non-null-assertion
    this.fetchFn = options.fetchFn ?? globalFetch!;
    this.extraHeaders = options.extraHeaders ?? {};
  }

  /**
   * Create a client pointing at a local dev server default.
   * (True in-process local mode is a Python-client feature; the TS client
   * always speaks HTTP. This helper just presets localhost:5003.)
   */
  static local(options: Omit<ClientOptions, "baseUrl"> = {}): OmniOneClient {
    return new OmniOneClient({ ...options, baseUrl: "http://localhost:5003" });
  }

  /** True when no baseUrl was configured. */
  get isLocal(): boolean {
    return this.baseUrl === "";
  }

  // -- internals ------------------------------------------------------------

  /**
   * Core raw fetch transport with retry + timeout + X-API-Key.
   * Retries 429/5xx/408 (and network/timeout errors) up to maxAttempts with backoff.
   */
  private async requestRaw(
    method: "GET" | "POST",
    path: string,
    body?: unknown,
    opts: RequestOptions = {},
  ): Promise<Response> {
    if (!this.baseUrl) {
      throw new OmniOneError(
        "no baseUrl configured — TS client needs an HTTP server (try OmniOneClient.local() " +
          "against `omni-one serve`, or use the Python client for in-process local mode)",
        { status: 0, path, attempts: 0 },
      );
    }
    const timeoutMs = opts.timeoutMs ?? this.timeoutMs;
    const apiKey = opts.apiKey ?? this.apiKey;
    const url = `${this.baseUrl}${path}`;
    let lastError: unknown = null;

    for (let attempt = 1; attempt <= this.maxAttempts; attempt++) {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), timeoutMs);
      // Chain an external signal when provided.
      const onExternalAbort = (): void => controller.abort();
      if (opts.signal) {
        if (opts.signal.aborted) controller.abort();
        else opts.signal.addEventListener("abort", onExternalAbort, { once: true });
      }
      try {
        const res = await this.fetchFn(url, {
          method,
          headers: buildHeaders(apiKey, this.extraHeaders),
          body: body === undefined ? undefined : JSON.stringify(body),
          signal: controller.signal,
        });
        clearTimeout(timer);
        if (opts.signal) opts.signal.removeEventListener("abort", onExternalAbort);

        if (res.ok) {
          return res;
        }

        // Retryable statuses: 429 / 5xx (and 408).
        if (isRetryableStatus(res.status) && attempt < this.maxAttempts) {
          lastError =
            res.status === 429
              ? new OmniOneRateLimitError(path, attempt)
              : new OmniOneError(`server error ${res.status} on ${path}`, {
                  status: res.status,
                  path,
                  attempts: attempt,
                });
          await sleep(backoffDelayMs(attempt, this.backoffMs));
          continue;
        }
        // Non-retryable (or retries exhausted): surface server message.
        const errText = await res.text().catch(() => "");
        throw new OmniOneError(
          `omni-one ${method} ${path} failed: ${res.status} ${errText.slice(0, 300)}`,
          { status: res.status, path, attempts: attempt },
        );
      } catch (err) {
        clearTimeout(timer);
        if (opts.signal) opts.signal.removeEventListener("abort", onExternalAbort);
        // Timeout -> typed error (retryable while attempts remain).
        const aborted =
          (controller.signal.aborted && !(opts.signal && opts.signal.aborted)) ||
          (err instanceof Error && err.name === "AbortError");
        if (aborted && !(opts.signal && opts.signal.aborted)) {
          lastError = new OmniOneTimeoutError(path, timeoutMs, attempt);
          if (attempt < this.maxAttempts) {
            await sleep(backoffDelayMs(attempt, this.backoffMs));
            continue;
          }
          throw lastError;
        }
        // Caller-cancelled: do not retry, propagate as-is.
        if (opts.signal && opts.signal.aborted) throw err;
        // OmniOneError with non-retryable status: propagate.
        if (err instanceof OmniOneError && err.status !== 0 && !isRetryableStatus(err.status)) {
          throw err;
        }
        // Network error (status 0): retry while attempts remain.
        if (attempt < this.maxAttempts) {
          lastError = err;
          await sleep(backoffDelayMs(attempt, this.backoffMs));
          continue;
        }
        if (err instanceof OmniOneError) throw err;
        throw new OmniOneError(
          `omni-one ${method} ${path} network error after ${attempt} attempt(s): ${
            err instanceof Error ? err.message : String(err)
          }`,
          { status: 0, path, attempts: attempt },
        );
      }
    }
    // Unreachable in practice; keeps TS exhaustiveness happy.
    throw lastError instanceof Error
      ? lastError
      : new OmniOneError(`request failed: ${path}`, { status: 0, path, attempts: this.maxAttempts });
  }

  /**
   * Core JSON request with retry + timeout + X-API-Key + verbatim citations.
   */
  private async request<T>(
    method: "GET" | "POST",
    path: string,
    body?: unknown,
    opts: RequestOptions = {},
  ): Promise<T> {
    const res = await this.requestRaw(method, path, body, opts);
    const text = await res.text();
    if (!text) return {} as T;
    // Verbatim parse — citations preserved (file:line untouched).
    return parseJsonPreservingCitations<T>(text);
  }

  /** POST helper (JSON in, JSON out, citations preserved). */
  private post<T>(path: string, payload: unknown, opts?: RequestOptions): Promise<T> {
    return this.request<T>("POST", path, payload, opts);
  }

  /** GET helper (JSON out, citations preserved). */
  private get<T>(path: string, opts?: RequestOptions): Promise<T> {
    return this.request<T>("GET", path, undefined, opts);
  }

  // -- Seller OS ------------------------------------------------------------

  /**
   * Demo briefing (golden KPIs: GMV 274.00 / true_profit 169.09).
   * POST /api/v1/seller/briefing { demo: true, seed }.
   */
  async briefingDemo(options: BriefingDemoOptions = {}): Promise<BriefingBundle> {
    const { seed = 42, ...req } = options;
    return this.post<BriefingBundle>("/api/v1/seller/briefing", { demo: true, seed }, req);
  }

  /**
   * Briefing for a server-side seller folder.
   * POST /api/v1/seller/briefing { folder, seed }.
   */
  async briefingFolder(
    folder: string,
    options: BriefingFolderOptions | RequestOptions = {},
  ): Promise<BriefingBundle> {
    const seed = (options as BriefingFolderOptions).seed ?? 42;
    return this.post<BriefingBundle>("/api/v1/seller/briefing", { folder, seed }, options);
  }

  /**
   * Run the 12 seller scenarios -> ranked Workshop decisions.
   * POST /api/v1/seller/scenarios/run { demo, folder, seed }.
   */
  async scenariosRun(options: ScenariosRunOptions = {}): Promise<ScenariosResult> {
    const { demo = true, folder, seed = 42, ...req } = options;
    return this.post<ScenariosResult>(
      "/api/v1/seller/scenarios/run",
      { demo, folder, seed },
      req,
    );
  }

  /**
   * Full ops loop (briefing KPIs + workshop + governance stats).
   * POST /api/v1/seller/operations { demo: true, seed }.
   */
  async operations(options: OperationsOptions = {}): Promise<OperationsResult> {
    const { seed = 42, ...req } = options;
    return this.post<OperationsResult>("/api/v1/seller/operations", { demo: true, seed }, req);
  }

  /**
   * DAILY CLOSE bundle (profit, reorder+PO, reply drafts, leaks).
   * POST /api/v1/seller/close { demo, folder, seed, shop }.
   * Validates the contract shape (headline, kpis, reorder_sheet,
   * reply_queue, po_draft) before returning.
   */
  async close(options: CloseOptions = {}): Promise<CloseBundle> {
    const {
      demo = true,
      folder,
      seed = 42,
      shop = "our shop",
      locale,
      cash_budget_usd,
      remember,
      include_full_proof,
      ...req
    } = options;
    const body: Record<string, unknown> = { demo, folder, seed, shop };
    if (locale !== undefined) body["locale"] = locale;
    if (cash_budget_usd !== undefined) body["cash_budget_usd"] = cash_budget_usd;
    if (remember !== undefined) body["remember"] = remember;
    if (include_full_proof !== undefined) body["include_full_proof"] = include_full_proof;
    const bundle = await this.post<CloseBundle>("/api/v1/seller/close", body, req);
    assertCloseShape(bundle);
    return bundle;
  }

  /**
   * Generic analyze call. POST /api/v1/analyze { records }.
   */
  async analyze(
    records: Array<Record<string, unknown>>,
    options: RequestOptions = {},
  ): Promise<AnalyzeResult> {
    return this.post<AnalyzeResult>("/api/v1/analyze", { records }, options);
  }

  /**
   * Health check. GET /health.
   */
  async health(options: RequestOptions = {}): Promise<HealthResult> {
    return this.get<HealthResult>("/health", options);
  }

  /**
   * Briefing -> CSV text (for Sheets/accounting). Fetches the briefing then
   * renders locally (deterministic, citations verbatim).
   */
  async exportCSV(
    options: CloseOptions = {},
  ): Promise<string> {
    const { demo = true, folder, seed = 42, ...req } = options;
    const briefing =
      demo || !folder
        ? await this.briefingDemo({ seed, ...req })
        : await this.briefingFolder(folder, { seed, ...req });
    return briefingToCsv(briefing);
  }

  /**
   * Daily close -> CSV bundle (close.csv + reorder.csv + replies.txt + po).
   * Fetches close() then renders all four artefacts locally.
   */
  async closeCSV(options: CloseOptions = {}): Promise<CloseCSVBundle> {
    const bundle = await this.close(options);
    return {
      closeCsv: closeToCsv(bundle),
      reorderCsv: reorderToCsv(bundle),
      repliesTxt: repliesToTxt(bundle),
      poTxt: bundle.po_draft ?? "",
    };
  }

  // -- v2.0–v2.4 Sidecar Engines (Full FastAPI + Python SDK Parity) ---------

  /**
   * Cryptographically verify a VCP v1 close + proof bundle.
   * POST /api/v1/seller/verify.
   */
  async verifyClose(payload: VerifyCloseOptions = {}): Promise<VerifyCloseResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<VerifyCloseResult>(ENDPOINTS.sellerVerify, body, req);
  }

  /**
   * Counterfactual What-If profit & working-capital reorder simulator.
   * POST /api/v1/seller/simulate.
   */
  async simulateProfit(payload: SimulateProfitOptions = {}): Promise<SimulateProfitResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<SimulateProfitResult>(ENDPOINTS.sellerSimulate, body, req);
  }

  /**
   * Longitudinal close history, margin trend, zero-risk streak & supplier cost catalog.
   * GET /api/v1/seller/history?shop=...&limit=...
   */
  async closeHistory(opts: CloseHistoryOptions = {}): Promise<CloseHistoryResult> {
    const { req, payload } = splitRequestOptions(opts);
    const params = new URLSearchParams();
    if (payload["shop"] !== undefined) params.set("shop", String(payload["shop"]));
    if (payload["limit"] !== undefined) params.set("limit", String(payload["limit"]));
    const qs = params.toString();
    const path = qs ? `${ENDPOINTS.sellerHistory}?${qs}` : ENDPOINTS.sellerHistory;
    return this.get<CloseHistoryResult>(path, req);
  }

  /**
   * Deterministic sales/income tax escrow, restock reserve & Safe-to-Spend cash.
   * POST /api/v1/seller/tax-reserve.
   */
  async taxCashReserve(payload: TaxCashReserveOptions = {}): Promise<TaxCashReserveResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<TaxCashReserveResult>(ENDPOINTS.sellerTaxReserve, body, req);
  }

  /**
   * Issue a zero-PII VCP selective-disclosure Merkle inclusion proof (JSON).
   * POST /api/v1/seller/prove.
   */
  async proveClaim(payload: ProveClaimOptions = {}): Promise<SelectiveDisclosureResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    if (body["format"] === undefined) body["format"] = "json";
    return this.post<SelectiveDisclosureResult>(ENDPOINTS.sellerProve, body, req);
  }

  /**
   * Build a penny-exact balanced double-entry general ledger journal (JSON).
   * POST /api/v1/seller/ledger.
   */
  async accountingLedger(payload: AccountingLedgerOptions = {}): Promise<AccountingLedgerResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    if (body["format"] === undefined) body["format"] = "json";
    return this.post<AccountingLedgerResult>(ENDPOINTS.sellerLedger, body, req);
  }

  /**
   * Cryptographic Close Diff: profit variance bridge, SKU movers & VCP chain audit.
   * POST /api/v1/seller/diff.
   */
  async diffCloses(payload: DiffClosesOptions = {}): Promise<CloseDiffResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    if (body["format"] === undefined) body["format"] = "json";
    return this.post<CloseDiffResult>(ENDPOINTS.sellerDiff, body, req);
  }

  /**
   * Build a self-verifying CPA & SBA-lender audit packet (JSON metadata response).
   * POST /api/v1/seller/audit-packet { ..., format: "json" }.
   */
  async auditPacket(payload: AuditPacketOptions = {}): Promise<AuditPacketResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<AuditPacketResult>(
      ENDPOINTS.sellerAuditPacket,
      { ...body, format: "json" },
      req,
    );
  }

  /**
   * Download a self-verifying CPA & SBA-lender audit packet as a deterministic `.zip` archive.
   * POST /api/v1/seller/audit-packet { ..., format: "zip" }.
   * Returns raw bytes plus `X-Packet-Merkle-Root` and `X-Packet-Zip-Sha256` headers.
   */
  async auditPacketZip(payload: AuditPacketOptions = {}): Promise<AuditPacketZipResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    const res = await this.requestRaw(
      "POST",
      ENDPOINTS.sellerAuditPacket,
      { ...body, format: "zip" },
      req,
    );
    const buf = await res.arrayBuffer();
    const bytes = new Uint8Array(buf);
    const headers = res.headers as Headers | Record<string, string> | undefined;
    const merkleRoot = getHeader(headers, "X-Packet-Merkle-Root");
    const zipSha256 =
      getHeader(headers, "X-Packet-Zip-Sha256") ?? getHeader(headers, "X-Zip-Sha256");
    return { bytes, merkleRoot, zipSha256 };
  }

  /**
   * Multi-currency FX normalization with exact minor-unit math, exposure & sensitivity matrix.
   * POST /api/v1/seller/fx.
   */
  async fxNormalize(payload: FxNormalizeOptions = {}): Promise<FxNormalizeResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<FxNormalizeResult>(ENDPOINTS.sellerFx, body, req);
  }

  /**
   * Margin Sentinel anomaly detection & guardrail evaluation with verbatim citations.
   * POST /api/v1/seller/sentinel.
   */
  async marginSentinel(payload: MarginSentinelOptions = {}): Promise<MarginSentinelResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<MarginSentinelResult>(ENDPOINTS.sellerSentinel, body, req);
  }

  /**
   * Notification payload builder / dispatcher for Slack, Discord, email, or webhook channels.
   * POST /api/v1/seller/notify.
   */
  async notifyPayload(payload: NotifyPayloadOptions = {}): Promise<NotifyPayloadResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<NotifyPayloadResult>(ENDPOINTS.sellerNotify, body, req);
  }

  // -- v2.5 Sidecar Engines (Fee Auditor & Multi-Shop Portfolio) ------------

  /**
   * Audit marketplace fees against published fee schedules, surfacing recoverable
   * overcharges and ready-to-file dispute tickets with verbatim `[file:line]` citations.
   * POST /api/v1/seller/fee-audit.
   */
  async auditFees(payload: FeeAuditRequest = {}): Promise<FeeAuditResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<FeeAuditResult>(ENDPOINTS.sellerFeeAudit, body, req);
  }

  /**
   * Consolidate multiple shop closes into a unified base-currency portfolio P&L
   * with exact identity verification and an RFC-6962 `portfolio_merkle_root`.
   * POST /api/v1/seller/portfolio.
   */
  async consolidatePortfolio(
    payload: PortfolioConsolidationRequest = {},
  ): Promise<PortfolioConsolidationResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<PortfolioConsolidationResult>(ENDPOINTS.sellerPortfolio, body, req);
  }

  // -- v2.6 Sidecar Engines (Cash Runway & Customer Cohort / LTV) -----------

  /**
   * Simulate day-by-day working-capital cash runway, trough balance, safe owner
   * draw today, and supplier payment-terms (`NET0`/`SPLIT_50_50`/`NET15`/`NET30`)
   * what-if scenarios with exact integer-cent conservation and verbatim
   * `[runway:day_N]` citations.
   * POST /api/v1/seller/runway.
   */
  async simulateCashRunway(payload: CashRunwayRequest = {}): Promise<CashRunwayResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<CashRunwayResult>(ENDPOINTS.sellerRunway, body, req);
  }

  /**
   * Analyze customer cohort retention, 6-segment RFM distributions, LTV:CAC unit
   * economics, and prioritized win-back targets with privacy-by-design PII
   * pseudonymization (`pii_redacted: true`) and verbatim `[file:line]` citations.
   * POST /api/v1/seller/cohorts.
   */
  async analyzeCohorts(payload: CohortLtvRequest = {}): Promise<CohortLtvResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<CohortLtvResult>(ENDPOINTS.sellerCohorts, body, req);
  }

  // -- v2.7 Sidecar Engines (1099-K Tax Season & Pricing / Bundle Optimizer) -

  /**
   * Reconcile marketplace Form 1099-K gross receipts to audited Schedule C net
   * profit with exact integer-cent verification (`reconciliation_verified`),
   * IRS Form 1040-ES quarterly vouchers (`quarterly_vouchers`), and verbatim
   * `[file:line]` citations.
   * POST /api/v1/seller/tax-season.
   */
  async reconcileTaxSeason(payload: TaxSeasonRequest = {}): Promise<TaxSeasonResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<TaxSeasonResult>(ENDPOINTS.sellerTaxSeason, body, req);
  }

  /**
   * Optimize per-SKU pricing, margin floors, and multi-pack bundles
   * (`bundle_2pack`, `bundle_3pack`) to maximize `projected_30d_profit_lift_usd`
   * with verbatim `[file:line]` source citations.
   * POST /api/v1/seller/pricing.
   */
  async optimizePricing(payload: PricingOptimizerRequest = {}): Promise<PricingOptimizerResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<PricingOptimizerResult>(ENDPOINTS.sellerPricing, body, req);
  }

  // -- v2.8 Sidecar Engines (Landed Cost Apportionment & Dead-Stock Liquidation) -

  /**
   * Compute penny-exact per-SKU landed costs (freight, customs duty, brokerage,
   * insurance & handling) with zero-residual apportionment verification
   * (`apportionment_verified`, `apportionment_residual_cents === 0`), a
   * persistent `cost_catalog_patch`, and verbatim `[landed:...]` citations.
   * POST /api/v1/seller/landed-cost.
   */
  async computeLandedCosts(payload: LandedCostRequest = {}): Promise<LandedCostResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<LandedCostResult>(ENDPOINTS.sellerLandedCost, body, req);
  }

  /**
   * Analyze inventory aging, working capital locked in dead and slow-moving stock
   * (`dead_and_slow_capital_usd`), staged clearance `markdown_ladder` recovery
   * plans, exact integer-cent capital conservation (`capital_conservation_verified`),
   * and verbatim `[inventory.csv:...]` citations.
   * POST /api/v1/seller/dead-stock.
   */
  async analyzeDeadStock(payload: DeadStockRequest = {}): Promise<DeadStockResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<DeadStockResult>(ENDPOINTS.sellerDeadStock, body, req);
  }

  // -- v3.0 Flagship Sidecar Engines (Ad-Spend POAS & Autonomous CFO Brief) --

  /**
   * Analyze multi-channel ad-spend POAS, break-even ROAS, target ROAS, stop-loss
   * verdicts (`SCALE` / `OPTIMIZE` / `CAP_BUDGET` / `PAUSE_IMMEDIATELY`), and
   * zero-sum Hamilton budget reallocation (`budget_conservation_verified`) with
   * verbatim `[ads_export.csv:...]` citations.
   * POST /api/v1/seller/ad-roas.
   */
  async analyzeAdRoas(payload: AdRoasRequest = {}): Promise<AdRoasResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<AdRoasResult>(ENDPOINTS.sellerAdRoas, body, req);
  }

  /**
   * Orchestrate 10 deterministic Omni-One engines into a cryptographically sealed
   * Autonomous CFO Decision Brief (`cfo_brief_merkle_root`), transparent 5-pillar
   * `cfo_health_score` (0-100), globally ranked `priority_actions` with exact
   * integer-cent conservation (`impact_conservation_verified`), and verbatim
   * evidence citations.
   * POST /api/v1/seller/cfo.
   */
  async cfoBrief(payload: CfoBriefRequest = {}): Promise<CfoBriefResult> {
    const { req, payload: body } = splitRequestOptions(payload);
    return this.post<CfoBriefResult>(ENDPOINTS.sellerCfo, body, req);
  }

  // -- v3.1 Sidecar Engines (Recurring Revenue MRR & US Economic Nexus) -----

  /**
   * Compute exact integer-cent MRR waterfall conservation (`starting + new + expansion +
   * reactivation - contraction - churned === ending`, `mrr_conservation_verified`),
   * bounded GRR/NRR & Quick Ratio metrics, per-plan breakdowns, and a prioritized
   * failed-payment dunning recovery queue with verbatim citations.
   * POST /api/v1/seller/subscriptions.
   */
  async analyzeSubscriptions(
    req: SubscriptionMetricsRequest = { demo: true },
  ): Promise<SubscriptionMetricsReport> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<SubscriptionMetricsReport>(
      ENDPOINTS.sellerSubscriptions,
      body,
      transportOpts,
    );
  }

  /**
   * Audit multi-state US sales tax economic nexus (*South Dakota v. Wayfair*) across
   * all 51 statutory jurisdictions (`50 states + DC`: `SALES_ONLY`, `SALES_OR_TXNS`,
   * `SALES_AND_TXNS` for NY, `NO_STATE_SALES_TAX` for AK/DE/MT/NH/OR) with exact
   * cross-state gross sales conservation (`sales_conservation_verified`), conservative
   * back-tax exposure estimation, and a prioritized registration queue.
   * POST /api/v1/seller/nexus.
   */
  async auditNexus(
    req: NexusAuditRequest = { demo: true },
  ): Promise<NexusAuditReport> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<NexusAuditReport>(ENDPOINTS.sellerNexus, body, transportOpts);
  }

  // -- v3.2 Sidecar Engines (Payout Reconciliation & Chargeback Shield) -----

  /**
   * Reconcile multi-processor payouts (Shopify Payments, Stripe, PayPal, Etsy,
   * Amazon) against bank settlement deposits (`payouts-1.0`) with exact integer-cent
   * penny conservation (`reconciliation_conservation_verified`), balanced
   * clearing-account journal tie-outs (`debits === credits`), and verbatim citations.
   * POST /api/v1/seller/payouts.
   */
  async reconcilePayouts(
    req: PayoutReconcileRequest = { demo: true },
  ): Promise<PayoutReconcileReport> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<PayoutReconcileReport>(ENDPOINTS.sellerPayouts, body, transportOpts);
  }

  /**
   * Audit chargeback & return-fraud exposure against Visa VAMP (`0.65%` watch /
   * `0.90%` breach) and Mastercard ECP (`1.00%` breach) thresholds (`chargeback-1.0`)
   * with exact basis-point ratio tracking, salted SHA-256 PII redaction
   * (`pii_redacted: true`), exact combined-loss conservation
   * (`loss_conservation_verified`), and verbatim evidence citations.
   * POST /api/v1/seller/chargebacks.
   */
  async auditChargebacks(
    req: ChargebackAuditRequest = { demo: true },
  ): Promise<ChargebackShieldReport> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<ChargebackShieldReport>(ENDPOINTS.sellerChargebacks, body, transportOpts);
  }

  // -- v3.3 Sidecar Engines (GAAP 3-Statement Pack & Warehouse Rebalancer) --

  /**
   * Build a 4-way mathematically tied-out GAAP 3-Statement financial pack
   * (`statements-1.0`: Income Statement, Balance Sheet, Cash Flow Statement &
   * SBA lender underwriting ratios) with exact integer-cent invariants
   * (`balance_sheet_balanced`, `retained_earnings_reconciled`,
   * `cash_flow_reconciled`, `three_statement_tied_out`), optional zero-CDN
   * strict-CSP printable HTML lender pack, and verbatim evidence citations.
   * POST /api/v1/seller/statements.
   */
  async buildFinancialStatements(
    req: FinancialStatementsRequest = { demo: true },
  ): Promise<FinancialStatementsReport> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<FinancialStatementsReport>(ENDPOINTS.sellerStatements, body, transportOpts);
  }

  /**
   * Plan positive-ROI multi-warehouse inventory transfers (`rebalance-1.0`)
   * using exact `Decimal.sqrt()` statistical safety stock, strict per-SKU unit
   * conservation (`unit_conservation_verified`), and contribution-margin ROI
   * gating (`avoided_stockout_profit > transfer_cost`) with verbatim citations.
   * POST /api/v1/seller/rebalance.
   */
  async planWarehouseRebalance(
    req: WarehouseRebalanceRequest = { demo: true },
  ): Promise<WarehouseRebalanceReport> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<WarehouseRebalanceReport>(ENDPOINTS.sellerRebalance, body, transportOpts);
  }

  // -- v3.4 Sidecar Engines (B2B AR Aging / CECL & Promo Margin Auditor) ----

  /**
   * Audit B2B wholesale accounts receivable aging & ASC 326 CECL expected
   * credit losses (`ar_aging-1.0`) with exact integer-cent bucket & account
   * conservation (`ar_conservation_verified`), deterministic aging-tier CECL
   * allowance conservation (`allowance_conservation_verified`), hard
   * credit-limit hold enforcement (`credit_shield_hold`, `blocked_account_count`),
   * prioritized `collections_queue` actions, and verbatim `[ar:row]` citations.
   * POST /api/v1/seller/ar-aging.
   */
  async auditArAging(
    req: ArAgingRequest = { demo: true },
  ): Promise<ArAgingReport> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<ArAgingReport>(ENDPOINTS.sellerArAging, body, transportOpts);
  }

  /**
   * Audit promo codes, coupons, and multi-code discount stacking (`promo-1.0`)
   * using exact rational Hamilton Largest-Remainder apportionment across
   * stacked codes (`discount_conservation_residual_cents === 0`,
   * `discount_conservation_verified`) and exact post-discount integer-cent P&L
   * conservation (`profit_conservation_verified`, `profit_conservation_residual_cents === 0`)
   * to detect negative-margin bleed and leaked VIP/staff codes with verbatim
   * `[orders:row]` citations.
   * POST /api/v1/seller/promo-audit.
   */
  async auditPromoMargins(
    req: PromoAuditRequest = { demo: true },
  ): Promise<PromoAuditReport> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<PromoAuditReport>(ENDPOINTS.sellerPromoAudit, body, transportOpts);
  }

  // -- v3.5 Sidecar Engines (FP&A Budget Variance & Supplier Scorecard) -----

  /**
   * Analyze FP&A operating budget-vs-actuals variance, exact integer-cent SKU
   * Price / Volume revenue decomposition, and full-year rolling reforecast
   * (`budget-1.0`) with exact 3-way integer-cent conservation
   * (`variance_conservation_verified`, `pv_conservation_verified`,
   * `reforecast_conservation_verified`) and verbatim `[bva:row]` / `[pv:row]` citations.
   * POST /api/v1/seller/budget-variance.
   */
  async analyzeBudgetVariance(
    req: BudgetVarianceRequest = { demo: true },
  ): Promise<BudgetVarianceReport> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<BudgetVarianceReport>(ENDPOINTS.sellerBudgetVariance, body, transportOpts);
  }

  /**
   * Audit supplier OTIF delivery performance, fill rate, defect-rate loss,
   * silent unit cost-creep above contract PO prices, and transparent 100-point
   * vendor scorecards (`supplier-1.0`: `35 + 20 + 25 + 20 = 100`) with exact
   * component score conservation (`score_conservation_verified`) and exact dollar
   * creep/defect-loss conservation (`creep_conservation_verified`, `0c` drift),
   * preserving verbatim `[po:row]` citations.
   * POST /api/v1/seller/suppliers.
   */
  async auditSuppliers(
    req: SupplierScorecardRequest = { demo: true },
  ): Promise<SupplierScorecardReport> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<SupplierScorecardReport>(ENDPOINTS.sellerSuppliers, body, transportOpts);
  }

  // -- v3.6 Sidecar Engines (Payroll Burden & Shipping DIM/GSR Auditor) -----

  /**
   * Audit fully-loaded employer payroll burden, statutory wage-cap employer
   * taxes (`$168,600` Social Security OASDI / `$7,000` FUTA), continuous
   * marginal-bracket sales commissions (no cliff jumps), and balanced
   * double-entry payroll accrual journals (`payroll-1.0`) with exact
   * integer-cent conservation (`payroll_conservation_verified`, `0c` drift),
   * balanced journal tie-out (`journal_balanced`), and verbatim `[payroll:row]` citations.
   * POST /api/v1/seller/payroll.
   */
  async auditPayrollBurden(
    req: PayrollBurdenRequest = { demo: true },
  ): Promise<PayrollBurdenReport> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<PayrollBurdenReport>(ENDPOINTS.sellerPayroll, body, transportOpts);
  }

  /**
   * Audit parcel shipping carrier invoices (UPS, FedEx, USPS, DHL) for
   * `ROUND_CEILING` DIM-weight overcharges (`ceil(L*W*H/139)`), Guaranteed
   * Service Refund (GSR) late-delivery credits, duplicate billing, and
   * non-overlapping packaging optimization savings (`shipping-1.0`), enforcing
   * exact recovery conservation (`claimable_refund + optimization_savings <= billed`,
   * `shipping_conservation_verified`) and emitting ready-to-file carrier claim
   * tickets with verbatim `[ship:row]` citations.
   * POST /api/v1/seller/shipping-audit.
   */
  async auditShippingInvoices(
    req: ShippingAuditRequest = { demo: true },
  ): Promise<ShippingAuditReport> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<ShippingAuditReport>(ENDPOINTS.sellerShippingAudit, body, transportOpts);
  }

  // -- v3.7 Sidecar Engines (Cap Table Simulator & Intercompany Consolidation) -

  /**
   * Simulate priced equity rounds, SAFE / convertible-note conversions, pre-money
   * option-pool shuffles, and liquidation-preference exit waterfalls (`captable-1.0`)
   * with exact integer share conservation (`share_conservation_verified`),
   * Hamilton Largest-Remainder `10000` bps ownership conservation
   * (`ownership_conservation_verified`), iterative rational convert-vs-preference
   * `0c` exit conservation (`exit_conservation_verified`), and an RFC-6962
   * `cap_table_merkle_root`.
   * POST /api/v1/seller/cap-table.
   */
  async simulateCapTable(
    req: CapTableRequest = { demo: true },
  ): Promise<CapTableResponse> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<CapTableResponse>(ENDPOINTS.sellerCapTable, body, transportOpts);
  }

  /**
   * Consolidate multi-entity group financials under ASC 830 (`interco-1.0`) using
   * average-rate Income Statement, closing-rate Balance Sheet, and historical-rate
   * equity FX translation with exact CTA plugs (`cta_conservation_verified`),
   * balanced intercompany eliminations (`eliminations_balanced`) including
   * unrealized profit in ending inventory on both IS & BS, explicit reciprocal
   * mismatch isolation (`mismatches`), line-by-line `0c` conservation
   * (`consolidation_conservation_verified`), and an RFC-6962
   * `consolidation_merkle_root`.
   * POST /api/v1/seller/intercompany.
   */
  async consolidateIntercompany(
    req: IntercompanyRequest = { demo: true },
  ): Promise<IntercompanyResponse> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<IntercompanyResponse>(ENDPOINTS.sellerIntercompany, body, transportOpts);
  }

  // -- v3.8 Sidecar Engines (Debt Covenants & ASC 606 Revenue Recognition) --

  /**
   * Audit debt amortization schedules, bank credit-agreement covenants
   * (`DSCR`, `FCCR`, `Leverage Ratio`, `Min Liquidity`, `Current Ratio`),
   * hidden RBF factor-fee effective APR, and `+0/+100/+200/+300 bps` SOFR
   * rate-shock stress matrices (`debt-1.0`), enforcing penny-exact final-payment
   * payoff to `0c` (`amortization_conservation_verified`), exact debt-service
   * conservation (`debt_service_conservation_verified`), balanced CPA GL entries
   * (`journal_balanced`), and an RFC-6962 `debt_merkle_root`.
   * POST /api/v1/seller/debt-covenants.
   */
  async auditDebtCovenants(
    req: DebtCovenantsRequest = { demo: true },
  ): Promise<DebtCovenantsResponse> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<DebtCovenantsResponse>(ENDPOINTS.sellerDebtCovenants, body, transportOpts);
  }

  /**
   * Run ASC 606 multi-element revenue recognition and deferred revenue waterfalls
   * (`revrec-1.0`) enforcing Step 4 Hamilton Largest-Remainder SSP allocation
   * (`ssp_conservation_verified`), exact `0c` ratable / point-in-time / milestone /
   * gift-card breakage recognition schedules (`recognition_conservation_verified`),
   * exact monthly rollforward conservation (`Beg + Bill - CM - Rec === End`,
   * `rollforward_conservation_verified`), exact Short-Term / Long-Term liability
   * splits (`liability_split_verified`), balanced CPA GL entries (`journal_balanced`),
   * and an RFC-6962 `revrec_merkle_root`.
   * POST /api/v1/seller/rev-rec.
   */
  async runRevRecWaterfall(
    req: RevRecRequest = { demo: true },
  ): Promise<RevRecResponse> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<RevRecResponse>(ENDPOINTS.sellerRevRec, body, transportOpts);
  }

  // -- v3.9 Sidecar Engines (Treasury FDIC Sweep & ASC 330 Inventory Costing) -

  /**
   * Optimize corporate treasury cash allocation across FDIC-insured bank charters
   * (`$250k` per-charter cap), ICS sweep networks, and state-tax-exempt US Treasury
   * T-Bills (`treasury-1.0`), enforcing exact `0c` total-cash sweep conservation
   * (`sweep_conservation_verified`), exact `0c` net transfer conservation
   * (`transfer_conservation_verified`), zero uninsured FDIC exposure
   * (`fdic_compliance_verified`), T+0 operating liquidity floor protection
   * (`liquidity_floor_verified`), state-tax-exempt US Treasury TEY optimization,
   * balanced CPA treasury GL entries (`journal_balanced`), and an RFC-6962
   * `treasury_merkle_root`.
   * POST /api/v1/seller/treasury-sweep.
   */
  async optimizeTreasurySweep(
    req: TreasurySweepRequest = { demo: true },
  ): Promise<TreasurySweepResponse> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<TreasurySweepResponse>(ENDPOINTS.sellerTreasurySweep, body, transportOpts);
  }

  /**
   * Audit ASC 330 inventory cost-flow valuation across FIFO, LIFO, and Weighted-Average
   * Cost (WAC) with ASC 330-10-35 Lower of Cost or Net Realizable Value (LCNRV)
   * write-down testing (`invcost-1.0`), enforcing exact `0c` Goods Available for Sale
   * conservation (`Opening + Purchases === COGS + Ending`, `gafs_conservation_verified`),
   * exact per-SKU unit conservation (`unit_conservation_verified`), exact LIFO Reserve
   * duality (`FIFO_End - LIFO_End === LIFO_COGS - FIFO_COGS`, `lifo_reserve_verified`),
   * exact LCNRV carrying-value conservation (`lcnrv_conservation_verified`), balanced
   * CPA GL entries (`journal_balanced`), and an RFC-6962 `invcost_merkle_root`.
   * POST /api/v1/seller/inventory-costing.
   */
  async auditInventoryCosting(
    req: InventoryCostingRequest = { demo: true },
  ): Promise<InventoryCostingResponse> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<InventoryCostingResponse>(ENDPOINTS.sellerInventoryCosting, body, transportOpts);
  }

  // -- v4.0 Major Release Engines (ASC 740 Tax Provision & 8-Engine Board Pack) -

  /**
   * Compute ASC 740 corporate income tax provision, Book-to-Tax Schedule M-1 bridge,
   * deferred tax assets/liabilities (DTA/DTL) with valuation allowance testing,
   * ASC 740 statutory-to-effective tax rate reconciliation, IRC §41 Alternative
   * Simplified Credit (14%/6% ASC + `$500k` QSB payroll-tax offset cap), and
   * IRC §6655 Hamilton Largest-Remainder quarterly safe-harbor installments
   * (`taxprov-1.0`), enforcing exact `0c` conservation (`m1_bridge_verified`,
   * `provision_conservation_verified`, `etr_reconciliation_verified`,
   * `quarterly_schedule_verified`), balanced CPA GL entries (`journal_balanced`),
   * and an RFC-6962 `taxprov_merkle_root`.
   * POST /api/v1/seller/tax-provision.
   */
  async computeTaxProvision(
    req: TaxProvisionRequest = { demo: true },
  ): Promise<TaxProvisionResponse> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<TaxProvisionResponse>(ENDPOINTS.sellerTaxProvision, body, transportOpts);
  }

  /**
   * Orchestrate 8 deterministic Omni-One corporate-finance engines live into an
   * auditable Board Pack & Merkle-of-Merkles governance packet (`boardpack-1.0`),
   * computing a transparent 100-point Board Readiness rubric (`governance_score`,
   * `governance_grade`), formal `board_resolutions` with verbatim citations, an
   * 8-leaf RFC-6962 Merkle-of-Merkles provenance chain (`merkle_chain`,
   * `board_pack_merkle_root`), and an optional zero-CDN strict-CSP printable HTML
   * packet (`rendered_html`, `strict_csp_html_verified`), enforcing
   * `all_subengines_verified`, `merkle_chain_verified`, `governance_score_valid`,
   * and `strict_csp_html_verified`.
   * POST /api/v1/seller/board-pack.
   */
  async generateBoardPack(
    req: BoardPackRequest = { demo: true },
  ): Promise<BoardPackResponse> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<BoardPackResponse>(ENDPOINTS.sellerBoardPack, body, transportOpts);
  }

  // -- v4.1 Engines (ASC 842 / IFRS 16 Lease Accounting & 5-Year DCF Valuation) -

  /**
   * Audit corporate operating and finance lease portfolios under FASB ASC 842 / IFRS 16
   * (`lease842-1.0`), computing penny-exact present-value Lease Liabilities, Right-of-Use
   * (ROU) Assets, free-rent abatement straight-line operating lease expense, ASC 842-20-50-6
   * undiscounted maturity footnotes with imputed-interest tie-out, Short-Term (`<=12m`) /
   * Long-Term (`>12m`) liability splits, and balanced CPA ASC 842 GL entries, enforcing
   * 6 exact `0c` conservation proofs (`liability_conservation_verified`,
   * `rou_conservation_verified`, `straight_line_verified`, `maturity_tieout_verified`,
   * `liability_split_verified`, `journal_balanced`) sealed under `lease842_merkle_root`.
   * POST /api/v1/seller/lease-accounting.
   */
  async auditLeases(
    req: LeaseAccountingRequest = { demo: true },
  ): Promise<LeaseAccountingResponse> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<LeaseAccountingResponse>(ENDPOINTS.sellerLeaseAccounting, body, transportOpts);
  }

  /**
   * Run an institutional 5-year Discounted Cash Flow (DCF) and Comparable Company
   * Valuation Engine (`valuation-1.0`), computing CAPM Cost of Equity and WACC,
   * 5-year Unlevered Free Cash Flow (UFCF) projections, dual-method Terminal Value
   * (Gordon Growth & Exit EBITDA Multiple), Enterprise Value to Equity Value bridge,
   * Rule of 40 diagnostics, a `5x5` WACC x Terminal Growth sensitivity matrix, and a
   * multi-methodology Valuation Football Field, enforcing exact `0c` conservation and
   * strict monotonicity (`ufcf_conservation_verified`, `dcf_conservation_verified`,
   * `ev_bridge_verified`, `sensitivity_monotonicity_verified`) sealed under
   * `valuation_merkle_root`.
   * POST /api/v1/seller/valuation.
   */
  async runValuation(
    req: ValuationRequest = { demo: true },
  ): Promise<ValuationResponse> {
    const { req: transportOpts, payload: body } = splitRequestOptions(req);
    return this.post<ValuationResponse>(ENDPOINTS.sellerValuation, body, transportOpts);
  }
}

// ---------------------------------------------------------------------------
// Default export (CJS-friendly: `const { OmniOneClient } = require(...)`
// works alongside `import { OmniOneClient } from ...`).
// ---------------------------------------------------------------------------

export default OmniOneClient;

// ---------------------------------------------------------------------------
// Re-exports from close.ts live in that module to avoid cycles; the key
// close helpers are ALSO defined here (closeToCsv/reorderToCsv/repliesToTxt)
// so single-file consumers (`import ... from "./index.js"`) need no second
// import. close.ts re-exports them for the "./close" subpath.
// ---------------------------------------------------------------------------

// ---------------------------------------------------------------------------
// Appendix: endpoint map (for server implementers + Go SDK parity)
// ---------------------------------------------------------------------------
/**
 * ENDPOINT MAP (v4.1 parity — 49 endpoints)
 *  POST /api/v1/seller/briefing           { demo, folder?, seed }       -> BriefingBundle
 *  POST /api/v1/seller/scenarios/run      { demo, folder?, seed }       -> ScenariosResult
 *  POST /api/v1/seller/operations         { demo, seed }                -> OperationsResult
 *  POST /api/v1/seller/close              { demo, folder?, seed, shop } -> CloseBundle
 *  POST /api/v1/analyze                   { records }                   -> AnalyzeResult
 *  GET  /health                                                         -> HealthResult
 *  POST /api/v1/seller/verify             { close, proof | close_dir }  -> VerifyCloseResult
 *  POST /api/v1/seller/simulate           { demo, price_change_pct... } -> SimulateProfitResult
 *  GET  /api/v1/seller/history            ?shop=...&limit=...           -> CloseHistoryResult
 *  POST /api/v1/seller/tax-reserve        { demo, income_tax_rate_pct } -> TaxCashReserveResult
 *  POST /api/v1/seller/prove              { claim_id, proof | demo }    -> SelectiveDisclosureResult
 *  POST /api/v1/seller/ledger             { demo, currency, format }    -> AccountingLedgerResult
 *  POST /api/v1/seller/diff               { demo | close_a, close_b }   -> CloseDiffResult
 *  POST /api/v1/seller/audit-packet       { demo, format: json | zip }  -> AuditPacketResult | zip
 *  POST /api/v1/seller/fx                 { demo, base_currency }       -> FxNormalizeResult
 *  POST /api/v1/seller/sentinel           { demo | close, thresholds }  -> MarginSentinelResult
 *  POST /api/v1/seller/notify             { demo | close, channel }     -> NotifyPayloadResult
 *  POST /api/v1/seller/fee-audit          { demo | folder | close }     -> FeeAuditResult
 *  POST /api/v1/seller/portfolio          { demo | shops | closes }     -> PortfolioConsolidationResult
 *  POST /api/v1/seller/runway             { demo | close, horizon_days } -> CashRunwayResult
 *  POST /api/v1/seller/cohorts            { demo | events | folder }    -> CohortLtvResult
 *  POST /api/v1/seller/tax-season         { demo | closes | close }     -> TaxSeasonResult
 *  POST /api/v1/seller/pricing            { demo | close | folder }     -> PricingOptimizerResult
 *  POST /api/v1/seller/landed-cost        { demo | items | shipment }   -> LandedCostResult
 *  POST /api/v1/seller/dead-stock         { demo | close | folder }     -> DeadStockResult
 *  POST /api/v1/seller/ad-roas            { demo | campaigns | close }  -> AdRoasResult
 *  POST /api/v1/seller/cfo                { demo | close | folder }     -> CfoBriefResult
 *  POST /api/v1/seller/subscriptions      { demo | events | folder }    -> SubscriptionMetricsReport
 *  POST /api/v1/seller/nexus              { demo | orders | folder }    -> NexusAuditReport
 *  POST /api/v1/seller/payouts            { demo | payouts | deposits } -> PayoutReconcileReport
 *  POST /api/v1/seller/chargebacks        { demo | orders | disputes }  -> ChargebackShieldReport
 *  POST /api/v1/seller/statements         { demo | close | balances }   -> FinancialStatementsReport
 *  POST /api/v1/seller/rebalance          { demo | warehouses | lanes } -> WarehouseRebalanceReport
 *  POST /api/v1/seller/ar-aging           { demo | invoices | accounts } -> ArAgingReport
 *  POST /api/v1/seller/promo-audit        { demo | orders | promo_rules } -> PromoAuditReport
 *  POST /api/v1/seller/budget-variance    { demo | plan_data | lines }  -> BudgetVarianceReport
 *  POST /api/v1/seller/suppliers          { demo | pos | folder }       -> SupplierScorecardReport
 *  POST /api/v1/seller/payroll            { demo | employees | folder } -> PayrollBurdenReport
 *  POST /api/v1/seller/shipping-audit     { demo | shipments | folder } -> ShippingAuditReport
 *  POST /api/v1/seller/cap-table          { demo | cap_table_payload }  -> CapTableResponse
 *  POST /api/v1/seller/intercompany       { demo | consolidation_payload } -> IntercompanyResponse
 *  POST /api/v1/seller/debt-covenants     { demo | debt_payload, sofr_shock_bps } -> DebtCovenantsResponse
 *  POST /api/v1/seller/rev-rec            { demo | rev_rec_payload, report_period } -> RevRecResponse
 *  POST /api/v1/seller/treasury-sweep     { demo | treasury_payload, as_of_date } -> TreasurySweepResponse
 *  POST /api/v1/seller/inventory-costing  { demo | costing_payload, reporting_method } -> InventoryCostingResponse
 *  POST /api/v1/seller/tax-provision      { demo | tax_payload, tax_year } -> TaxProvisionResponse
 *  POST /api/v1/seller/board-pack         { demo | board_payload, quarter, include_html } -> BoardPackResponse
 *  POST /api/v1/seller/lease-accounting   { demo | lease_payload, as_of_period, report_month_index } -> LeaseAccountingResponse
 *  POST /api/v1/seller/valuation          { demo | valuation_payload, wacc_override_pct, terminal_growth_pct } -> ValuationResponse
 *
 * AUTH: X-API-Key header when apiKey configured (server enforces iff set).
 * RETRY: 3 tries on 429/5xx/408 + network errors; backoff 400/800ms+jitter.
 * TIMEOUT: 30s default per attempt (AbortController).
 * CITATIONS: every response field named `citation` / `evidence` passes
 * through verbatim (file:line). Client never rewrites them; CSV renderers
 * copy them cell-for-cell.
 */
export const ENDPOINTS = {
  briefing: "/api/v1/seller/briefing",
  scenariosRun: "/api/v1/seller/scenarios/run",
  operations: "/api/v1/seller/operations",
  close: "/api/v1/seller/close",
  analyze: "/api/v1/analyze",
  health: "/health",
  sellerVerify: "/api/v1/seller/verify",
  sellerSimulate: "/api/v1/seller/simulate",
  sellerHistory: "/api/v1/seller/history",
  sellerTaxReserve: "/api/v1/seller/tax-reserve",
  sellerProve: "/api/v1/seller/prove",
  sellerLedger: "/api/v1/seller/ledger",
  sellerDiff: "/api/v1/seller/diff",
  sellerAuditPacket: "/api/v1/seller/audit-packet",
  sellerFx: "/api/v1/seller/fx",
  sellerSentinel: "/api/v1/seller/sentinel",
  sellerNotify: "/api/v1/seller/notify",
  sellerFeeAudit: "/api/v1/seller/fee-audit",
  sellerPortfolio: "/api/v1/seller/portfolio",
  sellerRunway: "/api/v1/seller/runway",
  sellerCohorts: "/api/v1/seller/cohorts",
  sellerTaxSeason: "/api/v1/seller/tax-season",
  sellerPricing: "/api/v1/seller/pricing",
  sellerLandedCost: "/api/v1/seller/landed-cost",
  sellerDeadStock: "/api/v1/seller/dead-stock",
  sellerAdRoas: "/api/v1/seller/ad-roas",
  sellerCfo: "/api/v1/seller/cfo",
  sellerSubscriptions: "/api/v1/seller/subscriptions",
  sellerNexus: "/api/v1/seller/nexus",
  sellerPayouts: "/api/v1/seller/payouts",
  sellerChargebacks: "/api/v1/seller/chargebacks",
  sellerStatements: "/api/v1/seller/statements",
  sellerRebalance: "/api/v1/seller/rebalance",
  sellerArAging: "/api/v1/seller/ar-aging",
  sellerPromoAudit: "/api/v1/seller/promo-audit",
  sellerBudgetVariance: "/api/v1/seller/budget-variance",
  sellerSuppliers: "/api/v1/seller/suppliers",
  sellerPayroll: "/api/v1/seller/payroll",
  sellerShippingAudit: "/api/v1/seller/shipping-audit",
  sellerCapTable: "/api/v1/seller/cap-table",
  sellerIntercompany: "/api/v1/seller/intercompany",
  sellerDebtCovenants: "/api/v1/seller/debt-covenants",
  sellerRevRec: "/api/v1/seller/rev-rec",
  sellerTreasurySweep: "/api/v1/seller/treasury-sweep",
  sellerInventoryCosting: "/api/v1/seller/inventory-costing",
  sellerTaxProvision: "/api/v1/seller/tax-provision",
  sellerBoardPack: "/api/v1/seller/board-pack",
  sellerLeaseAccounting: "/api/v1/seller/lease-accounting",
  sellerValuation: "/api/v1/seller/valuation",
} as const;

/** Endpoint path union type. */
export type EndpointPath = (typeof ENDPOINTS)[keyof typeof ENDPOINTS];
