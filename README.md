# FoodLoop 
A food-sharing platform designed to
reduce food waste.

# Team Project
HyperLearningTech Winter Hackathon '26

# Tools Used
- Python
- Flask
- SQLite
- HTML
- CSS
- JavaScript

# Team Contributions
- Dhiraj Kumar Tiwari: Frontend
- Dhanraj Kumar: Backend
- Aman Singh: Features
- Hariom Panjre: Testing

# Setup
Needs Python 3.9 or newer.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py                    # open http://localhost:5000
```

On first run the admin token (for Reports) is printed in the terminal and saved in `.env`. Never commit `.env`.

Run the tests with `pytest`.

## Settings (`.env`, all optional)
| Name | Purpose |
|---|---|
| `FOODLOOP_ADMIN_TOKEN` | Access code for Reports (generated if missing) |
| `FOODLOOP_TZ` | Time zone for forms and display. Default `Asia/Kolkata` |
| `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | Use Cloudflare Turnstile for the order CAPTCHA |
| `GOOGLE_MAPS_API_KEY` | Google Maps instead of OpenStreetMap |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | AI answers in the help chat |
| `FOODLOOP_DB`, `FOODLOOP_RATE`, `FOODLOOP_HTTPS` | Database path, requests per minute, HTTPS cookies and headers |

## CAPTCHA
CAPTCHA appears only when an order is placed, and the server verifies it.

- With no keys set, FoodLoop uses a built-in image CAPTCHA. It works offline but only stops simple bots, and it has no audio option.
- For a public deployment, create a widget at Cloudflare dashboard > Turnstile, add your domain (and `localhost` for testing), and put both keys in `.env`. Restart the app. The secret key stays on the server.

## Ordering
1. **For agencies**: choose your agency and press **Order portions**.
2. Enter portions, collector name, phone and the CAPTCHA.
3. Keep the `ORD-` reference. At handover, press **Confirm collected** to get a `PICK-` reference.

## Upgrading an existing database
Start the app once. If `foodloop.db` is from an older version, it is first copied to `foodloop.db.backup-<date>`, then upgraded. No rows or columns are deleted. Old times are read as `FOODLOOP_TZ` local time and stored as UTC.

## Deploying on Render
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Environment variable: `FOODLOOP_ADMIN_TOKEN` (any long secret, needed for Reports)
- Without a persistent disk, the SQLite database and uploaded photos are erased on every redeploy or restart.
