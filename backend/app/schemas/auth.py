from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserRegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    full_name: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class UserPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    theme: str
    preferred_language: str
    audio_chunk_seconds: int
    frame_interval_seconds: int
    auto_extract_frames: bool
    notifications_enabled: bool
    updated_at: datetime


class UserPreferenceUpdate(BaseModel):
    theme: Optional[str] = Field(default=None, pattern="^(dark|light)$")
    preferred_language: Optional[str] = Field(default=None, min_length=2, max_length=20)
    audio_chunk_seconds: Optional[int] = Field(default=None, ge=30, le=1800)
    frame_interval_seconds: Optional[int] = Field(default=None, ge=5, le=600)
    auto_extract_frames: Optional[bool] = None
    notifications_enabled: Optional[bool] = None
