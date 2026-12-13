# app/seeders/catalog/variants.py
import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums.record_status import RecordStatus
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_variant import ProductVariant
from app.seeders.catalog.products import CATEGORY_PRODUCT_BLUEPRINTS

VARIANT_PROFILES: list[tuple[str, str, str, Decimal, str | None]] = [
    ("standard", "Standard Spec", "Standard Spec", Decimal("0.00"), None),
    ("heavy_duty", "Heavy Duty Spec", "Heavy Duty Spec", Decimal("125.00"), "USD"),
    ("high_temp", "High Temp Spec", "High Temp Spec", Decimal("240.00"), "USD"),
]


def _build_variants_seed() -> list[dict]:
    items: list[dict] = []
    seq = 0
    for prod_idx, (_, code_prefix, _, _, _, _, _) in enumerate(
        CATEGORY_PRODUCT_BLUEPRINTS, start=1
    ):
        product_code = f"{code_prefix}-{prod_idx:03d}"
        product_id = uuid.UUID(f"55555555-5555-4555-8555-{prod_idx:012d}")

        for v_idx, (v_type, v_val, v_name, add_price, currency) in enumerate(
            VARIANT_PROFILES, start=1
        ):
            seq += 1
            status = (
                RecordStatus.PUBLISHED
                if prod_idx <= 92
                else (RecordStatus.DRAFT if prod_idx <= 97 else RecordStatus.ARCHIVED)
            )
            items.append(
                {
                    "id": uuid.UUID(f"66666666-6666-4666-8666-{seq:012d}"),
                    "product_code": product_code,
                    "product_id": product_id,
                    "sku": f"{product_code}-V{v_idx}",
                    "name": f"{product_code} {v_name}",
                    "variant_type": v_type,
                    "variant_value": v_val,
                    "additional_price": add_price,
                    "currency": currency,
                    "display_order": v_idx,
                    "status": status,
                }
            )
    return items


VARIANTS_SEED: list[dict] = _build_variants_seed()


async def seed_variants(
    session: AsyncSession,
    products: dict[str, Product],
) -> dict[str, ProductVariant]:
    seeded: dict[str, ProductVariant] = {}

    for item in VARIANTS_SEED:
        product = products[item["product_code"]]
        stmt = select(ProductVariant).where(ProductVariant.id == item["id"])
        existing = (await session.execute(stmt)).scalar_one_or_none()

        fields = {
            "product_id": product.id,
            "sku": item["sku"],
            "name": item["name"],
            "variant_type": item["variant_type"],
            "variant_value": item["variant_value"],
            "additional_price": item["additional_price"],
            "currency": item["currency"],
            "display_order": item["display_order"],
            "status": item["status"],
        }

        if existing is None:
            variant = ProductVariant(id=item["id"], **fields)
            session.add(variant)
            seeded[item["sku"]] = variant
        else:
            for key, val in fields.items():
                setattr(existing, key, val)
            existing.deleted_at = None
            seeded[item["sku"]] = existing

    await session.flush()
    return seeded