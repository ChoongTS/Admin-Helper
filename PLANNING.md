# Admin Helper — Project Planning

**Status:** MVP built (receipt capture via Qwen VL, `/list`, `/total`, `/export`, API relay); deployment guide in DEPLOY.md. Survey/validation not done yet.
**Started:** 2026-05-13
**Project folder:** `C:\Users\Acer\Desktop\admin_helper`

---

## 1. Project Goal

A Telegram-based AI assistant that helps Malaysian SMB admin staff with their most time-consuming tasks — starting with **receipt/expense capture and Excel export** as the MVP.

**Vision (longer term):** Expand to a full WhatsApp/Telegram admin agent that handles month-end pain points (invoicing, payment chasing, reconciliation, reports). Beta on Telegram (free), launch on WhatsApp Business API once paying customers ask.

---

## 2. Validation Strategy

Before building beyond MVP, validate with real admins:

- [ ] Post survey on Xiaohongshu, Facebook groups, LinkedIn (survey ready at `survey.md`)
- [ ] Collect 50+ responses
- [ ] Run 3-5 voice calls with admin friends
- [ ] Analyze top pain points from Q5/Q7 of survey
- [ ] Check willingness-to-pay signal from Q8
- [ ] Recruit 10+ beta testers from Q9

**Decision gate after survey:** If <20% say they'd pay → reconsider problem. If receipt capture isn't top pain → pivot MVP scope.

---

## 3. Stack Decisions

| Layer | Choice | Why |
|-------|--------|-----|
| **Channel (Beta)** | Telegram | Free, official, 5-min setup, no business verification |
| **Channel (Future)** | WhatsApp Business API | Where admins actually live; ship after paying customers exist |
| **LLM** | Qwen via DashScope | User has free tier tokens until June 2026 |
| **Vision/OCR** | Qwen VL (start) → PaddleOCR (later if scaling) | Vision LLM during beta (already free), OCR for cost optimization post-PMF |
| **Backend** | Python + Flask | Same stack user knows from Gold Project / WOLO / BloggerAgent |
| **Database** | SQLite | Per-user receipts table; same as Gold Project pattern |
| **Storage format** | Markdown per user (intermediate) → Excel (export) | Human-readable, easy to review/edit, parseable |
| **Excel generation** | `openpyxl` | Standard Python library, formulas + formatting supported |
| **Hosting** | GCP e2-micro VM (already provisioned) | Free tier, user already has `lhdn-vps` running |

---

## 4. User Flow (Draft)

```
1. Admin sends receipt photo via Telegram
   ↓
2. Bot extracts via Qwen VL → structured data (vendor, date, total, items, category)
   ↓
3. Bot replies with extracted details + preview
   ↓
4. Admin confirms / edits via bot
   ↓
5. Confirmed entry appended to admin's markdown file
   ↓
6. (repeat through the month)
   ↓
7. Admin types /export
   ↓
8. Python parses MD → openpyxl → .xlsx → bot sends file back
```

---

## 5. Design Decisions (Locked 2026-05-13)

| # | Decision | Locked Answer |
|---|----------|---------------|
| Q1 | Markdown structure | Single table per file: `\| # \| Date \| Vendor \| Items \| Total (RM) \| Category \|` |
| Q2 | Edit mechanism | **Option C** — confirm or discard at extraction time only. To fix later, re-add receipt. |
| Q3 | File scope | One MD per user per month — `receipts_user<chat_id>_<YYYY-MM>.md` |
| Q4 | Fields | Date, Vendor, Items (description list), Total (RM), Category. Skip tax/payment for v1. |
| Q5 | Qwen model | **TBD** — user to check DashScope console and update `.env` |
| Q6 | Categories | Fixed starter list: Meals, Transport, Supplies, Utilities, Office, Other |

---

## 6. Architecture

```
[Telegram User]
     │
     ▼ (photo / text)
[Telegram Bot API] ──── webhook ────▶ [Flask backend on GCP VM]
                                            │
                                            ▼
                                  [preprocessing/handlers.py]
                                            │
                                            ▼
                                  [vision_service.py] ──── Qwen VL API
                                            │
                                            ▼ (structured JSON)
                                  [confirm flow in bot]
                                            │
                                            ▼ (on confirm)
                                  [markdown_store.py] ─── append to user.md
                                            │
                                            ▼ (on /export)
                                  [excel_export.py] ─── openpyxl → .xlsx
                                            │
                                            ▼
                                  [Telegram Bot] ─── send file back
```

---

## 7. Reusable Components from Templates

Source: `C:\Users\Acer\Desktop\Usefultemlates\QWenBase`

| Reuse | New use |
|-------|---------|
| `services/vision_service.py` | Receipt extraction (custom prompt) |
| `agent/brain.py` + `tools.py` + `executor.py` | If we want tool calling for edit flow |
| `services/session_manager.py` | Per-user state (current receipt being confirmed) |
| `preprocessing/handlers.py` | Input dispatch (photo/text routing) |
| `app.py` skeleton | Flask + webhook pattern |

**New files needed:**
- `services/telegram_service.py` — Replaces `whapi_service.py` for Telegram Bot API
- `services/markdown_store.py` — Append/read/edit receipts in per-user .md
- `services/excel_export.py` — Convert MD table → .xlsx
- `prompts/receipt-extraction.txt` — Receipt-specific extraction prompt

---

## 8. Cost Estimate

| Phase | Monthly | Notes |
|-------|---------|-------|
| Dev / beta (May-June 2026) | RM 0 | Qwen free tier + GCP free tier |
| Post-Qwen-free (July+) | RM 50-80 | Gemini Flash or paid Qwen for ~50 users |
| 100 paid users at RM 50/mo | RM 350 cost / RM 5000 revenue | ~93% margin |

Full 6-month runway estimate: **~RM 500 total**.

---

## 9. Milestones

- [ ] **M1 — Validation** (May 13-20, 2026)
  - Survey live on Xiaohongshu + FB groups
  - Goal: 50 responses + 5 interviews
- [ ] **M2 — MVP Design Locked** (May 20-25)
  - Answer Q1-Q6 above
  - Write `design.md` with API contracts + data schema
- [ ] **M3 — Bot Skeleton** (May 25-31)
  - Telegram bot working, photo-in → text-out (extraction only, no storage)
  - Hosted on GCP VM (reuse `lhdn-vps`)
- [ ] **M4 — Confirm + Store Flow** (June 1-7)
  - Confirm/edit flow working
  - Markdown append working
- [ ] **M5 — Export Flow** (June 8-12)
  - `/export` returns .xlsx
  - Beta-ready
- [ ] **M6 — Beta Launch** (June 15+)
  - 10 admins onboarded
  - Feedback loop active
- [ ] **M7 — Paid Tier** (TBD based on signal)
  - Pricing live
  - WhatsApp version if demanded

---

## 10. Change Log

### 2026-05-13 — Planning kickoff
- Pivoted from LHDN e-invoice (parked at `Desktop\lhdn`) to admin helper
- Survey drafted (`survey.md`)
- Stack decisions made: Telegram + Qwen + SQLite + Excel export
- Confirmed `vision_service.py` from QWenBase template is reusable — no new vision template needed
- 6 design questions raised, awaiting user answers

---

## 11. Open Questions / Risks

| # | Item | Type | Status |
|---|------|------|--------|
| 1 | Will admins actually install Telegram? | Risk | Validate in survey + interviews |
| 2 | Qwen VL accuracy on Malaysian thermal receipts? | Risk | Test with 5-10 real receipts before committing |
| 3 | How to onboard non-techy admins to Telegram? | Risk | Plan onboarding script |
| 4 | What if Q5/Q7 says payment chasing is the top pain, not receipts? | Risk | Be ready to pivot MVP |
| 5 | After June, who pays for AI tokens before paid users exist? | Risk | Negotiate longer Qwen trial or migrate to Gemini Flash (cheap) |
