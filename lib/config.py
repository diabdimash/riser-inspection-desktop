"""App settings: the vision model, and where templates and filled sheets live."""

import os
from pathlib import Path

DEFAULT_CONDITION = 2

# The model the vision API is asked to read photos with, and its answer cap.
VISION_MODEL = "claude-opus-4-7"
VISION_MAX_TOKENS = 4000

TEMPLATES_DIR = Path("templates")
OUTPUT_DIR = Path("filled_sheets")

# Name of the .env setting that holds the vision API key (see README).
API_KEY_SETTING = "ANTHROPIC_API_KEY"
NO_API_KEY = "No vision API key is set. Add it to the .env file (see README)."


def vision_api_key() -> str:
    """The vision API key from the environment, or "" if it is not set."""
    return os.environ.get(API_KEY_SETTING, "").strip()
