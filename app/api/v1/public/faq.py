from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.core.rate_limit.dependencies import rate_limit
from app.core.rate_limit.policies import RateLimitPolicyName
from app.modules.content.contracts.services.faq import AbstractFaqService
from app.modules.content.dependencies.faq import get_faq_service
from app.modules.content.enums import Language
from app.modules.content.schemas.faq import PublicFaqListResponse

router = APIRouter(prefix="/faqs")


@router.get(
    "",
    response_model=PublicFaqListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.PUBLIC_API)),
    ],
)
async def get_public_faqs(
    response: Response,
    service: Annotated[AbstractFaqService, Depends(get_faq_service)],
    language: Language | None = None,
) -> PublicFaqListResponse:
    result = await service.get_public_faqs(language)

    response.headers["Cache-Control"] = "public, max-age=300"

    return PublicFaqListResponse.model_validate(result)