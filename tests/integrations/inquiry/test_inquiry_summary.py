import pytest
from httpx import AsyncClient

from app.modules.inquiry.enums import InquiryStatus

from .conftest import INQUIRIES_URL, InquiryFactory, utc

pytestmark = pytest.mark.asyncio

SUMMARY_URL = f"{INQUIRIES_URL}/summary"

ALL_STATUSES = [status.value for status in InquiryStatus]


def _counts(response) -> dict[str, int]:
    return {item["status"]: item["count"] for item in response.json()["status_counts"]}


class TestInquirySummarySuccess:
    async def test_empty_summary(self, client: AsyncClient) -> None:
        response = await client.get(SUMMARY_URL)

        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 0
        assert _counts(response) == {status: 0 for status in ALL_STATUSES}

    async def test_response_shape(self, client: AsyncClient) -> None:
        response = await client.get(SUMMARY_URL)

        body = response.json()
        assert set(body) == {"total", "status_counts"}
        for item in body["status_counts"]:
            assert set(item) == {"status", "count"}

    async def test_lists_every_status_in_enum_order(
        self,
        client: AsyncClient,
    ) -> None:
        response = await client.get(SUMMARY_URL)

        statuses = [item["status"] for item in response.json()["status_counts"]]
        assert statuses == ALL_STATUSES

    async def test_counts_inquiries_per_status(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        for _ in range(3):
            await make_inquiry(status=InquiryStatus.NEW)
        for _ in range(2):
            await make_inquiry(status=InquiryStatus.QUOTED)
        await make_inquiry(status=InquiryStatus.WON)

        response = await client.get(SUMMARY_URL)

        expected = {status: 0 for status in ALL_STATUSES}
        expected.update({"new": 3, "quoted": 2, "won": 1})
        assert _counts(response) == expected

    async def test_total_is_sum_of_all_statuses(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        for status in InquiryStatus:
            await make_inquiry(status=status)
        await make_inquiry(status=InquiryStatus.NEW)

        response = await client.get(SUMMARY_URL)

        body = response.json()
        assert body["total"] == len(InquiryStatus) + 1
        assert body["total"] == sum(item["count"] for item in body["status_counts"])

    async def test_statuses_without_inquiries_report_zero(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(status=InquiryStatus.SPAM)

        response = await client.get(SUMMARY_URL)

        counts = _counts(response)
        assert counts["spam"] == 1
        assert all(count == 0 for status, count in counts.items() if status != "spam")


class TestInquirySummaryDeletedInquiries:
    async def test_soft_deleted_inquiries_are_excluded(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(status=InquiryStatus.NEW)
        await make_inquiry(status=InquiryStatus.NEW, deleted_at=utc(2026, 1, 1))
        await make_inquiry(status=InquiryStatus.WON, deleted_at=utc(2026, 1, 1))

        response = await client.get(SUMMARY_URL)

        body = response.json()
        assert body["total"] == 1
        assert _counts(response)["new"] == 1
        assert _counts(response)["won"] == 0

    async def test_only_deleted_inquiries_gives_empty_summary(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry(deleted_at=utc(2026, 1, 1))

        response = await client.get(SUMMARY_URL)

        assert response.json()["total"] == 0

    async def test_reflects_delete_and_restore(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(status=InquiryStatus.QUOTED)
        url = f"{INQUIRIES_URL}/{inquiry.id}"

        before = await client.get(SUMMARY_URL)
        await client.delete(url)
        deleted = await client.get(SUMMARY_URL)
        await client.post(f"{url}/restore")
        restored = await client.get(SUMMARY_URL)

        assert _counts(before)["quoted"] == 1
        assert _counts(deleted)["quoted"] == 0
        assert deleted.json()["total"] == 0
        assert _counts(restored)["quoted"] == 1
        assert restored.json()["total"] == 1


class TestInquirySummaryReflectsChanges:
    async def test_reflects_status_update(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(status=InquiryStatus.NEW)

        before = await client.get(SUMMARY_URL)
        await client.patch(
            f"{INQUIRIES_URL}/{inquiry.id}/status",
            json={"status": "in_progress"},
        )
        after = await client.get(SUMMARY_URL)

        assert _counts(before)["new"] == 1
        assert _counts(before)["in_progress"] == 0
        assert _counts(after)["new"] == 0
        assert _counts(after)["in_progress"] == 1
        assert after.json()["total"] == 1

    async def test_reflects_new_public_style_data(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        before = await client.get(SUMMARY_URL)
        await make_inquiry(status=InquiryStatus.NEW)
        await make_inquiry(status=InquiryStatus.NEW)
        after = await client.get(SUMMARY_URL)

        assert before.json()["total"] == 0
        assert after.json()["total"] == 2


class TestInquirySummaryRouting:
    async def test_summary_is_not_treated_as_inquiry_id(
        self,
        client: AsyncClient,
    ) -> None:
        response = await client.get(SUMMARY_URL)

        assert response.status_code == 200
        assert "status_counts" in response.json()

    @pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
    async def test_only_get_is_allowed(
        self,
        client: AsyncClient,
        method: str,
    ) -> None:
        response = await getattr(client, method)(SUMMARY_URL)

        assert response.status_code in (404, 405, 422)
        assert response.status_code != 200


class TestInquirySummaryAuth:
    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        await make_inquiry()

        response = await anonymous_client.get(SUMMARY_URL)

        assert response.status_code in (401, 403)