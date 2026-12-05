from typing import Optional

import jwt
from fastapi import Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import UnauthorizedError
from app.core.security import decode_access_token
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    token: Optional[str] = Query(default=None, description="Optional bearer token for direct file downloads"),
    db: Session = Depends(get_db),
) -> User:
    raw_token = credentials.credentials if credentials else token
    if not raw_token:
        raise UnauthorizedError("Missing authentication token.")
    try:
        payload = decode_access_token(raw_token)
        user_id = payload.get("sub")
        if not user_id:
            raise UnauthorizedError("Invalid authentication token payload.")
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid or expired authentication token.") from exc

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise UnauthorizedError("User account is inactive or does not exist.")
    return user
