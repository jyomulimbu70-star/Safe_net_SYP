# SafeNet Nepal

Flood early-warning and relief coordination web app for Nepali villages.
Second Year Project (BSc (Hons) Computing, Itahari International College / London Metropolitan University).

**Student:** Jyomu Limbu (JYL0031)  **Supervisor:** Mr. Pratik Mishra

## Architecture: separate backend and frontend (no templates)
```
safenet-nepal/
├── backend/     Flask JSON API only. No HTML, no Jinja templates.
│   ├── app/         auth/, admin/, models.py, validators.py, decorators.py, main.py
│   ├── tests/       automated tests
│   ├── config.py  run.py  seed.py  requirements.txt  .env.example
└── frontend/    Plain HTML + CSS + JavaScript. Talks to the backend with fetch().
    ├── *.html       one static file per page
    ├── css/style.css
    ├── images/      photos shown on the login page
    └── js/          api.js (fetch + CSRF), ui.js (nav, flashes, forms), pages/*.js (one per page)
```
The backend and frontend never share code. The frontend only knows the API URLs below.
For convenience, `python run.py` also hands out the files in `frontend/` from the same address
as the API, so the login cookie and CSRF protection work with no extra setup.

## What it does
- Checks live rainfall for registered villages (OpenWeatherMap API) and calculates a Low / Medium / High flood risk
- Shows village risk on a map so ward offices and NGOs can warn communities
- Lets villagers submit relief needs (food, shelter, medical, missing persons) after a flood
- Gives admins one dashboard to see and resolve reports
- Sends warning alerts and notifications when a village reaches high risk
- Lets admins record relief assistance sent to each report and lets reporters track it
- AI chatbot for flood-safety and how-to-use questions (stretch feature)
- Fundraising campaigns and donations in sandbox / test mode only (stretch feature)

## Tech stack
Python, Flask, SQLite (Flask-SQLAlchemy), Flask-Login, Flask-WTF (CSRF only), HTML/CSS/JavaScript (no framework), Leaflet.js, Chart.js (planned), OpenWeatherMap API

## Current progress
Core:
- [x] Project structure and database tables for all features
- [x] Authentication: register, login/logout, change password, forgot/reset password
- [x] Roles and permissions (admin, reporter), admin user management
- [x] Backend / frontend split (JSON API + static pages)
- [ ] Village CRUD
- [ ] Weather API (OpenWeatherMap) + risk calculation
- [ ] Map integration (Leaflet.js)
- [ ] Relief reports CRUD + relief assistance tracking
- [ ] Dashboard with charts, search and filters
- [ ] Notifications and warnings

Stretch (decide around week 12):
- [ ] AI chatbot
- [ ] Fund collection (eSewa / Khalti sandbox only)

## Run it locally
```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows  (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # then edit .env (Mac/Linux: cp .env.example .env)
python seed.py                  # creates ALL tables, the first admin and sample villages (delete safenet.db first if you used the old version)
python run.py                   # open http://127.0.0.1:5000
```
Default admin: `admin@safenet.np` / `Admin1234` (change the password after first login).

## Run the tests
```bash
cd backend
python -m unittest tests.test_auth -v
```

## API reference (all responses are JSON)
| Method | URL | Who | Purpose |
|---|---|---|---|
| GET | `/api/csrf` | anyone | CSRF token; send it back in the `X-CSRFToken` header on every POST |
| GET | `/api/villages` | anyone | Village list for the register form |
| POST | `/api/auth/register` | anyone | `full_name, email, village_id, password, confirm` (always creates a Reporter) |
| POST | `/api/auth/login` | anyone | `email, password, remember` |
| POST | `/api/auth/logout` | logged in | |
| GET | `/api/auth/me` | logged in | Current user (401 if not logged in) |
| POST | `/api/auth/change-password` | logged in | `current_password, new_password, confirm` |
| POST | `/api/auth/forgot-password` | anyone | `email` (same answer whether or not the account exists) |
| GET/POST | `/api/auth/reset-password/<token>` | anyone | GET checks the link, POST sets `password, confirm` |
| GET | `/api/admin/users` | admin | All users |
| POST | `/api/admin/users/<id>/role` | admin | `role` (`admin` / `reporter`) |
| POST | `/api/admin/users/<id>/toggle` | admin | Activate / deactivate |

Errors look like `{"error": "message"}`; field problems are `422` with `{"error": "...", "errors": {"email": "..."}}`.

## Security notes
- Passwords are hashed (never stored as plain text)
- CSRF protection on every POST (token in the `X-CSRFToken` header); logout is POST-only
- Public sign-up always creates a Reporter; only an admin can promote a user
- Admin API is blocked for non-admins (HTTP 403) and anonymous users (HTTP 401)
- Reset tokens are random, single-use, expire in 30 minutes, and only their hash is stored
- Login errors do not reveal whether an email exists
- The frontend builds pages with `textContent` (never `innerHTML`), so user data cannot inject HTML
- The `?next=` redirect after login only accepts one of our own `*.html` page names
- Only the `frontend/` folder is served; backend files (`config.py`, `safenet.db`, `.env`) cannot be downloaded
- Hosting the frontend on a different domain later would need CORS and `SESSION_COOKIE_SAMESITE="None"` + `Secure`

## Image credits
The login-page photos are news/agency images (one is a watermarked Getty Images preview). They are fine for a private coursework demo, but replace them with your own or licensed/free images (e.g. Unsplash, Pexels, Wikimedia Commons) before publishing the site, and credit the source.
