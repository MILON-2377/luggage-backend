from dataclasses import dataclass

from app.modules.authentication.enums import (
    PermissionAction,
    PermissionResource,
)


@dataclass(frozen=True, slots=True)
class PermissionDefinition:
    resource: PermissionResource
    action: PermissionAction
    name: str
    description: str

    @property
    def code(self) -> str:
        return f"{self.resource.value}:{self.action.value}"


PERMISSION_REGISTRY = (
    PermissionDefinition(
        resource=PermissionResource.ADMINISTRATORS,
        action=PermissionAction.READ,
        name="View Administrators",
        description="View administrator accounts.",
    ),
    PermissionDefinition(
        resource=PermissionResource.ADMINISTRATORS,
        action=PermissionAction.CREATE,
        name="Create Administrators",
        description="Create administrator accounts.",
    ),
    PermissionDefinition(
        resource=PermissionResource.ADMINISTRATORS,
        action=PermissionAction.UPDATE,
        name="Update Administrators",
        description="Update administrator accounts.",
    ),
    PermissionDefinition(
        resource=PermissionResource.ADMINISTRATORS,
        action=PermissionAction.DELETE,
        name="Delete Administrators",
        description="Delete administrator accounts.",
    ),
    # Admin users.
    PermissionDefinition(
        resource=PermissionResource.ADMIN_USERS,
        action=PermissionAction.CREATE,
        name="Create Admin Users",
        description="Create admin user accounts.",
    ),
    PermissionDefinition(
        resource=PermissionResource.ADMIN_USERS,
        action=PermissionAction.READ,
        name="View Admin Users",
        description="View admin user accounts.",
    ),
    PermissionDefinition(
        resource=PermissionResource.ADMIN_USERS,
        action=PermissionAction.UPDATE,
        name="Update Admin Users",
        description="Update admin user accounts.",
    ),
    PermissionDefinition(
        resource=PermissionResource.ADMIN_USERS,
        action=PermissionAction.DELETE,
        name="Delete Admin Users",
        description="Delete admin user accounts.",
    ),
    # Roles.
    PermissionDefinition(
        resource=PermissionResource.ROLES,
        action=PermissionAction.CREATE,
        name="Create Roles",
        description="Create roles.",
    ),
    PermissionDefinition(
        resource=PermissionResource.ROLES,
        action=PermissionAction.READ,
        name="View Roles",
        description="View roles.",
    ),
    PermissionDefinition(
        resource=PermissionResource.ROLES,
        action=PermissionAction.UPDATE,
        name="Update Roles",
        description="Update roles and their assignments.",
    ),
    PermissionDefinition(
        resource=PermissionResource.ROLES,
        action=PermissionAction.DELETE,
        name="Delete Roles",
        description="Delete non-system roles.",
    ),
    # Permissions.
    PermissionDefinition(
        resource=PermissionResource.PERMISSIONS,
        action=PermissionAction.READ,
        name="View Permissions",
        description="View available system permissions.",
    ),
    # Catalog.
    *(
        PermissionDefinition(
            resource=resource,
            action=action,
            name=f"{action.value.title()} {resource.value.replace('_', ' ').title()}",
            description=(f"{action.value.title()} {resource.value.replace('_', ' ')}."),
        )
        for resource in (
            PermissionResource.CATEGORIES,
            PermissionResource.ATTRIBUTES,
            PermissionResource.PRODUCTS,
        )
        for action in PermissionAction
        if action != PermissionAction.MANAGE
    ),
    # Media.
    *(
        PermissionDefinition(
            resource=PermissionResource.MEDIA,
            action=action,
            name=f"{action.value.title()} Media",
            description=f"{action.value.title()} media assets.",
        )
        for action in (
            PermissionAction.CREATE,
            PermissionAction.READ,
            PermissionAction.UPDATE,
            PermissionAction.DELETE,
        )
    ),
    # Company information.
    *(
        PermissionDefinition(
            resource=PermissionResource.COMPANY,
            action=action,
            name=f"{action.value.title()} Company Information",
            description=f"{action.value.title()} company information.",
        )
        for action in (
            PermissionAction.READ,
            PermissionAction.UPDATE,
        )
    ),
    # Buyer inquiries.
    *(
        PermissionDefinition(
            resource=PermissionResource.INQUIRIES,
            action=action,
            name=f"{action.value.title()} Inquiries",
            description=f"{action.value.title()} buyer inquiries.",
        )
        for action in (
            PermissionAction.CREATE,
            PermissionAction.READ,
            PermissionAction.UPDATE,
            PermissionAction.DELETE,
        )
    ),
    # System settings.
    *(
        PermissionDefinition(
            resource=PermissionResource.SETTINGS,
            action=action,
            name=f"{action.value.title()} Settings",
            description=f"{action.value.title()} system settings.",
        )
        for action in (
            PermissionAction.READ,
            PermissionAction.UPDATE,
        )
    ),
    
    # Reviews.
    *(
        PermissionDefinition(
            resource=PermissionResource.REVIEWS,
            action=action,
            name=f"{action.value.title()} Reviews",
            description=f"{action.value.title()} customer reviews.",
        )
        for action in (
            PermissionAction.CREATE,
            PermissionAction.READ,
            PermissionAction.UPDATE,
            PermissionAction.DELETE,
        )
    ),
)
