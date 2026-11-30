# Deployment — GCP VM (`<vm-name>`)

Reuses the existing GCP free-tier VM. Long-polling means no public HTTPS / port forwarding needed.

## VM facts (from earlier setup)

- **Name:** `<vm-name>`
- **Project:** `<gcp-project-id>`
- **Zone:** `<zone>`
- **IP:** `<server-ip>`
- **User:** `<user>`
- **SSH:** RSA key via PowerShell or WinSCP (PPK)

## Step 1 — Upload code (WinSCP)

1. Open WinSCP, connect with PPK key
2. Local side: `C:\Users\Acer\Desktop\admin_helper`
3. Remote side: `/home/<user>/`
4. Drag whole `admin_helper` folder over
5. **Skip these files** (don't upload):
   - `.env` (you'll create this directly on the VM with real secrets)
   - `venv/` (will be created on VM)
   - `data/` contents (will be created at runtime)

## Step 2 — SSH in and set up Python env

```bash
ssh <user>@<server-ip>
# or: gcloud compute ssh <vm-name> --project=<gcp-project-id> --zone=<zone>

cd ~/admin_helper
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Step 3 — Create `.env` directly on the VM

```bash
nano .env
```

Paste (with your real values):

```
TELEGRAM_BOT_TOKEN=your_real_token_from_botfather
DASHSCOPE_API_KEY=your_real_qwen_key
QWEN_MODEL=qwen-vl-plus
DATA_DIR=data/receipts
```

Save (`Ctrl+O`, Enter, `Ctrl+X`).

Lock permissions so only your user can read it:

```bash
chmod 600 .env
```

## Step 4 — Test manual run

```bash
python app.py
```

Expected output:
```
[INFO] admin_helper: Admin Helper started. Model: qwen-vl-plus
```

Open Telegram on your phone, find your bot, send `/start`. Should respond. Try sending a receipt photo.

If it works → `Ctrl+C` to stop, move to step 5.

## Step 5 — Run as systemd service (auto-restart, survives reboots)

```bash
sudo cp ~/admin_helper/deploy/admin-helper.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable admin-helper
sudo systemctl start admin-helper
```

Check it's running:

```bash
sudo systemctl status admin-helper
```

Expected: `Active: active (running)`.

## Step 6 — Logs

Live tail:
```bash
tail -f ~/admin_helper/admin_helper.log
```

Or via systemd:
```bash
sudo journalctl -u admin-helper -f
```

## Operations

| Action | Command |
|--------|---------|
| Stop bot | `sudo systemctl stop admin-helper` |
| Start bot | `sudo systemctl start admin-helper` |
| Restart bot | `sudo systemctl restart admin-helper` |
| Disable autostart | `sudo systemctl disable admin-helper` |
| View status | `sudo systemctl status admin-helper` |
| View logs (last 100 lines) | `sudo journalctl -u admin-helper -n 100` |
| Update code | Upload via WinSCP → `sudo systemctl restart admin-helper` |

## Updating later

When you edit code locally and want to push to VM:

1. WinSCP: drag changed files over (overwrite)
2. SSH: `sudo systemctl restart admin-helper`
3. Check logs: `tail -f ~/admin_helper/admin_helper.log`

If you add new packages to `requirements.txt`:
```bash
cd ~/admin_helper
source venv/bin/activate
pip install -r requirements.txt
sudo systemctl restart admin-helper
```

## Backup

User data lives in `~/admin_helper/data/receipts/<user_id>/*.md`. To backup:

```bash
tar -czf ~/receipts_backup_$(date +%Y%m%d).tar.gz ~/admin_helper/data/receipts/
```

Download via WinSCP if needed.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `TELEGRAM_BOT_TOKEN is required` | `.env` missing or empty | Re-create `.env`, `chmod 600 .env` |
| `Qwen VL error 401` | Wrong DASHSCOPE_API_KEY | Check key in DashScope console |
| Bot replies nothing | Service not running | `sudo systemctl status admin-helper` |
| Service keeps restarting | Crash in code | `sudo journalctl -u admin-helper -n 50` |
| Out of memory (e2-micro = 1GB) | Concurrent ops | Restart service; reduce image size if needed |
| Tokens depleted (post-June) | Qwen free tier ended | Switch model in `.env` to Gemini Flash or paid Qwen |
