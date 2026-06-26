#!/usr/bin/env python3
"""Extract contact details (emails and phone numbers) from a list of websites.

Reads URLs from positional arguments or a file, fetches each page concurrently,
pulls out emails and phone numbers, de-duplicates and filters junk, and writes a
CSV. Standard library only.

Usage:
    python3 extract_contacts.py --urls sites.txt --out contacts.csv
    python3 extract_contacts.py https://example.com https://another.com
"""
import argparse
import csv
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Loose international/Hungarian phone shapes: +36 1 234 5678, 06 30 123 4567, etc.
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s./-]?)?(?:\(?\d{1,4}\)?[\s./-]?){2,4}\d{2,4}")
USER_AGENT = "contact-extractor/1.0"
# Strings that show up inside the email regex but are not real addresses.
EMAIL_JUNK = ("example.com", "sentry.io", "@2x", ".png", ".jpg", ".gif", ".svg", ".webp")


def fetch(url, timeout=15):
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        charset = resp.headers.get_content_charset() or "utf-8"
        return resp.read().decode(charset, "ignore")


def clean_emails(found):
    out = []
    for email in found:
        lower = email.lower()
        if any(junk in lower for junk in EMAIL_JUNK):
            continue
        if lower not in out:
            out.append(lower)
    return out


def clean_phones(found):
    out = []
    for match in found:
        digits = re.sub(r"\D", "", match)
        text = match.strip()
        if 7 <= len(digits) <= 13 and text not in out:
            out.append(text)
    return out[:3]


def extract(url):
    """Return (url, emails, phones, error) for a single site."""
    try:
        html = fetch(url)
    except Exception as exc:  # one bad URL must not kill the batch
        return url, [], [], str(exc)
    return url, clean_emails(EMAIL_RE.findall(html)), clean_phones(PHONE_RE.findall(html)), None


def load_urls(positional, path):
    urls = list(positional)
    if path:
        with open(path, encoding="utf-8") as handle:
            urls += [line.strip() for line in handle if line.strip()]
    seen, ordered = set(), []
    for url in urls:
        if url not in seen:
            seen.add(url)
            ordered.append(url)
    return ordered


def main():
    parser = argparse.ArgumentParser(description="Extract emails and phone numbers from websites.")
    parser.add_argument("urls", nargs="*", metavar="URL", help="one or more URLs")
    parser.add_argument("--urls", dest="url_file", help="path to a file with one URL per line")
    parser.add_argument("--out", help="write CSV here (default: stdout)")
    parser.add_argument("--workers", type=int, default=8, help="concurrent fetches (default 8)")
    args = parser.parse_args()

    urls = load_urls(args.urls, args.url_file)
    if not urls:
        parser.error("provide URLs as arguments or via --urls FILE")

    rows = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(extract, url): url for url in urls}
        for future in as_completed(futures):
            url, emails, phones, error = future.result()
            rows.append((url, "; ".join(emails), "; ".join(phones), error or ""))
            summary = error if error else f"{len(emails)} email(s), {len(phones)} phone(s)"
            print(f"[{'fail' if error else 'ok'}] {url} -> {summary}", file=sys.stderr)

    rows.sort(key=lambda row: row[0])
    out = open(args.out, "w", newline="", encoding="utf-8") if args.out else sys.stdout
    try:
        writer = csv.writer(out)
        writer.writerow(["url", "emails", "phones", "error"])
        writer.writerows(rows)
    finally:
        if args.out:
            out.close()


if __name__ == "__main__":
    main()
