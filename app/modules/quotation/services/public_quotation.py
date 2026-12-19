from datetime import UTC, datetime

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.contracts.generators.id_generator import AbstractIDGenerator
from app.core.contracts.security.token_hasher import TokenHasher
from app.integrations.pdf.quotation_renderer import QuotationPDFRenderer
from app.modules.inquiry.enums import InquiryStatus
from app.modules.inquiry.services.helpers import can_transition
from app.modules.quotation.contracts.repositories.quotation import (
    AbstractQuotationRepository,
)
from app.modules.quotation.contracts.services.public_quotation import (
    AbstractPublicQuotationService,
)
from app.modules.quotation.dtos.public_quotation import (
    AcceptPublicQuotationCommand,
    AcceptPublicQuotationResult,
    CreatePublicQuotationChangeRequestCommand,
    CreatePublicQuotationChangeRequestResult,
    GetPublicQuotationPDFQuery,
    GetPublicQuotationQuery,
    GetPublicQuotationResult,
    PublicQuotationItem,
    PublicQuotationVersion,
    RejectPublicQuotationCommand,
    RejectPublicQuotationResult,
)
from app.modules.quotation.dtos.quotation import (
    QuotationInquiryResult,
    QuotationItemResult,
    QuotationVersionResult,
)
from app.modules.quotation.enums.acceptance_method import AcceptanceMethod
from app.modules.quotation.enums.change_request_status import (
    ChangeRequestStatus,
)
from app.modules.quotation.enums.quotation_status import QuotationStatus
from app.modules.quotation.enums.rejection_method import RejectionMethod
from app.modules.quotation.errors.public_quotation import (
    PublicQuotationAccessTokenExpiredError,
    PublicQuotationAccessTokenNotFoundError,
    PublicQuotationAccessTokenRevokedError,
    PublicQuotationAlreadyAcceptedError,
    PublicQuotationAlreadyRejectedError,
    PublicQuotationNotAcceptableError,
    PublicQuotationNotChangeableError,
    PublicQuotationNotRejectableError,
    PublicQuotationValidityExpiredError,
    PublicQuotationValidityExpiredForChangeRequestError,
)
from app.modules.quotation.models.quotation_acceptance import (
    QuotationAcceptance,
)
from app.modules.quotation.models.quotation_change_request import (
    QuotationChangeRequest,
)
from app.modules.quotation.models.quotation_rejection import (
    QuotationRejection,
)


class PublicQuotationService(AbstractPublicQuotationService):
    def __init__(
        self,
        uow: AbstractUnitOfWork,
        token_hasher: TokenHasher,
        id_generator: AbstractIDGenerator,
    ) -> None:
        self.uow = uow
        self.token_hasher = token_hasher
        self.id_generator = id_generator

    async def get_quotation(
        self,
        query: GetPublicQuotationQuery,
    ) -> GetPublicQuotationResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        token_hash = self.token_hasher.hash_token(query.token)
        access_token = await repository.get_access_token_with_quotation(token_hash)

        if access_token is None:
            raise PublicQuotationAccessTokenNotFoundError()

        if access_token.revoked_at is not None:
            raise PublicQuotationAccessTokenRevokedError()

        now = datetime.now(UTC)

        if access_token.expires_at <= now:
            raise PublicQuotationAccessTokenExpiredError()

        quotation = access_token.quotation
        version = quotation.current_version

        if version is None:
            raise PublicQuotationAccessTokenNotFoundError()

        access_token.last_accessed_at = now

        items = tuple(
            PublicQuotationItem(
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
        )

        return GetPublicQuotationResult(
            quotation_id=quotation.id,
            quotation_number=quotation.quotation_number,
            status=quotation.status.value,
            valid_until=quotation.valid_until,
            current_version=PublicQuotationVersion(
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
                items=items,
            ),
        )

    async def get_quotation_pdf(
        self,
        query: GetPublicQuotationPDFQuery,
    ) -> bytes:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        token_hash = self.token_hasher.hash_token(query.token)
        access_token = await repository.get_access_token_with_quotation(token_hash)

        if access_token is None:
            raise PublicQuotationAccessTokenNotFoundError()

        if access_token.revoked_at is not None:
            raise PublicQuotationAccessTokenRevokedError()

        now = datetime.now(UTC)

        if access_token.expires_at <= now:
            raise PublicQuotationAccessTokenExpiredError()

        quotation = access_token.quotation
        version = quotation.current_version
        inquiry = quotation.inquiry

        if version is None:
            raise PublicQuotationAccessTokenNotFoundError()

        access_token.last_accessed_at = now

        inquiry_result = QuotationInquiryResult(
            inquiry_id=inquiry.id,
            inquiry_number=inquiry.inquiry_number,
            customer_name=inquiry.customer_name,
            company_name=inquiry.company_name,
            email=inquiry.email,
            phone=inquiry.phone,
            country=inquiry.country,
            subject=inquiry.subject,
            message=inquiry.message,
        )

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

        renderer = QuotationPDFRenderer()

        return renderer.render(
            quotation_number=quotation.quotation_number,
            status=quotation.status.value,
            valid_until=quotation.valid_until,
            inquiry=inquiry_result,
            version=version_result,
        )

    async def accept_quotation(
        self,
        command: AcceptPublicQuotationCommand,
    ) -> AcceptPublicQuotationResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        token_hash = self.token_hasher.hash_token(command.token)
        access_token = await repository.get_access_token_with_quotation_for_update(
            token_hash
        )

        if access_token is None:
            raise PublicQuotationAccessTokenNotFoundError()

        if access_token.revoked_at is not None:
            raise PublicQuotationAccessTokenRevokedError()

        now = datetime.now(UTC)

        if access_token.expires_at <= now:
            raise PublicQuotationAccessTokenExpiredError()

        quotation = access_token.quotation

        if quotation.status == QuotationStatus.ACCEPTED:
            raise PublicQuotationAlreadyAcceptedError()

        if quotation.status != QuotationStatus.SENT:
            raise PublicQuotationNotAcceptableError()

        if quotation.valid_until is not None and quotation.valid_until <= now:
            raise PublicQuotationValidityExpiredError()

        version = quotation.current_version

        if version is None:
            raise PublicQuotationAccessTokenNotFoundError()

        acceptance = QuotationAcceptance(
            id=self.id_generator.generate(),
            quotation_id=quotation.id,
            quotation_version_id=version.id,
            accepted_by_name=command.accepted_by_name,
            accepted_by_email=command.accepted_by_email,
            acceptance_method=AcceptanceMethod.WEB_LINK,
            ip_address=command.ip_address,
            user_agent=command.user_agent,
            accepted_at=now,
        )

        repository.create_acceptance(acceptance)

        inquiry = quotation.inquiry
        if can_transition(inquiry.status, InquiryStatus.WON):
            inquiry.status = InquiryStatus.WON
            inquiry.updated_at = now

        quotation.status = QuotationStatus.ACCEPTED
        access_token.last_accessed_at = now

        await self.uow.flush()

        return AcceptPublicQuotationResult(
            quotation_id=quotation.id,
            quotation_number=quotation.quotation_number,
            status=quotation.status.value,
            accepted_at=acceptance.accepted_at,
        )

    async def reject_quotation(
        self,
        command: RejectPublicQuotationCommand,
    ) -> RejectPublicQuotationResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        token_hash = self.token_hasher.hash_token(command.token)
        access_token = await repository.get_access_token_with_quotation_for_update(
            token_hash
        )

        if access_token is None:
            raise PublicQuotationAccessTokenNotFoundError()

        if access_token.revoked_at is not None:
            raise PublicQuotationAccessTokenRevokedError()

        now = datetime.now(UTC)

        if access_token.expires_at <= now:
            raise PublicQuotationAccessTokenExpiredError()

        quotation = access_token.quotation

        if quotation.status == QuotationStatus.REJECTED:
            raise PublicQuotationAlreadyRejectedError()

        if quotation.status != QuotationStatus.SENT:
            raise PublicQuotationNotRejectableError()

        version = quotation.current_version

        if version is None:
            raise PublicQuotationAccessTokenNotFoundError()

        rejection = QuotationRejection(
            id=self.id_generator.generate(),
            quotation_id=quotation.id,
            quotation_version_id=version.id,
            rejected_by_name=command.rejected_by_name,
            rejected_by_email=command.rejected_by_email,
            rejection_method=RejectionMethod.WEB_LINK,
            reason=command.reason,
            ip_address=command.ip_address,
            user_agent=command.user_agent,
            rejected_at=now,
        )

        repository.create_rejection(rejection)
        
        inquiry = quotation.inquiry
        if can_transition(inquiry.status, InquiryStatus.LOST):
            inquiry.status = InquiryStatus.LOST
            inquiry.updated_at = now


        quotation.status = QuotationStatus.REJECTED
        access_token.last_accessed_at = now

        await self.uow.flush()

        return RejectPublicQuotationResult(
            quotation_id=quotation.id,
            quotation_number=quotation.quotation_number,
            status=quotation.status.value,
            rejection_id=rejection.id,
            quotation_version_id=version.id,
            rejected_by_name=rejection.rejected_by_name,
            rejected_by_email=rejection.rejected_by_email,
            reason=rejection.reason,
            rejected_at=rejection.rejected_at,
        )

    async def create_change_request(
        self,
        command: CreatePublicQuotationChangeRequestCommand,
    ) -> CreatePublicQuotationChangeRequestResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        token_hash = self.token_hasher.hash_token(command.token)
        access_token = await repository.get_access_token_with_quotation_for_update(
            token_hash
        )

        if access_token is None:
            raise PublicQuotationAccessTokenNotFoundError()

        if access_token.revoked_at is not None:
            raise PublicQuotationAccessTokenRevokedError()

        now = datetime.now(UTC)

        if access_token.expires_at <= now:
            raise PublicQuotationAccessTokenExpiredError()

        quotation = access_token.quotation

        if quotation.status != QuotationStatus.SENT:
            raise PublicQuotationNotChangeableError()

        if quotation.valid_until is not None and quotation.valid_until <= now:
            raise PublicQuotationValidityExpiredForChangeRequestError()

        version = quotation.current_version

        if version is None:
            raise PublicQuotationAccessTokenNotFoundError()

        change_request = QuotationChangeRequest(
            id=self.id_generator.generate(),
            quotation_id=quotation.id,
            quotation_version_id=version.id,
            requested_by_name=command.requested_by_name,
            requested_by_email=command.requested_by_email,
            message=command.message,
            status=ChangeRequestStatus.OPEN,
            ip_address=command.ip_address,
            user_agent=command.user_agent,
            created_at=now,
        )

        repository.create_change_request(change_request)

        access_token.last_accessed_at = now

        await self.uow.flush()

        return CreatePublicQuotationChangeRequestResult(
            change_request_id=change_request.id,
            quotation_id=quotation.id,
            quotation_number=quotation.quotation_number,
            quotation_version_id=version.id,
            requested_by_name=change_request.requested_by_name,
            requested_by_email=change_request.requested_by_email,
            message=change_request.message,
            status=change_request.status.value,
            created_at=change_request.created_at,
        )
