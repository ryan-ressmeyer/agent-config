"""Shared helpers for the lit-discovery scripts. stdlib only."""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from collections import defaultdict

CONTACT_EMAIL = os.environ.get("ANSA_CONTACT_EMAIL", "ryan.ressmeyer@gmail.com")
USER_AGENT = f"ansa-lit-discover/0.1 (mailto:{CONTACT_EMAIL})"


def http_json(url, *, method="GET", body=None, headers=None, retries=3, timeout=30):
    h = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        h.update(headers)
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=data, method=method, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except Exception as e:
            last = e
            time.sleep(1.0 * (attempt + 1))
    raise last


def ansa_url():
    if url := os.environ.get("ANSA_URL"):
        return url.rstrip("/")
    config = json.loads(subprocess.check_output(["ansa", "connect", "--list"], timeout=15))
    name = os.environ.get("ANSA_REMOTE") or config["default"]
    return config["remotes"][name]["url"].rstrip("/")


def _doi(raw):
    # Match the server's doi_in operator: preserve suffix punctuation and escapes.
    doi = re.sub(r"^(?:doi:|https?://(?:dx\.)?doi\.org/)\s*", "", (raw or "").strip(), flags=re.IGNORECASE)
    return doi.translate(str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"))


def mark_ansa(records, new_only):
    """Batch exact DOI checks. Only a successful negative lookup means new."""
    keys = [_doi(rec["doi"]) for rec in records]
    dois = list(dict.fromkeys(key for key in keys if re.fullmatch(r"10\.[0-9]+/\S+", key)))
    matches = defaultdict(list)
    try:
        if dois:
            url = ansa_url() + "/api/query?fields=doi,citekey"
        for start in range(0, len(dois), 500):
            batch = dois[start:start + 500]
            rows = http_json(url, method="POST", body={
                "type": "paper", "where": {"doi": {"doi_in": batch}},
            })
            if not isinstance(rows, list):
                raise TypeError("expected a list of papers")
            for row in rows:
                key = _doi(row["properties"]["doi"])
                if key not in batch or not row["id"]:
                    raise ValueError("unexpected DOI or missing paper ID")
                matches[key].append(row)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"ANSA DOI lookup failed ({exc}); check the remote and doi_in support") from exc

    checked = set(dois)
    for rec, key in zip(records, keys):
        hits = matches[key]
        rec["in_graph"] = bool(hits) if key in checked else None
        rec["ansa_id"] = hits[0]["id"] if len(hits) == 1 else None
        rec["ansa_citekey"] = hits[0]["properties"].get("citekey") if len(hits) == 1 else None
    return [rec for rec in records if not new_only or rec["in_graph"] is False]


def write_jsonl(records, path=None):
    out = open(path, "w") if path else sys.stdout
    try:
        for rec in records:
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
    finally:
        if path:
            out.close()


def shorten(s, n=300):
    if not s:
        return ""
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


def authors_str(authors_list, max_n=4):
    """Format OpenAlex/S2 author list to 'Lastname, F.; ...' (≤max_n then 'et al.')."""
    if not authors_list:
        return ""
    out = []
    for a in authors_list[:max_n]:
        out.append(a)
    if len(authors_list) > max_n:
        out.append("et al.")
    return "; ".join(out)
