import io
import uuid

from httpx import AsyncClient
from pypdf import PdfReader

from app.modules.quotation.enums import ActivityAction


class TestGetQuotationVersionPDF:
    async def _create_quotation(
        self,
        client: AsyncClient,
        inquiry_id: uuid.UUID,
        payload_factory,
    ) -> uuid.UUID:
        request_payload = payload_factory()
        request_payload["inquiry_id"] = str(inquiry_id)

        response = await client.post(
            "/api/v1/admin/quotations",
            json=request_payload,
        )
        assert response.status_code == 201, response.text
        return uuid.UUID(response.json()["quotation_id"])

    async def _create_version(
        self,
        client: AsyncClient,
        quotation_id: uuid.UUID,
    ) -> uuid.UUID:
        response = await client.post(
            f"/api/v1/admin/quotations/{quotation_id}/versions",
            json={
                "discount_amount": "10.00",
                "shipping_cost": "15.00",
                "tax_amount": "5.00",
                "currency": "USD",
                "payment_terms": "30% deposit, 70% before shipment",
                "delivery_terms": "FOB Guangzhou",
                "notes": "Production begins after deposit.",
                "items": [
                    {
                        "product_id": None,
                        "product_variant_id": None,
                        "product_name": "Travel Backpack",
                        "product_code": "TB-001",
                        "description": "Water-resistant travel backpack",
                        "quantity": 2,
                        "unit_price": "100.00",
                        "discount_amount": "5.00",
                        "specifications": {"material": "Polyester"},
                    }
                ],
            },
        )
        assert response.status_code == 201, response.text
        return uuid.UUID(response.json()["version_id"])

    async def test_get_version_pdf_success(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload: dict,
    ):
        quotation_id = await self._create_quotation(
            client,
            inquiry.id,
            quotation_payload,
        )
        version_id = await self._create_version(client, quotation_id)

        response = await client.get(
            f"/api/v1/admin/quotations/{quotation_id}/versions/{version_id}/pdf"
        )

        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == "application/pdf"
        assert response.content.startswith(b"%PDF")
        assert (
            f"quotation-{quotation_id}-version-{version_id}.pdf"
            in response.headers["content-disposition"]
        )

    async def test_get_version_pdf_quotation_not_found(
        self,
        client: AsyncClient,
    ):
        response = await client.get(
            f"/api/v1/admin/quotations/{uuid.uuid4()}/versions/{uuid.uuid4()}/pdf"
        )

        assert response.status_code == 404

    async def test_get_version_pdf_version_not_found(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload: dict,
    ):
        quotation_id = await self._create_quotation(
            client,
            inquiry.id,
            quotation_payload,
        )

        response = await client.get(
            f"/api/v1/admin/quotations/{quotation_id}/versions/{uuid.uuid4()}/pdf"
        )

        assert response.status_code == 404

    async def test_get_version_pdf_version_from_another_quotation(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload: dict,
    ):
        first_quotation_id = await self._create_quotation(
            client,
            inquiry.id,
            quotation_payload,
        )
        second_quotation_id = await self._create_quotation(
            client,
            inquiry.id,
            quotation_payload,
        )

        version_id = await self._create_version(client, first_quotation_id)

        response = await client.get(
            f"/api/v1/admin/quotations/{second_quotation_id}/versions/{version_id}/pdf"
        )

        assert response.status_code == 404

    async def test_get_version_pdf_requires_authentication(
        self,
        anonymous_client: AsyncClient,
    ):
        response = await anonymous_client.get(
            f"/api/v1/admin/quotations/{uuid.uuid4()}/versions/{uuid.uuid4()}/pdf"
        )

        assert response.status_code == 401

    async def test_get_version_pdf_content(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
    ):
        quotation_id = await self._create_quotation(
            client,
            inquiry.id,
            quotation_payload,
        )
        version_id = await self._create_version(client, quotation_id)

        response = await client.get(
            f"/api/v1/admin/quotations/{quotation_id}/versions/{version_id}/pdf"
        )

        assert response.status_code == 200

        reader = PdfReader(io.BytesIO(response.content))
        pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)

        assert pdf_text
        assert "Travel Backpack" in pdf_text
        assert "USD" in pdf_text
        assert "FOB Guangzhou" in pdf_text
        assert "30% deposit" in pdf_text

    async def test_get_version_pdf_deleted_quotation(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
    ):
        quotation_id = await self._create_quotation(
            client,
            inquiry.id,
            quotation_payload,
        )
        version_id = await self._create_version(client, quotation_id)

        delete_response = await client.delete(
            f"/api/v1/admin/quotations/{quotation_id}"
        )
        assert delete_response.status_code in (200, 204)

        response = await client.get(
            f"/api/v1/admin/quotations/{quotation_id}/versions/{version_id}/pdf"
        )

        assert response.status_code == 404
