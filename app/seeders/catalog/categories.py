# app/seeders/catalog/categories.py
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.enums import ProductCategoryStatus
from app.modules.catalog.models.product_category import ProductCategory

CATEGORIES_SEED: list[dict] = [
    {
        "id": uuid.UUID("11111111-1111-4111-8111-111111111001"),
        "parent_id": None,
        "name": "Industrial Machinery",
        "slug": "industrial-machinery",
        "description": "Heavy-duty industrial processing, packaging, and fabrication machinery.",
        "display_order": 1,
        "status": ProductCategoryStatus.ACTIVE,
    },
    {
        "id": uuid.UUID("11111111-1111-4111-8111-111111111002"),
        "parent_id": uuid.UUID("11111111-1111-4111-8111-111111111001"),
        "name": "CNC & Milling Equipment",
        "slug": "cnc-milling-equipment",
        "description": "Precision computer numerical control machining centers and milling units.",
        "display_order": 1,
        "status": ProductCategoryStatus.ACTIVE,
    },
    {
        "id": uuid.UUID("11111111-1111-4111-8111-111111111003"),
        "parent_id": uuid.UUID("11111111-1111-4111-8111-111111111001"),
        "name": "Packaging & Filling Lines",
        "slug": "packaging-filling-lines",
        "description": "Automated sealing, labeling, and volumetric filling systems.",
        "display_order": 2,
        "status": ProductCategoryStatus.ACTIVE,
    },
    {
        "id": uuid.UUID("11111111-1111-4111-8111-111111111004"),
        "parent_id": None,
        "name": "Electrical & Power Systems",
        "slug": "electrical-power-systems",
        "description": "Transformers, switchgear, power supplies, and circuit protection hardware.",
        "display_order": 2,
        "status": ProductCategoryStatus.ACTIVE,
    },
    {
        "id": uuid.UUID("11111111-1111-4111-8111-111111111005"),
        "parent_id": uuid.UUID("11111111-1111-4111-8111-111111111004"),
        "name": "Power Supplies & Inverters",
        "slug": "power-supplies-inverters",
        "description": "DIN-rail power supplies, DC-DC converters, and industrial inverters.",
        "display_order": 1,
        "status": ProductCategoryStatus.ACTIVE,
    },
    {
        "id": uuid.UUID("11111111-1111-4111-8111-111111111006"),
        "parent_id": uuid.UUID("11111111-1111-4111-8111-111111111004"),
        "name": "Switchgear & Circuit Breakers",
        "slug": "switchgear-circuit-breakers",
        "description": "Low- and medium-voltage breakers, contactors, and control enclosures.",
        "display_order": 2,
        "status": ProductCategoryStatus.ACTIVE,
    },
    {
        "id": uuid.UUID("11111111-1111-4111-8111-111111111007"),
        "parent_id": None,
        "name": "Sensors & Instrumentation",
        "slug": "sensors-instrumentation",
        "description": "Industrial pressure, temperature, flow, and proximity sensing devices.",
        "display_order": 3,
        "status": ProductCategoryStatus.ACTIVE,
    },
    {
        "id": uuid.UUID("11111111-1111-4111-8111-111111111008"),
        "parent_id": uuid.UUID("11111111-1111-4111-8111-111111111007"),
        "name": "Flow & Pressure Transmitters",
        "slug": "flow-pressure-transmitters",
        "description": "Differential pressure sensors, mass flow meters, and process gauges.",
        "display_order": 1,
        "status": ProductCategoryStatus.ACTIVE,
    },
    {
        "id": uuid.UUID("11111111-1111-4111-8111-111111111009"),
        "parent_id": uuid.UUID("11111111-1111-4111-8111-111111111007"),
        "name": "Temperature & Level Sensors",
        "slug": "temperature-level-sensors",
        "description": "RTD probes, thermocouples, radar level transmitters, and controllers.",
        "display_order": 2,
        "status": ProductCategoryStatus.ACTIVE,
    },
    {
        "id": uuid.UUID("11111111-1111-4111-8111-111111111010"),
        "parent_id": None,
        "name": "Fluid & Pneumatic Control",
        "slug": "fluid-pneumatic-control",
        "description": "Solenoid valves, pneumatic actuators, regulators, and hydraulic manifolds.",
        "display_order": 4,
        "status": ProductCategoryStatus.ACTIVE,
    },
    {
        "id": uuid.UUID("11111111-1111-4111-8111-111111111011"),
        "parent_id": uuid.UUID("11111111-1111-4111-8111-111111111010"),
        "name": "Valves & Actuators",
        "slug": "valves-actuators",
        "description": "Rotary and linear actuators, proportional valves, and ball valve assemblies.",
        "display_order": 1,
        "status": ProductCategoryStatus.ACTIVE,
    },
    {
        "id": uuid.UUID("11111111-1111-4111-8111-111111111012"),
        "parent_id": None,
        "name": "Legacy & Clearance",
        "slug": "legacy-clearance",
        "description": "Discontinued or draft catalog items awaiting review.",
        "display_order": 5,
        "status": ProductCategoryStatus.DRAFT,
    },
]


async def seed_categories(session: AsyncSession) -> dict[str, ProductCategory]:
    seeded: dict[str, ProductCategory] = {}

    for item in CATEGORIES_SEED:
        stmt = select(ProductCategory).where(ProductCategory.id == item["id"])
        existing = (await session.execute(stmt)).scalar_one_or_none()

        if existing is None:
            category = ProductCategory(**item)
            session.add(category)
            seeded[item["slug"]] = category
        else:
            existing.parent_id = item["parent_id"]
            existing.name = item["name"]
            existing.slug = item["slug"]
            existing.description = item["description"]
            existing.display_order = item["display_order"]
            existing.status = item["status"]
            existing.deleted_at = None
            seeded[item["slug"]] = existing

    await session.flush()
    return seeded
