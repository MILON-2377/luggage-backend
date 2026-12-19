from enum import StrEnum


class PermissionResource(StrEnum):
    ADMIN_USERS = "admin_users"
    ADMINISTRATORS = "administrators"
    ROLES = "roles"
    PERMISSIONS = "permissions"
    CATEGORIES = "categories"
    ATTRIBUTES = "attributes"
    PRODUCTS = "products"
    MEDIA = "media"
    COMPANY = "company"
    INQUIRIES = "inquiries"
    SETTINGS = "settings"
    QUOTATION = "quotation"
    REVIEWS = "reviews"
