from __future__ import annotations

from typing import Optional
from pydantic import BaseModel
import os

class Settings(BaseModel):
    dsn: str

def load_settings(dsn: Optional[str] = None) -> Settings:
    env_dsn = os.getenv("DIE_DSN")
    final = dsn or env_dsn
    if not final:
        raise SystemExit("Missing DSN. Provide --dsn or set DIE_DSN.")
    return Settings(dsn=final)
