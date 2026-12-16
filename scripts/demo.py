import hashlib
import hmac
import json
import os
import uuid
import urllib.request

secret = os.environ["KUBEBEACON_SECRET"].encode()
body = json.dumps({
    "event_id": str(uuid.uuid4()), "cluster": "demo", "namespace": "sandbox",
    "workload": "sample-api", "reason": "CrashLoopBackOff",
}).encode()
signature = hmac.new(secret, body, hashlib.sha256).hexdigest()
request = urllib.request.Request("http://127.0.0.1:8000/events", data=body,
    headers={"Content-Type": "application/json", "X-Signature": signature})
with urllib.request.urlopen(request, timeout=5) as response:
    print(response.read().decode())
