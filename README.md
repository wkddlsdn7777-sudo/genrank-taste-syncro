# AI 취향 싱크로율

**GenRank.com 개발 트랙 공모전 2027 출품작** — 8개 중 마음에 드는 이름 하나를 고르면, AI 6곳이 이번 주 그 카테고리에서 **가장 많이 말한 이름(1위)**과 내 픽이 얼마나 통하는지 알려 주는 30초 취향 테스트 게임입니다.

- 라이브: https://wkddlsdn7777-sudo.github.io/genrank-taste-syncro/
- 데이터: **GenRank.com API v2** (한국어 지수 `language=ko`) 응답을 저장한 주간 스냅샷. 화면의 모든 수치는 API 응답 그대로입니다.
- 출처 표기: 화면 곳곳과 공유 카드에 `출처: GenRank.com`. 데이터를 보여 주는 곳마다 GenRank.com 원본 페이지(카테고리 · 이름 · 질문)로 가는 링크가 있습니다.

## 무엇을 하는 게임인가

1. 첫 화면에서 **시작하기 — 5문제**를 누릅니다. (로그인 없음)
2. 카테고리 하나에 이름 8개가 나옵니다. **마음에 드는 것 하나**를 고릅니다.
3. 정답은 *AI 서비스 6곳이 이번 주 그 카테고리 답변에서 가장 많이 말한 이름*. 내가 고른 이름의 순위로 점수가 매겨집니다(1위 100 → 2위 86 → … → 8위 0).
4. 5문제를 풀면 **싱크로율(%)**과 한 줄 별명이 나옵니다.
5. 결과 카드(PNG)로 저장하거나, 고른 카테고리·순위만 담은 **도전장 링크**(`?g=`)를 복사해 친구에게 보낼 수 있습니다. 링크를 받은 사람은 같은 문제로 도전합니다.

- 카테고리 5개는 매번 새로 뽑고 보기 순서도 섞습니다. 같은 카테고리・같은 선택은 다시 나오지 않습니다.
- 결과·최고 기록은 브라우저 localStorage에만 남습니다. 서버도 계정도 없습니다.

## 왜 GenRank.com 데이터인가

- **답은 이미 6곳에 물어봤습니다.** GenRank.com은 ChatGPT · 네이버 AI 브리핑 · 네이버 AI탭 · Claude · Gemini · 구글 AI 개요에 매주 같은 질문을 하고 답변에 나온 이름을 세어 순위를 냅니다. 이 데이터가 없으면 게임의 정답과 점수가 성립하지 않습니다.
- **GenRank.com 순위는 품질·판매 순위가 아닙니다.** AI 답변에 이름이 얼마나 자주, 앞에 나왔는지를 뜻합니다. 사이트 문구와 공유 카드에 이 뜻을 고정해 적었습니다.
- **매주 판이 바뀝니다.** 한국 지수는 매주 일요일 새 에디션이 나오고, 새 측정이 완료되면 스냅샷을 다시 받아 갱신합니다. 화면에는 데이터의 측정 주(`2026-52주 · 2026-12-20 에디션` 등)를 수치 옆에 붙입니다.

## 사이트 구성 (정적 생성)

| 주소 | 내용 |
| --- | --- |
| `/` | 5문제 취향 테스트 게임 · 이번 주 1위 엿보기 · 만든 이유 |
| `/c/` | 카테고리별 AI 1위 목록 (검색 필터) |
| `/c/{key}.html` | 카테고리 페이지 — 1위, 상위 10개 순위·점수·전주 변화, 질문, 주차별 흐름, GenRank.com 원본 링크 |
| `/b/{slug}.html` | 이름(브랜드) 페이지 — 순위에 오른 카테고리와 점수, GenRank.com 이름 페이지 링크 |
| `/q/{slug}.html` | 질문 페이지 — AI 답변에 나온 이름 순서, GenRank.com 질문 페이지 링크 |
| `/about.html` | 만든 방식, 싱크로율 계산식, 쓴 API 경로, 출처·규칙, AI 활용 범위 |
| `/data/snapshot.json` | API 응답을 정리해 공개한 스냅샷 (출처 표기 · 링크 포함) |
| `/og/*.jpg` | 페이지마다 다른 공유 그림(og:image) |

각 페이지는 정적 HTML에 내용이 들어 있고(서버 렌더링), 페이지마다 고유 `title` · `meta description` · `og:image` · `canonical`이 있습니다. `robots.txt`는 전체 허용, `sitemap.xml`로 모든 페이지를 안내합니다.

## 쓴 GenRank.com API 경로 (API v2, base `https://www.genrank.com/api/v2`)

모든 호출에 `language=ko`, 헤더 `Authorization: Bearer $GENRANK_API_KEY`:

| 경로 | 쓰임 |
| --- | --- |
| `GET /models?language=ko` | 측정 패널 6곳과 가중치 |
| `GET /runs?language=ko&weeks=6` | 완료된 최신 에디션 주차(`week_start`) 확인 |
| `GET /categories?language=ko` | 전체 카테고리 트리 · 질문/브랜드 수 · 상위 3개 |
| `GET /categories/{key}/rankings?language=ko&limit=10` | 카테고리별 이번 주 순위 10개 (점수, 전주 순위) |
| `GET /categories/{key}/questions?language=ko&limit=8` | 카테고리가 묻는 질문 |
| `GET /categories/{key}/history?language=ko&weeks=6&top=5` | 최근 주차 순위 흐름 |
| `GET /questions/{slug}/results?language=ko` | 질문별 AI 답변에 나온 이름 순서 |

### 스냅샷 갱신 방법

```bash
export GENRANK_API_KEY=grk_…        # 저장소나 파일에 쓰지 않습니다
python3 scripts/fetch_snapshot.py index
python3 scripts/fetch_snapshot.py categories --keys-file data/keys.txt --top 10 --questions 8 --history 6
python3 scripts/fetch_snapshot.py questions --slugs-file data/qslugs.txt
python3 scripts/fetch_snapshot.py assemble
python3 scripts/build_site.py       # dist/ 생성
```

또는 한 번에: `python3 scripts/fetch_snapshot.py all --keys-file data/keys.txt`

- 응답은 `data/raw/`에 ETag와 함께 캐시되고(`If-None-Match`로 304 재사용), `X-RateLimit-*`・`X-Quota-*` 헤더를 읽어 호출 간격을 스스로 조절합니다. 429가 오면 `Retry-After`만큼 기다립니다.
- 키는 환경변수 `GENRANK_API_KEY`로만 읽습니다. 키가 없으면 스크립트가 즉시 멈춥니다. `data/raw/`, `data/stage/`, `data/etag.json`은 `.gitignore` 대상입니다.
- 이번 스냅샷: `data/snapshot.json` (생성 시각·에디션·방법론·모델 가중치 포함).

### 로컬에서 보기

```bash
python3 -m http.server -d dist 8000     # http://localhost:8000
```

정적 파일이라 빌드는 `scripts/build_site.py` 하나면 됩니다.

## 저장소 구조

```
README.md · .gitignore · LICENSE
scripts/genrank_client.py    API v2 클라이언트 (키는 env로만, 캐시·레이트리밋)
scripts/fetch_snapshot.py    스냅샷 생성 (index / categories / questions / assemble)
scripts/build_site.py        정적 사이트 생성기 (HTML·OG 이미지·sitemap)
scripts/deploy.py            docs/ 갱신 · GitHub Pages 배포
site/assets/style.css        디자인 (모바일 우선)
site/assets/main.js          게임 로직 (의존성 없음, 바닐라 JS)
site/fonts/NotoSansKR-*.woff2  번들 글꼴 (Noto Sans KR, OFL)
data/snapshot.json           공개 스냅샷 (API 응답 정리)
docs/                        GitHub Pages 배포본 (build_site.py 출력)
```

## API 키와 안정성

- API 키는 저장소·화면·스냅샷 어디에도 없습니다. 키를 쓰는 건 빌드 스크립트뿐이고 환경변수로만 읽습니다.
- 배포 전 `scripts/deploy.py`가 저장소 전체에서 `grk_` 형태의 문자열을 검색해 있으면 배포를 멈춥니다.
- API가 실패하면(빈 결과·오류·시간 초과) 스크립트가 원인과 상태 코드를 출력하고 멈춥니다. 사이트에는 API 호출이 없어, 데이터가 없을 때는 “데이터를 불러오지 못했어요” 문구를 화면에 보여 줍니다.
- 접근성: 키보드 포커스 링, `aria-live`, `prefers-reduced-motion` 지원.

## 규칙 준수

- 화면 · og 이미지 · 공유 카드 · README에 **출처: GenRank.com** 표기.
- GenRank.com 순위를 품질/판매 순위처럼 말하지 않습니다.
- 지수를 통째로 다시 배포하지 않습니다. API 응답을 저장한 스냅샷에서 게임과 페이지에 필요한 범위만 보여 주고, 원본 GenRank.com 페이지로 연결합니다.
- GenRank.com 이용약관 3조(데이터 라이선스)와 API 문서의 출처 표기 조건을 따릅니다.

## AI 도구를 쓴 범위

- 기획 정리, 코드 작성(HTML/CSS/JS, Python 스크립트), 문안 다듬기에 AI 코딩 도구(Claude)를 썼습니다.
- 화면의 수치·순위·질문·이름은 100% GenRank.com API v2 응답에서 온 것이며, 지어낸 데이터는 없습니다.
- 글꼴: Noto Sans KR (SIL Open Font License 1.1) 번들.

## 만든 사람

장인우 (@janginu5) — GenRank.com 온라인 공모전 2027 개발 트랙 출품.
