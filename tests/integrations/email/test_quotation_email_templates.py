from datetime import UTC, datetime

from app.modules.notification.dependencies.email_renderer import (
    get_email_renderer,
)


def test_render_quotation_send_email_templates() -> None:
    renderer = get_email_renderer()

    expires_at = datetime(2027, 1, 15, 12, 30, tzinfo=UTC)

    email = renderer.render(
        "quotation/send",
        {
            "quotation_number": "QT-2026-0001",
            "customer_name": "John Smith",
            "company_name": "Example Manufacturing",
            "currency": "USD",
            "total": "1,250.00",
            "access_url": "https://example.com/quotation?token=test-token",
            "expires_at": expires_at,
        },
    )

    assert email.subject == (
        "Quotation QT-2026-0001 from Example Manufacturing"
    )

    assert "Your Quotation Is Ready" in email.html_content
    assert "John Smith" in email.html_content
    assert "USD 1,250.00" in email.html_content
    assert "https://example.com/quotation?token=test-token" in email.html_content

    assert "QT-2026-0001" in email.text_content
    assert "John Smith" in email.text_content
    assert "USD 1,250.00" in email.text_content
    assert "https://example.com/quotation?token=test-token" in email.text_content