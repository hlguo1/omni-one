"""
Omni-One Ops & Daily Close REST API — backward-compatible facade over `omni_one.api.routes`.

Route modules mounted onto the FastAPI application in canonical order:
  - `omni_one.api.routes.meta`: singleton `COUNTERS` (20 keys), `OPENAPI_TAGS` (9 tags),
    `DOMAIN_CLOSES` (12 closes), `bump()`, `render_metrics()` / `prometheus_text()`, and
    `/metrics`, `/api/v1/seller/export.csv`, `/api/v1/openapi-tags`.
  - `omni_one.api.routes.seller_sidecars`: `/api/v1/seller/close`, `/api/v1/seller/close/upload`,
    `/api/v1/seller/close.csv`, and all v2.0-v2.6 Seller OS sidecar endpoints (`/verify`,
    `/prove`, `/digest.html`, `/tax-reserve`, `/ledger`, `/diff`, `/audit-packet`, `/fx`,
    `/sentinel`, `/notify`, `/fee-audit`, `/portfolio`, `/runway`, `/cohorts`, `/checklist`,
    `/simulate`, `/history`).
  - `omni_one.api.routes.domain_closes`: all 11 non-seller domain close routes plus
    `/api/v1/auto/close` (pipeline, vision, micro, revenue, ops, returns, cashflow,
    reputation, forecast, rollup, auto).

Preserves 100% backward compatibility for `from omni_one.api.ops import ...` callers,
including shared `COUNTERS` singleton identity, `setup_ops_routes`, `mount_ops_routes`,
`prometheus_text`, `render_metrics`, `bump`, and all path/upload helpers. $0, offline-first.
"""
from __future__ import annotations

from omni_one.api.routes import (
    _UPLOAD_ALLOWED_EXT,
    _UPLOAD_MAX_FILE_BYTES,
    _UPLOAD_MAX_FILES,
    _UPLOAD_MAX_TOTAL_BYTES,
    COUNTERS,
    DOMAIN_CLOSES,
    OPENAPI_TAGS,
    _load_close_from_path_for_api,
    _resolve_close_and_proof_for_api,
    _resolve_folder_or_400,
    _safe_upload_name,
    bump,
    mount_domain_close_routes,
    mount_meta_routes,
    mount_ops_routes,
    mount_seller_sidecar_routes,
    prometheus_text,
    render_metrics,
    setup_ops_routes,
)

__all__ = [
    "COUNTERS",
    "DOMAIN_CLOSES",
    "OPENAPI_TAGS",
    "_UPLOAD_ALLOWED_EXT",
    "_UPLOAD_MAX_FILES",
    "_UPLOAD_MAX_FILE_BYTES",
    "_UPLOAD_MAX_TOTAL_BYTES",
    "_load_close_from_path_for_api",
    "_resolve_close_and_proof_for_api",
    "_resolve_folder_or_400",
    "_safe_upload_name",
    "bump",
    "mount_domain_close_routes",
    "mount_meta_routes",
    "mount_ops_routes",
    "mount_seller_sidecar_routes",
    "prometheus_text",
    "render_metrics",
    "setup_ops_routes",
]
