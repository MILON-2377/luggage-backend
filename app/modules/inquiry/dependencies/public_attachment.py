import uuid
from typing import Annotated

from fastapi import Depends

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.modules.inquiry.errors.inquiry import InquiryAttachmentNotFoundError
from app.modules.media.contracts.repositories.media_asset import (
    AbstractMediaAssetRepository,
)
from app.modules.media.dependencies.uow import get_media_uow


async def ensure_public_attachment_upload(
    media_asset_id: uuid.UUID,
    uow: Annotated[AbstractUnitOfWork, Depends(get_media_uow)],
) -> None:
    media_asset_repository = uow.get_repository(AbstractMediaAssetRepository)

    asset = await media_asset_repository.get_by_id(media_asset_id)

    if asset is None or asset.uploaded_by is not None:
        raise InquiryAttachmentNotFoundError(media_asset_id)
