
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ChatRequest(BaseModel):
    message: str = Field(
        ...,
        min_length=1,
        max_length=2000,
    )

    session_id: str = Field(
        default="default",
        min_length=1,
        max_length=64,
    )


class ChatResponse(BaseModel):
    user_id: str
    session_id: str
    agent: str
    answer: str
