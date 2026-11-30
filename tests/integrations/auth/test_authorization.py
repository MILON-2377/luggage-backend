
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database.session import AsyncSessionLocal
from app.core.database.unit_of_work import UnitOfWork
from app.modules.authentication.enums import (
    AdminUserStatus,
    PermissionAction,
    PermissionResource,
    RoleType,
)
from app.modules.authentication.models import (
    AdminUser,
    Permission,
    Role,
    RolePermission,
    UserRole,
)
from app.modules.authentication.permission_registry import PERMISSION_REGISTRY
from app.modules.authentication.repositories.registry import (
    register_authentication_repositories,
)
from app.modules.authentication.services.authorization import AuthorizationService


@pytest_asyncio.fixture
async def authorization_uow():
    async with AsyncSessionLocal() as session:
        async with UnitOfWork(session) as uow:
            register_authentication_repositories(uow)
            yield uow


async def _create_user(session: AsyncSession) -> AdminUser:
    user = AdminUser(
        id=uuid.uuid4(),
        email=f"rbac-test-{uuid.uuid4().hex}@example.com",
        password_hash="test-password-hash",
        status=AdminUserStatus.ACTIVE,
    )
    session.add(user)
    await session.flush()
    return user


async def _create_role(session: AsyncSession, slug: str) -> Role:
    role = Role(
        id=uuid.uuid4(),
        name=f"Test {slug}",
        slug=slug,
        is_system_role=False,
    )
    session.add(role)
    await session.flush()
    return role


async def _get_or_create_permission(
    session: AsyncSession,
    resource: PermissionResource,
    action: PermissionAction,
) -> Permission:
    code = f"{resource.value}:{action.value}"

    result = await session.execute(
        select(Permission).where(Permission.code == code)
    )
    permission = result.scalar_one_or_none()

    if permission is not None:
        return permission

    definition = next(
        item for item in PERMISSION_REGISTRY if item.code == code
    )

    permission = Permission(
        id=uuid.uuid4(),
        code=definition.code,
        name=definition.name,
        description=definition.description,
        resource=definition.resource.value,
        action=definition.action.value,
    )
    session.add(permission)
    await session.flush()

    return permission


async def _assign_role(
    session: AsyncSession,
    user: AdminUser,
    role: Role,
) -> None:
    session.add(
        UserRole(
            admin_user_id=user.id,
            role_id=role.id,
            assigned_by=None,
        )
    )
    await session.flush()


async def _assign_permissions(
    session: AsyncSession,
    role: Role,
    permissions: set[tuple[PermissionResource, PermissionAction]],
) -> None:
    for resource, action in permissions:
        permission = await _get_or_create_permission(
            session=session,
            resource=resource,
            action=action,
        )

        session.add(
            RolePermission(
                role_id=role.id,
                permission_id=permission.id,
            )
        )

    await session.flush()


@pytest.mark.asyncio
async def test_admin_permissions(authorization_uow):
    session = authorization_uow.session

    user = await _create_user(session)
    role = await _create_role(
        session,
        f"test-admin-{uuid.uuid4().hex}",
    )

    await _assign_role(session, user, role)
    await _assign_permissions(
        session,
        role,
        {
            (PermissionResource.PRODUCTS, PermissionAction.CREATE),
            (PermissionResource.PRODUCTS, PermissionAction.READ),
            (PermissionResource.PRODUCTS, PermissionAction.UPDATE),
            (PermissionResource.PRODUCTS, PermissionAction.DELETE),
            (PermissionResource.MEDIA, PermissionAction.DELETE),
            (PermissionResource.COMPANY, PermissionAction.UPDATE),
        },
    )

    service = AuthorizationService(authorization_uow)

    assert await service.has_permission(
        user.id,
        PermissionResource.PRODUCTS,
        PermissionAction.CREATE,
    )

    assert await service.has_permission(
        user.id,
        PermissionResource.MEDIA,
        PermissionAction.DELETE,
    )

    assert await service.has_permission(
        user.id,
        PermissionResource.COMPANY,
        PermissionAction.UPDATE,
    )

    assert not await service.has_permission(
        user.id,
        PermissionResource.ADMINISTRATORS,
        PermissionAction.UPDATE,
    )

    assert not await service.has_permission(
        user.id,
        PermissionResource.ADMIN_USERS,
        PermissionAction.CREATE,
    )


@pytest.mark.asyncio
async def test_staff_permissions(authorization_uow):
    session = authorization_uow.session

    user = await _create_user(session)
    role = await _create_role(
        session,
        f"test-staff-{uuid.uuid4().hex}",
    )

    await _assign_role(session, user, role)
    await _assign_permissions(
        session,
        role,
        {
            (PermissionResource.PRODUCTS, PermissionAction.READ),
            (PermissionResource.MEDIA, PermissionAction.CREATE),
            (PermissionResource.MEDIA, PermissionAction.READ),
            (PermissionResource.INQUIRIES, PermissionAction.READ),
            (PermissionResource.INQUIRIES, PermissionAction.UPDATE),
            (PermissionResource.COMPANY, PermissionAction.READ),
        },
    )

    service = AuthorizationService(authorization_uow)

    assert await service.has_permission(
        user.id,
        PermissionResource.PRODUCTS,
        PermissionAction.READ,
    )

    assert await service.has_permission(
        user.id,
        PermissionResource.MEDIA,
        PermissionAction.CREATE,
    )

    assert await service.has_permission(
        user.id,
        PermissionResource.INQUIRIES,
        PermissionAction.UPDATE,
    )

    assert not await service.has_permission(
        user.id,
        PermissionResource.PRODUCTS,
        PermissionAction.CREATE,
    )

    assert not await service.has_permission(
        user.id,
        PermissionResource.MEDIA,
        PermissionAction.UPDATE,
    )

    assert not await service.has_permission(
        user.id,
        PermissionResource.COMPANY,
        PermissionAction.UPDATE,
    )


@pytest.mark.asyncio
async def test_user_without_roles_is_denied(authorization_uow):
    session = authorization_uow.session

    user = await _create_user(session)

    service = AuthorizationService(authorization_uow)

    assert not await service.has_permission(
        user.id,
        PermissionResource.PRODUCTS,
        PermissionAction.READ,
    )


@pytest.mark.asyncio
async def test_super_admin_bypasses_permission_checks(authorization_uow):
    session = authorization_uow.session

    user = await _create_user(session)

    result = await session.execute(
        select(Role).where(Role.slug == RoleType.SUPER_ADMIN.value)
    )
    role = result.scalar_one_or_none()

    if role is None:
        role = Role(
            id=uuid.uuid4(),
            name="Super Admin",
            slug=RoleType.SUPER_ADMIN.value,
            is_system_role=True,
        )
        session.add(role)
        await session.flush()

    await _assign_role(session, user, role)

    service = AuthorizationService(authorization_uow)

    assert await service.has_permission(
        user.id,
        PermissionResource.ADMINISTRATORS,
        PermissionAction.UPDATE,
    )

    assert await service.has_permission(
        user.id,
        PermissionResource.ROLES,
        PermissionAction.DELETE,
    )

    assert await service.has_permission(
        user.id,
        PermissionResource.PERMISSIONS,
        PermissionAction.READ,
    )


@pytest.mark.asyncio
async def test_permissions_are_aggregated_across_multiple_roles(
    authorization_uow,
):
    session = authorization_uow.session

    user = await _create_user(session)

    first_role = await _create_role(
        session,
        f"test-role-one-{uuid.uuid4().hex}",
    )
    second_role = await _create_role(
        session,
        f"test-role-two-{uuid.uuid4().hex}",
    )

    await _assign_role(session, user, first_role)
    await _assign_role(session, user, second_role)

    await _assign_permissions(
        session,
        first_role,
        {
            (PermissionResource.PRODUCTS, PermissionAction.READ),
        },
    )

    await _assign_permissions(
        session,
        second_role,
        {
            (PermissionResource.SETTINGS, PermissionAction.UPDATE),
        },
    )

    service = AuthorizationService(authorization_uow)

    assert await service.has_permission(
        user.id,
        PermissionResource.PRODUCTS,
        PermissionAction.READ,
    )

    assert await service.has_permission(
        user.id,
        PermissionResource.SETTINGS,
        PermissionAction.UPDATE,
    )

    assert await service.has_any_permission(
        user.id,
        {
            (PermissionResource.PRODUCTS, PermissionAction.READ),
            (PermissionResource.MEDIA, PermissionAction.DELETE),
        },
    )

    assert await service.has_all_permissions(
        user.id,
        {
            (PermissionResource.PRODUCTS, PermissionAction.READ),
            (PermissionResource.SETTINGS, PermissionAction.UPDATE),
        },
    )

    assert not await service.has_all_permissions(
        user.id,
        {
            (PermissionResource.PRODUCTS, PermissionAction.READ),
            (PermissionResource.MEDIA, PermissionAction.DELETE),
        },
    )
