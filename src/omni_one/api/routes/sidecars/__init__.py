"""Omni-One modular REST API Seller sidecars subpackage (`commerce`, `corporate`, `institutional`, `common`)."""
from __future__ import annotations

from fastapi import FastAPI

from omni_one.api.routes.sidecars.commerce import mount_commerce_sidecar_routes
from omni_one.api.routes.sidecars.common import (
    _UPLOAD_ALLOWED_EXT,
    _UPLOAD_MAX_FILE_BYTES,
    _UPLOAD_MAX_FILES,
    _UPLOAD_MAX_TOTAL_BYTES,
    _load_close_from_path_for_api,
    _resolve_close_and_proof_for_api,
    _resolve_folder_or_400,
    _safe_upload_name,
)
from omni_one.api.routes.sidecars.corporate import mount_corporate_sidecar_routes
from omni_one.api.routes.sidecars.institutional import (
    BoardPackRequest,
    CapTableRequest,
    DebtCovenantsRequest,
    IntercompanyRequest,
    InventoryCostingRequest,
    LeaseAccountingRequest,
    RevRecRequest,
    TaxProvisionRequest,
    TreasurySweepRequest,
    ValuationRequest,
    mount_institutional_sidecar_routes,
)


def mount_seller_sidecar_routes(app: FastAPI) -> None:
    """Register all Seller OS close and sidecar routes onto `app`."""
    mount_commerce_sidecar_routes(app)
    mount_corporate_sidecar_routes(app)
    mount_institutional_sidecar_routes(app)


__all__ = [
    "BoardPackRequest",
    "CapTableRequest",
    "DebtCovenantsRequest",
    "IntercompanyRequest",
    "InventoryCostingRequest",
    "LeaseAccountingRequest",
    "RevRecRequest",
    "TaxProvisionRequest",
    "TreasurySweepRequest",
    "ValuationRequest",
    "_UPLOAD_ALLOWED_EXT",
    "_UPLOAD_MAX_FILES",
    "_UPLOAD_MAX_FILE_BYTES",
    "_UPLOAD_MAX_TOTAL_BYTES",
    "_load_close_from_path_for_api",
    "_resolve_close_and_proof_for_api",
    "_resolve_folder_or_400",
    "_safe_upload_name",
    "mount_commerce_sidecar_routes",
    "mount_corporate_sidecar_routes",
    "mount_institutional_sidecar_routes",
    "mount_seller_sidecar_routes",
]
