from enum import StrEnum


class PublicProductSort(StrEnum):
    FEATURED = "featured"
    NEWEST = "newest"
    NAME = "name"
    PRICE_ASC = "price_asc"
    PRICE_DESC = "price_desc"