import uuid
from abc import abstractmethod

from app.core.contracts.database.repository import AbstractRepository
from app.modules.authentication.models.role import Role


class AbstractRoleRepository(AbstractRepository):
    @abstractmethod
    async def get_by_slug(
        self,
        slug: str,
    ) -> Role | None:
        raise NotImplementedError

    @abstractmethod
    async def has_role(
        self,
        admin_user_id: uuid.UUID,
        role_slug: str,
    ) -> bool:
        raise NotImplementedError
