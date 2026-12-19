from fastapi import APIRouter

from app.api.v1.admin.routes.review import review

router = APIRouter(tags=["Admin Reviews"])

router.include_router(review.router, prefix="/reviews")
