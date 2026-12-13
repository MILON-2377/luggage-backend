from app.modules.catalog.enums import ProductMediaRole
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_media import ProductMedia
from app.modules.media.enums import (
    MediaFileRole,
    MediaStatus,
    StorageLocationStatus,
)


def resolve_media_url(product_media: ProductMedia) -> str | None:
    asset = product_media.media_asset

    if asset is None or asset.status != MediaStatus.READY:
        return None

    original_file = next(
        (
            media_file
            for media_file in asset.files
            if media_file.file_role == MediaFileRole.ORIGINAL
        ),
        None,
    )

    if original_file is None:
        return None

    primary_location = next(
        (
            location
            for location in original_file.storage_locations
            if location.is_primary
            and location.status == StorageLocationStatus.READY
            and location.storage_url
        ),
        None,
    )

    if primary_location is None:
        return None

    return primary_location.storage_url


def resolve_primary_image_url(product: Product) -> str | None:
    for product_media in sorted(
        product.media,
        key=lambda item: (item.display_order, str(item.id)),
    ):
        if product_media.media_role != ProductMediaRole.PRIMARY:
            continue

        url = resolve_media_url(product_media)
        if url is not None:
            return url

    return None
