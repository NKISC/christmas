from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


def _clean_text(value: str) -> str:
    return value.strip()


class PublicStatusResponse(BaseModel):
    phase: Literal["open", "waiting", "revealed"]
    approved_count: int
    approved_nicknames: list[str] = Field(default_factory=list)
    submission_deadline: str
    reveal_time: str
    event_location: str
    matching_generated: bool
    awaiting_match: bool
    server_time: str


class OtpSendRequest(BaseModel):
    email: EmailStr
    purpose: Literal["submit", "query"]

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower() if isinstance(v, str) else v


class OtpSendResponse(BaseModel):
    message: str
    cooldown_seconds: int
    expires_in_seconds: int


class SubmissionCreateRequest(BaseModel):
    email: EmailStr
    otp_code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")
    nickname: str = Field(..., min_length=1, max_length=40)
    short_description: str = Field(..., min_length=1, max_length=120)
    detailed_description: str = Field(..., min_length=1, max_length=2000)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("nickname", "short_description", "detailed_description")
    @classmethod
    def strip_required(cls, v: str) -> str:
        cleaned = _clean_text(v)
        if not cleaned:
            raise ValueError("内容不能为空")
        return cleaned


class SubmissionPublicSummary(BaseModel):
    email: str
    nickname: str
    short_description: str
    status: Literal["pending", "approved", "rejected"]
    rejection_reason: str | None = None
    image_count: int = 0
    updated_at: str


class SubmissionCreateResponse(BaseModel):
    message: str
    submission: SubmissionPublicSummary


class QueryRequest(BaseModel):
    email: EmailStr
    otp_code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower() if isinstance(v, str) else v


class RecipientInfo(BaseModel):
    nickname: str
    email: str


class GiverInfo(BaseModel):
    nickname: str
    email: str
    short_description: str


class RevealMatchInfo(BaseModel):
    give_to: RecipientInfo
    receive_from: GiverInfo


class QueryResponse(BaseModel):
    phase: Literal["open", "waiting", "revealed"]
    reveal_time: str
    event_location: str
    submission: SubmissionPublicSummary
    match: RevealMatchInfo | None = None


# ---- Admin schemas ----

class AdminLoginRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=256)


class AdminLoginResponse(BaseModel):
    token: str
    expires_in_seconds: int


class AdminSubmissionImageItem(BaseModel):
    id: int
    original_name: str
    content_type: str
    size_bytes: int
    created_at: str


class AdminSubmissionItem(BaseModel):
    id: int
    email: str
    nickname: str
    short_description: str
    detailed_description: str
    status: Literal["pending", "approved", "rejected"]
    rejection_reason: str | None = None
    reviewed_at: str | None = None
    created_at: str
    updated_at: str
    images: list[AdminSubmissionImageItem] = Field(default_factory=list)


class AdminRejectRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, v: str) -> str:
        cleaned = _clean_text(v)
        if not cleaned:
            raise ValueError("请填写拒绝原因")
        return cleaned


class AdminSettingsUpdateRequest(BaseModel):
    submission_deadline: str = Field(..., min_length=10, max_length=64)
    reveal_time: str = Field(..., min_length=10, max_length=64)
    event_location: str = Field(default="", max_length=120)


class AdminMatchRequest(BaseModel):
    allow_before_deadline: bool = False
    allow_with_pending: bool = False


class AdminAssignmentItem(BaseModel):
    giver_id: int
    giver_nickname: str
    giver_email: str
    giver_short_description: str
    receiver_id: int
    receiver_nickname: str
    receiver_email: str
    reveal_notified_at: str | None = None


class AdminOverviewResponse(BaseModel):
    phase: Literal["open", "waiting", "revealed"]
    submission_deadline: str
    reveal_time: str
    event_location: str
    matching_generated_at: str | None = None
    awaiting_match: bool
    approved_count: int
    pending_count: int
    rejected_count: int
    matched_count: int
    notified_count: int
    server_time: str
    submissions: list[AdminSubmissionItem]
    assignments: list[AdminAssignmentItem]


class AdminNotifyResponse(BaseModel):
    message: str
    sent_count: int
    failed_count: int
    already_notified_count: int
    errors: list[str] = Field(default_factory=list)
