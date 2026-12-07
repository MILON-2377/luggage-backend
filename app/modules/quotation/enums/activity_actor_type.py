from enum import StrEnum


class ActivityActorType(StrEnum):
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"
    CUSTOMER = "customer"
    SYSTEM = "system"