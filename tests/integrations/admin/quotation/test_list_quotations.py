from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient, Response

from app.modules.inquiry.models.inquiry import Inquiry
from app.modules.quotation.models.quotation import Quotation

from .conftest import QUOTATIONS_URL

pytestmark = pytest.mark.asyncio


async def _list(client: AsyncClient, inquiry: Inquiry, **params: Any) -> Response:
    return await client.get(
        QUOTATIONS_URL,
        params={"inquiry_id": str(inquiry.id), **params},
    )


def _ids(response: Response) -> list[str]:
    return [item["quotation_id"] for item in response.json()["items"]]


def _error_code(response: Response) -> str:
    return response.json()["error"]["code"]


class TestListQuotationsSuccess:
    async def test_returns_paginated_items(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
        sent_quotation: Quotation,
        accepted_quotation: Quotation,
    ) -> None:
        response = await _list(client, inquiry, page_size=10)

        assert response.status_code == 200
        body = response.json()
        assert set(body) == {"items", "pagination"}
        assert body["pagination"] == {
            "page": 1,
            "page_size": 10,
            "total_items": 3,
            "total_pages": 1,
            "has_previous": False,
            "has_next": False,
        }
        assert set(_ids(response)) == {
            str(draft_quotation.id),
            str(sent_quotation.id),
            str(accepted_quotation.id),
        }

    async def test_item_shape_with_and_without_version(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
        sent_quotation: Quotation,
    ) -> None:
        response = await _list(client, inquiry)

        items = {item["quotation_id"]: item for item in response.json()["items"]}

        sent = items[str(sent_quotation.id)]
        assert set(sent) == {
            "quotation_id",
            "quotation_number",
            "status",
            "inquiry_id",
            "inquiry_number",
            "customer_name",
            "company_name",
            "valid_until",
            "current_version_number",
            "currency",
            "total_amount",
            "created_at",
            "updated_at",
            "deleted_at",
        }
        assert sent["status"] == "sent"
        assert sent["inquiry_id"] == str(inquiry.id)
        assert sent["inquiry_number"] == inquiry.inquiry_number
        assert sent["customer_name"] == inquiry.customer_name
        assert sent["current_version_number"] == 1
        assert sent["currency"] == "USD"
        assert Decimal(sent["total_amount"]) == Decimal("95.00")
        assert sent["valid_until"] is not None
        assert sent["deleted_at"] is None

        draft = items[str(draft_quotation.id)]
        assert draft["status"] == "draft"
        assert draft["current_version_number"] is None
        assert draft["currency"] is None
        assert draft["total_amount"] is None
        assert draft["valid_until"] is None

    async def test_default_order_is_newest_first(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
        sent_quotation: Quotation,
        accepted_quotation: Quotation,
    ) -> None:
        response = await _list(client, inquiry)

        assert _ids(response) == [
            str(accepted_quotation.id),
            str(sent_quotation.id),
            str(draft_quotation.id),
        ]

    async def test_sort_by_created_at_ascending(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
        sent_quotation: Quotation,
        accepted_quotation: Quotation,
    ) -> None:
        response = await _list(client, inquiry, sort_by="created_at", sort_order="asc")

        assert _ids(response) == [
            str(draft_quotation.id),
            str(sent_quotation.id),
            str(accepted_quotation.id),
        ]

    @pytest.mark.parametrize("sort_order", ["asc", "desc"])
    async def test_sort_by_quotation_number(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
        sent_quotation: Quotation,
        accepted_quotation: Quotation,
        sort_order: str,
    ) -> None:
        response = await _list(
            client,
            inquiry,
            sort_by="quotation_number",
            sort_order=sort_order,
        )

        numbers = [item["quotation_number"] for item in response.json()["items"]]
        assert numbers == sorted(numbers, reverse=sort_order == "desc")

    async def test_pagination_pages(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
        sent_quotation: Quotation,
        accepted_quotation: Quotation,
    ) -> None:
        first = await _list(client, inquiry, page=1, page_size=2)
        second = await _list(client, inquiry, page=2, page_size=2)

        assert len(first.json()["items"]) == 2
        assert first.json()["pagination"]["total_items"] == 3
        assert first.json()["pagination"]["total_pages"] == 2
        assert first.json()["pagination"]["has_previous"] is False
        assert first.json()["pagination"]["has_next"] is True

        assert len(second.json()["items"]) == 1
        assert second.json()["pagination"]["has_previous"] is True
        assert second.json()["pagination"]["has_next"] is False

        assert set(_ids(first)).isdisjoint(_ids(second))

    async def test_empty_result(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
    ) -> None:
        response = await _list(client, inquiry)

        assert response.status_code == 200
        body = response.json()
        assert body["items"] == []
        assert body["pagination"]["total_items"] == 0
        assert body["pagination"]["total_pages"] == 0
        assert body["pagination"]["has_next"] is False


class TestListQuotationsFilters:
    async def test_filter_by_status(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
        sent_quotation: Quotation,
        accepted_quotation: Quotation,
    ) -> None:
        response = await _list(client, inquiry, status="sent")

        assert _ids(response) == [str(sent_quotation.id)]

    async def test_search_by_quotation_number(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
        sent_quotation: Quotation,
    ) -> None:
        response = await _list(
            client,
            inquiry,
            search=draft_quotation.quotation_number.lower(),
        )

        assert _ids(response) == [str(draft_quotation.id)]

    async def test_search_by_customer_name_is_case_insensitive(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
        sent_quotation: Quotation,
    ) -> None:
        response = await _list(client, inquiry, search="TEST CUSTOMER")

        assert set(_ids(response)) == {
            str(draft_quotation.id),
            str(sent_quotation.id),
        }

    async def test_search_by_inquiry_email(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
    ) -> None:
        response = await _list(client, inquiry, search=inquiry.email)

        assert _ids(response) == [str(draft_quotation.id)]

    @pytest.mark.parametrize("search", ["zzz-no-match", "%", "_"])
    async def test_search_without_matches_or_with_wildcards(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
        search: str,
    ) -> None:
        response = await _list(client, inquiry, search=search)

        assert response.status_code == 200
        assert response.json()["items"] == []

    async def test_deleted_quotations_are_hidden_by_default(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
        deleted_quotation: Quotation,
    ) -> None:
        response = await _list(client, inquiry)

        assert _ids(response) == [str(draft_quotation.id)]

    async def test_include_deleted(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
        deleted_quotation: Quotation,
    ) -> None:
        response = await _list(client, inquiry, include_deleted="true")

        items = {item["quotation_id"]: item for item in response.json()["items"]}
        assert set(items) == {str(draft_quotation.id), str(deleted_quotation.id)}
        assert items[str(deleted_quotation.id)]["deleted_at"] is not None
        assert items[str(draft_quotation.id)]["deleted_at"] is None

    async def test_filter_by_created_range(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
    ) -> None:
        now = datetime.now(UTC)

        inside = await _list(
            client,
            inquiry,
            created_from=(now - timedelta(days=1)).isoformat(),
            created_to=(now + timedelta(days=1)).isoformat(),
        )
        after = await _list(
            client,
            inquiry,
            created_from=(now + timedelta(days=1)).isoformat(),
        )
        before = await _list(
            client,
            inquiry,
            created_to=(now - timedelta(days=1)).isoformat(),
        )

        assert _ids(inside) == [str(draft_quotation.id)]
        assert after.json()["items"] == []
        assert before.json()["items"] == []

    async def test_created_from_after_created_to_is_rejected(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
    ) -> None:
        now = datetime.now(UTC)

        response = await _list(
            client,
            inquiry,
            created_from=now.isoformat(),
            created_to=(now - timedelta(days=1)).isoformat(),
        )

        assert response.status_code == 422
        assert _error_code(response) == "QUOTATION_INVALID_DATE_RANGE"

    async def test_expiring_within_days(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
        sent_quotation: Quotation,
    ) -> None:
        wide = await _list(client, inquiry, expiring_within_days=60)
        narrow = await _list(client, inquiry, expiring_within_days=7)

        assert _ids(wide) == [str(sent_quotation.id)]
        assert narrow.json()["items"] == []

    async def test_filters_can_be_combined(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        draft_quotation: Quotation,
        sent_quotation: Quotation,
    ) -> None:
        response = await _list(
            client,
            inquiry,
            status="sent",
            search="Test Customer",
            sort_by="valid_until",
            sort_order="asc",
        )

        assert _ids(response) == [str(sent_quotation.id)]


class TestListQuotationsRequestValidation:
    @pytest.mark.parametrize(
        ("param", "value"),
        [
            ("page", 0),
            ("page_size", 0),
            ("status", "not-a-status"),
            ("inquiry_id", "not-a-uuid"),
            ("search", ""),
            ("created_from", "2030-01-01T00:00:00"),
            ("created_to", "not-a-date"),
            ("expiring_within_days", 0),
            ("expiring_within_days", 366),
            ("include_deleted", "maybe"),
            ("sort_by", "total_amount"),
            ("sort_order", "sideways"),
        ],
    )
    async def test_invalid_query_params(
        self,
        client: AsyncClient,
        inquiry: Inquiry,
        param: str,
        value: Any,
    ) -> None:
        response = await _list(client, inquiry, **{param: value})

        assert response.status_code == 422


class TestListQuotationsAuthentication:
    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
    ) -> None:
        response = await anonymous_client.get(QUOTATIONS_URL)

        assert response.status_code == 401
