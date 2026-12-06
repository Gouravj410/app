# DURGA E2E helper (iteration 2): API + Mongo steps driven from the Playwright run. Usage: python e2e_helpers.py <cmd> [args]
import json
import math
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from pymongo import MongoClient

from conftest import API, BENV, CH, CLERK, Client, clerk_create_user, clerk_user_id, fake_subscription

STATE = Path("/tmp/durga_e2e_state.json")
db = MongoClient(BENV["MONGO_URL"], tz_aware=True)[BENV["DB_NAME"]]
ORIGIN = (19.07600, 72.87770)
RAVI_PT = (19.07900, 72.88070)
NEAR = (19.07700, 72.87770)
FAR = (19.08700, 72.87770)
ASHA_EMAIL, RAVI_EMAIL = "test_victim+clerk_test@example.com", "test_responder+clerk_test@example.com"


def st():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save(s):
    STATE.write_text(json.dumps(s, indent=1, default=str))


def iso(dt=None):
    return (dt or datetime.now(timezone.utc)).isoformat()


def loc(c, pt, acc=10, captured=None):
    r = c.post("/locations", json={"lat": pt[0], "lng": pt[1], "accuracy": acc, "captured_at": iso(captured)})
    assert r.status_code == 200, r.text
    return r.json()


def device(c, dev_id):
    r = c.post("/devices", json={"device_id": dev_id, "platform": "web", "provider": "webpush",
                                 "token": fake_subscription()})
    assert r.status_code == 200, r.text
    return r.json()


def vincenty(lat1, lon1, lat2, lon2):
    a, f = 6378137.0, 1 / 298.257223563
    b = (1 - f) * a
    L = math.radians(lon2 - lon1)
    U1, U2 = math.atan((1 - f) * math.tan(math.radians(lat1))), math.atan((1 - f) * math.tan(math.radians(lat2)))
    sU1, cU1, sU2, cU2 = math.sin(U1), math.cos(U1), math.sin(U2), math.cos(U2)
    lam = L
    for _ in range(200):
        sl, cl = math.sin(lam), math.cos(lam)
        ss = math.sqrt((cU2 * sl) ** 2 + (cU1 * sU2 - sU1 * cU2 * cl) ** 2)
        cs = sU1 * sU2 + cU1 * cU2 * cl
        sig = math.atan2(ss, cs)
        sa = cU1 * cU2 * sl / ss
        c2a = 1 - sa ** 2
        c2sm = cs - 2 * sU1 * sU2 / c2a
        C = f / 16 * c2a * (4 + f * (4 - 3 * c2a))
        lp, lam = lam, L + (1 - C) * f * sa * (sig + C * ss * (c2sm + C * cs * (-1 + 2 * c2sm ** 2)))
        if abs(lam - lp) < 1e-12:
            break
    u2 = c2a * (a * a - b * b) / (b * b)
    A = 1 + u2 / 16384 * (4096 + u2 * (-768 + u2 * (320 - 175 * u2)))
    B = u2 / 1024 * (256 + u2 * (-128 + u2 * (74 - 47 * u2)))
    ds = B * ss * (c2sm + B / 4 * (cs * (-1 + 2 * c2sm ** 2) - B / 6 * c2sm * (-3 + 4 * ss ** 2) * (-3 + 4 * c2sm ** 2)))
    return b * A * (sig - ds)


def haversine(lat1, lng1, lat2, lng2, r=6371008.8):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def cmd_access():
    s = st()
    s["asha"], s["ravi"] = clerk_user_id(ASHA_EMAIL), clerk_user_id(RAVI_EMAIL)
    save(s)
    print("GET /me no token:", requests.get(f"{API}/me", timeout=15).status_code)
    for k in ("asha", "ravi"):
        me = Client(s[k]).get("/me")
        u = db.users.find_one({"user_id": s[k]})
        print(k, s[k], "GET /me:", me.status_code, me.json().get("name"), "has_pin", me.json().get("has_pin"),
              "| mongo pin_hash prefix:", (u.get("pin_hash") or "None")[:14], "plain '1234' stored:",
              "1234" == u.get("pin_hash") or any(v == "1234" for v in u.values()))


def cmd_ravi_loc():
    s = st()
    d = db.responder_locations.find_one({"user_id": s["ravi"]}, {"_id": 0})
    p = db.responder_profiles.find_one({"user_id": s["ravi"]}, {"_id": 0})
    age = (datetime.now(timezone.utc) - d["captured_at"]).total_seconds() if d else None
    print("ravi profile:", p)
    print("ravi location:", d, "age_s:", age)


def cmd_ravi_device(dev_id):
    s = st()
    d = device(Client(s["ravi"]), dev_id)
    s["ravi_device"] = d["id"]
    save(s)
    print("SIMULATED ravi device registered:", {k: d[k] for k in ("id", "device_id", "provider", "active",
                                                                   "provider_ready", "token_hint")})


def cmd_setup_negatives():
    s = st()
    temps = {}
    for name in ("OptOut", "Unavail", "Stale", "FarAway"):
        email = f"test_{name.lower()}_{uuid.uuid4().hex[:6]}+clerk_test@example.com"
        uid = clerk_create_user(email, f"TEST_{name}")
        temps[name] = uid
        s.setdefault("temps", {})[name] = uid
        save(s)
        c = Client(uid)
        avail = name != "Unavail"
        assert c.put("/responder/profile", json={"opted_in": True, "available": avail}).status_code == 200
        device(c, f"TEST_dev_{name.lower()}_{uuid.uuid4().hex[:6]}")
        if name == "Stale":
            loc(c, NEAR, captured=datetime.now(timezone.utc) - timedelta(minutes=10))
        elif name == "FarAway":
            loc(c, FAR)
        else:
            loc(c, NEAR)
        if name == "OptOut":
            c.put("/responder/profile", json={"opted_in": False})
        prof = c.get("/responder/profile").json()
        print(f"TEST_{name} {uid}: opted_in={prof['opted_in']} available={prof['available']} "
              f"fresh={prof['location_fresh']} loc={'yes' if prof['location'] else 'DELETED/none'} "
              f"devices={prof['alert_devices']} eligible={prof['eligible']} reasons={prof['reasons']}")
    # Asha as fully eligible responder at origin (originator-exclusion setup)
    a = Client(s["asha"])
    a.put("/responder/profile", json={"opted_in": True, "available": True})
    loc(a, ORIGIN, acc=12)
    s["asha_device"] = device(a, f"TEST_dev_asha_{uuid.uuid4().hex[:6]}")["id"]
    save(s)
    me = a.get("/me").json()
    print("Asha /me responder.eligible:", me["responder"]["eligible"], me["responder"]["reasons"])
    rv = Client(s["ravi"]).get("/me").json()["responder"]
    print("Ravi eligible:", rv["eligible"], rv["reasons"], "fresh", rv["location_fresh"])
    r = a.get("/responders/nearby", params={"lat": ORIGIN[0], "lng": ORIGIN[1]}).json()
    print("NEARBY as Asha:", json.dumps(r))


def cmd_verify_incident():
    s = st()
    incs = list(db.incidents.find({"originator_id": s["asha"]}, {"_id": 0}))
    print("incident count for Asha:", len(incs))
    inc = incs[-1]
    s["incident"] = inc["id"]
    save(s)
    L = inc["location"]
    print("incident", inc["id"], inc["code"], "status", inc["status"], "location", L,
          "captured_age_s", (datetime.now(timezone.utc) - L["captured_at"]).total_seconds())
    print("dispatch_rounds[0]:", inc["dispatch_rounds"][0])
    recs = list(db.incident_recipients.find({"incident_id": inc["id"]}, {"_id": 0}))
    names = {v: k for k, v in s["temps"].items()}
    names[s["asha"]], names[s["ravi"]] = "Asha", "Ravi"
    print("recipients:", len(recs), [(names.get(r["responder_id"]), r["responder_id"], r["distance_m"], r["status"])
                                     for r in recs])
    rl = db.responder_locations.find_one({"user_id": s["ravi"]})
    h = haversine(L["lat"], L["lng"], rl["lat"], rl["lng"])
    v = vincenty(L["lat"], L["lng"], rl["lat"], rl["lng"])
    print(f"independent distance: haversine={h:.2f} m vincenty_wgs84={v:.2f} m; backend={recs[0]['distance_m'] if recs else None}"
          f" diff_vs_vincenty={(abs(recs[0]['distance_m'] - v) / v * 100) if recs else 'n/a'}%")
    for k, uid in s["temps"].items():
        print(f"  TEST_{k} recipient docs:", db.incident_recipients.count_documents({"incident_id": inc["id"],
                                                                                    "responder_id": uid}))
    print("  Asha recipient docs:", db.incident_recipients.count_documents({"incident_id": inc["id"],
                                                                         "responder_id": s["asha"]}))
    for a in db.notification_attempts.find({"incident_id": inc["id"]}, {"_id": 0}):
        print("attempt:", {k: a[k] for k in ("responder_id", "device_id", "provider", "status", "http_status", "error")})
    # duplicate SOS
    r = Client(s["asha"]).post("/incidents", json={"lat": ORIGIN[0], "lng": ORIGIN[1], "accuracy": 12,
                                                    "captured_at": iso()})
    print("duplicate POST /incidents:", r.status_code, "existing", r.json().get("existing"),
          "same id", r.json()["incident"]["id"] == inc["id"], "| mongo count now",
          db.incidents.count_documents({"originator_id": s["asha"]}))


def cmd_visibility():
    s = st()
    iid = s["incident"]
    rv = Client(s["ravi"])
    asg = rv.get("/incidents/assigned").json()
    print("Ravi /incidents/assigned contains:", any(x["incident"]["id"] == iid for x in asg),
          "originator_id leaked:", any("originator_id" in x["incident"] for x in asg))
    g = rv.get(f"/incidents/{iid}")
    print("Ravi GET incident:", g.status_code, "role", g.json().get("role"), "originator_id in body:",
          "originator_id" in g.json().get("incident", {}))
    for k, uid in s["temps"].items():
        c = Client(uid)
        print(f"TEST_{k}: GET incident {c.get(f'/incidents/{iid}').status_code}, assigned {c.get('/incidents/assigned').json()}")


def cmd_verify_ack():
    s = st()
    inc = db.incidents.find_one({"id": s["incident"]}, {"_id": 0})
    print("incident status:", inc["status"], "acknowledged_at:", inc["acknowledged_at"], "by:", inc["acknowledged_by"])
    print("timeline:", [(t["status"], t["note"]) for t in inc["timeline"]])
    r = db.incident_recipients.find_one({"incident_id": s["incident"], "responder_id": s["ravi"]}, {"_id": 0})
    print("recipient:", r["status"], r["acknowledged_at"])


def cmd_final():
    s = st()
    inc = db.incidents.find_one({"id": s["incident"]}, {"_id": 0})
    print("final incident status:", inc["status"], "closed_at", inc["closed_at"], "timeline last:", inc["timeline"][-1])
    print("Ravi view:", Client(s["ravi"]).get(f"/incidents/{s['incident']}").json()["incident"]["status"],
          "assigned now:", Client(s["ravi"]).get("/incidents/assigned").json())


def cmd_cleanup():
    s = st()
    a = Client(s["asha"])
    print("Asha opt-out:", a.put("/responder/profile", json={"opted_in": False}).json()["opted_in"])
    if s.get("asha_device"):
        print("Asha device deactivate:", a.delete(f"/devices/{s['asha_device']}").status_code)
    for k, uid in s.get("temps", {}).items():
        r = requests.delete(f"{CLERK}/users/{uid}", headers=CH, timeout=15)
        n = sum(db[c].delete_many({"user_id": uid}).deleted_count
                for c in ("users", "responder_profiles", "responder_locations", "devices"))
        print(f"deleted TEST_{k} clerk {r.status_code}, mongo docs {n}")
    print("Asha /me responder:", {k: a.get("/me").json()["responder"][k] for k in ("opted_in", "eligible")})


if __name__ == "__main__":
    globals()[f"cmd_{sys.argv[1]}"](*sys.argv[2:])
