"""nt_user_notifications.notification_type."""
from enum import StrEnum


class NotificationType(StrEnum):
    """알림 유형."""

    SIGNUP_SUBMITTED_FOR_REVIEW = "signup_submitted_for_review"
    SIGNUP_APPROVED_BROADCAST = "signup_approved_broadcast"
    SIGNUP_REJECTED = "signup_rejected"
    DATA_MONTH_FIRST_SUBMITTED_UPSTREAM = "data_month_first_submitted_upstream"
    PCF_TRANSFER_UPSTREAM = "pcf_transfer_upstream"
    DATA_REQUEST_RECEIVED = "data_request_received"
    DATA_REQUEST_RESPONSE_RECEIVED = "data_request_response_received"

    MODIFICATION_REQUEST = "modification_request"
    MODIFICATION_DONE = "modification_done"
    MODIFICATION_RECEIVED = "modification_received"

    REMINDER_MONTHLY = "reminder_monthly"
    REMINDER_QUARTER = "reminder_quarter"
