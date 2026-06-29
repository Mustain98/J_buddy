from sqlmodel import SQLModel,Field
from datetime import datetime,timezone
from typing import Optional
import uuid

class User(SQLModel,table=True):
    __tablename__="users"

    id:str=Field(primary_key=True,default_factory=lambda:str(uuid.uuid4()))
    fullname:Optional[str]=Field(default=None)
    username:str=Field(index=True)
    email:str=Field(index=True,unique=True)
    is_active:bool=Field(default=True)
    password:str=Field(nullable=False)
    created_at:datetime=Field(default_factory=lambda:datetime.now(timezone.utc))
    updated_at:datetime=Field(default_factory=lambda:datetime.now(timezone.utc))
