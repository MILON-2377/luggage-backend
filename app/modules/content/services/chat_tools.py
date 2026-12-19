import json
from typing import Any

from app.core.contracts.llm.client import LLMToolDefinition
from app.modules.catalog.enums import AttributeDataType
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue
from app.modules.content.contracts.repositories.product_knowledge import (
    AbstractProductKnowledgeRepository,
)

SEARCH_PRODUCTS_TOOL = "search_products"
GET_PRODUCT_TOOL = "get_product"

SEARCH_RESULT_LIMIT = 5
MAX_QUERY_LENGTH = 100
MAX_DESCRIPTION_CHARS = 1500

TOOL_DEFINITIONS: tuple[LLMToolDefinition, ...] = (
    LLMToolDefinition(
        name=SEARCH_PRODUCTS_TOOL,
        description=(
            "Search the published product catalog by product name, product code, "
            "SKU or category. The catalog is written in English, so translate the "
            "search term into English first. Returns up to 5 matching products."
        ),
        parameters={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "English product name, code, SKU or category.",
                },
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    ),
    LLMToolDefinition(
        name=GET_PRODUCT_TOOL,
        description=(
            "Get the details of one published product by its exact product code: "
            "description, category, minimum order quantity, variants and "
            "specifications."
        ),
        parameters={
            "type": "object",
            "properties": {
                "product_code": {
                    "type": "string",
                    "description": "Exact product code from a search result.",
                },
            },
            "required": ["product_code"],
            "additionalProperties": False,
        },
    ),
)


def _truncate(value: str | None, limit: int) -> str | None:
    if value is None or len(value) <= limit:
        return value
    return value[: limit - 1].rstrip() + "…"


class ChatToolExecutor:
    def __init__(
        self,
        repository: AbstractProductKnowledgeRepository,
        *,
        expose_prices: bool,
    ) -> None:
        self.repository = repository
        self.expose_prices = expose_prices

    async def execute(self, name: str, arguments: dict[str, Any]) -> str:
        if name == SEARCH_PRODUCTS_TOOL:
            payload = await self._search_products(arguments)
        elif name == GET_PRODUCT_TOOL:
            payload = await self._get_product(arguments)
        else:
            payload = {"error": f"Unknown tool '{name}'."}

        return json.dumps(payload, ensure_ascii=False, default=str)

    @staticmethod
    def _read_text(arguments: dict[str, Any], key: str) -> str | None:
        value = arguments.get(key)
        if not isinstance(value, str):
            return None

        cleaned = value.strip()
        if not cleaned or len(cleaned) > MAX_QUERY_LENGTH:
            return None

        return cleaned

    async def _search_products(self, arguments: dict[str, Any]) -> dict[str, Any]:
        query = self._read_text(arguments, "query")
        if query is None:
            return {
                "error": (
                    "query must be a non-empty string of at most "
                    f"{MAX_QUERY_LENGTH} characters."
                )
            }

        products = await self.repository.search_published_products(
            query,
            SEARCH_RESULT_LIMIT,
        )

        return {
            "count": len(products),
            "products": [self._summarize(product) for product in products],
        }

    async def _get_product(self, arguments: dict[str, Any]) -> dict[str, Any]:
        product_code = self._read_text(arguments, "product_code")
        if product_code is None:
            return {"error": "product_code must be a non-empty string."}

        product = await self.repository.get_published_product_by_code(product_code)
        if product is None:
            return {"error": "No published product with that code was found."}

        return self._detail(product)

    def _price(self, product: Product) -> dict[str, Any]:
        if not self.expose_prices or product.starting_price is None:
            return {}

        return {
            "starting_price": str(product.starting_price),
            "currency": product.currency,
        }

    def _summarize(self, product: Product) -> dict[str, Any]:
        return {
            "product_code": product.product_code,
            "name": product.name,
            "category": product.category.name,
            "short_description": product.short_description,
            "minimum_order_quantity": product.minimum_order_quantity,
            **self._price(product),
        }

    def _detail(self, product: Product) -> dict[str, Any]:
        variants = []
        for variant in sorted(
            product.variants,
            key=lambda item: (item.display_order, item.sku),
        ):
            entry: dict[str, Any] = {
                "sku": variant.sku,
                "name": variant.name,
                "type": variant.variant_type,
                "value": variant.variant_value,
            }
            if self.expose_prices and variant.additional_price > 0:
                entry["additional_price"] = str(variant.additional_price)
                entry["currency"] = variant.currency
            variants.append(entry)

        attributes = []
        for attribute_value in sorted(
            product.attribute_values,
            key=lambda item: (item.display_order, str(item.id)),
        ):
            formatted = self._format_attribute(attribute_value)
            if formatted is not None:
                attributes.append(formatted)

        return {
            **self._summarize(product),
            "description": _truncate(product.description, MAX_DESCRIPTION_CHARS),
            "variants": variants,
            "specifications": attributes,
        }

    @staticmethod
    def _format_attribute(
        attribute_value: ProductAttributeValue,
    ) -> dict[str, Any] | None:
        if attribute_value.is_custom:
            name = attribute_value.custom_attribute_name
            unit = attribute_value.custom_attribute_unit
            text = attribute_value.value
        else:
            attribute = attribute_value.attribute
            if attribute is None:
                return None

            name = attribute.name
            unit = attribute.unit
            text = attribute_value.value

            if (
                attribute.data_type == AttributeDataType.SELECT
                and attribute_value.option is not None
            ):
                text = attribute_value.option.label
            elif (
                attribute.data_type == AttributeDataType.MULTI_SELECT
                and attribute_value.selected_options
            ):
                options = sorted(
                    (selected.option for selected in attribute_value.selected_options),
                    key=lambda option: (option.display_order, option.label),
                )
                text = ", ".join(option.label for option in options)

        entry: dict[str, Any] = {"name": name, "value": text}
        if unit:
            entry["unit"] = unit

        return entry