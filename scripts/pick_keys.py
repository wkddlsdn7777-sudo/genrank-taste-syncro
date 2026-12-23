#!/usr/bin/env python3
"""Pick a diverse set of leaf categories from data/stage/categories.json and
print them one per line (ready for data/keys.txt).

Usage: python3 scripts/pick_keys.py --n 30
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATS = ROOT / "data" / "stage" / "categories.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--min-brands", type=int, default=40)
    ap.add_argument("--max-name-len", type=int, default=14)
    ap.add_argument("--per-root", type=int, default=99)
    a = ap.parse_args()

    data = json.loads(CATS.read_text(encoding="utf-8"))
    cats = data.get("categories", [])
    by_key = {c["key"]: c for c in cats}
    has_child = set(c.get("parent_key") for c in cats if c.get("parent_key"))

    def root_of(c):
        cur = c
        seen = 0
        while cur and cur.get("parent_key") and cur["parent_key"] in by_key and seen < 10:
            cur = by_key[cur["parent_key"]]
            seen += 1
        return cur

    def path_of(c):
        names = []
        cur = c
        seen = 0
        while cur and seen < 6:
            names.append(cur.get("name_ko") or cur["key"])
            cur = by_key.get(cur.get("parent_key") or "")
            seen += 1
        return " › ".join(reversed(names))

    cands = []
    for c in cats:
        if c["key"] in has_child:
            continue  # leaves only
        name = (c.get("name_ko") or "").strip()
        if not name or len(name) > a.max_name_len:
            continue
        if (c.get("brands") or 0) < a.min_brands:
            continue
        if (c.get("questions") or 0) < 4:
            continue
        leaders = c.get("leaders") or []
        if len(leaders) < 3:
            continue
        if re.search(r"[()/\\]|및|기타", name):
            continue
        cands.append(c)

    # round-robin across root groups, ranked by brands * questions inside each group
    groups = {}
    for c in cands:
        r = root_of(c)
        groups.setdefault(r["key"], {"root": r, "items": []})["items"].append(c)
    for g in groups.values():
        g["items"].sort(key=lambda c: -((c.get("brands") or 0) * max(1, c.get("questions") or 1)))

    order = sorted(groups.values(), key=lambda g: -len(g["items"]))
    picked = []
    idx = 0
    while len(picked) < a.n:
        progressed = False
        for g in order:
            if len(picked) >= a.n:
                break
            taken = sum(1 for p in picked if p["_root"] == g["root"]["key"])
            if taken >= a.per_root:
                continue
            if idx < len(g["items"]):
                c = g["items"][idx]
                c["_root"] = g["root"]["key"]
                picked.append(c)
                progressed = True
        if not progressed:
            break
        idx += 1

    for c in picked:
        print(c["key"])
        # human-readable notes go to stderr
        import sys
        r = by_key.get(c.get("parent_key") or "")
        sys.stderr.write(f"# {c['key']}: {path_of(c)} | brands={c.get('brands')} q={c.get('questions')} | 1위 {c['leaders'][0]['name']} ({c['leaders'][0].get('score')})\n")


if __name__ == "__main__":
    main()
