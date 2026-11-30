from sqlalchemy.ext.asyncio import AsyncSession

from app.seeders.authentication.permissions import seed_permissions
from app.seeders.authentication.role_permissions import seed_role_permissions
from app.seeders.authentication.roles import seed_roles


async def seed_authentication(session: AsyncSession) -> None:
    await seed_roles(session)
    await seed_permissions(session)
    await seed_role_permissions(session)
