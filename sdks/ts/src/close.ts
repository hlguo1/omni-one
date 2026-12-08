/**
 * Omni-One TS SDK — close submodule (`@omni-one/sdk-ts/close`, v4.1.0 / 49 endpoints).
 * =====================================================================
 * Re-exports the close helpers + sidecar types for consumers who only need the
 * daily-close ritual or typed sidecar contracts (smaller import surface, same
 * citation guarantees).
 *
 * ```ts
 * import { closeToCsv, repliesToTxt, assertCloseShape } from "@omni-one/sdk-ts/close";
 * import type { CloseBundle, ReorderLine, ReplyItem, KPIs } from "@omni-one/sdk-ts/close";
 * ```
 *
 * CITATION RULE (load-bearing): every helper copies `citation` / `evidence`
 * / `draft` / `po_draft` strings VERBATIM (file:line preserved). Never
 * strip, lowercase, truncate, or re-map them. The smoke test
 * (tests/run.mjs) asserts citations still match /inventory\.csv:/ after
 * each transform.
 */

export type {
  CloseBundle,
  CloseCSVBundle,
  KPIs,
  BestSeller,
  ReorderLine,
  ReplyItem,
  MoneyLeak,
  ListingFix,
  BriefingBundle,
  ScenarioDecision,
  ScenariosResult,
  // v2.0–v4.1 sidecar response types
  VerifyCheckItem,
  VerifyCloseResult,
  SimulateProfitSnapshot,
  SimulateProfitDeltas,
  SimulateProfitResult,
  CloseHistoryChain,
  CloseHistoryStreak,
  CloseHistoryMarginTrend,
  CloseHistoryResult,
  TaxCashReserveResult,
  DisclosureClaim,
  MerklePathStep,
  SelectiveDisclosureResult,
  LedgerEntry,
  VcpAnchor,
  AccountingLedgerResult,
  ProfitBridge,
  SkuMoverItem,
  CloseDiffOperations,
  CloseDiffVcpChain,
  CloseDiffResult,
  AuditPacketFileEntry,
  AuditPacketVcp,
  AuditPacketLedgerSummary,
  AuditPacketResult,
  AuditPacketZipResult,
  FxNormalizedKpis,
  FxSkuPnlRow,
  FxSensitivityRow,
  FxCurrencyExposure,
  FxExposureSummary,
  FxNormalizeResult,
  MarginSentinelAlert,
  MarginSentinelResult,
  NotifyPayloadResult,
  FeeOverchargeItem,
  FeeWatchItem,
  FeeAuditChannelSummary,
  FeeRootCauseSummary,
  FeeAuditResult,
  PortfolioShopEntry,
  PortfolioShopRanking,
  PortfolioMerkleLeaf,
  PortfolioConsolidatedKpis,
  PortfolioEliminationsSummary,
  PortfolioConsolidationResult,
  CashRunwayBillItem,
  CashRunwayDailyEntry,
  CashRunwayAlert,
  CashRunwayWhatIfTerm,
  CashRunwayTotals,
  CashRunwayAssumptions,
  CashRunwayResult,
  CohortRetentionRow,
  CohortRfmSegment,
  CohortWinbackTarget,
  CohortLtvResult,
  TaxSeasonDeductionItem,
  TaxSeasonRecordedTotals,
  TaxSeason1099kBridge,
  TaxSeasonScheduleCLine,
  TaxSeasonScheduleC,
  TaxSeasonTaxEstimate,
  TaxSeasonQuarterlyVoucher,
  TaxSeasonVaultCoverage,
  TaxSeasonVcpAnchor,
  TaxSeasonResult,
  PricingBundleOffer,
  PricingGuardrailBand,
  PricingSkuRecommendation,
  PricingBundleOpportunity,
  PricingOptimizerResult,
  LandedCostItemInput,
  LandedCostSharedBreakdown,
  LandedCostItemStressTest,
  LandedCostTariffStressTest,
  LandedCostItemResult,
  LandedCostCatalogPatchEntry,
  LandedCostResult,
  DeadStockItemInput,
  DeadStockMarkdownTier,
  DeadStockClassificationSummary,
  DeadStockSkuItem,
  DeadStockLiquidationCandidate,
  DeadStockResult,
  AdRoasCampaignInput,
  AdRoasCampaignResult,
  AdRoasVerdictSummary,
  AdRoasChannelSummary,
  AdRoasShiftOut,
  AdRoasShiftIn,
  AdRoasReallocationPlan,
  AdRoasResult,
  CfoBriefPillars,
  CfoBriefExecutiveKpis,
  CfoPriorityAction,
  CfoEngineCommitment,
  CfoBriefVcpAnchor,
  CfoBriefResult,
  DunningRecoveryItem,
  SubscriptionPlanBreakdown,
  SubscriptionMetricsReport,
  StateNexusRow,
  NexusRegistrationItem,
  NexusAuditReport,
  PayoutBatchResult,
  PayoutExceptionItem,
  PayoutProcessorSummary,
  PayoutReconcileReport,
  ChargebackRepresentmentItem,
  SkuDefectRow,
  CustomerRiskRow,
  ChargebackShieldReport,
  IncomeStatement,
  BalanceSheet,
  CashFlowStatement,
  FinancialRatios,
  FinancialStatementsReport,
  WarehouseTransferOrder,
  WarehouseNodeSummary,
  WarehouseRebalanceReport,
  ArAgingBucket,
  ArAccountRiskRow,
  ArCollectionAction,
  ArAgingReport,
  PromoCodeAuditRow,
  PromoActionItem,
  PromoAuditReport,
  BudgetLineVariance,
  SkuPriceVolumeRow,
  BudgetVarianceReport,
  SupplierScoreRow,
  SupplierActionItem,
  SupplierScorecardReport,
  EmployeePayrollRow,
  PayrollBurdenReport,
  ShippingClaimTicket,
  ShippingCarrierSummary,
  ShippingAuditReport,
  CapTableRoundTerms,
  CapTableHolderRow,
  CapTableConversionItem,
  CapTableExitPayoutRow,
  CapTableExitScenario,
  CapTableResponse,
  IntercompanyEntityRow,
  IntercompanyEliminationItem,
  IntercompanyMismatchItem,
  IntercompanyIncomeStatement,
  IntercompanyBalanceSheet,
  IntercompanyResponse,
  DebtPortfolioSummary,
  DebtFacilityRow,
  DebtCovenantResult,
  DebtRateShockScenario,
  DebtJournalEntry,
  DebtCovenantsResponse,
  RevRecPeriodSummary,
  RevRecContractRow,
  RevRecRollforwardRow,
  RevRecJournalEntry,
  RevRecResponse,
  TreasuryPreSweepSummary,
  TreasuryPostSweepSummary,
  TreasuryAccountRow,
  TreasuryTransferRow,
  TreasuryJournalEntry,
  TreasurySweepResponse,
  InventoryMethodTotals,
  InventorySkuBreakdown,
  InventoryJournalEntry,
  InventoryCostingResponse,
  TaxProvisionM1Bridge,
  TaxProvisionSummary,
  TaxProvisionQuarterlyRow,
  TaxProvisionJournalEntry,
  TaxProvisionResponse,
  BoardPackPillarCard,
  BoardPackResolution,
  BoardPackMerkleChain,
  BoardPackResponse,
  LeasePortfolioSummary,
  LeaseScheduleSummary,
  LeaseMaturityBucket,
  LeaseJournalEntry,
  LeaseAccountingResponse,
  ValuationWaccBreakdown,
  ValuationYearProjection,
  ValuationDcfSummary,
  ValuationFootballFieldRow,
  ValuationResponse,
  // Request & client option types
  ClientOptions,
  RequestOptions,
  CloseOptions,
  VerifyCloseOptions,
  SimulateProfitOptions,
  CloseHistoryOptions,
  TaxCashReserveOptions,
  ProveClaimOptions,
  AccountingLedgerOptions,
  DiffClosesOptions,
  AuditPacketOptions,
  FxNormalizeOptions,
  MarginSentinelOptions,
  NotifyPayloadOptions,
  FeeAuditRequest,
  PortfolioConsolidationRequest,
  CashRunwayRequest,
  CohortLtvRequest,
  TaxSeasonRequest,
  PricingOptimizerRequest,
  LandedCostRequest,
  DeadStockRequest,
  AdRoasRequest,
  CfoBriefRequest,
  SubscriptionMetricsRequest,
  NexusAuditRequest,
  PayoutReconcileRequest,
  ChargebackAuditRequest,
  FinancialStatementsRequest,
  WarehouseRebalanceRequest,
  ArAgingRequest,
  PromoAuditRequest,
  BudgetVarianceRequest,
  SupplierScorecardRequest,
  PayrollBurdenRequest,
  ShippingAuditRequest,
  CapTableRequest,
  IntercompanyRequest,
  DebtCovenantsRequest,
  RevRecRequest,
  TreasurySweepRequest,
  InventoryCostingRequest,
  TaxProvisionRequest,
  BoardPackRequest,
  LeaseAccountingRequest,
  ValuationRequest,
  EndpointPath,
} from "./index.js";

export {
  OmniOneClient,
  OmniOneError,
  OmniOneTimeoutError,
  OmniOneRateLimitError,
  assertCloseShape,
  briefingToCsv,
  closeToCsv,
  reorderToCsv,
  repliesToTxt,
  parseJsonPreservingCitations,
  isRetryableStatus,
  backoffDelayMs,
  buildHeaders,
  ENDPOINTS,
  SDK_VERSION,
  DEFAULT_TIMEOUT_MS,
  MAX_ATTEMPTS,
  BASE_BACKOFF_MS,
  RETRYABLE_STATUSES,
} from "./index.js";

import type { CloseBundle } from "./index.js";

/**
 * One-line owner summary for a close (headline passthrough).
 * Returns close.headline verbatim — no rewriting.
 */
export function closeHeadline(close: CloseBundle): string {
  return close.headline;
}

/**
 * True-profit accessor (close.kpis.true_profit passthrough).
 */
export function closeTrueProfit(close: CloseBundle): number {
  return close.kpis.true_profit;
}

/**
 * Money-at-risk accessor (close.kpis.money_at_risk_usd passthrough).
 */
export function closeMoneyAtRisk(close: CloseBundle): number {
  return close.kpis.money_at_risk_usd;
}

/**
 * SKUs that must be reordered TODAY (urgency === "ORDER TODAY").
 * Rows pass through by reference (citations intact).
 */
export function closeReordersToday(close: CloseBundle): CloseBundle["reorder_sheet"] {
  return (close.reorder_sheet ?? []).filter((r) => r.urgency === "ORDER TODAY");
}

/**
 * P0 replies (priority === "P0-reply-in-2h"). Drafts + citations intact.
 */
export function closeP0Replies(close: CloseBundle): CloseBundle["reply_queue"] {
  return (close.reply_queue ?? []).filter((q) => q.priority === "P0-reply-in-2h");
}

export default {
  closeHeadline,
  closeTrueProfit,
  closeMoneyAtRisk,
  closeReordersToday,
  closeP0Replies,
};
