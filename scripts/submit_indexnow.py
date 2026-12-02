"""Submit explicit, changed JayTreeBooks URLs to the free IndexNow service.
Dry run by default; no schedule or retry loop. The verification token is public.
"""
import argparse
import datetime
import json
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://jaytreebooks.com/"
KEY_URL = ORIGIN + "indexnow-key.txt"
ENDPOINT = "https://api.indexnow.org/indexnow"

def prepare(root, paths):
    key = (root / "indexnow-key.txt").read_text(encoding="utf-8")
    if not re.fullmatch(r"[a-f0-9]{32}", key):
        raise ValueError("Invalid public IndexNow verification file")
    allowed = {n.text for n in ET.parse(root / "sitemap.xml").getroot().findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
    urls = list(dict.fromkeys(paths))
    if not urls or len(urls) > 100:
        raise ValueError("Supply 1 to 100 explicitly changed sitemap URLs")
    for url in urls:
        p = urlsplit(url)
        if p.scheme != "https" or p.netloc != "jaytreebooks.com" or p.query or p.fragment or url not in allowed:
            raise ValueError("Only canonical, same-host sitemap URLs are permitted")
    return {"host": "jaytreebooks.com", "key": key, "keyLocation": KEY_URL, "urlList": urls}

def submit(payload, opener=urllib.request.urlopen):
    with opener(KEY_URL, timeout=15) as response:
        if response.geturl() != KEY_URL or response.status != 200 or response.read().decode("utf-8") != payload["key"]:
            raise ValueError("Live public key file does not match; do not submit")
    for url in payload["urlList"]:
        with opener(urllib.request.Request(url, method="HEAD"), timeout=15) as response:
            if response.status != 200 or response.geturl() != url:
                raise ValueError("Live URL not available as canonical 200")
    req = urllib.request.Request(ENDPOINT, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type":"application/json; charset=utf-8"}, method="POST")
    try:
        with opener(req, timeout=20) as response:
            status = response.status
    except urllib.error.HTTPError as exc:
        status = exc.code
    return {"http_status": status, "status": "accepted" if status == 200 else "pending_key_validation" if status == 202 else "rejected",
            "submitted_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "urls": payload["urlList"]}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("urls", nargs="+")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    try:
        payload = prepare(ROOT, args.urls)
        if not args.apply:
            print(json.dumps({"status":"dry_run", "urls":payload["urlList"], "requests_sent":0}))
            return 0
        if not args.receipt or args.receipt.exists() or not args.receipt.parent.is_dir():
            raise ValueError("A new receipt path in an existing private directory is required")
        result = submit(payload)
        with args.receipt.open("x",encoding="utf-8") as f:
            json.dump(result,f,indent=2)
        print(json.dumps(result))
        return 0 if result["http_status"] in (200,202) else 1
    except (ValueError, OSError, ET.ParseError) as exc:
        print("BLOCKED:", str(exc), file=sys.stderr)
        return 2

if __name__ == "__main__":
    sys.exit(main())
