# Shared fixtures for DURGA API tests: Clerk session tokens, Mongo access, test users and cleanup.
import base64
import json
import os
import random
import time
import uuid
from pathlib import Path

import pytest
import requests
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
from dotenv import dotenv_values
from pymongo import MongoClient

BENV = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
FENV = dotenv_values(Path(__file__).resolve().parents[2] / "frontend" / ".env")
BASE_URL = (os.environ.get("REACT_APP_BACKEND_URL") or FENV["REACT_APP_BACKEND_URL"]).rstrip("/")
API = f"{BASE_URL}/api"
CLERK = "https://api.clerk.com/v1"
CH = {"Authorization": f"Bearer {BENV['CLERK_SECRET_KEY']}", "User-Agent": "durga-tests",
      "Content-Type": "application/json"}


def clerk_user_id(email):
    r = requests.get(f"{CLERK}/users", params={"email_address": email}, headers=CH, timeout=15)
    r.raise_for_status()
    return r.json()[0]["id"] if r.json() else None


def clerk_create_user(email, first):
    r = requests.post(f"{CLERK}/users", headers=CH, timeout=15, json={
        "email_address": [email], "first_name": first, "skip_password_requirement": True})
    r.raise_for_status()
    return r.json()["id"]


class Client:
    """Requests wrapper that mints a fresh Clerk session token (60 s TTL) when needed."""

    def __init__(self, user_id):
        self.user_id = user_id
        r = requests.post(f"{CLERK}/sessions", headers=CH, json={"user_id": user_id}, timeout=15)
        r.raise_for_status()
        self.session_id = r.json()["id"]
        self._tok, self._at = None, 0

    def token(self):
        if not self._tok or time.time() - self._at > 40:
            r = requests.post(f"{CLERK}/sessions/{self.session_id}/tokens", headers=CH, timeout=15)
            r.raise_for_status()
            self._tok, self._at = r.json()["jwt"], time.time()
        return self._tok

    def req(self, method, path, **kw):
        return requests.request(method, f"{API}{path}", headers={"Authorization": f"Bearer {self.token()}"},
                                timeout=30, **kw)

    def get(self, p, **kw): return self.req("GET", p, **kw)
    def post(self, p, **kw): return self.req("POST", p, **kw)
    def put(self, p, **kw): return self.req("PUT", p, **kw)
    def delete(self, p, **kw): return self.req("DELETE", p, **kw)


def fake_subscription(host="example.com"):
    """A well-formed PushSubscription with a real P-256 key but an endpoint that is not a push service."""
    key = ec.generate_private_key(ec.SECP256R1())
    pub = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    b64 = lambda b: base64.urlsafe_b64encode(b).decode().rstrip("=")
    return json.dumps({"endpoint": f"https://{host}/push/TEST_{uuid.uuid4().hex}",
                       "keys": {"p256dh": b64(pub), "auth": b64(os.urandom(16))}})


@pytest.fixture(scope="session")
def mdb():
    c = MongoClient(BENV["MONGO_URL"], tz_aware=True)
    yield c[BENV["DB_NAME"]]
    c.close()


@pytest.fixture(scope="session")
def tracker():
    return {"incidents": [], "devices": [], "clerk_users": [], "mongo_users": []}


@pytest.fixture(scope="session")
def base_point():
    # random isolated area so other data in the DB never interferes
    return round(random.uniform(-40, -30), 5), round(random.uniform(140, 150), 5)


@pytest.fixture(scope="session")
def asha():
    return Client(clerk_user_id("test_victim+clerk_test@example.com"))


@pytest.fixture(scope="session")
def ravi():
    return Client(clerk_user_id("test_responder+clerk_test@example.com"))


def _new_user(tracker, first):
    email = f"test_{first.lower()}_{uuid.uuid4().hex[:6]}+clerk_test@example.com"
    uid = clerk_create_user(email, f"TEST_{first}")
    tracker["clerk_users"].append(uid)
    tracker["mongo_users"].append(uid)
    return Client(uid)


@pytest.fixture(scope="session")
def third(tracker):
    return _new_user(tracker, "Third")


@pytest.fixture(scope="session")
def locker(tracker):
    return _new_user(tracker, "Locker")


@pytest.fixture(scope="session", autouse=True)
def cleanup(mdb, tracker):
    ravi_id = clerk_user_id("test_responder+clerk_test@example.com")
    snap = {c: mdb[c].find_one({"user_id": ravi_id}) for c in ("responder_profiles", "responder_locations")}
    yield
    ids = tracker["incidents"]
    mdb.incidents.delete_many({"id": {"$in": ids}})
    mdb.incident_recipients.delete_many({"incident_id": {"$in": ids}})
    mdb.notification_attempts.delete_many({"incident_id": {"$in": ids}})
    mdb.devices.delete_many({"id": {"$in": tracker["devices"]}})
    for uid in tracker["mongo_users"]:
        for c in ("users", "responder_profiles", "responder_locations", "devices"):
            mdb[c].delete_many({"user_id": uid})
    for c, doc in snap.items():  # restore Ravi's original responder state
        if doc:
            mdb[c].replace_one({"user_id": ravi_id}, doc, upsert=True)
    for uid in tracker["clerk_users"]:
        requests.delete(f"{CLERK}/users/{uid}", headers=CH, timeout=15)
