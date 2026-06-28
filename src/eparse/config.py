from dataclasses import dataclass
from pathlib import Path

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
DEFAULT_DB_PATH = Path("eparse.db")
DEFAULT_REQUEST_DELAY = 0.5
DEFAULT_MAX_PAGES = 50
BASE_URL = "https://www.pets4homes.co.uk"


@dataclass
class Settings:
    db_path: Path = DEFAULT_DB_PATH
    proxy_url: str | None = None
    request_delay: float = DEFAULT_REQUEST_DELAY
    user_agent: str = DEFAULT_USER_AGENT
    max_pages: int = DEFAULT_MAX_PAGES
