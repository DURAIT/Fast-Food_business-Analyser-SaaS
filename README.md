# SpiceBooks — Fast-Food Business Analyser

SpiceBooks is a multi-tenant daily ledger for a small fast-food shop. The flagship demo is the real **Salt & pepper fastfood** listing in I Agraharam, Salem. Sales, purchase prices, recipe costs, competitor price rows, and area demand scores are **editable sample books** — the screen says so. A second sample shop, Coastal Bites, exists so you can see that one tenant cannot open another tenant’s books.

The product is meant to be used at the counter: today’s turnover, what the raw materials cost, what a plate costs to prep, what is left after staff and rent, who is cooking the same food nearby, and what to change next. Amounts are in Indian rupees (₹). “Today” follows Asia/Kolkata.

## What an owner can do

- **Today.** Turnover, raw-material spend, food prep cost, net profit and margin, month-to-date turnover, a month-end projection, and the top dish. Charts for the last 30 days, monthly turnover, and dish profit. One tap builds a WhatsApp summary.
- **Sales.** Plates by dish for dine-in, parcel, and WhatsApp, plus staff, rent share, electricity, and misc. The month ledger and a CSV export sit under the counter.
- **Stock.** Purchase bills (cash or UPI) update stock, the latest unit cost, and the weighted average cost. Low-stock lines and monthly spend by category are on the same page.
- **Menu.** Per-plate prep cost, selling price, profit, and food margin. A what-if tool tries a chicken price hike or a new board price against the last 30 days of plates.
- **Area.** The Salem listing, six nearby Google Maps competitors, sample price comparisons, and a non-veg demand checklist marked as benchmarks.
- **Grow.** Prioritised recommendations with a rupee estimate and a status (To do / Doing / Done), plus a WhatsApp order link, menu broadcast, and Google review request.
- **Account & Security.** Change the password, verify a recovery Gmail address, and turn Gmail email 2FA on or off. The two demo shops start with 2FA off.

Demo sign-in:

| Shop | Email | Password | What it is |
| --- | --- | --- | --- |
| Salt & pepper fastfood | `owner@saltandpepper.example` | `SaltPepper123` | Verified listing. Books are sample. |
| Coastal Bites | `owner@coastalbites.example` | `CoastalBites123` | Invented second tenant. Not a real listing. |

New shops can register. Tick “starter menu” to begin with Chicken Fried Rice, Egg Fried Rice, and Chicken-65 at sample prices.

Forgot password is on the sign-in screen. SpiceBooks emails a 6-digit code through Gmail SMTP. Codes are stored hashed, expire in 12 minutes, work once, and lock after 5 wrong tries.

## Install on Android (PWA)

SpiceBooks is an installable app. The owner of **Salt & pepper fastfood** can put it on the home screen and run the counter from the phone, with no laptop.

1. On the Android phone, open **Chrome**. A link opened inside WhatsApp does not offer the install button.
2. Go to `https://spicebooks.srv2067534.hstgr.cloud/`.
3. Tap **Install app** on the SpiceBooks banner. If the banner was dismissed, tap the Chrome menu (⋮) and choose **Install app** or **Add to Home screen**.
4. Confirm. A SpiceBooks icon appears on the home screen.
5. Open SpiceBooks from that icon. It runs full screen, without the Chrome address bar.
6. Sign in. Use the bottom tabs — Today, Sales, Stock, Menu, Area, Grow — with one thumb. On Sales, the **+** and **−** buttons change the plate count. On Stock, log the purchase bill. On Menu, the what-if slider is sized for a finger. WhatsApp summary buttons are on Today and Grow.
7. If the shop has no signal, SpiceBooks still opens and shows an offline note. Saving sales or stock needs the network, so the books are never a stale copy on the phone.
8. After a new version is deployed on the VPS, close SpiceBooks and open it again. The service worker is served with `Cache-Control: no-cache`, so the phone picks up the update.

The same site still works in a desktop browser. The sidebar layout is unchanged.

## Verified shop profile

These fields are the listing, not the sample books:

- **Name:** Salt & pepper fastfood
- **Address:** M545+7F9, I Agraharam, Salem, Tamil Nadu 636001, India
- **Map pin:** latitude `11.6554965`, longitude `78.1585614`
- **Google Maps:** https://maps.app.goo.gl/JUgBsvDMgRif522Y7
- **Rating:** 4.5★ from 4 reviews
- **WhatsApp Business:** +91 9080034010
- **Menu named on the brief:** Chicken Fried Rice, Egg Fried Rice, Chicken-65 Fry

Service hours were not part of that snapshot, so the demo leaves them blank until you type them. Nearby hours are stored only where the brief included them (Aziz 6 AM–10 PM, A.M Biriyani 11 AM–11 PM, AlMinar 11 AM–10 PM, Thooyam 11 AM–12 AM). RK BIRYANI FAST FOOD and Mr Food have no hours in the snapshot.

Competitor **price** rows are sample benchmarks. Demand scores are planning estimates for a neighbourhood non-veg fast-food shop, not a footfall study.

## Architecture

```text
Phone or desktop browser (React + Vite + TypeScript + Tailwind + Recharts)
        |  installable PWA: manifest, home-screen icons, service worker
        |  app shell is cached; /api is always fetched live
        |
        |  /api  (Vite proxy in dev, Nginx in Docker)
        v
FastAPI  —— SQLAlchemy —— PostgreSQL   (or SQLite for local dev and tests)
   |
   +-- JWT (HS256) on every route except register, login, 2FA, password reset, and health
   +-- optional Gmail SMTP for password-reset and 2FA codes
   +-- shop_id comes from the user row behind the token, never from the client
   +-- optional OpenAI note if OPENAI_API_KEY is set; the rule engine does not need it
```

Each shop is a tenant. Ingredients, purchases, menu items, recipes, sales, expenses, competitors, prices, and recommendations all carry `shop_id`. List and mutate queries filter on the signed-in shop. A row that belongs to someone else returns 404. Demand benchmarks are shared reference data in code (`app/data/market.py`), not one shop’s private books. Tests in `backend/tests/test_tenant_isolation.py` register two shops and check that Shop B cannot read or change Shop A’s ingredient, purchase, menu, sale, competitor, dashboard total, or recommendation.

## How the books are calculated

These are management accounts for the owner. They are not a GST return and they do not use FIFO.

- **Prep cost of a plate** = sum of recipe lines. Each line converts its quantity into the ingredient’s purchase unit (80 g of chicken → 0.08 kg) and multiplies by the **average** unit cost. LPG and packaging are recipe lines, so they are inside prep cost.
- **Average unit cost** = total amount paid on the bills still in the ledger ÷ total quantity purchased, in the ingredient’s unit. The latest bill is shown beside it. A latest price more than 8% above the average is flagged.
- **Stock** = opening stock + purchases − recipe quantities × plates sold. The sample month is purchased so stock stays non-negative. Packaging and LPG finish under their reorder lines on purpose.
- **Turnover** = plates × the selling price saved on that day.
- **Food prep cost (COGS)** = plates × the prep cost saved on that day.
- **Net profit** = turnover − prep cost − staff − rent share − electricity − misc.
- **Net margin** = net profit ÷ turnover.
- **Raw-material spend** is the sum of bills dated that day. It is cash leaving for stock. It is **not** subtracted again on top of prep cost.
- **Month-end projection** = (month-to-date turnover ÷ days elapsed) × days in the month.
- Saving a day again snapshots prep cost at the **current** average prices. Older days keep the snapshot from when they were saved, until you save them again.

Rent is whatever daily share you type (monthly rent ÷ days you open). The sample uses ₹400 a day.

## Database schema

SQLite and PostgreSQL share one SQLAlchemy model (`backend/app/models.py`). Tables are created on startup. Existing Postgres volumes are upgraded in place: missing user columns are added with `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`, and `auth_otps` is created if needed. Redeploying onto `spicebooks_pgdata` keeps the current books.

| Table | Tenant | Purpose |
| --- | --- | --- |
| `shops` | — | Name, address, map pin, rating, review count, WhatsApp, hours, `profile_source`, `books_are_sample`, `market_key` |
| `users` | `shop_id` | Email (unique), bcrypt password hash, role, optional verified recovery Gmail, `two_factor_enabled` (default off) |
| `auth_otps` | via `user_id` | Hashed 6-digit codes for password reset, 2FA login, 2FA setup, and Gmail verification. Single-use, 12-minute expiry, max 5 attempts |
| `ingredients` | `shop_id` | Name unique per shop, category, unit, opening stock, reorder level, average cost, latest cost, current stock |
| `purchases` | `shop_id` | Quantity and unit cost in the ingredient’s unit, total, supplier, `cash` or `upi`, date |
| `menu_items` | `shop_id` | Name unique per shop, selling price, `is_sample_price`, active flag |
| `recipe_lines` | `shop_id` | Ingredient, quantity, unit. One row per ingredient per dish |
| `sale_lines` | `shop_id` | Date, dish, channel (`dine_in`, `parcel`, `whatsapp`), plates, snapshotted unit price and prep cost |
| `expenses` | `shop_id` | Date, category (`staff`, `rent`, `electricity`, `misc`), amount |
| `competitors` | `shop_id` | Name, address, rating, reviews, hours, focus text, source (`google_maps` or `owner`) |
| `competitor_prices` | `shop_id` | Item, their price, optional our price, `is_sample` |
| `recommendations` | `shop_id` | Stable `code`, title, body, impact, status (`todo`, `in_progress`, `done`), source (`rules` or `openai`) |

## API

All JSON routes live under `/api`. Send `Authorization: Bearer <token>` except for register, login, 2FA login, forgot/reset password, and health. Interactive docs: `http://127.0.0.1:8000/docs`.

| Method | Path | What it does |
| --- | --- | --- |
| POST | `/api/auth/register` | Create a shop and owner. `starter_menu: true` copies the three sample plates |
| POST | `/api/auth/login` | Returns a JWT (7 days by default). If 2FA is on, returns `requires_2fa` and a short-lived `challenge_token` instead |
| POST | `/api/auth/login/2fa` | Exchange the challenge token and 6-digit Gmail code for a JWT |
| POST | `/api/auth/login/2fa/resend` | Send a fresh 2FA code after the cooldown |
| POST | `/api/auth/password/forgot` | Email a reset code. The reply does not say whether the account exists |
| POST | `/api/auth/password/reset` | `{ email, code, new_password, confirm_password }` |
| POST | `/api/auth/password/change` | Signed-in password change. Needs the current password |
| GET | `/api/auth/security` | Recovery Gmail and 2FA status |
| POST | `/api/auth/security/recovery-email` | Send a code to a Gmail address |
| POST | `/api/auth/security/recovery-email/verify` | Confirm that Gmail address |
| POST | `/api/auth/security/2fa/enable` | Send a setup code. 2FA turns on only after `/enable/confirm` |
| POST | `/api/auth/security/2fa/disable` | Turn 2FA off with the current password or a fresh code |
| GET | `/api/auth/me` | Current user and shop |
| GET, PATCH | `/api/shop` | Read or update name, address, city, hours, WhatsApp, Maps link |
| GET | `/api/dashboard?as_of=YYYY-MM-DD` | KPIs, 30-day series, monthly bars, dish margins, low stock, WhatsApp text |
| GET, POST, PATCH | `/api/ingredients` | Raw-material catalogue |
| GET, POST, DELETE | `/api/purchases` | Bills. POST accepts g for a kg ingredient and stores the converted quantity |
| GET | `/api/materials/summary` | Today’s spend, month spend, spend by category, low stock |
| GET, POST, PATCH, DELETE | `/api/menu` | Dishes. DELETE archives the dish |
| PUT | `/api/menu/{id}/recipe` | Replace the ingredient lines |
| GET | `/api/menu/{id}/costing` | Prep cost, profit per plate, food margin |
| POST | `/api/menu/what-if` | Ingredient cost and selling-price overrides against the last 30 days of plates |
| GET, PUT | `/api/sales/days?sale_date=` | One day’s plates and expenses. PUT replaces that day |
| GET | `/api/sales/month?year=&month=` | Daily ledger, totals, projection |
| GET | `/api/sales/export?view=summary\|lines` | CSV (UTF-8 with BOM so Excel on Windows opens ₹ cleanly) |
| GET | `/api/locality` | Shop listing used by the area page |
| GET, POST, PATCH, DELETE | `/api/competitors` | Competitor directory |
| POST, PATCH, DELETE | `/api/competitor-prices` | Price comparisons. Editing a sample row clears the sample flag |
| GET | `/api/demand` | Benchmark checklist vs this shop’s menu |
| GET, POST | `/api/advisor/recommendations`, `/api/advisor/refresh` | Rebuild advice, keep status on rows you already moved |
| PATCH | `/api/advisor/recommendations/{id}` | `{ "status": "todo" \| "in_progress" \| "done" }` |
| GET | `/api/growth/kit` | Order link, broadcast, review request |
| GET | `/api/health` | Database ping |

Passwords are hashed with bcrypt. The token’s `sub` is the user id. The API loads that user and uses **their** `shop_id`. A forged `shop_id` claim is never trusted, and a bad or expired token is 401.

If `OPENAI_API_KEY` is set, refresh may append up to three extra notes. If the call fails or the key is empty, the rule-based list is unchanged. The rules cover a chicken price spike, thin food margins, the Google review gap, Pepper Chicken / Schezwan fried rice / chilli chicken / chicken noodles, an egg-rice + half Chicken-65 combo, a late Friday–Sunday close when neighbours are open late, a weak WhatsApp share, low stock, and a thin net margin.

## Run it on Windows (PowerShell + VS Code)

You need Python 3.12 and Node.js 22 (Node 20 is fine for the UI). From the repo root:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
$env:DATABASE_URL = "sqlite:///./spicebooks.db"
$env:JWT_SECRET = "dev-only-change-me"
$env:SEED_ON_STARTUP = "true"
python -m uvicorn app.main:app --reload --port 8000
```

If PowerShell blocks the venv script: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The Vite dev server proxies `/api` to port 8000.

In VS Code, open the folder, install the Python extension, choose `backend\.venv` as the interpreter, and run the **SpiceBooks API** launch config in `.vscode/launch.json` (it uses debugpy and the same SQLite settings). Start the frontend with `npm run dev` from the integrated terminal.

Tests:

```powershell
cd backend
python -m pytest
cd ..\frontend
npm run typecheck
npm run build
```

## Docker Compose (VPS)

From the repo root, with Docker installed:

```bash
cp .env.example .env
# edit JWT_SECRET before you expose the port
docker compose up --build -d
```

- Postgres 16 stores the books in the `pgdata` volume.
- The API waits until Postgres accepts connections, creates tables, and seeds when `SEED_ON_STARTUP=true`.
- Nginx serves the built UI and proxies `/api` to the API. Nothing else is published.
- Nginx serves `manifest.webmanifest` as `application/manifest+json` and `sw.js` as JavaScript with `Cache-Control: no-cache`, so an installed phone checks for a new service worker after each redeploy. Hashed files under `/assets/` are cached.
- Open `http://<server>:8080` (or `APP_PORT`). The Android install steps above use the live HTTPS site.

`docker compose logs -f backend` shows the seed. To stop: `docker compose down`. Add `-v` only if you mean to delete the database volume.

### Gmail SMTP App Password

Password reset and 2FA need a Gmail account that can send mail.

1. Sign in to the Gmail account that will send SpiceBooks mail.
2. Open [Google Account security](https://myaccount.google.com/security) and turn on **2-Step Verification**.
3. Open [App passwords](https://myaccount.google.com/apppasswords).
4. Create an app password named `SpiceBooks`. Google shows 16 letters, often in four groups.
5. Copy `.env.example` to `.env` and set:
   - `SMTP_HOST=smtp.gmail.com`
   - `SMTP_PORT=587` (STARTTLS) or `465` (SSL)
   - `SMTP_USER` to the full Gmail address
   - `SMTP_PASSWORD` to the 16-letter App Password with spaces removed
   - `SMTP_FROM` to `SpiceBooks <that-gmail-address>`
   - `SMTP_USE_TLS=true` for port 587. For port 465, SSL is used automatically.
6. Leave `AUTH_DEV_EXPOSE_OTP=false` on the VPS. Set it to `true` only on a local machine when you need the API to echo OTP codes for testing.
7. Restart Compose: `docker compose up --build -d`.

If SMTP is empty, sign-in still works. Forgot password and 2FA return a clear error instead of crashing. Demo shops keep 2FA off, so `owner@saltandpepper.example` and `owner@coastalbites.example` still sign in with email and password only.

For a laptop that already has Python, you do not need Docker. SQLite is the supported local database. Production on a VPS should use the Compose Postgres URL, not a SQLite file inside the container, because that file disappears when the container is recreated.

## Sample month

On startup with `SEED_ON_STARTUP=true`, both demo shops get 30 days of plates, bills, and expenses ending today (IST). The flagship menu prices are sample board prices (Chicken Fried Rice ₹140, Egg Fried Rice ₹110, Chicken-65 Fry ₹160). One recent chicken bill is higher than the earlier ones so the food-cost alert has a real spike to point at. Packaging is kept under a reorder point of 100 pieces, and LPG finishes below one cylinder.

Running the seed twice does not duplicate the shops.

## Tests

`backend/tests` covers:

- register, login, `/me`, wrong password, duplicate email, missing and expired JWT
- change password, forgot/reset password, Gmail 2FA setup and login, hashed OTP storage, and startup against a database that does not yet have the new user columns
- tenant isolation across ingredients, purchases (including average cost), menu, sales, dashboard totals, competitors, and recommendations
- weighted average and latest cost, including a gram purchase of a kg ingredient, low stock, and category spend
- prep cost, profit, food margin, and the what-if hike
- daily P&L, stock consumption, monthly projection, and CSV
- competitor and price CRUD, and the Salem demand checklist
- advisor rupee math (combo, reviews, spike, thin margin) and status that survives a refresh
- the seeded flagship profile, six competitors, 30 sale days, stock identity, and the second tenant

```bash
cd backend
python -m pip install -r requirements.txt
python -m pip check
python -m pytest
```

## Project layout

```text
backend/app/main.py            FastAPI app, CORS, startup seed
backend/app/models.py          tables
backend/app/services/          costing, stock, P&L, advisor, WhatsApp text
backend/app/data/market.py     verified profile, competitors, recipes, benchmarks
backend/app/seed.py            30-day sample books
backend/tests/                 pytest
frontend/src/pages/            Today, Sales, Stock, Menu, Area, Grow, Account
frontend/src/components/PwaChrome.tsx  install banner and offline note
frontend/public/icons/         home-screen icons, including maskable
frontend/nginx.conf            Docker static host, PWA headers, /api proxy
docker-compose.yml
.env.example
```

Change `JWT_SECRET` before anyone else can reach the server. The demo passwords are for the seeded shops only.
