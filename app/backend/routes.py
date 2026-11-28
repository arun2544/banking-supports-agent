
from fastapi import APIRouter, Depends, HTTPException

from app.backend.schemas import (
    LoginRequest,
    TokenResponse,
    ChatRequest,
    ChatResponse,
)

from app.backend.auth import (
    authenticate_user,
    create_access_token,
    get_current_user,
)

from app.agents.graph import chat


router = APIRouter()


@router.post("/login", response_model=TokenResponse)
def login(request: LoginRequest):
    user_id = authenticate_user(
        request.username,
        request.password,
    )

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
        )

    token = create_access_token(user_id)

    return TokenResponse(access_token=token)


@router.post("/chat", response_model=ChatResponse)
def chat_endpoint(
    request: ChatRequest,
    user_id: str = Depends(get_current_user),
):
    result = chat(
        user_id=user_id,
        question=request.message,
        session_id=request.session_id,
    )

    return ChatResponse(
        user_id=user_id,
        session_id=request.session_id,
        agent=result["agent"],
        answer=result["answer"],
    )


@router.get("/health")
def health():
    return {"status": "ok"}
