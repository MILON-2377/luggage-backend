import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_activity import QuotationActivity

from .conftest import QUOTATIONS_URL

pytestmark = pytest.mark.asyncio


def _url(quotation_id: uuid.UUID | str) -> str:
    return f"{QUOTATIONS_URL}/{quotation_id}"


async def _create_quotation(
    client: AsyncClient,
    inquiry,
) -> dict:
    response = await client.post(
        QUOTATIONS_URL,
        json={
            "inquiry_id": str(inquiry.id),
            "valid_until": "2099-12-31T23:59:59Z",
        },
    )
    assert response.status_code == 201
    return response.json()


async def _create_deleted_quotation(
    client: AsyncClient,
    inquiry,
) -> dict:
    data = await _create_quotation(client, inquiry)

    response = await client.delete(
        _url(data["quotation_id"]),
    )
    assert response.status_code == 204

    return data


class TestRestoreQuotationSuccess:
    async def test_restore_deleted_quotation(
        self,
        client: AsyncClient,
        inquiry,
        db_session: AsyncSession,
    ):
        data = await _create_deleted_quotation(client, inquiry)
        quotation_id = uuid.UUID(data["quotation_id"])

        response = await client.post(
            f"{_url(quotation_id)}/restore",
        )

        assert response.status_code == 200

        body = response.json()
        assert body["quotation_id"] == str(quotation_id)
        assert body["restored_at"] is not None

        quotation = await db_session.get(Quotation, quotation_id)
        assert quotation is not None
        assert quotation.deleted_at is None
        assert quotation.updated_by is not None

    async def test_restored_quotation_is_retrievable(
        self,
        client: AsyncClient,
        inquiry,
    ):
        data = await _create_deleted_quotation(client, inquiry)
        quotation_id = data["quotation_id"]

        response = await client.post(
            f"{_url(quotation_id)}/restore",
        )
        assert response.status_code == 200

        response = await client.get(_url(quotation_id))
        assert response.status_code == 200

    async def test_restore_records_activity(
        self,
        client: AsyncClient,
        inquiry,
        db_session: AsyncSession,
    ):
        data = await _create_deleted_quotation(client, inquiry)
        quotation_id = uuid.UUID(data["quotation_id"])

        response = await client.post(
            f"{_url(quotation_id)}/restore",
        )
        assert response.status_code == 200

        result = await db_session.execute(
            select(QuotationActivity).where(
                QuotationActivity.quotation_id == quotation_id,
                QuotationActivity.action == "restored",
            )
        )
        activity = result.scalar_one_or_none()

        assert activity is not None
        assert activity.actor_type in ("admin", "super_admin")
        assert activity.actor_admin_id is not None


class TestRestoreQuotationNotFound:
    async def test_restore_nonexistent_quotation(
        self,
        client: AsyncClient,
    ):
        response = await client.post(
            f"{_url(uuid.uuid4())}/restore",
        )

        assert response.status_code == 404


class TestRestoreQuotationAuthentication:
    async def test_restore_requires_authentication(
        self,
        anonymous_client: AsyncClient,
    ):
        response = await anonymous_client.post(
            f"{_url(uuid.uuid4())}/restore",
        )

        assert response.status_code in (401, 403)


class TestRestoreQuotationAlreadyActive:
    async def test_restore_active_quotation_is_idempotent(
        self,
        client: AsyncClient,
        inquiry,
        db_session: AsyncSession,
    ):
        data = await _create_quotation(client, inquiry)
        quotation_id = uuid.UUID(data["quotation_id"])

        response = await client.post(
            f"{_url(quotation_id)}/restore",
        )

        assert response.status_code == 200

        quotation = await db_session.get(Quotation, quotation_id)
        assert quotation is not None
        assert quotation.deleted_at is None

        result = await db_session.execute(
            select(QuotationActivity).where(
                QuotationActivity.quotation_id == quotation_id,
                QuotationActivity.action == "restored",
            )
        )
        assert result.scalar_one_or_none() is None

    async def test_restore_twice_does_not_duplicate_activity(
        self,
        client: AsyncClient,
        inquiry,
        db_session: AsyncSession,
    ):
        data = await _create_deleted_quotation(client, inquiry)
        quotation_id = uuid.UUID(data["quotation_id"])

        first_response = await client.post(
            f"{_url(quotation_id)}/restore",
        )
        assert first_response.status_code == 200

        second_response = await client.post(
            f"{_url(quotation_id)}/restore",
        )
        assert second_response.status_code == 200

        result = await db_session.execute(
            select(QuotationActivity).where(
                QuotationActivity.quotation_id == quotation_id,
                QuotationActivity.action == "restored",
            )
        )

        assert len(result.scalars().all()) == 1


class TestRestoreQuotationStatePreservation:
    async def test_restore_preserves_quotation_status(
        self,
        client: AsyncClient,
        inquiry,
        db_session: AsyncSession,
    ):
        data = await _create_deleted_quotation(client, inquiry)
        quotation_id = uuid.UUID(data["quotation_id"])

        quotation = await db_session.get(Quotation, quotation_id)
        assert quotation is not None
        original_status = quotation.status

        response = await client.post(
            f"{_url(quotation_id)}/restore",
        )

        assert response.status_code == 200

        await db_session.refresh(quotation)
        assert quotation.status == original_status

    async def test_restore_preserves_quotation_number(
        self,
        client: AsyncClient,
        inquiry,
        db_session: AsyncSession,
    ):
        data = await _create_deleted_quotation(client, inquiry)
        quotation_id = uuid.UUID(data["quotation_id"])

        quotation = await db_session.get(Quotation, quotation_id)
        assert quotation is not None
        original_number = quotation.quotation_number

        response = await client.post(
            f"{_url(quotation_id)}/restore",
        )

        assert response.status_code == 200

        await db_session.refresh(quotation)
        assert quotation.quotation_number == original_number
