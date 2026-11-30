from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import ColumnElement, String, func, literal

from app.core.pagination.cursor import CursorKey, InvalidCursorError
from app.modules.catalog.enums import PublicProductSort
from app.modules.catalog.models.product import Product

MAX_NAME_KEY_LENGTH = 300
MAX_INT_KEY = 2_147_483_647
MAX_ABS_PRICE = Decimal("10000000000")
MAX_PRICE_EXPONENT = -2
MIN_TIMESTAMP_YEAR = 1970
MAX_TIMESTAMP_YEAR = 2200


@dataclass(frozen=True, slots=True)
class PublicProductSortSpec:
    column: ColumnElement[Any]
    descending: bool
    requires_price: bool
    key_of: Callable[[Product], CursorKey]
    parse_key: Callable[[CursorKey], Any]
    bind_key: Callable[[Any], ColumnElement[Any]]


def _parse_int(value: CursorKey) -> int:
    if isinstance(value, int) and 0 <= value <= MAX_INT_KEY:
        return value
    raise InvalidCursorError()


def _parse_name(value: CursorKey) -> str:
    if (
        isinstance(value, str)
        and 0 < len(value) <= MAX_NAME_KEY_LENGTH
        and "\x00" not in value
    ):
        return value
    raise InvalidCursorError()


def _parse_datetime(value: CursorKey) -> datetime:
    if not isinstance(value, str):
        raise InvalidCursorError()

    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise InvalidCursorError() from None

    if (
        parsed.tzinfo is None
        or not MIN_TIMESTAMP_YEAR <= parsed.year <= MAX_TIMESTAMP_YEAR
    ):
        raise InvalidCursorError()

    return parsed


def _parse_price(value: CursorKey) -> Decimal:
    if not isinstance(value, str):
        raise InvalidCursorError()

    try:
        parsed = Decimal(value)
    except InvalidOperation:
        raise InvalidCursorError() from None

    if not parsed.is_finite():
        raise InvalidCursorError()

    exponent = parsed.as_tuple().exponent

    if (
        exponent < MAX_PRICE_EXPONENT
        or exponent > 0
        or parsed < 0
        or parsed >= MAX_ABS_PRICE
    ):
        raise InvalidCursorError()

    return parsed


def _published_at_key(product: Product) -> str:
    if product.published_at is None:
        raise ValueError("Published product is missing published_at.")
    return product.published_at.isoformat()


def _price_key(product: Product) -> str:
    if product.starting_price is None:
        raise ValueError("Price-sorted product is missing starting_price.")
    return str(product.starting_price)


PUBLIC_PRODUCT_SORTS: dict[PublicProductSort, PublicProductSortSpec] = {
    PublicProductSort.FEATURED: PublicProductSortSpec(
        column=Product.display_order,
        descending=False,
        requires_price=False,
        key_of=lambda product: product.display_order,
        parse_key=_parse_int,
        bind_key=lambda value: literal(value, Product.display_order.type),
    ),
    PublicProductSort.NEWEST: PublicProductSortSpec(
        column=Product.published_at,
        descending=True,
        requires_price=False,
        key_of=_published_at_key,
        parse_key=_parse_datetime,
        bind_key=lambda value: literal(value, Product.published_at.type),
    ),
    PublicProductSort.NAME: PublicProductSortSpec(
        column=func.lower(Product.name),
        descending=False,
        requires_price=False,
        key_of=lambda product: product.name,
        parse_key=_parse_name,
        bind_key=lambda value: func.lower(literal(value, String)),
    ),
    PublicProductSort.PRICE_ASC: PublicProductSortSpec(
        column=Product.starting_price,
        descending=False,
        requires_price=True,
        key_of=_price_key,
        parse_key=_parse_price,
        bind_key=lambda value: literal(value, Product.starting_price.type),
    ),
    PublicProductSort.PRICE_DESC: PublicProductSortSpec(
        column=Product.starting_price,
        descending=True,
        requires_price=True,
        key_of=_price_key,
        parse_key=_parse_price,
        bind_key=lambda value: literal(value, Product.starting_price.type),
    ),
}