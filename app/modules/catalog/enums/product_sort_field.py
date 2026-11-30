from enum import StrEnum


class ProductSortField(StrEnum):
    DISPLAY_ORDER = "display_order"
    CREATED_AT = "created_at"
    UPDATED_AT = "updated_at"
    NAME = "name"