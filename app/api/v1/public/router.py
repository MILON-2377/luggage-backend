from fastapi import APIRouter

from app.api.v1.public.health import router as health_router
from app.api.v1.public.product_category import router as product_category_router

public_router = APIRouter()


public_router.include_router(health_router)
public_router.include_router(product_category_router)
