from fastapi import APIRouter

from app.api.v1.public.health import router as health_router
from app.api.v1.public.inquiry import router as inquiry_router
from app.api.v1.public.inquiry_attachment import (
    router as inquiry_attachment_router,
)
from app.api.v1.public.product import router as product_router
from app.api.v1.public.product_category import router as product_category_router

public_router = APIRouter(prefix="/public", tags=["Public Routes"])


public_router.include_router(health_router)
public_router.include_router(product_category_router)
public_router.include_router(product_router)
public_router.include_router(inquiry_router)
public_router.include_router(inquiry_attachment_router)