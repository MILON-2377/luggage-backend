import uuid
from decimal import Decimal
from ipaddress import ip_address

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.authentication.models import AdminUser
from app.modules.inquiry.models.inquiry_item import InquiryItem

from .conftest import (
    INQUIRIES_URL,
    AttachmentsFactory,
    InquiryFactory,
    ItemsFactory,
    utc,
)

pytestmark = pytest.mark.asyncio

DETAIL_FIELDS = {
    "inquiry_id",
    "inquiry_number",
    "customer_name",
    "company_name",
    "email",
    "phone",
    "country",
    "subject",
    "message",
    "status",
    "source",
    "assignee",
    "ip_address",
    "user_agent",
    "created_at",
    "updated_at",
    "items",
    "attachments",
}

ITEM_FIELDS = {
    "id",
    "product_id",
    "product_variant_id",
    "product_name",
    "product_code",
    "quantity",
    "target_price",
    "currency",
    "specifications",
    "created_at",
}

ATTACHMENT_FIELDS = {"id", "media_asset_id", "file_name", "created_at"}


def _url(inquiry_id: uuid.UUID | str) -> str:
    return f"{INQUIRIES_URL}/{inquiry_id}"


class TestGetInquirySuccess:
    async def test_returns_all_fields(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(
            inquiry_number="INQ-DETAIL-1",
            customer_name="Jane Buyer",
            company_name="Acme Corp",
            email="jane@acme.com",
            phone="+81 90 1234 5678",
            country="Japan",
            subject="Bulk order",
            message="Please send a quote for 500 units.",
            user_agent="pytest-agent/1.0",
        )

        response = await client.get(_url(inquiry.id))

        assert response.status_code == 200
        body = response.json()
        assert set(body) == DETAIL_FIELDS
        assert body["inquiry_id"] == str(inquiry.id)
        assert body["inquiry_number"] == "INQ-DETAIL-1"
        assert body["customer_name"] == "Jane Buyer"
        assert body["company_name"] == "Acme Corp"
        assert body["email"] == "jane@acme.com"
        assert body["phone"] == "+81 90 1234 5678"
        assert body["country"] == "Japan"
        assert body["subject"] == "Bulk order"
        assert body["message"] == "Please send a quote for 500 units."
        assert body["status"] == "new"
        assert body["source"] == "contact_form"
        assert body["user_agent"] == "pytest-agent/1.0"
        assert body["created_at"]
        assert body["updated_at"]

    async def test_optional_fields_are_null_and_collections_empty(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        response = await client.get(_url(inquiry.id))

        assert response.status_code == 200
        body = response.json()
        assert body["company_name"] is None
        assert body["phone"] is None
        assert body["country"] is None
        assert body["subject"] is None
        assert body["assignee"] is None
        assert body["ip_address"] is None
        assert body["user_agent"] is None
        assert body["items"] == []
        assert body["attachments"] == []

    async def test_returns_assignee(
        self,
        client: AsyncClient,
        admin: AdminUser,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(assigned_to=admin.id)

        response = await client.get(_url(inquiry.id))

        assert response.status_code == 200
        assert response.json()["assignee"] == {
            "admin_id": str(admin.id),
            "email": admin.email,
        }

    async def test_returns_ip_address(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(ip_address=ip_address("203.0.113.5"))

        response = await client.get(_url(inquiry.id))

        assert response.status_code == 200
        assert response.json()["ip_address"].startswith("203.0.113.5")

    async def test_returns_items_with_details(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()
        item = InquiryItem(
            id=uuid.uuid4(),
            inquiry_id=inquiry.id,
            product_name="Urban Backpack",
            product_code="PC-URBAN-1",
            quantity=250,
            target_price=Decimal("25.50"),
            currency="USD",
            specifications={"color": "black", "logo": True},
        )
        db_session.add(item)
        await db_session.commit()

        response = await client.get(_url(inquiry.id))

        assert response.status_code == 200
        items = response.json()["items"]
        assert len(items) == 1
        assert set(items[0]) == ITEM_FIELDS
        assert items[0]["id"] == str(item.id)
        assert items[0]["product_id"] is None
        assert items[0]["product_variant_id"] is None
        assert items[0]["product_name"] == "Urban Backpack"
        assert items[0]["product_code"] == "PC-URBAN-1"
        assert items[0]["quantity"] == 250
        assert Decimal(str(items[0]["target_price"])) == Decimal("25.50")
        assert items[0]["currency"] == "USD"
        assert items[0]["specifications"] == {"color": "black", "logo": True}

    async def test_item_optional_fields_are_null(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
        add_items: ItemsFactory,
    ) -> None:
        inquiry = await make_inquiry()
        await add_items(inquiry, 1)

        response = await client.get(_url(inquiry.id))

        item = response.json()["items"][0]
        assert item["product_code"] is None
        assert item["target_price"] is None
        assert item["currency"] is None
        assert item["specifications"] is None
        assert item["quantity"] == 1

    async def test_items_are_ordered_by_created_at(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()
        db_session.add_all(
            [
                InquiryItem(
                    id=uuid.uuid4(),
                    inquiry_id=inquiry.id,
                    product_name="Third",
                    created_at=utc(2026, 1, 3),
                ),
                InquiryItem(
                    id=uuid.uuid4(),
                    inquiry_id=inquiry.id,
                    product_name="First",
                    created_at=utc(2026, 1, 1),
                ),
                InquiryItem(
                    id=uuid.uuid4(),
                    inquiry_id=inquiry.id,
                    product_name="Second",
                    created_at=utc(2026, 1, 2),
                ),
            ]
        )
        await db_session.commit()

        response = await client.get(_url(inquiry.id))

        names = [item["product_name"] for item in response.json()["items"]]
        assert names == ["First", "Second", "Third"]

    async def test_returns_attachments(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
        add_attachments: AttachmentsFactory,
    ) -> None:
        inquiry = await make_inquiry()
        await add_attachments(inquiry, 2)

        response = await client.get(_url(inquiry.id))

        assert response.status_code == 200
        attachments = response.json()["attachments"]
        assert len(attachments) == 2
        for attachment in attachments:
            assert set(attachment) == ATTACHMENT_FIELDS
        assert {attachment["file_name"] for attachment in attachments} == {
            "file-0.pdf",
            "file-1.pdf",
        }
        assert len({attachment["media_asset_id"] for attachment in attachments}) == 2

    async def test_only_returns_data_of_requested_inquiry(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
        add_items: ItemsFactory,
        add_attachments: AttachmentsFactory,
    ) -> None:
        target = await make_inquiry(inquiry_number="INQ-TARGET")
        other = await make_inquiry(inquiry_number="INQ-OTHER")
        await add_items(target, 1)
        await add_attachments(target, 1)
        await add_items(other, 4)
        await add_attachments(other, 3)

        response = await client.get(_url(target.id))

        body = response.json()
        assert body["inquiry_number"] == "INQ-TARGET"
        assert len(body["items"]) == 1
        assert len(body["attachments"]) == 1


class TestGetInquiryNotFound:
    async def test_unknown_id(self, client: AsyncClient) -> None:
        response = await client.get(_url(uuid.uuid4()))

        assert response.status_code == 404

    async def test_soft_deleted_inquiry(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(deleted_at=utc(2026, 1, 1))

        response = await client.get(_url(inquiry.id))

        assert response.status_code == 404

    async def test_soft_deleted_inquiry_is_not_leaked_with_children(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
        add_items: ItemsFactory,
    ) -> None:
        inquiry = await make_inquiry(deleted_at=utc(2026, 1, 1))
        await add_items(inquiry, 2)

        response = await client.get(_url(inquiry.id))

        assert response.status_code == 404


class TestGetInquiryValidation:
    @pytest.mark.parametrize("inquiry_id", ["not-a-uuid", "123", "null"])
    async def test_invalid_uuid(
        self,
        client: AsyncClient,
        inquiry_id: str,
    ) -> None:
        response = await client.get(_url(inquiry_id))

        assert response.status_code == 422


class TestGetInquiryAuth:
    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        response = await anonymous_client.get(_url(inquiry.id))

        assert response.status_code in (401, 403)
