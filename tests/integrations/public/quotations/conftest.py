import uuid
from collections.abc import AsyncGenerator, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
import pytest_asyncio
from argon2 import PasswordHasher
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.modules.authentication.dependencies.current_admin import get_current_admin
from app.modules.authentication.enums import AdminUserStatus
from app.modules.authentication.models import AdminUser
from app.modules.inquiry.models.inquiry import Inquiry
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_acceptance import (
    QuotationAcceptance,
)
from app.modules.quotation.models.quotation_rejection import QuotationRejection

ADMIN_QUOTATIONS_URL = "/api/v1/admin/quotations"
PUBLIC_QUOTATIONS_URL = "/api/v1/public/quotations"


@pytest.fixture
def quotation_version_payload() -> dict[str, Any]:
    return {
        "discount_amount": "3.00",
        "shipping_cost": "2.00",
        "tax_amount": "1.00",
        "currency": "USD",
        "payment_terms": "50% deposit, 50% before shipment",
        "delivery_terms": "Delivery within 30 days",
        "notes": "Test quotation version",
        "items": [
            {
                "product_name": "Travel Bag",
                "product_code": "BAG-001",
                "description": "Premium travel bag",
                "quantity": 2,
                "unit_price": "10.00",
                "discount_amount": "2.00",
                "specifications": {"material": "Polyester"},
            }
        ],
    }


@pytest_asyncio.fixture
async def public_admin(
    db_session: AsyncSession,
) -> AsyncGenerator[AdminUser, None]:
    now = datetime.now(UTC)

    admin = AdminUser(
        id=uuid.uuid4(),
        email=f"public-quotation-{uuid.uuid4().hex[:12]}@example.com",
        password_hash=PasswordHasher().hash("CorrectPassword123!"),
        status=AdminUserStatus.ACTIVE,
        email_verified_at=now,
        password_changed_at=now,
        failed_login_attempts=0,
        locked_until=None,
    )

    db_session.add(admin)
    await db_session.commit()

    yield admin

    await db_session.rollback()
    await db_session.delete(admin)
    await db_session.commit()


@pytest_asyncio.fixture
async def admin_client(
    public_admin: AdminUser,
) -> AsyncGenerator[AsyncClient, None]:
    app.dependency_overrides[get_current_admin] = lambda: public_admin

    try:
        async with LifespanManager(
            app,
            startup_timeout=30,
            shutdown_timeout=30,
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
            ) as client:
                yield client
    finally:
        app.dependency_overrides.pop(get_current_admin, None)


@pytest_asyncio.fixture
async def public_client() -> AsyncGenerator[AsyncClient, None]:
    async with LifespanManager(
        app,
        startup_timeout=30,
        shutdown_timeout=30,
    ):
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            yield client


@pytest_asyncio.fixture
async def inquiry(
    db_session: AsyncSession,
) -> AsyncGenerator[Inquiry, None]:
    instance = Inquiry(
        id=uuid.uuid4(),
        inquiry_number=f"INQ-PUBLIC-{uuid.uuid4().hex[:12].upper()}",
        customer_name="Public Test Customer",
        email=f"public-customer-{uuid.uuid4().hex[:8]}@example.com",
        message="I would like a quotation for 500 travel bags.",
    )
    inquiry_id = instance.id

    db_session.add(instance)
    await db_session.commit()

    yield instance

    quotation_ids = select(Quotation.id).where(Quotation.inquiry_id == inquiry_id)

    await db_session.execute(
        delete(QuotationRejection).where(
            QuotationRejection.quotation_id.in_(quotation_ids),
        ),
    )

    await db_session.execute(
        delete(QuotationAcceptance).where(
            QuotationAcceptance.quotation_id.in_(quotation_ids),
        ),
    )
    await db_session.execute(
        delete(Quotation).where(Quotation.inquiry_id == inquiry_id),
    )
    await db_session.execute(
        delete(Inquiry).where(Inquiry.id == inquiry_id),
    )
    await db_session.commit()


@pytest.fixture
def quotation_payload(
    inquiry: Inquiry,
) -> Callable[..., dict[str, Any]]:
    def factory(**overrides: Any) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "inquiry_id": str(inquiry.id),
        }
        payload.update(overrides)
        return payload

    return factory


@pytest.fixture
def valid_until() -> datetime:
    return (datetime.now(UTC) + timedelta(days=30)).replace(microsecond=0)
