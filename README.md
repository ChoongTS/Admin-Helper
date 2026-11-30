# Admin Helper

Telegram bot that captures receipt photos, extracts structured data via Qwen VL, stores them in per-user monthly markdown files, and exports to Excel on demand.

See [PLANNING.md](PLANNING.md) for project background, decisions, and milestones.

## Quick start (local dev)

```bash
cd C:\Users\Acer\Desktop\admin_helper
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# edit .env with your TELEGRAM_BOT_TOKEN and DASHSCOPE_API_KEY
python app.py
```

Then on Telegram, search for your bot username and send `/start`.

## How it works

1. User sends receipt photo to bot
2. Bot extracts via Qwen VL → JSON (vendor, date, items, total, category)
3. Bot shows preview → user replies `ok` or anything else to discard
4. Confirmed receipts append to `data/receipts/receipts_user<chat_id>_<YYYY-MM>.md`
5. `/export` generates `.xlsx` and sends back to user

## Commands

| Command | Action |
|---------|--------|
| `/start` `/help` | Show menu |
| `/list` | List this month's receipts |
| `/total` | Show this month's total |
| `/export` | Get .xlsx file |

## File structure

```
admin_helper/
├── app.py                          # Telegram polling loop + handlers
├── requirements.txt
├── .env.example
├── prompts/
│   └── receipt-extraction.txt      # Qwen prompt for receipt → JSON
├── services/
│   ├── telegram_service.py         # Telegram Bot API (raw HTTP)
│   ├── vision_service.py           # Qwen VL → structured receipt
│   ├── markdown_store.py           # Per-user-month .md storage
│   └── excel_export.py             # MD → .xlsx via openpyxl
└── data/
    ├── receipts/                   # Per-user markdown files (gitignored)
    └── exports/                    # Generated xlsx files (gitignored)
```
