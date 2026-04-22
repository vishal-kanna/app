import os
from dotenv import load_dotenv

load_dotenv()

# ── Database ───────────────────────────────────────────────────────────
# Supports any SQLAlchemy URI:
#   SQLite:     sqlite:///./mydb.db
#   PostgreSQL: postgresql://user:pass@host:5432/dbname
#   MySQL:      mysql+pymysql://user:pass@host/dbname
#   BigQuery:   bigquery://project/dataset
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./sample.db")

# ── LLM provider ──────────────────────────────────────────────────────
# Set LLM_PROVIDER to one of: gemini | openai | anthropic | ollama
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()

# Model name — provider-specific defaults are used if this is not set
MODEL_NAME = os.getenv("MODEL_NAME", "")

# ── API keys (only the key for your chosen provider is required) ───────
GOOGLE_API_KEY    = os.getenv("GOOGLE_API_KEY", "")
OPENAI_API_KEY    = os.getenv("OPENAI_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# Ollama runs locally — no key needed, just a base URL
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

# ── Provider → default model name ─────────────────────────────────────
PROVIDER_DEFAULTS = {
    "gemini":    "models/gemini-2.0-flash",
    "openai":    "gpt-4o",
    "anthropic": "claude-sonnet-4-6",
    "ollama":    "llama3",
}

SUPPORTED_PROVIDERS   = list(PROVIDER_DEFAULTS.keys())

# Supported SQLAlchemy dialects (used to validate user-supplied DB URLs)
SUPPORTED_DB_DIALECTS = ["sqlite", "postgresql", "mysql", "mssql", "bigquery"]

# ── Corporate network SSL bypass ───────────────────────────────────────
# Set DISABLE_SSL_VERIFY=true in .env when behind a corporate proxy that
# intercepts TLS (e.g. HPE Zscaler / internal CA). Never enable in prod.
DISABLE_SSL_VERIFY = os.getenv("DISABLE_SSL_VERIFY", "false").lower() == "true"