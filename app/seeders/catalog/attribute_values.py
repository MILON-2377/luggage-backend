# app/seeders/catalog/attribute_values.py
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_attribute_option import ProductAttributeOption
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue
from app.modules.catalog.models.product_attribute_value_option import (
    ProductAttributeValueOption,
)
from app.seeders.catalog.products import CATEGORY_PRODUCT_BLUEPRINTS


def _build_attribute_values_seed() -> list[dict]:
    items: list[dict] = []
    val_seq = 0
    opt_link_seq = 0

    for prod_idx, (_, code_prefix, _, _, _, _, _) in enumerate(
        CATEGORY_PRODUCT_BLUEPRINTS, start=1
    ):
        product_code = f"{code_prefix}-{prod_idx:03d}"
        product_id = uuid.UUID(f"55555555-5555-4555-8555-{prod_idx:012d}")

        # 1. Voltage Rating (number)
        val_seq += 1
        voltage = str(24 + ((prod_idx * 36) % 376))
        items.append(
            {
                "id": uuid.UUID(f"77777777-7777-4777-8777-{val_seq:012d}"),
                "product_code": product_code,
                "product_id": product_id,
                "attribute_slug": "voltage-rating",
                "option_key": None,
                "multi_option_keys": [],
                "custom_attribute_name": None,
                "custom_attribute_unit": None,
                "value": voltage,
                "is_custom": False,
                "display_order": 1,
            }
        )

        # 2. Ingress Protection Rating (select)
        val_seq += 1
        ip_vals = ["ip20", "ip54", "ip65", "ip67"]
        ip_val = ip_vals[prod_idx % len(ip_vals)]
        items.append(
            {
                "id": uuid.UUID(f"77777777-7777-4777-8777-{val_seq:012d}"),
                "product_code": product_code,
                "product_id": product_id,
                "attribute_slug": "ingress-protection-rating",
                "option_key": f"ingress-protection-rating:{ip_val}",
                "multi_option_keys": [],
                "custom_attribute_name": None,
                "custom_attribute_unit": None,
                "value": ip_val,
                "is_custom": False,
                "display_order": 2,
            }
        )

        # 3. Certifications & Standards (multi_select)
        val_seq += 1
        cert_pair = (
            ["certifications-standards:ce", "certifications-standards:rohs"]
            if prod_idx % 2 == 0
            else ["certifications-standards:ce", "certifications-standards:ul-listed"]
        )
        link_ids: list[uuid.UUID] = []
        for _ in cert_pair:
            opt_link_seq += 1
            link_ids.append(uuid.UUID(f"88888888-8888-4888-8888-{opt_link_seq:012d}"))

        items.append(
            {
                "id": uuid.UUID(f"77777777-7777-4777-8777-{val_seq:012d}"),
                "product_code": product_code,
                "product_id": product_id,
                "attribute_slug": "certifications-standards",
                "option_key": None,
                "multi_option_keys": cert_pair,
                "multi_link_ids": link_ids,
                "custom_attribute_name": None,
                "custom_attribute_unit": None,
                "value": ",".join(k.split(":", 1)[1] for k in cert_pair),
                "is_custom": False,
                "display_order": 3,
            }
        )

        # 4. Custom attribute on every 5th product
        if prod_idx % 5 == 0:
            val_seq += 1
            items.append(
                {
                    "id": uuid.UUID(f"77777777-7777-4777-8777-{val_seq:012d}"),
                    "product_code": product_code,
                    "product_id": product_id,
                    "attribute_slug": None,
                    "option_key": None,
                    "multi_option_keys": [],
                    "multi_link_ids": [],
                    "custom_attribute_name": "Duty Cycle Rating",
                    "custom_attribute_unit": "%",
                    "value": "100",
                    "is_custom": True,
                    "display_order": 4,
                }
            )

    return items


ATTRIBUTE_VALUES_SEED: list[dict] = _build_attribute_values_seed()


async def seed_attribute_values(
    session: AsyncSession,
    products: dict[str, Product],
    attributes: dict[str, ProductAttribute],
    options: dict[str, ProductAttributeOption],
) -> dict[uuid.UUID, ProductAttributeValue]:
    seeded: dict[uuid.UUID, ProductAttributeValue] = {}

    for item in ATTRIBUTE_VALUES_SEED:
        product = products[item["product_code"]]
        attribute = (
            attributes[item["attribute_slug"]]
            if item["attribute_slug"] is not None
            else None
        )
        single_option = (
            options[item["option_key"]] if item["option_key"] is not None else None
        )

        stmt = select(ProductAttributeValue).where(ProductAttributeValue.id == item["id"])
        existing = (await session.execute(stmt)).scalar_one_or_none()

        fields = {
            "product_id": product.id,
            "attribute_id": attribute.id if attribute is not None else None,
            "option_id": single_option.id if single_option is not None else None,
            "custom_attribute_name": item["custom_attribute_name"],
            "custom_attribute_unit": item["custom_attribute_unit"],
            "value": item["value"],
            "is_custom": item["is_custom"],
            "display_order": item["display_order"],
        }

        if existing is None:
            attr_val = ProductAttributeValue(id=item["id"], **fields)
            session.add(attr_val)
            seeded[item["id"]] = attr_val
        else:
            for key, val in fields.items():
                setattr(existing, key, val)
            seeded[item["id"]] = existing

        multi_keys: list[str] = item.get("multi_option_keys") or []
        multi_link_ids: list[uuid.UUID] = item.get("multi_link_ids") or []
        for opt_key, link_id in zip(multi_keys, multi_link_ids):
            opt_obj = options[opt_key]
            link_stmt = select(ProductAttributeValueOption).where(
                ProductAttributeValueOption.id == link_id
            )
            existing_link = (await session.execute(link_stmt)).scalar_one_or_none()
            if existing_link is None:
                session.add(
                    ProductAttributeValueOption(
                        id=link_id,
                        product_attribute_value_id=item["id"],
                        option_id=opt_obj.id,
                    )
                )
            else:
                existing_link.product_attribute_value_id = item["id"]
                existing_link.option_id = opt_obj.id

    await session.flush()
    return seeded