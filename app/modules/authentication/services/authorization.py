import uuid

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.modules.authentication.contracts.repositories.permission import (
    AbstractPermissionRepository,
)
from app.modules.authentication.contracts.repositories.role import (
    AbstractRoleRepository,
)
from app.modules.authentication.contracts.services.authorization import (
    AbstractAuthorizationService,
)
from app.modules.authentication.enums import (
    PermissionAction,
    PermissionResource,
    RoleType,
)


class AuthorizationService(AbstractAuthorizationService):
    def __init__(self, uow: AbstractUnitOfWork) -> None:
        self.uow = uow

    async def _get_permission_codes(
        self,
        admin_user_id: uuid.UUID,
    ) -> set[str] | None:
        role_repository = self.uow.get_repository(AbstractRoleRepository)

        is_super_admin = await role_repository.has_role(
            admin_user_id=admin_user_id,
            role_slug=RoleType.SUPER_ADMIN.value,
        )

        if is_super_admin:
            return None

        permission_repository = self.uow.get_repository(AbstractPermissionRepository)

        return await permission_repository.get_codes_by_admin_user_id(admin_user_id)

    async def has_permission(
        self,
        admin_user_id: uuid.UUID,
        resource: PermissionResource,
        action: PermissionAction,
    ) -> bool:
        permission_codes = await self._get_permission_codes(admin_user_id)

        if permission_codes is None:
            return True

        return f"{resource.value}:{action.value}" in permission_codes

    async def has_any_permission(
        self,
        admin_user_id: uuid.UUID,
        permissions: set[tuple[PermissionResource, PermissionAction]],
    ) -> bool:
        if not permissions:
            return False

        permission_codes = await self._get_permission_codes(admin_user_id)

        if permission_codes is None:
            return True

        return any(
            f"{resource.value}:{action.value}" in permission_codes
            for resource, action in permissions
        )

    async def has_all_permissions(
        self,
        admin_user_id: uuid.UUID,
        permissions: set[tuple[PermissionResource, PermissionAction]],
    ) -> bool:
        if not permissions:
            return True

        permission_codes = await self._get_permission_codes(admin_user_id)

        if permission_codes is None:
            return True

        return all(
            f"{resource.value}:{action.value}" in permission_codes
            for resource, action in permissions
        )
