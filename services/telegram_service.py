"""Telegram Bot API client — raw HTTP via requests."""
import logging
import os
import requests

logger = logging.getLogger(__name__)


class TelegramBot:
    def __init__(self, token: str):
        if not token:
            raise ValueError("TELEGRAM_BOT_TOKEN is required")
        self.token = token
        self.api_url = f"https://api.telegram.org/bot{token}"
        self.file_url = f"https://api.telegram.org/file/bot{token}"

    def get_updates(self, offset: int = None, timeout: int = 30) -> list:
        params = {"timeout": timeout}
        if offset is not None:
            params["offset"] = offset
        try:
            r = requests.get(f"{self.api_url}/getUpdates", params=params, timeout=timeout + 10)
            r.raise_for_status()
            return r.json().get("result", [])
        except requests.RequestException as e:
            logger.error(f"getUpdates failed: {e}")
            return []

    def send_message(self, chat_id: int, text: str, parse_mode: str = None) -> dict:
        payload = {"chat_id": chat_id, "text": text}
        if parse_mode:
            payload["parse_mode"] = parse_mode
        try:
            r = requests.post(f"{self.api_url}/sendMessage", json=payload, timeout=15)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            logger.error(f"sendMessage failed: {e}")
            return {}

    def send_document(self, chat_id: int, file_path: str, caption: str = None) -> dict:
        try:
            with open(file_path, "rb") as f:
                files = {"document": (os.path.basename(file_path), f)}
                data = {"chat_id": chat_id}
                if caption:
                    data["caption"] = caption
                r = requests.post(f"{self.api_url}/sendDocument", data=data, files=files, timeout=60)
                r.raise_for_status()
                return r.json()
        except (requests.RequestException, OSError) as e:
            logger.error(f"sendDocument failed: {e}")
            return {}

    def download_file(self, file_id: str) -> bytes:
        try:
            r = requests.get(f"{self.api_url}/getFile", params={"file_id": file_id}, timeout=15)
            r.raise_for_status()
            file_path = r.json()["result"]["file_path"]
            r2 = requests.get(f"{self.file_url}/{file_path}", timeout=60)
            r2.raise_for_status()
            return r2.content
        except (requests.RequestException, KeyError) as e:
            logger.error(f"download_file failed: {e}")
            return b""
