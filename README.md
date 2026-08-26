# 🏋️ Gym Slot Booking System

A full-stack system for booking limited-capacity gym time slots — built for the
*Full-Stack System Design & Build Challenge*.

Straight CRUD (view / book / cancel) is table stakes for this brief. What makes
this implementation different:

| Feature | Why it matters |
|---|---|
| **Race-condition-proof booking** | Booking uses a single conditional `UPDATE ... WHERE booked_count < capacity` instead of a read-then-write check, so the database — not application code — guarantees a slot can *never* be oversold, even under many simultaneous requests for the last spot. |
| **Automatic waitlist + FIFO promotion** | When a slot is full, a booking attempt joins a waitlist instead of failing outright. When someone cancels, the longest-waiting person is automatically promoted and everyone else's position shifts up. |
| **Live capacity via WebSocket** | Every connected browser tab receives a push update the instant any slot's remaining count changes — no polling. |
| **JWT auth with roles** | Users register/login; admins can create new slots. The first user to register on a fresh database automatically becomes admin, so the demo needs no manual DB editing. |

---

## Architecture

```
gym-slot-booking/
├── backend/                 FastAPI + SQLAlchemy + SQLite
│   ├── app/
│   │   ├── main.py          App entrypoint, mounts API + serves the frontend
│   │   ├── config.py        Settings (secret key, DB url, etc.)
│   │   ├── database.py      SQLAlchemy engine/session
│   │   ├── models.py        User, Slot, Booking ORM models
│   │   ├── schemas.py       Pydantic request/response models
│   │   ├── auth.py          Password hashing + JWT issuing/validation
│   │   ├── crud.py          Core logic: atomic booking, cancel + waitlist promotion
│   │   ├── ws.py            WebSocket connection manager (broadcast)
│   │   └── routers/
│   │       ├── auth.py      POST /api/auth/register, /api/auth/login
│   │       ├── slots.py     GET/POST /api/slots, WS /api/slots/ws
│   │       └── bookings.py  POST/DELETE /api/bookings, GET /api/bookings/mine
│   ├── seed.py               Creates a demo admin user + 6 demo slots
│   └── requirements.txt
├── frontend/
│   └── index.html            Single-file UI (vanilla JS + Tailwind via CDN, no build step)
└── README.md
```

The backend serves the frontend directly (`StaticFiles` mounted at `/`), so
**one command runs the entire app** — no separate frontend dev server or
build step needed.

---

## How to Run

### Requirements
- Python 3.9+

### Steps

```bash
# 1. Unzip and enter the project
cd gym-slot-booking/backend

# 2. Create a virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Seed the database with a demo admin + sample slots
python seed.py

# 5. Run the app
uvicorn app.main:app --reload
```

Then open **http://127.0.0.1:8000** in your browser.

- Interactive API docs: **http://127.0.0.1:8000/docs**
- Demo admin login: `admin` / `admin123` (created by `seed.py`)
- Or click "Register" to create your own account — the first account created
  on a totally empty database is automatically made admin.

### Trying out the concurrency guarantee

Open the app in two browser tabs (or use `/docs` with two API clients) logged
in as different users, and book the same nearly-full slot at the same time —
only one can ever get the last seat; the other is placed on the waitlist,
with no chance of the slot going over capacity.

---

## API Summary

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/auth/register` | – | Create an account, returns a JWT |
| POST | `/api/auth/login` | – | Log in, returns a JWT |
| GET | `/api/slots` | – | List all slots with live remaining capacity |
| POST | `/api/slots` | admin | Create a new slot |
| WS | `/api/slots/ws` | – | Subscribe to live slot capacity updates |
| POST | `/api/bookings/{slot_id}` | user | Book a slot (or join waitlist if full) |
| DELETE | `/api/bookings/{booking_id}` | user | Cancel a booking (frees the seat, promotes waitlist) |
| GET | `/api/bookings/mine` | user | List the current user's bookings |

Full interactive documentation (with request/response schemas) is available
at `/docs` once the server is running.
