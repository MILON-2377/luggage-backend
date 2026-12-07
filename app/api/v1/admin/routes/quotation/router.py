from fastapi import APIRouter

from app.api.v1.admin.routes.quotation.quotation import (
    router as quotation_router,
)

router = APIRouter(tags=["Quotations"])

router.include_router(quotation_router)
