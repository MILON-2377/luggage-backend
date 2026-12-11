import uuid

import pytest
from httpx import AsyncClient

from .conftest import QUOTATIONS_URL

pytestmark = pytest.mark.asyncio


def _inquiry_quotations_url(inquiry_id: uuid.UUID | str) -> str:
    return f"/api/v1/admin/inquiries/{inquiry_id}/quotations"


async def _create_quotation(
    client: AsyncClient,
    inquiry_id: uuid.UUID,
    quotation_payload,
) -> dict:
    response = await client.post(
        QUOTATIONS_URL,
        json=quotation_payload(inquiry_id),
    )
    assert response.status_code == 201, response.text
    return response.json()


class TestGetInquiryQuotations:
    async def test_returns_empty_list(
        self,
        client: AsyncClient,
        inquiry,
    ):
        response = await client.get(_inquiry_quotations_url(inquiry.id))

        assert response.status_code == 200
        data = response.json()

        assert data["inquiry_id"] == str(inquiry.id)
        assert data["items"] == []
        assert data["total_items"] == 0

    async def test_returns_quotations_for_inquiry(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
    ):
        first = await _create_quotation(
            client,
            inquiry.id,
            quotation_payload,
        )
        second = await _create_quotation(
            client,
            inquiry.id,
            quotation_payload,
        )

        response = await client.get(_inquiry_quotations_url(inquiry.id))

        assert response.status_code == 200
        data = response.json()

        assert data["inquiry_id"] == str(inquiry.id)
        assert data["total_items"] == 2
        assert len(data["items"]) == 2

        quotation_ids = {item["quotation_id"] for item in data["items"]}
        assert first["quotation_id"] in quotation_ids
        assert second["quotation_id"] in quotation_ids

    async def test_returns_404_for_nonexistent_inquiry(
        self,
        client: AsyncClient,
    ):
        response = await client.get(_inquiry_quotations_url(uuid.uuid4()))

        assert response.status_code == 404

    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
        inquiry,
    ):
        response = await anonymous_client.get(_inquiry_quotations_url(inquiry.id))

        assert response.status_code == 401
