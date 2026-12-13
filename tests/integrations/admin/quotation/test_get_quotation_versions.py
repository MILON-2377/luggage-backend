import uuid

import pytest
from httpx import AsyncClient

from .conftest import QUOTATIONS_URL

pytestmark = pytest.mark.asyncio


def _quotation_url(quotation_id: uuid.UUID | str) -> str:
    return f"{QUOTATIONS_URL}/{quotation_id}"


def _versions_url(quotation_id: uuid.UUID | str) -> str:
    return f"{_quotation_url(quotation_id)}/versions"


async def _create_quotation(
    client: AsyncClient,
    quotation_payload,
) -> dict:
    response = await client.post(
        QUOTATIONS_URL,
        json=quotation_payload(),
    )
    assert response.status_code == 201, response.text
    return response.json()

async def _create_version(
    client: AsyncClient,
    quotation_id: uuid.UUID,
    product_name: str = "Travel Backpack",
) -> dict:
    payload = {
        "discount_amount": "10.00",
        "shipping_cost": "15.00",
        "tax_amount": "5.00",
        "currency": "USD",
        "payment_terms": "50% deposit, 50% before shipment",
        "delivery_terms": "FOB Guangzhou",
        "notes": "Quotation version test",
        "items": [
            {
                "product_name": product_name,
                "product_code": "BAG-001",
                "description": "Premium travel backpack",
                "quantity": 2,
                "unit_price": "100.00",
                "discount_amount": "5.00",
                "specifications": {"material": "Nylon"},
            }
        ],
    }

    response = await client.post(
        f"{_quotation_url(quotation_id)}/versions",
        json=payload,
    )
    assert response.status_code == 201, response.text
    return response.json()


class TestGetQuotationVersions:
    async def test_returns_all_versions(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
    ):
        quotation = await _create_quotation(client, quotation_payload)

        first = await _create_version(
            client,
            quotation["quotation_id"],
            product_name="Travel Backpack",
        )
        second = await _create_version(
            client,
            quotation["quotation_id"],
            product_name="Business Backpack",
        )

        response = await client.get(
            _versions_url(quotation["quotation_id"])
        )

        assert response.status_code == 200
        data = response.json()

        assert data["quotation_id"] == quotation["quotation_id"]
        assert data["total_items"] == 2
        assert len(data["versions"]) == 2

        # Versions are returned newest first.
        assert data["versions"][0]["version_id"] == second["version_id"]
        assert data["versions"][1]["version_id"] == first["version_id"]

    async def test_returns_version_details_and_items(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
    ):
        quotation = await _create_quotation(client, quotation_payload)

        created_version = await _create_version(
            client,
            quotation["quotation_id"],
        )

        response = await client.get(
            _versions_url(quotation["quotation_id"])
        )

        assert response.status_code == 200

        version = response.json()["versions"][0]

        assert version["version_id"] == created_version["version_id"]
        assert version["version_number"] == 1
        assert version["subtotal"] == "195.00"
        assert version["discount_amount"] == "10.00"
        assert version["shipping_cost"] == "15.00"
        assert version["tax_amount"] == "5.00"
        assert version["total_amount"] == "205.00"
        assert version["currency"] == "USD"
        assert version["payment_terms"] == "50% deposit, 50% before shipment"
        assert version["delivery_terms"] == "FOB Guangzhou"

        assert len(version["items"]) == 1
        assert version["items"][0]["product_name"] == "Travel Backpack"
        assert version["items"][0]["quantity"] == 2
        assert version["items"][0]["unit_price"] == "100.00"
        assert version["items"][0]["total_price"] == "195.00"
        assert version["items"][0]["specifications"] == {
            "material": "Nylon"
        }

    async def test_returns_empty_versions_for_draft_quotation(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
    ):
        quotation = await _create_quotation(client, quotation_payload)

        response = await client.get(
            _versions_url(quotation["quotation_id"])
        )

        assert response.status_code == 200
        data = response.json()

        assert data["versions"] == []
        assert data["total_items"] == 0

    async def test_returns_404_for_nonexistent_quotation(
        self,
        client: AsyncClient,
    ):
        response = await client.get(
            _versions_url(uuid.uuid4())
        )

        assert response.status_code == 404

    async def test_returns_404_for_deleted_quotation(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
    ):
        quotation = await _create_quotation(client, quotation_payload)

        delete_response = await client.delete(
            _quotation_url(quotation["quotation_id"])
        )
        assert delete_response.status_code == 204

        response = await client.get(
            _versions_url(quotation["quotation_id"])
        )

        assert response.status_code == 404

    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
    ):
        response = await anonymous_client.get(
            _versions_url(uuid.uuid4())
        )

        assert response.status_code == 401




    async def test_returns_versions_in_descending_version_number_order(
        self,
        client: AsyncClient,
        quotation_payload,
    ):
        quotation = await _create_quotation(client, quotation_payload)
        quotation_id = quotation["quotation_id"]

        first = await _create_version(client, quotation_id, "First Version")
        second = await _create_version(client, quotation_id, "Second Version")
        third = await _create_version(client, quotation_id, "Third Version")

        response = await client.get(_versions_url(quotation_id))

        assert response.status_code == 200, response.text

        versions = response.json()["versions"]

        assert [version["version_id"] for version in versions] == [
            third["version_id"],
            second["version_id"],
            first["version_id"],
        ]
        assert [version["version_number"] for version in versions] == [3, 2, 1]

    async def test_returns_all_version_item_fields(
        self,
        client: AsyncClient,
        quotation_payload,
    ):
        quotation = await _create_quotation(client, quotation_payload)
        quotation_id = quotation["quotation_id"]

        created_version = await _create_version(
            client,
            quotation_id,
            "Detailed Backpack",
        )

        response = await client.get(_versions_url(quotation_id))

        assert response.status_code == 200, response.text

        version = response.json()["versions"][0]
        item = version["items"][0]

        assert item["item_id"] is not None
        assert item["product_id"] is None
        assert item["product_variant_id"] is None
        assert item["product_name"] == "Detailed Backpack"
        assert item["product_code"] == "BAG-001"
        assert item["description"] == "Premium travel backpack"
        assert item["quantity"] == 2
        assert item["unit_price"] == "100.00"
        assert item["discount_amount"] == "5.00"
        assert item["total_price"] == "195.00"
        assert item["specifications"] == {"material": "Nylon"}

    async def test_does_not_return_versions_from_another_quotation(
        self,
        client: AsyncClient,
        quotation_payload,
    ):
        first_quotation = await _create_quotation(client, quotation_payload)
        second_quotation = await _create_quotation(client, quotation_payload)

        first_id = first_quotation["quotation_id"]
        second_id = second_quotation["quotation_id"]

        first_version = await _create_version(
            client,
            first_id,
            "First Quotation Product",
        )
        await _create_version(
            client,
            second_id,
            "Second Quotation Product",
        )

        response = await client.get(_versions_url(first_id))

        assert response.status_code == 200, response.text

        data = response.json()

        assert data["quotation_id"] == first_id
        assert data["total_items"] == 1
        assert len(data["versions"]) == 1
        assert data["versions"][0]["version_id"] == first_version["version_id"]
        assert (
            data["versions"][0]["items"][0]["product_name"]
            == "First Quotation Product"
        )