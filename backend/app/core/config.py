from pydantic_settings import BaseSettings,SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL:str
    SECRET_KEY:str
    ALGORITHM:str="HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES:int=600

    # LLM settings — Groq, used for CV parsing
    LLM_API_KEY:str
    LLM_MODEL:str

    # Embedding settings — Jina
    EMBEDDING_API_KEY:str
    EMBEDDING_MODEL:str

    model_config=SettingsConfigDict(env_file=".env",extra="ignore")

settings=Settings()
