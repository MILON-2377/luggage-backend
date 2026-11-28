from fastapi import APIRouter

from app.api.v1.admin.routes.catalog.product import router as product_router
from app.api.v1.admin.routes.catalog.product_attribute import (
    router as product_attribute_router,
)
from app.api.v1.admin.routes.catalog.product_category import (
    router as product_category_router,
)

router = APIRouter(prefix="/catalog", tags=["Product Catalog"])

router.include_router(product_category_router)
router.include_router(product_attribute_router)
router.include_router(product_router)
