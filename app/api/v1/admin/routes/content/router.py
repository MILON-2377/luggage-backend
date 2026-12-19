from fastapi import APIRouter

from app.api.v1.admin.routes.content.faq import (
    router as faq_router,
)

router = APIRouter(tags=["Content"])

router.include_router(faq_router)