from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ==========================================
    # Application
    # ==========================================

    APP_NAME: str = "AlgoVerse API"
    APP_VERSION: str = "v1"
    DEBUG: bool = True

    API_V1_PREFIX: str = "/api/v1"

    # ==========================================
    # Database
    # ==========================================

    DATABASE_URL: str
    ALEMBIC_DATABASE_URL: str | None = None
    TEST_DATABASE_URL: str | None = None
    ALLOW_TEST_ON_REMOTE: bool = False

    @property
    def alembic_url(self) -> str:
        return self.ALEMBIC_DATABASE_URL or self.DATABASE_URL

    # ==========================================
    # JWT Authentication
    # ==========================================

    SECRET_KEY: str
    ALGORITHM: str = "HS256"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # ==========================================
    # Email OTP
    # ==========================================

    EMAIL_OTP_EXPIRE_MINUTES: int = 10
    EMAIL_OTP_MAX_ATTEMPTS: int = 5

    EMAIL_HOST: str = ""
    EMAIL_PORT: int = 587
    EMAIL_USERNAME: str = ""
    EMAIL_PASSWORD: str = ""
    EMAIL_FROM: str = ""
    EMAIL_FROM_NAME: str = "AlgoVerse"
    EMAIL_USE_TLS: bool = True

    EMAIL_OTP_RESEND_COOLDOWN_SECONDS: int = 60


    # ==========================================
    # Teacher Invitations
    # ==========================================

    TEACHER_INVITATION_EXPIRE_HOURS: int = 48

    TEACHER_INVITATION_BASE_URL: str = (
        "http://localhost:3000/teacher-invitation"
    )


    # ==========================================
    # Firebase
    # ==========================================

    FIREBASE_CREDENTIALS_PATH: str = "firebase-service-account.json"

    # ==========================================
    # Code Execution Engine (Judge0)
    # ==========================================

    JUDGE0_API_URL: str = ""

    # ==========================================
    # AI Mentorship & Tutor
    # ==========================================

    AI_PROVIDER: str = "gemini"  # "gemini", "openai", "disabled"
    AI_API_KEY: str = ""
    AI_MODEL: str = "gemini-2.5-flash"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    AI_MAX_HINTS_PER_LESSON: int = 10
    AI_RATE_LIMIT_PER_MINUTE: int = 3

    # ==========================================
    # Supabase Storage (Backend Only)
    # ==========================================
    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""

    @property
    def effective_gemini_api_key(self) -> str:
        return (self.GEMINI_API_KEY or self.AI_API_KEY or "").strip()

    @property
    def effective_gemini_model(self) -> str:
        model = (self.GEMINI_MODEL or self.AI_MODEL or "gemini-2.5-flash").strip()
        if model in ("gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-pro", "gemini-1.0-pro"):
            return "gemini-2.5-flash"
        return model

    # ==========================================
    # Settings
    # ==========================================

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
