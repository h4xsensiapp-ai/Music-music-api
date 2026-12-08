import os

ADMIN_KEY = os.getenv("ADMIN_KEY", "")
BOOTSTRAP_KEYS = [k.strip() for k in os.getenv("BOOTSTRAP_KEYS", "MAFIA").split(",") if k.strip()]
DEFAULT_DAILY_LIMIT = int(os.getenv("DEFAULT_DAILY_LIMIT", "1000"))
DB_PATH = os.getenv("DB_PATH", "data/keys.db")
CACHE_TTL = int(os.getenv("CACHE_TTL", "1800"))
COOKIES_FILE = os.getenv("COOKIES_FILE", "")
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]

# Song sources, tried in order: "catalog" (your own/licensed files) and/or "youtube"
PROVIDERS = [p.strip() for p in os.getenv("PROVIDERS", "catalog,youtube").split(",") if p.strip()]
CATALOG_DIR = os.getenv("CATALOG_DIR", ".")
