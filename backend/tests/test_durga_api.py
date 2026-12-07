# DURGA backend regression: auth, PIN, responder profile, location, devices, eligibility, incidents, access control.
from datetime import datetime, timedelta, timezone

import pytest
import requests

from conftest import API, fake_subscription

FCM_LIKE = "f" * 20 + ":APA91b" + "x" * 140


def iso(dt=None):
    return (dt or datetime.now(timezone.utc)).isoformat()


def loc(lat, lng, acc=10, at=None):
    return {"lat": lat, "lng": lng, "accuracy": acc, "captured_at": iso(at)}


def make_ready(client, tracker, lat, lng, device_id=None):
    """Opt in, set available, share fresh location and register a web push device."""
    assert client.put("/responder/profile", json={"opted_in": True, "available": True}).status_code == 200
    assert client.post("/locations", json=loc(lat, lng)).status_code == 200
    r = client.post("/devices", json={"device_id": device_id or f"TEST_dev_{client.user_id[-8:]}",
                                      "platform": "web", "provider": "webpush", "token": fake_subscription()})
    assert r.status_code == 200, r.text
    tracker["devices"].append(r.json()["id"])
    return r.json()


def sos(client, tracker, lat, lng):
    r = client.post("/incidents", json=loc(lat, lng))
    assert r.status_code in (200, 201), r.text
    tracker["incidents"].append(r.json()["incident"]["id"])
    return r


# ---------- auth / me ----------
class TestAuth:
    def test_me_requires_token(self):
        assert requests.get(f"{API}/me", timeout=15).status_code == 401
        assert requests.get(f"{API}/me", headers={"Authorization": "Bearer garbage"}, timeout=15).status_code == 401

    def test_me_ok(self, asha):
        r = asha.get("/me")
        assert r.status_code == 200
        d = r.json()
        assert d["name"] == "Asha" and d["has_pin"] is True and "pin_hash" not in d
        assert d["responder"]["config"]["radius_km"] == 1.0

    def test_first_call_creates_user(self, third, mdb):
        d = third.get("/me").json()
        assert d["name"] == "TEST_Third" and d["has_pin"] is False
        assert mdb.users.find_one({"user_id": third.user_id})["name"] == "TEST_Third"


# ---------- PIN ----------
class TestPin:
    @pytest.mark.parametrize("bad", ["12a4", "123", "12345", ""])
    def test_invalid_pin_422(self, third, bad):
        assert third.post("/me/pin", json={"pin": bad}).status_code == 422

    def test_set_and_change_pin(self, third, mdb):
        assert third.post("/me/pin", json={"pin": "4321"}).json() == {"has_pin": True}
        u = mdb.users.find_one({"user_id": third.user_id})
        assert u["pin_hash"].startswith("pbkdf2_sha256$") and "4321" not in u["pin_hash"]
        assert third.post("/me/pin", json={"pin": "1111"}).status_code == 400
        r = third.post("/me/pin", json={"pin": "1111", "current_pin": "0000"})
        assert r.status_code == 403 and "attempt" in r.json()["detail"]
        assert third.post("/me/pin", json={"pin": "1111", "current_pin": "4321"}).status_code == 200
        assert mdb.users.find_one({"user_id": third.user_id})["pin_failed_attempts"] == 0


# ---------- responder profile / location ----------
class TestResponder:
    def test_availability_requires_optin(self, third):
        d = third.put("/responder/profile", json={"available": True}).json()
        assert d["opted_in"] is False and d["available"] is False
        assert any("opted in" in x for x in d["reasons"])
        assert third.post("/locations", json=loc(1, 1)).status_code == 409

    def test_reasons_and_future_clamp(self, third, base_point):
        d = third.put("/responder/profile", json={"opted_in": True, "available": True}).json()
        assert d["available"] is True
        assert any("location" in x for x in d["reasons"]) and any("device" in x for x in d["reasons"])
        fut = datetime.now(timezone.utc) + timedelta(hours=2)
        d = third.post("/locations", json=loc(base_point[0], base_point[1], 15, fut)).json()
        cap = datetime.fromisoformat(d["location"]["captured_at"].replace("Z", "+00:00"))
        if cap.tzinfo is None:
            cap = cap.replace(tzinfo=timezone.utc)
        assert cap <= datetime.now(timezone.utc) + timedelta(seconds=5)
        assert d["location"]["accuracy"] == 15 and d["location_fresh"] is True
        d = third.put("/responder/profile", json={"available": False}).json()
        assert any("availability" in x for x in d["reasons"])
        # opting out deletes location
        d = third.put("/responder/profile", json={"opted_in": False}).json()
        assert d["location"] is None and d["available"] is False


# ---------- devices ----------
class TestDevices:
    @pytest.mark.parametrize("platform,provider,token", [
        ("web", "fcm", FCM_LIKE),
        ("android", "webpush", "SUB"),
        ("web", "webpush", "not json"),
        ("web", "webpush", '{"endpoint":"http://x.com/a","keys":{"p256dh":"a","auth":"b"}}'),
        ("web", "webpush", '{"endpoint":"https://x.com/a","keys":{"p256dh":"a"}}'),
        ("android", "fcm", "short"),
        ("ios", "webpush", "x"),
    ])
    def test_invalid_pairs_422(self, third, platform, provider, token):
        if token == "SUB":
            token = fake_subscription()
        r = third.post("/devices", json={"device_id": "TEST_dev_invalid1", "platform": platform,
                                         "provider": provider, "token": token})
        assert r.status_code == 422, r.text

    def test_register_list_delete(self, third, tracker):
        r = third.post("/devices", json={"device_id": "TEST_android_1", "platform": "android",
                                         "provider": "fcm", "token": FCM_LIKE})
        assert r.status_code == 200, r.text
        a = r.json(); tracker["devices"].append(a["id"])
        assert a["provider_ready"] is False and "token" not in a
        r = third.post("/devices", json={"device_id": "TEST_web_1", "platform": "web",
                                         "provider": "webpush", "token": fake_subscription()})
        w = r.json(); tracker["devices"].append(w["id"])
        assert w["provider_ready"] is True and w["token_hint"] == "example.com"
        lst = third.get("/devices").json()
        assert len(lst) >= 2 and all("token" not in d for d in lst)
        d = third.get("/me").json()["responder"]
        assert d["alert_devices"] == 1  # android/fcm does not count (FCM not configured)
        assert third.delete(f"/devices/{w['id']}").json()["active"] is False
        assert third.get("/me").json()["responder"]["alert_devices"] == 0
        assert third.delete("/devices/nonexistent").status_code == 404


# ---------- eligibility + incident lifecycle (sequential, shared state) ----------
class TestIncidents:
    def test_01_eligibility_positive(self, asha, ravi, tracker, base_point):
        lat, lng = base_point
        make_ready(ravi, tracker, lat + 0.0034, lng)
        assert ravi.get("/me").json()["responder"]["eligible"] is True
        d = asha.get("/responders/nearby", params={"lat": lat, "lng": lng}).json()
        assert d["count"] == 1 and 350 < d["responders"][0]["distance_m"] < 400
        # originator excluded
        assert ravi.get("/responders/nearby", params={"lat": lat + 0.0034, "lng": lng}).json()["count"] == 0

    def test_02_eligibility_negatives(self, asha, ravi, third, tracker, mdb, base_point):
        lat, lng = base_point
        # third: 2 km away -> excluded; nearest-first ordering with ravi
        make_ready(third, tracker, lat + 0.018, lng)
        d = asha.get("/responders/nearby", params={"lat": lat, "lng": lng}).json()
        assert d["count"] == 1 and d["stats"]["within_radius"] == 1
        # move third to 100 m -> nearest first
        third.post("/locations", json=loc(lat + 0.0009, lng))
        d = asha.get("/responders/nearby", params={"lat": lat, "lng": lng}).json()
        assert d["count"] == 2 and d["responders"][0]["distance_m"] < d["responders"][1]["distance_m"]
        # stale location
        mdb.responder_locations.update_one({"user_id": third.user_id},
                                           {"$set": {"captured_at": datetime.now(timezone.utc) - timedelta(minutes=6)}})
        assert asha.get("/responders/nearby", params={"lat": lat, "lng": lng}).json()["count"] == 1
        assert any("older" in x for x in third.get("/me").json()["responder"]["reasons"])
        third.post("/locations", json=loc(lat + 0.0009, lng))
        # availability off
        third.put("/responder/profile", json={"available": False})
        assert asha.get("/responders/nearby", params={"lat": lat, "lng": lng}).json()["count"] == 1
        third.put("/responder/profile", json={"available": True})
        # no active webpush device (only android fcm left)
        for dv in third.get("/devices").json():
            if dv["provider"] == "webpush" and dv["active"]:
                third.delete(f"/devices/{dv['id']}")
        assert asha.get("/responders/nearby", params={"lat": lat, "lng": lng}).json()["count"] == 1
        # finally: third opted out for the incident tests
        third.put("/responder/profile", json={"opted_in": False})

    def test_03_create_incident_alerting(self, asha, ravi, tracker, mdb, base_point):
        lat, lng = base_point
        r = sos(asha, tracker, lat, lng)
        assert r.status_code == 201
        v = r.json()
        assert v["existing"] is False and v["role"] == "originator"
        inc = v["incident"]
        assert inc["status"] == "ALERTING" and inc["code"].startswith("DUR-")
        assert [x["responder_name"] for x in v["recipients"]] == ["Ravi"]
        assert len(v["attempts"]) >= 1
        a = v["attempts"][0]
        assert a["status"] == "FAILED" and a["provider"] == "webpush"
        print("attempt:", a["http_status"], a["error"][:120] if a["error"] else None)
        assert mdb.incident_recipients.count_documents({"incident_id": inc["id"]}) == 1
        assert mdb.notification_attempts.count_documents({"incident_id": inc["id"]}) >= 1
        r2 = asha.post("/incidents", json=loc(lat, lng))
        assert r2.status_code == 200 and r2.json()["existing"] is True and r2.json()["incident"]["id"] == inc["id"]
        TestIncidents.iid = inc["id"]

    def test_04_access_control(self, asha, ravi, third):
        iid = TestIncidents.iid
        assert third.get(f"/incidents/{iid}").status_code == 404
        assert third.post(f"/incidents/{iid}/acknowledge").status_code == 404
        assert third.post(f"/incidents/{iid}/cancel", json={"pin": "1111"}).status_code == 404
        v = ravi.get(f"/incidents/{iid}").json()
        assert v["role"] == "responder" and "originator_id" not in v["incident"]
        assert all("responder_id" not in r for r in v["recipients"])
        assert all(a["responder_id"] == ravi.user_id for a in v["attempts"])
        assert asha.get(f"/incidents/{iid}").json()["role"] == "originator"

    def test_05_assigned_and_ack(self, asha, ravi):
        iid = TestIncidents.iid
        assigned = ravi.get("/incidents/assigned").json()
        mine = [x for x in assigned if x["incident"]["id"] == iid]
        assert mine and "originator_id" not in mine[0]["incident"]
        assert asha.post(f"/incidents/{iid}/acknowledge").status_code == 403
        assert ravi.post(f"/incidents/{iid}/resolve", json={}).status_code == 403
        assert ravi.post(f"/incidents/{iid}/realert").status_code == 403
        assert ravi.post(f"/incidents/{iid}/cancel", json={"pin": "1234"}).status_code == 403
        v = ravi.post(f"/incidents/{iid}/acknowledge").json()
        assert v["incident"]["status"] == "ACKNOWLEDGED" and v["my_recipient"]["status"] == "ACKNOWLEDGED"
        assert asha.get(f"/incidents/{iid}").json()["incident"]["acknowledged_by"]["responder_name"] == "Ravi"
        assert asha.post(f"/incidents/{iid}/realert").status_code == 200

    def test_06_cancel_with_pin(self, asha, ravi):
        iid = TestIncidents.iid
        r = asha.post(f"/incidents/{iid}/cancel", json={"pin": "9999"})
        assert r.status_code == 403 and "attempt(s) left" in r.json()["detail"]
        assert asha.post(f"/incidents/{iid}/cancel", json={"pin": "12"}).status_code == 422
        v = asha.post(f"/incidents/{iid}/cancel", json={"pin": "1234"}).json()
        assert v["incident"]["status"] == "CANCELLED"
        assert ravi.post(f"/incidents/{iid}/acknowledge").status_code == 409
        assert asha.post(f"/incidents/{iid}/cancel", json={"pin": "1234"}).status_code == 409
        assert all(x["incident"]["id"] != iid for x in ravi.get("/incidents/assigned").json())

    def test_07_responder_cannot_resolve(self, asha, ravi, tracker, base_point):
        lat, lng = base_point
        make_ready(ravi, tracker, lat + 0.0034, lng)
        v = sos(asha, tracker, lat, lng).json()
        iid = v["incident"]["id"]
        assert v["incident"]["status"] == "ALERTING"
        ravi.post(f"/incidents/{iid}/acknowledge")
        for body in ({}, {"pin": "1234"}):
            r = ravi.post(f"/incidents/{iid}/resolve", json=body)
            assert r.status_code == 403 and "Only the person who raised" in r.json()["detail"]
        assert asha.get(f"/incidents/{iid}").json()["incident"]["status"] == "ACKNOWLEDGED"
        assert asha.post(f"/incidents/{iid}/resolve", json={"pin": "1234"}).json()["incident"]["status"] == "RESOLVED"

    def test_08_originator_resolve_needs_pin(self, asha, tracker, base_point):
        lat, lng = base_point
        iid = sos(asha, tracker, lat, lng).json()["incident"]["id"]
        assert asha.post(f"/incidents/{iid}/resolve", json={}).status_code == 400
        assert asha.post(f"/incidents/{iid}/resolve", json={"pin": "0000"}).status_code == 403
        assert asha.post(f"/incidents/{iid}/resolve", json={"pin": "1234"}).json()["incident"]["status"] == "RESOLVED"

    def test_09_no_responders(self, asha, tracker, base_point):
        lat, lng = base_point
        v = sos(asha, tracker, lat + 0.5, lng).json()
        inc = asha.get(f"/incidents/{v['incident']['id']}").json()["incident"]
        assert inc["status"] == "CREATED" and v["recipients"] == []
        assert inc["dispatch_rounds"] and inc["dispatch_rounds"][0]["selected"] == 0
        assert "stats" in inc["dispatch_rounds"][0]
        r = asha.post(f"/incidents/{inc['id']}/realert").json()
        assert r["incident"]["status"] == "CREATED" and len(r["incident"]["dispatch_rounds"]) == 2
        assert ravi_ack_409(asha, inc["id"])
        asha.post(f"/incidents/{inc['id']}/cancel", json={"pin": "1234"})

    def test_10_history(self, asha, ravi):
        h = asha.get("/incidents/history").json()
        mine = {x["id"]: x for x in h}
        iid = TestIncidents.iid
        assert iid in mine and mine[iid]["role"] == "originator" and mine[iid]["selected"] == 1
        assert mine[iid]["acknowledged"] == 1 and mine[iid]["status"] == "CANCELLED"
        assert "originator_id" not in mine[iid]
        rh = {x["id"]: x for x in ravi.get("/incidents/history").json()}
        assert rh[iid]["role"] == "responder"


    def test_11_gone_subscription_deactivated(self, asha, ravi, tracker, base_point):
        lat, lng = base_point
        ravi.post("/locations", json=loc(lat + 0.0034, lng))
        for dv in ravi.get("/devices").json():
            if dv["active"]:
                ravi.delete(f"/devices/{dv['id']}")
        r = ravi.post("/devices", json={"device_id": "TEST_dev_fcmgone", "platform": "web", "provider": "webpush",
                                        "token": fake_subscription("fcm.googleapis.com/fcm/send")})
        did = r.json()["id"]; tracker["devices"].append(did)
        v = sos(asha, tracker, lat, lng).json()
        a = [x for x in v["attempts"] if x["device_id"] == did][0]
        print("gone attempt:", a["status"], a["http_status"])
        assert a["status"] == "FAILED" and a["http_status"] in (400, 403, 404, 410)
        dev = [d for d in ravi.get("/devices").json() if d["id"] == did][0]
        assert dev["active"] is (a["http_status"] not in (404, 410))
        asha.post(f"/incidents/{v['incident']['id']}/cancel", json={"pin": "1234"})


def ravi_ack_409(asha, iid):
    # originator acknowledging their own CREATED incident -> 403 (not a recipient)
    return asha.post(f"/incidents/{iid}/acknowledge").status_code == 403


# ---------- PIN lock ----------
class TestPinLock:
    def test_lock_after_5_wrong(self, locker, tracker, mdb):
        assert locker.post("/me/pin", json={"pin": "2468"}).status_code == 200
        v = sos(locker, tracker, -10.5, 10.5).json()
        iid = v["incident"]["id"]
        for i in range(4):
            r = locker.post(f"/incidents/{iid}/cancel", json={"pin": "0000"})
            assert r.status_code == 403, r.text
            assert f"{4 - i} attempt(s) left" in r.json()["detail"]
        r = locker.post(f"/incidents/{iid}/cancel", json={"pin": "0000"})
        assert r.status_code == 423
        assert locker.post(f"/incidents/{iid}/cancel", json={"pin": "2468"}).status_code == 423
        mdb.users.update_one({"user_id": locker.user_id}, {"$set": {"pin_locked_until": None, "pin_failed_attempts": 0}})
        assert locker.post(f"/incidents/{iid}/cancel", json={"pin": "2468"}).json()["incident"]["status"] == "CANCELLED"
