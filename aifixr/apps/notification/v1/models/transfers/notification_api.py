from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    recipient_user_id: int
    notification_type: str
    title: str
    body: str | None = None
    read_at: datetime | None = None
    invitation_id: int | None = None
    signup_request_id: int | None = None
    signup_request_status: str | None = None
    sup_data_submission_id: int | None = None
    reference_type: str | None = None
    reference_id: str | None = None
    created_at: datetime | None = None


class DeliverySettingIn(BaseModel):
    slack_webhook_url: str | None = None
    notification_email: str | None = None


class DeliverySettingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    slack_webhook_url: str | None = None
    notification_email: str | None = None


class ModificationRequestCreateIn(BaseModel):
    project_id: int
    product_variant_id: int
    to_supplier_id: int
    content: str = Field(..., min_length=1, max_length=8000)


class ModificationRequestCreateOut(BaseModel):
    modification_request_id: int
    notification_ids: list[int]
