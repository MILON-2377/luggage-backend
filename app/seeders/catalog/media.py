# app/seeders/catalog/media.py
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.enums import CategoryMediaRole, ProductMediaRole
from app.modules.catalog.models.category_media import CategoryMedia
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_category import ProductCategory
from app.modules.catalog.models.product_media import ProductMedia
from app.modules.media.models.media_asset import MediaAsset


def _build_category_media_seed(
    categories: dict[str, ProductCategory],
    media_assets: list[MediaAsset],
) -> list[dict]:
    items: list[dict] = []
    if not media_assets:
        return items

    seq = 0
    for cat_slug, category in categories.items():
        asset = media_assets[seq % len(media_assets)]
        seq += 1
        items.append(
            {
                "id": uuid.UUID(f"91111111-1111-4111-8111-{seq:012d}"),
                "category_slug": cat_slug,
                "category_id": category.id,
                "media_asset_id": asset.id,
                "media_role": CategoryMediaRole.THUMBNAIL,
                "display_order": 1,
            }
        )

        banner_asset = media_assets[seq % len(media_assets)]
        seq += 1
        items.append(
            {
                "id": uuid.UUID(f"91111111-1111-4111-8111-{seq:012d}"),
                "category_slug": cat_slug,
                "category_id": category.id,
                "media_asset_id": banner_asset.id,
                "media_role": CategoryMediaRole.BANNER,
                "display_order": 2,
            }
        )
    return items


def _build_product_media_seed(
    products: dict[str, Product],
    media_assets: list[MediaAsset],
) -> list[dict]:
    items: list[dict] = []
    if not media_assets:
        return items

    seq = 0
    for prod_code, product in products.items():
        primary_asset = media_assets[seq % len(media_assets)]
        seq += 1
        items.append(
            {
                "id": uuid.UUID(f"92222222-2222-4222-8222-{seq:012d}"),
                "product_code": prod_code,
                "product_id": product.id,
                "media_asset_id": primary_asset.id,
                "media_role": ProductMediaRole.PRIMARY,
                "display_order": 1,
            }
        )

        gallery_asset = media_assets[seq % len(media_assets)]
        seq += 1
        items.append(
            {
                "id": uuid.UUID(f"92222222-2222-4222-8222-{seq:012d}"),
                "product_code": prod_code,
                "product_id": product.id,
                "media_asset_id": gallery_asset.id,
                "media_role": ProductMediaRole.GALLERY,
                "display_order": 2,
            }
        )
    return items


async def seed_catalog_media(
    session: AsyncSession,
    categories: dict[str, ProductCategory],
    products: dict[str, Product],
) -> tuple[dict[str, CategoryMedia], dict[str, ProductMedia]]:
    seeded_category_media: dict[str, CategoryMedia] = {}
    seeded_product_media: dict[str, ProductMedia] = {}

    media_assets = list((await session.execute(select(MediaAsset))).scalars().all())
    if not media_assets:
        return seeded_category_media, seeded_product_media

    for item in _build_category_media_seed(categories, media_assets):
        stmt = select(CategoryMedia).where(CategoryMedia.id == item["id"])
        existing = (await session.execute(stmt)).scalar_one_or_none()

        fields = {
            "category_id": item["category_id"],
            "media_asset_id": item["media_asset_id"],
            "media_role": item["media_role"],
            "display_order": item["display_order"],
        }

        if existing is None:
            record = CategoryMedia(id=item["id"], **fields)
            session.add(record)
            seeded_category_media[
                f"{item['category_slug']}:{item['media_role'].value}"
            ] = record
        else:
            for key, val in fields.items():
                setattr(existing, key, val)
            seeded_category_media[
                f"{item['category_slug']}:{item['media_role'].value}"
            ] = existing

    for item in _build_product_media_seed(products, media_assets):
        stmt = select(ProductMedia).where(ProductMedia.id == item["id"])
        existing = (await session.execute(stmt)).scalar_one_or_none()

        fields = {
            "product_id": item["product_id"],
            "media_asset_id": item["media_asset_id"],
            "media_role": item["media_role"],
            "display_order": item["display_order"],
        }

        if existing is None:
            record = ProductMedia(id=item["id"], **fields)
            session.add(record)
            seeded_product_media[
                f"{item['product_code']}:{item['media_role'].value}"
            ] = record
        else:
            for key, val in fields.items():
                setattr(existing, key, val)
            seeded_product_media[
                f"{item['product_code']}:{item['media_role'].value}"
            ] = existing

    await session.flush()
    return seeded_category_media, seeded_product_media
