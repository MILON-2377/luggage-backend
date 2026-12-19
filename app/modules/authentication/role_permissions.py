from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.authentication.enums import (
    PermissionAction,
    PermissionResource,
    RoleType,
)
from app.modules.authentication.models.permission import Permission
from app.modules.authentication.models.role import Role
from app.modules.authentication.models.role_permission import RolePermission

ROLE_PERMISSION_POLICY = {
    RoleType.ADMIN: {
        PermissionResource.ADMIN_USERS: {
            PermissionAction.READ,
        },
        PermissionResource.CATEGORIES: {
            PermissionAction.CREATE,
            PermissionAction.READ,
            PermissionAction.UPDATE,
            PermissionAction.DELETE,
        },
        PermissionResource.ATTRIBUTES: {
            PermissionAction.CREATE,
            PermissionAction.READ,
            PermissionAction.UPDATE,
            PermissionAction.DELETE,
        },
        PermissionResource.PRODUCTS: {
            PermissionAction.CREATE,
            PermissionAction.READ,
            PermissionAction.UPDATE,
            PermissionAction.DELETE,
        },
        PermissionResource.MEDIA: {
            PermissionAction.CREATE,
            PermissionAction.READ,
            PermissionAction.UPDATE,
            PermissionAction.DELETE,
        },
        PermissionResource.COMPANY: {
            PermissionAction.READ,
            PermissionAction.UPDATE,
        },
        PermissionResource.INQUIRIES: {
            PermissionAction.CREATE,
            PermissionAction.READ,
            PermissionAction.UPDATE,
            PermissionAction.DELETE,
        },
        PermissionResource.REVIEWS: {
            PermissionAction.CREATE,
            PermissionAction.READ,
            PermissionAction.UPDATE,
            PermissionAction.DELETE,
        },
        PermissionResource.SETTINGS: {
            PermissionAction.READ,
            PermissionAction.UPDATE,
        },
    },
    RoleType.STAFF: {
        PermissionResource.CATEGORIES: {
            PermissionAction.READ,
        },
        PermissionResource.ATTRIBUTES: {
            PermissionAction.READ,
        },
        PermissionResource.PRODUCTS: {
            PermissionAction.READ,
        },
        PermissionResource.MEDIA: {
            PermissionAction.CREATE,
            PermissionAction.READ,
        },
        PermissionResource.COMPANY: {
            PermissionAction.READ,
        },
        PermissionResource.INQUIRIES: {
            PermissionAction.READ,
            PermissionAction.UPDATE,
        },
        PermissionResource.REVIEWS: {
            PermissionAction.READ,
            PermissionAction.UPDATE,
        },
        PermissionResource.SETTINGS: {
            PermissionAction.READ,
        },
    },
}


async def seed_role_permissions(session: AsyncSession) -> None:
    roles_result = await session.execute(
        select(Role).where(
            Role.slug.in_([role_type.value for role_type in ROLE_PERMISSION_POLICY])
        )
    )
    roles = {role.slug: role for role in roles_result.scalars().all()}

    permissions_result = await session.execute(select(Permission))
    permissions = {
        (permission.resource, permission.action): permission
        for permission in permissions_result.scalars().all()
    }

    existing_result = await session.execute(select(RolePermission))
    existing_assignments = {
        (assignment.role_id, assignment.permission_id)
        for assignment in existing_result.scalars().all()
    }

    for role_type, resource_permissions in ROLE_PERMISSION_POLICY.items():
        role = roles.get(role_type.value)

        if role is None:
            raise RuntimeError(
                f"The {role_type.value} role does not exist. Seed system roles first."
            )

        for resource, actions in resource_permissions.items():
            for action in actions:
                permission = permissions.get((resource.value, action.value))

                if permission is None:
                    raise RuntimeError(
                        f"Permission '{resource.value}:{action.value}' "
                        "does not exist. Seed permissions first."
                    )

                assignment_key = (role.id, permission.id)

                if assignment_key in existing_assignments:
                    continue

                session.add(
                    RolePermission(
                        role_id=role.id,
                        permission_id=permission.id,
                    )
                )
                existing_assignments.add(assignment_key)

    await session.flush()
