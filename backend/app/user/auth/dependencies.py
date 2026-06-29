from fastapi import Depends,HTTPException,status
from fastapi.security import OAuth2PasswordBearer
from sqlmodel import Session

from app.core.database import get_session
from app.core.security import decode_token
from app.user.models.user import User

oauth2_scheme=OAuth2PasswordBearer(tokenUrl="/auth/login")

def get_current_user(
    token:str=Depends(oauth2_scheme),
    session:Session=Depends(get_session),
)->User:
    creds_error=HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate":"Bearer"},
    )
    user_id=decode_token(token)
    if user_id is None:
        raise creds_error
    user=session.get(User,user_id)
    if user is None or not user.is_active:
        raise creds_error
    return user
