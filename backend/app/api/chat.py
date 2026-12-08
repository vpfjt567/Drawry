import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_db_user
from backend.app.core.database import get_db
from backend.app.core.errors import AppError
from backend.app.models.user import User
from backend.app.schemas.chat import ChatHistoryResponse, ChatRequest, ChatResponse
from backend.app.services.chat_service import create_chat_response, get_latest_chat_history

router = APIRouter(prefix="/chat", tags=["chat"])
logger = logging.getLogger(__name__)


@router.get("/conversations/latest", response_model=ChatHistoryResponse)
def latest_chat_history(
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> ChatHistoryResponse:
    return get_latest_chat_history(db, user.id)


@router.post("", response_model=ChatResponse)
def chat_endpoint(
    request: ChatRequest,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    try:
        return create_chat_response(db, user.id, request)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except AppError:
        raise
    except Exception as error:
        logger.exception("챗봇 응답 생성 실패: user_id=%s", user.id)
        raise HTTPException(
            status_code=502,
            detail="챗봇 응답을 생성하지 못했습니다.",
        ) from error
