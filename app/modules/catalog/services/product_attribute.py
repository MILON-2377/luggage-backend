import uuid

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.contracts.generators.id_generator import AbstractIDGenerator
from app.core.contracts.generators.slug_generator import AbstractSlugGenerator
from app.modules.catalog.contracts.repositories.product_attribute import (
    AbstractProductAttributeRepository,
)
from app.modules.catalog.contracts.services.product_attribute import (
    AbstractProductAttributeService,
)
from app.modules.catalog.dtos.product_attribute import (
    CreateProductAttributeCommand,
    CreateProductAttributeResult,
    GetProductAttributeResult,
    ListProductAttributesResult,
    ProductAttributeListItem,
    ProductAttributeOptionItem,
    UpdateProductAttributeCommand,
    UpdateProductAttributeResult,
)
from app.modules.catalog.enums import AttributeDataType
from app.modules.catalog.errors.product_attribute import (
    ProductAttributeDataTypeInUseError,
    ProductAttributeDuplicateOptionValueError,
    ProductAttributeInUseError,
    ProductAttributeInvalidCustomAllowedError,
    ProductAttributeInvalidOptionsError,
    ProductAttributeInvalidUnitError,
    ProductAttributeNameConflictError,
    ProductAttributeNotFoundError,
    ProductAttributeOptionInUseError,
    ProductAttributeSlugConflictError,
)
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_attribute_option import (
    ProductAttributeOption,
)


class ProductAttributeService(AbstractProductAttributeService):
    def __init__(
        self,
        uow: AbstractUnitOfWork,
        id_generator: AbstractIDGenerator,
        slug_generator: AbstractSlugGenerator,
    ) -> None:
        self.uow = uow
        self.id_generator = id_generator
        self.slug_generator = slug_generator

    async def create(
        self,
        command: CreateProductAttributeCommand,
    ) -> CreateProductAttributeResult:
        repository = self.uow.get_repository(
            AbstractProductAttributeRepository,
        )

        if await repository.get_by_name(command.name) is not None:
            raise ProductAttributeNameConflictError()

        slug = self.slug_generator.generate(command.name)

        if await repository.get_by_slug(slug) is not None:
            raise ProductAttributeSlugConflictError()

        supports_options = command.data_type in {
            AttributeDataType.SELECT,
            AttributeDataType.MULTI_SELECT,
        }

        if command.unit is not None and command.data_type != AttributeDataType.NUMBER:
            raise ProductAttributeInvalidUnitError()

        if command.is_custom_allowed and not supports_options:
            raise ProductAttributeInvalidCustomAllowedError()

        if command.options and not supports_options:
            raise ProductAttributeInvalidOptionsError()

        option_values = [item.value.strip().lower() for item in command.options]

        if len(option_values) != len(set(option_values)):
            raise ProductAttributeDuplicateOptionValueError()

        attribute = ProductAttribute(
            id=self.id_generator.generate(),
            name=command.name,
            slug=slug,
            description=command.description,
            data_type=command.data_type,
            unit=command.unit,
            is_custom_allowed=command.is_custom_allowed,
        )

        options = [
            ProductAttributeOption(
                id=self.id_generator.generate(),
                label=item.label,
                value=item.value,
                display_order=item.display_order,
            )
            for item in command.options
        ]

        attribute.options.extend(options)
        repository.create(attribute)

        await self.uow.flush()

        return CreateProductAttributeResult(
            attribute_id=attribute.id,
            name=attribute.name,
            slug=attribute.slug,
            description=attribute.description,
            data_type=attribute.data_type,
            unit=attribute.unit,
            is_custom_allowed=attribute.is_custom_allowed,
            options=tuple(
                ProductAttributeOptionItem(
                    option_id=item.id,
                    label=item.label,
                    value=item.value,
                    display_order=item.display_order,
                )
                for item in options
            ),
        )

    async def list(
        self,
        offset: int,
        limit: int,
        search: str | None = None,
        data_type: AttributeDataType | None = None,
    ) -> ListProductAttributesResult:
        repository = self.uow.get_repository(
            AbstractProductAttributeRepository,
        )

        attributes, total_items = await repository.get_attribute_page(
            offset=offset,
            limit=limit,
            search=search,
            data_type=data_type,
        )

        return ListProductAttributesResult(
            items=tuple(
                ProductAttributeListItem(
                    attribute_id=attribute.id,
                    name=attribute.name,
                    slug=attribute.slug,
                    description=attribute.description,
                    data_type=attribute.data_type,
                    unit=attribute.unit,
                    is_custom_allowed=attribute.is_custom_allowed,
                )
                for attribute in attributes
            ),
            total_items=total_items,
        )

    async def update(
        self,
        command: UpdateProductAttributeCommand,
    ) -> UpdateProductAttributeResult:
        repository = self.uow.get_repository(
            AbstractProductAttributeRepository,
        )

        attribute = await repository.get_by_id_with_options(
            command.attribute_id,
        )

        if attribute is None:
            raise ProductAttributeNotFoundError()

        if "name" in command.provided_fields:
            if command.name is None:
                raise ValueError("Attribute name cannot be null.")

            if command.name != attribute.name:
                existing = await repository.get_by_name(command.name)
                if existing is not None and existing.id != attribute.id:
                    raise ProductAttributeNameConflictError()

                slug = self.slug_generator.generate(command.name)
                existing = await repository.get_by_slug(slug)

                if existing is not None and existing.id != attribute.id:
                    raise ProductAttributeSlugConflictError()

                attribute.name = command.name
                attribute.slug = slug

        if "description" in command.provided_fields:
            attribute.description = command.description

        new_data_type = attribute.data_type

        if "data_type" in command.provided_fields:
            if command.data_type is None:
                raise ValueError("Attribute data type cannot be null.")

            new_data_type = command.data_type

        supports_options = new_data_type in {
            AttributeDataType.SELECT,
            AttributeDataType.MULTI_SELECT,
        }

        new_unit = command.unit if "unit" in command.provided_fields else attribute.unit

        if new_unit is not None and new_data_type != AttributeDataType.NUMBER:
            raise ProductAttributeInvalidUnitError()

        new_custom_allowed = (
            command.is_custom_allowed
            if "is_custom_allowed" in command.provided_fields
            else attribute.is_custom_allowed
        )

        if new_custom_allowed is None:
            raise ValueError("is_custom_allowed cannot be null.")

        if new_custom_allowed and not supports_options:
            raise ProductAttributeInvalidCustomAllowedError()

        options_to_update = command.options

        if options_to_update is not None and not supports_options and options_to_update:
            raise ProductAttributeInvalidOptionsError()

        existing_options = {option.id: option for option in attribute.options}

        if options_to_update is not None:
            supplied_option_ids = [
                item.option_id
                for item in options_to_update
                if item.option_id is not None
            ]

            if len(supplied_option_ids) != len(set(supplied_option_ids)):
                raise ProductAttributeInvalidOptionsError()

            if any(
                option_id not in existing_options for option_id in supplied_option_ids
            ):
                raise ProductAttributeInvalidOptionsError()

            option_values = [item.value.strip().lower() for item in options_to_update]

            if len(option_values) != len(set(option_values)):
                raise ProductAttributeDuplicateOptionValueError()

        data_type_changed = new_data_type != attribute.data_type

        if data_type_changed:
            usage_count, _ = await repository.get_attribute_usage(
                attribute.id,
                [],
            )
            if usage_count:
                raise ProductAttributeDataTypeInUseError()

        if options_to_update is not None:
            retained_option_ids = {
                item.option_id
                for item in options_to_update
                if item.option_id is not None
            }

            removed_option_ids = set(existing_options) - retained_option_ids

            if removed_option_ids:
                _, referenced_option_ids = await repository.get_attribute_usage(
                    attribute.id,
                    list(removed_option_ids),
                )

                if referenced_option_ids:
                    raise ProductAttributeOptionInUseError()

            for item in options_to_update:
                if item.option_id is not None:
                    option = existing_options[item.option_id]
                    option.label = item.label
                    option.value = item.value
                    option.display_order = item.display_order
                else:
                    attribute.options.append(
                        ProductAttributeOption(
                            id=self.id_generator.generate(),
                            label=item.label,
                            value=item.value,
                            display_order=item.display_order,
                        )
                    )

            attribute.options[:] = [
                option
                for option in attribute.options
                if option.id in retained_option_ids or option.id not in existing_options
            ]

        elif data_type_changed and not supports_options and attribute.options:
            raise ProductAttributeInvalidOptionsError()

        attribute.data_type = new_data_type
        attribute.unit = new_unit
        attribute.is_custom_allowed = new_custom_allowed

        await self.uow.flush()

        return UpdateProductAttributeResult(
            attribute_id=attribute.id,
            name=attribute.name,
            slug=attribute.slug,
            description=attribute.description,
            data_type=attribute.data_type,
            unit=attribute.unit,
            is_custom_allowed=attribute.is_custom_allowed,
            options=tuple(
                ProductAttributeOptionItem(
                    option_id=option.id,
                    label=option.label,
                    value=option.value,
                    display_order=option.display_order,
                )
                for option in attribute.options
            ),
        )

    async def get(
        self,
        attribute_id: uuid.UUID,
    ) -> GetProductAttributeResult:
        repository = self.uow.get_repository(
            AbstractProductAttributeRepository,
        )

        attribute = await repository.get_by_id_with_options(
            attribute_id,
        )

        if attribute is None:
            raise ProductAttributeNotFoundError()

        return GetProductAttributeResult(
            attribute_id=attribute.id,
            name=attribute.name,
            slug=attribute.slug,
            description=attribute.description,
            data_type=attribute.data_type,
            unit=attribute.unit,
            is_custom_allowed=attribute.is_custom_allowed,
            options=tuple(
                ProductAttributeOptionItem(
                    option_id=option.id,
                    label=option.label,
                    value=option.value,
                    display_order=option.display_order,
                )
                for option in attribute.options
            ),
        )

    async def delete(
        self,
        attribute_id: uuid.UUID,
    ) -> None:
        repository = self.uow.get_repository(AbstractProductAttributeRepository)

        attribute = await repository.get_by_id_with_options(attribute_id)
        if attribute is None:
            raise ProductAttributeNotFoundError()

        option_ids = [option.id for option in attribute.options]

        (
            product_usage_count,
            referenced_option_ids,
        ) = await repository.get_attribute_usage(
            attribute_id=attribute.id,
            option_ids=option_ids,
        )

        category_usage_count = await repository.get_category_attribute_usage(
            attribute_id=attribute.id,
        )

        if product_usage_count or referenced_option_ids or category_usage_count:
            raise ProductAttributeInUseError()

        await repository.delete(attribute)
        await self.uow.flush()
