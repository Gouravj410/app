import asyncio
import hashlib
import hmac
import logging
import math
import os
import secrets
import uuid
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal, Optional

import requests
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Response
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, IndexModel, ReturnDocument
from starlette.concurrency import run_in_threadpool
from starlette.middleware.cors import CORSMiddleware

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

try:  # launched as `backend.server` (the default)
    from backend.clerk_auth import clerk_router, require_user
    from backend import notifications
except ModuleNotFoundError:  # launched from inside backend/ as `server`
    from clerk_auth import clerk_router, require_user
    import notifications

client = AsyncIOMotorClient(os.environ["MONGO_URL"], tz_aware=True)
db = client[os.environ["DB_NAME"]]

SOS_RADIUS_KM = float(os.environ["SOS_RADIUS_KM"])
LOCATION_FRESHNESS = timedelta(minutes=float(os.environ["LOCATION_FRESHNESS_MINUTES"]))
MAX_RESPONDERS = int(os.environ["MAX_RESPONDERS"])
PIN_MAX_ATTEMPTS = int(os.environ["PIN_MAX_ATTEMPTS"])
PIN_LOCK = timedelta(minutes=15)
ACTIVE = ["CREATED", "ALERTING", "ACKNOWLEDGED"]
ENV = "live" if os.environ.get("CLERK_PUBLISHABLE_KEY", "").startswith("pk_live_") else "preview"

INDEXES: dict[str, list[IndexModel]] = {
    "users": [IndexModel([("user_id", ASCENDING)], name="user_id", unique=True)],
    "responder_profiles": [
        IndexModel([("user_id", ASCENDING)], name="user_id", unique=True),
        IndexModel([("opted_in", ASCENDING), ("available", ASCENDING)], name="opted_available"),
    ],
    "devices": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("platform", ASCENDING), ("device_id", ASCENDING)], name="platform_device", unique=True),
        IndexModel([("user_id", ASCENDING), ("active", ASCENDING)], name="user_active"),
        IndexModel([("token", ASCENDING)], name="token"),
    ],
    "responder_locations": [
        IndexModel([("user_id", ASCENDING)], name="user_id", unique=True),
        IndexModel([("captured_at", DESCENDING)], name="captured_at_desc"),
    ],
    "incidents": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("originator_id", ASCENDING), ("status", ASCENDING)], name="originator_status"),
        IndexModel([("created_at", DESCENDING)], name="created_at_desc"),
    ],
    "incident_recipients": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("incident_id", ASCENDING), ("responder_id", ASCENDING)], name="incident_responder", unique=True),
        IndexModel([("responder_id", ASCENDING)], name="responder_id"),
    ],
    "notification_attempts": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("incident_id", ASCENDING), ("attempted_at", ASCENDING)], name="incident_attempted"),
    ],
}


async def ensure_indexes() -> None:
    for collection, models in INDEXES.items():
        for model in models:
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:
                logging.getLogger(__name__).error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)


app = FastAPI(
    title="DURGA API",
    version="0.1.0",
    description="Shared backend for the DURGA web and Android clients. Every route except /push/config and "
                "/clerk/config needs `Authorization: Bearer <Clerk session token>`.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)
api_router = APIRouter(prefix="/api")


# ---------- helpers ----------

def now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


def first_name(name: Optional[str]) -> str:
    return (name or "Someone").split()[0]


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def fmt_distance(m: float) -> str:
    return f"{round(m)} m" if m < 1000 else f"{m / 1000:.1f} km"


def hash_pin(pin: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 310_000)
    return f"pbkdf2_sha256$310000${salt.hex()}${digest.hex()}"


def verify_pin(pin: str, stored: str) -> bool:
    _, iterations, salt, digest = stored.split("$")
    calc = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), int(iterations))
    return hmac.compare_digest(calc.hex(), digest)


def clamp_ts(ts: datetime) -> datetime:
    ts = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    return min(ts, now())


def _clerk_profile(user_id: str) -> dict:
    r = requests.get(f"https://api.clerk.com/v1/users/{user_id}", timeout=10,
                     headers={"Authorization": f"Bearer {os.environ['CLERK_SECRET_KEY']}", "User-Agent": "durga-app"})
    r.raise_for_status()
    u = r.json()
    email = next((e["email_address"] for e in u.get("email_addresses", [])
                  if e["id"] == u.get("primary_email_address_id")), None)
    name = " ".join(x for x in (u.get("first_name"), u.get("last_name")) if x) or (email or "DURGA user").split("@")[0]
    return {"name": name, "email": email}


async def current_user(auth: dict = Depends(require_user)) -> dict:
    uid = auth["user_id"]
    user = await db.users.find_one({"user_id": uid}, {"_id": 0})
    if user is None:
        try:
            profile = await run_in_threadpool(_clerk_profile, uid)
        except requests.RequestException:
            raise HTTPException(503, "Could not reach the sign-in service. Please try again.")
        user = await db.users.find_one_and_update(
            {"user_id": uid},
            {"$setOnInsert": {"user_id": uid, **profile, "pin_hash": None, "pin_failed_attempts": 0,
                              "pin_locked_until": None, "created_at": now(), "env": ENV}},
            upsert=True, projection={"_id": 0}, return_document=ReturnDocument.AFTER)
    return user


def public_user(u: dict) -> dict:
    return {"user_id": u["user_id"], "name": u.get("name"), "email": u.get("email"),
            "has_pin": bool(u.get("pin_hash")), "created_at": u.get("created_at")}


def public_device(d: dict) -> dict:
    out = {k: v for k, v in d.items() if k != "token"}
    out["token_hint"] = notifications.token_hint(d["provider"], d["token"])
    out["provider_ready"] = notifications.provider_ready(d["provider"])
    return out


async def check_pin(user: dict, pin: str) -> None:
    locked = user.get("pin_locked_until")
    if locked and locked > now():
        mins = max(1, math.ceil((locked - now()).total_seconds() / 60))
        raise HTTPException(423, f"Too many wrong PINs. Try again in {mins} minute(s).")
    if not user.get("pin_hash"):
        raise HTTPException(409, "No cancellation PIN is set for this account")
    if verify_pin(pin, user["pin_hash"]):
        await db.users.update_one({"user_id": user["user_id"]},
                                  {"$set": {"pin_failed_attempts": 0, "pin_locked_until": None}})
        return
    updated = await db.users.find_one_and_update({"user_id": user["user_id"]}, {"$inc": {"pin_failed_attempts": 1}},
                                                 return_document=ReturnDocument.AFTER)
    left = PIN_MAX_ATTEMPTS - updated["pin_failed_attempts"]
    if left <= 0:
        await db.users.update_one({"user_id": user["user_id"]},
                                  {"$set": {"pin_locked_until": now() + PIN_LOCK, "pin_failed_attempts": 0}})
        raise HTTPException(423, "Too many wrong PINs. PIN entry is locked for 15 minutes.")
    raise HTTPException(403, f"Wrong PIN. {left} attempt(s) left.")


async def responder_state(uid: str) -> dict:
    profile = await db.responder_profiles.find_one({"user_id": uid}, {"_id": 0}) or {
        "user_id": uid, "opted_in": False, "available": False, "updated_at": None}
    loc = await db.responder_locations.find_one({"user_id": uid}, {"_id": 0})
    alert_devices = await db.devices.count_documents(
        {"user_id": uid, "active": True, "provider": {"$in": notifications.ready_providers()}})
    fresh = bool(loc and loc["captured_at"] >= now() - LOCATION_FRESHNESS)
    reasons = []
    if not profile["opted_in"]:
        reasons.append("You have not opted in as a responder.")
    elif not profile["available"]:
        reasons.append("Your availability is switched off.")
    if profile["opted_in"]:
        if not loc:
            reasons.append("You have not shared your location yet.")
        elif not fresh:
            reasons.append(f"Your last location is older than {int(LOCATION_FRESHNESS.total_seconds() // 60)} minutes.")
        if not alert_devices:
            reasons.append("No alert-capable device is registered for you.")
    return {**profile, "location": loc, "location_fresh": fresh, "alert_devices": alert_devices,
            "eligible": not reasons, "reasons": reasons,
            "config": {"radius_km": SOS_RADIUS_KM, "freshness_minutes": LOCATION_FRESHNESS.total_seconds() / 60,
                       "max_responders": MAX_RESPONDERS}}


async def find_eligible(lat: float, lng: float, exclude_ids: list[str]) -> tuple[list[dict], dict]:
    """Nearest opted-in, available responders with a fresh location and an alert-capable device."""
    stats = {"available_responders": 0, "with_fresh_location": 0, "with_alert_device": 0, "within_radius": 0}
    profiles = await db.responder_profiles.find(
        {"opted_in": True, "available": True, "user_id": {"$nin": exclude_ids}}, {"_id": 0, "user_id": 1}).to_list(10000)
    ids = [p["user_id"] for p in profiles]
    stats["available_responders"] = len(ids)
    if not ids:
        return [], stats
    locs = await db.responder_locations.find(
        {"user_id": {"$in": ids}, "captured_at": {"$gte": now() - LOCATION_FRESHNESS}}, {"_id": 0}).to_list(10000)
    stats["with_fresh_location"] = len(locs)
    device_users = set(await db.devices.distinct("user_id", {
        "user_id": {"$in": [loc["user_id"] for loc in locs]}, "active": True,
        "provider": {"$in": notifications.ready_providers()}}))
    stats["with_alert_device"] = len(device_users)
    names = {u["user_id"]: u.get("name") for u in await db.users.find(
        {"user_id": {"$in": list(device_users)}}, {"_id": 0, "user_id": 1, "name": 1}).to_list(10000)}
    candidates = []
    for loc in locs:
        if loc["user_id"] not in device_users or loc["user_id"] not in names:
            continue
        dist = haversine_m(lat, lng, loc["lat"], loc["lng"])
        if dist <= SOS_RADIUS_KM * 1000:
            candidates.append({"user_id": loc["user_id"], "name": names[loc["user_id"]], "distance_m": dist,
                               "location_captured_at": loc["captured_at"]})
    stats["within_radius"] = len(candidates)
    candidates.sort(key=lambda c: c["distance_m"])
    return candidates[:MAX_RESPONDERS], stats


async def notify_recipient(incident: dict, recipient: dict) -> list[dict]:
    devices = await db.devices.find({"user_id": recipient["responder_id"], "active": True}, {"_id": 0}).to_list(20)
    payload = {  # never include PINs, names or contact details
        "type": "SOS_ALERT",
        "title": "DURGA: emergency nearby",
        "body": f"Someone about {fmt_distance(recipient['distance_m'])} away needs help. Tap to respond.",
        "incident_id": incident["id"],
        "url": f"/incident/{incident['id']}",
    }
    results = await asyncio.gather(*(notifications.send(d, payload) for d in devices))
    attempts = []
    for device, res in zip(devices, results):
        attempts.append({"id": new_id(), "incident_id": incident["id"], "recipient_id": recipient["id"],
                         "responder_id": recipient["responder_id"], "device_id": device["id"],
                         "platform": device["platform"], "provider": device["provider"], "status": res["status"],
                         "http_status": res["http_status"], "error": res["error"], "attempted_at": now()})
        if res["deactivate"]:
            await db.devices.update_one({"id": device["id"]}, {"$set": {
                "active": False, "deactivated_reason": "Push provider reports the subscription is gone",
                "updated_at": now()}})
    return attempts


async def dispatch(incident: dict) -> None:
    """Select the nearest eligible responders not yet alerted and notify them."""
    already = await db.incident_recipients.distinct("responder_id", {"incident_id": incident["id"]})
    selected, stats = await find_eligible(incident["location"]["lat"], incident["location"]["lng"],
                                          [incident["originator_id"], *already])
    t = now()
    recipients = [{"id": new_id(), "incident_id": incident["id"], "responder_id": c["user_id"],
                   "responder_name": first_name(c["name"]), "distance_m": round(c["distance_m"]),
                   "location_captured_at": c["location_captured_at"], "status": "ALERTED", "selected_at": t,
                   "acknowledged_at": None} for c in selected]
    attempts = []
    if recipients:
        await db.incident_recipients.insert_many([dict(r) for r in recipients])
        for batch in await asyncio.gather(*(notify_recipient(incident, r) for r in recipients)):
            attempts.extend(batch)
    if attempts:
        await db.notification_attempts.insert_many([dict(a) for a in attempts])
    accepted = sum(1 for a in attempts if a["status"] == "ACCEPTED")
    round_doc = {"at": t, "selected": len(recipients), "push_accepted": accepted, "push_attempts": len(attempts),
                 "stats": stats, "radius_km": SOS_RADIUS_KM}
    update = {"$push": {"dispatch_rounds": round_doc}, "$set": {"updated_at": t}}
    await db.incidents.update_one({"id": incident["id"]}, update)
    if recipients:
        note = f"{len(recipients)} responder(s) selected; push accepted for {accepted} of {len(attempts)} device(s)"
        res = await db.incidents.update_one(
            {"id": incident["id"], "status": "CREATED"},
            {"$set": {"status": "ALERTING"}, "$push": {"timeline": {"status": "ALERTING", "at": t, "note": note}}})
        if res.modified_count == 0:
            await db.incidents.update_one({"id": incident["id"]}, {"$push": {"timeline": {
                "status": None, "at": t, "note": f"Search again: {note}"}}})
    else:
        await db.incidents.update_one({"id": incident["id"]}, {"$push": {"timeline": {
            "status": None, "at": t, "note": f"No eligible responder within {SOS_RADIUS_KM:g} km"}}})


async def incident_for(incident_id: str, uid: str) -> dict:
    """The incident if the caller raised it or was selected for it; 404 otherwise."""
    inc = await db.incidents.find_one({"id": incident_id}, {"_id": 0})
    if inc is None:
        raise HTTPException(404, "Incident not found")
    if inc["originator_id"] != uid and not await db.incident_recipients.count_documents(
            {"incident_id": incident_id, "responder_id": uid}):
        raise HTTPException(404, "Incident not found")
    return inc


async def incident_view(incident_id: str, uid: str) -> dict:
    inc = await db.incidents.find_one({"id": incident_id}, {"_id": 0})
    role = "originator" if inc["originator_id"] == uid else "responder"
    recipients = await db.incident_recipients.find({"incident_id": incident_id}, {"_id": 0}).sort(
        "distance_m", ASCENDING).to_list(200)
    attempt_filter = {"incident_id": incident_id} if role == "originator" else {
        "incident_id": incident_id, "responder_id": uid}
    attempts = await db.notification_attempts.find(attempt_filter, {"_id": 0}).sort(
        "attempted_at", ASCENDING).to_list(1000)
    mine = next((r for r in recipients if r["responder_id"] == uid), None)
    if role == "responder":
        inc.pop("originator_id", None)
        recipients = [{k: r[k] for k in ("id", "responder_name", "distance_m", "status", "acknowledged_at")}
                      for r in recipients]
    return {"incident": inc, "role": role, "recipients": recipients, "my_recipient": mine, "attempts": attempts}


async def close_incident(incident_id: str, status: str, note: str) -> None:
    t = now()
    res = await db.incidents.update_one(
        {"id": incident_id, "status": {"$in": ACTIVE}},
        {"$set": {"status": status, "closed_at": t, "updated_at": t},
         "$push": {"timeline": {"status": status, "at": t, "note": note}}})
    if res.modified_count == 0:
        raise HTTPException(409, "This incident is already closed")


# ---------- request models ----------

class LocationIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accuracy: float = Field(ge=0, le=100000, description="Metres, from the device GPS")
    captured_at: datetime = Field(description="When the device captured the fix (ISO 8601)")


class PinIn(BaseModel):
    pin: str = Field(pattern=r"^\d{4}$")
    current_pin: Optional[str] = Field(default=None, pattern=r"^\d{4}$")


class PinBody(BaseModel):
    pin: str = Field(pattern=r"^\d{4}$")


class ResolveBody(BaseModel):
    pin: Optional[str] = Field(default=None, pattern=r"^\d{4}$")


class ResponderIn(BaseModel):
    opted_in: Optional[bool] = None
    available: Optional[bool] = None


class DeviceIn(BaseModel):
    device_id: str = Field(min_length=8, max_length=128, description="Stable install id generated by the client")
    platform: Literal["web", "android"]
    provider: Literal["webpush", "fcm"]
    token: str = Field(min_length=1, max_length=8192,
                       description="webpush: PushSubscription JSON string; fcm: FCM registration token")
    app_version: Optional[str] = Field(default=None, max_length=64)


# ---------- auth / profile ----------

@api_router.get("/me", tags=["auth"], summary="Current user, PIN status, responder profile and readiness")
async def get_me(user: dict = Depends(current_user)):
    return {**public_user(user), "responder": await responder_state(user["user_id"])}


@api_router.post("/me/pin", tags=["auth"], summary="Set (or change with current_pin) the 4-digit cancellation PIN")
async def set_pin(body: PinIn, user: dict = Depends(current_user)):
    if user.get("pin_hash"):
        if not body.current_pin:
            raise HTTPException(400, "Enter your current PIN to change it")
        await check_pin(user, body.current_pin)
    await db.users.update_one({"user_id": user["user_id"]}, {"$set": {
        "pin_hash": hash_pin(body.pin), "pin_set_at": now(), "pin_failed_attempts": 0, "pin_locked_until": None}})
    return {"has_pin": True}


# ---------- responder ----------

@api_router.get("/responder/profile", tags=["responder"], summary="Opt-in, availability, location and readiness")
async def get_responder(user: dict = Depends(current_user)):
    return await responder_state(user["user_id"])


@api_router.put("/responder/profile", tags=["responder"], summary="Opt in/out and switch availability")
async def update_responder(body: ResponderIn, user: dict = Depends(current_user)):
    uid = user["user_id"]
    current = await db.responder_profiles.find_one({"user_id": uid}) or {"opted_in": False, "available": False}
    opted = current["opted_in"] if body.opted_in is None else body.opted_in
    available = (current["available"] if body.available is None else body.available) and opted
    t = now()
    await db.responder_profiles.update_one(
        {"user_id": uid},
        {"$set": {"opted_in": opted, "available": available, "updated_at": t},
         "$setOnInsert": {"user_id": uid, "created_at": t}}, upsert=True)
    if not opted:
        await db.responder_locations.delete_one({"user_id": uid})
    return await responder_state(uid)


@api_router.post("/locations", tags=["location"], summary="Responder shares a foreground GPS fix")
async def update_location(body: LocationIn, user: dict = Depends(current_user)):
    uid = user["user_id"]
    profile = await db.responder_profiles.find_one({"user_id": uid})
    if not profile or not profile.get("opted_in"):
        raise HTTPException(409, "Opt in as a responder before sharing your location")
    await db.responder_locations.update_one({"user_id": uid}, {"$set": {
        "user_id": uid, "lat": body.lat, "lng": body.lng, "accuracy": body.accuracy,
        "captured_at": clamp_ts(body.captured_at), "received_at": now()}}, upsert=True)
    return await responder_state(uid)


@api_router.get("/responders/nearby", tags=["responder"],
                summary="Eligible responders near a point (distances only, no identities)")
async def nearby_responders(lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180),
                            user: dict = Depends(current_user)):
    selected, stats = await find_eligible(lat, lng, [user["user_id"]])
    return {"count": len(selected), "responders": [{"distance_m": round(c["distance_m"])} for c in selected],
            "stats": stats, "radius_km": SOS_RADIUS_KM, "max_responders": MAX_RESPONDERS,
            "freshness_minutes": LOCATION_FRESHNESS.total_seconds() / 60}


# ---------- devices / push ----------

@api_router.get("/push/config", tags=["devices"], summary="Public push config (VAPID public key, provider readiness)")
async def push_config():
    return {"webpush": {"ready": notifications.provider_ready("webpush"),
                        "vapid_public_key": os.environ.get("VAPID_PUBLIC_KEY", "")},
            "fcm": {"ready": notifications.provider_ready("fcm")}}


@api_router.post("/devices", tags=["devices"], summary="Register or refresh a device push token")
async def register_device(body: DeviceIn, user: dict = Depends(current_user)):
    try:
        token = notifications.validate_token(body.platform, body.provider, body.token)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    owned = await db.devices.find_one({"platform": body.platform, "device_id": body.device_id},
                                      {"_id": 0, "user_id": 1, "token": 1})
    if owned and owned["user_id"] != user["user_id"] and owned["token"] != token:
        raise HTTPException(409, "This device id is registered to another account")
    t = now()
    await db.devices.update_many(
        {"token": token, "$or": [{"device_id": {"$ne": body.device_id}}, {"platform": {"$ne": body.platform}}]},
        {"$set": {"active": False, "deactivated_reason": "Token re-registered on another device", "updated_at": t}})
    doc = await db.devices.find_one_and_update(
        {"platform": body.platform, "device_id": body.device_id},
        {"$set": {"user_id": user["user_id"], "provider": body.provider, "token": token, "active": True,
                  "app_version": body.app_version, "deactivated_reason": None, "updated_at": t},
         "$setOnInsert": {"id": new_id(), "created_at": t}},
        upsert=True, projection={"_id": 0}, return_document=ReturnDocument.AFTER)
    return public_device(doc)


@api_router.get("/devices", tags=["devices"], summary="List my registered devices (tokens never returned)")
async def list_devices(user: dict = Depends(current_user)):
    docs = await db.devices.find({"user_id": user["user_id"]}, {"_id": 0}).sort("updated_at", DESCENDING).to_list(50)
    return [public_device(d) for d in docs]


@api_router.delete("/devices/{device_id}", tags=["devices"], summary="Deactivate one of my devices")
async def deactivate_device(device_id: str, user: dict = Depends(current_user)):
    res = await db.devices.update_one({"id": device_id, "user_id": user["user_id"]}, {"$set": {
        "active": False, "deactivated_reason": "Disabled by user", "updated_at": now()}})
    if res.matched_count == 0:
        raise HTTPException(404, "Device not found")
    return {"id": device_id, "active": False}


@api_router.post("/devices/{device_id}/test", tags=["devices"], summary="Send a real test push to one of my devices")
async def test_device(device_id: str, user: dict = Depends(current_user)):
    device = await db.devices.find_one({"id": device_id, "user_id": user["user_id"], "active": True}, {"_id": 0})
    if device is None:
        raise HTTPException(404, "Active device not found")
    result = await notifications.send(device, {"type": "TEST", "title": "DURGA test alert",
                                               "body": "Alerts are working on this device.", "url": "/responder"})
    if result["deactivate"]:
        await db.devices.update_one({"id": device_id}, {"$set": {
            "active": False, "deactivated_reason": "Push provider reports the subscription is gone"}})
    return {k: v for k, v in result.items() if k != "deactivate"}


# ---------- incidents ----------

@api_router.post("/incidents", tags=["incidents"], status_code=201,
                 summary="Raise an SOS: creates the incident, selects nearest eligible responders, sends push")
async def create_incident(body: LocationIn, response: Response, user: dict = Depends(current_user)):
    uid = user["user_id"]
    existing = await db.incidents.find_one({"originator_id": uid, "status": {"$in": ACTIVE}}, {"_id": 0, "id": 1})
    if existing:
        response.status_code = 200
        return {"existing": True, **await incident_view(existing["id"], uid)}
    t = now()
    incident = {
        "id": new_id(), "code": f"DUR-{secrets.token_hex(3).upper()}", "originator_id": uid,
        "originator_name": first_name(user.get("name")), "status": "CREATED",
        "location": {"lat": body.lat, "lng": body.lng, "accuracy": body.accuracy,
                     "captured_at": clamp_ts(body.captured_at)},
        "created_at": t, "updated_at": t, "acknowledged_at": None, "acknowledged_by": None, "closed_at": None,
        "timeline": [{"status": "CREATED", "at": t, "note": "SOS raised"}], "dispatch_rounds": [],
    }
    await db.incidents.insert_one(dict(incident))
    await dispatch(incident)
    return {"existing": False, **await incident_view(incident["id"], uid)}


@api_router.get("/incidents/active", tags=["incidents"], summary="My currently active SOS, if any")
async def my_active_incident(user: dict = Depends(current_user)):
    inc = await db.incidents.find_one({"originator_id": user["user_id"], "status": {"$in": ACTIVE}},
                                      {"_id": 0, "id": 1})
    return {"incident": (await incident_view(inc["id"], user["user_id"])) if inc else None}


@api_router.get("/incidents/assigned", tags=["incidents"], summary="Active incidents I was selected to respond to")
async def assigned_incidents(user: dict = Depends(current_user)):
    recs = {r["incident_id"]: r for r in await db.incident_recipients.find(
        {"responder_id": user["user_id"]}, {"_id": 0}).to_list(500)}
    if not recs:
        return []
    incidents = await db.incidents.find({"id": {"$in": list(recs)}, "status": {"$in": ACTIVE}},
                                        {"_id": 0, "originator_id": 0, "dispatch_rounds": 0}).sort(
        "created_at", DESCENDING).to_list(50)
    return [{"incident": i, "my_recipient": recs[i["id"]]} for i in incidents]


@api_router.get("/incidents/history", tags=["incidents"], summary="Incidents I raised or was selected for")
async def incident_history(user: dict = Depends(current_user)):
    uid = user["user_id"]
    responded = await db.incident_recipients.distinct("incident_id", {"responder_id": uid})
    incidents = await db.incidents.find(
        {"$or": [{"originator_id": uid}, {"id": {"$in": responded}}]},
        {"_id": 0, "timeline": 0, "dispatch_rounds": 0}).sort("created_at", DESCENDING).to_list(50)
    counts = {c["_id"]: c for c in await db.incident_recipients.aggregate([
        {"$match": {"incident_id": {"$in": [i["id"] for i in incidents]}}},
        {"$group": {"_id": "$incident_id", "selected": {"$sum": 1},
                    "acknowledged": {"$sum": {"$cond": [{"$eq": ["$status", "ACKNOWLEDGED"]}, 1, 0]}}}},
    ]).to_list(100)}
    out = []
    for i in incidents:
        role = "originator" if i.pop("originator_id") == uid else "responder"
        c = counts.get(i["id"], {})
        out.append({**i, "role": role, "selected": c.get("selected", 0), "acknowledged": c.get("acknowledged", 0)})
    return out


@api_router.get("/incidents/{incident_id}", tags=["incidents"],
                summary="Incident detail (originator or selected responders only)")
async def get_incident(incident_id: str, user: dict = Depends(current_user)):
    await incident_for(incident_id, user["user_id"])
    return await incident_view(incident_id, user["user_id"])


@api_router.post("/incidents/{incident_id}/acknowledge", tags=["incidents"],
                 summary="Selected responder acknowledges and commits to help")
async def acknowledge_incident(incident_id: str, user: dict = Depends(current_user)):
    uid = user["user_id"]
    inc = await incident_for(incident_id, uid)
    rec = await db.incident_recipients.find_one({"incident_id": incident_id, "responder_id": uid}, {"_id": 0})
    if rec is None:
        raise HTTPException(403, "Only selected responders can acknowledge this incident")
    if inc["status"] not in ("ALERTING", "ACKNOWLEDGED"):
        raise HTTPException(409, f"This incident is {inc['status'].lower()}")
    if rec["status"] != "ACKNOWLEDGED":
        t = now()
        await db.incident_recipients.update_one({"id": rec["id"]}, {"$set": {"status": "ACKNOWLEDGED",
                                                                             "acknowledged_at": t}})
        note = f"{rec['responder_name']} ({fmt_distance(rec['distance_m'])} away) is responding"
        res = await db.incidents.update_one(
            {"id": incident_id, "status": "ALERTING"},
            {"$set": {"status": "ACKNOWLEDGED", "acknowledged_at": t, "updated_at": t,
                      "acknowledged_by": {"responder_name": rec["responder_name"], "distance_m": rec["distance_m"]}},
             "$push": {"timeline": {"status": "ACKNOWLEDGED", "at": t, "note": note}}})
        if res.modified_count == 0:
            await db.incidents.update_one({"id": incident_id}, {"$set": {"updated_at": t},
                                                                "$push": {"timeline": {"status": None, "at": t,
                                                                                       "note": note}}})
    return await incident_view(incident_id, uid)


@api_router.post("/incidents/{incident_id}/cancel", tags=["incidents"],
                 summary="Originator cancels with their 4-digit PIN")
async def cancel_incident(incident_id: str, body: PinBody, user: dict = Depends(current_user)):
    inc = await incident_for(incident_id, user["user_id"])
    if inc["originator_id"] != user["user_id"]:
        raise HTTPException(403, "Only the person who raised this SOS can cancel it")
    if inc["status"] not in ACTIVE:
        raise HTTPException(409, "This incident is already closed")
    await check_pin(user, body.pin)
    await close_incident(incident_id, "CANCELLED", "Cancelled by the person who raised the SOS (PIN verified)")
    return await incident_view(incident_id, user["user_id"])


@api_router.post("/incidents/{incident_id}/resolve", tags=["incidents"],
                 summary="Mark resolved: originator with PIN, or an acknowledging responder")
async def resolve_incident(incident_id: str, body: ResolveBody, user: dict = Depends(current_user)):
    uid = user["user_id"]
    inc = await incident_for(incident_id, uid)
    if inc["status"] not in ACTIVE:
        raise HTTPException(409, "This incident is already closed")
    if inc["originator_id"] == uid:
        if not body.pin:
            raise HTTPException(400, "Enter your PIN to resolve")
        await check_pin(user, body.pin)
        note = "Resolved by the person who raised the SOS (PIN verified)"
    else:
        rec = await db.incident_recipients.find_one({"incident_id": incident_id, "responder_id": uid})
        if rec["status"] != "ACKNOWLEDGED":
            raise HTTPException(403, "Acknowledge the incident before resolving it")
        note = f"Resolved by responder {rec['responder_name']}"
    await close_incident(incident_id, "RESOLVED", note)
    return await incident_view(incident_id, uid)


@api_router.post("/incidents/{incident_id}/realert", tags=["incidents"],
                 summary="Originator searches again for eligible responders not yet alerted")
async def realert_incident(incident_id: str, user: dict = Depends(current_user)):
    inc = await incident_for(incident_id, user["user_id"])
    if inc["originator_id"] != user["user_id"]:
        raise HTTPException(403, "Only the person who raised this SOS can search again")
    if inc["status"] not in ACTIVE:
        raise HTTPException(409, "This incident is already closed")
    await dispatch(inc)
    return await incident_view(incident_id, user["user_id"])


@api_router.get("/", tags=["meta"], include_in_schema=False)
async def root():
    return {"service": "durga-api", "docs": "/api/docs"}


app.include_router(api_router)
app.include_router(clerk_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


@app.on_event("startup")
async def start_index_build():
    app.state.index_task = asyncio.create_task(ensure_indexes())


@app.on_event("shutdown")
async def shutdown_db_client():
    app.state.index_task.cancel()
    with suppress(asyncio.CancelledError):
        await app.state.index_task
    client.close()
