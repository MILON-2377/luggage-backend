from enum import StrEnum


class ReviewStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ReviewSource(StrEnum):
    PUBLIC = "public"  
    ADMIN = "admin"    