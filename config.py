"""Central configuration: paths, defaults, and runtime settings."""

from __future__ import annotations

import logging
from pathlib import Path

# Root of all local data the suite writes (DB, exports, app log)
DATA_DIR: Path = Path.home() / ".it_helpdesk"
DB_PATH: Path = DATA_DIR / "helpdesk.db"
EXPORT_DIR: Path = DATA_DIR / "exports"
LOG_FILE: Path = DATA_DIR / "helpdesk.log"

# Populated at startup by cli.py based on --output-dir flag
output_dir: Path = EXPORT_DIR

logger = logging.getLogger("it_helpdesk")


def ensure_dirs() -> None:
    """Create local data directories if they don't exist yet."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)


def setup_logging(verbose: bool = False) -> None:
    """Configure root logger; also mirror to a rotating file in DATA_DIR."""
    ensure_dirs()

    level = logging.DEBUG if verbose else logging.INFO
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"

    logging.basicConfig(
        level=level,
        format=fmt,
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
        ],
    )
    logger.debug("Logging initialised (verbose=%s)", verbose)
