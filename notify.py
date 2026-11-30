import json
import os
import urllib.error
import urllib.request

api_key = os.environ.get("RESEND_API_KEY")
from_email = os.environ.get("RESEND_FROM_EMAIL", "").strip()
recipients = list(dict.fromkeys(
    address.strip()
    for address in (os.environ.get("NOTIFY_EMAIL"), os.environ.get("NOTIFY_EMAIL_2"))
    if address and address.strip()
))
test_mode = os.environ.get("TEST_MODE", "").lower() == "true"

if not api_key:
    raise SystemExit("Missing RESEND_API_KEY repository secret.")
if not from_email:
    raise SystemExit("Missing RESEND_FROM_EMAIL repository secret.")
if not recipients:
    raise SystemExit("Missing NOTIFY_EMAIL.")

page_url = "https://www.evanstonartcenter.org/school/dept/adult-classes-department/ceramics"

if test_mode:
    subject = "Test: your ceramics page-change monitor email is working"
    message = (
        "This is a test notification from your Evanston Art Center ceramics page-change monitor.\\n\\n"
        "If you received this email, the monitor can successfully send messages to the configured recipients."
    )
else:
    subject = "The Evanston Art Center ceramics page has changed"
    message = (
        "The ceramics department page has changed since the previous check.\\n\\n"
        "The monitor compares the page's visible text and links, rather than looking for a particular term or season.\\n\\n"
        f"View the updated page: {page_url}\\n\\n"
        "This alert is sent once per detected page version."
    )

payload = {"from": from_email, "to": recipients, "subject": subject, "text": message}
request = urllib.request.Request(
    "https://api.resend.com/emails",
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "ceramics-page-change-monitor/2.0",
    },
    method="POST",
)
try:
    with urllib.request.urlopen(request, timeout=30) as response:
        print("Email sent. Resend response:", response.read().decode("utf-8", errors="replace"))
except urllib.error.HTTPError as error:
    details = error.read().decode("utf-8", errors="replace")
    raise SystemExit(f"Resend rejected the email (HTTP {error.code}): {details}")
