from fastapi import APIRouter, Depends

from app.api.v1.admin.routes.inquiry.inquiry import router as inquiry_router
from app.modules.authentication.dependencies.current_admin import get_current_admin

router = APIRouter(
    tags=["Inquiries"],
    dependencies=[Depends(get_current_admin)],
)

router.include_router(inquiry_router)