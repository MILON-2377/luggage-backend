from fastapi import APIRouter

from app.api.v1.admin.routes.authentication.router import (
    router as authentication_router,
)
from app.api.v1.admin.routes.catalog.router import router as catalog_router
from app.api.v1.admin.routes.content.router import router as content_router
from app.api.v1.admin.routes.inquiry.router import router as inquiry_router
from app.api.v1.admin.routes.media.router import router as media_router
from app.api.v1.admin.routes.quotation.router import router as quotation_router
from app.api.v1.admin.routes.review.router import router as review_router

admin_router = APIRouter(prefix="/admin")

admin_router.include_router(authentication_router)
admin_router.include_router(media_router)
admin_router.include_router(catalog_router)
admin_router.include_router(quotation_router)
admin_router.include_router(inquiry_router)
admin_router.include_router(review_router)
admin_router.include_router(content_router)
