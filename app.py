"""Riser Inspection System — entry point."""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

from lib.ui import start_app

if __name__ in {"__main__", "__mp_main__"}:
    start_app()