"""Configuration for the CDE patent crawler."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class CrawlConfig:
    """Crawler configuration."""

    # Browser settings
    headless: bool = False
    slow_mo: int = 100  # ms between actions
    viewport_width: int = 1920
    viewport_height: int = 1080

    # Crawl settings
    page_delay: float = 3.0  # seconds between page requests
    detail_delay: float = 0.5  # seconds between detail requests
    max_retries: int = 3
    request_timeout: int = 30000  # ms for page loads
    detail_timeout: int = 15000  # ms for detail API calls

    # Pagination
    start_page: int = 1
    max_pages: int = 0  # 0 = all pages

    # Output
    output_dir: Path = field(default_factory=lambda: Path("outputs"))
    db_path: Path = field(default_factory=lambda: Path("outputs/cde_patent.db"))

    # Anti-bot
    user_data_dir: str = ""  # browser profile dir for persistent session

    def __post_init__(self):
        if isinstance(self.output_dir, str):
            self.output_dir = Path(self.output_dir)
        if isinstance(self.db_path, str):
            self.db_path = Path(self.db_path)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
