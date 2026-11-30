"""Admin Helper — HTTP API that exposes the tuned receipt AI to external clients.

This is a SECOND entry point, separate from the Telegram bot (app.py).
The bot keeps running as-is; this server lets a client (e.g. the Shenzhen
client) call our tuned AI directly and get the reply back to use in their
own frontend.

Run:  python api_server.py
"""
import base64
import logging
import os
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, jsonify, request

load_dotenv()

from services.vision_service import extract_receipt

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("admin_helper.api")

app = Flask(__name__)

# Comma-separated list of valid client keys, e.g. API_KEYS=key_shenzhen_abc,key_test_123
API_KEYS = {k.strip() for k in os.getenv("API_KEYS", "").split(",") if k.strip()}


# ─────────────────────────── auth ───────────────────────────
def _client_key() -> str | None:
    """Read the API key from X-API-Key header or 'Authorization: Bearer <key>'."""
    if key := request.headers.get("X-API-Key"):
        return key.strip()
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None


def require_api_key(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not API_KEYS:
            logger.error("No API_KEYS configured — refusing all requests.")
            return jsonify({"success": False, "error": "Server not configured"}), 500
        if _client_key() not in API_KEYS:
            return jsonify({"success": False, "error": "Invalid or missing API key"}), 401
        return f(*args, **kwargs)
    return wrapper


# ─────────────────────────── helpers ───────────────────────────
def _read_image_from_request() -> tuple[bytes | None, str]:
    """Accept an image as multipart 'file' OR JSON {image_base64, mime_type}."""
    if "file" in request.files:
        f = request.files["file"]
        return f.read(), (f.mimetype or "image/jpeg")

    if request.is_json:
        body = request.get_json(silent=True) or {}
        b64 = body.get("image_base64")
        if b64:
            # tolerate a full data URL like "data:image/png;base64,...."
            if b64.startswith("data:") and "," in b64:
                b64 = b64.split(",", 1)[1]
            try:
                return base64.b64decode(b64), body.get("mime_type", "image/jpeg")
            except (ValueError, TypeError):
                return None, ""
    return None, ""


def format_reply(data: dict) -> str:
    """A ready-to-show reply string, so the client can display it as-is."""
    items = data.get("items") or []
    items_str = ", ".join(str(i) for i in items[:5]) if items else "-"
    total = float(data.get("total") or 0)
    return (
        f"Vendor: {data.get('vendor') or '?'}\n"
        f"Date: {data.get('date') or '?'}\n"
        f"Items: {items_str}\n"
        f"Total: RM {total:.2f}\n"
        f"Category: {data.get('category') or 'Other'}"
    )


# ─────────────────────────── routes ───────────────────────────
@app.get("/health")
def health():
    """Public — no key needed. Used by the relay/monitoring to check we're alive."""
    return jsonify({"status": "ok", "service": "admin-helper-ai"})


@app.post("/v1/receipt/extract")
@require_api_key
def receipt_extract():
    """Run the tuned receipt AI on an image.

    Returns:
      { "success": true,
        "data": { vendor, date, total, items, category },
        "reply": "ready-to-display text" }
    """
    image_bytes, mime = _read_image_from_request()
    if not image_bytes:
        return jsonify({
            "success": False,
            "error": "No image. Send multipart form field 'file', "
                     "or JSON body { \"image_base64\": \"...\" }.",
        }), 400

    result = extract_receipt(image_bytes, mime_type=mime)
    if not result.get("success"):
        # bubble up our AI/upstream error, but as a 502 (upstream failure)
        logger.warning(f"Extraction failed: {result.get('error')}")
        return jsonify(result), 502

    data = result["data"]
    logger.info(f"Extracted receipt for client — vendor={data.get('vendor')!r}")
    return jsonify({"success": True, "data": data, "reply": format_reply(data)})


if __name__ == "__main__":
    port = int(os.getenv("API_PORT", "8080"))
    logger.info(f"Admin Helper AI API starting on :{port} "
                f"({len(API_KEYS)} client key(s) loaded)")
    app.run(host="0.0.0.0", port=port)
