"""
data_mgmt v1 라우터.
원청: routers/opr — 협력사: routers/sup
"""
from __future__ import annotations

from fastapi import APIRouter

from aifixr.apps.data_mgmt.v1.routers.opr.opr_data_mgmt_router import router as opr_data_mgmt_router
from aifixr.apps.data_mgmt.v1.routers.reference.reference_router import router as reference_router
from aifixr.apps.data_mgmt.v1.routers.sup.sup_data_mgmt_router import router as sup_data_mgmt_router

data_mgmt_router = APIRouter()
data_mgmt_router.include_router(opr_data_mgmt_router)
data_mgmt_router.include_router(sup_data_mgmt_router)
data_mgmt_router.include_router(reference_router)

__all__ = ["data_mgmt_router", "opr_data_mgmt_router", "sup_data_mgmt_router", "reference_router"]
