# SafeNet Nepal

Flood early-warning and relief coordination web app for Nepali villages.
Second Year Project (BSc (Hons) Computing, Itahari International College / London Metropolitan University).

**Student:** Jyomu Limbu (JYL0031)  **Supervisor:** Mr. Pratik Mishra

## Architecture: separate backend and frontend (no templates)
```
safenet-nepal/
├── backend/     Flask JSON API only. No HTML, no Jinja templates.
│   ├── app/         auth/ admin/ risk/ reports/ alerts/ dashboard/ chat/ campaigns/ (routes),
│   │                models.py, flood.py (risk + alerts logic), weather.py, chatbot.py,
│   │                serializers.py, validators.py, decorators.py, main.py
│   ├── tests/       automated tests
│   └── config.py  run.py  seed.py  seed_demo.py  check_weather.py  requirements.txt  .env.example
└── frontend/    Plain HTML + CSS + JavaScript. Talks to the backend with fetch().
    ├── *.html       one static file per page
    ├── css/style.css   images/   js/api.js  js/ui.js  js/slideshow.js  js/pages/*.js (one per page)
```
The backend and frontend never share code: the frontend only knows the API URLs below.
`python run.py` also serves the files in `frontend/` from the same address as the API, so the
login cookie and CSRF protection work with no extra setup.

## What it does
- **Weather and risk:** fetches rainfall for each village from OpenWeatherMap and calculates Low / Medium / High flood risk
- **Risk map:** every village as a coloured circle on a Leaflet map (public page)
- **Relief reports:** villagers report food, shelter, medical, missing-person and other needs; admins resolve them
- **Relief assistance tracking:** admins record the help sent for each report; reporters follow its progress
- **Dashboard:** admins get charts (reports by need, urgency, last 14 days, village risk, rainfall history); reporters see their village and reports. Reports have search, filters, sorting and paging
- **Alerts and notifications:** when a village reaches HIGH risk a danger alert and in-app notifications are created automatically; admins can also send manual alerts
- **Chatbot (stretch):** a rule-based flood-safety and how-to-use assistant (not a large language model)
- **Fundraising (stretch):** campaigns, progress bars and donations in TEST MODE only (no real money, no payment details)
- Accounts: register, login/logout, change and reset password, roles (admin / reporter), admin user and village management

## Tech stack
Python, Flask, SQLite (Flask-SQLAlchemy), Flask-Login, Flask-WTF (CSRF only), HTML/CSS/JavaScript (no framework),
Leaflet.js and Chart.js (loaded from a CDN, so the map and charts need internet), OpenWeatherMap API

## Current progress
- [x] Project structure and database tables for all features
- [x] Authentication, roles and permissions, admin user management
- [x] Backend / frontend split (JSON API + static pages)
- [x] Village CRUD (admin: add, edit, delete)
- [x] Weather API (OpenWeatherMap) + risk calculation + manual readings
- [x] Map integration (Leaflet.js)
- [x] Relief reports CRUD + relief assistance tracking
- [x] Dashboard with charts, search and filters
- [x] Notifications and warnings
- [x] AI chatbot (stretch): rule-based version; swap `chatbot.reply()` for an AI service later
- [x] Fund collection (stretch): TEST MODE only; real eSewa / Khalti sandbox calls would replace `donate()` in `campaigns/routes.py`

## Run it locally
```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows  (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # then edit .env (Mac/Linux: cp .env.example .env)
python seed.py                  # creates ALL tables, the first admin and sample villages
python seed_demo.py             # OPTIONAL: sample reports, rainfall, alert, campaign so charts are not empty
python run.py                   # open http://127.0.0.1:5000
```
Default admin: `admin@safenet.np` / `Admin1234` (change the password after first login).
Demo reporter (only after `seed_demo.py`): `demo@safenet.np` / `Demo1234`.

### Weather
1. Make a free key at openweathermap.org and put it in `backend/.env` as `OPENWEATHER_API_KEY=...` (new keys can take up to a couple of hours to start working). Restart the server.
2. As admin, use **Check weather** on the Villages page (or the button on the dashboard) to fetch rainfall and update risk.
3. No key yet, or want a demo? Use **Add reading** on the Villages page and type, for example, `75` mm: that gives HIGH risk and sends the alert.
4. To refresh automatically, run `python check_weather.py` every hour with Windows Task Scheduler.

Risk thresholds (rain expected in 24 h: medium 30 mm, high 60 mm; rain now per hour: medium 8, high 20) are illustrative starting values in `backend/config.py`. Replace them with local figures from the Department of Hydrology and Meteorology.

## Run the tests
```bash
cd backend
python -m unittest discover -s tests -t . -v
```

## API reference (all responses are JSON; every POST needs the `X-CSRFToken` header from `GET /api/csrf`)
| Method | URL | Who | Purpose |
|---|---|---|---|
| GET | `/api/csrf` | anyone | CSRF token |
| GET | `/api/villages` | anyone | Village list for the register form |
| POST | `/api/auth/register` `/login` `/logout` `/change-password` `/forgot-password` | see code | Accounts |
| GET | `/api/auth/me` | logged in | Current user |
| GET/POST | `/api/auth/reset-password/<token>` | anyone | Check link / set new password |
| GET | `/api/admin/users` | admin | All users |
| POST | `/api/admin/users/<id>/role` `/toggle` | admin | Change role / activate / deactivate |
| GET/POST | `/api/admin/villages` | admin | List / add a village |
| POST | `/api/admin/villages/<id>` `/<id>/delete` | admin | Edit / delete (refused if still in use) |
| GET | `/api/risk/map` | anyone | Villages with risk, rainfall, alerts (for the map) |
| GET | `/api/risk/villages/<id>/readings` | anyone | Rainfall history for charts |
| POST | `/api/risk/villages/<id>/check` `/manual`, `/api/risk/check-all` | admin | Fetch weather / enter a reading by hand |
| GET/POST | `/api/reports` | logged in | List with filters `q status need_type urgency village_id sort page per_page` / create |
| GET/POST | `/api/reports/<id>` | owner or admin | View / edit (owner only while pending) |
| POST | `/api/reports/<id>/delete` | owner (pending) or admin | Delete |
| POST | `/api/reports/<id>/status` | admin | `pending` / `resolved` |
| POST | `/api/reports/<id>/assistance`, `/assistance/<aid>` | admin | Record / update relief assistance |
| GET | `/api/reports/options` | logged in | Allowed need types, urgencies, statuses |
| GET/POST | `/api/alerts` | logged in / admin | List (own village) / send an alert |
| POST | `/api/alerts/<id>/deactivate` | admin | Close an alert |
| GET | `/api/notifications`, `/unread-count` | logged in | My notifications |
| POST | `/api/notifications/<id>/read`, `/read-all` | logged in | Mark as read |
| GET | `/api/dashboard` | logged in | Admin statistics or the reporter's summary |
| GET/POST | `/api/chat`, `/api/chat/clear` | logged in | Chatbot history / ask / clear |
| GET/POST | `/api/campaigns`, `/<id>`, `/<id>/toggle`, `/<id>/donate` | logged in (create/toggle: admin) | Fundraising (TEST MODE) |

Errors look like `{"error": "message"}`; field problems are `422` with `{"error": "...", "errors": {"email": "..."}}`.

## Security notes
- Passwords are hashed (never stored as plain text); CSRF protection on every POST; logout is POST-only
- Public sign-up always creates a Reporter; only an admin can promote a user
- Admin API: 401 for anonymous users and 403 for non-admins. Reporters can only see and edit their own reports (others return 404)
- Reset tokens are random, single-use, expire in 30 minutes, and only their hash is stored
- Login errors do not reveal whether an email exists
- The frontend builds pages with `textContent` (never `innerHTML`), so user data cannot inject HTML
- The `?next=` redirect after login only accepts one of our own `*.html` page names
- Only the `frontend/` folder is served; `config.py`, `safenet.db` and `.env` cannot be downloaded
- The OpenWeatherMap key stays on the server and is never put in error messages
- Donations never touch real money or payment details (TEST MODE); donor lists show first names only
- Hosting the frontend on a different domain later would need CORS and `SESSION_COOKIE_SAMESITE="None"` + `Secure`

## Image credits
The login-page photos are news/agency images (one is a watermarked Getty Images preview). They are fine for a private coursework demo, but replace them with your own or licensed/free images (e.g. Unsplash, Pexels, Wikimedia Commons) before publishing the site, and credit the source.
