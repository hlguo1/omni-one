"""Omni-One modular REST API route package (`meta`, `seller_sidecars`, `domain_closes`)."""
from __future__ import annotations

from fastapi import FastAPI

from omni_one.api.routes.domain_closes import mount_domain_close_routes
from omni_one.api.routes.meta import (
    COUNTERS,
    DOMAIN_CLOSES,
    OPENAPI_TAGS,
    bump,
    mount_meta_routes,
    prometheus_text,
    render_metrics,
)
from omni_one.api.routes.seller_sidecars import (
    _UPLOAD_ALLOWED_EXT,
    _UPLOAD_MAX_FILE_BYTES,
    _UPLOAD_MAX_FILES,
    _UPLOAD_MAX_TOTAL_BYTES,
    _load_close_from_path_for_api,
    _resolve_close_and_proof_for_api,
    _resolve_folder_or_400,
    _safe_upload_name,
    mount_seller_sidecar_routes,
)


def mount_ops_routes(app: FastAPI) -> None:
    """Mount all Omni-One meta, Seller OS sidecar, and domain close routes in canonical order."""
    mount_meta_routes(app)
    mount_seller_sidecar_routes(app)
    mount_domain_close_routes(app)


setup_ops_routes = mount_ops_routes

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
