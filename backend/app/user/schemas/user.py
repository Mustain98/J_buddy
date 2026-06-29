from pydantic import BaseModel,EmailStr
from typing import Optional

class UserCreate(BaseModel):
    email:EmailStr
    username:str
    password:str
    fullname:Optional[str]=None

class UserRead(BaseModel):
    id:str
    fullname:Optional[str]=None
    username:str
    email:EmailStr
    is_active:bool

class Token(BaseModel):
    access_token:str
    token_type:str="bearer"

class TokenData(BaseModel):
    user_id:Optional[str]=None
