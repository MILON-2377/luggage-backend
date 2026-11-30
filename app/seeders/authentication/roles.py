import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.authentication.enums import RoleType
from app.modules.authentication.models.role import Role

SYSTEM_ROLES = (
    {
        "name": "Super Admin",
        "slug": RoleType.SUPER_ADMIN.value,
        "description": "Full system access and administration.",
    },
    {
        "name": "Admin",
        "slug": RoleType.ADMIN.value,
        "description": "Administrative access to assigned system resources.",
    },
    {
        "name": "Staff",
        "slug": RoleType.STAFF.value,
        "description": "Staff access to assigned system resources.",
    },
)


async def seed_roles(session: AsyncSession) -> None:
    for role_data in SYSTEM_ROLES:
        result = await session.execute(
            select(Role).where(Role.slug == role_data["slug"])
        )
        role = result.scalar_one_or_none()

        if role is None:
            session.add(
                Role(
                    id=uuid.uuid4(),
                    **role_data,
                    is_system_role=True,
                )
            )
            continue

        role.name = role_data["name"]
        role.description = role_data["description"]
        role.is_system_role = True

    await session.flush()