import uuid

from sqlalchemy import select

from app.core.database.repositories.base import BaseRepository
from app.modules.authentication.contracts.repositories.role import (
    AbstractRoleRepository,
)
from app.modules.authentication.models.role import Role
from app.modules.authentication.models.user_role import UserRole


class RoleRepository(
    BaseRepository[Role],
    AbstractRoleRepository,
):
    async def get_by_slug(self, slug: str) -> Role | None:
        statement = select(Role).where(
            Role.slug == slug.strip().lower(),
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def has_role(
        self,
        admin_user_id: uuid.UUID,
        role_slug: str,
    ) -> bool:
        statement = (
            select(UserRole.admin_user_id)
            .join(Role, Role.id == UserRole.role_id)
            .where(
                UserRole.admin_user_id == admin_user_id,
                Role.slug == role_slug.strip().lower(),
            )
            .limit(1)
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none() is not None
