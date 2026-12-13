# app/seeders/catalog/attributes.py
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.enums import AttributeDataType
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_attribute_option import ProductAttributeOption

ATTRIBUTES_SEED: list[dict] = [
    {
        "id": uuid.UUID("22222222-2222-4222-8222-222222222001"),
        "name": "Voltage Rating",
        "slug": "voltage-rating",
        "description": "Nominal operating voltage of the equipment.",
        "data_type": AttributeDataType.NUMBER,
        "unit": "V",
        "is_custom_allowed": False,
        "options": [],
    },
    {
        "id": uuid.UUID("22222222-2222-4222-8222-222222222002"),
        "name": "Power Consumption",
        "slug": "power-consumption",
        "description": "Rated electrical power draw under nominal load.",
        "data_type": AttributeDataType.NUMBER,
        "unit": "W",
        "is_custom_allowed": False,
        "options": [],
    },
    {
        "id": uuid.UUID("22222222-2222-4222-8222-222222222003"),
        "name": "Max Operating Pressure",
        "slug": "max-operating-pressure",
        "description": "Maximum continuous working pressure rating.",
        "data_type": AttributeDataType.NUMBER,
        "unit": "bar",
        "is_custom_allowed": False,
        "options": [],
    },
    {
        "id": uuid.UUID("22222222-2222-4222-8222-222222222004"),
        "name": "Ingress Protection Rating",
        "slug": "ingress-protection-rating",
        "description": "Environmental dust and moisture protection standard.",
        "data_type": AttributeDataType.SELECT,
        "unit": None,
        "is_custom_allowed": True,
        "options": [
            {
                "id": uuid.UUID("33333333-3333-4333-8333-333333333001"),
                "label": "IP20",
                "value": "ip20",
                "display_order": 1,
            },
            {
                "id": uuid.UUID("33333333-3333-4333-8333-333333333002"),
                "label": "IP54",
                "value": "ip54",
                "display_order": 2,
            },
            {
                "id": uuid.UUID("33333333-3333-4333-8333-333333333003"),
                "label": "IP65",
                "value": "ip65",
                "display_order": 3,
            },
            {
                "id": uuid.UUID("33333333-3333-4333-8333-333333333004"),
                "label": "IP67",
                "value": "ip67",
                "display_order": 4,
            },
        ],
    },
    {
        "id": uuid.UUID("22222222-2222-4222-8222-222222222005"),
        "name": "Body Material",
        "slug": "body-material",
        "description": "Primary structural or housing material.",
        "data_type": AttributeDataType.SELECT,
        "unit": None,
        "is_custom_allowed": True,
        "options": [
            {
                "id": uuid.UUID("33333333-3333-4333-8333-333333333005"),
                "label": "Stainless Steel 316L",
                "value": "ss-316l",
                "display_order": 1,
            },
            {
                "id": uuid.UUID("33333333-3333-4333-8333-333333333006"),
                "label": "Anodized Aluminum",
                "value": "anodized-aluminum",
                "display_order": 2,
            },
            {
                "id": uuid.UUID("33333333-3333-4333-8333-333333333007"),
                "label": "Cast Iron",
                "value": "cast-iron",
                "display_order": 3,
            },
            {
                "id": uuid.UUID("33333333-3333-4333-8333-333333333008"),
                "label": "Polycarbonate",
                "value": "polycarbonate",
                "display_order": 4,
            },
        ],
    },
    {
        "id": uuid.UUID("22222222-2222-4222-8222-222222222006"),
        "name": "Certifications & Standards",
        "slug": "certifications-standards",
        "description": "Applicable safety, industrial, and compliance certifications.",
        "data_type": AttributeDataType.MULTI_SELECT,
        "unit": None,
        "is_custom_allowed": True,
        "options": [
            {
                "id": uuid.UUID("33333333-3333-4333-8333-333333333009"),
                "label": "CE",
                "value": "ce",
                "display_order": 1,
            },
            {
                "id": uuid.UUID("33333333-3333-4333-8333-333333333010"),
                "label": "UL Listed",
                "value": "ul-listed",
                "display_order": 2,
            },
            {
                "id": uuid.UUID("33333333-3333-4333-8333-333333333011"),
                "label": "RoHS",
                "value": "rohs",
                "display_order": 3,
            },
            {
                "id": uuid.UUID("33333333-3333-4333-8333-333333333012"),
                "label": "ATEX",
                "value": "atex",
                "display_order": 4,
            },
        ],
    },
    {
        "id": uuid.UUID("22222222-2222-4222-8222-222222222007"),
        "name": "Remote Telemetry Ready",
        "slug": "remote-telemetry-ready",
        "description": "Indicates built-in support for remote monitoring or fieldbus telemetry.",
        "data_type": AttributeDataType.BOOLEAN,
        "unit": None,
        "is_custom_allowed": False,
        "options": [],
    },
    {
        "id": uuid.UUID("22222222-2222-4222-8222-222222222008"),
        "name": "Model Series Code",
        "slug": "model-series-code",
        "description": "Manufacturer engineering series identifier.",
        "data_type": AttributeDataType.TEXT,
        "unit": None,
        "is_custom_allowed": False,
        "options": [],
    },
    {
        "id": uuid.UUID("22222222-2222-4222-8222-222222222009"),
        "name": "Calibration Due Date",
        "slug": "calibration-due-date",
        "description": "Reference factory calibration expiration or schedule date.",
        "data_type": AttributeDataType.DATE,
        "unit": None,
        "is_custom_allowed": False,
        "options": [],
    },
]


async def seed_attributes(
    session: AsyncSession,
) -> tuple[dict[str, ProductAttribute], dict[str, ProductAttributeOption]]:
    seeded_attributes: dict[str, ProductAttribute] = {}
    seeded_options: dict[str, ProductAttributeOption] = {}

    for attr_data in ATTRIBUTES_SEED:
        options_data = attr_data["options"]
        attr_fields = {k: v for k, v in attr_data.items() if k != "options"}

        stmt = select(ProductAttribute).where(ProductAttribute.id == attr_fields["id"])
        existing_attr = (await session.execute(stmt)).scalar_one_or_none()

        if existing_attr is None:
            attr = ProductAttribute(**attr_fields)
            session.add(attr)
            seeded_attributes[attr_fields["slug"]] = attr
        else:
            existing_attr.name = attr_fields["name"]
            existing_attr.slug = attr_fields["slug"]
            existing_attr.description = attr_fields["description"]
            existing_attr.data_type = attr_fields["data_type"]
            existing_attr.unit = attr_fields["unit"]
            existing_attr.is_custom_allowed = attr_fields["is_custom_allowed"]
            seeded_attributes[attr_fields["slug"]] = existing_attr

        for opt_data in options_data:
            opt_stmt = select(ProductAttributeOption).where(
                ProductAttributeOption.id == opt_data["id"]
            )
            existing_opt = (await session.execute(opt_stmt)).scalar_one_or_none()
            opt_fields = {
                "id": opt_data["id"],
                "attribute_id": attr_fields["id"],
                "label": opt_data["label"],
                "value": opt_data["value"],
                "display_order": opt_data["display_order"],
            }

            if existing_opt is None:
                opt = ProductAttributeOption(**opt_fields)
                session.add(opt)
                seeded_options[f"{attr_fields['slug']}:{opt_data['value']}"] = opt
            else:
                existing_opt.attribute_id = opt_fields["attribute_id"]
                existing_opt.label = opt_fields["label"]
                existing_opt.value = opt_fields["value"]
                existing_opt.display_order = opt_fields["display_order"]
                seeded_options[f"{attr_fields['slug']}:{opt_data['value']}"] = existing_opt

    await session.flush()
    return seeded_attributes, seeded_options