from datetime import UTC, datetime

from app.core.config import Settings
from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.contracts.generators.id_generator import AbstractIDGenerator
from app.modules.quotation.contracts.repositories.quotation import (
    AbstractQuotationRepository,
)
from app.modules.quotation.dtos.quotation_expiry import QuotationExpiryResult
from app.modules.quotation.enums import (
    ActivityAction,
    ActivityActorType,
    QuotationStatus,
)
from app.modules.quotation.models.quotation_activity import QuotationActivity


class QuotationExpiryService:
    def __init__(
        self,
        uow: AbstractUnitOfWork,
        id_generator: AbstractIDGenerator,
        settings: Settings,
    ) -> None:
        self.uow = uow
        self.id_generator = id_generator
        self.settings = settings

    async def run(self) -> QuotationExpiryResult:
        repository = self.uow.get_repository(AbstractQuotationRepository)

        now = datetime.now(UTC)
        batch_size = self.settings.QUOTATION_EXPIRY_BATCH_SIZE
        expired_total = 0

        while True:
            quotations = await repository.list_expired_sent_for_update(
                now=now,
                limit=batch_size,
            )

            if not quotations:
                break

            for quotation in quotations:
                valid_until = quotation.valid_until

                quotation.status = QuotationStatus.EXPIRED

                repository.create_activity(
                    QuotationActivity(
                        id=self.id_generator.generate(),
                        quotation_id=quotation.id,
                        quotation_version_id=quotation.current_version_id,
                        action=ActivityAction.EXPIRED,
                        actor_type=ActivityActorType.SYSTEM,
                        metadata_={
                            "previous_status": QuotationStatus.SENT.value,
                            "new_status": QuotationStatus.EXPIRED.value,
                            "valid_until": (
                                valid_until.isoformat()
                                if valid_until is not None
                                else None
                            ),
                        },
                    )
                )

            await self.uow.commit()

            expired_total += len(quotations)

            if len(quotations) < batch_size:
                break

        return QuotationExpiryResult(expired=expired_total)