import uuid
from abc import ABC, abstractmethod

from app.modules.authentication.enums import PermissionAction, PermissionResource


class AbstractAuthorizationService(ABC):
    @abstractmethod
    async def has_permission(
        self,
        admin_user_id: uuid.UUID,
        resource: PermissionResource,
        action: PermissionAction,
    ) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def has_any_permission(
        self,
        admin_user_id: uuid.UUID,
        permissions: set[tuple[PermissionResource, PermissionAction]],
    ) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def has_all_permissions(
        self,
        admin_user_id: uuid.UUID,
        permissions: set[tuple[PermissionResource, PermissionAction]],
    ) -> bool:
        raise NotImplementedError
