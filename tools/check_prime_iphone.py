"""Check a uniquely matched, active Prime iPhone subscription."""
import json
import os
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen

def api(path, key, payload=None):
    req = Request("https://api.onesignal.com/" + path,
                  headers={"Authorization": "Key " + key, "Content-Type": "application/json"},
                  data=json.dumps(payload).encode() if payload else None)
    with urlopen(req, timeout=25) as response:
        return json.load(response)

def registered_phone(prefix, app_id, key):
    if len(prefix) < 8 or any(c not in "0123456789abcdef" for c in prefix):
        raise ValueError("Invalid subscription prefix")
    if not key:
        raise RuntimeError("OneSignal REST key unavailable")
    matches = []
    seen = 0
    matched_ids = 0
    offset = 0
    while True:
        page = api("players?" + urlencode({"app_id":app_id,"limit":300,"offset":offset}),key)
        players = page["players"]
        seen += len(players)
        candidates = [p for p in players if p["id"].startswith(prefix) or p["id"].endswith(prefix)]
        matched_ids += len(candidates)
        matches.extend(p["id"] for p in candidates if p.get("device_type") in (7, 17) and "iphone" in str(p.get("device_model","")).lower()
                       and p.get("identifier") and not p.get("invalid_identifier")
                       and p.get("notification_types") in (None, 1))
        if offset >= 30000: raise RuntimeError("Incomplete subscriber inventory")
        offset += len(players)
        if not players or offset >= page["total_count"]:
            break
    if matched_ids != 1 or len(matches) != 1:
        raise RuntimeError(f"Matched {matched_ids} of {seen} subscription IDs, {len(matches)} eligible iPhones")
    return matches[0]

if __name__ == "__main__":
    registered_phone(sys.argv[1],os.environ["ONESIGNAL_APP_ID"],os.getenv("ONESIGNAL_REST_API_KEY"))
    print("Registered target verified. Use the dry-run sender for archived tests.")
