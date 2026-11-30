
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.modules.authentication.contracts.services.authorization import (
    AbstractAuthorizationService,
)
from app.modules.authentication.dependencies.current_admin import CurrentAdmin
from app.modules.authentication.dependencies.uow import get_auth_uow
from app.modules.authentication.enums import PermissionAction, PermissionResource
from app.modules.authentication.models import AdminUser
from app.modules.authentication.services.authorization import AuthorizationService


def get_authorization_service(
    uow: Annotated[AbstractUnitOfWork, Depends(get_auth_uow)],
) -> AbstractAuthorizationService:
    return AuthorizationService(uow=uow)


def require_permission(
    resource: PermissionResource,
    action: PermissionAction,
) -> Callable:
    async def permission_dependency(
        admin: CurrentAdmin,
        service: Annotated[
            AbstractAuthorizationService,
            Depends(get_authorization_service),
        ],
    ) -> AdminUser:
        allowed = await service.has_permission(
            admin_user_id=admin.id,
            resource=resource,
            action=action,
        )

        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )

        return admin

    return permission_dependency
