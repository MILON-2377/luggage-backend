import secrets
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from math import ceil
from urllib.parse import urlencode

from app.core.config import Settings
from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.contracts.generators.id_generator import AbstractIDGenerator
from app.integrations.email.template_renderer import Jinja2EmailTemplateRenderer
from app.integrations.security.sha256_token_hasher import SHA256TokenHasher
from app.modules.authentication.contracts.repositories.role import (
    AbstractRoleRepository,
)
from app.modules.authentication.enums import RoleType
from app.modules.notification.dtos.email_outbox import EnqueueEmailDTO
from app.modules.notification.services.email_outbox import EmailOutboxService
from app.modules.quotation.contracts.repositories.quotation import (
    AbstractQuotationRepository,
)
from app.modules.quotation.contracts.services.quotation import (
    AbstractQuotationService,
)
from app.modules.quotation.dtos.quotation import (
    CreateQuotationCommand,
    CreateQuotationResult,
    CreateQuotationVersionCommand,
    CreateQuotationVersionResult,
    GetQuotationDetailResult,
    QuotationInquiryResult,
    QuotationItemResult,
    QuotationListFilters,
    QuotationListItem,
    QuotationListResult,
    QuotationSortBy,
    QuotationVersionResult,
    SendQuotationCommand,
    SendQuotationResult,
    SortOrder,
    UpdateQuotationVersionCommand,
    UpdateQuotationVersionResult,
)
from app.modules.quotation.enums import (
    ActivityAction,
    ActivityActorType,
    QuotationStatus,
)
from app.modules.quotation.errors.quotation import (
    QuotationCannotBeSentError,
    QuotationInquiryNotFoundError,
    QuotationInvalidDateRangeError,
    QuotationInvalidStatusError,
    QuotationInvalidValidUntilError,
    QuotationNotFoundError,
    QuotationVersionDiscountExceededError,
    QuotationVersionNotFoundError,
)
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_access_token import (
    QuotationAccessToken,
)
from app.modules.quotation.models.quotation_activity import QuotationActivity
from app.modules.quotation.models.quotation_item import QuotationItem
from app.modules.quotation.models.quotation_version import QuotationVersion
from app.modules.quotation.services.helpers import format_quotation_number


class QuotationService(AbstractQuotationService):
    def __init__(
        self,
        uow: AbstractUnitOfWork,
        id_generator: AbstractIDGenerator,
        email_outbox_service: EmailOutboxService,
        email_renderer: Jinja2EmailTemplateRenderer,
        token_hasher: SHA256TokenHasher,
        settings: Settings,
    ) -> None:
        self.uow = uow
        self.id_generator = id_generator
        self.email_outbox_service = email_outbox_service
        self.email_renderer = email_renderer
        self.token_hasher = token_hasher
        self.settings = settings

    async def create(
        self,
        command: CreateQuotationCommand,
    ) -> CreateQuotationResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        now = datetime.now(UTC)

        if command.valid_until is not None and command.valid_until <= now:
            raise QuotationInvalidValidUntilError()

        if not await repository.inquiry_exists(command.inquiry_id):
            raise QuotationInquiryNotFoundError(str(command.inquiry_id))

        sequence = await repository.get_next_quotation_sequence()

        quotation = Quotation(
            id=self.id_generator.generate(),
            inquiry_id=command.inquiry_id,
            quotation_number=format_quotation_number(
                year=now.year,
                sequence=sequence,
            ),
            status=QuotationStatus.DRAFT,
            valid_until=command.valid_until,
            created_by=command.created_by,
            updated_by=command.created_by,
        )
        repository.create(quotation)

        await self.uow.flush()

        return CreateQuotationResult(
            quotation_id=quotation.id,
            inquiry_id=quotation.inquiry_id,
            quotation_number=quotation.quotation_number,
            status=quotation.status.value,
            valid_until=quotation.valid_until,
        )

    async def get_by_id(
        self,
        quotation_id: uuid.UUID,
    ) -> GetQuotationDetailResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        quotation = await repository.get_by_id_with_details(quotation_id)

        if quotation is None:
            raise QuotationNotFoundError(str(quotation_id))

        inquiry = quotation.inquiry
        version = quotation.current_version

        version_result = None

        if version is not None:
            version_result = QuotationVersionResult(
                version_id=version.id,
                version_number=version.version_number,
                subtotal=version.subtotal,
                discount_amount=version.discount_amount,
                shipping_cost=version.shipping_cost,
                tax_amount=version.tax_amount,
                total_amount=version.total_amount,
                currency=version.currency,
                payment_terms=version.payment_terms,
                delivery_terms=version.delivery_terms,
                notes=version.notes,
                created_at=version.created_at,
                items=tuple(
                    QuotationItemResult(
                        item_id=item.id,
                        product_id=item.product_id,
                        product_variant_id=item.product_variant_id,
                        product_name=item.product_name,
                        product_code=item.product_code,
                        description=item.description,
                        quantity=item.quantity,
                        unit_price=item.unit_price,
                        discount_amount=item.discount_amount,
                        total_price=item.total_price,
                        specifications=item.specifications,
                    )
                    for item in version.items
                ),
            )

        return GetQuotationDetailResult(
            quotation_id=quotation.id,
            inquiry=QuotationInquiryResult(
                inquiry_id=inquiry.id,
                inquiry_number=inquiry.inquiry_number,
                customer_name=inquiry.customer_name,
                company_name=inquiry.company_name,
                email=inquiry.email,
                phone=inquiry.phone,
                country=inquiry.country,
                subject=inquiry.subject,
                message=inquiry.message,
            ),
            quotation_number=quotation.quotation_number,
            status=quotation.status.value,
            valid_until=quotation.valid_until,
            current_version=version_result,
            created_at=quotation.created_at,
            updated_at=quotation.updated_at,
        )

    async def create_version(
        self,
        command: CreateQuotationVersionCommand,
    ) -> CreateQuotationVersionResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        quotation = await repository.get_by_id_for_update(
            command.quotation_id,
        )

        if quotation is None:
            raise QuotationNotFoundError(str(command.quotation_id))

        if quotation.status != QuotationStatus.DRAFT:
            raise QuotationInvalidStatusError()

        subtotal = sum(
            (
                item.quantity * item.unit_price - item.discount_amount
                for item in command.items
            ),
            start=Decimal("0.00"),
        )

        if command.discount_amount > subtotal:
            raise QuotationVersionDiscountExceededError()

        total_amount = (
            subtotal
            - command.discount_amount
            + command.shipping_cost
            + command.tax_amount
        )

        version_number = await repository.get_next_version_number(
            quotation.id,
        )

        version = QuotationVersion(
            id=self.id_generator.generate(),
            quotation_id=quotation.id,
            version_number=version_number,
            subtotal=subtotal,
            discount_amount=command.discount_amount,
            shipping_cost=command.shipping_cost,
            tax_amount=command.tax_amount,
            total_amount=total_amount,
            currency=command.currency,
            payment_terms=command.payment_terms,
            delivery_terms=command.delivery_terms,
            notes=command.notes,
            created_by=command.created_by,
            items=[
                QuotationItem(
                    id=self.id_generator.generate(),
                    product_id=item.product_id,
                    product_variant_id=item.product_variant_id,
                    product_name=item.product_name,
                    product_code=item.product_code,
                    description=item.description,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    discount_amount=item.discount_amount,
                    total_price=(
                        item.quantity * item.unit_price - item.discount_amount
                    ),
                    specifications=item.specifications,
                )
                for item in command.items
            ],
        )

        repository.create_version(version)

        await self.uow.flush()

        quotation.current_version_id = version.id

        await self.uow.flush()

        return CreateQuotationVersionResult(
            quotation_id=quotation.id,
            version_id=version.id,
            version_number=version.version_number,
            subtotal=version.subtotal,
            discount_amount=version.discount_amount,
            shipping_cost=version.shipping_cost,
            tax_amount=version.tax_amount,
            total_amount=version.total_amount,
            currency=version.currency,
        )

    async def update_version(
        self,
        command: UpdateQuotationVersionCommand,
    ) -> UpdateQuotationVersionResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        quotation = await repository.get_by_id_for_update(
            command.quotation_id,
        )

        if quotation is None:
            raise QuotationNotFoundError(str(command.quotation_id))

        if quotation.status != QuotationStatus.DRAFT:
            raise QuotationInvalidStatusError()

        version = await repository.get_current_version_for_update(
            quotation.id,
        )

        if version is None:
            raise QuotationVersionNotFoundError(str(quotation.id))

        subtotal = sum(
            (
                item.quantity * item.unit_price - item.discount_amount
                for item in command.items
            ),
            start=Decimal("0.00"),
        )

        if command.discount_amount > subtotal:
            raise QuotationVersionDiscountExceededError()

        total_amount = (
            subtotal
            - command.discount_amount
            + command.shipping_cost
            + command.tax_amount
        )

        version.subtotal = subtotal
        version.discount_amount = command.discount_amount
        version.shipping_cost = command.shipping_cost
        version.tax_amount = command.tax_amount
        version.total_amount = total_amount
        version.currency = command.currency
        version.payment_terms = command.payment_terms
        version.delivery_terms = command.delivery_terms
        version.notes = command.notes

        version.items = [
            QuotationItem(
                id=self.id_generator.generate(),
                product_id=item.product_id,
                product_variant_id=item.product_variant_id,
                product_name=item.product_name,
                product_code=item.product_code,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount_amount=item.discount_amount,
                total_price=(item.quantity * item.unit_price - item.discount_amount),
                specifications=item.specifications,
            )
            for item in command.items
        ]

        await self.uow.flush()

        return UpdateQuotationVersionResult(
            quotation_id=quotation.id,
            version_id=version.id,
            version_number=version.version_number,
            subtotal=version.subtotal,
            discount_amount=version.discount_amount,
            shipping_cost=version.shipping_cost,
            tax_amount=version.tax_amount,
            total_amount=version.total_amount,
            currency=version.currency,
        )

    async def send(
        self,
        command: SendQuotationCommand,
    ) -> SendQuotationResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)
        role_repository = self.uow.get_repository(AbstractRoleRepository)

        now = datetime.now(UTC)

        quotation = await repository.get_by_id_for_update(
            command.quotation_id,
        )

        if quotation is None:
            raise QuotationNotFoundError(str(command.quotation_id))

        if quotation.status not in (
            QuotationStatus.DRAFT,
            QuotationStatus.SENT,
        ):
            raise QuotationCannotBeSentError()

        version = await repository.get_current_version_for_update(
            quotation.id,
        )

        if version is None:
            raise QuotationCannotBeSentError()

        inquiry = quotation.inquiry

        if not inquiry.email:
            raise QuotationCannotBeSentError()

        if quotation.valid_until is not None and quotation.valid_until <= now:
            raise QuotationInvalidValidUntilError()

        previous_status = quotation.status

        # Revoke previously issued access tokens.
        revoked_count = await repository.revoke_active_access_tokens(
            quotation.id,
            now,
        )

        # Generate a new customer access token.
        raw_token = secrets.token_urlsafe(32)
        token_hash = self.token_hasher.hash_token(raw_token)

        expires_at = now + timedelta(
            days=self.settings.QUOTATION_ACCESS_TOKEN_EXPIRE_DAYS,
        )

        if quotation.valid_until is not None:
            expires_at = min(expires_at, quotation.valid_until)

        access_token = QuotationAccessToken(
            id=self.id_generator.generate(),
            quotation_id=quotation.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        repository.create_access_token(access_token)

        # Construct the customer-facing quotation URL.
        access_path = self.settings.QUOTATION_ACCESS_PATH.rstrip("/")
        access_url = (
            f"{self.settings.FRONTEND_BASE_URL.rstrip('/')}"
            f"{access_path}?{urlencode({'token': raw_token})}"
        )

        # Render the quotation email.
        rendered_email = self.email_renderer.render(
            "quotation/send",
            {
                "customer_name": inquiry.customer_name,
                "company_name": inquiry.company_name,
                "quotation_number": quotation.quotation_number,
                "valid_until": quotation.valid_until,
                "expires_at": expires_at,
                "access_url": access_url,
                "subtotal": version.subtotal,
                "discount_amount": version.discount_amount,
                "shipping_cost": version.shipping_cost,
                "tax_amount": version.tax_amount,
                "total_amount": version.total_amount,
                "currency": version.currency,
                "items": [
                    {
                        "product_name": item.product_name,
                        "product_code": item.product_code,
                        "description": item.description,
                        "quantity": item.quantity,
                        "unit_price": item.unit_price,
                        "discount_amount": item.discount_amount,
                        "total_price": item.total_price,
                        "specifications": item.specifications,
                    }
                    for item in version.items
                ],
            },
        )

        # Queue the email. Delivery is handled asynchronously.
        await self.email_outbox_service.enqueue(
            EnqueueEmailDTO(
                recipient=inquiry.email,
                subject=rendered_email.subject,
                html_content=rendered_email.html_content,
                text_content=rendered_email.text_content,
                idempotency_key=f"quotation:{quotation.id}:send:{token_hash}",
            ),
        )

        # Resolve the activity actor.
        is_super_admin = await role_repository.has_role(
            command.sent_by,
            RoleType.SUPER_ADMIN.value,
        )

        if is_super_admin:
            actor_type = ActivityActorType.SUPER_ADMIN
        else:
            actor_type = ActivityActorType.ADMIN

        action = (
            ActivityAction.RESENT
            if previous_status == QuotationStatus.SENT
            else ActivityAction.SENT
        )

        repository.create_activity(
            QuotationActivity(
                id=self.id_generator.generate(),
                quotation_id=quotation.id,
                quotation_version_id=version.id,
                action=action,
                actor_type=actor_type,
                actor_admin_id=command.sent_by,
                metadata={
                    "previous_status": previous_status.value,
                    "new_status": QuotationStatus.SENT.value,
                    "revoked_previous_tokens": revoked_count,
                },
            )
        )

        quotation.status = QuotationStatus.SENT
        quotation.updated_by = command.sent_by

        await self.uow.flush()

        return SendQuotationResult(
            quotation_id=quotation.id,
            quotation_number=quotation.quotation_number,
            recipient_email=inquiry.email,
            status=quotation.status.value,
            access_url=access_url,
            expires_at=expires_at,
        )

    async def list_quotations(
        self,
        page: int,
        page_size: int,
        search: str | None = None,
        status: QuotationStatus | None = None,
        inquiry_id: uuid.UUID | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
        expiring_within_days: int | None = None,
        include_deleted: bool = False,
        sort_by: QuotationSortBy = "created_at",
        sort_order: SortOrder = "desc",
    ) -> QuotationListResult:
        if (
            created_from is not None
            and created_to is not None
            and created_from > created_to
        ):
            raise QuotationInvalidDateRangeError()

        repository = self.uow.get_repository(AbstractQuotationRepository)

        now = datetime.now(UTC)
        filters = QuotationListFilters(
            search=search.strip() if search and search.strip() else None,
            status=status,
            inquiry_id=inquiry_id,
            created_from=created_from,
            created_to=created_to,
            expiring_between=(
                (now, now + timedelta(days=expiring_within_days))
                if expiring_within_days is not None
                else None
            ),
            include_deleted=include_deleted,
        )

        quotations, total_items = await repository.get_quotation_page(
            offset=(page - 1) * page_size,
            limit=page_size,
            filters=filters,
            sort_by=sort_by,
            sort_order=sort_order,
        )

        total_pages = ceil(total_items / page_size) if total_items else 0

        return QuotationListResult(
            items=tuple(self._build_list_item(item) for item in quotations),
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
            has_previous=page > 1,
            has_next=page < total_pages,
        )

    @staticmethod
    def _build_list_item(quotation: Quotation) -> QuotationListItem:
        inquiry = quotation.inquiry
        version = quotation.current_version

        return QuotationListItem(
            quotation_id=quotation.id,
            quotation_number=quotation.quotation_number,
            status=quotation.status.value,
            inquiry_id=inquiry.id,
            inquiry_number=inquiry.inquiry_number,
            customer_name=inquiry.customer_name,
            company_name=inquiry.company_name,
            valid_until=quotation.valid_until,
            current_version_number=version.version_number if version else None,
            currency=version.currency if version else None,
            total_amount=version.total_amount if version else None,
            created_at=quotation.created_at,
            updated_at=quotation.updated_at,
            deleted_at=quotation.deleted_at,
        )
