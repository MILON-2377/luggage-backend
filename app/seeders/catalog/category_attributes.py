# app/seeders/catalog/category_attributes.py
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models.category_attribute import CategoryAttribute
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_category import ProductCategory

CATEGORY_ATTRIBUTES_SEED: list[dict] = [
    # Industrial Machinery
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444001"),
        "category_slug": "industrial-machinery",
        "attribute_slug": "voltage-rating",
        "is_required": True,
        "display_order": 1,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444002"),
        "category_slug": "industrial-machinery",
        "attribute_slug": "power-consumption",
        "is_required": True,
        "display_order": 2,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444003"),
        "category_slug": "industrial-machinery",
        "attribute_slug": "certifications-standards",
        "is_required": True,
        "display_order": 3,
    },
    # CNC & Milling Equipment
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444004"),
        "category_slug": "cnc-milling-equipment",
        "attribute_slug": "voltage-rating",
        "is_required": True,
        "display_order": 1,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444005"),
        "category_slug": "cnc-milling-equipment",
        "attribute_slug": "power-consumption",
        "is_required": True,
        "display_order": 2,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444006"),
        "category_slug": "cnc-milling-equipment",
        "attribute_slug": "body-material",
        "is_required": False,
        "display_order": 3,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444007"),
        "category_slug": "cnc-milling-equipment",
        "attribute_slug": "model-series-code",
        "is_required": False,
        "display_order": 4,
    },
    # Packaging & Filling Lines
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444008"),
        "category_slug": "packaging-filling-lines",
        "attribute_slug": "voltage-rating",
        "is_required": True,
        "display_order": 1,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444009"),
        "category_slug": "packaging-filling-lines",
        "attribute_slug": "max-operating-pressure",
        "is_required": False,
        "display_order": 2,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444010"),
        "category_slug": "packaging-filling-lines",
        "attribute_slug": "ingress-protection-rating",
        "is_required": True,
        "display_order": 3,
    },
    # Electrical & Power Systems
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444011"),
        "category_slug": "electrical-power-systems",
        "attribute_slug": "voltage-rating",
        "is_required": True,
        "display_order": 1,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444012"),
        "category_slug": "electrical-power-systems",
        "attribute_slug": "power-consumption",
        "is_required": True,
        "display_order": 2,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444013"),
        "category_slug": "electrical-power-systems",
        "attribute_slug": "certifications-standards",
        "is_required": True,
        "display_order": 3,
    },
    # Power Supplies & Inverters
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444014"),
        "category_slug": "power-supplies-inverters",
        "attribute_slug": "voltage-rating",
        "is_required": True,
        "display_order": 1,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444015"),
        "category_slug": "power-supplies-inverters",
        "attribute_slug": "power-consumption",
        "is_required": True,
        "display_order": 2,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444016"),
        "category_slug": "power-supplies-inverters",
        "attribute_slug": "ingress-protection-rating",
        "is_required": False,
        "display_order": 3,
    },
    # Switchgear & Circuit Breakers
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444017"),
        "category_slug": "switchgear-circuit-breakers",
        "attribute_slug": "voltage-rating",
        "is_required": True,
        "display_order": 1,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444018"),
        "category_slug": "switchgear-circuit-breakers",
        "attribute_slug": "body-material",
        "is_required": False,
        "display_order": 2,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444019"),
        "category_slug": "switchgear-circuit-breakers",
        "attribute_slug": "certifications-standards",
        "is_required": True,
        "display_order": 3,
    },
    # Sensors & Instrumentation
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444020"),
        "category_slug": "sensors-instrumentation",
        "attribute_slug": "ingress-protection-rating",
        "is_required": True,
        "display_order": 1,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444021"),
        "category_slug": "sensors-instrumentation",
        "attribute_slug": "remote-telemetry-ready",
        "is_required": False,
        "display_order": 2,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444022"),
        "category_slug": "sensors-instrumentation",
        "attribute_slug": "calibration-due-date",
        "is_required": False,
        "display_order": 3,
    },
    # Flow & Pressure Transmitters
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444023"),
        "category_slug": "flow-pressure-transmitters",
        "attribute_slug": "max-operating-pressure",
        "is_required": True,
        "display_order": 1,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444024"),
        "category_slug": "flow-pressure-transmitters",
        "attribute_slug": "body-material",
        "is_required": True,
        "display_order": 2,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444025"),
        "category_slug": "flow-pressure-transmitters",
        "attribute_slug": "ingress-protection-rating",
        "is_required": True,
        "display_order": 3,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444026"),
        "category_slug": "flow-pressure-transmitters",
        "attribute_slug": "remote-telemetry-ready",
        "is_required": False,
        "display_order": 4,
    },
    # Temperature & Level Sensors
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444027"),
        "category_slug": "temperature-level-sensors",
        "attribute_slug": "ingress-protection-rating",
        "is_required": True,
        "display_order": 1,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444028"),
        "category_slug": "temperature-level-sensors",
        "attribute_slug": "body-material",
        "is_required": False,
        "display_order": 2,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444029"),
        "category_slug": "temperature-level-sensors",
        "attribute_slug": "remote-telemetry-ready",
        "is_required": False,
        "display_order": 3,
    },
    # Fluid & Pneumatic Control
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444030"),
        "category_slug": "fluid-pneumatic-control",
        "attribute_slug": "max-operating-pressure",
        "is_required": True,
        "display_order": 1,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444031"),
        "category_slug": "fluid-pneumatic-control",
        "attribute_slug": "voltage-rating",
        "is_required": False,
        "display_order": 2,
    },
    # Valves & Actuators
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444032"),
        "category_slug": "valves-actuators",
        "attribute_slug": "max-operating-pressure",
        "is_required": True,
        "display_order": 1,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444033"),
        "category_slug": "valves-actuators",
        "attribute_slug": "body-material",
        "is_required": True,
        "display_order": 2,
    },
    {
        "id": uuid.UUID("44444444-4444-4444-8444-444444444034"),
        "category_slug": "valves-actuators",
        "attribute_slug": "voltage-rating",
        "is_required": False,
        "display_order": 3,
    },
]


async def seed_category_attributes(
    session: AsyncSession,
    categories: dict[str, ProductCategory],
    attributes: dict[str, ProductAttribute],
) -> dict[str, CategoryAttribute]:
    seeded: dict[str, CategoryAttribute] = {}

    for item in CATEGORY_ATTRIBUTES_SEED:
        category = categories[item["category_slug"]]
        attribute = attributes[item["attribute_slug"]]

        stmt = select(CategoryAttribute).where(CategoryAttribute.id == item["id"])
        existing = (await session.execute(stmt)).scalar_one_or_none()

        if existing is None:
            record = CategoryAttribute(
                id=item["id"],
                category_id=category.id,
                attribute_id=attribute.id,
                is_required=item["is_required"],
                display_order=item["display_order"],
            )
            session.add(record)
            seeded[f"{item['category_slug']}:{item['attribute_slug']}"] = record
        else:
            existing.category_id = category.id
            existing.attribute_id = attribute.id
            existing.is_required = item["is_required"]
            existing.display_order = item["display_order"]
            seeded[f"{item['category_slug']}:{item['attribute_slug']}"] = existing

    await session.flush()
    return seeded
