from app.modules.inquiry.enums import InquiryStatus

INQUIRY_STATUS_TRANSITIONS: dict[InquiryStatus, frozenset[InquiryStatus]] = {
    InquiryStatus.NEW: frozenset(
        {
            InquiryStatus.IN_PROGRESS,
            InquiryStatus.SPAM,
            InquiryStatus.CLOSED,
        }
    ),
    InquiryStatus.IN_PROGRESS: frozenset(
        {
            InquiryStatus.QUOTED,
            InquiryStatus.LOST,
            InquiryStatus.SPAM,
            InquiryStatus.CLOSED,
        }
    ),
    InquiryStatus.QUOTED: frozenset(
        {
            InquiryStatus.IN_PROGRESS,
            InquiryStatus.WON,
            InquiryStatus.LOST,
            InquiryStatus.CLOSED,
        }
    ),
    InquiryStatus.WON: frozenset({InquiryStatus.CLOSED}),
    InquiryStatus.LOST: frozenset(
        {
            InquiryStatus.IN_PROGRESS,
            InquiryStatus.CLOSED,
        }
    ),
    InquiryStatus.SPAM: frozenset({InquiryStatus.NEW}),
    InquiryStatus.CLOSED: frozenset({InquiryStatus.IN_PROGRESS}),
}


def can_transition(
    current: InquiryStatus,
    requested: InquiryStatus,
) -> bool:
    return requested in INQUIRY_STATUS_TRANSITIONS.get(current, frozenset())