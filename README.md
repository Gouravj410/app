# DURGA — Community Emergency Response Network

DURGA is a web-first personal-safety app. In an emergency, a person taps **SOS** and,
after a short countdown, their live GPS position is sent to the **nearest opted-in,
available responders within a set radius**. Responders receive the alert, acknowledge
in one tap, and navigate to the person in distress. DURGA supports — but never replaces —
official emergency services (call **112** in India).

> **Safety note:** DURGA is a community aid tool, not a substitute for the police,
> ambulance or fire services. Always call the official emergency number first when life
> is at risk.

---

## How it works

### Roles
Every signed-in user is both:
- an **Emergency User** — can raise an SOS, and
- a potential **Responder** — can opt in to receive and answer nearby SOS alerts.

### The core flow
1. **Sign in** with Google (Emergent-managed authentication).
2. **Set a 4-digit cancellation PIN** on first use. This PIN is required to cancel or
   resolve an SOS, so nobody but the originator can silence their own alert. It is stored
   only as a salted hash.
3. **Raise an SOS** — tap the SOS button. After a 3-second countdown (which can be
   stopped), the browser captures a fresh GPS fix and one incident is created.
4. **Responder selection (backend)** — the server picks the nearest responders who are:
   - opted in **and** available,
   - have shared a location within the freshness window (default 5 min),
   - have an alert-capable device registered, and
   - are within the SOS radius (default 1 km).
   The person who raised the SOS is always excluded from their own alert.
5. **Alert & acknowledge** — selected responders see the incident on their Responder
   dashboard and get a push attempt. The first tap of **Acknowledge** moves the incident
   to `ACKNOWLEDGED` and tells the originator who is on the way.
6. **Close** — **only the originator** can close the incident:
   - **Resolve** (I'm safe) — requires the PIN.
   - **Cancel** — requires the PIN.
   Responders can acknowledge and navigate, but **cannot** resolve or cancel an incident.

### Incident lifecycle
`CREATED → ALERTING → ACKNOWLEDGED → RESOLVED`, or `→ CANCELLED` at any active stage.

---

## Tech stack
- **Frontend:** React (Create React App + CRACO), Tailwind CSS, shadcn/ui, React Router,
  TanStack Query, Clerk React SDK.
- **Backend:** FastAPI (async), Motor (MongoDB), web-push (VAPID) for notifications.
- **Database:** MongoDB (all documents keyed by UUID).
- **Auth:** Emergent-managed Clerk (Google sign-in).

---

## Project structure
```
/app
├── backend/
│   ├── server.py          # FastAPI app, all /api routes, dispatch & eligibility engine
│   ├── notifications.py    # Web-push sending and attempt recording
│   ├── clerk_auth.py       # Clerk session verification
│   ├── requirements.txt
│   ├── .env                # MONGO_URL, DB_NAME, VAPID keys, SOS tuning (not committed)
│   └── tests/              # pytest API suite + E2E helpers
├── frontend/
│   ├── src/
│   │   ├── pages/          # Home (SOS), Responder, IncidentPage, History, AuthPage, PinSetup
│   │   ├── components/     # AppShell, incident/, responder/, home/, auth/, ui/ (shadcn)
│   │   ├── hooks/          # useGeolocation, useNow
│   │   └── lib/            # api client, format helpers, push helpers
│   └── .env                # REACT_APP_BACKEND_URL (not committed)
└── README.md
```

---

## Configuration

### Backend (`backend/.env`)
| Variable | Purpose | Default |
|---|---|---|
| `MONGO_URL` | MongoDB connection string | — |
| `DB_NAME` | Database name | — |
| `CORS_ORIGINS` | Allowed CORS origins | `*` |
| `SOS_RADIUS_KM` | Max distance a responder can be from an SOS | `1` |
| `LOCATION_FRESHNESS_MINUTES` | How recent a responder's location must be | `5` |
| `MAX_RESPONDERS` | Max responders alerted per dispatch round | `5` |
| `PIN_MAX_ATTEMPTS` | Wrong-PIN attempts before a temporary lock | `5` |
| `VAPID_PUBLIC_KEY` / `VAPID_PRIVATE_KEY` / `VAPID_SUBJECT` | Web-push (VAPID) keys | — |

Clerk keys (`CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY`) are provisioned by the
Emergent-managed auth integration.

### Frontend (`frontend/.env`)
| Variable | Purpose |
|---|---|
| `REACT_APP_BACKEND_URL` | Public base URL of the backend (all API calls use this + `/api`) |

> Do not hardcode URLs or ports. The frontend always calls the backend via
> `REACT_APP_BACKEND_URL`; the backend always reads Mongo via `MONGO_URL`.

---

## Running locally
The app runs under **supervisor**; do not start servers manually.

```bash
# install dependencies
cd /app/backend && pip install -r requirements.txt
cd /app/frontend && yarn install

# (re)start services
sudo supervisorctl restart backend
sudo supervisorctl restart frontend
sudo supervisorctl restart all
```

- Backend: internal `0.0.0.0:8001`, all routes under `/api`.
- Frontend: port `3000`, proxied to `REACT_APP_BACKEND_URL`.

---

## Key API endpoints (prefix `/api`)
| Method & path | Who | Purpose |
|---|---|---|
| `GET /me` | any user | Profile, PIN status, responder readiness |
| `POST /me/pin` | any user | Set / change the 4-digit PIN |
| `PUT /responder/profile` | any user | Opt in/out, toggle availability |
| `POST /locations` | responder | Share a foreground GPS fix |
| `POST /devices` | responder | Register a push device |
| `GET /responders/nearby` | any user | Preview eligible responders for a point |
| `POST /incidents` | originator | Raise an SOS (returns the existing active one if any) |
| `GET /incidents/active` | originator | My current active SOS |
| `GET /incidents/assigned` | responder | Active incidents I was selected for |
| `GET /incidents/{id}` | originator / selected responder | Incident detail |
| `POST /incidents/{id}/acknowledge` | selected responder | Commit to help |
| `POST /incidents/{id}/resolve` | **originator only (PIN)** | Mark resolved |
| `POST /incidents/{id}/cancel` | **originator only (PIN)** | Cancel the SOS |
| `POST /incidents/{id}/realert` | originator | Search again for responders |

---

## Testing
```bash
cd /app/backend/tests
python -m pytest test_durga_api.py -n 0 -q   # run serially (shared responder state)
```
Tests sign in via Clerk sign-in tickets for dev test users; see
`/app/memory/test_credentials.md`.

---

## Notes & limitations
- **Location** is captured only in the foreground (on tapping SOS or "Share location").
  There is no background tracking.
- **Push delivery** depends on the browser/device supporting web push and the user
  granting permission; embedded previews may refuse permission, so open DURGA in its own
  tab to enable alerts.
