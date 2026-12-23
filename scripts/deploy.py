#!/usr/bin/env python3
"""Publish the built site to GitHub Pages (repo docs/ folder on main).

- copies dist/ -> docs/ of the repo working copy, plus sources
- refuses to commit if any API key pattern is found
- creates the public repo if needed, enables Pages from /docs, waits for build
- prints the live URL and its HTTP status
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
WORK = ROOT / "deploy-repo"
OWNER = "wkddlsdn7777-sudo"
REPO = "genrank-taste-syncro"
BRANCH = "main"
KEY_RE = re.compile(r"grk_[A-Za-z0-9_\-]{8,}")
ENV_RE = re.compile(r"GENRANK_API_KEY(?:_V2)?\s*=\s*[A-Za-z0-9_\-]{6,}")


def run(cmd, cwd=None, check=True, capture=True):
    r = subprocess.run(cmd, cwd=cwd, text=True, capture_output=capture)
    if check and r.returncode != 0:
        raise SystemExit(f"cmd failed: {' '.join(cmd)}\n{r.stdout}\n{r.stderr}")
    return r


def ensure_repo():
    r = run(["gh", "repo", "view", f"{OWNER}/{REPO}", "--json", "name"], check=False)
    if r.returncode != 0:
        run(["gh", "repo", "create", f"{OWNER}/{REPO}", "--public",
             "--description", "AI 취향 싱크로율 — GenRank.com 주간 데이터로 만든 30초 취향 테스트 (GenRank 개발 트랙 공모전 2027 출품작)",
             "--homepage", f"https://{OWNER}.github.io/{REPO}/"])
        print("repo created")
    if not WORK.exists():
        run(["git", "clone", f"https://github.com/{OWNER}/{REPO}.git", str(WORK)])
    else:
        run(["git", "fetch", "origin"], cwd=WORK)
        run(["git", "reset", "--hard", f"origin/{BRANCH}"], cwd=WORK, check=False)


def sync_tree():
    # wipe working tree except .git
    for p in WORK.iterdir():
        if p.name == ".git":
            continue
        if p.is_dir():
            shutil.rmtree(p)
        else:
            p.unlink()
    # docs = built site
    shutil.copytree(DIST, WORK / "docs")
    # sources
    (WORK / "scripts").mkdir()
    for f in (ROOT / "scripts").glob("*.py"):
        if f.name in ("local_test.py", "make_provisional.py"):
            continue
        shutil.copy2(f, WORK / "scripts" / f.name)
    (WORK / "site" / "assets").mkdir(parents=True)
    for f in (ROOT / "site" / "assets").glob("*"):
        if f.is_file():
            shutil.copy2(f, WORK / "site" / "assets" / f.name)
    if (ROOT / "site" / "fonts").exists():
        shutil.copytree(ROOT / "site" / "fonts", WORK / "site" / "fonts")
    (WORK / "data").mkdir(exist_ok=True)
    shutil.copy2(ROOT / "data" / "snapshot.json", WORK / "data" / "snapshot.json")
    for name in ("README.md", ".gitignore", "LICENSE"):
        if (ROOT / name).exists():
            shutil.copy2(ROOT / name, WORK / name)


def scan_secrets():
    bad = []
    for p in WORK.rglob("*"):
        if ".git" in p.parts or not p.is_file():
            continue
        if p.name in ("deploy.py",):
            continue
        try:
            t = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if KEY_RE.search(t) or ENV_RE.search(t):
            bad.append(str(p.relative_to(WORK)))
        if p.name == ".env":
            bad.append(str(p.relative_to(WORK)) + " (env file)")
    if bad:
        raise SystemExit("SECRET SCAN FAILED — refusing to commit: " + ", ".join(sorted(set(bad))))
    print("secret scan clean")


def commit_and_push(msg):
    run(["git", "add", "-A"], cwd=WORK)
    r = run(["git", "status", "--porcelain"], cwd=WORK)
    if not r.stdout.strip():
        print("nothing to commit")
        return None
    run(["git", "commit", "-m", msg], cwd=WORK)
    run(["git", "push", "origin", BRANCH], cwd=WORK)
    sha = run(["git", "rev-parse", "HEAD"], cwd=WORK).stdout.strip()
    print("pushed", sha)
    return sha


def ensure_pages():
    r = run(["gh", "api", f"repos/{OWNER}/{REPO}/pages"], check=False)
    if r.returncode != 0:
        run(["gh", "api", "-X", "POST", f"repos/{OWNER}/{REPO}/pages",
             "-f", f"source[branch]={BRANCH}", "-f", "source[path]=/docs"])
        print("pages enabled (branch main, /docs)")
    else:
        info = json.loads(r.stdout)
        src = info.get("source") or {}
        if src.get("path") != "/docs/" and src.get("path") != "/docs":
            run(["gh", "api", "-X", "PUT", f"repos/{OWNER}/{REPO}/pages",
                 "-f", f"source[branch]={BRANCH}", "-f", "source[path]=/docs"])
            print("pages source updated to /docs")


def wait_pages(timeout=300):
    url = f"https://{OWNER}.github.io/{REPO}/"
    t0 = time.time()
    while time.time() - t0 < timeout:
        r = run(["gh", "api", f"repos/{OWNER}/{REPO}/pages"], check=False)
        status = None
        if r.returncode == 0:
            status = json.loads(r.stdout).get("status")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "deploy-check"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                code = resp.status
                body = resp.read().decode("utf-8", "ignore")
                if code == 200 and "AI 취향 싱크로율" in body:
                    print(json.dumps({"url": url, "http": code, "pages_status": status, "waited_s": round(time.time() - t0)}, ensure_ascii=False))
                    return True
        except Exception as e:
            pass
        time.sleep(8)
        print("waiting for pages…", status, round(time.time() - t0))
    print(json.dumps({"url": url, "ok": False, "pages_status": status}, ensure_ascii=False))
    return False


def main():
    msg = sys.argv[1] if len(sys.argv) > 1 else "Deploy: AI 취향 싱크로율"
    if not (DIST / "index.html").exists():
        raise SystemExit("dist/ missing — run scripts/build_site.py first")
    ensure_repo()
    sync_tree()
    scan_secrets()
    sha = commit_and_push(msg)
    ensure_pages()
    ok = wait_pages()
    if sha:
        print("commit:", f"https://github.com/{OWNER}/{REPO}/commit/{sha}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
