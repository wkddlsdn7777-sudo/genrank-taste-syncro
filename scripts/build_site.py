#!/usr/bin/env python3
"""Static site generator for AI 취향 싱크로율 (GenRank.com contest entry).

Reads data/snapshot.json (built from the GenRank.com API v2) and writes the
whole static site to dist/, ready for GitHub Pages.
"""
import hashlib
import html
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SNAP = ROOT / "data" / "snapshot.json"
SITE = ROOT / "site"
DIST = ROOT / "dist"

# Set to the live GitHub Pages URL once the repo exists (used for canonical / og:url / og:image).
BASE_URL = "https://wkddlsdn7777-sudo.github.io/genrank-taste-syncro/"

FONT_SANS = os.environ.get("GENRANK_FONT_SANS", "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf")
FONT_SERIF = os.environ.get("GENRANK_FONT_SERIF", "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf")

C = {
    "paper": "#f2ecdf", "paper2": "#fbf8f1", "ink": "#191510", "muted": "#6a6154",
    "accent": "#d7431c", "accent_ink": "#fff7ec", "line": "#221c14", "soft": "#c9bfa9",
}
PROVISIONAL = False


def josa(name, with_batchim="이", without_batchim="가"):
    """Korean subject particle for a name (handles Hangul batchim and Latin endings)."""
    s = str(name or "").strip()
    if not s:
        return without_batchim
    ch = s[-1]
    if "가" <= ch <= "힣":
        return with_batchim if (ord(ch) - 0xAC00) % 28 > 0 else without_batchim
    if s.endswith(")") or ch.isdigit():
        return f"{with_batchim}({without_batchim})"
    return without_batchim


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def h(s):
    """escape for html text"""
    return html.escape(str(s if s is not None else ""))


def safe_slug(slug, prefix=""):
    s = str(slug or "")
    if re.fullmatch(r"[A-Za-z0-9._-]+", s or ""):
        return s.lower()
    return (prefix or "x") + "-" + hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]


def fmt1(x):
    try:
        return f"{float(x):.1f}"
    except Exception:
        return "–"


def fnum(n):
    try:
        return f"{int(n):,}"
    except Exception:
        return str(n)


def delta_html(prev, cur):
    if prev is None:
        return '<span class="new">NEW</span>'
    d = prev - cur
    if d > 0:
        return f'<span class="up">▲{d}</span>'
    if d < 0:
        return f'<span class="down">▼{-d}</span>'
    return '<span>–</span>'


# ---------------------------------------------------------------- og images

_og_cache = {}


def draw_og(path, kicker, big, sub, footer=None, big_size=110):
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), C["paper"])
    d = ImageDraw.Draw(img)
    d.rectangle([18, 18, W - 19, H - 19], outline=C["ink"], width=6)

    def font(path_, size):
        return ImageFont.truetype(path_, size)

    # seal
    d.ellipse([64, 56, 124, 116], fill=C["accent"])
    f_seal = font(FONT_SANS, 26)
    tw = d.textlength("싱", font=f_seal)
    d.text((94 - tw / 2, 66), "싱", fill=C["accent_ink"], font=f_seal)
    d.text((140, 66), "AI 취향 싱크로율", fill=C["ink"], font=font(FONT_SANS, 36))
    f_w = font(FONT_SANS, 22)
    wk = footer or ""
    if wk:
        tw = d.textlength(wk, font=f_w)
        d.text((W - 66 - tw, 74), wk, fill=C["muted"], font=f_w)
    d.line([(64, 152), (W - 64, 152)], fill=C["ink"], width=3)

    # kicker
    f_k = font(FONT_SANS, 26)
    d.text((64, 186), kicker[:44], fill=C["accent"], font=f_k)

    # big (auto shrink to fit, up to 2 lines)
    def wrap(text, f, maxw):
        words = list(text)
        lines, cur = [], ""
        for w in words:
            if d.textlength(cur + w, font=f) <= maxw:
                cur += w
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    size = big_size
    while size > 44:
        f_b = font(FONT_SERIF, size)
        lines = wrap(big, f_b, W - 128)
        if len(lines) <= 2 and all(d.textlength(l, font=f_b) <= W - 128 for l in lines):
            break
        size -= 6
    f_b = font(FONT_SERIF, size)
    y = 236
    for l in lines[:2]:
        d.text((64, y), l, fill=C["ink"], font=f_b)
        y += int(size * 1.22)

    # sub
    f_s = font(FONT_SANS, 30)
    for i, l in enumerate(wrap(sub, f_s, W - 128)[:2]):
        d.text((64, max(y + 14 + i * 42, 500 + i * 42)), l, fill=C["muted"], font=f_s)

    d.text((64, H - 60), "출처: GenRank.com · GenRank.com API v2", fill=C["ink"], font=font(FONT_SANS, 24))
    img.save(path, "JPEG", quality=86, optimize=True)


# ---------------------------------------------------------------- shared html

def head(title, desc, rel, canonical, og_img, ld=None, page_type="website"):
    ld_tag = ""
    if ld:
        items = ld if isinstance(ld, list) else [ld]
        ld_tag = "\n".join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False) + "</script>" for x in items) + "\n"
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="{"noindex,nofollow" if PROVISIONAL else "index,follow"}">
<title>{h(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="{page_type}">
<meta property="og:site_name" content="AI 취향 싱크로율">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(BASE_URL + 'og/' + og_img)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{esc(BASE_URL + 'og/' + og_img)}">
<meta name="theme-color" content="#f2ecdf">
<link rel="icon" href="{rel}favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{rel}apple-touch-icon.png">
<link rel="alternate" type="application/json" href="{rel}data/snapshot.json" title="GenRank.com 스냅샷 (JSON)">
<link rel="preload" as="font" type="font/woff2" href="{rel}assets/fonts/NotoSansKR-700.woff2" crossorigin>
<link rel="stylesheet" href="{rel}assets/style.css">
{ld_tag}</head>
<body>
<a class="skip" href="#main">본문으로</a>
{('<div style="background:#d7431c;color:#fff7ec;font-weight:800;font-size:13px;text-align:center;padding:8px 12px">샘플 데이터 미리보기 — 실제 GenRank.com API 스냅샷으로 골 교체됩니다</div>' if PROVISIONAL else '')}
<header class="site-head">
  <div class="wrap">
    <a class="brand" href="{rel}index.html"><span class="seal" aria-hidden="true">싱</span>AI 취향 싱크로율<small>GenRank.com 데이터</small></a>
    <nav class="head-nav" aria-label="주요 메뉴">
      <a href="{rel}index.html">테스트</a>
      <a href="{rel}c/index.html">카테고리</a>
      <a class="nav-about" href="{rel}about.html">소개·데이터</a>
    </nav>
  </div>
</header>
"""


def foot(rel, snap):
    ed = snap["edition"]
    gen = snap.get("generated_at", "")[:10]
    return f"""
<footer class="site-foot">
  <div class="wrap">
    <span><strong>출처: GenRank.com</strong> — AI 서비스 6곳에 매주 같은 질문을 하고, 답변에 나온 이름을 세어 순위를 냅니다.</span>
    <a href="https://www.genrank.com/ko-kr" target="_blank" rel="noopener">GenRank.com 열기</a>
    <span class="edition-chip">측정 주 {h(ed.get('week_label'))}주 · {h(ed.get('week_start'))} 에디션</span>
    <span class="fine">이 사이트의 순위는 품질·판매 순위가 아니라 AI 답변에 이름이 얼마나 자주, 앞에 나왔는지를 나타냅니다. 데이터는 GenRank.com API v2로 받은 응답을 저장한 스냅샷({h(gen)} 생성)이며, 매주 새 에디션이 완료되면 다시 받아 갱신합니다. AI 활용: 코드·문안 작성에 AI 코딩 도구를 썼고, 화면의 수치는 전부 GenRank.com API 응답입니다.</span>
  </div>
</footer>
</body>
</html>
"""


def ld_breadcrumb(items):
    return {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": BASE_URL + p}
            for i, (n, p) in enumerate(items)
        ],
    }


# ---------------------------------------------------------------- pages

def build_home(snap, published):
    rel = ""
    ed = snap["edition"]
    wk = ed.get("week_label") or ""
    cats = sorted(snap["categories"], key=lambda c: -(c.get("brands") or 0))
    peek = cats[:8]
    total_ranked = sum(len(c["rankings"]) for c in cats)
    desc = (f"8개 중 마음에 드는 이름 하나를 고르면, AI 6곳이 이번 주 가장 많이 말한 1위와 몇 % 통하는지 알려 드려요. "
            f"5문제, 30초, 로그인 없음. GenRank.com 주간 데이터({ed.get('week_start')} 측정) 기준.")
    ld = {
        "@context": "https://schema.org", "@type": "WebApplication",
        "name": "AI 취향 싱크로율", "url": BASE_URL,
        "applicationCategory": "GameApplication", "operatingSystem": "Any",
        "inLanguage": "ko", "description": desc,
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
    }
    out = head("AI 취향 싱크로율 — AI가 가장 많이 말한 이름, 내 픽과 몇 % 통할까?",
               desc, rel, BASE_URL, "home.jpg", ld)

    peek_items = []
    for c in peek:
        r = c["rankings"][0]
        path = f"c/{c['key']}.html"
        published.add(path)
        peek_items.append(
            f'<li><span class="k">{h(c["name"])}</span>'
            f'<a href="{path}"><span class="nm">{h(r["name"])}</span></a>'
            f'<span class="sc">GenRank 점수 {fmt1(r["score"])}</span></li>'
        )
    changed = sum(1 for c in cats if c["rankings"][0].get("previous_rank") != 1)

    out += f"""<main id="main">
<section class="wrap hero" id="hero">
  <span class="kicker">GenRank.com 주간 데이터 · 30초 취향 테스트</span>
  <h1 class="serif">AI 6곳이 가장 많이 말한 이름,<br>내가 고른 이름과 <em>같을까?</em></h1>
  <p class="lead">8개 중 마음에 드는 이름 하나를 고르세요. AI가 이번 주 <b>{h(ed.get('week_start'))} ({h(wk)}주)</b> 답변에서 가장 많이 말한 1위와 얼마나 통하는지, 5문제로 알려 드려요.</p>
  <p class="sub">로그인 없음 · 30초 · 매주 일요일 새 판 · 결과 카드 저장과 도전장 링크 포함</p>
  <div class="challenge-banner" id="challengeBanner" role="status"></div>
  <div class="cta-row">
    <button class="btn btn-primary" id="startBtn" type="button">시작하기 — 5문제</button>
    <a class="btn btn-ghost" href="c/index.html">카테고리별 1위부터 볼게요</a>
  </div>
</section>

<section class="wrap game" id="game" aria-live="polite">
  <div class="game-top">
    <div class="steps" id="steps" aria-hidden="true"></div>
    <span class="game-count" id="gameCount">1 / 5</span>
  </div>
  <div class="quiz-cat" id="quizCat"></div>
  <h2 class="quiz-q serif" id="quizQ" tabindex="-1">이 중 마음에 드는 이름 하나는?</h2>
  <p class="quiz-help" id="quizHelp"></p>
  <div class="options" id="options"></div>
  <div class="reveal" id="reveal"></div>
</section>

<section class="wrap result" id="result" aria-live="polite"></section>

<div id="homeExtra">
<section class="wrap section" id="peek">
  <div class="section-head">
    <h2 class="serif">이번 주, AI가 가장 많이 말한 이름</h2>
    <a class="more" href="c/index.html">전체 카테고리 →</a>
  </div>
  <p class="section-deck">GenRank.com이 이번 주 AI 서비스 6곳에 질문을 하고 답변에 나온 이름을 센 결과예요. 게임에서 만나는 문제도 모두 이 데이터에서 나옵니다. 이번 스냅샷의 카테고리 {len(cats)}곳 중 <b>{changed}곳</b>은 지난주와 1위가 달라졌어요.</p>
  <ul class="peek">
    {''.join(peek_items)}
  </ul>
</section>

<section class="wrap section">
  <div class="section-head"><h2 class="serif">왜 이 데이터로 겜을 만드나</h2></div>
  <div class="facts-3">
    <div><b>답은 이미 6곳에 물어봤어요</b><span>GenRank.com은 ChatGPT·네이버 AI·Claude·Gemini·구글 AI 개요에 매주 같은 질문을 하고, 답변에 나온 이름을 세어 순위를 냅니다. 내가 고른 이름이 여기서 몇 위인지가 점수가 돼요.</span></div>
    <div><b>같은 사람에게 같은 결과가 없어요</b><span>매번 카테고리 5개를 새로 뽑고 보기 순서도 섞어요. 고르는 건 당신이라, 같은 판은 두 번 나오지 않아요.</span></div>
    <div><b>매주 판이 바뀌어요</b><span>한국 지수는 매주 일요일 새 에디션이 나와요. 이번 주 1위가 다음 주에도 1위인지는 GenRank.com에서 확인할 수 있어요.</span></div>
  </div>
</section>

<section class="wrap section">
  <div class="section-head">
    <h2 class="serif">이 사이트가 가진 것</h2>
    <a class="more" href="about.html">만든 방식·API 경로 →</a>
  </div>
  <p class="section-deck">이번 스냅샷에는 카테고리 {len(cats)}곳, 이름 {fnum(len(snap['brands']))}개, 질문 {len(snap.get('questions', {}))}개가 담겨 있어요. 화면의 모든 수치는 GenRank.com API v2 응답 그대로입니다.</p>
  <div class="pill-row">
    <a class="pill link" href="c/index.html">카테고리 {len(cats)}곳</a>
    <a class="pill link" href="about.html">데이터·API 경로</a>
    <a class="pill link" href="https://www.genrank.com/ko-kr/contest" target="_blank" rel="noopener">GenRank.com 공모전</a>
  </div>
</section>
</div>
</main>
<canvas id="shareCanvas" aria-hidden="true"></canvas>
<script src="./assets/main.js"></script>
"""
    out += foot(rel, snap)
    (DIST / "index.html").write_text(out, encoding="utf-8")
    published.add("index.html")


def build_category(snap, c, next_map, published):
    rel = "../"
    wk = snap["edition"].get("week_label") or ""
    r1 = c["rankings"][0]
    r2 = c["rankings"][1] if len(c["rankings"]) > 1 else None
    path = f"c/{c['key']}.html"
    published.add(path)
    diff = (r1["score"] - r2["score"]) if r2 else 0
    title = f"{c['name']} 1위는 {r1['name']} — AI가 가장 많이 말한 이름 ({snap['edition']['week_start']} 측정)"
    desc = (f"{c['name']} 카테고리에서 AI 서비스 6곳이 이번 주({snap['edition']['week_start']}) 가장 많이 말한 이름은 {r1['name']}(GenRank 점수 {fmt1(r1['score'])})입니다. "
            f"{'2위 ' + r2['name'] + '와 ' + fmt1(diff) + '점 차. ' if r2 else ''}상위 10개 순위와 질문, 출처를 정리했습니다. 출처: GenRank.com")
    og = f"c-{c['key']}.jpg"
    draw_og(DIST / "og" / og, f"{c['name']} · GenRank.com {snap['edition']['week_start']} 측정",
            f"1위 {r1['name']}", f"GenRank 점수 {fmt1(r1['score'])}" + (f" · 2위와 {fmt1(diff)}점 차" if r2 else ""),
            f"{wk}주 · 출처: GenRank.com", big_size=104)

    crumbs = [("홈", ""), ("카테고리", "c/index.html")]
    if c.get("grand_name"):
        crumbs.append((c["grand_name"], "c/index.html"))
    if c.get("parent_name"):
        crumbs.append((c["parent_name"], "c/index.html"))
    crumbs.append((c["name"], path))
    ld_items = [("홈", ""), ("카테고리", "c/index.html"), (c["name"], path)]
    ld_list = {
        "@context": "https://schema.org", "@type": "ItemList",
        "name": f"{c['name']} — GenRank.com AI 언급 순위 ({c['week_start']})",
        "itemListOrder": "https://schema.org/ItemListOrderAscending",
        "numberOfItems": len(c["rankings"]),
        "itemListElement": [
            {"@type": "ListItem", "position": x["rank"], "name": x["name"],
             "url": BASE_URL + f"b/{safe_slug(x['slug'], 'b')}.html"}
            for x in c["rankings"]
        ],
    }
    out = head(title, desc, rel, BASE_URL + path, og, [ld_breadcrumb(ld_items), ld_list])
    stay = ""
    htop = c.get("history_top") or []
    hweeks = c.get("history_weeks") or []
    cur = next((e for e in htop if e.get("slug") == r1.get("slug")), None)
    if cur and cur.get("ranks"):
        ones = sum(1 for v in cur["ranks"] if v == 1)
        stay = f" · 최근 {len(hweeks)}주 중 {ones}주 1위"
    out += f"""<main id="main"><div class="wrap">
<nav class="crumb" aria-label="위치">
  <a href="../index.html">홈</a> / <a href="index.html">카테고리</a>{(' / ' + h(c.get('parent_name')) if c.get('parent_name') else '')} / {h(c['name'])}
</nav>
<header class="page-head">
  <span class="edition-chip">GenRank.com · {h(c['week_start'])} 측정 ({h(wk)}주)</span>
  <h1 class="serif">{h(c['name'])}, AI가 가장 많이 말한 이름은?</h1>
  <p class="lead">GenRank.com이 AI 서비스 6곳에 {h(c['name'])} 관련 질문 {h(c.get('questions'))}개를 묻고, 이번 주 답변에 나온 이름을 센 결과입니다. 점수는 답변에 이름이 얼마나 자주, 앞에 나왔는지를 더한 값이에요.</p>
</header>
<div class="answer-box">
  <div class="lab">AI 6곳 답변에서 가장 많이 나온 이름</div>
  <div class="big serif">1위 {h(r1['name'])}</div>
  <p class="meta">GenRank 점수 <b>{fmt1(r1['score'])}</b>{f' · 2위 {h(r2["name"])}({fmt1(r2["score"])})와 <b>{fmt1(diff)}점 차</b>' if r2 else ''} · 지난주 {('NEW' if r1.get('previous_rank') is None else str(r1['previous_rank']) + '위')}{stay}<br>질문 {h(c.get('questions'))}개 · 순위에 오른 이름 {fnum(c.get('brands'))}개 · 측정 주 {h(c['week_start'])} · 방법론 {h(c.get('methodology_version') or '–')}</p>
  <div class="pill-row">
    <a class="pill link" href="../index.html?cat={c['key']}">이 카테고리로 싱크로율 테스트</a>
    <a class="pill link" href="{esc(c['genrank_url'])}" target="_blank" rel="noopener">GenRank.com 원본 순위</a>
  </div>
</div>

<section aria-labelledby="rank-h">
<h2 class="serif section-head" id="rank-h" style="margin-top:30px">이번 주 순위 10</h2>
<table class="tbl">
  <caption>GenRank.com {h(c['name'])} 순위 · {h(c['week_start'])} 에디션 · 점수는 같은 카테고리 안에서만 비교</caption>
  <thead><tr><th scope="col">순위</th><th scope="col">이름</th><th scope="col">전주</th><th scope="col" style="text-align:right">점수</th></tr></thead>
  <tbody>
"""
    maxscore = r1["score"] or 1
    for x in c["rankings"]:
        bsafe = safe_slug(x["slug"], "b")
        bpath = f"b/{bsafe}.html"
        published.add(bpath)
        cls = ' class="top1"' if x["rank"] == 1 else ""
        bw = max(2, round(100 * (x["score"] or 0) / maxscore))
        out += (f'<tr{cls}><td class="rk">{x["rank"]}</td>'
                f'<td><span class="bn"><a href="../{bpath}">{h(x["name"])}</a></span>'
                f'<span class="bar" style="width:{bw}%"></span></td>'
                f'<td class="delta">{delta_html(x.get("previous_rank"), x["rank"])}</td>'
                f'<td class="sc">{fmt1(x["score"])}</td></tr>\n')
    out += """  </tbody>
</table>
<p class="result-note">▲▼는 지난 에디션과 비교한 순위 변화예요. GenRank 점수는 상한이 없어서 같은 카테고리 안에서만 비교합니다.</p>
</section>
"""

    qs = c.get("questions_list") or []
    if qs:
        out += """<section aria-labelledby="q-h">
<h2 class="serif section-head" id="q-h" style="margin-top:34px">이 지수가 묻는 질문</h2>
<p class="section-deck">GenRank.com이 AI에게 실제로 묻는 질문이에요. 질문을 누르면 AI가 말한 이름 순서를 볼 수 있어요.</p>
<ul class="qlist">
"""
        intent_ko = {"best": "추천", "compare": "비교", "choose": "선택", "transactional": "구매"}
        for q in qs:
            qslug = q.get("slug")
            qsafe = safe_slug(qslug, "q")
            qpath = f"q/{qsafe}.html"
            if qslug in snap.get("questions", {}):
                published.add(qpath)
                link = f'<a href="../{qpath}">{h(q["text"])}</a>'
            else:
                link = f'<a href="{esc("https://www.genrank.com/ko-kr/q/" + quote(qslug or ""))}" target="_blank" rel="noopener">{h(q["text"])}</a>'
            out += f'<li>{link}<span class="intent">{intent_ko.get(q.get("intent"), "질문")}</span></li>\n'
        out += "</ul>\n</section>\n"

    hist = c.get("history_top") or []
    if hist and c.get("history_weeks"):
        weeks = c["history_weeks"]
        out += """<section aria-labelledby="h-h">
<h2 class="serif section-head" id="h-h" style="margin-top:34px">최근 순위 흐름</h2>
<p class="section-deck">위에 오른 이름 다섯 개가 각 주차 에디션에서 몇 위였는지예요. 1위는 막대가 가장 길어요.</p>
<div class="mini-chart" role="img" aria-label="주차별 상위 5개 이름의 순위">
"""
        for w_idx, w in enumerate(weeks[-8:]):
            out += f'<div class="col"><span class="val">{h(w[5:] if len(w) > 6 else w)}</span>'
            for e in hist[:3]:
                ranks = e.get("ranks") or []
                rv = ranks[w_idx] if w_idx < len(ranks) else None
                if rv is None:
                    continue
                height = int(max(6, 64 - (rv - 1) * 12))
                out += f'<div class="bar2" style="height:{height}px" title="{esc(e["name"])} {rv}위"></div>'
            out += f'<span class="cap">{h(w[5:])}</span></div>'
        out += "</div>\n</section>\n"

    out += f"""<div class="cta-band">
  <div><b>이 카테고리, 당신의 취향은 몇 % 통할까요?</b><span>1위를 맞히는 5문제 게임에 이 카테고리가 첫 문제로 나와요.</span></div>
  <a class="btn" href="../index.html?cat={c['key']}">테스트 시작</a>
</div>
</div></main>
"""
    out += foot(rel, snap)
    (DIST / path).write_text(out, encoding="utf-8")


def build_brand(snap, slug, b, published):
    rel = "../"
    safe = safe_slug(slug, "b")
    path = f"b/{safe}.html"
    published.add(path)
    ranks = sorted(b["ranks"], key=lambda r: r["rank"])
    best = ranks[0]
    title = f"{b['name']} — AI가 말한 순위 ({best['category']} {best['rank']}위)"
    cats_txt = ", ".join(f"{r['category']} {r['rank']}위" for r in ranks[:3])
    desc = (f"{b['name']}{josa(b['name'])} 이번 주 GenRank.com 데이터({snap['edition']['week_start']})에서 순위에 오른 카테고리 {len(ranks)}곳: {cats_txt}. 출처: GenRank.com")
    og = f"b-{safe}.jpg"
    draw_og(DIST / "og" / og, f"AI가 말한 이름 · GenRank.com {snap['edition']['week_start']} 측정", b["name"],
            f"{best['category']} {best['rank']}위" + (f" · {len(ranks)}개 카테고리" if len(ranks) > 1 else ""),
            f"{snap['edition'].get('week_label')}주 · 출처: GenRank.com", big_size=120)
    ld_items = [("홈", ""), ("카테고리", "c/index.html"), (b["name"], path)]
    out = head(title, desc, rel, BASE_URL + path, og, ld_breadcrumb(ld_items))
    entity_url = "https://www.genrank.com/ko-kr/e/" + quote(slug)
    out += f"""<main id="main"><div class="wrap">
<nav class="crumb"><a href="../index.html">홈</a> / <a href="index.html">카테고리</a> / {h(b['name'])}</nav>
<header class="page-head">
  <span class="edition-chip">GenRank.com · {h(snap['edition']['week_start'])} 측정</span>
  <h1 class="serif">{h(b['name'])}</h1>
  <p class="lead">AI 답변에 나온 이름 <b>{h(b['name'])}</b>{josa(b['name'])} 이번 주 순위에 오른 카테고리 {len(ranks)}곳입니다. 점수는 그 카테고리 안에서만 비교해요.</p>
</header>
<div class="answer-box">
  <div class="lab">가장 높은 순위</div>
  <div class="big serif">{h(best['category'])} {best['rank']}위</div>
  <p class="meta">GenRank 점수 <b>{fmt1(best['score'])}</b> · 측정 주 {h(best['week_start'])}</p>
  <div class="pill-row">
    <a class="pill link" href="{esc(entity_url)}" target="_blank" rel="noopener">GenRank.com에서 이 이름 보기</a>
    <a class="pill link" href="../c/{best['key']}.html">{esc(best['category'])} 순위 전체</a>
  </div>
</div>
<h2 class="serif section-head" style="margin-top:30px">순위에 오른 카테고리</h2>
<table class="tbl">
  <caption>{h(b['name'])} · GenRank.com {h(snap['edition']['week_start'])} 에디션</caption>
  <thead><tr><th scope="col">카테고리</th><th scope="col">순위</th><th scope="col" style="text-align:right">점수</th></tr></thead>
  <tbody>
"""
    for r in ranks:
        out += (f'<tr><td><a href="../c/{r["key"]}.html">{h(r["category"])}</a></td>'
                f'<td class="rk">{r["rank"]}</td><td class="sc">{fmt1(r["score"])}</td></tr>\n')
    out += """  </tbody>
</table>
<div class="cta-band">
  <div><b>이 이름이 1위로 말해진 카테고리에서 직접 골라 보기</b><span>5문제면 당신의 취향과 얼마나 겹치는지 알 수 있어요.</span></div>
  <a class="btn" href="../index.html">테스트 시작</a>
</div>
</div></main>
"""
    (DIST / path).write_text(out, encoding="utf-8")


def build_question(snap, slug, q, cat_of_q, published):
    rel = "../"
    safe = safe_slug(slug, "q")
    path = f"q/{safe}.html"
    published.add(path)
    ents = q.get("entities") or []
    top = ents[0] if ents else None
    title = f"{q['text']} — AI가 말한 이름 순서"
    desc = f"GenRank.com이 AI 서비스 6곳에 \"{q['text']}\"를 묻고, 답변에 나온 이름을 센 결과({snap['edition']['week_start']}). " + (f"가장 많이 나온 이름은 {top['name']}." if top else "") + " 출처: GenRank.com"
    og = f"q-{safe}.jpg"
    short_q = q["text"][:36] + ("…" if len(q["text"]) > 36 else "")
    draw_og(DIST / "og" / og, f"GenRank.com 질문 · {snap['edition']['week_start']} 측정", short_q,
            (f"AI 답변에 나온 이름 1위 {top['name']}" if top else "AI 답변에 나온 이름"),
            f"{snap['edition'].get('week_label')}주 · 출처: GenRank.com", big_size=84)
    out = head(title, desc, rel, BASE_URL + path, og)
    out += f"""<main id="main"><div class="wrap">
<nav class="crumb"><a href="../index.html">홈</a> / <a href="c/index.html">카테고리</a> / 질문</nav>
<header class="page-head">
  <span class="edition-chip">GenRank.com 질문 · {h(q.get('week_start') or snap['edition']['week_start'])} 측정</span>
  <h1 class="serif">“{h(q['text'])}”</h1>
  <p class="lead">GenRank.com이 AI 서비스 6곳에 이 질문을 묻고, 답변에 이름이 나온 순서대로 정리한 결과입니다. 이 질문의 점수는 카테고리 순위에 합산돼요.</p>
</header>
<div class="answer-box">
  <div class="lab">AI 답변에 나온 이름 (순서대로)</div>
  <table class="tbl">
    <caption>질문별 결과 · {h(q.get('week_start') or snap['edition']['week_start'])} 에디션</caption>
    <thead><tr><th scope="col">순서</th><th scope="col">이름</th></tr></thead>
    <tbody>
"""
    for i, e in enumerate(ents[:10]):
        bpath = f'b/{safe_slug(e["slug"], "b")}.html'
        if (DIST / bpath).exists():
            name_html = f'<a class="bn" href="../{bpath}">{h(e["name"])}</a>'
        else:
            name_html = f'<span class="bn">{h(e["name"])}</span>'
        out += f'<tr><td class="rk">{i + 1}</td><td>{name_html}</td></tr>\n'
    out += f"""    </tbody>
  </table>
  <div class="pill-row">
    <a class="pill link" href="https://www.genrank.com/ko-kr/q/{quote(slug)}" target="_blank" rel="noopener">GenRank.com에서 이 질문 보기</a>
    {''.join(f'<a class="pill link" href="../c/{k}.html">{esc(n)} 순위</a>' for k, n in cat_of_q)}
  </div>
</div>
<div class="cta-band">
  <div><b>당신이 고르면 AI는 뭘 골랐을까요?</b><span>이 데이터로 만든 5문제 취향 테스트를 해 보세요.</span></div>
  <a class="btn" href="../index.html">테스트 시작</a>
</div>
</div></main>
"""
    out += foot(rel, snap)
    (DIST / path).write_text(out, encoding="utf-8")


def build_category_index(snap, published):
    rel = "../"
    path = "c/index.html"
    published.add(path)
    title = "카테고리별 AI 1위 — 이번 주 GenRank.com 데이터"
    desc = (f"GenRank.com {snap['edition']['week_start']} 에디션에서 각 카테고리 AI 답변에 가장 많이 나온 이름과 점수. "
            f"카테고리 {len(snap['categories'])}곳을 펼쳐 볼 수 있고, 각 페이지에서 이번 주 10위까지 확인할 수 있어요. 출처: GenRank.com")
    og = "categories.jpg"
    draw_og(DIST / "og" / og, f"GenRank.com · {snap['edition']['week_start']} 측정", "카테고리별 AI 1위",
            f"{len(snap['categories'])}개 카테고리 · {snap['edition'].get('week_label')}주", "출처: GenRank.com")
    out = head(title, desc, rel, BASE_URL + path, og)
    groups = {}
    for c in sorted(snap["categories"], key=lambda c: (c.get("grand_name") or "", c.get("parent_name") or "", c["name"])):
        root = c.get("grand_name") or c.get("parent_name") or "기타"
        groups.setdefault(root, []).append(c)
    out += f"""<main id="main"><div class="wrap">
<nav class="crumb"><a href="../index.html">홈</a> / 카테고리</nav>
<header class="page-head">
  <span class="edition-chip">GenRank.com · {h(snap['edition']['week_start'])} 측정 ({h(snap['edition'].get('week_label'))}주)</span>
  <h1 class="serif">카테고리별 AI 1위</h1>
  <p class="lead">GenRank.com이 AI 서비스 6곳에 물어본 결과로, 이번 주 각 카테고리에서 가장 많이 나온 이름이에요. 이름을 누르면 그 카테고리의 10위까지 볼 수 있어요. 카테고리 {len(snap['categories'])}곳 중 {sum(1 for c in snap['categories'] if c['rankings'][0].get('previous_rank') != 1)}곳은 지난주와 1위가 달라졌어요.</p>
</header>
<input class="filter" id="catFilter" type="search" placeholder="카테고리나 이름으로 찾기 (예: 장난감, 치킨)" aria-label="카테고리 찾기">
<div id="catGroups">
"""
    for root, arr in groups.items():
        out += f'<div class="cat-group">{h(root)}</div>\n<ul class="cat-list">\n'
        for c in arr:
            r = c["rankings"][0]
            out += (f'<li><a href="{c["key"]}.html"><span class="t">{h(c["name"])}</span></a>'
                    f'<span class="lead1">{h(r["name"])} · {fmt1(r["score"])}</span></li>\n')
        out += "</ul>\n"
    out += """</div>
<p class="result-note" id="catEmpty" style="display:none">찾는 카테고리가 없어요. GenRank.com에서 전체 카테고리(561개)를 볼 수 있어요.</p>
<div class="cta-band">
  <div><b>이름만 보고 고르는 게 더 재밌어요</b><span>8개 중 하나를 고르면 AI 1위와 몇 % 통하는지 알려 드려요.</span></div>
  <a class="btn" href="../index.html">5문제 테스트 시작</a>
</div>
</div></main>
<script>
(function(){
  var inp=document.getElementById('catFilter');
  if(!inp) return;
  inp.addEventListener('input',function(){
    var q=inp.value.trim().toLowerCase();
    var groups=document.querySelectorAll('#catGroups > ul.cat-list');
    var any=false;
    groups.forEach(function(ul){
      var shown=0;
      ul.querySelectorAll('li').forEach(function(li){
        var ok=!q||li.textContent.toLowerCase().indexOf(q)!==-1;
        li.style.display=ok?'':'none';
        if(ok) shown++;
      });
      ul.style.display=shown?'':'none';
      var g=ul.previousElementSibling;
      if(g&&g.classList.contains('cat-group')) g.style.display=shown?'':'none';
      if(shown) any=true;
    });
    document.getElementById('catEmpty').style.display=any?'none':'block';
  });
})();
</script>
"""
    out += foot(rel, snap)
    (DIST / path).write_text(out, encoding="utf-8")


def build_about(snap, published):
    rel = ""
    path = "about.html"
    published.add(path)
    ed = snap["edition"]
    title = "소개 — AI 취향 싱크로율은 어떻게 만들었나"
    desc = ("AI 취향 싱크로율은 GenRank.com API v2의 주간 응답으로 30초 취향 게임을 만든 작품입니다. "
            "쓰인 API 경로, 싱크로율 계산식, 출처 표기, 주간 갱신 방법을 적었습니다.")
    og = "about.jpg"
    draw_og(DIST / "og" / og, "만든 방식과 데이터", "GenRank.com API v2", "싱크로율 계산식 · 쓴 API 경로 · 주간 갱신", "출처: GenRank.com")
    out = head(title, desc, rel, BASE_URL + path, og)
    cats = snap["categories"]
    out += f"""<main id="main"><div class="wrap prose">
<nav class="crumb"><a href="index.html">홈</a> / 소개</nav>
<header class="page-head">
  <span class="edition-chip">스냅샷 {h(snap.get('generated_at', '')[:10])} · 에디션 {h(ed.get('week_start'))}</span>
  <h1 class="serif">이건 뭐고, 어떻게 만들었나</h1>
  <p class="lead">GenRank.com 개발 트랙 공모전 출품작입니다. GenRank.com의 주간 순위 데이터를 게임으로 바꿔, 설명 없이 첫 화면에서 바로 쓸 수 있게 만들었습니다.</p>
</header>

<h2>30초 요약</h2>
<p><b>AI 취향 싱크로율</b>은 카테고리 하나에 이름 8개를 보여 주고 “마음에 드는 것 하나”를 고르게 합니다. 그러면 AI 서비스 6곳이 이번 주 그 카테고리에서 <b>가장 많이 말한 이름</b>과 내가 고른 이름이 얼마나 가까운지 점수로 알려 줘요. 5문제를 풀면 0~100%의 싱크로율과 한 줄 별명이 나오고, 결과 카드 이미지와 도전장 링크로 친구에게 보낼 수 있습니다.</p>

<h2>싱크로율은 어떻게 계산하나</h2>
<ul>
  <li>각 문제에서 내가 고른 이름의 이번 주 순위를 봅니다. 1위를 고르면 100점, 2위 86, 3위 71, 4위 57, 5위 43, 6위 29, 7위 14, 8위 0점이에요.</li>
  <li>5문제 점수의 평균을 반올림한 값이 싱크로율(%)입니다.</li>
  <li>문제로 나오는 8개는 모두 GenRank.com 카테고리 순위(이번 주 에디션) 상위 8개 이름이고, 순서는 매번 섞습니다.</li>
  <li>같은 카테고리·같은 선택은 다시 나오지 않게 카테고리를 매번 새로 뽑습니다. (도전장 링크로 친구가 같은 문제를 풀 때만 같은 카테고리가 나와요.)</li>
</ul>

<h2>데이터는 어디서 왔나</h2>
<p>모든 수치는 <b>GenRank.com API v2</b>(<code>https://www.genrank.com/api/v2</code>, 한국어 지수 <code>language=ko</code>) 응답에서 왔습니다. 이 사이트는 정적 호스팅이어서 API 키를 화면·저장소에 두지 않고, 빌드 스크립트가 키를 환경변수로만 받아 주 1회 스냅샷을 받아 저장합니다. 스냅샷은 <a href="data/snapshot.json">data/snapshot.json</a>에 그대로 공개돼 있어요.</p>
<div class="srcbox">
  <b>쓴 API 경로</b>
  <code>GET /models?language=ko</code> · <code>GET /runs?language=ko&amp;weeks=6</code> · <code>GET /categories?language=ko</code> · <code>GET /categories/{{key}}/rankings?language=ko&amp;limit=10</code> · <code>GET /categories/{{key}}/questions?language=ko</code> · <code>GET /categories/{{key}}/history?language=ko&amp;weeks=6&amp;top=5</code> · <code>GET /questions/{{slug}}/results?language=ko</code>
</div>
<p>이번 스냅샷: 카테고리 <b>{len(cats)}곳</b>, 이름 <b>{fnum(len(snap['brands']))}개</b>, 질문 결과 <b>{len(snap.get('questions', {}))}개</b>, 에디션 <b>{h(ed.get('week_start'))}</b> ({h(ed.get('week_label'))}주, 방법론 {h(ed.get('methodology_version') or '–')}), 측정 완료 {h(ed.get('run_completed_at') or '–')}.</p>

<h2>새 주 측정이 나오면</h2>
<p>한국 지수는 매주 일요일 00:00(KST)에 새 주가 시작되고, 측정이 끝나면 에디션이 확정됩니다. 빌드 스크립트(<code>scripts/fetch_snapshot.py</code>)를 다시 돌려 스냅샷을 갱신하고 사이트를 다시 배포합니다. 화면에는 데이터의 측정 주({h(ed.get('week_start'))})를 수치 옆에 적어 두었어요.</p>

<h2>출처와 규칙</h2>
<ul>
  <li>화면 곳곳과 공유 카드에 <b>출처: GenRank.com</b>을 적었고, 데이터를 보여 주는 곳마다 GenRank.com의 원본 페이지(카테고리·이름·질문)로 가는 링크를 달았습니다.</li>
  <li>GenRank.com 순위는 <b>품질이나 판매 순위가 아니며</b>, AI 답변에 이름이 얼마나 자주·앞에 나왔는지를 뜻합니다. 그렇게 읽히지 않도록 문구를 고정했습니다.</li>
  <li>GenRank.com 데이터 이용 조건에 따라 지수를 통째로 다시 배포하지 않고, API 응답을 저장해 게임과 각 페이지에 필요한 만큼만 보여 줍니다.</li>
  <li>API 키는 저장소와 화면에 없습니다. <code>GENRANK_API_KEY</code> 환경변수가 없으면 빌드 스크립트가 멈춥니다.</li>
</ul>

<h2>AI 도구를 쓴 범위</h2>
<p>기획 정리, 코드 작성과 문안 다듬기에 AI 코딩 도구(Claude)를 썼습니다. 화면에 나오는 수치·순위·질문·이름은 모두 GenRank.com API v2 응답을 저장한 스냅샷에서 나온 것이라 지어낸 데이터가 없습니다. 글꼴은 Noto Sans KR(OFL)을 번들했어요.</p>

<h2>개인정보</h2>
<p>로그인도 서버도 없습니다. 고른 선택·최고 기록은 브라우저의 localStorage에만 남고 밖으로 나가지 않아요. 도전장 링크에는 내가 고른 카테고리와 순위만 들어갑니다.</p>

<div class="cta-band">
  <div><b>이제 5문제 풀어 볼까요?</b><span>30초면 끝나요.</span></div>
  <a class="btn" href="index.html">테스트 시작</a>
</div>
</div></main>
"""
    out += foot(rel, snap)
    (DIST / path).write_text(out, encoding="utf-8")


def build_404(snap):
    out = head("페이지를 찾을 수 없어요 — AI 취향 싱크로율", "찾으시는 페이지가 없어요. 5문제 취향 테스트를 해 보세요.", "/", BASE_URL + "404.html", "home.jpg")
    out += """<main id="main"><div class="wrap not-found">
<h1 class="serif">이 페이지는 없어요</h1>
<p class="lead">주소가 바뀌었거나 없는 페이지일 수 있어요. 아래에서 이어 가세요.</p>
<div class="cta-row" style="justify-content:center">
<a class="btn btn-primary" href="/genrank-taste-syncro/">테스트 하러 가기</a>
<a class="btn" href="/genrank-taste-syncro/c/index.html">카테고리 보기</a>
</div>
</div></main>"""
    out += foot("/", snap)
    (DIST / "404.html").write_text(out, encoding="utf-8")


def make_icons():
    # favicon.svg
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
           '<rect width="64" height="64" rx="14" fill="#f2ecdf"/>'
           '<rect x="3" y="3" width="58" height="58" rx="12" fill="none" stroke="#191510" stroke-width="3"/>'
           '<circle cx="32" cy="32" r="21" fill="#d7431c"/>'
           '<text x="32" y="41" font-family="Noto Sans KR, Apple SD Gothic Neo, sans-serif" font-size="26" font-weight="900" text-anchor="middle" fill="#fff7ec">싱</text></svg>')
    (DIST / "favicon.svg").write_text(svg, encoding="utf-8")
    # apple-touch-icon.png
    img = Image.new("RGB", (180, 180), C["paper"])
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([4, 4, 175, 175], radius=36, outline=C["ink"], width=7)
    d.ellipse([28, 28, 152, 152], fill=C["accent"])
    f = ImageFont.truetype(FONT_SANS, 68)
    tw = d.textlength("싱", font=f)
    d.text((90 - tw / 2, 50), "싱", fill=C["accent_ink"], font=f)
    img.save(DIST / "apple-touch-icon.png", "PNG")


def main():
    global PROVISIONAL
    if not SNAP.exists():
        raise SystemExit("data/snapshot.json missing — run scripts/fetch_snapshot.py first")
    snap = json.loads(SNAP.read_text(encoding="utf-8"))
    PROVISIONAL = bool(snap.get("provisional"))

    if DIST.exists():
        shutil.rmtree(DIST)
    for d in ["c", "b", "q", "og", "assets", "assets/fonts", "data"]:
        (DIST / d).mkdir(parents=True, exist_ok=True)

    # static assets
    for f in (SITE / "assets").glob("*"):
        if f.is_file():
            shutil.copy2(f, DIST / "assets" / f.name)
    font_src = SITE / "fonts" if (SITE / "fonts").exists() else Path("/workspace/fonts")
    for f in font_src.glob("NotoSansKR-*.woff2"):
        shutil.copy2(f, DIST / "assets" / "fonts" / f.name)
    make_icons()

    published = set()
    # home
    draw_og(DIST / "og" / "home.jpg", f"GenRank.com {snap['edition']['week_start']} 측정 · 30초 취향 테스트",
            "AI 6곳이 가장 많이 말한 이름, 내 픽과 몇 % 통할까?",
            "8개 중 하나를 고르면 끝 · 5문제 · 로그인 없음", f"{snap['edition'].get('week_label')}주 · 출처: GenRank.com", big_size=76)
    build_home(snap, published)

    # categories
    q_to_cats = {}
    for c in snap["categories"]:
        for q in c.get("questions_list") or []:
            q_to_cats.setdefault(q["slug"], []).append((c["key"], c["name"]))
        build_category(snap, c, None, published)

    # brands (only those listed in our category rankings)
    for slug, b in snap["brands"].items():
        build_brand(snap, slug, b, published)

    # questions
    for slug, q in snap.get("questions", {}).items():
        build_question(snap, slug, q, q_to_cats.get(slug, []), published)

    build_category_index(snap, published)
    build_about(snap, published)
    build_404(snap)

    # snapshot json
    snap_out = dict(snap)
    (DIST / "data" / "snapshot.json").write_text(json.dumps(snap_out, ensure_ascii=False), encoding="utf-8")

    # robots + sitemap
    urls = sorted(p for p in published)
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    lastmod = snap.get("generated_at", "")[:10]
    for p in urls:
        if p in ("index.html",):
            loc = BASE_URL
        elif p.endswith("index.html"):
            loc = BASE_URL + p[:-len("index.html")]
        else:
            loc = BASE_URL + p
        sm.append(f"<url><loc>{html.escape(loc)}</loc><lastmod>{lastmod}</lastmod></url>")
    sm.append("</urlset>")
    (DIST / "sitemap.xml").write_text("\n".join(sm), encoding="utf-8")
    if PROVISIONAL:
        (DIST / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    else:
        (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {BASE_URL}sitemap.xml\n", encoding="utf-8")
    (DIST / ".nojekyll").write_text("", encoding="utf-8")

    # report
    print(json.dumps({
        "dist": str(DIST), "pages": len(published),
        "categories": len(snap["categories"]), "brands": len(snap["brands"]),
        "questions": len(snap.get("questions", {})),
        "og_images": len(list((DIST / "og").glob("*"))),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
