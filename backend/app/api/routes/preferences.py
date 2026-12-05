from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.models.user_preference import UserPreference
from app.schemas.auth import UserPreferenceResponse, UserPreferenceUpdate

router = APIRouter(prefix="/preferences", tags=["User Preferences"])


def _get_or_create_prefs(db: Session, user_id: str) -> UserPreference:
    prefs = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
    if not prefs:
        prefs = UserPreference(user_id=user_id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


@router.get("", response_model=UserPreferenceResponse)
def get_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserPreferenceResponse:
    prefs = _get_or_create_prefs(db, current_user.id)
    return UserPreferenceResponse.model_validate(prefs)


@router.put("", response_model=UserPreferenceResponse)
def update_preferences(
    payload: UserPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserPreferenceResponse:
    prefs = _get_or_create_prefs(db, current_user.id)
    update_data = payload.model_dump(exclude_unset=True)
    for field_name, value in update_data.items():
        setattr(prefs, field_name, value)
    db.commit()
    db.refresh(prefs)
    return UserPreferenceResponse.model_validate(prefs)
