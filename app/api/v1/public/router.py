
from fastapi import APIRouter

from app.api.v1.public.chat import router as chat_router
from app.api.v1.public.faq import router as faq_router
from app.api.v1.public.health import router as health_router
from app.api.v1.public.inquiry import router as inquiry_router
from app.api.v1.public.product import router as product_router
from app.api.v1.public.product_category import router as product_category_router
from app.api.v1.public.quotation import router as quotation_router
from app.api.v1.public.reviews import router as review_router

public_router = APIRouter(prefix="/public", tags=["Public Routes"])


public_router.include_router(health_router)
public_router.include_router(product_category_router)
public_router.include_router(product_router)
public_router.include_router(inquiry_router)
public_router.include_router(quotation_router)
public_router.include_router(review_router)
public_router.include_router(faq_router)
public_router.include_router(chat_router)
