import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.authentication.models.permission import Permission
from app.modules.authentication.permission_registry import PERMISSION_REGISTRY


async def seed_permissions(session: AsyncSession) -> None:
    for definition in PERMISSION_REGISTRY:
        result = await session.execute(
            select(Permission).where(
                Permission.code == definition.code,
            )
        )
        permission = result.scalar_one_or_none()

        if permission is None:
            session.add(
                Permission(
                    id=uuid.uuid4(),
                    code=definition.code,
                    name=definition.name,
                    description=definition.description,
                    resource=definition.resource.value,
                    action=definition.action.value,
                )
            )
            continue

        permission.name = definition.name
        permission.description = definition.description
        permission.resource = definition.resource.value
        permission.action = definition.action.value

    await session.flush()
