import uuid

import pytest
from httpx import AsyncClient

from .conftest import QUOTATIONS_URL

pytestmark = pytest.mark.asyncio


class TestGetQuotationActivities:
    async def _create_quotation(
        self,
        client: AsyncClient,
        inquiry_id: uuid.UUID,
    ) -> uuid.UUID:
        response = await client.post(
            QUOTATIONS_URL,
            json={
                "inquiry_id": str(inquiry_id),
                "valid_until": "2099-12-31T23:59:59Z",
            },
        )

        assert response.status_code == 201
        return uuid.UUID(response.json()["quotation_id"])

    async def test_get_quotation_activities_success(
        self,
        client: AsyncClient,
        inquiry,
    ):
        quotation_id = await self._create_quotation(client, inquiry.id)

        response = await client.get(f"{QUOTATIONS_URL}/{quotation_id}/activity")

        assert response.status_code == 200

        data = response.json()

        assert data["quotation_id"] == str(quotation_id)
        assert isinstance(data["items"], list)
        assert data["total_items"] == len(data["items"])

        for item in data["items"]:
            assert {
                "activity_id",
                "action",
                "actor_type",
                "actor_admin_id",
                "metadata",
                "created_at",
            }.issubset(item.keys())

    async def test_get_quotation_activities_not_found(
        self,
        client: AsyncClient,
    ):
        quotation_id = uuid.uuid4()

        response = await client.get(f"{QUOTATIONS_URL}/{quotation_id}/activity")

        assert response.status_code == 404

    async def test_get_quotation_activities_unauthorized(
        self,
        anonymous_client: AsyncClient,
        inquiry,
    ):
        response = await anonymous_client.get(
            f"{QUOTATIONS_URL}/{uuid.uuid4()}/activity"
        )

        assert response.status_code == 401

    async def test_get_quotation_activities_invalid_id(
        self,
        client: AsyncClient,
    ):
        response = await client.get(f"{QUOTATIONS_URL}/invalid-uuid/activity")

        assert response.status_code == 422
