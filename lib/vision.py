"""Sends a photo and a prompt to the vision model and returns its raw text.

Parsing that text is extraction.py's job. Tests use a fake with the same extract() method.
"""

from __future__ import annotations

import base64
from io import BytesIO
from typing import Protocol

from PIL import Image

from .config import VISION_MODEL, VISION_MAX_TOKENS


class VisionExtractorError(Exception):
    """The response had an unexpected shape. Network errors pass through as-is."""


class VisionExtractor(Protocol):
    """Anything with extract(img, prompt) -> raw text."""

    def extract(self, img: Image.Image, prompt: str) -> str:
        ...


def _image_to_base64(img: Image.Image) -> str:
    """Encode as base64 JPEG, shrinking anything over 2400 px on the long side.

    Go much lower and adjacent painted rows blur together, so the model puts
    a row on the wrong component. Higher just costs more tokens.
    """
    buf = BytesIO()
    if img.mode != "RGB":
        img = img.convert("RGB")
    if max(img.size) > 2400:
        img.thumbnail((2400, 2400), Image.LANCZOS)
    img.save(buf, format="JPEG", quality=88)
    return base64.b64encode(buf.getvalue()).decode()


class VisionModelExtractor:
    """The real one. Model id and token cap come from lib/config.py."""

    def __init__(
        self,
        api_key: str,
        model_id: str = VISION_MODEL,
        max_tokens: int = VISION_MAX_TOKENS,
    ):
        # imported here so the fake and tests don't need the client
        from anthropic import Anthropic

        self.model_id = model_id
        self.max_tokens = max_tokens
        self._client = Anthropic(api_key=api_key)

    def extract(self, img: Image.Image, prompt: str) -> str:
        b64 = _image_to_base64(img)
        msg = self._client.messages.create(
            model=self.model_id,
            max_tokens=self.max_tokens,
            messages=[{
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/jpeg",
                            "data": b64,
                        },
                    },
                    {"type": "text", "text": prompt},
                ],
            }],
        )
        try:
            text = msg.content[0].text
        except (AttributeError, IndexError, TypeError) as e:
            raise VisionExtractorError(
                f"Vision model returned an unreadable response shape: {e}"
            ) from e
        return text.strip()
