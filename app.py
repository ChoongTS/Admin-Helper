"""Admin Helper — Telegram bot entry point. Long-polling loop."""
import logging
import os
import time
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

from services.telegram_service import TelegramBot
from services.vision_service import extract_receipt
from services.markdown_store import (
    append_receipt,
    read_receipts,
    get_month_total,
    get_file_path,
    delete_receipt,
)
from services.excel_export import export_user_month

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("admin_helper")

bot = TelegramBot(token=os.getenv("TELEGRAM_BOT_TOKEN"))

pending: dict[int, dict] = {}


def format_preview(receipt: dict) -> str:
    items = receipt.get("items") or []
    items_str = ", ".join(str(i) for i in items[:5]) if items else "-"
    return (
        "Extracted receipt:\n\n"
        f"• Vendor: {receipt.get('vendor') or '?'}\n"
        f"• Date: {receipt.get('date') or '?'}\n"
        f"• Items: {items_str}\n"
        f"• Total: RM {float(receipt.get('total') or 0):.2f}\n"
        f"• Category: {receipt.get('category') or 'Other'}\n\n"
        "Reply 'ok' to save, anything else to discard."
    )


def cmd_start(chat_id: int):
    bot.send_message(
        chat_id,
        "Hi! I'm your admin helper. Send me a receipt photo and I'll log it.\n\n"
        "Commands:\n"
        "/list — this month's receipts\n"
        "/total — this month's total\n"
        "/export — get .xlsx file\n"
        "/delete N — remove row N (then re-send the correct photo)\n"
        "/help — show this menu",
    )


def cmd_list(chat_id: int, user_id: int):
    rows = read_receipts(user_id)
    if not rows:
        bot.send_message(chat_id, "No receipts logged this month yet.")
        return
    lines = [f"This month — {len(rows)} receipts:"]
    for r in rows[-10:]:
        lines.append(f"{r['num']}. {r['date']} | {r['vendor']} | RM {r['total']:.2f}")
    if len(rows) > 10:
        lines.insert(1, f"(showing last 10 of {len(rows)})")
    bot.send_message(chat_id, "\n".join(lines))


def cmd_total(chat_id: int, user_id: int):
    total = get_month_total(user_id)
    count = len(read_receipts(user_id))
    month = datetime.now().strftime("%B %Y")
    bot.send_message(chat_id, f"{month}: RM {total:.2f} across {count} receipts.")


def cmd_export(chat_id: int, user_id: int):
    path = export_user_month(user_id)
    if not path:
        bot.send_message(chat_id, "No receipts to export this month.")
        return
    total = get_month_total(user_id)
    count = len(read_receipts(user_id))
    bot.send_document(
        chat_id,
        path,
        caption=f"{count} receipts, total RM {total:.2f}",
    )


def cmd_delete(chat_id: int, user_id: int, text: str):
    parts = text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        bot.send_message(chat_id, "Usage: /delete N — e.g. /delete 3")
        return
    num = int(parts[1])
    if delete_receipt(user_id, num):
        bot.send_message(
            chat_id,
            f"🗑 Row {num} removed. Remaining rows renumbered. "
            f"Month total: RM {get_month_total(user_id):.2f}.",
        )
    else:
        bot.send_message(chat_id, f"No row {num} this month.")


def handle_photo(chat_id: int, user_id: int, photos: list):
    bot.send_message(chat_id, "📸 Reading receipt…")
    largest = photos[-1]
    image_bytes = bot.download_file(largest["file_id"])
    if not image_bytes:
        bot.send_message(chat_id, "Could not download the photo. Try again?")
        return

    result = extract_receipt(image_bytes)
    if not result.get("success"):
        bot.send_message(chat_id, f"Extraction failed: {result.get('error')}")
        return

    receipt = result["data"]
    pending[user_id] = receipt
    bot.send_message(chat_id, format_preview(receipt))


def handle_text(chat_id: int, user_id: int, text: str):
    text = text.strip()
    lower = text.lower()

    if lower in ("/start", "/help"):
        cmd_start(chat_id)
        return
    if lower == "/list":
        cmd_list(chat_id, user_id)
        return
    if lower == "/total":
        cmd_total(chat_id, user_id)
        return
    if lower == "/export":
        cmd_export(chat_id, user_id)
        return
    if lower.startswith("/delete"):
        cmd_delete(chat_id, user_id, text)
        return

    if user_id in pending:
        if lower in ("ok", "/ok", "yes", "y", "save"):
            receipt = pending.pop(user_id)
            path = append_receipt(user_id, receipt)
            total = get_month_total(user_id)
            count = len(read_receipts(user_id))
            bot.send_message(
                chat_id,
                f"✅ Saved. Month total: RM {total:.2f} ({count} receipts).",
            )
            logger.info(f"User {user_id} saved receipt → {path}")
        else:
            pending.pop(user_id, None)
            bot.send_message(chat_id, "❌ Discarded. Send another photo when ready.")
        return

    bot.send_message(chat_id, "Send me a receipt photo, or use /help to see commands.")


def handle_update(update: dict):
    msg = update.get("message")
    if not msg:
        return
    chat_id = msg.get("chat", {}).get("id")
    user_id = msg.get("from", {}).get("id")
    if not chat_id or not user_id:
        return

    try:
        if "photo" in msg:
            handle_photo(chat_id, user_id, msg["photo"])
        elif "text" in msg:
            handle_text(chat_id, user_id, msg["text"])
    except Exception as e:
        logger.exception(f"Error handling update: {e}")
        bot.send_message(chat_id, "Something went wrong on my side. Try again?")


def main():
    if not os.getenv("TELEGRAM_BOT_TOKEN"):
        raise SystemExit("Set TELEGRAM_BOT_TOKEN in .env first.")
    if not os.getenv("DASHSCOPE_API_KEY"):
        raise SystemExit("Set DASHSCOPE_API_KEY in .env first.")

    logger.info(f"Admin Helper started. Model: {os.getenv('QWEN_MODEL', 'qwen-vl-plus')}")

    last_update_id = 0
    while True:
        updates = bot.get_updates(offset=last_update_id + 1 if last_update_id else None)
        for update in updates:
            last_update_id = update["update_id"]
            handle_update(update)
        if not updates:
            time.sleep(1)


if __name__ == "__main__":
    main()
