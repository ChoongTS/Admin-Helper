"""Vision service — Qwen VL receipt extraction via DashScope."""
import base64
import json
import logging
import os
import re
import requests
from typing import Optional, Dict

logger = logging.getLogger(__name__)

DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
QWEN_MODEL = os.getenv("QWEN_MODEL", "qwen-vl-plus")
DASHSCOPE_URL = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"

_PROMPT_PATH = os.path.join(os.path.dirname(__file__), "..", "prompts", "receipt-extraction.txt")


def _load_prompt() -> str:
    with open(_PROMPT_PATH, "r", encoding="utf-8") as f:
        return f.read()


def _strip_code_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def extract_receipt(image_bytes: bytes, mime_type: str = "image/jpeg") -> Optional[Dict]:
    """Extract structured receipt data from image bytes.

    Returns dict with keys: success, data | error.
    On success, data is the parsed receipt JSON.
    """
    if not DASHSCOPE_API_KEY:
        return {"success": False, "error": "DASHSCOPE_API_KEY not configured"}

    b64 = base64.b64encode(image_bytes).decode("utf-8")
    image_url = f"data:{mime_type};base64,{b64}"

    payload = {
        "model": QWEN_MODEL,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": _load_prompt()},
                    {"type": "image_url", "image_url": {"url": image_url}},
                ],
            }
        ],
        "max_tokens": 1500,
    }

    try:
        r = requests.post(
            DASHSCOPE_URL,
            headers={
                "Authorization": f"Bearer {DASHSCOPE_API_KEY}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=60,
        )
        if r.status_code != 200:
            logger.error(f"Qwen VL error {r.status_code}: {r.text[:200]}")
            return {"success": False, "error": f"API error: {r.status_code}"}

        text = r.json()["choices"][0]["message"]["content"]
        clean = _strip_code_fences(text)
        try:
            data = json.loads(clean)
        except json.JSONDecodeError as e:
            logger.error(f"Receipt JSON parse failed: {e}; raw: {clean[:200]}")
            return {"success": False, "error": "Could not parse receipt JSON", "raw": clean}

        return {"success": True, "data": data}

    except requests.RequestException as e:
        logger.error(f"Vision request failed: {e}")
        return {"success": False, "error": str(e)}
