import uuid
from collections.abc import Awaitable, Callable
from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient, Response

from app.modules.authentication.models import AdminUser
from app.modules.inquiry.enums import InquirySource, InquiryStatus
from app.modules.inquiry.models.inquiry import Inquiry

from .conftest import (
    INQUIRIES_URL,
    AdminFactory,
    AttachmentsFactory,
    InquiryFactory,
    ItemsFactory,
    utc,
)

pytestmark = pytest.mark.asyncio

LIST_ITEM_FIELDS = {
    "inquiry_id",
    "inquiry_number",
    "customer_name",
    "company_name",
    "email",
    "country",
    "subject",
    "status",
    "source",
    "assigned_to",
    "item_count",
    "attachment_count",
    "created_at",
}


def _numbers(response: Response) -> list[str]:
    return [item["inquiry_number"] for item in response.json()["items"]]


class TestListInquiriesSuccess:
    async def test_empty_list(self, client: AsyncClient) -> None:
        response = await client.get(INQUIRIES_URL)

        assert response.status_code == 200
        body = response.json()
        assert body["items"] == []
        assert body["pagination"]["page"] == 1
        assert body["pagination"]["total_items"] == 0
        assert body["pagination"]["total_pages"] == 0
        assert body["pagination"]["has_previous"] is False
        assert body["pagination"]["has_next"] is False

    async def test_returns_inquiry_fields(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(
            inquiry_number="INQ-FIELDS-1",
            customer_name="Jane Buyer",
            company_name="Acme Corp",
            email="jane@acme.com",
            country="Japan",
            subject="Bulk order",
        )

        response = await client.get(INQUIRIES_URL)

        assert response.status_code == 200
        items = response.json()["items"]
        assert len(items) == 1

        item = items[0]
        assert set(item) == LIST_ITEM_FIELDS
        assert item["inquiry_id"] == str(inquiry.id)
        assert item["inquiry_number"] == "INQ-FIELDS-1"
        assert item["customer_name"] == "Jane Buyer"
        assert item["company_name"] == "Acme Corp"
        assert item["email"] == "jane@acme.com"
        assert item["country"] == "Japan"
        assert item["subject"] == "Bulk order"
        assert item["status"] == "new"
        assert item["source"] == "contact_form"
        assert item["assigned_to"] is None
        assert item["item_count"] == 0
        assert item["attachment_count"] == 0

    async def test_optional_fields_are_null(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry()

        response = await client.get(INQUIRIES_URL)

        item = response.json()["items"][0]
        assert item["company_name"] is None
        assert item["country"] is None
        assert item["subject"] is None

    async def test_ordered_by_created_at_desc(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        base = utc(2026, 1, 1)
        await make_inquiry(inquiry_number="INQ-OLD", created_at=base)
        await make_inquiry(
            inquiry_number="INQ-NEW",
            created_at=base + timedelta(days=2),
        )
        await make_inquiry(
            inquiry_number="INQ-MID",
            created_at=base + timedelta(days=1),
        )

        response = await client.get(INQUIRIES_URL)

        assert _numbers(response) == ["INQ-NEW", "INQ-MID", "INQ-OLD"]

    async def test_item_and_attachment_counts(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
        add_items: ItemsFactory,
        add_attachments: AttachmentsFactory,
    ) -> None:
        busy = await make_inquiry(inquiry_number="INQ-BUSY")
        quiet = await make_inquiry(inquiry_number="INQ-QUIET")
        await add_items(busy, 3)
        await add_attachments(busy, 2)
        await add_items(quiet, 1)

        response = await client.get(INQUIRIES_URL)

        by_number = {item["inquiry_number"]: item for item in response.json()["items"]}
        assert by_number["INQ-BUSY"]["item_count"] == 3
        assert by_number["INQ-BUSY"]["attachment_count"] == 2
        assert by_number["INQ-QUIET"]["item_count"] == 1
        assert by_number["INQ-QUIET"]["attachment_count"] == 0

    async def test_counts_do_not_multiply_rows(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
        add_items: ItemsFactory,
        add_attachments: AttachmentsFactory,
    ) -> None:
        inquiry = await make_inquiry()
        await add_items(inquiry, 4)
        await add_attachments(inquiry, 3)

        response = await client.get(INQUIRIES_URL)

        body = response.json()
        assert len(body["items"]) == 1
        assert body["pagination"]["total_items"] == 1

    async def test_soft_deleted_inquiries_are_excluded(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(inquiry_number="INQ-ACTIVE")
        await make_inquiry(
            inquiry_number="INQ-DELETED",
            deleted_at=utc(2026, 1, 1),
        )

        response = await client.get(INQUIRIES_URL)

        assert _numbers(response) == ["INQ-ACTIVE"]
        assert response.json()["pagination"]["total_items"] == 1


class TestListInquiriesFilters:
    async def test_filter_by_single_status(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(inquiry_number="INQ-NEW", status=InquiryStatus.NEW)
        await make_inquiry(inquiry_number="INQ-WON", status=InquiryStatus.WON)

        response = await client.get(INQUIRIES_URL, params={"status": "won"})

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-WON"]

    async def test_filter_by_multiple_statuses(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        base = utc(2026, 1, 1)
        await make_inquiry(
            inquiry_number="INQ-NEW",
            status=InquiryStatus.NEW,
            created_at=base,
        )
        await make_inquiry(
            inquiry_number="INQ-QUOTED",
            status=InquiryStatus.QUOTED,
            created_at=base + timedelta(days=1),
        )
        await make_inquiry(
            inquiry_number="INQ-LOST",
            status=InquiryStatus.LOST,
            created_at=base + timedelta(days=2),
        )

        response = await client.get(
            INQUIRIES_URL,
            params={"status": ["new", "quoted"]},
        )

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-QUOTED", "INQ-NEW"]

    async def test_filter_by_source(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(
            inquiry_number="INQ-FORM",
            source=InquirySource.CONTACT_FORM,
        )
        await make_inquiry(
            inquiry_number="INQ-PAGE",
            source=InquirySource.PRODUCT_PAGE,
        )

        response = await client.get(
            INQUIRIES_URL,
            params={"source": "product_page"},
        )

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-PAGE"]

    async def test_filter_by_assigned_to(
        self,
        client: AsyncClient,
        admin: AdminUser,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        other_admin = await make_admin()
        await make_inquiry(inquiry_number="INQ-MINE", assigned_to=admin.id)
        await make_inquiry(inquiry_number="INQ-THEIRS", assigned_to=other_admin.id)
        await make_inquiry(inquiry_number="INQ-NOBODY")

        response = await client.get(
            INQUIRIES_URL,
            params={"assigned_to": str(admin.id)},
        )

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-MINE"]

    async def test_filter_unassigned(
        self,
        client: AsyncClient,
        admin: AdminUser,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(inquiry_number="INQ-ASSIGNED", assigned_to=admin.id)
        await make_inquiry(inquiry_number="INQ-NOBODY")

        response = await client.get(INQUIRIES_URL, params={"unassigned": "true"})

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-NOBODY"]

    async def test_unassigned_false_does_not_filter(
        self,
        client: AsyncClient,
        admin: AdminUser,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(inquiry_number="INQ-ASSIGNED", assigned_to=admin.id)
        await make_inquiry(inquiry_number="INQ-NOBODY")

        response = await client.get(INQUIRIES_URL, params={"unassigned": "false"})

        assert response.status_code == 200
        assert response.json()["pagination"]["total_items"] == 2

    async def test_filter_created_range_is_inclusive(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(inquiry_number="INQ-JAN", created_at=utc(2026, 1, 1))
        await make_inquiry(inquiry_number="INQ-FEB", created_at=utc(2026, 2, 1))
        await make_inquiry(inquiry_number="INQ-MAR", created_at=utc(2026, 3, 1))

        response = await client.get(
            INQUIRIES_URL,
            params={
                "created_from": utc(2026, 2, 1).isoformat(),
                "created_to": utc(2026, 3, 1).isoformat(),
            },
        )

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-MAR", "INQ-FEB"]

    async def test_filter_created_from_only(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(inquiry_number="INQ-OLD", created_at=utc(2026, 1, 1))
        await make_inquiry(inquiry_number="INQ-NEW", created_at=utc(2026, 6, 1))

        response = await client.get(
            INQUIRIES_URL,
            params={"created_from": utc(2026, 3, 1).isoformat()},
        )

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-NEW"]

    async def test_filter_created_to_only(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(inquiry_number="INQ-OLD", created_at=utc(2026, 1, 1))
        await make_inquiry(inquiry_number="INQ-NEW", created_at=utc(2026, 6, 1))

        response = await client.get(
            INQUIRIES_URL,
            params={"created_to": utc(2026, 3, 1).isoformat()},
        )

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-OLD"]

    async def test_filter_has_attachments_true(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
        add_attachments: AttachmentsFactory,
    ) -> None:
        with_files = await make_inquiry(inquiry_number="INQ-FILES")
        await make_inquiry(inquiry_number="INQ-PLAIN")
        await add_attachments(with_files, 2)

        response = await client.get(
            INQUIRIES_URL,
            params={"has_attachments": "true"},
        )

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-FILES"]
        assert response.json()["pagination"]["total_items"] == 1

    async def test_filter_has_attachments_false(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
        add_attachments: AttachmentsFactory,
    ) -> None:
        with_files = await make_inquiry(inquiry_number="INQ-FILES")
        await make_inquiry(inquiry_number="INQ-PLAIN")
        await add_attachments(with_files, 1)

        response = await client.get(
            INQUIRIES_URL,
            params={"has_attachments": "false"},
        )

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-PLAIN"]

    async def test_combined_filters(
        self,
        client: AsyncClient,
        admin: AdminUser,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(
            inquiry_number="INQ-MATCH",
            status=InquiryStatus.IN_PROGRESS,
            source=InquirySource.EMAIL,
            assigned_to=admin.id,
        )
        await make_inquiry(
            inquiry_number="INQ-WRONG-STATUS",
            status=InquiryStatus.NEW,
            source=InquirySource.EMAIL,
            assigned_to=admin.id,
        )
        await make_inquiry(
            inquiry_number="INQ-WRONG-SOURCE",
            status=InquiryStatus.IN_PROGRESS,
            source=InquirySource.PHONE,
            assigned_to=admin.id,
        )
        await make_inquiry(
            inquiry_number="INQ-WRONG-ASSIGNEE",
            status=InquiryStatus.IN_PROGRESS,
            source=InquirySource.EMAIL,
        )

        response = await client.get(
            INQUIRIES_URL,
            params={
                "status": "in_progress",
                "source": "email",
                "assigned_to": str(admin.id),
            },
        )

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-MATCH"]

    async def test_filters_apply_to_total_items(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        for _ in range(3):
            await make_inquiry(status=InquiryStatus.QUOTED)
        await make_inquiry(status=InquiryStatus.NEW)

        response = await client.get(
            INQUIRIES_URL,
            params={"status": "quoted", "page_size": 2},
        )

        pagination = response.json()["pagination"]
        assert pagination["total_items"] == 3
        assert pagination["total_pages"] == 2


class TestListInquiriesSearch:
    @pytest.fixture
    async def searchable(self, make_inquiry: InquiryFactory) -> dict[str, Inquiry]:
        return {
            "acme": await make_inquiry(
                inquiry_number="INQ-2026-0001",
                customer_name="Jane Buyer",
                company_name="Acme Corp",
                email="jane@acme.com",
            ),
            "globex": await make_inquiry(
                inquiry_number="INQ-2026-0002",
                customer_name="Hank Scorpio",
                company_name="Globex",
                email="hank@globex.io",
            ),
        }

    @pytest.mark.parametrize(
        ("term", "expected"),
        [
            ("INQ-2026-0001", "INQ-2026-0001"),
            ("2026-0002", "INQ-2026-0002"),
            ("inq-2026-0001", "INQ-2026-0001"),
            ("jane", "INQ-2026-0001"),
            ("SCORPIO", "INQ-2026-0002"),
            ("acme", "INQ-2026-0001"),
            ("GLOBEX", "INQ-2026-0002"),
            ("hank@globex", "INQ-2026-0002"),
            ("JANE@ACME.COM", "INQ-2026-0001"),
        ],
    )
    async def test_search_matches_single_inquiry(
        self,
        client: AsyncClient,
        searchable: dict[str, Inquiry],
        term: str,
        expected: str,
    ) -> None:
        response = await client.get(INQUIRIES_URL, params={"search": term})

        assert response.status_code == 200
        assert _numbers(response) == [expected]

    async def test_search_with_no_match(
        self,
        client: AsyncClient,
        searchable: dict[str, Inquiry],
    ) -> None:
        response = await client.get(
            INQUIRIES_URL,
            params={"search": "does-not-exist"},
        )

        assert response.status_code == 200
        assert response.json()["items"] == []
        assert response.json()["pagination"]["total_items"] == 0

    async def test_search_matches_multiple_inquiries(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        base = utc(2026, 1, 1)
        await make_inquiry(
            inquiry_number="INQ-A",
            company_name="Northwind Traders",
            created_at=base,
        )
        await make_inquiry(
            inquiry_number="INQ-B",
            customer_name="Northwind Buyer",
            created_at=base + timedelta(days=1),
        )
        await make_inquiry(inquiry_number="INQ-C", company_name="Other")

        response = await client.get(INQUIRIES_URL, params={"search": "northwind"})

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-B", "INQ-A"]

    async def test_search_is_trimmed(
        self,
        client: AsyncClient,
        searchable: dict[str, Inquiry],
    ) -> None:
        response = await client.get(INQUIRIES_URL, params={"search": "  acme  "})

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-2026-0001"]

    async def test_whitespace_only_search_does_not_filter(
        self,
        client: AsyncClient,
        searchable: dict[str, Inquiry],
    ) -> None:
        response = await client.get(INQUIRIES_URL, params={"search": "   "})

        assert response.status_code == 200
        assert response.json()["pagination"]["total_items"] == 2

    async def test_percent_is_treated_literally(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(
            inquiry_number="INQ-PERCENT",
            company_name="100% Cotton Ltd",
        )
        await make_inquiry(inquiry_number="INQ-PLAIN", company_name="Plain Co")

        response = await client.get(INQUIRIES_URL, params={"search": "%"})

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-PERCENT"]

    async def test_underscore_is_treated_literally(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(
            inquiry_number="INQ-UNDERSCORE",
            company_name="snake_case Ltd",
        )
        await make_inquiry(
            inquiry_number="INQ-LETTER",
            company_name="snakeXcase Ltd",
        )

        response = await client.get(INQUIRIES_URL, params={"search": "snake_case"})

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-UNDERSCORE"]

    async def test_backslash_is_treated_literally(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(
            inquiry_number="INQ-SLASH",
            company_name="Back\\Slash Ltd",
        )
        await make_inquiry(inquiry_number="INQ-OTHER", company_name="Other Ltd")

        response = await client.get(INQUIRIES_URL, params={"search": "\\"})

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-SLASH"]

    async def test_search_combined_with_status_filter(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(
            inquiry_number="INQ-MATCH",
            company_name="Initech",
            status=InquiryStatus.QUOTED,
        )
        await make_inquiry(
            inquiry_number="INQ-WRONG-STATUS",
            company_name="Initech",
            status=InquiryStatus.NEW,
        )

        response = await client.get(
            INQUIRIES_URL,
            params={"search": "initech", "status": "quoted"},
        )

        assert response.status_code == 200
        assert _numbers(response) == ["INQ-MATCH"]


class TestListInquiriesPagination:
    @pytest.fixture
    async def five_inquiries(self, make_inquiry: InquiryFactory) -> list[str]:
        base = utc(2026, 1, 1)
        numbers: list[str] = []
        for index in range(5):
            number = f"INQ-{index}"
            await make_inquiry(
                inquiry_number=number,
                created_at=base + timedelta(days=index),
            )
            numbers.append(number)
        return list(reversed(numbers))

    async def test_first_page(
        self,
        client: AsyncClient,
        five_inquiries: list[str],
    ) -> None:
        response = await client.get(
            INQUIRIES_URL,
            params={"page": 1, "page_size": 2},
        )

        assert response.status_code == 200
        assert _numbers(response) == five_inquiries[0:2]
        assert response.json()["pagination"] == {
            "page": 1,
            "page_size": 2,
            "total_items": 5,
            "total_pages": 3,
            "has_previous": False,
            "has_next": True,
        }

    async def test_middle_page(
        self,
        client: AsyncClient,
        five_inquiries: list[str],
    ) -> None:
        response = await client.get(
            INQUIRIES_URL,
            params={"page": 2, "page_size": 2},
        )

        assert _numbers(response) == five_inquiries[2:4]
        pagination = response.json()["pagination"]
        assert pagination["has_previous"] is True
        assert pagination["has_next"] is True

    async def test_last_page(
        self,
        client: AsyncClient,
        five_inquiries: list[str],
    ) -> None:
        response = await client.get(
            INQUIRIES_URL,
            params={"page": 3, "page_size": 2},
        )

        assert _numbers(response) == five_inquiries[4:5]
        pagination = response.json()["pagination"]
        assert pagination["has_previous"] is True
        assert pagination["has_next"] is False

    async def test_page_beyond_last_is_empty(
        self,
        client: AsyncClient,
        five_inquiries: list[str],
    ) -> None:
        response = await client.get(
            INQUIRIES_URL,
            params={"page": 10, "page_size": 2},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["items"] == []
        assert body["pagination"]["total_items"] == 5
        assert body["pagination"]["total_pages"] == 3
        assert body["pagination"]["has_previous"] is True
        assert body["pagination"]["has_next"] is False

    async def test_pages_do_not_overlap(
        self,
        client: AsyncClient,
        five_inquiries: list[str],
    ) -> None:
        collected: list[str] = []
        for page in (1, 2, 3):
            response = await client.get(
                INQUIRIES_URL,
                params={"page": page, "page_size": 2},
            )
            collected.extend(_numbers(response))

        assert collected == five_inquiries
        assert len(set(collected)) == 5

    async def test_page_with_items_and_attachments_keeps_page_size(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
        add_items: ItemsFactory,
        add_attachments: AttachmentsFactory,
    ) -> None:
        base = utc(2026, 1, 1)
        for index in range(3):
            inquiry = await make_inquiry(created_at=base + timedelta(days=index))
            await add_items(inquiry, 3)
            await add_attachments(inquiry, 2)

        response = await client.get(
            INQUIRIES_URL,
            params={"page": 1, "page_size": 2},
        )

        body = response.json()
        assert len(body["items"]) == 2
        assert body["pagination"]["total_items"] == 3
        assert body["pagination"]["total_pages"] == 2

    async def test_identical_created_at_paginates_without_overlap(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        same_time = utc(2026, 1, 1)
        for index in range(5):
            await make_inquiry(
                inquiry_number=f"INQ-TIE-{index}",
                created_at=same_time,
            )

        collected: list[str] = []
        for page in (1, 2, 3):
            response = await client.get(
                INQUIRIES_URL,
                params={"page": page, "page_size": 2},
            )
            collected.extend(_numbers(response))

        assert len(collected) == 5
        assert len(set(collected)) == 5


class TestListInquiriesValidation:
    @pytest.mark.parametrize(
        "params",
        [
            {"page": 0},
            {"page": -1},
            {"page_size": 0},
            {"status": "not-a-status"},
            {"source": "not-a-source"},
            {"assigned_to": "not-a-uuid"},
            {"unassigned": "maybe"},
            {"has_attachments": "maybe"},
            {"created_from": "not-a-date"},
            {"created_to": "not-a-date"},
            {"search": ""},
            {"search": "x" * 256},
        ],
    )
    async def test_invalid_query_params(
        self,
        client: AsyncClient,
        params: dict[str, Any],
    ) -> None:
        response = await client.get(INQUIRIES_URL, params=params)

        assert response.status_code == 422

    async def test_assigned_to_and_unassigned_together_is_rejected(
        self,
        client: AsyncClient,
    ) -> None:
        response = await client.get(
            INQUIRIES_URL,
            params={
                "assigned_to": str(uuid.uuid4()),
                "unassigned": "true",
            },
        )

        assert response.status_code == 422

    async def test_created_from_after_created_to_is_rejected(
        self,
        client: AsyncClient,
    ) -> None:
        response = await client.get(
            INQUIRIES_URL,
            params={
                "created_from": utc(2026, 3, 1).isoformat(),
                "created_to": utc(2026, 1, 1).isoformat(),
            },
        )

        assert response.status_code == 422

    async def test_invalid_status_among_valid_ones_is_rejected(
        self,
        client: AsyncClient,
    ) -> None:
        response = await client.get(
            INQUIRIES_URL,
            params={"status": ["new", "bogus"]},
        )

        assert response.status_code == 422


class TestListInquiriesAuth:
    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
        make_inquiry: Callable[..., Awaitable[Inquiry]],
    ) -> None:
        await make_inquiry()

        response = await anonymous_client.get(INQUIRIES_URL)

        assert response.status_code in (401, 403)
