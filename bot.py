import os
import json
import requests
from datetime import datetime
from playwright.sync_api import sync_playwright

# --- الإعدادات: غيّر هذا الاسم لنفس الاسم الذي كتبته في تطبيق ntfy ---
NTFY_TOPIC = "ielts_const_mehdi_2027"

PAGE_URL = "https://ieltsregistration.britishcouncil.org/ors/find-test"
API_URL = "https://ieltsregistration.britishcouncil.org/modernisation/api/districts/exams/PF~IELTS/exam-dates?lang=en-GB"
STATE_FILE = "dates.json"

PAYLOAD = {
    "daysToNearestCdExam": 0,
    "daysToNearestPbExam": 0,
    "ieltsModule": 1,
    "examFormat": 2,
    "districtIds": [12128],  # Constantine
}


def send_notification(title, message):
    requests.post(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=message.encode("utf-8"),
        headers={
            "Title": title,
            "Priority": "high",
            "Click": PAGE_URL,
        },
        timeout=15,
    )


def fetch_dates():
    with sync_playwright() as p:
        # False لتجربته على جهازك، وسنغيّره لاحقاً عند رفعه على GitHub
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = context.new_page()

        print("Opening British Council page...")
        page.goto(PAGE_URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3000)

        result = page.evaluate(
            """async ({url, payload}) => {
                const res = await fetch(url, {
                    method: "POST",
                    headers: {
                        "accept": "application/json, text/plain, */*",
                        "content-type": "application/json",
                        "x-language-code": "en-GB",
                        "x-new-b2c-context": "NewB2C"
                    },
                    body: JSON.stringify(payload)
                });
                return { status: res.status, text: await res.text() };
            }""",
            {"url": API_URL, "payload": PAYLOAD},
        )
        browser.close()

    print(f"Status Code: {result['status']}")
    if result["status"] != 200:
        return None

    data = json.loads(result["text"])
    dates = set()
    for item in data:
        if isinstance(item, str):
            dates.add(item)
        elif isinstance(item, dict):
            val = item.get("date") or item.get("examDate") or item.get("testDate") or str(item)
            dates.add(str(val))
    return sorted(dates)


def load_previous_dates():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def save_dates(dates):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(list(dates), f, ensure_ascii=False, indent=2)


def main():
    current_dates = fetch_dates()
    if current_dates is None:
        return

    current_set = set(current_dates)
    prev_set = load_previous_dates()

    added = sorted(current_set - prev_set)
    for d in added:
        send_notification(
            "IELTS date open!",
            f"Constantine - Academic (Computer): {d}"
        )

    removed = sorted(prev_set - current_set)
    for d in removed:
        send_notification(
            "IELTS date closed",
            f"No longer listed: {d}"
        )

    save_dates(current_set)
    print(f"[{datetime.now()}] Done. Current dates: {current_dates}")


if __name__ == "__main__":
    main()
