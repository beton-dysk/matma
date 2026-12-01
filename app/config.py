"""Application settings, read from the environment."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    tutor_password: str
    cookie_secure: bool
    app_name: str

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            data_dir=Path(os.environ.get("DATA_DIR") or "/data"),
            tutor_password=os.environ.get("TUTOR_PASSWORD", ""),
            cookie_secure=os.environ.get("COOKIE_SECURE", "1") != "0",
            app_name=os.environ.get("APP_NAME") or "matma",
        )
