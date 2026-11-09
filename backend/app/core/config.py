"""KisanSaathi-AI Application Configuration.

Defines Pydantic Settings loaded from environment variables and .env,
including SecretStr credentials, live credential validation, dummy key detection,
CORS parsing, and database URL driver normalization.
"""

from functools import lru_cache
import json
import os
from pathlib import Path
import re
from typing import Any, List, Literal, Optional, Set, Union

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# --------------------------------------------------------------------------
# Dummy Key & Placeholder Pattern Definitions
# --------------------------------------------------------------------------
DUMMY_KEY_PATTERNS: Set[str] = {
    "YOUR_API_KEY_HERE",
    "YOUR_API_KEY_ID_HERE",
    "YOUR_GEMINI_KEY_HERE",
    "YOUR_KEY_HERE",
    "PLACEHOLDER",
    "DUMMY",
    "TEST",
    "TEST_KEY",
    "CHANGEME",
    "CHANGE_ME",
    "XXX",
    "TODO",
    "NONE",
    "NULL",
    "NIL",
    "N/A",
    "UNDEFINED",
    "DEFAULT",
    "EXAMPLE",
    "API_KEY",
    "API_KEY_HERE",
    "MY_API_KEY",
}

DUMMY_SUBSTRING_PATTERNS: tuple[str, ...] = (
    "YOUR_",
    "PLACEHOLDER",
    "CHANGE_ME",
    "CHANGEME",
    "SK-XXX",
    "SK-DUMMY",
    "SK-TEST",
    "DUMMY",
)


def is_dummy_value(val: Union[str, SecretStr, None]) -> bool:
    """Check if a string or SecretStr is empty or matches known dummy placeholders.

    Detects:
    1. Empty, whitespace-only, or None credentials.
    2. Placeholders wrapped in angle brackets or quotes (e.g. `<YOUR_API_KEY_HERE>`, `<API_KEY>`).
    3. Exact matching against known dummy keywords (NONE, NULL, PLACEHOLDER, CHANGEME, etc.).
    4. Substrings and prefixes (e.g. `sk-xxx`, `sk-dummy`, `sk-test-1234`, `dummy-key`, `YOUR_...`).
    5. Tokens starting or ending with standard placeholder keywords (`API_KEY`).
    """
    if val is None:
        return True
    if isinstance(val, SecretStr):
        raw = val.get_secret_value().strip()
    else:
        raw = str(val).strip()
    if not raw:
        return True

    # 1. Detect template variables enclosed in angle brackets: `<YOUR_KEY>` or `<...>`
    if raw.startswith("<") and raw.endswith(">"):
        return True

    # 2. Normalize by stripping quotes/brackets/whitespace and uppercasing
    normalized = raw.strip("<>\"'[]{} ").upper()
    if not normalized:
        return True

    # 3. Exact dictionary match
    if normalized in DUMMY_KEY_PATTERNS:
        return True

    # 4. Pattern & Prefix Substring checks
    for sub in DUMMY_SUBSTRING_PATTERNS:
        if sub in normalized:
            return True

    # 5. Standalone or boundary keyword checks
    if normalized.startswith("API_KEY") or normalized.endswith("_API_KEY"):
        return True

    return False


class SecretDatabaseUrl(SecretStr, str):
    """Secure database connection URL that prevents credential leakage in repr, str, and model dumps.

    Inherits from both `SecretStr` and `str` to achieve:
    1. Strict Zero-Leakage: `repr()` and `str()` return `'**********'`, and Pydantic serialization
       masks credentials in `model_dump()` and `model_dump_json()`.
    2. Backwards Compatibility: Supports direct string comparisons (`== "postgresql+asyncpg://..."`)
       and string operations required by existing test suites.
    3. SQLAlchemy Compatibility: Directly passes `isinstance(url, str)` checks in SQLAlchemy's
       `make_url()` and `create_async_engine()` without requiring manual conversion.
    """

    def __new__(cls, value: Union[str, SecretStr] = "") -> "SecretDatabaseUrl":
        raw = value.get_secret_value() if isinstance(value, SecretStr) else str(value)
        return str.__new__(cls, raw)

    def __init__(self, value: Union[str, SecretStr] = "") -> None:
        raw = value.get_secret_value() if isinstance(value, SecretStr) else str(value)
        SecretStr.__init__(self, raw)

    def __repr__(self) -> str:
        return "SecretDatabaseUrl('**********')"

    def __str__(self) -> str:
        return "**********"

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, str):
            return self.get_secret_value() == other
        if isinstance(other, SecretStr):
            return self.get_secret_value() == other.get_secret_value()
        return super().__eq__(other)

    def __hash__(self) -> int:
        return hash(self.get_secret_value())

    def lower(self) -> str:
        return self.get_secret_value().lower()

    def __contains__(self, item: str) -> bool:
        return item in self.get_secret_value()

    def startswith(self, prefix: Any, *args: Any) -> bool:
        return self.get_secret_value().startswith(prefix, *args)

    def endswith(self, suffix: Any, *args: Any) -> bool:
        return self.get_secret_value().endswith(suffix, *args)

    def split(self, *args: Any, **kwargs: Any) -> Any:
        return self.get_secret_value().split(*args, **kwargs)

    def replace(self, *args: Any, **kwargs: Any) -> Any:
        return self.get_secret_value().replace(*args, **kwargs)


class Settings(BaseSettings):
    """Central application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=os.getenv("ENV_FILE", ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --------------------------------------------------------------------------
    # 1. Application & Environment Configuration
    # --------------------------------------------------------------------------
    APP_NAME: str = "KisanSaathi AI"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "staging", "production", "test"] = Field(
        default="development",
        description="Runtime environment tier",
        validation_alias="APP_ENV",
    )
    DEBUG: bool = Field(default=False, description="Debug mode flag")
    API_V1_PREFIX: str = "/api/v1"

    # CORS Origins (accepts JSON list string or comma-separated string)
    CORS_ORIGINS: List[str] = Field(
        default=[
            "http://localhost:3000",
            "http://localhost:5173",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5173",
        ],
        description="Allowed CORS origin domains",
    )

    # --------------------------------------------------------------------------
    # 2. Integrity & Mock Fallback Mode
    # --------------------------------------------------------------------------
    INTEGRITY_MODE: Literal["development", "production", "test"] = Field(
        default="development",
        description="Controls credential enforcement and mock service availability",
    )

    # --------------------------------------------------------------------------
    # 3. Gnani AI Model Platform (Prisma v2.5, Timbre v2.5, Evon v3.3)
    # --------------------------------------------------------------------------
    GNANI_API_KEY: SecretStr = Field(
        default=SecretStr(""),
        description="API Key ID for Gnani Vachana Speech Platform",
    )
    GNANI_STT_URL: str = Field(
        default="https://api.vachana.ai/stt/v3",
        description="Prisma v2.5 / v3.0 REST STT endpoint",
    )
    GNANI_TTS_URL: str = Field(
        default="https://api.vachana.ai/api/v1/tts/inference",
        description="Timbre v2.5 / v3.0 REST TTS endpoint",
    )
    GNANI_STT_MODEL: str = Field(
        default="prisma-v2.5",
        description="Speech recognition model identifier: Prisma v2.5",
    )
    GNANI_TTS_MODEL: str = Field(
        default="timbre-v2.5",
        description="Speech synthesis model identifier: Timbre v2.5",
    )
    GNANI_EVON_MODEL: str = Field(
        default="gnani/gnani-evon-v3.3-30B-A3B",
        description="Open-weight LLM reasoning model identifier: Evon v3.3",
    )
    GNANI_EVON_URL: str = Field(
        default="http://localhost:8000/v1",
        description="vLLM / HuggingFace OpenAI-compatible inference endpoint for Evon v3.3",
    )
    LLM_PROVIDER: str = Field(
        default="evon-v3.3",
        description="Active LLM reasoning model provider: 'evon-v3.3', 'gemini', or 'mock'",
    )
    GNANI_TTS_VOICE: str = Field(
        default="Nalini",
        description="Voice persona: Nalini (F), Deepak (M), etc.",
    )
    DEFAULT_LANGUAGE: str = Field(
        default="hi-IN",
        description="Default BCP-47 language code",
    )
    GNANI_TIMEOUT_SECONDS: float = Field(
        default=30.0,
        description="HTTP client timeout for Gnani requests",
    )
    GNANI_STT_CONCURRENCY: int = Field(
        default=1,
        description="Maximum concurrent external HTTP requests to Gnani STT API",
    )
    GNANI_STT_MAX_RETRIES: int = Field(
        default=3,
        description="Maximum retry attempts on HTTP 429 rate limit from Gnani STT",
    )
    GNANI_STT_RETRY_BACKOFF: float = Field(
        default=0.4,
        description="Initial backoff seconds for exponential retry on HTTP 429",
    )
    GNANI_TTS_CONCURRENCY: int = Field(
        default=2,
        description="Maximum concurrent external HTTP requests to Gnani TTS API",
    )

    # --------------------------------------------------------------------------
    # 4. Google Gemini API (Reasoning & Multimodal Vision)
    # --------------------------------------------------------------------------
    GEMINI_API_KEY: SecretStr = Field(
        default=SecretStr(""),
        description="Google Gemini API key for agricultural reasoning and crop disease vision",
    )
    GEMINI_MODEL: str = Field(
        default="gemini-2.5-flash",
        description="Gemini model for agricultural reasoning and voice response script generation",
    )
    GEMINI_VISION_MODEL: str = Field(
        default="gemini-2.5-flash",
        description="Gemini model for plant pathology image analysis",
    )
    GEMINI_TIMEOUT_SECONDS: float = Field(
        default=30.0,
        description="Timeout for Gemini API requests",
    )

    # --------------------------------------------------------------------------
    # 5. Database (PostgreSQL / SQLite Fallback)
    # --------------------------------------------------------------------------
    DATABASE_URL: SecretDatabaseUrl = Field(
        default=SecretDatabaseUrl("sqlite+aiosqlite:///./data/kisansaathi.db"),
        description="SQLAlchemy async connection string (postgresql+asyncpg:// or sqlite+aiosqlite://)",
    )
    DB_POOL_SIZE: int = Field(default=10, description="SQLAlchemy connection pool size")
    DB_MAX_OVERFLOW: int = Field(default=20, description="Max overflow connections")
    DB_POOL_PRE_PING: bool = Field(
        default=True,
        description="Enable connection pre-ping to detect disconnects",
    )

    # --------------------------------------------------------------------------
    # 6. ChromaDB & Multilingual Embeddings (RAG)
    # --------------------------------------------------------------------------
    CHROMA_PERSIST_DIRECTORY: str = Field(
        default="./data/chroma",
        description="Filesystem directory for ChromaDB vector store persistence",
        validation_alias="CHROMA_PERSIST_DIR",
    )
    CHROMA_COLLECTION_NAME: str = Field(
        default="kisan_agricultural_kb",
        description="ChromaDB collection name",
    )
    EMBEDDING_MODEL_NAME: str = Field(
        default="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        description="HuggingFace model for cross-lingual Hindi-English embeddings",
    )

    # --------------------------------------------------------------------------
    # 7. Open-Meteo Weather API
    # --------------------------------------------------------------------------
    OPEN_METEO_BASE_URL: str = Field(
        default="https://api.open-meteo.com/v1/forecast",
        description="Open-Meteo forecast API base URL (Keyless)",
    )
    OPEN_METEO_GEO_URL: str = Field(
        default="https://geocoding-api.open-meteo.com/v1/search",
        description="Open-Meteo geocoding search URL (Keyless)",
    )
    OPEN_METEO_TIMEOUT_SECONDS: float = Field(
        default=10.0,
        description="Timeout for weather requests",
    )

    # --------------------------------------------------------------------------
    # 8. Storage & Safety Limits
    # --------------------------------------------------------------------------
    MAX_AUDIO_SIZE_BYTES: int = Field(
        default=10 * 1024 * 1024,
        description="Max audio payload (10 MB)",
    )
    MAX_IMAGE_SIZE_BYTES: int = Field(
        default=10 * 1024 * 1024,
        description="Max image payload (10 MB)",
    )
    AUDIO_UPLOAD_DIR: str = Field(
        default="./data/audio_uploads",
        description="Temporary audio storage directory",
    )

    # --------------------------------------------------------------------------
    # Field Validators
    # --------------------------------------------------------------------------
    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str], Any]) -> List[str]:
        if isinstance(v, str):
            v_stripped = v.strip()
            if v_stripped.startswith("[") and v_stripped.endswith("]"):
                try:
                    parsed = json.loads(v_stripped)
                    if isinstance(parsed, list):
                        return [str(i).strip() for i in parsed if str(i).strip()]
                except Exception:
                    pass
            return [i.strip() for i in v_stripped.split(",") if i.strip()]
        if isinstance(v, (list, tuple)):
            return [str(i).strip() for i in v if str(i).strip()]
        return []

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def validate_database_url(cls, v: Any) -> SecretDatabaseUrl:
        if v is None:
            raise ValueError("DATABASE_URL must not be empty.")
        if isinstance(v, SecretStr):
            raw = v.get_secret_value().strip()
        else:
            raw = str(v).strip()
        if not raw:
            raise ValueError("DATABASE_URL must not be empty.")
        # Auto-normalize standard postgresql:// to async driver postgresql+asyncpg://
        if raw.startswith("postgresql://"):
            raw = raw.replace("postgresql://", "postgresql+asyncpg://", 1)
        return SecretDatabaseUrl(raw)

    @field_validator("CHROMA_PERSIST_DIRECTORY")
    @classmethod
    def validate_chroma_dir(cls, v: str) -> str:
        try:
            resolved_path = Path(v).resolve()
            resolved_path.mkdir(parents=True, exist_ok=True)
            return str(resolved_path)
        except Exception:
            return v

    # --------------------------------------------------------------------------
    # Model Validator for Cross-Field & Integrity Mode Rules
    # --------------------------------------------------------------------------
    @model_validator(mode="after")
    def validate_credentials_and_mode(self) -> "Settings":
        is_gnani_dummy = self.is_dummy_key(self.GNANI_API_KEY)
        is_gemini_dummy = self.is_dummy_key(self.GEMINI_API_KEY)

        # Strict Production Enforcement
        if self.INTEGRITY_MODE == "production" or self.ENVIRONMENT == "production":
            errors: List[str] = []
            if is_gnani_dummy:
                errors.append(
                    "GNANI_API_KEY must be a valid, live credential in production mode (found empty or dummy placeholder)."
                )
            if is_gemini_dummy:
                errors.append(
                    "GEMINI_API_KEY must be a valid, live credential in production mode (found empty or dummy placeholder)."
                )
            if "sqlite" in self.DATABASE_URL.lower():
                errors.append(
                    "DATABASE_URL must be a PostgreSQL connection in production mode (SQLite is not permitted in production)."
                )
            if errors:
                raise ValueError(" | ".join(errors))

        return self

    # --------------------------------------------------------------------------
    # Operational Properties & Helpers
    # --------------------------------------------------------------------------
    def is_dummy_key(self, val: Union[str, SecretStr, None]) -> bool:
        """Check if given key is empty or matches known dummy placeholders."""
        return is_dummy_value(val)

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production" or self.INTEGRITY_MODE == "production"

    @property
    def is_mock_allowed(self) -> bool:
        return self.INTEGRITY_MODE in ("development", "test")

    @property
    def is_gnani_configured(self) -> bool:
        return not self.is_dummy_key(self.GNANI_API_KEY)

    @property
    def is_gemini_configured(self) -> bool:
        return not self.is_dummy_key(self.GEMINI_API_KEY)

    def get_database_url(self) -> str:
        """Return unmasked database connection string for engine instantiation."""
        return self.DATABASE_URL.get_secret_value()

    @property
    def database_url_unmasked(self) -> str:
        """Property alias for unmasked database connection string."""
        return self.DATABASE_URL.get_secret_value()

    def get_masked_database_url(self) -> str:
        """Return safely masked database URL suitable for logging (password redacted)."""
        raw = self.DATABASE_URL.get_secret_value()
        # Handle URLs with unencoded '@' in password (authority contains multiple '@' characters)
        if "://" in raw:
            prefix, rest = raw.split("://", 1)
            slash_pos = [i for i in [rest.find("/"), rest.find("?")] if i != -1]
            end_auth = min(slash_pos) if slash_pos else len(rest)
            auth = rest[:end_auth]
            path = rest[end_auth:]
            if auth.count("@") > 1:
                at_idx = auth.rfind("@")
                userinfo = auth[:at_idx]
                hostinfo = auth[at_idx:]
                colon_idx = userinfo.find(":")
                if colon_idx != -1:
                    return f"{prefix}://{userinfo[:colon_idx]}:***REDACTED***{hostinfo}{path}"

        try:
            from sqlalchemy.engine import make_url
            return make_url(raw).render_as_string(hide_password=True)
        except Exception:
            if "://" in raw:
                prefix, rest = raw.split("://", 1)
                slash_pos = [i for i in [rest.find("/"), rest.find("?")] if i != -1]
                end_auth = min(slash_pos) if slash_pos else len(rest)
                auth = rest[:end_auth]
                path = rest[end_auth:]
                at_idx = auth.rfind("@")
                if at_idx != -1:
                    userinfo = auth[:at_idx]
                    hostinfo = auth[at_idx:]
                    colon_idx = userinfo.find(":")
                    if colon_idx != -1:
                        return f"{prefix}://{userinfo[:colon_idx]}:***REDACTED***{hostinfo}{path}"
            return re.sub(r":([^/@]+)@", r":***REDACTED***@", raw)

    def get_database_password(self) -> Optional[str]:
        """Extract password from database URL for log filter secret scrubbing."""
        raw = self.DATABASE_URL.get_secret_value()
        # Handle URLs with unencoded '@' in password (authority contains multiple '@' characters)
        if "://" in raw:
            prefix, rest = raw.split("://", 1)
            slash_pos = [i for i in [rest.find("/"), rest.find("?")] if i != -1]
            end_auth = min(slash_pos) if slash_pos else len(rest)
            auth = rest[:end_auth]
            if auth.count("@") > 1:
                at_idx = auth.rfind("@")
                userinfo = auth[:at_idx]
                colon_idx = userinfo.find(":")
                if colon_idx != -1:
                    return userinfo[colon_idx + 1:]

        try:
            from sqlalchemy.engine import make_url
            return make_url(raw).password
        except Exception:
            if "://" in raw:
                prefix, rest = raw.split("://", 1)
                slash_pos = [i for i in [rest.find("/"), rest.find("?")] if i != -1]
                end_auth = min(slash_pos) if slash_pos else len(rest)
                auth = rest[:end_auth]
                at_idx = auth.rfind("@")
                if at_idx != -1:
                    userinfo = auth[:at_idx]
                    colon_idx = userinfo.find(":")
                    if colon_idx != -1:
                        return userinfo[colon_idx + 1:]
            match = re.search(r":([^/@]+)@", raw)
            return match.group(1) if match else None

    def get_masked_secret(self, key_name: str) -> str:
        """Return a masked representation of a secret key suitable for safe diagnostic logging."""
        if key_name == "DATABASE_URL":
            return self.get_masked_database_url()
        secret_obj: Optional[SecretStr] = getattr(self, key_name, None)
        if secret_obj is None or not isinstance(secret_obj, SecretStr):
            return "[NOT A SECRET]"
        val = secret_obj.get_secret_value().strip()
        if not val or is_dummy_value(val):
            return "[NOT CONFIGURED / MOCK READY]"
        if len(val) <= 8:
            return "********"
        return f"{val[:4]}****{val[-4:]}"


@lru_cache()
def get_settings() -> Settings:
    """Cached settings singleton for dependency injection and application lifecycle."""
    return Settings()
