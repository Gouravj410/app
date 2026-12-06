# DURGA API (shared by web and the future React Native / Android client)

Base URL: `<REACT_APP_BACKEND_URL>/api`. Interactive OpenAPI docs: `/api/docs` (schema: `/api/openapi.json`).
Auth: every route except `/push/config` and `/clerk/config` needs `Authorization: Bearer <Clerk session token>`
(web: `useAuth().getToken()`; React Native: `@clerk/clerk-expo` `getToken()`). Timestamps are ISO 8601 UTC.

## Auth / profile
| Method | Path | Body | Notes |
|---|---|---|---|
| GET | `/clerk/config` | – | Public. Clerk publishable key + proxy URL |
| GET | `/me` | – | User, `has_pin`, `responder` state (opt-in, availability, location, readiness reasons, config) |
| POST | `/me/pin` | `{pin, current_pin?}` | 4 digits. Stored as PBKDF2-SHA256 hash. `current_pin` required to change |

## Responder & location
| Method | Path | Body | Notes |
|---|---|---|---|
| GET | `/responder/profile` | – | Same object as `me.responder` |
| PUT | `/responder/profile` | `{opted_in?, available?}` | Opting out also switches availability off and deletes stored location |
| POST | `/locations` | `{lat, lng, accuracy, captured_at}` | Foreground fix only. Requires opt-in (409 otherwise) |
| GET | `/responders/nearby?lat&lng` | – | Eligible responders near a point: distances + funnel stats, no identities |

## Devices / push
| Method | Path | Body | Notes |
|---|---|---|---|
| GET | `/push/config` | – | Public. `webpush.vapid_public_key`, `webpush.ready`, `fcm.ready` |
| POST | `/devices` | `{device_id, platform, provider, token, app_version?}` | `web`+`webpush` (token = PushSubscription JSON string) or `android`+`fcm` (token = FCM registration token). Mismatched pairs/format → 422. Upsert key: (platform, device_id) |
| GET | `/devices` | – | My devices; token never returned (`token_hint` only) |
| DELETE | `/devices/{id}` | – | Deactivate (soft) |
| POST | `/devices/{id}/test` | – | Sends a real test push; returns provider result |

## Incidents
| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/incidents` | `{lat, lng, accuracy, captured_at}` | Raise SOS. Selects nearest eligible responders and pushes to them. Returns 200 + `existing: true` if you already have an active SOS |
| GET | `/incidents/active` | – | My active SOS (`{incident: view|null}`) |
| GET | `/incidents/assigned` | – | Active incidents I was selected for |
| GET | `/incidents/history` | – | Raised by me or selected for me (latest 50) |
| GET | `/incidents/{id}` | – | Originator or selected responders only (404 otherwise) |
| POST | `/incidents/{id}/acknowledge` | – | Selected responder only |
| POST | `/incidents/{id}/cancel` | `{pin}` | Originator only, PIN verified. 5 wrong PINs → 15 min lock (423) |
| POST | `/incidents/{id}/resolve` | `{pin?}` | Originator with PIN, or a responder who acknowledged |
| POST | `/incidents/{id}/realert` | – | Originator: search again for eligible responders not yet alerted |

Incident view: `{incident, role: "originator"|"responder", recipients[], my_recipient, attempts[]}`.
Statuses: `CREATED → ALERTING → ACKNOWLEDGED → RESOLVED | CANCELLED`.
Notification attempt status: `ACCEPTED` (push provider accepted it; not a delivery receipt), `FAILED`, `NOT_CONFIGURED`.

## Eligibility (server-side, `find_eligible` in server.py)
Opted in AND available, not the originator, location `captured_at` within `LOCATION_FRESHNESS_MINUTES`,
at least one active device whose provider is configured on the server, Haversine distance ≤ `SOS_RADIUS_KM`;
nearest first, capped at `MAX_RESPONDERS`. Config lives in `backend/.env`.

## Push payload (never contains PINs, names or contact details)
`{type: "SOS_ALERT", title, body: "Someone about 380 m away needs help…", incident_id, url: "/incident/<id>"}`
