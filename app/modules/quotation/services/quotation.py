import secrets
import uuid
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from math import ceil
from urllib.parse import urlencode

from app.core.config import Settings
from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.contracts.generators.id_generator import AbstractIDGenerator
from app.integrations.email.template_renderer import Jinja2EmailTemplateRenderer
from app.integrations.pdf.quotation_renderer import QuotationPDFRenderer
from app.integrations.security.sha256_token_hasher import SHA256TokenHasher
from app.modules.authentication.contracts.repositories.role import (
    AbstractRoleRepository,
)
from app.modules.authentication.enums import RoleType
from app.modules.inquiry.enums import InquiryStatus
from app.modules.inquiry.services.helpers import can_transition
from app.modules.notification.dtos.email_outbox import EnqueueEmailDTO
from app.modules.notification.services.email_outbox import EmailOutboxService
from app.modules.quotation.contracts.repositories.quotation import (
    AbstractQuotationRepository,
)
from app.modules.quotation.contracts.services.quotation import (
    AbstractQuotationService,
)
from app.modules.quotation.dtos.quotation import (
    AcceptQuotationCommand,
    AcceptQuotationResult,
    CancelQuotationCommand,
    CancelQuotationResult,
    CreateQuotationAccessTokenCommand,
    CreateQuotationAccessTokenResult,
    CreateQuotationCommand,
    CreateQuotationResult,
    CreateQuotationVersionCommand,
    CreateQuotationVersionResult,
    DeleteQuotationCommand,
    DeleteQuotationResult,
    DuplicateQuotationCommand,
    DuplicateQuotationResult,
    ExtendQuotationValidityCommand,
    ExtendQuotationValidityResult,
    GetInquiryQuotationsQuery,
    GetInquiryQuotationsResult,
    GetQuotationAccessTokensQuery,
    GetQuotationAccessTokensResult,
    GetQuotationActivitiesQuery,
    GetQuotationActivitiesResult,
    GetQuotationChangeRequestsQuery,
    GetQuotationChangeRequestsResult,
    GetQuotationDetailResult,
    GetQuotationVersionQuery,
    GetQuotationVersionResult,
    GetQuotationVersionsQuery,
    GetQuotationVersionsResult,
    InquiryQuotationListItem,
    QuotationAccessTokenItem,
    QuotationActivityItem,
    QuotationChangeRequestItem,
    QuotationInquiryResult,
    QuotationItemResult,
    QuotationListFilters,
    QuotationListItem,
    QuotationListResult,
    QuotationSortBy,
    QuotationStatsResult,
    QuotationVersionResult,
    RejectQuotationCommand,
    RejectQuotationResult,
    ResolveQuotationChangeRequestCommand,
    ResolveQuotationChangeRequestResult,
    RestoreQuotationCommand,
    RestoreQuotationResult,
    RevokeAllQuotationAccessTokensCommand,
    RevokeQuotationAccessTokenCommand,
    SendQuotationCommand,
    SendQuotationResult,
    SetCurrentQuotationVersionCommand,
    SetCurrentQuotationVersionResult,
    SortOrder,
    UpdateQuotationCommand,
    UpdateQuotationResult,
    UpdateQuotationVersionCommand,
    UpdateQuotationVersionResult,
)
from app.modules.quotation.enums import (
    AcceptanceMethod,
    ActivityAction,
    ActivityActorType,
    Currency,
    QuotationStatus,
    RejectionMethod,
)
from app.modules.quotation.enums.change_request_status import (
    ChangeRequestStatus,
)
from app.modules.quotation.errors.quotation import (
    QuotationAccessTokenNotFoundError,
    QuotationCannotBeAcceptedError,
    QuotationCannotBeCancelledError,
    QuotationCannotBeRejectedError,
    QuotationCannotBeSentError,
    QuotationCannotExtendValidityError,
    QuotationChangeRequestAlreadyClosedError,
    QuotationChangeRequestNotFoundError,
    QuotationDraftAlreadyExistsError,
    QuotationInquiryNotFoundError,
    QuotationInquiryNotQuotableError,
    QuotationInvalidAcceptanceMethodError,
    QuotationInvalidChangeRequestStatusError,
    QuotationInvalidDateRangeError,
    QuotationInvalidExtendedValidUntilError,
    QuotationInvalidRejectionMethodError,
    QuotationInvalidStatusError,
    QuotationInvalidValidUntilError,
    QuotationItemsNotPricedError,
    QuotationNotFoundError,
    QuotationValidityExpiredError,
    QuotationVersionDiscountExceededError,
    QuotationVersionNotFoundError,
)
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_acceptance import (
    QuotationAcceptance,
)
from app.modules.quotation.models.quotation_access_token import (
    QuotationAccessToken,
)
from app.modules.quotation.models.quotation_activity import QuotationActivity
from app.modules.quotation.models.quotation_item import QuotationItem
from app.modules.quotation.models.quotation_rejection import (
    QuotationRejection,
)
from app.modules.quotation.models.quotation_version import QuotationVersion
from app.modules.quotation.services.helpers import format_quotation_number

QUOTABLE_INQUIRY_STATUSES = frozenset(
    {
        InquiryStatus.NEW,
        InquiryStatus.IN_PROGRESS,
        InquiryStatus.QUOTED,
    }
)

DEFAULT_QUOTATION_CURRENCY = Currency.USD
SUPPORTED_CURRENCIES = frozenset(currency.value for currency in Currency)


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

        inquiry = await repository.get_inquiry_for_update(command.inquiry_id)
        if inquiry is None:
            raise QuotationInquiryNotFoundError(str(command.inquiry_id))

        if inquiry.status not in QUOTABLE_INQUIRY_STATUSES:
            raise QuotationInquiryNotQuotableError(inquiry.status.value)

        if await repository.draft_exists_for_inquiry(command.inquiry_id):
            raise QuotationDraftAlreadyExistsError(str(command.inquiry_id))

        if inquiry.status == InquiryStatus.NEW:
            inquiry.status = InquiryStatus.IN_PROGRESS
            inquiry.updated_at = now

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

        inquiry_items = sorted(
            inquiry.items,
            key=lambda item: (item.created_at, str(item.id)),
        )

        if inquiry_items:
            currency = next(
                (
                    item.currency
                    for item in inquiry_items
                    if item.currency in SUPPORTED_CURRENCIES
                ),
                DEFAULT_QUOTATION_CURRENCY.value,
            )

            version = QuotationVersion(
                id=self.id_generator.generate(),
                quotation_id=quotation.id,
                version_number=1,
                subtotal=Decimal("0.00"),
                discount_amount=Decimal("0.00"),
                shipping_cost=Decimal("0.00"),
                tax_amount=Decimal("0.00"),
                total_amount=Decimal("0.00"),
                currency=currency,
                created_by=command.created_by,
                items=[
                    QuotationItem(
                        id=self.id_generator.generate(),
                        product_id=item.product_id,
                        product_variant_id=item.product_variant_id,
                        product_name=item.product_name,
                        product_code=item.product_code,
                        quantity=item.quantity,
                        unit_price=Decimal("0.00"),
                        discount_amount=Decimal("0.00"),
                        total_price=Decimal("0.00"),
                        specifications=deepcopy(item.specifications),
                    )
                    for item in inquiry_items
                ],
            )

            repository.create_version(version)

            await self.uow.flush()

            quotation.current_version_id = version.id

            await self.uow.flush()

        return CreateQuotationResult(
            quotation_id=quotation.id,
            inquiry_id=quotation.inquiry_id,
            quotation_number=quotation.quotation_number,
            status=quotation.status.value,
            valid_until=quotation.valid_until,
        )

    async def duplicate(
        self,
        command: DuplicateQuotationCommand,
    ) -> DuplicateQuotationResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)
        role_repository = self.uow.get_repository(AbstractRoleRepository)

        now = datetime.now(UTC)

        if command.valid_until is not None and command.valid_until <= now:
            raise QuotationInvalidValidUntilError()

        source = await repository.get_by_id_with_details(command.quotation_id)
        if source is None:
            raise QuotationNotFoundError(str(command.quotation_id))

        source_version = source.current_version
        if source_version is None:
            raise QuotationVersionNotFoundError(str(source.id))

        inquiry = await repository.get_inquiry_for_update(source.inquiry_id)
        if inquiry is None:
            raise QuotationInquiryNotFoundError(str(source.inquiry_id))

        if inquiry.status not in QUOTABLE_INQUIRY_STATUSES:
            raise QuotationInquiryNotQuotableError(inquiry.status.value)

        if await repository.draft_exists_for_inquiry(inquiry.id):
            raise QuotationDraftAlreadyExistsError(str(inquiry.id))

        sequence = await repository.get_next_quotation_sequence()

        quotation = Quotation(
            id=self.id_generator.generate(),
            inquiry_id=inquiry.id,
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

        source_items = sorted(
            source_version.items,
            key=lambda item: (item.created_at, str(item.id)),
        )

        version = QuotationVersion(
            id=self.id_generator.generate(),
            quotation_id=quotation.id,
            version_number=1,
            subtotal=source_version.subtotal,
            discount_amount=source_version.discount_amount,
            shipping_cost=source_version.shipping_cost,
            tax_amount=source_version.tax_amount,
            total_amount=source_version.total_amount,
            currency=source_version.currency,
            payment_terms=source_version.payment_terms,
            delivery_terms=source_version.delivery_terms,
            notes=source_version.notes,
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
                    total_price=item.total_price,
                    specifications=deepcopy(item.specifications),
                )
                for item in source_items
            ],
        )

        repository.create_version(version)

        await self.uow.flush()

        quotation.current_version_id = version.id

        is_super_admin = await role_repository.has_role(
            command.created_by,
            RoleType.SUPER_ADMIN.value,
        )

        if is_super_admin:
            actor_type = ActivityActorType.SUPER_ADMIN
        else:
            actor_type = ActivityActorType.ADMIN

        repository.create_activity(
            QuotationActivity(
                id=self.id_generator.generate(),
                quotation_id=quotation.id,
                quotation_version_id=version.id,
                action=ActivityAction.CREATED,
                actor_type=actor_type,
                actor_admin_id=command.created_by,
                metadata_={
                    "duplicated_from_quotation_id": str(source.id),
                    "duplicated_from_quotation_number": source.quotation_number,
                    "duplicated_from_status": source.status.value,
                },
            )
        )

        await self.uow.flush()

        return DuplicateQuotationResult(
            quotation_id=quotation.id,
            source_quotation_id=source.id,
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

    async def set_current_version(
        self,
        command: SetCurrentQuotationVersionCommand,
    ) -> SetCurrentQuotationVersionResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)
        role_repository = self.uow.get_repository(AbstractRoleRepository)

        quotation = await repository.get_by_id_for_update(
            command.quotation_id,
        )

        if quotation is None:
            raise QuotationNotFoundError(str(command.quotation_id))

        if quotation.status != QuotationStatus.DRAFT:
            raise QuotationInvalidStatusError()

        version = await repository.get_version_by_id(
            quotation_id=command.quotation_id,
            version_id=command.version_id,
        )

        if version is None:
            raise QuotationVersionNotFoundError(str(command.version_id))

        previous_version_id = quotation.current_version_id

        if previous_version_id != version.id:
            is_super_admin = await role_repository.has_role(
                command.changed_by,
                RoleType.SUPER_ADMIN.value,
            )

            if is_super_admin:
                actor_type = ActivityActorType.SUPER_ADMIN
            else:
                actor_type = ActivityActorType.ADMIN

            quotation.current_version_id = version.id
            quotation.updated_by = command.changed_by

            repository.create_activity(
                QuotationActivity(
                    id=self.id_generator.generate(),
                    quotation_id=quotation.id,
                    quotation_version_id=version.id,
                    action=ActivityAction.CURRENT_VERSION_CHANGED,
                    actor_type=actor_type,
                    actor_admin_id=command.changed_by,
                    metadata_={
                        "previous_version_id": (
                            str(previous_version_id)
                            if previous_version_id is not None
                            else None
                        ),
                        "new_version_id": str(version.id),
                        "new_version_number": version.version_number,
                    },
                )
            )

            await self.uow.flush()

        return SetCurrentQuotationVersionResult(
            quotation_id=quotation.id,
            version_id=version.id,
            version_number=version.version_number,
            previous_version_id=previous_version_id,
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

        if not version.items or any(item.unit_price <= 0 for item in version.items):
            raise QuotationItemsNotPricedError()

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
                metadata_={
                    "previous_status": previous_status.value,
                    "new_status": QuotationStatus.SENT.value,
                    "revoked_previous_tokens": revoked_count,
                },
            )
        )

        if inquiry.status != InquiryStatus.QUOTED and can_transition(
            inquiry.status,
            InquiryStatus.QUOTED,
        ):
            inquiry.status = InquiryStatus.QUOTED
            inquiry.updated_at = now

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

    async def get_stats(self) -> QuotationStatsResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        now = datetime.now(UTC)

        status_counts, expiring_count = await repository.get_quotation_stats(
            now=now,
            expiring_before=now + timedelta(days=7),
        )

        draft_count = status_counts.get(QuotationStatus.DRAFT, 0)
        sent_count = status_counts.get(QuotationStatus.SENT, 0)
        accepted_count = status_counts.get(QuotationStatus.ACCEPTED, 0)
        rejected_count = status_counts.get(QuotationStatus.REJECTED, 0)
        expired_count = status_counts.get(QuotationStatus.EXPIRED, 0)
        cancelled_count = status_counts.get(QuotationStatus.CANCELLED, 0)

        return QuotationStatsResult(
            total_quotations=sum(status_counts.values()),
            draft_count=draft_count,
            sent_count=sent_count,
            accepted_count=accepted_count,
            rejected_count=rejected_count,
            expired_count=expired_count,
            cancelled_count=cancelled_count,
            expiring_within_7_days=expiring_count,
        )

    async def update(
        self,
        command: UpdateQuotationCommand,
    ) -> UpdateQuotationResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        quotation = await repository.get_by_id_for_update(
            command.quotation_id,
        )

        if quotation is None:
            raise QuotationNotFoundError(str(command.quotation_id))

        if quotation.status != QuotationStatus.DRAFT:
            raise QuotationInvalidStatusError()

        if command.valid_until <= datetime.now(UTC):
            raise QuotationInvalidValidUntilError()

        quotation.valid_until = command.valid_until

        await self.uow.flush()

        return UpdateQuotationResult(
            quotation_id=quotation.id,
            valid_until=quotation.valid_until,
        )

    async def delete(
        self,
        command: DeleteQuotationCommand,
    ) -> DeleteQuotationResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)
        role_repository = self.uow.get_repository(AbstractRoleRepository)

        quotation = await repository.get_by_id_for_update(
            command.quotation_id,
        )

        if quotation is None:
            raise QuotationNotFoundError(str(command.quotation_id))

        now = datetime.now(UTC)

        revoked_tokens = await repository.revoke_active_access_tokens(
            quotation.id,
            now,
        )

        is_super_admin = await role_repository.has_role(
            command.deleted_by,
            RoleType.SUPER_ADMIN.value,
        )

        actor_type = (
            ActivityActorType.SUPER_ADMIN if is_super_admin else ActivityActorType.ADMIN
        )

        await repository.soft_delete(
            quotation=quotation,
            deleted_at=now,
        )

        quotation.updated_by = command.deleted_by

        repository.create_activity(
            QuotationActivity(
                id=self.id_generator.generate(),
                quotation_id=quotation.id,
                quotation_version_id=quotation.current_version_id,
                action=ActivityAction.DELETED,
                actor_type=actor_type,
                actor_admin_id=command.deleted_by,
                metadata_={
                    "revoked_access_tokens": revoked_tokens,
                },
            )
        )

        await self.uow.flush()

        return DeleteQuotationResult(
            quotation_id=quotation.id,
            deleted_at=now,
        )

    async def restore(
        self,
        command: RestoreQuotationCommand,
    ) -> RestoreQuotationResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)
        role_repository = self.uow.get_repository(AbstractRoleRepository)

        quotation = await repository.get_by_id_for_update_including_deleted(
            command.quotation_id,
        )

        if quotation is None:
            raise QuotationNotFoundError(str(command.quotation_id))

        now = datetime.now(UTC)

        if quotation.deleted_at is not None:
            is_super_admin = await role_repository.has_role(
                command.restored_by,
                RoleType.SUPER_ADMIN.value,
            )

            actor_type = (
                ActivityActorType.SUPER_ADMIN
                if is_super_admin
                else ActivityActorType.ADMIN
            )

            quotation.deleted_at = None
            quotation.updated_by = command.restored_by

            repository.create_activity(
                QuotationActivity(
                    id=self.id_generator.generate(),
                    quotation_id=quotation.id,
                    quotation_version_id=quotation.current_version_id,
                    action=ActivityAction.RESTORED,
                    actor_type=actor_type,
                    actor_admin_id=command.restored_by,
                    metadata_={},
                )
            )

            await self.uow.flush()

        return RestoreQuotationResult(
            quotation_id=quotation.id,
            restored_at=now,
        )

    async def get_by_inquiry_id(
        self,
        query: GetInquiryQuotationsQuery,
    ) -> GetInquiryQuotationsResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        if not await repository.inquiry_exists(query.inquiry_id):
            raise QuotationInquiryNotFoundError(str(query.inquiry_id))

        quotations = await repository.get_by_inquiry_id(query.inquiry_id)

        items = tuple(
            InquiryQuotationListItem(
                quotation_id=quotation.id,
                quotation_number=quotation.quotation_number,
                status=quotation.status.value,
                valid_until=quotation.valid_until,
                current_version_number=(
                    quotation.current_version.version_number
                    if quotation.current_version
                    else None
                ),
                currency=(
                    quotation.current_version.currency
                    if quotation.current_version
                    else None
                ),
                total_amount=(
                    quotation.current_version.total_amount
                    if quotation.current_version
                    else None
                ),
                created_at=quotation.created_at,
                updated_at=quotation.updated_at,
            )
            for quotation in quotations
        )

        return GetInquiryQuotationsResult(
            inquiry_id=query.inquiry_id,
            items=items,
            total_items=len(items),
        )

    async def get_versions(
        self,
        query: GetQuotationVersionsQuery,
    ) -> GetQuotationVersionsResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        if not await repository.quotation_exists(query.quotation_id):
            raise QuotationNotFoundError(str(query.quotation_id))

        versions = await repository.get_versions(query.quotation_id)

        items = tuple(
            QuotationVersionResult(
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
            for version in versions
        )

        return GetQuotationVersionsResult(
            quotation_id=query.quotation_id,
            versions=items,
            total_items=len(items),
        )

    async def get_version(
        self,
        query: GetQuotationVersionQuery,
    ) -> GetQuotationVersionResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        if not await repository.quotation_exists(query.quotation_id):
            raise QuotationNotFoundError(str(query.quotation_id))

        version = await repository.get_version_by_id(
            quotation_id=query.quotation_id,
            version_id=query.version_id,
        )

        if version is None:
            raise QuotationVersionNotFoundError(str(query.version_id))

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

        return GetQuotationVersionResult(
            quotation_id=query.quotation_id,
            version=version_result,
        )

    async def extend_validity(
        self,
        command: ExtendQuotationValidityCommand,
    ) -> ExtendQuotationValidityResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)
        role_repository = self.uow.get_repository(AbstractRoleRepository)

        now = datetime.now(UTC)

        quotation = await repository.get_by_id_for_update(
            command.quotation_id,
        )

        if quotation is None:
            raise QuotationNotFoundError(str(command.quotation_id))

        if quotation.status not in (
            QuotationStatus.SENT,
            QuotationStatus.EXPIRED,
        ):
            raise QuotationCannotExtendValidityError()

        previous_valid_until = quotation.valid_until

        if command.valid_until <= now or (
            previous_valid_until is not None
            and command.valid_until <= previous_valid_until
        ):
            raise QuotationInvalidExtendedValidUntilError()

        previous_status = quotation.status

        # Extending an expired quotation reopens it.
        quotation.valid_until = command.valid_until
        quotation.status = QuotationStatus.SENT
        quotation.updated_by = command.extended_by

        # Keep the customer's existing link working: tokens that were capped
        # at the old validity date follow the new one.
        extended_tokens = await repository.extend_access_tokens_expiry(
            quotation_id=quotation.id,
            previous_valid_until=previous_valid_until,
            new_valid_until=command.valid_until,
            token_ttl_days=self.settings.QUOTATION_ACCESS_TOKEN_EXPIRE_DAYS,
        )

        is_super_admin = await role_repository.has_role(
            command.extended_by,
            RoleType.SUPER_ADMIN.value,
        )

        if is_super_admin:
            actor_type = ActivityActorType.SUPER_ADMIN
        else:
            actor_type = ActivityActorType.ADMIN

        repository.create_activity(
            QuotationActivity(
                id=self.id_generator.generate(),
                quotation_id=quotation.id,
                quotation_version_id=quotation.current_version_id,
                action=ActivityAction.VALIDITY_EXTENDED,
                actor_type=actor_type,
                actor_admin_id=command.extended_by,
                metadata_={
                    "previous_status": previous_status.value,
                    "new_status": quotation.status.value,
                    "previous_valid_until": (
                        previous_valid_until.isoformat()
                        if previous_valid_until is not None
                        else None
                    ),
                    "new_valid_until": command.valid_until.isoformat(),
                    "extended_access_tokens": extended_tokens,
                },
            )
        )

        await self.uow.flush()

        return ExtendQuotationValidityResult(
            quotation_id=quotation.id,
            quotation_number=quotation.quotation_number,
            status=quotation.status.value,
            previous_valid_until=previous_valid_until,
            valid_until=command.valid_until,
        )

    async def cancel(
        self,
        command: CancelQuotationCommand,
    ) -> CancelQuotationResult:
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
            QuotationStatus.EXPIRED,
        ):
            raise QuotationCannotBeCancelledError()

        previous_status = quotation.status

        quotation.status = QuotationStatus.CANCELLED
        quotation.updated_by = command.cancelled_by

        # Stop the customer's link from working.
        revoked_count = await repository.revoke_active_access_tokens(
            quotation.id,
            now,
        )

        is_super_admin = await role_repository.has_role(
            command.cancelled_by,
            RoleType.SUPER_ADMIN.value,
        )

        if is_super_admin:
            actor_type = ActivityActorType.SUPER_ADMIN
        else:
            actor_type = ActivityActorType.ADMIN

        repository.create_activity(
            QuotationActivity(
                id=self.id_generator.generate(),
                quotation_id=quotation.id,
                quotation_version_id=quotation.current_version_id,
                action=ActivityAction.CANCELLED,
                actor_type=actor_type,
                actor_admin_id=command.cancelled_by,
                metadata_={
                    "previous_status": previous_status.value,
                    "new_status": QuotationStatus.CANCELLED.value,
                    "reason": command.reason,
                    "revoked_access_tokens": revoked_count,
                },
            )
        )

        await self.uow.flush()

        return CancelQuotationResult(
            quotation_id=quotation.id,
            quotation_number=quotation.quotation_number,
            status=quotation.status.value,
            previous_status=previous_status.value,
        )

    async def accept(
        self,
        command: AcceptQuotationCommand,
    ) -> AcceptQuotationResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)
        role_repository = self.uow.get_repository(AbstractRoleRepository)

        now = datetime.now(UTC)

        if command.acceptance_method == AcceptanceMethod.WEB_LINK:
            raise QuotationInvalidAcceptanceMethodError()

        quotation = await repository.get_by_id_for_update(
            command.quotation_id,
        )

        if quotation is None:
            raise QuotationNotFoundError(str(command.quotation_id))

        if quotation.status != QuotationStatus.SENT:
            raise QuotationCannotBeAcceptedError()

        if quotation.valid_until is not None and quotation.valid_until <= now:
            raise QuotationValidityExpiredError()

        version = await repository.get_current_version_for_update(
            quotation.id,
        )

        if version is None:
            raise QuotationVersionNotFoundError(str(quotation.id))

        acceptance = QuotationAcceptance(
            id=self.id_generator.generate(),
            quotation_id=quotation.id,
            quotation_version_id=version.id,
            accepted_by_name=command.accepted_by_name,
            accepted_by_email=command.accepted_by_email,
            acceptance_method=command.acceptance_method,
            accepted_at=now,
        )

        repository.create_acceptance(acceptance)

        is_super_admin = await role_repository.has_role(
            command.recorded_by,
            RoleType.SUPER_ADMIN.value,
        )

        if is_super_admin:
            actor_type = ActivityActorType.SUPER_ADMIN
        else:
            actor_type = ActivityActorType.ADMIN

        repository.create_activity(
            QuotationActivity(
                id=self.id_generator.generate(),
                quotation_id=quotation.id,
                quotation_version_id=version.id,
                action=ActivityAction.ACCEPTED,
                actor_type=actor_type,
                actor_admin_id=command.recorded_by,
                metadata_={
                    "previous_status": QuotationStatus.SENT.value,
                    "new_status": QuotationStatus.ACCEPTED.value,
                    "acceptance_method": command.acceptance_method.value,
                    "accepted_by_name": command.accepted_by_name,
                    "accepted_by_email": command.accepted_by_email,
                },
            )
        )

        inquiry = quotation.inquiry
        if can_transition(inquiry.status, InquiryStatus.WON):
            inquiry.status = InquiryStatus.WON
            inquiry.updated_at = now

        quotation.status = QuotationStatus.ACCEPTED
        quotation.updated_by = command.recorded_by

        await self.uow.flush()

        return AcceptQuotationResult(
            quotation_id=quotation.id,
            quotation_number=quotation.quotation_number,
            status=quotation.status.value,
            acceptance_id=acceptance.id,
            quotation_version_id=version.id,
            accepted_by_name=acceptance.accepted_by_name,
            accepted_by_email=acceptance.accepted_by_email,
            acceptance_method=acceptance.acceptance_method.value,
            accepted_at=acceptance.accepted_at,
        )

    async def reject(
        self,
        command: RejectQuotationCommand,
    ) -> RejectQuotationResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)
        role_repository = self.uow.get_repository(AbstractRoleRepository)

        now = datetime.now(UTC)

        if command.rejection_method == RejectionMethod.WEB_LINK:
            raise QuotationInvalidRejectionMethodError()

        quotation = await repository.get_by_id_for_update(
            command.quotation_id,
        )

        if quotation is None:
            raise QuotationNotFoundError(str(command.quotation_id))

        if quotation.status != QuotationStatus.SENT:
            raise QuotationCannotBeRejectedError()

        version = await repository.get_current_version_for_update(
            quotation.id,
        )

        if version is None:
            raise QuotationVersionNotFoundError(str(quotation.id))

        rejection = QuotationRejection(
            id=self.id_generator.generate(),
            quotation_id=quotation.id,
            quotation_version_id=version.id,
            rejected_by_name=command.rejected_by_name,
            rejected_by_email=command.rejected_by_email,
            rejection_method=command.rejection_method,
            reason=command.reason,
            rejected_at=now,
        )

        repository.create_rejection(rejection)

        is_super_admin = await role_repository.has_role(
            command.recorded_by,
            RoleType.SUPER_ADMIN.value,
        )

        if is_super_admin:
            actor_type = ActivityActorType.SUPER_ADMIN
        else:
            actor_type = ActivityActorType.ADMIN

        repository.create_activity(
            QuotationActivity(
                id=self.id_generator.generate(),
                quotation_id=quotation.id,
                quotation_version_id=version.id,
                action=ActivityAction.REJECTED,
                actor_type=actor_type,
                actor_admin_id=command.recorded_by,
                metadata_={
                    "previous_status": QuotationStatus.SENT.value,
                    "new_status": QuotationStatus.REJECTED.value,
                    "rejection_method": command.rejection_method.value,
                    "rejected_by_name": command.rejected_by_name,
                    "rejected_by_email": command.rejected_by_email,
                    "reason": command.reason,
                },
            )
        )

        inquiry = quotation.inquiry
        if can_transition(inquiry.status, InquiryStatus.LOST):
            inquiry.status = InquiryStatus.LOST
            inquiry.updated_at = now

        quotation.status = QuotationStatus.REJECTED
        quotation.updated_by = command.recorded_by

        await self.uow.flush()

        return RejectQuotationResult(
            quotation_id=quotation.id,
            quotation_number=quotation.quotation_number,
            status=quotation.status.value,
            rejection_id=rejection.id,
            quotation_version_id=version.id,
            rejected_by_name=rejection.rejected_by_name,
            rejected_by_email=rejection.rejected_by_email,
            rejection_method=rejection.rejection_method.value,
            reason=rejection.reason,
            rejected_at=rejection.rejected_at,
        )

    async def get_version_pdf(
        self,
        query: GetQuotationVersionQuery,
    ) -> bytes:
        quotation = await self.get_by_id(query.quotation_id)

        version_result = await self.get_version(query)

        renderer = QuotationPDFRenderer()

        return renderer.render(
            quotation_number=quotation.quotation_number,
            status=quotation.status,
            valid_until=quotation.valid_until,
            inquiry=quotation.inquiry,
            version=version_result.version,
        )

    async def get_access_tokens(
        self,
        query: GetQuotationAccessTokensQuery,
    ) -> GetQuotationAccessTokensResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        if not await repository.quotation_exists(query.quotation_id):
            raise QuotationNotFoundError(str(query.quotation_id))

        access_tokens = await repository.get_access_tokens(query.quotation_id)

        items = tuple(
            QuotationAccessTokenItem(
                token_id=token.id,
                expires_at=token.expires_at,
                last_accessed_at=token.last_accessed_at,
                revoked_at=token.revoked_at,
                created_at=token.created_at,
            )
            for token in access_tokens
        )

        return GetQuotationAccessTokensResult(
            quotation_id=query.quotation_id,
            items=items,
            total_items=len(items),
        )

    async def create_access_token(
        self,
        command: CreateQuotationAccessTokenCommand,
    ) -> CreateQuotationAccessTokenResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)
        role_repository = self.uow.get_repository(AbstractRoleRepository)

        now = datetime.now(UTC)

        quotation = await repository.get_by_id_for_update(
            command.quotation_id,
        )

        if quotation is None:
            raise QuotationNotFoundError(str(command.quotation_id))

        if quotation.status != QuotationStatus.SENT:
            raise QuotationInvalidStatusError()

        if quotation.valid_until is not None and quotation.valid_until <= now:
            raise QuotationInvalidValidUntilError()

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

        is_super_admin = await role_repository.has_role(
            command.created_by,
            RoleType.SUPER_ADMIN.value,
        )

        actor_type = (
            ActivityActorType.SUPER_ADMIN if is_super_admin else ActivityActorType.ADMIN
        )

        repository.create_activity(
            QuotationActivity(
                id=self.id_generator.generate(),
                quotation_id=quotation.id,
                quotation_version_id=quotation.current_version_id,
                action=ActivityAction.TOKEN_CREATED,
                actor_type=actor_type,
                actor_admin_id=command.created_by,
                metadata_={
                    "token_id": str(access_token.id),
                    "expires_at": expires_at.isoformat(),
                },
            )
        )

        await self.uow.flush()

        return CreateQuotationAccessTokenResult(
            quotation_id=quotation.id,
            token_id=access_token.id,
            access_token=raw_token,
            expires_at=expires_at,
            created_at=access_token.created_at or now,
        )

    async def revoke_access_token(
        self,
        command: RevokeQuotationAccessTokenCommand,
    ) -> None:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        if not await repository.quotation_exists(command.quotation_id):
            raise QuotationNotFoundError(str(command.quotation_id))

        now = datetime.now(UTC)

        revoked = await repository.revoke_access_token(
            quotation_id=command.quotation_id,
            token_id=command.token_id,
            revoked_at=now,
        )

        if not revoked:
            raise QuotationAccessTokenNotFoundError(str(command.token_id))

        role_repository = self.uow.get_repository(AbstractRoleRepository)
        is_super_admin = await role_repository.has_role(
            command.revoked_by,
            RoleType.SUPER_ADMIN.value,
        )

        actor_type = (
            ActivityActorType.SUPER_ADMIN if is_super_admin else ActivityActorType.ADMIN
        )

        repository.create_activity(
            QuotationActivity(
                id=self.id_generator.generate(),
                quotation_id=command.quotation_id,
                action=ActivityAction.TOKEN_REVOKED,
                actor_type=actor_type,
                actor_admin_id=command.revoked_by,
                metadata_={"token_id": str(command.token_id)},
            )
        )

        await self.uow.flush()

    async def revoke_all_access_tokens(
        self,
        command: RevokeAllQuotationAccessTokensCommand,
    ) -> None:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        if not await repository.quotation_exists(command.quotation_id):
            raise QuotationNotFoundError(str(command.quotation_id))

        revoked_count = await repository.revoke_active_access_tokens(
            quotation_id=command.quotation_id,
            revoked_at=datetime.now(UTC),
        )

        role_repository = self.uow.get_repository(AbstractRoleRepository)
        is_super_admin = await role_repository.has_role(
            command.revoked_by,
            RoleType.SUPER_ADMIN.value,
        )

        actor_type = (
            ActivityActorType.SUPER_ADMIN if is_super_admin else ActivityActorType.ADMIN
        )

        repository.create_activity(
            QuotationActivity(
                id=self.id_generator.generate(),
                quotation_id=command.quotation_id,
                action=ActivityAction.TOKEN_REVOKED,
                actor_type=actor_type,
                actor_admin_id=command.revoked_by,
                metadata_={"revoked_tokens": revoked_count},
            )
        )

        await self.uow.flush()

    async def get_activities(
        self,
        query: GetQuotationActivitiesQuery,
    ) -> GetQuotationActivitiesResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        if not await repository.quotation_exists(query.quotation_id):
            raise QuotationNotFoundError(str(query.quotation_id))

        activities = await repository.get_activities(query.quotation_id)

        items = tuple(
            QuotationActivityItem(
                activity_id=activity.id,
                action=activity.action.value,
                actor_type=activity.actor_type.value,
                actor_admin_id=activity.actor_admin_id,
                metadata=activity.metadata_,
                created_at=activity.created_at,
            )
            for activity in activities
        )

        return GetQuotationActivitiesResult(
            quotation_id=query.quotation_id,
            items=items,
            total_items=len(items),
        )

    async def get_change_requests(
        self,
        query: GetQuotationChangeRequestsQuery,
    ) -> GetQuotationChangeRequestsResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        if not await repository.quotation_exists(query.quotation_id):
            raise QuotationNotFoundError(str(query.quotation_id))

        change_requests = await repository.get_change_requests(query.quotation_id)

        items = tuple(
            QuotationChangeRequestItem(
                change_request_id=change_request.id,
                quotation_version_id=change_request.quotation_version_id,
                requested_by_name=change_request.requested_by_name,
                requested_by_email=change_request.requested_by_email,
                message=change_request.message,
                status=change_request.status.value,
                resolved_by=change_request.resolved_by,
                resolved_at=change_request.resolved_at,
                created_at=change_request.created_at,
            )
            for change_request in change_requests
        )

        return GetQuotationChangeRequestsResult(
            quotation_id=query.quotation_id,
            items=items,
            total_items=len(items),
        )

    async def resolve_change_request(
        self,
        command: ResolveQuotationChangeRequestCommand,
    ) -> ResolveQuotationChangeRequestResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)
        role_repository = self.uow.get_repository(AbstractRoleRepository)

        if command.status not in (
            ChangeRequestStatus.RESOLVED,
            ChangeRequestStatus.DISMISSED,
        ):
            raise QuotationInvalidChangeRequestStatusError()

        if not await repository.quotation_exists(command.quotation_id):
            raise QuotationNotFoundError(str(command.quotation_id))

        change_request = await repository.get_change_request_for_update(
            command.quotation_id,
            command.change_request_id,
        )

        if change_request is None:
            raise QuotationChangeRequestNotFoundError(str(command.change_request_id))

        if change_request.status != ChangeRequestStatus.OPEN:
            raise QuotationChangeRequestAlreadyClosedError()

        now = datetime.now(UTC)

        change_request.status = command.status
        change_request.resolved_by = command.resolved_by
        change_request.resolved_at = now

        is_super_admin = await role_repository.has_role(
            command.resolved_by,
            RoleType.SUPER_ADMIN.value,
        )

        if is_super_admin:
            actor_type = ActivityActorType.SUPER_ADMIN
        else:
            actor_type = ActivityActorType.ADMIN

        repository.create_activity(
            QuotationActivity(
                id=self.id_generator.generate(),
                quotation_id=command.quotation_id,
                quotation_version_id=change_request.quotation_version_id,
                action=ActivityAction.CHANGE_REQUEST_RESOLVED,
                actor_type=actor_type,
                actor_admin_id=command.resolved_by,
                metadata_={
                    "change_request_id": str(change_request.id),
                    "previous_status": ChangeRequestStatus.OPEN.value,
                    "new_status": command.status.value,
                },
            )
        )

        await self.uow.flush()

        return ResolveQuotationChangeRequestResult(
            quotation_id=command.quotation_id,
            change_request_id=change_request.id,
            status=change_request.status.value,
            resolved_by=command.resolved_by,
            resolved_at=now,
        )
