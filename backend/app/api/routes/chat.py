from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.exceptions import ResourceNotFoundError
from app.models.rag_chat import ChatMessage, ChatSession, SavedNote
from app.models.user import User
from app.models.video import Video
from app.schemas.rag_chat import (
    ChatAskRequest,
    ChatMessageResponse,
    ChatSessionResponse,
    SavedNoteCreate,
    SavedNoteResponse,
)
from app.services.rag.chatbot import answer_video_question

router = APIRouter(prefix="/videos", tags=["AI Video Chat & Notes"])


def _get_owned_video(db: Session, video_id: str, owner_id: str) -> Video:
    video = db.query(Video).filter(Video.id == video_id, Video.owner_id == owner_id).first()
    if not video:
        raise ResourceNotFoundError("Video not found.", code="VIDEO_NOT_FOUND")
    return video


@router.post("/{video_id}/chat", response_model=ChatMessageResponse)
def ask_video_chatbot(
    video_id: str,
    payload: ChatAskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatMessageResponse:
    video = _get_owned_video(db, video_id, current_user.id)

    session: ChatSession | None = None
    if payload.session_id:
        session = (
            db.query(ChatSession)
            .filter(
                ChatSession.id == payload.session_id,
                ChatSession.video_id == video.id,
                ChatSession.user_id == current_user.id,
            )
            .first()
        )
    if not session:
        session = ChatSession(
            video_id=video.id,
            user_id=current_user.id,
            title=payload.question[:80],
        )
        db.add(session)
        db.flush()

    history = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )

    user_msg = ChatMessage(
        session_id=session.id,
        role="user",
        mode=payload.mode,
        language=payload.language,
        content=payload.question,
    )
    db.add(user_msg)
    db.flush()

    answer = answer_video_question(
        db=db,
        video=video,
        question=payload.question,
        history=history,
        language=payload.language,
        mode=payload.mode,
    )

    assistant_msg = ChatMessage(
        session_id=session.id,
        role="assistant",
        mode=payload.mode,
        language=payload.language,
        content=answer["content"],
        video_based_answer=answer["video_based_answer"],
        additional_ai_knowledge=answer["additional_ai_knowledge"],
        sources=answer["sources"],
        not_found_in_video=answer["not_found_in_video"],
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)
    return ChatMessageResponse.model_validate(assistant_msg)


@router.get("/{video_id}/chat/sessions", response_model=list[ChatSessionResponse])
def list_chat_sessions(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ChatSessionResponse]:
    video = _get_owned_video(db, video_id, current_user.id)
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.video_id == video.id, ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc())
        .all()
    )
    return [ChatSessionResponse.model_validate(s) for s in sessions]


@router.get("/{video_id}/chat/sessions/{session_id}", response_model=ChatSessionResponse)
def get_chat_session(
    video_id: str,
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatSessionResponse:
    video = _get_owned_video(db, video_id, current_user.id)
    session = (
        db.query(ChatSession)
        .filter(
            ChatSession.id == session_id,
            ChatSession.video_id == video.id,
            ChatSession.user_id == current_user.id,
        )
        .first()
    )
    if not session:
        raise ResourceNotFoundError("Chat session not found.", code="CHAT_SESSION_NOT_FOUND")
    return ChatSessionResponse.model_validate(session)


@router.post("/{video_id}/notes", response_model=SavedNoteResponse, status_code=status.HTTP_201_CREATED)
def create_saved_note(
    video_id: str,
    payload: SavedNoteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SavedNoteResponse:
    video = _get_owned_video(db, video_id, current_user.id)
    note = SavedNote(
        video_id=video.id,
        user_id=current_user.id,
        title=payload.title.strip(),
        content=payload.content.strip(),
        timestamp_label=payload.timestamp_label,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return SavedNoteResponse.model_validate(note)


@router.get("/{video_id}/notes", response_model=list[SavedNoteResponse])
def list_saved_notes(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SavedNoteResponse]:
    video = _get_owned_video(db, video_id, current_user.id)
    notes = (
        db.query(SavedNote)
        .filter(SavedNote.video_id == video.id, SavedNote.user_id == current_user.id)
        .order_by(SavedNote.created_at.desc())
        .all()
    )
    return [SavedNoteResponse.model_validate(n) for n in notes]


@router.delete("/{video_id}/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_note(
    video_id: str,
    note_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    video = _get_owned_video(db, video_id, current_user.id)
    note = (
        db.query(SavedNote)
        .filter(
            SavedNote.id == note_id,
            SavedNote.video_id == video.id,
            SavedNote.user_id == current_user.id,
        )
        .first()
    )
    if not note:
        raise ResourceNotFoundError("Saved note not found.", code="NOTE_NOT_FOUND")
    db.delete(note)
    db.commit()
