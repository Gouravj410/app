# Helper: print Clerk sign-in tickets for UI tests (asha, ravi, optional new TEST_ user). Usage: python make_tickets.py [new]
import sys
import uuid

import requests

from conftest import CH, CLERK, clerk_create_user, clerk_user_id


def ticket(uid):
    r = requests.post(f"{CLERK}/sign_in_tokens", headers=CH, json={"user_id": uid, "expires_in_seconds": 3600},
                      timeout=15)
    r.raise_for_status()
    return r.json()["token"]


out = {"asha": clerk_user_id("test_victim+clerk_test@example.com"),
       "ravi": clerk_user_id("test_responder+clerk_test@example.com")}
if "new" in sys.argv:
    out["new"] = clerk_create_user(f"test_ui_{uuid.uuid4().hex[:6]}+clerk_test@example.com", "TEST_UiUser")
for k, uid in out.items():
    print(f"{k} {uid} {ticket(uid)}")
