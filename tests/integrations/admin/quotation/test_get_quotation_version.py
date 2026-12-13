import uuid

import pytest
from httpx import AsyncClient

from tests.integrations.admin.quotation.conftest import QUOTATIONS_URL


class TestGetQuotationVersion:
    async def test_get_quotation_version_success(
        self,
        client: AsyncClient,
        quotation,
    ):
        quotation_id = quotation.id

        version = await _create_version(client, quotation_id)

        response = await client.get(
            f"{QUOTATIONS_URL}/{quotation_id}/versions/{version['version_id']}"
        )

        assert response.status_code == 200

        data = response.json()

        assert data["quotation_id"] == str(quotation_id)
        assert data["version"]["version_id"] == version["version_id"]
        assert data["version"]["version_number"] == 1
        assert data["version"]["subtotal"] == "195.00"
        assert data["version"]["discount_amount"] == "10.00"
        assert data["version"]["shipping_cost"] == "15.00"
        assert data["version"]["tax_amount"] == "5.00"
        assert data["version"]["total_amount"] == "205.00"
        assert data["version"]["currency"] == "USD"
        assert len(data["version"]["items"]) == 1

        item = data["version"]["items"][0]

        assert item["product_name"] == "Travel Backpack"
        assert item["quantity"] == 2
        assert item["unit_price"] == "100.00"
        assert item["discount_amount"] == "5.00"
        assert item["total_price"] == "195.00"

    async def test_get_second_quotation_version_success(
        self,
        client: AsyncClient,
        quotation,
    ):
        quotation_id = quotation.id

        await _create_version(client, quotation_id)
        second_version = await _create_version(
            client,
            quotation_id,
            product_name="Business Backpack",
        )

        response = await client.get(
            f"{QUOTATIONS_URL}/{quotation_id}/versions/{second_version['version_id']}"
        )

        assert response.status_code == 200

        data = response.json()

        assert data["version"]["version_number"] == 2
        assert data["version"]["items"][0]["product_name"] == "Business Backpack"

    async def test_get_quotation_version_not_found(
        self,
        client: AsyncClient,
        quotation,
    ):
        response = await client.get(
            f"{QUOTATIONS_URL}/{quotation.id}/versions/{uuid.uuid4()}"
        )

        assert response.status_code == 404

    async def test_get_quotation_version_quotation_not_found(
        self,
        client: AsyncClient,
    ):
        response = await client.get(
            f"{QUOTATIONS_URL}/{uuid.uuid4()}/versions/{uuid.uuid4()}"
        )

        assert response.status_code == 404

    async def test_get_quotation_version_deleted_quotation(
        self,
        client: AsyncClient,
        quotation,
    ):
        quotation_id = quotation.id

        version = await _create_version(client, quotation_id)

        delete_response = await client.delete(f"{QUOTATIONS_URL}/{quotation_id}")
        assert delete_response.status_code == 204

        response = await client.get(
            f"{QUOTATIONS_URL}/{quotation_id}/versions/{version['version_id']}"
        )

        assert response.status_code == 404

    async def test_get_quotation_version_from_another_quotation(
        self,
        client: AsyncClient,
        quotation,
        inquiry,
    ):
        first_quotation_id = quotation.id

        version = await _create_version(client, first_quotation_id)

        second_quotation_response = await client.post(
            QUOTATIONS_URL,
            json={
                "inquiry_id": str(inquiry.id),
            },
        )

        assert second_quotation_response.status_code == 201
        second_quotation_id = second_quotation_response.json()["quotation_id"]

        response = await client.get(
            f"{QUOTATIONS_URL}/{second_quotation_id}/versions/{version['version_id']}"
        )

        assert response.status_code == 404

    async def test_get_quotation_version_unauthorized(
        self,
        anonymous_client: AsyncClient,
        quotation,
    ):
        response = await anonymous_client.get(
            f"{QUOTATIONS_URL}/{quotation.id}/versions/{uuid.uuid4()}"
        )

        assert response.status_code == 401


async def _create_version(
    client: AsyncClient,
    quotation_id: uuid.UUID,
    product_name: str = "Travel Backpack",
) -> dict:
    response = await client.post(
        f"{QUOTATIONS_URL}/{quotation_id}/versions",
        json={
            "currency": "USD",
            "discount_amount": "10.00",
            "shipping_cost": "15.00",
            "tax_amount": "5.00",
            "payment_terms": "30% deposit, 70% before shipment",
            "delivery_terms": "FOB Guangzhou",
            "notes": "Quotation version test",
            "items": [
                {
                    "product_name": product_name,
                    "quantity": 2,
                    "unit_price": "100.00",
                    "discount_amount": "5.00",
                }
            ],
        },
    )

    assert response.status_code == 201, response.text

    return response.json()
