import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.authentication.models.permission import Permission
from app.modules.authentication.permission_registry import PERMISSION_REGISTRY


async def seed_permissions(session: AsyncSession) -> None:
    result = await session.execute(select(Permission))
    existing_permissions = {
        permission.code: permission for permission in result.scalars().all()
    }

    for definition in PERMISSION_REGISTRY:
        permission = existing_permissions.get(definition.code)

        if permission is not None:
            permission.name = definition.name
            permission.description = definition.description
            continue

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

    await session.flush()
