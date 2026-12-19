import uuid
from datetime import UTC, datetime
from ipaddress import IPv4Address, IPv6Address, ip_address
from math import ceil

from app.core.config import Settings
from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.contracts.generators.id_generator import AbstractIDGenerator
from app.core.contracts.storage.media import AbstractMediaStorage
from app.core.enums.record_status import RecordStatus
from app.core.errors.base import InternalError
from app.modules.authentication.contracts.repositories.admin_user import (
    AbstractAdminUserRepository,
)
from app.modules.authentication.enums import AdminUserStatus
from app.modules.catalog.contracts.repositories.product import (
    AbstractProductRepository,
)
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_variant import ProductVariant
from app.modules.inquiry.contracts.repositories.inquiry import (
    AbstractInquiryRepository,
)
from app.modules.inquiry.contracts.services.inquiry import AbstractInquiryService
from app.modules.inquiry.dtos.inquiry import (
    AssignInquiryCommand,
    InquiryAttachmentDownloadResult,
    InquiryDetailAssignee,
    InquiryDetailAttachment,
    InquiryDetailItem,
    InquiryDetailResult,
    InquiryListItem,
    InquiryListResult,
    InquiryStatusCount,
    InquirySummaryResult,
    ListInquiriesQuery,
    UpdateInquiryStatusCommand,
)
from app.modules.inquiry.dtos.public_inquiry import (
    CreatePublicInquiryCommand,
    CreatePublicInquiryItemCommand,
    CreatePublicInquiryResult,
)
from app.modules.inquiry.enums import InquiryStatus
from app.modules.inquiry.errors.inquiry import (
    InquiryAssigneeNotActiveError,
    InquiryAssigneeNotFoundError,
    InquiryAttachmentFileNotFoundError,
    InquiryAttachmentNotFoundError,
    InquiryAttachmentNotReadyError,
    InquiryDuplicateAttachmentError,
    InquiryInvalidStatusTransitionError,
    InquiryItemProductNameRequiredError,
    InquiryItemProductNotFoundError,
    InquiryItemVariantMismatchError,
    InquiryItemVariantNotFoundError,
    InquiryNotDeletedError,
    InquiryNotFoundError,
)
from app.modules.inquiry.models.inquiry import Inquiry
from app.modules.inquiry.models.inquiry_attachment import InquiryAttachment
from app.modules.inquiry.models.inquiry_item import InquiryItem
from app.modules.inquiry.services.helpers import can_transition
from app.modules.inquiry.services.helpers.inquiry_number import (
    generate_inquiry_number,
)
from app.modules.media.contracts.repositories.media_asset import (
    AbstractMediaAssetRepository,
)
from app.modules.media.contracts.repositories.media_file import (
    AbstractMediaFileRepository,
)
from app.modules.media.contracts.repositories.media_storage_location import (
    AbstractMediaStorageLocationRepository,
)
from app.modules.media.enums import MediaFileRole, MediaStatus
from app.modules.media.errors.media import (
    MediaAssetNotFoundError,
    MediaAssetNotReadyError,
    MediaFileNotFoundError,
    MediaStorageLocationNotFoundError,
)

INQUIRY_NUMBER_MAX_ATTEMPTS = 5
ATTACHMENT_FALLBACK_FILE_NAME = "attachment"


def _parse_ip_address(value: str | None) -> IPv4Address | IPv6Address | None:
    if value is None:
        return None
    try:
        return ip_address(value.strip())
    except ValueError:
        return None


class InquiryService(AbstractInquiryService):
    def __init__(
        self,
        uow: AbstractUnitOfWork,
        id_generator: AbstractIDGenerator,
        storage: AbstractMediaStorage,
        settings: Settings,
    ) -> None:
        self.uow = uow
        self.id_generator = id_generator
        self.storage = storage
        self.settings = settings

    async def list_inquiries(
        self,
        query: ListInquiriesQuery,
    ) -> InquiryListResult:
        inquiry_repository = self.uow.get_repository(
            AbstractInquiryRepository,
        )

        rows, total_items = await inquiry_repository.get_admin_page(query)

        items = tuple(
            InquiryListItem(
                inquiry_id=row.inquiry.id,
                inquiry_number=row.inquiry.inquiry_number,
                customer_name=row.inquiry.customer_name,
                company_name=row.inquiry.company_name,
                email=row.inquiry.email,
                country=row.inquiry.country,
                subject=row.inquiry.subject,
                status=row.inquiry.status.value,
                source=row.inquiry.source.value,
                assigned_to=row.inquiry.assigned_to,
                item_count=row.item_count,
                attachment_count=row.attachment_count,
                created_at=row.inquiry.created_at,
            )
            for row in rows
        )

        total_pages = ceil(total_items / query.page_size) if total_items else 0

        return InquiryListResult(
            items=items,
            page=query.page,
            page_size=query.page_size,
            total_items=total_items,
            total_pages=total_pages,
            has_previous=query.page > 1,
            has_next=query.page < total_pages,
        )

    async def get_by_id(
        self,
        inquiry_id: uuid.UUID,
    ) -> InquiryDetailResult:
        inquiry_repository = self.uow.get_repository(
            AbstractInquiryRepository,
        )

        inquiry = await inquiry_repository.get_admin_detail(inquiry_id)
        if inquiry is None:
            raise InquiryNotFoundError(inquiry_id)

        assignee = (
            InquiryDetailAssignee(
                admin_id=inquiry.assignee.id,
                email=inquiry.assignee.email,
            )
            if inquiry.assignee is not None
            else None
        )

        items = tuple(
            InquiryDetailItem(
                id=item.id,
                product_id=item.product_id,
                product_variant_id=item.product_variant_id,
                product_name=item.product_name,
                product_code=item.product_code,
                quantity=item.quantity,
                target_price=item.target_price,
                currency=item.currency,
                specifications=item.specifications,
                created_at=item.created_at,
            )
            for item in sorted(
                inquiry.items,
                key=lambda item: (item.created_at, str(item.id)),
            )
        )

        attachments = tuple(
            InquiryDetailAttachment(
                id=attachment.id,
                media_asset_id=attachment.media_asset_id,
                file_name=attachment.file_name,
                created_at=attachment.created_at,
            )
            for attachment in sorted(
                inquiry.attachments,
                key=lambda attachment: (attachment.created_at, str(attachment.id)),
            )
        )

        return InquiryDetailResult(
            inquiry_id=inquiry.id,
            inquiry_number=inquiry.inquiry_number,
            customer_name=inquiry.customer_name,
            company_name=inquiry.company_name,
            email=inquiry.email,
            phone=inquiry.phone,
            country=inquiry.country,
            subject=inquiry.subject,
            message=inquiry.message,
            status=inquiry.status.value,
            source=inquiry.source.value,
            assignee=assignee,
            ip_address=(
                str(inquiry.ip_address) if inquiry.ip_address is not None else None
            ),
            user_agent=inquiry.user_agent,
            created_at=inquiry.created_at,
            updated_at=inquiry.updated_at,
            items=items,
            attachments=attachments,
        )

    async def get_attachment_download(
        self,
        inquiry_id: uuid.UUID,
        attachment_id: uuid.UUID,
    ) -> InquiryAttachmentDownloadResult:
        inquiry_repository = self.uow.get_repository(
            AbstractInquiryRepository,
        )
        asset_repository = self.uow.get_repository(
            AbstractMediaAssetRepository,
        )
        file_repository = self.uow.get_repository(
            AbstractMediaFileRepository,
        )
        location_repository = self.uow.get_repository(
            AbstractMediaStorageLocationRepository,
        )

        attachment = await inquiry_repository.get_attachment(
            inquiry_id,
            attachment_id,
        )
        if attachment is None:
            raise InquiryAttachmentFileNotFoundError(attachment_id)

        asset = await asset_repository.get_by_id(attachment.media_asset_id)
        if asset is None:
            raise MediaAssetNotFoundError(attachment.media_asset_id)

        if asset.status != MediaStatus.READY:
            raise MediaAssetNotReadyError(
                media_asset_id=asset.id,
                status=asset.status,
            )

        media_file = await file_repository.get_by_asset_and_role(
            asset.id,
            MediaFileRole.ORIGINAL,
        )
        if media_file is None:
            raise MediaFileNotFoundError(asset.id)

        location = await location_repository.get_primary_by_file_id(media_file.id)
        if location is None:
            raise MediaStorageLocationNotFoundError(asset.id)

        url = await self.storage.create_signed_download_url(
            public_id=location.storage_key,
            media_type=asset.media_type,
            expires_in=self.settings.MEDIA_DOWNLOAD_EXPIRES_SECONDS,
        )

        return InquiryAttachmentDownloadResult(url=url)

    async def update_status(
        self,
        command: UpdateInquiryStatusCommand,
    ) -> InquiryDetailResult:
        inquiry_repository = self.uow.get_repository(
            AbstractInquiryRepository,
        )

        inquiry = await inquiry_repository.get_by_id_for_update(
            command.inquiry_id,
        )
        if inquiry is None:
            raise InquiryNotFoundError(command.inquiry_id)

        if not can_transition(inquiry.status, command.status):
            raise InquiryInvalidStatusTransitionError(
                current_status=inquiry.status.value,
                requested_status=command.status.value,
            )

        inquiry.status = command.status
        inquiry.updated_at = datetime.now(UTC)

        await self.uow.flush()

        return await self.get_by_id(inquiry.id)

    async def assign(
        self,
        command: AssignInquiryCommand,
    ) -> InquiryDetailResult:
        inquiry_repository = self.uow.get_repository(
            AbstractInquiryRepository,
        )
        admin_user_repository = self.uow.get_repository(
            AbstractAdminUserRepository,
        )

        inquiry = await inquiry_repository.get_by_id_for_update(
            command.inquiry_id,
        )
        if inquiry is None:
            raise InquiryNotFoundError(command.inquiry_id)

        if inquiry.assigned_to == command.assigned_to:
            return await self.get_by_id(inquiry.id)

        if command.assigned_to is not None:
            admin_user = await admin_user_repository.get_by_id(
                command.assigned_to,
            )
            if admin_user is None or admin_user.deleted_at is not None:
                raise InquiryAssigneeNotFoundError(command.assigned_to)

            if admin_user.status != AdminUserStatus.ACTIVE:
                raise InquiryAssigneeNotActiveError(command.assigned_to)

        inquiry.assigned_to = command.assigned_to
        inquiry.updated_at = datetime.now(UTC)

        await self.uow.flush()

        return await self.get_by_id(inquiry.id)

    async def delete(
        self,
        inquiry_id: uuid.UUID,
    ) -> None:
        inquiry_repository = self.uow.get_repository(
            AbstractInquiryRepository,
        )

        inquiry = await inquiry_repository.get_by_id_for_update(inquiry_id)
        if inquiry is None:
            raise InquiryNotFoundError(inquiry_id)

        now = datetime.now(UTC)

        inquiry.deleted_at = now
        inquiry.updated_at = now

        await self.uow.flush()

    async def restore(
        self,
        inquiry_id: uuid.UUID,
    ) -> InquiryDetailResult:
        inquiry_repository = self.uow.get_repository(
            AbstractInquiryRepository,
        )

        inquiry = await inquiry_repository.get_by_id_for_update_including_deleted(
            inquiry_id,
        )
        if inquiry is None:
            raise InquiryNotFoundError(inquiry_id)

        if inquiry.deleted_at is None:
            raise InquiryNotDeletedError(inquiry_id)

        inquiry.deleted_at = None
        inquiry.updated_at = datetime.now(UTC)

        await self.uow.flush()

        return await self.get_by_id(inquiry.id)

    async def get_summary(self) -> InquirySummaryResult:
        inquiry_repository = self.uow.get_repository(
            AbstractInquiryRepository,
        )

        counts = await inquiry_repository.get_status_counts()

        status_counts = tuple(
            InquiryStatusCount(
                status=status,
                count=counts.get(status, 0),
            )
            for status in InquiryStatus
        )

        return InquirySummaryResult(
            total=sum(item.count for item in status_counts),
            status_counts=status_counts,
        )

    async def create_public_inquiry(
        self,
        command: CreatePublicInquiryCommand,
    ) -> CreatePublicInquiryResult:
        inquiry_repository = self.uow.get_repository(
            AbstractInquiryRepository,
        )
        product_repository = self.uow.get_repository(
            AbstractProductRepository,
        )
        media_asset_repository = self.uow.get_repository(
            AbstractMediaAssetRepository,
        )

        items = await self._build_public_inquiry_items(
            product_repository,
            command.items,
        )
        attachments = await self._build_public_inquiry_attachments(
            media_asset_repository,
            command.attachment_ids,
        )
        inquiry_number = await self._generate_unique_inquiry_number(
            inquiry_repository,
        )

        inquiry = Inquiry(
            id=self.id_generator.generate(),
            inquiry_number=inquiry_number,
            customer_name=command.customer_name,
            company_name=command.company_name,
            email=command.email,
            phone=command.phone,
            country=command.country,
            subject=command.subject,
            message=command.message,
            source=command.source,
            status=InquiryStatus.NEW,
            ip_address=_parse_ip_address(command.ip_address),
            user_agent=command.user_agent,
            items=items,
            attachments=attachments,
        )

        inquiry_repository.create(inquiry)

        await self.uow.flush()

        return CreatePublicInquiryResult(
            inquiry_id=inquiry.id,
            inquiry_number=inquiry.inquiry_number,
        )

    async def _build_public_inquiry_items(
        self,
        product_repository: AbstractProductRepository,
        items: tuple[CreatePublicInquiryItemCommand, ...],
    ) -> list[InquiryItem]:
        products: dict[uuid.UUID, Product] = {}
        variants_by_product: dict[uuid.UUID, dict[uuid.UUID, ProductVariant]] = {}
        built: list[InquiryItem] = []

        for item in items:
            product_name = (item.product_name or "").strip()
            product_code: str | None = None

            if item.product_id is not None:
                product = products.get(item.product_id)
                if product is None:
                    product = await product_repository.get_by_id(item.product_id)
                    if (
                        product is None
                        or product.deleted_at is not None
                        or product.status != RecordStatus.PUBLISHED
                    ):
                        raise InquiryItemProductNotFoundError(item.product_id)
                    products[item.product_id] = product

                product_name = product.name
                product_code = product.product_code

                if item.product_variant_id is not None:
                    variants = variants_by_product.get(product.id)
                    if variants is None:
                        active_variants = await product_repository.get_active_variants(
                            product.id,
                        )
                        variants = {variant.id: variant for variant in active_variants}
                        variants_by_product[product.id] = variants

                    variant = variants.get(item.product_variant_id)
                    if variant is None:
                        raise InquiryItemVariantMismatchError(
                            item.product_variant_id,
                            product.id,
                        )
                    if variant.status == RecordStatus.ARCHIVED:
                        raise InquiryItemVariantNotFoundError(
                            item.product_variant_id,
                        )
            elif not product_name:
                raise InquiryItemProductNameRequiredError()

            built.append(
                InquiryItem(
                    id=self.id_generator.generate(),
                    product_id=item.product_id,
                    product_variant_id=item.product_variant_id,
                    product_name=product_name,
                    product_code=product_code,
                    quantity=item.quantity,
                    target_price=item.target_price,
                    currency=item.currency,
                    specifications=item.specifications,
                )
            )

        return built

    async def _build_public_inquiry_attachments(
        self,
        media_asset_repository: AbstractMediaAssetRepository,
        attachment_ids: tuple[uuid.UUID, ...],
    ) -> list[InquiryAttachment]:
        if not attachment_ids:
            return []

        if len(set(attachment_ids)) != len(attachment_ids):
            raise InquiryDuplicateAttachmentError()

        assets = await media_asset_repository.get_by_ids(list(attachment_ids))
        assets_by_id = {asset.id: asset for asset in assets}

        attachments: list[InquiryAttachment] = []
        for media_asset_id in attachment_ids:
            asset = assets_by_id.get(media_asset_id)

            if asset is None or asset.uploaded_by is not None:
                raise InquiryAttachmentNotFoundError(media_asset_id)

            if asset.status != MediaStatus.READY:
                raise InquiryAttachmentNotReadyError(media_asset_id)

            file_name = (asset.original_filename or "").strip()[:255]

            attachments.append(
                InquiryAttachment(
                    id=self.id_generator.generate(),
                    media_asset_id=asset.id,
                    file_name=file_name or ATTACHMENT_FALLBACK_FILE_NAME,
                )
            )

        return attachments

    @staticmethod
    async def _generate_unique_inquiry_number(
        inquiry_repository: AbstractInquiryRepository,
    ) -> str:
        for _ in range(INQUIRY_NUMBER_MAX_ATTEMPTS):
            inquiry_number = generate_inquiry_number()
            if not await inquiry_repository.inquiry_number_exists(inquiry_number):
                return inquiry_number

        raise InternalError("Could not generate a unique inquiry number.")
