# DURGA — Frontend

React (Create React App + CRACO) client for **DURGA**, the community emergency response
app. See the [root README](../README.md) for the full product overview, the SOS workflow,
and backend configuration.

## Tech
- React + React Router
- Tailwind CSS + shadcn/ui components (`src/components/ui`)
- TanStack Query for server state
- Clerk React SDK (Emergent-managed auth, Google sign-in)

## Environment
`frontend/.env`:
```
REACT_APP_BACKEND_URL=<public backend base URL>
```
All API calls are made to `${REACT_APP_BACKEND_URL}/api/...`. Never hardcode the URL.

## Key screens (`src/pages`)
- **AuthPage** — sign in / sign up.
- **PinSetup** — set the 4-digit cancellation PIN on first use.
- **Home** — the SOS button, live location status and nearby-responder preview.
- **Responder** — opt-in/availability toggles, location sharing, alert-device setup and
  incoming SOS alerts.
- **IncidentPage** — live incident detail. The originator can resolve/cancel (with PIN);
  a responder can only acknowledge and navigate.
- **History** — past incidents raised or responded to.

## Scripts
This project runs under supervisor in the Emergent environment. Dependencies are managed
with **yarn** (do not use npm).

```bash
yarn install
sudo supervisorctl restart frontend   # restart the dev server
```

The dev server supports hot reload; a restart is only needed after dependency or env
changes.
