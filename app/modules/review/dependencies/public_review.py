import hashlib
import hmac
from typing import Annotated

from fastapi import Depends, Request

from app.core.config import settings
from app.core.database.unit_of_work import UnitOfWork
from app.core.generators.dependencies import IDGeneratorDep
from app.modules.review.dependencies.uow import get_review_uow
from app.modules.review.services.public_review import PublicReviewService


def get_public_review_service(
    uow: Annotated[UnitOfWork, Depends(get_review_uow)],
    id_generator: IDGeneratorDep,
) -> PublicReviewService:
    return PublicReviewService(
        uow=uow,
        id_generator=id_generator,
    )


PublicReviewServiceDep = Annotated[
    PublicReviewService,
    Depends(get_public_review_service),
]


def _resolve_client_ip(request: Request) -> str | None:
    if settings.TRUST_PROXY_HEADERS:
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            first_hop = forwarded_for.split(",")[0].strip()
            if first_hop:
                return first_hop

    if request.client is not None:
        return request.client.host

    return None


def get_client_ip_hash(request: Request) -> str | None:
    ip = _resolve_client_ip(request)

    if ip is None:
        return None

    return hmac.new(
        settings.REVIEW_IP_HASH_SALT.encode("utf-8"),
        ip.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()