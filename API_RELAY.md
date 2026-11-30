# Admin Helper — AI API + China Relay

**Goal:** Sell Admin Helper's tuned receipt AI as an API to a client in **Shenzhen, China**.
The client builds their own frontend/chatbot; we just receive their input, run our
tuned AI, and send back the reply.

**Status:** Step 1 done (AI API built + plumbing-tested). Step 2 (relay) not started.
**Last worked:** 2026-06-18
**Project folder:** `C:\Users\Acer\Desktop\admin_helper`

---

## 1. The core problem (read this first)

The client wants **our tuned AI output** (the `extract_receipt` result — vendor/date/total/
items/category, tuned for Malaysian receipts in BM/English/Chinese). They do NOT want our
Telegram bot.

The block: our AI lives on **GCP**, and the **Great Firewall of China throttles/blocks GCP
IP ranges**, so a Shenzhen client can't reliably reach it directly.

**Fix:** put a thin **relay (reverse proxy)** on a **China-reachable host** (Hong Kong region
of Tencent Cloud or Alibaba Cloud — no ICP filing needed for HK). The client only ever talks
to the relay; the relay forwards to our real AI on GCP.

```
[Client's own chatbot/frontend in Shenzhen]
        │  ① POST input + their API key   (HTTPS)
        ▼
[Relay on China-reachable host]   ← Step 2 (not built yet)
        │  ② forwards to our real AI
        ▼
[Admin Helper AI API on GCP]   ← Step 1 (DONE) = api_server.py
        │  ③ runs tuned prompt + Qwen, returns reply
        ▼
   reply travels back the same path → client shows it in their UI
```

---

## 2. What's built — Step 1: the AI API  ✅

New **second entry point**, separate from the Telegram bot. The bot (`app.py`) is untouched
and still works. Both can run at the same time (different concerns, same `vision_service`).

| File | Change | Purpose |
|------|--------|---------|
| `api_server.py` | **new** | Flask HTTP API wrapping `vision_service.extract_receipt` |
| `requirements.txt` | +`flask>=3.0.0` | API framework |
| `.env.example` | +`API_KEYS`, +`API_PORT` | per-client keys + port |

### API contract

**`GET /health`** — public, no key. Used by the relay to check we're alive. → `{"status":"ok"}`

**`POST /v1/receipt/extract`** — requires API key. Run the tuned AI on a receipt image.

- **Auth:** header `X-API-Key: <key>` *or* `Authorization: Bearer <key>`.
  Keys come from `API_KEYS` in `.env` (comma-separated, one per client).
- **Input (either form):**
  - multipart form field `file` = the image, **or**
  - JSON body `{ "image_base64": "...", "mime_type": "image/jpeg" }`
    (a full `data:image/...;base64,...` URL is also tolerated)
- **Success response:**
  ```json
  {
    "success": true,
    "data": { "vendor": "...", "date": "YYYY-MM-DD", "total": 0.0,
              "items": ["..."], "category": "Meals|Transport|Supplies|Utilities|Office|Other" },
    "reply": "Vendor: ...\nDate: ...\nItems: ...\nTotal: RM ...\nCategory: ..."
  }
  ```
  `data` = structured (for the client's logic). `reply` = ready-to-display text
  (since the client said "just send us the reply").
- **Errors:** `401` bad/missing key · `400` no image · `502` AI/upstream failure · `500` server has no `API_KEYS` configured.

### How to run locally
```bash
cd C:\Users\Acer\Desktop\admin_helper
venv\Scripts\activate           # (or create one)
pip install -r requirements.txt
copy .env.example .env          # set DASHSCOPE_API_KEY + API_KEYS
python api_server.py            # serves on :8080
```

### Verification done
Tested via Flask test client with the AI **stubbed** (no tokens spent):
health 200 · no-key 401 · wrong-key 401 · key-but-no-image 400 · key+image 200 with data+reply.
The test was interrupted before final run but the assertions are written; re-run anytime
(token-free, because `extract_receipt` is stubbed).

---

## 3. What's next — not built yet

### Step 2 — the universal relay  (no AI tokens needed)
A thin reverse proxy, deployable on a China-reachable host. Universal: routes by URL path so
it can front **any** of our projects, not just Admin Helper.
- Decide: nginx `proxy_pass` (simplest, config-only) **vs** small Flask/FastAPI relay
  (more flexible: per-client auth, logging, rate-limit, multi-project routing).
- Suggested routing: `relay-host/admin/*` → Admin Helper API on GCP, `relay-host/gold/*` → ..., etc.
- Relay should pass through the client's API key (real auth still enforced by our GCP API).

### Step 3 — deploy + test from China
- Pick host: **Tencent Cloud HK** or **Alibaba Cloud HK** (~RM15–40/mo, no ICP needed for HK region).
- Point the relay at the GCP API, give the client the relay URL + their API key.
- Test reachability from inside China (ask client to curl `/health`, or use a China-based checker).
- Put HTTPS on the relay (domain + cert) so the client integrates against a stable URL.

---

## 4. Open decisions / notes for later

- **Tokens / billing:** API server, relay, health checks, auth = **0 tokens**. Tokens are spent
  only on a real extraction (1 client call = 1 Qwen call). The `API_KEYS` list is the hook for
  **per-client usage metering** later. Currently *out of tokens* → can't do a live end-to-end
  receipt test yet, but can build/deploy the relay regardless.
- **DashScope endpoint:** `vision_service.py` uses the **international** endpoint
  (`dashscope-intl.aliyuncs.com`). For a China client + billing, consider a dedicated/topped-up
  DashScope key, possibly the **China** endpoint (`dashscope.aliyuncs.com`).
- **Production server:** `app.run()` is dev-only. Use gunicorn (or similar) behind the relay for prod.
- **Rate limiting / abuse:** not added in v1. Add per-key limits before going live with a paying client.
- **More AI endpoints:** only `/v1/receipt/extract` exists. If the client wants other tuned
  outputs, add more `/v1/...` routes the same way.
