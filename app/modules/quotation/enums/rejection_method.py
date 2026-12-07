from enum import StrEnum


class RejectionMethod(StrEnum):
    WEB_LINK = "web_link"
    EMAIL_REPLY = "email_reply"
    PHONE = "phone"
    MANUAL = "manual"
