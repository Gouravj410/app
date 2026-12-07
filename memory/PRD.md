# DURGA — PRD

## Original problem statement
Build DURGA, a full-stack, web-first emergency response platform designed to support a later native Android mobile application through Emergent's Web-to-Mobile conversion. Two-hour minimal working prototype. React (non-Next.js) web app, ONE shared backend + ONE shared database, all business logic in the backend for reuse by a future React Native client. Features only: (1) basic user access — login/registration, Emergency User & Responder roles, opt-in as responder, availability on/off; (2) location — browser GPS lat/lng/timestamp/accuracy, responder location updates, handle denied/unavailable, no background tracking; (3) nearby responder engine — backend Haversine, configurable 1 km radius, opted-in + available only, configurable 5-minute freshness, exclude originator, require active valid notification-capable device registration, nearest N (configurable), honest when none; (4) incidents — manual SOS, unique incident with location/timestamp/accuracy, store selected responders + notification attempts, statuses CREATED/ALERTING/ACKNOWLEDGED/RESOLVED/CANCELLED, responder acknowledge, simple history; (5) screens — login/registration, emergency home with prominent SOS, responder dashboard, active incident, history; (6) polling live updates; (7) data — users, responder profiles, registered devices (separate from user identity, many per user), responder locations, incidents, incident recipients & acknowledgements; (8) documented reusable API; (9) shared notification service with separate web/Android registrations (platform, provider, token, active), tokens not interchangeable, no faked delivery; (10) security — no service-account creds in frontend, incident access limited to originator + selected responders, PINs only as secure hashes, no PIN/personal details in push payloads. Design: professional, responsive, restrained dark navy/white/red, clear status indicators, large accessible controls. Do not start mobile conversion yet.

User choices: Emergent-managed Google sign-in; a 4-digit cancellation PIN set once at onboarding; real browser push subscription; no existing repo; "Nothing should be just UI, everything should be real".

## Architecture
- Frontend: React 19 (CRA + craco, the platform template; Vite not used), Tailwind + shadcn/ui, @tanstack/react-query polling (5 s), @clerk/react v6 (Google only), service worker `public/sw.js` for Web Push.
- Backend: FastAPI `backend/server.py`, `backend/clerk_auth.py` (Clerk verification), `backend/notifications.py` (shared push service: webpush via pywebpush/VAPID; FCM HTTP v1 via google-auth when `FCM_SERVICE_ACCOUNT_JSON` is set). OpenAPI at `/api/docs`; contract in `backend/API.md`.
- MongoDB collections: users, responder_profiles, devices, responder_locations, incidents, incident_recipients, notification_attempts.
- Config (backend/.env): SOS_RADIUS_KM, LOCATION_FRESHNESS_MINUTES, MAX_RESPONDERS, PIN_MAX_ATTEMPTS, VAPID_PUBLIC_KEY/PRIVATE_KEY/SUBJECT.

## User personas
- Emergency user: needs one-tap SOS that carries their GPS position to nearby helpers.
- Community responder: opts in, shares foreground location, receives push alerts, acknowledges and navigates.

## Core requirements (static)
See original statement: auth, location, eligibility engine, incidents, 5 screens, polling, data model, API, notification architecture, security.

## Implemented (2026-12-06)
- Google sign-in (Clerk), first-login user record, one-time 4-digit PIN (PBKDF2-SHA256, 5-try lock for 15 min)
- Responder opt-in/availability, readiness reasons, foreground location share (+ optional 2-min re-share while page open)
- Device registration (web/webpush, android/fcm) with per-provider token validation, takeover protection, test push
- Eligibility engine (Haversine, radius, freshness, availability, device readiness, exclude originator, max N, funnel stats)
- SOS with 3-s abortable countdown, incident creation, dispatch, real web push attempts recorded honestly (ACCEPTED/FAILED/NOT_CONFIGURED), re-search
- Incident page (stepper, coordinates, maps/directions, recipients, attempt log, timeline), acknowledge, cancel/resolve with PIN, history
- Testing: iteration_1 — backend 30/30, all requested frontend flows pass

## Change (2026-12-07): responder-resolve removed + UI polish
- Responders can no longer resolve or cancel; only the originator can, with their PIN (backend 403 for others, 'Mark resolved' button removed from responder view).
- Dark UI polished (not redesigned) across SOS home, Responder, incident detail, sign-in/PIN: background depth, animated SOS pulse, elevated rounded cards, nav active pill, glowing status step.
- READMEs (root + frontend) rewritten to describe the built product.
- Verified: API responder-resolve 403, originator-resolve works, backend suite 30/30 serial, screenshots of all 4 screens.

## Verification (2026-12-06, iteration_2)
- Environment restored (missing .env files, empty DB): backend/.env + frontend/.env recreated, NEW VAPID keys generated (old browser subscriptions invalid), Clerk re-provisioned (new Clerk app; test users re-created)
- E2E web-to-backend SOS flow: all 8 checks pass. Simulated in test: synthetic web-push devices, emulated geolocation, Clerk ticket sign-in. Real push delivery still unverified.

## Prioritized backlog
- P0: Provide FCM service account (FCM_SERVICE_ACCOUNT_JSON) + Android app with FCM token registration; set real VAPID_SUBJECT contact email
- P1: Feedback toast on "Search again" with no new responders; stepper label truncation at 390 px; wider PIN dialog margins on mobile; staleness flag for old SOS fixes
- P2: Notify originator/responders on acknowledge/cancel; Mongo geospatial index for scale; partial unique guard against double SOS race

## Next tasks
- Real push validation on a physical browser/phone; then Web-to-Mobile conversion
