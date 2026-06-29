from datetime import datetime,timezone,timedelta

import bcrypt
from jose import jwt,JWTError

from app.core.config import settings

def hash_password(plain_pass:str)->str:
    return bcrypt.hashpw(plain_pass.encode(),bcrypt.gensalt()).decode()

def verify_password(plain_pass:str,hashed_pass:str)->bool:
    return bcrypt.checkpw(plain_pass.encode(),hashed_pass.encode())

def create_access_token(sub:str,expires_minutes:int|None=None)->str:
    expire=datetime.now(timezone.utc)+timedelta(
        minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    to_encode={"sub":str(sub),"exp":expire}
    return jwt.encode(to_encode,settings.SECRET_KEY,algorithm=settings.ALGORITHM)

def decode_token(token:str)->str|None:
    try:
        payload=jwt.decode(token,settings.SECRET_KEY,algorithms=[settings.ALGORITHM])
        return payload.get("sub")
    except JWTError:
        return None
