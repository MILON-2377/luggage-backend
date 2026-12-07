import re
import uuid
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.enums.record_status import RecordStatus
from app.modules.inquiry.enums import InquirySource, InquiryStatus
from app.modules.inquiry.models.inquiry import Inquiry
from app.modules.inquiry.models.inquiry_attachment import InquiryAttachment
from app.modules.inquiry.models.inquiry_item import InquiryItem
from app.modules.media.enums import MediaStatus

from .conftest import (
    PUBLIC_INQUIRIES_URL,
    FakeRateLimitStorage,
    MediaAssetFactory,
    ProductFactory,
    VariantFactory,
    utc,
)

pytestmark = pytest.mark.asyncio

INQUIRY_NUMBER_PATTERN = re.compile(
    r"^INQ-[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{8}$",
)


@pytest.fixture(autouse=True)
def _allow_rate_limit(rate_limit_storage: FakeRateLimitStorage) -> None:
    return None


def _payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "customer_name": "Jane Buyer",
        "email": "jane@acme.com",
        "message": "Please send a quote for 500 units.",
    }
    payload.update(overrides)
    return payload


async def _load(db_session: AsyncSession, inquiry_id: str) -> Inquiry:
    result = await db_session.execute(
        select(Inquiry)
        .where(Inquiry.id == uuid.UUID(inquiry_id))
        .options(
            selectinload(Inquiry.items),
            selectinload(Inquiry.attachments),
        )
    )
    return result.scalar_one()


async def _count(db_session: AsyncSession, model: type) -> int:
    result = await db_session.execute(select(func.count()).select_from(model))
    return result.scalar_one()


class TestCreatePublicInquirySuccess:
    async def test_creates_minimal_inquiry(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        response = await anonymous_client.post(PUBLIC_INQUIRIES_URL, json=_payload())

        assert response.status_code == 201
        body = response.json()
        assert set(body) == {"inquiry_id", "inquiry_number"}
        assert INQUIRY_NUMBER_PATTERN.match(body["inquiry_number"])

        inquiry = await _load(db_session, body["inquiry_id"])
        assert inquiry.inquiry_number == body["inquiry_number"]
        assert inquiry.customer_name == "Jane Buyer"
        assert inquiry.email == "jane@acme.com"
        assert inquiry.message == "Please send a quote for 500 units."
        assert inquiry.status == InquiryStatus.NEW
        assert inquiry.source == InquirySource.CONTACT_FORM
        assert inquiry.assigned_to is None
        assert inquiry.deleted_at is None
        assert inquiry.company_name is None
        assert inquiry.items == []
        assert inquiry.attachments == []

    async def test_response_is_not_cacheable(
        self,
        anonymous_client: AsyncClient,
    ) -> None:
        response = await anonymous_client.post(PUBLIC_INQUIRIES_URL, json=_payload())

        assert response.headers["Cache-Control"] == "no-store"

    async def test_stores_all_optional_fields(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(
                company_name="Acme Corp",
                phone="+81 90 1234 5678",
                country="Japan",
                subject="Bulk order",
                source="product_page",
            ),
        )

        assert response.status_code == 201
        inquiry = await _load(db_session, response.json()["inquiry_id"])
        assert inquiry.company_name == "Acme Corp"
        assert inquiry.phone == "+81 90 1234 5678"
        assert inquiry.country == "Japan"
        assert inquiry.subject == "Bulk order"
        assert inquiry.source == InquirySource.PRODUCT_PAGE

    async def test_trims_and_normalizes_values(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(
                customer_name="  Jane Buyer  ",
                email="  Jane.Buyer@ACME.com  ",
                company_name="  Acme  ",
                phone="   ",
                message="  Hello there  ",
            ),
        )

        assert response.status_code == 201
        inquiry = await _load(db_session, response.json()["inquiry_id"])
        assert inquiry.customer_name == "Jane Buyer"
        assert inquiry.email == "jane.buyer@acme.com"
        assert inquiry.company_name == "Acme"
        assert inquiry.phone is None
        assert inquiry.message == "Hello there"

    async def test_records_request_metadata(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(),
            headers={"User-Agent": "pytest-agent/1.0"},
        )

        inquiry = await _load(db_session, response.json()["inquiry_id"])
        assert inquiry.user_agent == "pytest-agent/1.0"
        assert inquiry.ip_address is not None

    async def test_user_agent_is_truncated(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(),
            headers={"User-Agent": "x" * 1500},
        )

        inquiry = await _load(db_session, response.json()["inquiry_id"])
        assert len(inquiry.user_agent) == 1000

    async def test_inquiry_numbers_are_unique(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        numbers = set()
        for _ in range(5):
            response = await anonymous_client.post(
                PUBLIC_INQUIRIES_URL,
                json=_payload(),
            )
            assert response.status_code == 201
            numbers.add(response.json()["inquiry_number"])

        assert len(numbers) == 5
        assert await _count(db_session, Inquiry) == 5

    async def test_item_linked_to_product_uses_catalog_snapshot(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_product: ProductFactory,
    ) -> None:
        product = await make_product(
            name="Urban Backpack",
            product_code="PC-URBAN-1",
        )

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(
                items=[
                    {
                        "product_id": str(product.id),
                        "product_name": "Name Sent By Client",
                        "quantity": 250,
                        "target_price": "25.50",
                        "currency": "USD",
                        "specifications": {"color": "black", "logo": True},
                    }
                ]
            ),
        )

        assert response.status_code == 201
        inquiry = await _load(db_session, response.json()["inquiry_id"])
        assert len(inquiry.items) == 1
        item = inquiry.items[0]
        assert item.product_id == product.id
        assert item.product_variant_id is None
        assert item.product_name == "Urban Backpack"
        assert item.product_code == "PC-URBAN-1"
        assert item.quantity == 250
        assert item.target_price == Decimal("25.50")
        assert item.currency == "USD"
        assert item.specifications == {"color": "black", "logo": True}

    async def test_item_with_variant(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_product: ProductFactory,
        make_variant: VariantFactory,
    ) -> None:
        product = await make_product()
        variant = await make_variant(product)

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(
                items=[
                    {
                        "product_id": str(product.id),
                        "product_variant_id": str(variant.id),
                    }
                ]
            ),
        )

        assert response.status_code == 201
        inquiry = await _load(db_session, response.json()["inquiry_id"])
        assert inquiry.items[0].product_variant_id == variant.id

    async def test_free_text_item_without_product(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(
                items=[{"product_name": "Custom Duffel Bag", "quantity": 100}],
            ),
        )

        assert response.status_code == 201
        inquiry = await _load(db_session, response.json()["inquiry_id"])
        item = inquiry.items[0]
        assert item.product_id is None
        assert item.product_code is None
        assert item.product_name == "Custom Duffel Bag"
        assert item.quantity == 100

    async def test_item_defaults(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(items=[{"product_name": "Plain Item"}]),
        )

        inquiry = await _load(db_session, response.json()["inquiry_id"])
        item = inquiry.items[0]
        assert item.quantity == 1
        assert item.target_price is None
        assert item.currency is None
        assert item.specifications is None

    async def test_multiple_items(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_product: ProductFactory,
    ) -> None:
        product = await make_product(name="Catalog Item")

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(
                items=[
                    {"product_id": str(product.id)},
                    {"product_id": str(product.id), "quantity": 5},
                    {"product_name": "Free Text"},
                ]
            ),
        )

        assert response.status_code == 201
        inquiry = await _load(db_session, response.json()["inquiry_id"])
        assert len(inquiry.items) == 3
        assert {item.product_name for item in inquiry.items} == {
            "Catalog Item",
            "Free Text",
        }

    async def test_with_attachments(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_media_asset: MediaAssetFactory,
    ) -> None:
        first = await make_media_asset(original_filename="spec-sheet.pdf")
        second = await make_media_asset(original_filename="logo.png")

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(attachment_ids=[str(first.id), str(second.id)]),
        )

        assert response.status_code == 201
        inquiry = await _load(db_session, response.json()["inquiry_id"])
        assert {
            (attachment.media_asset_id, attachment.file_name)
            for attachment in inquiry.attachments
        } == {
            (first.id, "spec-sheet.pdf"),
            (second.id, "logo.png"),
        }

    async def test_does_not_require_authentication(
        self,
        anonymous_client: AsyncClient,
    ) -> None:
        response = await anonymous_client.post(PUBLIC_INQUIRIES_URL, json=_payload())

        assert response.status_code == 201


class TestCreatePublicInquiryHoneypot:
    async def test_filled_honeypot_looks_successful_but_saves_nothing(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(website="https://spam.example.com"),
        )

        assert response.status_code == 201
        body = response.json()
        assert INQUIRY_NUMBER_PATTERN.match(body["inquiry_number"])
        uuid.UUID(body["inquiry_id"])
        assert await _count(db_session, Inquiry) == 0

    async def test_empty_honeypot_is_accepted(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(website=""),
        )

        assert response.status_code == 201
        assert await _count(db_session, Inquiry) == 1


class TestCreatePublicInquiryItemRules:
    async def test_product_not_found(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(items=[{"product_id": str(uuid.uuid4())}]),
        )

        assert response.status_code == 404
        assert await _count(db_session, Inquiry) == 0

    @pytest.mark.parametrize(
        "product_overrides",
        [
            pytest.param(
                {"status": RecordStatus.DRAFT, "published_at": None},
                id="draft",
            ),
            pytest.param(
                {"status": RecordStatus.ARCHIVED, "published_at": None},
                id="archived",
            ),
            pytest.param({"deleted_at": utc(2026, 1, 1)}, id="soft-deleted"),
        ],
    )
    async def test_unpublished_product_is_not_found(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_product: ProductFactory,
        product_overrides: dict[str, Any],
    ) -> None:
        product = await make_product(**product_overrides)

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(items=[{"product_id": str(product.id)}]),
        )

        assert response.status_code == 404
        assert await _count(db_session, Inquiry) == 0

    async def test_variant_of_another_product_is_rejected(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_product: ProductFactory,
        make_variant: VariantFactory,
    ) -> None:
        product = await make_product()
        other_product = await make_product()
        foreign_variant = await make_variant(other_product)

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(
                items=[
                    {
                        "product_id": str(product.id),
                        "product_variant_id": str(foreign_variant.id),
                    }
                ]
            ),
        )

        assert response.status_code == 422
        assert await _count(db_session, Inquiry) == 0

    async def test_unknown_variant_is_rejected(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_product: ProductFactory,
    ) -> None:
        product = await make_product()

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(
                items=[
                    {
                        "product_id": str(product.id),
                        "product_variant_id": str(uuid.uuid4()),
                    }
                ]
            ),
        )

        assert response.status_code == 422
        assert await _count(db_session, Inquiry) == 0

    async def test_soft_deleted_variant_is_rejected(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_product: ProductFactory,
        make_variant: VariantFactory,
    ) -> None:
        product = await make_product()
        variant = await make_variant(product, deleted_at=utc(2026, 1, 1))

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(
                items=[
                    {
                        "product_id": str(product.id),
                        "product_variant_id": str(variant.id),
                    }
                ]
            ),
        )

        assert response.status_code == 422
        assert await _count(db_session, Inquiry) == 0

    async def test_archived_variant_is_rejected(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_product: ProductFactory,
        make_variant: VariantFactory,
    ) -> None:
        product = await make_product()
        variant = await make_variant(product, status=RecordStatus.ARCHIVED)

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(
                items=[
                    {
                        "product_id": str(product.id),
                        "product_variant_id": str(variant.id),
                    }
                ]
            ),
        )

        assert response.status_code in (404, 422)
        assert await _count(db_session, Inquiry) == 0


class TestCreatePublicInquiryAttachmentRules:
    async def test_attachment_not_found(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(attachment_ids=[str(uuid.uuid4())]),
        )

        assert response.status_code == 404
        assert await _count(db_session, Inquiry) == 0

    async def test_attachment_not_ready(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_media_asset: MediaAssetFactory,
    ) -> None:
        pending = await make_media_asset(status=MediaStatus.PENDING)

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(attachment_ids=[str(pending.id)]),
        )

        assert response.status_code == 422
        assert await _count(db_session, Inquiry) == 0

    async def test_duplicate_attachment(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_media_asset: MediaAssetFactory,
    ) -> None:
        asset = await make_media_asset()

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(attachment_ids=[str(asset.id), str(asset.id)]),
        )

        assert response.status_code == 422
        assert await _count(db_session, Inquiry) == 0

    async def test_failed_request_persists_nothing(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_media_asset: MediaAssetFactory,
    ) -> None:
        asset = await make_media_asset()

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(
                items=[
                    {"product_name": "Valid Free Text"},
                    {"product_id": str(uuid.uuid4())},
                ],
                attachment_ids=[str(asset.id)],
            ),
        )

        assert response.status_code == 404
        assert await _count(db_session, Inquiry) == 0
        assert await _count(db_session, InquiryItem) == 0
        assert await _count(db_session, InquiryAttachment) == 0


class TestCreatePublicInquiryValidation:
    @pytest.mark.parametrize(
        "missing_field",
        ["customer_name", "email", "message"],
    )
    async def test_required_fields(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        missing_field: str,
    ) -> None:
        payload = _payload()
        payload.pop(missing_field)

        response = await anonymous_client.post(PUBLIC_INQUIRIES_URL, json=payload)

        assert response.status_code == 422
        assert await _count(db_session, Inquiry) == 0

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("customer_name", ""),
            ("customer_name", "   "),
            ("customer_name", "x" * 256),
            ("customer_name", None),
            ("company_name", "x" * 256),
            ("email", ""),
            ("email", "not-an-email"),
            ("email", "missing-domain@"),
            ("email", "two words@acme.com"),
            ("email", "x" * 260 + "@acme.com"),
            ("phone", "x" * 51),
            ("country", "x" * 101),
            ("subject", "x" * 256),
            ("message", ""),
            ("message", "   "),
            ("message", "x" * 5001),
            ("message", None),
            ("source", "email"),
            ("source", "phone"),
            ("source", "trade_show"),
            ("source", "other"),
            ("source", "not-a-source"),
            ("website", "x" * 256),
        ],
    )
    async def test_invalid_field_values(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        field: str,
        value: Any,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(**{field: value}),
        )

        assert response.status_code == 422
        assert await _count(db_session, Inquiry) == 0

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("status", "won"),
            ("assigned_to", str(uuid.uuid4())),
            ("ip_address", "10.0.0.1"),
            ("inquiry_number", "INQ-HACKED1"),
            ("id", str(uuid.uuid4())),
            ("deleted_at", "2026-01-01T00:00:00Z"),
            ("unexpected", "value"),
        ],
    )
    async def test_client_cannot_set_server_fields(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        field: str,
        value: Any,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(**{field: value}),
        )

        assert response.status_code == 422
        assert await _count(db_session, Inquiry) == 0

    @pytest.mark.parametrize(
        "item",
        [
            pytest.param({}, id="no-product-and-no-name"),
            pytest.param({"product_name": ""}, id="empty-name"),
            pytest.param({"product_name": "x" * 256}, id="name-too-long"),
            pytest.param({"product_id": "not-a-uuid"}, id="invalid-product-id"),
            pytest.param(
                {
                    "product_name": "X",
                    "product_variant_id": str(uuid.uuid4()),
                },
                id="variant-without-product",
            ),
            pytest.param(
                {"product_name": "X", "target_price": "10.00"},
                id="price-without-currency",
            ),
            pytest.param(
                {"product_name": "X", "target_price": "-1", "currency": "USD"},
                id="negative-price",
            ),
            pytest.param(
                {"product_name": "X", "target_price": "1.234", "currency": "USD"},
                id="too-many-decimals",
            ),
            pytest.param(
                {"product_name": "X", "currency": "usd"},
                id="lowercase-currency",
            ),
            pytest.param(
                {"product_name": "X", "currency": "US"},
                id="short-currency",
            ),
            pytest.param({"product_name": "X", "quantity": 0}, id="zero-quantity"),
            pytest.param(
                {"product_name": "X", "quantity": -1},
                id="negative-quantity",
            ),
            pytest.param(
                {"product_name": "X", "quantity": 1_000_001},
                id="quantity-too-large",
            ),
            pytest.param(
                {"product_name": "X", "unexpected": "value"},
                id="unknown-item-field",
            ),
            pytest.param(
                {
                    "product_name": "X",
                    "specifications": {str(index): index for index in range(21)},
                },
                id="too-many-specification-keys",
            ),
            pytest.param(
                {"product_name": "X", "specifications": {"k": "x" * 5000}},
                id="specifications-too-large",
            ),
        ],
    )
    async def test_invalid_item(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        item: dict[str, Any],
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(items=[item]),
        )

        assert response.status_code == 422
        assert await _count(db_session, Inquiry) == 0

    async def test_too_many_items(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        items = [{"product_name": f"Item {index}"} for index in range(51)]

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(items=items),
        )

        assert response.status_code == 422
        assert await _count(db_session, Inquiry) == 0

    async def test_too_many_attachments(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        attachment_ids = [str(uuid.uuid4()) for _ in range(11)]

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(attachment_ids=attachment_ids),
        )

        assert response.status_code == 422
        assert await _count(db_session, Inquiry) == 0

    async def test_invalid_attachment_id(
        self,
        anonymous_client: AsyncClient,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(attachment_ids=["not-a-uuid"]),
        )

        assert response.status_code == 422

    async def test_empty_body(self, anonymous_client: AsyncClient) -> None:
        response = await anonymous_client.post(PUBLIC_INQUIRIES_URL)

        assert response.status_code == 422


class TestCreatePublicInquiryRateLimit:
    async def test_uses_inquiry_submission_policy_per_ip(
        self,
        anonymous_client: AsyncClient,
        rate_limit_storage: FakeRateLimitStorage,
    ) -> None:
        await anonymous_client.post(PUBLIC_INQUIRIES_URL, json=_payload())

        assert len(rate_limit_storage.keys) == 1
        assert rate_limit_storage.keys[0].startswith("inquiry_submission:ip:")

    async def test_rejects_when_limit_is_exceeded(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        rate_limit_storage: FakeRateLimitStorage,
    ) -> None:
        rate_limit_storage.allowed = False

        response = await anonymous_client.post(PUBLIC_INQUIRIES_URL, json=_payload())

        assert response.status_code == 429
        assert "Retry-After" in response.headers
        assert await _count(db_session, Inquiry) == 0

    async def test_limit_applies_to_honeypot_submissions_too(
        self,
        anonymous_client: AsyncClient,
        rate_limit_storage: FakeRateLimitStorage,
    ) -> None:
        rate_limit_storage.allowed = False

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_payload(website="https://spam.example.com"),
        )

        assert response.status_code == 429
