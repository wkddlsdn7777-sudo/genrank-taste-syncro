#!/usr/bin/env python3
"""Build data/snapshot.json for the AI 취향 싱크로율 site from the GenRank.com API v2.

Usage:
  python3 scripts/fetch_snapshot.py index
  python3 scripts/fetch_snapshot.py categories --keys key1,key2,...  [--history 6] [--questions 6] [--top 10]
  python3 scripts/fetch_snapshot.py questions --slugs slug1,slug2,...
  python3 scripts/fetch_snapshot.py assemble
  python3 scripts/fetch_snapshot.py all --keys-file data/keys.txt      (index -> categories -> questions -> assemble)

The API key is read from the GENRANK_API_KEY environment variable only and is
never written to disk.
"""
import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
STAGE = ROOT / "data" / "stage"
STAGE.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from genrank_client import GenRank  # noqa: E402

WEEKDAY = ["월", "화", "수", "목", "금", "토", "일"]


def jdump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def jload(path):
    return json.loads(path.read_text(encoding="utf-8"))


def stage_path(name):
    return STAGE / f"{name}.json"


def week_label(week_start):
    """2026-12-20 -> 2026-52. GenRank.com weeks start Sunday; week 1 is the week that
    contains January 1 (so the Sunday on/before Jan 1 starts week 1)."""
    try:
        import datetime as dt
        d = dt.date.fromisoformat(week_start)
        jan1 = dt.date(d.year, 1, 1)
        start = jan1 - dt.timedelta(days=(jan1.weekday() + 1) % 7)
        w = (d - start).days // 7 + 1
        return f"{d.year}-{w:02d}"
    except Exception:
        return week_start


def step_index(g: GenRank):
    models = g.get("/models", {"language": "ko"}, "models_ko")
    runs = g.get("/runs", {"language": "ko", "weeks": 6}, "runs_ko")
    cats = g.get("/categories", {"language": "ko"}, "categories_ko")
    print(f"index: models={len(models.get('models', []))} runs={len(runs.get('runs', []))} categories={cats.get('total')} cats={len(cats.get('categories', []))}")
    jdump(stage_path("models"), models)
    jdump(stage_path("runs"), runs)
    jdump(stage_path("categories"), cats)


def step_categories(g: GenRank, keys, top=10, questions=0, history=0):
    for k in keys:
        rpath = stage_path(f"rank_{k}")
        if not rpath.exists():
            r = g.get(f"/categories/{k}/rankings", {"language": "ko", "limit": top}, f"rank_{k}")
            jdump(rpath, r)
            print("ranking", k, r.get("week_start"), len(r.get("rankings", [])))
        if questions and not stage_path(f"questions_{k}").exists():
            q = g.get(f"/categories/{k}/questions", {"language": "ko", "limit": questions}, f"questions_{k}")
            jdump(stage_path(f"questions_{k}"), q)
            print("questions", k, len(q.get("questions", [])))
        if history and not stage_path(f"history_{k}").exists():
            h = g.get(f"/categories/{k}/history", {"language": "ko", "weeks": history, "top": 5}, f"history_{k}")
            jdump(stage_path(f"history_{k}"), h)
            print("history", k, len(h.get("weeks", [])))


def step_questions(g: GenRank, slugs):
    for s in slugs:
        p = stage_path(f"qresult_{s}")
        if p.exists():
            continue
        r = g.get(f"/questions/{s}/results", {"language": "ko"}, f"qresult_{s}")
        jdump(p, r)
        ents = r.get("entities", [])
        print("question", s, "entities", len(ents))


def assemble():
    models = jload(stage_path("models"))
    runs = jload(stage_path("runs"))
    cats = jload(stage_path("categories"))

    # latest completed national run for ko
    ko_runs = [r for r in runs.get("runs", []) if r.get("scope") == "national"]
    completed = [r for r in ko_runs if r.get("status") == "completed"]
    latest = completed[0] if completed else (ko_runs[0] if ko_runs else {})
    week_start = latest.get("week_start")

    cat_meta = {c["key"]: c for c in cats.get("categories", [])}
    by_key = {c["key"]: c for c in cat_meta.values()}
    out_cats = []
    for f in sorted(STAGE.glob("rank_*.json")):
        key = f.name[len("rank_"):-len(".json")]
        r = jload(f)
        meta = by_key.get(key, {})
        if not r.get("rankings"):
            continue
        # ancestors / parent names from the categories list
        parent = by_key.get(meta.get("parent_key") or "", {})
        grand = by_key.get(parent.get("parent_key") or "", {}) if parent else {}
        cat = {
            "key": key,
            "name": meta.get("name_ko") or (r.get("category") or {}).get("name_ko") or key,
            "name_en": meta.get("name_en"),
            "parent_key": meta.get("parent_key"),
            "parent_name": parent.get("name_ko"),
            "grand_key": parent.get("parent_key"),
            "grand_name": grand.get("name_ko"),
            "questions": meta.get("questions") or r.get("total") or 0,
            "brands": meta.get("brands") or r.get("total") or 0,
            "week_start": r.get("week_start"),
            "previous_week": r.get("previous_week"),
            "methodology_version": r.get("methodology_version"),
            "total_ranked": r.get("total"),
            "rankings": [
                {
                    "id": x.get("id"), "slug": x.get("slug"), "name": x.get("name"),
                    "rank": x.get("rank"), "score": x.get("score"),
                    "previous_rank": x.get("previous_rank"),
                }
                for x in r.get("rankings", [])[:10]
            ],
            "genrank_url": f"https://www.genrank.com/ko-kr/c/{key}",
        }
        qf = stage_path(f"questions_{key}")
        if qf.exists():
            qd = jload(qf)
            cat["questions_list"] = [
                {"slug": q.get("slug"), "text": q.get("text"), "intent": q.get("intent"),
                 "weeks": q.get("weeks_measured"), "published": (q.get("gate") or {}).get("published"),
                 "entities": (q.get("gate") or {}).get("entities")}
                for q in qd.get("questions", [])[:8]
            ]
        hf = stage_path(f"history_{key}")
        if hf.exists():
            hd = jload(hf)
            cat["history_weeks"] = [w.get("week_start") for w in hd.get("weeks", [])]
            # per-entity rank series for top 5
            series = {}
            ents = hd.get("entities", [])
            for p in hd.get("points", []):
                series.setdefault(p.get("entity_id"), {})[p.get("week_start")] = p.get("rank")
            cat["history_top"] = [
                {"slug": e.get("slug"), "name": e.get("name"),
                 "ranks": [series.get(e.get("id"), {}).get(w) for w in cat["history_weeks"]]}
                for e in ents[:5]
            ]
        out_cats.append(cat)

    brands = {}
    for c in out_cats:
        for r in c["rankings"]:
            b = brands.setdefault(r["slug"], {"slug": r["slug"], "name": r["name"], "id": r["id"], "ranks": []})
            b["ranks"].append({"key": c["key"], "category": c["name"], "rank": r["rank"], "score": r["score"], "week_start": c["week_start"]})

    questions = {}
    for f in sorted(STAGE.glob("qresult_*.json")):
        slug = f.name[len("qresult_"):-len(".json")]
        d = jload(f)
        q = d.get("question") or {}
        ents = d.get("entities") or []
        # entities order in response = ranking order
        questions[slug] = {
            "slug": slug,
            "text": q.get("text"),
            "week_start": d.get("week_start"),
            "methodology_version": d.get("methodology_version"),
            "entities": [{"slug": e.get("slug"), "name": e.get("name")} for e in ents[:10]],
        }

    edition_date = week_start
    edition = {
        "week_start": week_start,
        "week_label": week_label(week_start) if week_start else None,
        "methodology_version": latest.get("methodology_version") or next((c.get("methodology_version") for c in out_cats if c.get("methodology_version")), None),
        "run_completed_at": latest.get("completed_at"),
        "questions_total": latest.get("questions_total"),
    }
    snapshot = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "GenRank.com API v2",
        "attribution": "출처: GenRank.com",
        "language": "ko",
        "edition": edition,
        "models": [
            {"model_id": m.get("model_id"), "name": m.get("name"), "provider": m.get("provider"), "weight": m.get("weight")}
            for m in models.get("models", [])
        ],
        # all national categories (light): key/name/leaders for "이번 주 1위" exploration & search
        "category_index": [
            {"key": c["key"], "name": c.get("name_ko"), "level": c.get("level"), "parent_key": c.get("parent_key"),
             "brands": c.get("brands"), "questions": c.get("questions"),
             "leaders": [{"slug": l.get("slug"), "name": l.get("name"), "score": l.get("score")} for l in (c.get("leaders") or [])[:3]]}
            for c in cats.get("categories", []) if c.get("leaders")
        ],
        "categories": out_cats,
        "brands": brands,
        "questions": questions,
    }
    out = ROOT / "data" / "snapshot.json"
    jdump(out, snapshot)
    print(f"snapshot written: {out} filesize={out.stat().st_size} categories={len(out_cats)} brands={len(brands)} questions={len(questions)} edition={edition}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["index", "categories", "questions", "assemble", "all"])
    ap.add_argument("--keys", default="")
    ap.add_argument("--keys-file", default="")
    ap.add_argument("--slugs", default="")
    ap.add_argument("--slugs-file", default="")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--questions", type=int, default=0)
    ap.add_argument("--history", type=int, default=0)
    ap.add_argument("--qres", type=int, default=1, help="question result pages per category fetched in 'all'")
    a = ap.parse_args()

    keys = [k for k in a.keys.split(",") if k]
    if a.keys_file:
        keys += [l.strip() for l in Path(a.keys_file).read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    slugs = [s for s in a.slugs.split(",") if s]
    if a.slugs_file:
        slugs += [l.strip() for l in Path(a.slugs_file).read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]

    if a.cmd in ("index", "categories", "questions", "all"):
        g = GenRank()
        if a.cmd == "index":
            step_index(g)
        elif a.cmd == "categories":
            step_categories(g, keys, a.top, a.questions, a.history)
        elif a.cmd == "questions":
            step_questions(g, slugs)
        else:
            step_index(g)
            step_categories(g, keys, a.top, a.questions, a.history)
            # question result pages: explicit slugs + top N questions of each category
            chosen = list(slugs)
            for k in keys:
                qf = stage_path(f"questions_{k}")
                if qf.exists() and a.qres > 0:
                    qd = jload(qf)
                    got = 0
                    for q in qd.get("questions", []):
                        if got >= a.qres:
                            break
                        if q.get("slug") and q.get("status") == "active" and q["slug"] not in chosen:
                            chosen.append(q["slug"])
                            got += 1
            step_questions(g, chosen)
            assemble()
    else:
        assemble()


if __name__ == "__main__":
    main()
