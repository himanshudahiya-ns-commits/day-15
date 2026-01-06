from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql://docqa:docqa_password@localhost:5432/docqa_db"
    
    # Redis
    redis_url: str = "redis://localhost:6379/0"
    
    # Upload settings
    upload_dir: str = "./uploads"
    max_upload_size: int = 52428800  # 50MB
    allowed_extensions: set = {".pdf", ".docx", ".txt"}
    
    # Application
    app_name: str = "Document Q&A System"
    debug: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()
