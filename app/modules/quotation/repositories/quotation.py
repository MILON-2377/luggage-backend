import uuid
from datetime import datetime, timedelta

from sqlalchemy import Sequence, exists, func, or_, select, update
from sqlalchemy.orm import contains_eager, joinedload, selectinload

from app.core.database.repositories.base import BaseRepository
from app.modules.inquiry.models.inquiry import Inquiry
from app.modules.quotation.contracts.repositories.quotation import (
    AbstractQuotationRepository,
)
from app.modules.quotation.dtos.quotation import (
    QuotationListFilters,
    QuotationSortBy,
    SortOrder,
)
from app.modules.quotation.enums import QuotationStatus
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_acceptance import (
    QuotationAcceptance,
)
from app.modules.quotation.models.quotation_access_token import (
    QuotationAccessToken,
)
from app.modules.quotation.models.quotation_activity import QuotationActivity
from app.modules.quotation.models.quotation_change_request import (
    QuotationChangeRequest,
)
from app.modules.quotation.models.quotation_rejection import QuotationRejection
from app.modules.quotation.models.quotation_version import QuotationVersion

QUOTATION_NUMBER_SEQUENCE = Sequence("quotation_number_seq")


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class QuotationRepository(
    BaseRepository[Quotation],
    AbstractQuotationRepository,
):
    def create(self, quotation: Quotation) -> None:
        self.session.add(quotation)

    def create_acceptance(
        self,
        acceptance: QuotationAcceptance,
    ) -> None:
        self.session.add(acceptance)

    def create_rejection(
        self,
        rejection: QuotationRejection,
    ) -> None:
        self.session.add(rejection)

    def create_change_request(
        self,
        change_request: QuotationChangeRequest,
    ) -> None:
        self.session.add(change_request)

    async def get_next_quotation_sequence(self) -> int:
        result = await self.session.execute(
            select(QUOTATION_NUMBER_SEQUENCE.next_value()),
        )
        return int(result.scalar_one())

    async def inquiry_exists(self, inquiry_id: uuid.UUID) -> bool:
        statement = select(
            exists().where(
                Inquiry.id == inquiry_id,
                Inquiry.deleted_at.is_(None),
            )
        )
        result = await self.session.execute(statement)
        return bool(result.scalar_one())

    async def get_by_id_with_details(self, quotation_id: uuid.UUID) -> Quotation | None:
        statement = (
            select(Quotation)
            .options(
                selectinload(Quotation.inquiry),
                selectinload(Quotation.current_version).selectinload(
                    QuotationVersion.items
                ),
            )
            .where(Quotation.id == quotation_id, Quotation.deleted_at.is_(None))
        )

        result = await self.session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_id_for_update(
        self,
        quotation_id: uuid.UUID,
    ) -> Quotation | None:
        statement = (
            select(Quotation)
            .options(selectinload(Quotation.inquiry))
            .where(
                Quotation.id == quotation_id,
                Quotation.deleted_at.is_(None),
            )
            .with_for_update()
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_next_version_number(
        self,
        quotation_id: uuid.UUID,
    ) -> int:
        statement = select(
            func.coalesce(func.max(QuotationVersion.version_number), 0) + 1
        ).where(QuotationVersion.quotation_id == quotation_id)

        result = await self.session.execute(statement)
        return int(result.scalar_one())

    def create_version(self, version: QuotationVersion) -> None:
        self.session.add(version)

    async def get_current_version_for_update(
        self,
        quotation_id: uuid.UUID,
    ) -> QuotationVersion | None:
        statement = (
            select(QuotationVersion)
            .join(
                Quotation,
                Quotation.current_version_id == QuotationVersion.id,
            )
            .options(
                selectinload(QuotationVersion.items),
            )
            .where(
                Quotation.id == quotation_id,
                Quotation.deleted_at.is_(None),
            )
            .with_for_update(of=QuotationVersion)
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    def create_access_token(
        self,
        access_token: QuotationAccessToken,
    ) -> None:
        self.session.add(access_token)

    def create_activity(
        self,
        activity: QuotationActivity,
    ) -> None:
        self.session.add(activity)

    async def revoke_active_access_tokens(
        self,
        quotation_id: uuid.UUID,
        revoked_at: datetime,
    ) -> int:
        statement = (
            update(QuotationAccessToken)
            .where(
                QuotationAccessToken.quotation_id == quotation_id,
                QuotationAccessToken.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )

        result = await self.session.execute(statement)
        return int(result.rowcount or 0)

    async def get_quotation_page(
        self,
        offset: int,
        limit: int,
        filters: QuotationListFilters,
        sort_by: QuotationSortBy,
        sort_order: SortOrder,
    ) -> tuple[list[Quotation], int]:
        conditions = self._build_list_conditions(filters)

        count_statement = (
            select(func.count())
            .select_from(Quotation)
            .join(Inquiry, Inquiry.id == Quotation.inquiry_id)
            .where(*conditions)
        )
        total_items = (await self.session.execute(count_statement)).scalar_one()

        if total_items == 0:
            return [], 0

        sort_columns = {
            "created_at": Quotation.created_at,
            "valid_until": Quotation.valid_until,
            "quotation_number": Quotation.quotation_number,
        }
        column = sort_columns[sort_by]
        ordering = column.asc() if sort_order == "asc" else column.desc()
        if sort_by == "valid_until":
            ordering = ordering.nulls_last()

        statement = (
            select(Quotation)
            .join(Quotation.inquiry)
            .options(
                contains_eager(Quotation.inquiry),
                joinedload(Quotation.current_version),
            )
            .where(*conditions)
            .order_by(ordering, Quotation.id.asc())
            .offset(offset)
            .limit(limit)
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all()), total_items

    @staticmethod
    def _build_list_conditions(filters: QuotationListFilters) -> list:
        conditions: list = []

        if not filters.include_deleted:
            conditions.append(Quotation.deleted_at.is_(None))

        if filters.status is not None:
            conditions.append(Quotation.status == filters.status)

        if filters.inquiry_id is not None:
            conditions.append(Quotation.inquiry_id == filters.inquiry_id)

        if filters.created_from is not None:
            conditions.append(Quotation.created_at >= filters.created_from)

        if filters.created_to is not None:
            conditions.append(Quotation.created_at <= filters.created_to)

        if filters.expiring_between is not None:
            start, end = filters.expiring_between
            conditions.extend(
                [
                    Quotation.status == QuotationStatus.SENT,
                    Quotation.valid_until.is_not(None),
                    Quotation.valid_until >= start,
                    Quotation.valid_until <= end,
                ]
            )

        if filters.search:
            pattern = f"%{_escape_like(filters.search)}%"
            conditions.append(
                or_(
                    Quotation.quotation_number.ilike(pattern, escape="\\"),
                    Inquiry.inquiry_number.ilike(pattern, escape="\\"),
                    Inquiry.customer_name.ilike(pattern, escape="\\"),
                    Inquiry.company_name.ilike(pattern, escape="\\"),
                    Inquiry.email.ilike(pattern, escape="\\"),
                )
            )

        return conditions

    async def get_quotation_stats(
        self,
        now: datetime,
        expiring_before: datetime,
    ) -> tuple[dict[QuotationStatus, int], int]:
        status_statement = (
            select(Quotation.status, func.count())
            .where(Quotation.deleted_at.is_(None))
            .group_by(Quotation.status)
        )

        status_result = await self.session.execute(status_statement)

        status_counts = {status: int(count) for status, count in status_result.all()}

        expiring_statement = (
            select(func.count())
            .select_from(Quotation)
            .where(
                Quotation.deleted_at.is_(None),
                Quotation.status == QuotationStatus.SENT,
                Quotation.valid_until >= now,
                Quotation.valid_until <= expiring_before,
            )
        )

        expiring_result = await self.session.execute(expiring_statement)

        return status_counts, int(expiring_result.scalar_one())

    async def soft_delete(
        self,
        quotation: Quotation,
        deleted_at: datetime,
    ) -> None:
        quotation.deleted_at = deleted_at

    async def get_by_id_for_update_including_deleted(
        self,
        quotation_id: uuid.UUID,
    ) -> Quotation | None:
        statement = (
            select(Quotation).where(Quotation.id == quotation_id).with_for_update()
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_inquiry_id(
        self,
        inquiry_id: uuid.UUID,
    ) -> list[Quotation]:
        statement = (
            select(Quotation)
            .where(
                Quotation.inquiry_id == inquiry_id,
                Quotation.deleted_at.is_(None),
            )
            .options(
                selectinload(Quotation.current_version),
            )
            .order_by(Quotation.created_at.desc())
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_versions(
        self,
        quotation_id: uuid.UUID,
    ) -> list[QuotationVersion]:
        statement = (
            select(QuotationVersion)
            .where(QuotationVersion.quotation_id == quotation_id)
            .options(selectinload(QuotationVersion.items))
            .order_by(QuotationVersion.version_number.desc())
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def quotation_exists(self, quotation_id: uuid.UUID) -> bool:
        statement = select(
            exists().where(
                Quotation.id == quotation_id,
                Quotation.deleted_at.is_(None),
            )
        )
        result = await self.session.execute(statement)
        return bool(result.scalar_one())

    async def get_version_by_id(
        self,
        quotation_id: uuid.UUID,
        version_id: uuid.UUID,
    ) -> QuotationVersion | None:
        statement = (
            select(QuotationVersion)
            .join(
                Quotation,
                Quotation.id == QuotationVersion.quotation_id,
            )
            .where(
                Quotation.id == quotation_id,
                Quotation.deleted_at.is_(None),
                QuotationVersion.id == version_id,
            )
            .options(selectinload(QuotationVersion.items))
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def extend_access_tokens_expiry(
        self,
        quotation_id: uuid.UUID,
        previous_valid_until: datetime | None,
        new_valid_until: datetime,
        token_ttl_days: int,
    ) -> int:
        if previous_valid_until is None:
            return 0

        statement = (
            update(QuotationAccessToken)
            .where(
                QuotationAccessToken.quotation_id == quotation_id,
                QuotationAccessToken.revoked_at.is_(None),
                QuotationAccessToken.expires_at == previous_valid_until,
            )
            .values(
                expires_at=func.least(
                    QuotationAccessToken.created_at + timedelta(days=token_ttl_days),
                    new_valid_until,
                ),
            )
        )

        result = await self.session.execute(statement)
        return result.rowcount or 0

    async def get_access_tokens(
        self,
        quotation_id: uuid.UUID,
    ) -> list[QuotationAccessToken]:
        statement = (
            select(QuotationAccessToken)
            .where(
                QuotationAccessToken.quotation_id == quotation_id,
            )
            .order_by(QuotationAccessToken.created_at.desc())
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def revoke_access_token(
        self,
        quotation_id: uuid.UUID,
        token_id: uuid.UUID,
        revoked_at: datetime,
    ) -> bool:
        statement = (
            update(QuotationAccessToken)
            .where(
                QuotationAccessToken.id == token_id,
                QuotationAccessToken.quotation_id == quotation_id,
                QuotationAccessToken.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
            .returning(QuotationAccessToken.id)
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none() is not None

    async def get_activities(
        self,
        quotation_id: uuid.UUID,
    ) -> list[QuotationActivity]:
        statement = (
            select(QuotationActivity)
            .where(
                QuotationActivity.quotation_id == quotation_id,
            )
            .order_by(
                QuotationActivity.created_at.desc(),
                QuotationActivity.id.desc(),
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_access_token_with_quotation(
        self,
        token_hash: str,
    ) -> QuotationAccessToken | None:
        statement = (
            select(QuotationAccessToken)
            .join(QuotationAccessToken.quotation)
            .where(
                QuotationAccessToken.token_hash == token_hash,
                Quotation.deleted_at.is_(None),
            )
            .options(
                selectinload(QuotationAccessToken.quotation).options(
                    selectinload(Quotation.inquiry),
                    selectinload(Quotation.current_version).selectinload(
                        QuotationVersion.items
                    ),
                )
            )
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_access_token_with_quotation_for_update(
        self,
        token_hash: str,
    ) -> QuotationAccessToken | None:
        statement = (
            select(QuotationAccessToken)
            .join(QuotationAccessToken.quotation)
            .where(
                QuotationAccessToken.token_hash == token_hash,
                Quotation.deleted_at.is_(None),
            )
            .options(
                selectinload(QuotationAccessToken.quotation).options(
                    selectinload(Quotation.inquiry),
                    selectinload(Quotation.current_version).selectinload(
                        QuotationVersion.items
                    ),
                )
            )
            .with_for_update(of=Quotation)
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_change_requests(
        self,
        quotation_id: uuid.UUID,
    ) -> list[QuotationChangeRequest]:
        statement = (
            select(QuotationChangeRequest)
            .where(
                QuotationChangeRequest.quotation_id == quotation_id,
            )
            .order_by(
                QuotationChangeRequest.created_at.desc(),
                QuotationChangeRequest.id.desc(),
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_change_request_for_update(
        self,
        quotation_id: uuid.UUID,
        change_request_id: uuid.UUID,
    ) -> QuotationChangeRequest | None:
        statement = (
            select(QuotationChangeRequest)
            .where(
                QuotationChangeRequest.id == change_request_id,
                QuotationChangeRequest.quotation_id == quotation_id,
            )
            .with_for_update()
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_inquiry_for_update(
        self,
        inquiry_id: uuid.UUID,
    ) -> Inquiry | None:
        statement = (
            select(Inquiry)
            .where(
                Inquiry.id == inquiry_id,
                Inquiry.deleted_at.is_(None),
            )
            .options(selectinload(Inquiry.items))
            .with_for_update(of=Inquiry)
            .execution_options(populate_existing=True)
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def draft_exists_for_inquiry(
        self,
        inquiry_id: uuid.UUID,
    ) -> bool:
        statement = select(
            exists().where(
                Quotation.inquiry_id == inquiry_id,
                Quotation.status == QuotationStatus.DRAFT,
                Quotation.deleted_at.is_(None),
            )
        )

        result = await self.session.execute(statement)
        return bool(result.scalar_one())

    async def list_expired_sent_for_update(
        self,
        now: datetime,
        limit: int,
    ) -> list[Quotation]:
        statement = (
            select(Quotation)
            .where(
                Quotation.deleted_at.is_(None),
                Quotation.status == QuotationStatus.SENT,
                Quotation.valid_until.is_not(None),
                Quotation.valid_until <= now,
            )
            .order_by(Quotation.valid_until.asc(), Quotation.id.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())
