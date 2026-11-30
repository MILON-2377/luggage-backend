import uuid

from app.modules.catalog.dtos.product_category import (
    ActiveProductCategoryTreeItem,
)
from app.modules.catalog.models.product_category import ProductCategory


def build_active_category_tree(
    categories: list[ProductCategory],
) -> tuple[ActiveProductCategoryTreeItem, ...]:
    children_by_parent: dict[uuid.UUID, list[ProductCategory]] = {}

    for category in categories:
        if category.parent_id is not None:
            children_by_parent.setdefault(category.parent_id, []).append(category)

    def build_tree(
        category: ProductCategory,
        visited: frozenset[uuid.UUID],
    ) -> ActiveProductCategoryTreeItem:
        path = visited | {category.id}

        children = tuple(
            build_tree(child, path)
            for child in children_by_parent.get(category.id, [])
            if child.id not in path
        )

        return ActiveProductCategoryTreeItem(
            category_id=category.id,
            parent_id=category.parent_id,
            name=category.name,
            slug=category.slug,
            children=children,
        )

    return tuple(
        build_tree(category, frozenset())
        for category in categories
        if category.parent_id is None
    )
