# app/seeders/catalog/runner.py
from sqlalchemy.ext.asyncio import AsyncSession

from app.seeders.catalog.attribute_values import seed_attribute_values
from app.seeders.catalog.attributes import seed_attributes
from app.seeders.catalog.categories import seed_categories
from app.seeders.catalog.category_attributes import seed_category_attributes
from app.seeders.catalog.media import seed_catalog_media
from app.seeders.catalog.products import seed_products
from app.seeders.catalog.variants import seed_variants


async def seed_catalog(session: AsyncSession) -> None:
    categories = await seed_categories(session)
    attributes, options = await seed_attributes(session)
    await seed_category_attributes(session, categories, attributes)
    products = await seed_products(session, categories)
    await seed_variants(session, products)
    await seed_attribute_values(session, products, attributes, options)
    await seed_catalog_media(session, categories, products)
    await session.flush()
