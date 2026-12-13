from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field

from stacksprout.auth import RoleType


class ToggleEnabledRequest(BaseModel):
    enabled: bool


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    username: str = Field(min_length=2, max_length=48)
    password: str = Field(min_length=6, max_length=128)
    tenant_name: str = ""
    invite_token: str = ""
    join_token: str = ""
    accept_terms: bool = False
    terms_version: str = Field(default="", max_length=40)


class MergedLoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = True
    username: str = Field(default="", max_length=48)
    tenant_name: str = ""
    invite_token: str = ""
    join_token: str = ""
    accept_terms: bool = False
    terms_version: str = Field(default="", max_length=40)


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=8, max_length=256)


class ResendVerificationRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)


class PasskeyVerifyRequest(BaseModel):
    id: str = Field(min_length=8, max_length=512)
    response: dict[str, str]
    name: str = "Passkey"


class WorkspaceInviteRequest(BaseModel):
    email: str = ""
    username: str = ""
    role: str = "member"


class JoinLinkCreateRequest(BaseModel):
    role: str = "member"
    expires_in_days: int = Field(default=7, ge=1, le=30)
    max_uses: int = Field(default=1, ge=1, le=100)


class JoinLinkRedeemRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)


class CollectionAccessRequest(BaseModel):
    mode: str = "inherit"
    grants: dict[str, str] = Field(default_factory=dict)


class IdentityConfigUpdate(BaseModel):
    public_base_url: str | None = None
    oauth: dict[str, Any] = Field(default_factory=dict)
    smtp: dict[str, Any] = Field(default_factory=dict)


class SmtpTestDraft(BaseModel):
    enabled: bool | None = None
    host: str | None = None
    port: int | None = None
    username: str | None = None
    password: str | None = None
    clear_password: bool = False
    from_address: str | None = None
    from_name: str | None = None
    security: str | None = None


class SmtpTestRequest(BaseModel):
    to: str = ""
    smtp: SmtpTestDraft | None = None


class PasswordResetSendRequest(BaseModel):
    account: str = Field(min_length=1, max_length=120)


class PasswordResetConfirmRequest(BaseModel):
    account: str = Field(min_length=1, max_length=120)
    code: str = Field(min_length=6, max_length=6)
    new_password: str = ""


class InviteRespondRequest(BaseModel):
    invite_id: str = Field(min_length=4, max_length=40)
    reason: str = Field(default="", max_length=280)


class ImChannelUpsert(BaseModel):
    platform: str
    name: str = ""
    mode: str = ""
    enabled: bool = True
    collection_name: str = ""
    locale: str = "en"
    credentials: dict[str, str] = Field(default_factory=dict)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = True


class CreateTenantRequest(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    plan: str = "team"


class UpdateTenantRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=60)
    plan: str | None = None


class SwitchTenantRequest(BaseModel):
    tenant_id: str = Field(min_length=1)


class UpdateProfileRequest(BaseModel):
    username: str | None = Field(default=None, min_length=2, max_length=48)
    bio: str | None = Field(default=None, max_length=280)
    title: str | None = Field(default=None, max_length=64)
    avatar_color: str | None = Field(default=None, max_length=16)
    avatar_url: str | None = Field(default=None, max_length=300)
    profile_visibility: str | None = None
    people_enabled: bool | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=6, max_length=128)
    revoke_other_sessions: bool = False


class AdminCreateUserRequest(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    username: str = Field(min_length=2, max_length=48)
    password: str = Field(min_length=6, max_length=128)
    role: RoleType = "member"
    tenant_ids: list[str] = Field(default_factory=list)
    tenant_roles: dict[str, RoleType] = Field(default_factory=dict)


class AdminUpdateUserRequest(BaseModel):
    role: RoleType | None = None
    is_active: bool | None = None
    tenant_id: str | None = None
    tenant_ids: list[str] | None = None
    tenant_roles: dict[str, RoleType] | None = None


class AdminPolicyUpdateRequest(BaseModel):
    allow_open_signup: bool | None = None
    default_signup_role: str | None = None
    min_password_length: int | None = None
    session_ttl_hours: int | None = None
    allowed_email_domains: list[str] | None = None
    allow_workspace_creation: bool | None = None


_INVALID_COLLECTION_CHARS_RE = re.compile(r"[/\\?#%\x00-\x1f\x7f]")
