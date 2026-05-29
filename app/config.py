import os

class Settings:
    # Infrastructure configuration
    MOCK_INFRA: bool = os.getenv("MOCK_INFRA", "true").lower() == "true"
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///infraagent.db")
    
    # LLM configuration
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "mock")  # Options: mock, openai, gemini
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    
    # K8s settings
    ALLOWED_NAMESPACES: list[str] = [
        ns.strip() for ns in os.getenv("ALLOWED_NAMESPACES", "production,staging,default").split(",")
    ]
    
    # Web / API settings
    API_PORT: int = int(os.getenv("API_PORT", "8000"))
    API_HOST: str = os.getenv("API_HOST", "127.0.0.1")

settings = Settings()
