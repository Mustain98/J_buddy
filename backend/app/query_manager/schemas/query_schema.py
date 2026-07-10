from datetime import datetime,timezone
from typing import List

from pydantic import BaseModel,Field

class GeneratedQuery(BaseModel):
    query:str
    priority:int=1
    reason:str="ai generated"

class GeneratedQueries(BaseModel):
    queries:List[GeneratedQuery]=Field(default_factory=list)

class QueryRead(BaseModel):
    id:str
    query:str
    priority:int
    source:str
    reason:str
    created_at:datetime
    updated_at:datetime

    model_config={"from_attributes":True}