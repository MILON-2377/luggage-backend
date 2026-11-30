
from sqlalchemy.orm import selectinload

from app.modules.catalog.models.category_media import CategoryMedia
from app.modules.catalog.models.product_category import ProductCategory
from app.modules.media.enums import (
    MediaFileRole,
    MediaStatus,
    StorageLocationStatus,
)
from app.modules.media.models import MediaStorageLocation
from app.modules.media.models.media_asset import MediaAsset
from app.modules.media.models.media_file import MediaFile


def _media_load_options():
    return (
        selectinload(ProductCategory.category_media)
        .joinedload(CategoryMedia.media_asset)
        .selectinload(MediaAsset.files)
        .selectinload(MediaFile.storage_locations),
    )


def _public_media_load_options():
    return (
        selectinload(ProductCategory.category_media)
        .joinedload(
            CategoryMedia.media_asset.and_(
                MediaAsset.status == MediaStatus.READY,
            ),
        )
        .selectinload(
            MediaAsset.files.and_(
                MediaFile.file_role == MediaFileRole.ORIGINAL,
            ),
        )
        .selectinload(
            MediaFile.storage_locations.and_(
                MediaStorageLocation.is_primary.is_(True),
                MediaStorageLocation.status == StorageLocationStatus.READY,
            ),
        ),
    )


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
