import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.quotation.models.quotation import Quotation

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


class TestDeleteQuotationSuccess:
    async def test_delete_draft_quotation(
        self,
        client: AsyncClient,
        inquiry,
        db_session: AsyncSession,
    ):
        data = await _create_quotation(client, inquiry)

        response = await client.delete(_url(data["quotation_id"]))

        assert response.status_code == 204
        assert response.content == b""

        quotation = await db_session.get(
            Quotation,
            uuid.UUID(data["quotation_id"]),
        )
        assert quotation is not None
        assert quotation.deleted_at is not None
        assert quotation.updated_by is not None

    async def test_deleted_quotation_is_not_retrievable(
        self,
        client: AsyncClient,
        inquiry,
    ):
        data = await _create_quotation(client, inquiry)

        response = await client.delete(_url(data["quotation_id"]))
        assert response.status_code == 204

        response = await client.get(_url(data["quotation_id"]))
        assert response.status_code == 404


class TestDeleteQuotationNotFound:
    async def test_delete_nonexistent_quotation(
        self,
        client: AsyncClient,
    ):
        response = await client.delete(_url(uuid.uuid4()))

        assert response.status_code == 404

    async def test_delete_already_deleted_quotation(
        self,
        client: AsyncClient,
        inquiry,
    ):
        data = await _create_quotation(client, inquiry)

        first_response = await client.delete(_url(data["quotation_id"]))
        assert first_response.status_code == 204

        second_response = await client.delete(_url(data["quotation_id"]))
        assert second_response.status_code == 404


class TestDeleteQuotationAuthentication:
    async def test_delete_requires_authentication(
        self,
        anonymous_client: AsyncClient,
        inquiry,
    ):
        response = await anonymous_client.delete(
            _url(uuid.uuid4()),
        )

        assert response.status_code in (401, 403)
