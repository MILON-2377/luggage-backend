import uuid
from collections.abc import AsyncGenerator, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
import pytest_asyncio
from argon2 import PasswordHasher
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient
from sqlalchemy import Boolean, DateTime, Enum, Integer, String, delete
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.modules.authentication.dependencies.current_admin import get_current_admin
from app.modules.authentication.enums import AdminUserStatus
from app.modules.authentication.models import AdminUser
from app.modules.inquiry.models.inquiry import Inquiry
from app.modules.quotation.models.quotation import Quotation

QUOTATIONS_URL = "/api/v1/admin/quotations"


def _fill_required(model: type, **values):
    for column in sa_inspect(model).columns:
        if column.key in values or column.nullable:
            continue
        if column.default is not None or column.server_default is not None:
            continue
        if column.foreign_keys:
            raise ValueError(f"{model.__name__}.{column.key} must be passed explicitly")
        column_type = column.type
        if isinstance(column_type, Enum):
            values[column.key] = (
                next(iter(column_type.enum_class))
                if column_type.enum_class
                else column_type.enums[0]
            )
        elif isinstance(column_type, String):
            values[column.key] = f"https://test/{uuid.uuid4().hex}"[
                : column_type.length or 255
            ]
        elif isinstance(column_type, Boolean):
            values[column.key] = False
        elif isinstance(column_type, Integer):
            values[column.key] = 1
        elif isinstance(column_type, DateTime):
            values[column.key] = datetime.now(UTC)
        else:
            raise TypeError(f"Cannot fill {model.__name__}.{column.key}")
    return model(**values)


@pytest_asyncio.fixture
async def admin(db_session: AsyncSession) -> AsyncGenerator[AdminUser, None]:
    now = datetime.now(UTC)

    instance = AdminUser(
        id=uuid.uuid4(),
        email=f"quotation-admin-{uuid.uuid4().hex[:12]}@example.com",
        password_hash=PasswordHasher().hash("CorrectPassword123!"),
        status=AdminUserStatus.ACTIVE,
        email_verified_at=now,
        password_changed_at=now,
        failed_login_attempts=0,
        locked_until=None,
    )

    db_session.add(instance)
    await db_session.commit()

    yield instance

    await db_session.rollback()
    await db_session.delete(instance)
    await db_session.commit()


@pytest_asyncio.fixture
async def client(admin: AdminUser) -> AsyncGenerator[AsyncClient, None]:
    app.dependency_overrides[get_current_admin] = lambda: admin

    try:
        async with LifespanManager(
            app,
            startup_timeout=30,
            shutdown_timeout=30,
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
            ) as test_client:
                yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def anonymous_client() -> AsyncGenerator[AsyncClient, None]:
    app.dependency_overrides.pop(get_current_admin, None)

    async with LifespanManager(
        app,
        startup_timeout=30,
        shutdown_timeout=30,
    ):
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as test_client:
            yield test_client


@pytest_asyncio.fixture
async def inquiry(db_session: AsyncSession) -> AsyncGenerator[Inquiry, None]:
    instance = Inquiry(
        id=uuid.uuid4(),
        inquiry_number=f"INQ-TEST-{uuid.uuid4().hex[:12].upper()}",
        customer_name="Test Customer",
        email=f"customer-{uuid.uuid4().hex[:8]}@example.com",
        message="I would like a quotation for 500 travel bags.",
    )
    inquiry_id = instance.id

    db_session.add(instance)
    await db_session.commit()

    yield instance

    await db_session.execute(
        delete(Quotation).where(Quotation.inquiry_id == inquiry_id),
    )
    await db_session.execute(delete(Inquiry).where(Inquiry.id == inquiry_id))
    await db_session.commit()

@pytest.fixture
def valid_until() -> datetime:
    return (datetime.now(UTC) + timedelta(days=30)).replace(microsecond=0)


@pytest.fixture
def quotation_payload(inquiry: Inquiry) -> Callable[..., dict[str, Any]]:
    def factory(**overrides: Any) -> dict[str, Any]:
        payload: dict[str, Any] = {"inquiry_id": str(inquiry.id)}
        payload.update(overrides)
        return payload

    return factory