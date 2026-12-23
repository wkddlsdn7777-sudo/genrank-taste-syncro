#!/usr/bin/env python3
"""GenRank.com API v2 client for building the weekly snapshot.

- Reads the API key from the GENRANK_API_KEY environment variable only.
- Never prints, logs, or stores the key.
- Caches raw responses under data/raw/ with ETag revalidation and adapts to the
  per-minute limit reported in response headers.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)
ETAG_FILE = ROOT / "data" / "etag.json"
BASE = "https://www.genrank.com/api/v2"


def _load_etags():
    if ETAG_FILE.exists():
        try:
            return json.loads(ETAG_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_etags(etags):
    ETAG_FILE.write_text(json.dumps(etags, ensure_ascii=False, indent=1), encoding="utf-8")


class GenRank:
    def __init__(self):
        key = ""
        for name in ("GENRANK_API_KEY_V2", "GENRANK_API_KEY"):
            candidate = os.environ.get(name, "")
            if candidate.startswith("grk_"):
                key = candidate
                break
        if not key:
            raise SystemExit("GENRANK_API_KEY (or GENRANK_API_KEY_V2) is missing or does not start with grk_")
        self.key = key
        self.etags = _load_etags()
        self.calls = 0
        self.limit_per_min = 10
        self.min_gap = 0.0
        self.last_call = 0.0

    def _pace(self):
        if not self.last_call:
            return
        wait = self.last_call + self.min_gap - time.time()
        if wait > 0:
            time.sleep(wait)

    def get(self, path, params=None, cache_name=None, force=False):
        """GET path (e.g. '/categories'); returns parsed JSON and caches raw bytes."""
        params = dict(params or {})
        qs = urllib.parse.urlencode(params)
        url = f"{BASE}{path}" + (f"?{qs}" if qs else "")
        name = cache_name or (path.strip("/").replace("/", "__") + ("__" + qs if qs else ""))
        name = "".join(c if c.isalnum() or c in "-_." else "_" for c in name)[:180]
        raw_path = RAW / f"{name}.json"

        for attempt in range(6):
            self._pace()
            req = urllib.request.Request(url, headers={
                "Authorization": f"Bearer {self.key}",
                "Accept": "application/json",
                "User-Agent": "genrank-snapshot/1.0 (contest entry; weekly snapshot)",
            })
            etag = self.etags.get(name)
            if etag and raw_path.exists() and not force:
                req.add_header("If-None-Match", etag)
            try:
                self.calls += 1
                self.last_call = time.time()
                with urllib.request.urlopen(req, timeout=40) as r:
                    body = r.read()
                    h = r.headers
                    self._read_limits(h)
                    if h.get("ETag"):
                        self.etags[name] = h["ETag"]
                    raw_path.write_bytes(body)
                    _save_etags(self.etags)
                    return json.loads(body)
            except urllib.error.HTTPError as e:
                if e.code == 304 and raw_path.exists():
                    self._read_limits(e.headers)
                    return json.loads(raw_path.read_bytes())
                body = e.read().decode("utf-8", "replace")
                if e.code == 429:
                    retry = int(e.headers.get("Retry-After") or 15)
                    sys.stderr.write(f"429 {path}: wait {retry}s\n")
                    time.sleep(retry + 1)
                    continue
                if e.code in (500, 502, 503, 504) and attempt < 4:
                    time.sleep(3 * (attempt + 1))
                    continue
                raise RuntimeError(f"GET {path} -> {e.code}: {body[:300]}")
        raise RuntimeError(f"GET {path} failed after retries")

    def _read_limits(self, headers):
        try:
            lim = int(headers.get("X-RateLimit-Limit") or self.limit_per_min)
            if lim > 0:
                self.limit_per_min = lim
                # keep one slot of headroom; spread calls over the minute
                self.min_gap = max(0.25, 62.0 / lim)
        except Exception:
            pass
        q = headers.get("X-Quota-Remaining")
        qm = headers.get("X-Quota-Month-Remaining")
        if q is not None:
            sys.stderr.write(f"[quota] day left={q} month left={qm}\n")


if __name__ == "__main__":
    g = GenRank()
    if len(sys.argv) < 2:
        print("usage: genrank_client.py <path> [key=value ...]")
        raise SystemExit(1)
    path = sys.argv[1]
    params = dict(a.split("=", 1) for a in sys.argv[2:])
    data = g.get(path, params)
    print(json.dumps(data, ensure_ascii=False)[:2000])
