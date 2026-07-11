from pathlib import Path

from pydantic_settings import BaseSettings,SettingsConfigDict
from pydantic import AliasChoices, Field, field_validator

ENV_FILE=Path(__file__).resolve().parents[2]/".env"

class Settings(BaseSettings):
    DATABASE_URL:str

    REDIS_URL:str

    SECRET_KEY:str
    ALGORITHM:str="HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES:int=600

    # LLM settings — Groq, used for CV parsing
    LLM_API_KEY:str
    LLM_MODEL:str
    # Chat agent model — must be a tool-calling-capable Groq model. Defaults to LLM_MODEL.
    AGENT_MODEL:str|None=None
    FALLBACK_MODEL:str|None=None

    # Embedding settings — Jina
    EMBEDDING_API_KEY:str
    EMBEDDING_MODEL:str

    # Supabase Storage — original CV files live in a private bucket.
    # Empty defaults so the app still boots without them; storage.py raises a clear
    # error on first use if unset.
    SUPABASE_URL:str=""
    SUPABASE_SERVICE_KEY:str=""
    SUPABASE_CV_BUCKET:str="cvs"

    JSEARCH_API_KEYS:list[str]=Field(validation_alias=AliasChoices("JSEARCH_API_KEYS"))
    jsearch_URL:str
    
    @field_validator("JSEARCH_API_KEYS",mode="before")
    @classmethod
    def parse_api_keys(cls,value):
        if isinstance(value,str):
            return[key.strip() for key in value.split(',') if key.strip()]
        return value

    model_config=SettingsConfigDict(env_file=ENV_FILE,extra="ignore",enable_decoding=False)

settings=Settings()
