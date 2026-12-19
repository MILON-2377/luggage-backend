import uuid
from datetime import UTC, datetime
from math import ceil

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.contracts.generators.id_generator import AbstractIDGenerator
from app.modules.content.contracts.repositories.faq import AbstractFaqRepository
from app.modules.content.contracts.services.faq import AbstractFaqService
from app.modules.content.dtos.faq import (
    CreateFaqCommand,
    DeleteFaqCommand,
    FaqCategoriesResult,
    FaqListResult,
    FaqResult,
    ListFaqsQuery,
    PublicFaqCategory,
    PublicFaqItem,
    PublicFaqListResult,
    RestoreFaqCommand,
    UpdateFaqCommand,
)
from app.modules.content.enums import Language
from app.modules.content.errors.faq import FaqNotDeletedError, FaqNotFoundError
from app.modules.content.models.faq import FAQ


def _to_result(faq: FAQ) -> FaqResult:
    return FaqResult(
        faq_id=faq.id,
        language=faq.language.value,
        category=faq.category,
        question=faq.question,
        answer=faq.answer,
        display_order=faq.display_order,
        status=faq.status.value,
        created_by=faq.created_by,
        updated_by=faq.updated_by,
        created_at=faq.created_at,
        updated_at=faq.updated_at,
        deleted_at=faq.deleted_at,
    )


class FaqService(AbstractFaqService):
    def __init__(
        self,
        uow: AbstractUnitOfWork,
        id_generator: AbstractIDGenerator,
    ) -> None:
        self.uow = uow
        self.id_generator = id_generator

    async def list_faqs(
        self,
        query: ListFaqsQuery,
    ) -> FaqListResult:
        repository = self.uow.get_repository(AbstractFaqRepository)

        faqs, total_items = await repository.get_admin_page(query)

        total_pages = ceil(total_items / query.page_size) if total_items else 0

        return FaqListResult(
            items=tuple(_to_result(faq) for faq in faqs),
            page=query.page,
            page_size=query.page_size,
            total_items=total_items,
            total_pages=total_pages,
            has_previous=query.page > 1,
            has_next=query.page < total_pages,
        )

    async def get_by_id(
        self,
        faq_id: uuid.UUID,
    ) -> FaqResult:
        repository = self.uow.get_repository(AbstractFaqRepository)

        faq = await repository.get_by_id(faq_id)
        if faq is None:
            raise FaqNotFoundError(str(faq_id))

        return _to_result(faq)

    async def create(
        self,
        command: CreateFaqCommand,
    ) -> FaqResult:
        repository = self.uow.get_repository(AbstractFaqRepository)

        faq = FAQ(
            id=self.id_generator.generate(),
            language=command.language,
            category=command.category,
            question=command.question,
            answer=command.answer,
            display_order=command.display_order,
            status=command.status,
            created_by=command.created_by,
            updated_by=command.created_by,
        )
        repository.create(faq)

        await self.uow.flush()

        return _to_result(faq)

    async def update(
        self,
        command: UpdateFaqCommand,
    ) -> FaqResult:
        repository = self.uow.get_repository(AbstractFaqRepository)

        faq = await repository.get_by_id_for_update(command.faq_id)
        if faq is None:
            raise FaqNotFoundError(str(command.faq_id))

        faq.language = command.language
        faq.category = command.category
        faq.question = command.question
        faq.answer = command.answer
        faq.display_order = command.display_order
        faq.status = command.status
        faq.updated_by = command.updated_by
        faq.updated_at = datetime.now(UTC)

        await self.uow.flush()

        return _to_result(faq)

    async def delete(
        self,
        command: DeleteFaqCommand,
    ) -> None:
        repository = self.uow.get_repository(AbstractFaqRepository)

        faq = await repository.get_by_id_for_update(command.faq_id)
        if faq is None:
            raise FaqNotFoundError(str(command.faq_id))

        now = datetime.now(UTC)

        faq.deleted_at = now
        faq.updated_at = now
        faq.updated_by = command.deleted_by

        await self.uow.flush()

    async def restore(
        self,
        command: RestoreFaqCommand,
    ) -> FaqResult:
        repository = self.uow.get_repository(AbstractFaqRepository)

        faq = await repository.get_by_id_for_update_including_deleted(
            command.faq_id,
        )
        if faq is None:
            raise FaqNotFoundError(str(command.faq_id))

        if faq.deleted_at is None:
            raise FaqNotDeletedError(str(command.faq_id))

        faq.deleted_at = None
        faq.updated_at = datetime.now(UTC)
        faq.updated_by = command.restored_by

        await self.uow.flush()

        return _to_result(faq)

    async def list_categories(
        self,
        language: Language | None = None,
    ) -> FaqCategoriesResult:
        repository = self.uow.get_repository(AbstractFaqRepository)

        categories = await repository.list_categories(language)

        return FaqCategoriesResult(categories=tuple(categories))

    async def get_public_faqs(
        self,
        language: Language | None = None,
    ) -> PublicFaqListResult:
        repository = self.uow.get_repository(AbstractFaqRepository)

        faqs = await repository.list_published(language)

        grouped: dict[str, list[PublicFaqItem]] = {}
        for faq in faqs:
            grouped.setdefault(faq.category, []).append(
                PublicFaqItem(
                    faq_id=faq.id,
                    question=faq.question,
                    answer=faq.answer,
                )
            )

        return PublicFaqListResult(
            language=language.value if language is not None else None,
            categories=tuple(
                PublicFaqCategory(category=category, items=tuple(items))
                for category, items in grouped.items()
            ),
        )
