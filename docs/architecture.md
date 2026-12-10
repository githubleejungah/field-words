# 아키텍처 (Architecture: 시스템을 이루는 부분과 그 연결)

- 작성일: 2026-11-16 (main `9e08101` 기준 코드를 읽고 씀)
- 결정의 이유는 ADR에 있다. 이 문서는 "지금 어떻게 생겼나"만 적는다.
  - [ADR-0001](adr/0001-정적-사이트와-관리자-파이프라인.md) 정적 사이트 + 관리자 파이프라인
  - [ADR-0003](adr/0003-음성은-브라우저-내장-음성.md) 음성은 브라우저 내장 음성
  - [ADR-0004](adr/0004-운영-자동화는-점검과-제안까지.md) 운영 자동화는 점검과 제안까지
  - [ADR-0006](adr/0006-게임은-별도-저장소-배포-때-합침.md) 게임은 별도 저장소를 정본으로 두고 배포할 때 `/game/`으로 합친다 (요구 [requirements-game.md](requirements-game.md))
  - [ADR-0011](adr/0011-학습-경로는-glossary-안-paths.md) 학습 경로는 glossary.json 안 `paths[]`, 진행은 브라우저에서 계산 (2026-12-09 사용자 승인)
- 데이터의 주인과 정본은 [data-model.md](data-model.md), 기능별 순서는 [flows.md](flows.md)에 있다.

## 1. 한 줄 요약

**관리자 PC가 용어 데이터(`glossary.json`)를 만들고, GitHub가 검사 후 정적 사이트로 배포하고, 수강생 브라우저가 그 파일을 읽어 혼자 동작한다.** 서버(Server: 요청을 받아 처리하는 컴퓨터 프로그램)와 로그인은 없다.

## 2. 구성도

```mermaid
flowchart LR
  subgraph PC["관리자 PC (Git 밖 파일 포함)"]
    W["주간 예약 작업<br/>field-words-weekly<br/>(Claude 앱, 저장소 밖)"]
    C["pipeline/candidates/<br/>승인 전 후보 (Git 밖)"]
    R["pipeline/reports/<br/>점검·제안 보고서 (Git 밖)"]
    P["pipeline/*.py<br/>seedlib · validate · promote<br/>preview · check_all · content_lint"]
    S["schema/<br/>glossary.schema.json"]
    G["site/data/glossary.json<br/>(용어 정본)"]
  end
  subgraph GH["GitHub"]
    M["main 브랜치"]
    GR["게임 저장소 field-words-3d-lab<br/>main (게임 정본)"]
    A["GitHub Actions<br/>pages.yml<br/>check → deploy<br/>(push · 매일 06:00 · 손으로)"]
    PG["GitHub Pages<br/>site/ + game/"]
  end
  subgraph BR["수강생 브라우저"]
    H["index.html"]
    RV["js/review.js<br/>학습 기록 규칙"]
    AP["js/app.js<br/>화면"]
    LS[("localStorage<br/>fw:v1:*")]
    SP["Web Speech API<br/>(브라우저 내장 음성)"]
  end
  MAIL["사용자 메일 앱<br/>(의견 보내기)"]
  GAME["코드 가려 보기 게임<br/>game/ (같은 주소 아래)"]
  JSD["jsDelivr<br/>파이썬 실행기 Pyodide<br/>(동의한 뒤에만)"]

  W --> C
  W --> R
  P -- "check_all 실행" --> R
  C -- "사람 승인 후 promote.py" --> G
  S -- "validate.py가 검사" --> G
  G -- "git push (사람)" --> M
  M --> A --> PG
  GR -- "배포할 때 받아 검사 후 game/에 넣음" --> A
  PG -- "HTTP로 파일 내려받기" --> H
  H --> RV
  H --> AP
  AP -- "fetch glossary.json · ko.json" --> PG
  AP --> RV --> LS
  AP --> SP
  AP -- "mailto: 링크" --> MAIL
  AP -- "오늘 카드 게임 강조 카드 · 내 기록 카드 · 마침 화면 버튼 · 맨 아래 링크 game/" --> GAME
  GAME -. "glossary.json 읽기만" .-> PG
  GAME -. "Web Worker 안에서만" .-> JSD
```

GitHub에서 이 그림이 바로 보인다. Mermaid(글로 그림을 그리는 문법)로 그렸다.

## 3. 구성요소 역할

### 3-1. 관리자 파이프라인 (`pipeline/`, `schema/`) — 관리자 PC에서만 실행

| 구성요소 | 역할 | 입력 → 출력 |
|---|---|---|
| `schema/glossary.schema.json` | `glossary.json`의 모양 규칙. JSON Schema(JSON 모양 검사 규칙) | — |
| `pipeline/validate.py` | 스키마 검사 + 참조 무결성(가리키는 대상이 실제로 있는지) 검사 | glossary.json → 오류·경고 |
| `pipeline/seedlib.py` | 용어 묶음을 glossary.json에 기존 모양 그대로 덧붙인다. 이미 있는 id는 덮어쓰지 않고 멈춘다 | 묶음(TERMS, PAIRS) → glossary.json |
| `pipeline/seeds/*.py` | 이미 넣은 용어 묶음의 기록. `batch_*`는 추가, `update_*`는 수정 | — |
| `pipeline/promote.py` | 승인한 후보 묶음(용어 `TERMS` · 혼동 쌍 `PAIRS` · AI 답 검수 `AI_CHECKS`)을 넣고 검사한다. 넣기 전에 새 카드에 품질 검사(`content_lint.py`)를 돌려 오류가 있으면 멈춘다. AI 답 검수는 넣을 때 `recheck_at`을 계산한다. 오류면 원래대로 되돌린다. 성공하면 후보 파일을 `seeds/`로 옮긴다. 커밋은 하지 않는다 | candidates/*.py → glossary.json |
| `pipeline/content_lint.py` | 콘텐츠 품질 검사(lint). 카드가 작성 가이드 10절 규칙(금지어 · 예문 상황 · 용어 포함 · 합니다체 · 면접 답 길이 · 빈 칸 · 연결 · 약어 풀이 · 이름 겹침 · 공식 출처)을 지키는지 본다 (ADR-0010). 이름 겹침(Q9, 2026-12-09)은 다른 카드 목록과 견준다. 공식 출처(Q10, 2026-12-10)는 태그 palantir 카드에 공식 문서 링크가 있는지 본다 | 카드 → 규칙별 오류 · 경고 |
| `pipeline/preview.py` | 후보 묶음을 사람이 읽기 쉬운 `.md`로 만든다 | candidates/*.py → `*_미리보기.md` |
| `pipeline/check_all.py` | 종합 점검 11가지(데이터, 규칙 시험, 비밀 값, 개인정보, 금지 파일, 캐시 버전, 외부 파일, 의존성, 내용 보강, **다시 확인할 AI 답 검수 문제**, 콘텐츠 품질) | 저장소 → `reports/점검_날짜.md` |
| `pipeline/recheck.py` | AI 답 검수 문제 "다시 확인함"(`--ok`: 확인일 = 오늘, 다시 확인할 날 다시 계산) · "내리기"(`--retire`: `retired_at` = 오늘). 커밋하지 않는다 | 문제 id → glossary.json |
| 주간 예약 작업 `field-words-weekly` | Claude 앱의 예약 작업. 점검·수정 제안·새 용어 후보를 만든다. `site/`를 고치지 않고 커밋·배포하지 않는다 | → candidates/, reports/ |

- 주간 예약 작업의 설정은 저장소 안에 없다. 지침은 [운영_자동화.md](운영_자동화.md)에 있다. 실제 예약 설정과 지침이 같은지는 **확인 필요**.
- 그림은 `site/visuals/`에 SVG로 둔다. 첫 그림 `polling-vs-webhook.svg`(2026-12-07)는 Mermaid 변환 대신 직접 그렸다(ADR-0002 2순위, `format: "svg"`). mermaid-cli는 크로미엄을 함께 받아야 해서 쓰지 않았다. 앞으로 Mermaid로 그리면 원본 `.mmd`를 `pipeline/visuals/`에 둔다.
- 화면: 혼동 쌍에 `visual`이 있으면 `site/js/app.js`의 `pairVisual()`이 카드의 "헷갈리기 쉬운 짝" 칸과 퀴즈 결과 상자(짝을 골랐을 때)의 차이 설명 아래에 `<img>`로 띄운다(2026-12-07). 용어 자체의 `visual`은 아직 화면에 띄우지 않는다.

### 3-2. 배포 (`.github/workflows/pages.yml`)

| 단계 | 하는 일 |
|---|---|
| 언제 | `main`에 push할 때, 매일 한국 06:00(UTC 21:00, `schedule`), GitHub 화면에서 손으로 실행할 때 (AC-104) |
| check ① 필드워드 | `validate.py` → 파이프라인 시험(`python -m unittest`, AI 답 검수 · 콘텐츠 품질 검사) → `node --test tests/review.test.js` → `node --check`로 `app.js`·`review.js` 문법 검사 |
| check ② 게임 받기 | 게임 저장소 `githubleejungah/field-words-3d-lab`의 `main` 최신 커밋을 `game-src/`에 받는다(공개 저장소라 비밀 키 없음, 지난 기록 전체 — 공개 점검이 지난 커밋도 본다) (AC-102) |
| check ③ 게임 검사 | `game-src/` 안에서 게임 검사 4가지: `check_public.mjs --no-report` → `check_problems.mjs --glossary ../site/data/glossary.json` → `node --test tests/` → `site/js/*.js` 문법 검사 (AC-103) |
| check ④ 합치기 | `site/`를 `_site/`로 복사하고 `game-src/site/`를 `_site/game/`에 넣어 배포용 묶음(artifact)으로 올린다. 필드워드 저장소에는 아무것도 커밋하지 않는다 (AC-101 · AC-105) |
| deploy | check가 통과해야만 실행. check가 올려 둔 묶음을 GitHub Pages에 배포만 한다 |
| 실패하면 | ①~④ 중 하나라도 실패하면 deploy는 돌지 않는다. 지난 사이트(게임 포함)가 그대로 남는다. GitHub가 실패 알림 메일을 보낸다 (AC-110) |

- 게임 코드의 정본은 게임 저장소다(ADR-0006). 게임을 고치려면 게임 저장소를 고친다. 게임만 고친 날은 다음 날 06:00 배포에 들어간다. 급하면 손으로 실행한다.
- 게임 저장소의 따로 된 Pages(`/field-words-3d-lab/`)는 2026-11-26에 껐다(AC-109). 게임 저장소의 `pages.yml`은 남아 있지만 손으로 실행해도 배포할 곳이 없어 실패한다. 게임 공개 주소는 `/field-words/game/` 하나다.
- GitHub는 저장소에 60일 동안 활동이 없으면 예약 실행(`schedule`)을 멈춘다. 그때는 Actions 화면에서 다시 켠다.
- 올리기(check)와 배포(deploy)를 다른 작업으로 나눈 이유: 같은 작업에서 연달아 하면 배포가 방금 올린 묶음을 못 찾는 일이 생겼다(2026-11-24).
- `pipeline/`, `docs/`, `schema/`는 배포되지 않는다. 공개 사이트에는 API 키(Key: 유료 서비스용 비밀 열쇠)가 들어갈 자리가 없다.
- `check_all.py`의 11가지 중 Actions가 돌리는 것은 데이터 검사와 규칙 시험(콘텐츠 품질 검사 시험 포함)뿐이다. 공개 카드 전체 품질 검사는 관리자 PC에서만 돈다. 비밀 값·개인정보 검사는 관리자 PC에서만 돈다.
- 공개 주소는 README에 "[공개 후 채우기]"로 남아 있다. 실제 Pages 주소는 **확인 필요**.

### 3-3. 공개 사이트 (`site/`) — 수강생 브라우저에서 실행

| 파일 | 역할 |
|---|---|
| `index.html` | 뼈대. 맨 위 막대·본문·바닥글 자리만 있다. `review.js`를 먼저, `app.js`를 나중에 부른다. `?v=` 값으로 캐시 버스팅(Cache Busting: 브라우저가 옛 파일을 쓰지 않게 하는 장치) |
| `js/review.js` | 학습 기록과 복습 규칙. 화면이 없다. 전역 `Review`로 공개된다. Node.js 시험에서도 `require()`로 쓴다. AI 답 검수도 여기서 고른다(`planCheck`) · 기록한다(`recordCheck`). 분류 · 상자 규칙은 용어와 같은 함수를 쓴다 |
| `js/app.js` | 화면 전부. 해시 라우팅(Hash Routing: 주소의 `#` 뒤 값으로 화면을 고르는 방식), 검색, 카드, 오늘의 학습, 듣기, 의견, 내 기록 |
| `css/style.css` | 디자인. 혼동 쌍 색 토큰(A 베이지, B 세이지)이 여기 있다 (ADR-0002) |
| `data/glossary.json` | 용어·혼동 쌍 데이터. 관리자 파이프라인과 사이트를 잇는 **유일한 연결 고리** |
| `i18n/ko.json` | 화면 문구. i18n(Internationalization: 여러 언어 지원). 지금은 한국어만 |

`app.js` 안의 화면(주소)은 다음과 같다. 파일 맨 위 주석은 "화면 3개"라고 적혀 있지만 실제는 아래 6개다.

| 주소 | 함수 | 화면 |
|---|---|---|
| `#/` | `renderList` | 목록 · 검색 · 단계 고르기 · 오늘의 학습 진입 |
| `#/term/<id>` | `renderTerm` | 용어 카드. 👀 보기 / 🚶 이동 중 / 🗣 말하기 모드 |
| `#/study` | `renderStudy` → `renderWrap` → `renderStudyDone` | 오늘의 학습 → 오늘의 마무리 → 마침. 하루 1개 AI 답 검수 문제가 3장째 다음에 끼어든다 |
| `#/check/<id>` | `renderCheck` | AI 답 검수 한 문제 (용어 카드의 "AI가 자주 틀리는 것" 링크로 연다) |
| `#/progress` | `renderProgress` | 📈 내 기록 (잔디, 성장 그래프, 백업) |
| `#/path` | `renderPath` | 학습 경로 (마디 막대, 켜기와 끄기, 마디 고르기. 2026-12-10) |
| `#/feedback/<id?>` | `renderFeedback` | 의견 보내기 |
| `#/about` | `renderAbout` | 정보 · 강조 표시 고르기 · 음성 정보 |

### 3-5. 학습 경로 (2026-12-09 사용자 승인, 2026-12-10 코드)

요구는 [requirements.md](requirements.md) "요구: FDE 입문 경로". 새 파일이나 외부 라이브러리는 없고, 아래 자리에 기능을 더한다.

| 구성요소 | 더할 역할 | 요구 |
|---|---|---|
| `site/data/glossary.json` | `paths[]` 1개 경로(FDE 입문), 마디 4개 | AC-201, AC-202 |
| `schema/glossary.schema.json` | `paths[]` 모양 규칙, 마디당 `terms` 최대 20개. 스키마 1.3 | AC-202 |
| `pipeline/validate.py` | 경로가 없는 용어를 가리키면 오류, 대체된 용어면 경고 | AC-203 |
| `pipeline/promote.py`, `preview.py`, `seedlib.py` | 후보 파일의 `PATHS`를 미리보기로 보여 주고, 승인 뒤 넣는다(`seedlib.add_paths`). 경로는 파일 맨 끝(`ai_checks` 뒤)에 두고, `aicheck.py`와 `seedlib.add`는 그 꼬리를 지킨다 | AC-219 |
| `pipeline/content_lint.py` | 태그 `palantir` 카드에 공식 출처 링크 1개 이상 (규칙 Q10) | AC-220 |
| `site/js/review.js` | 경로 상태 읽기와 쓰기(`getPath`, `setPath`), 마디별 진행 계산(`pathProgress`), 새 카드 순서 만들기(`pathOrder`). `plan`은 새 카드 순서만 받아 쓰고 복습 규칙은 그대로다 | AC-206~AC-215, AC-218 |
| `site/js/app.js` | 새 화면 `#/path`(`renderPath`): 마디 막대 4개, 본 비율과 장기 기억 비율, 켜기와 끄기, 마디 고르기. 목록 화면에 경로 입구 1줄(`pathLink`). 오늘의 학습은 `studyTerms()`(경로 순서)를 `Review.plan`에 넘긴다. 용어 카드에 "더 알아보기"(`learn_more`) 칸 | AC-206, AC-208, AC-213 |
| `site/i18n/ko.json` | 경로 화면 문구(`path.*`) | |
| `tests/review.test.js` | 경로 규칙 시험(가짜 저장소, 가짜 날짜) | AC-209~AC-212, AC-214 |

- 경로 상태는 `fw:v1:path` 한 값뿐이다. 외부로 보내는 요청은 없다(AC-216). 백업 파일에는 `fw:` 묶음으로 자동으로 들어간다(AC-217).
- 화면(`app.js`)은 경로 상태를 직접 쓰지 않고 `Review.setPath`를 부른다(4-3절 경계 그대로).
- 주소 표에 `#/path` | `renderPath` | 학습 경로 화면이 더해진다.

### 3-4. 브라우저 기능 (외부 라이브러리 없음)

| 기능 | 쓰는 곳 |
|---|---|
| `fetch` | glossary.json, ko.json 불러오기 (`cache: "no-cache"`) |
| `localStorage` | 학습 기록. 못 쓰는 환경이면 메모리에 둔다(새로고침하면 사라짐) |
| Web Speech API `speechSynthesis` | 듣기, 이동 중 모드. 기기에서 가장 좋은 음성을 고른다 |
| Wake Lock API | 이동 중 모드에서 화면 켜 두기 |
| Media Session API | 잠금 화면에서 재생·다음·이전 |
| `mailto:` | 의견 보내기. Web3Forms(무료 양식 전송 서비스) 키가 비어 있어 지금은 메일 앱을 연다 |
| Blob 다운로드 · 파일 선택 | 학습 기록 백업 파일 저장·가져오기 |

## 4. 호출 흐름

### 4-1. 사이트가 열릴 때

```mermaid
sequenceDiagram
  participant B as 브라우저
  participant P as GitHub Pages
  participant A as app.js
  participant R as review.js
  participant L as localStorage
  B->>P: index.html, style.css, review.js, app.js 요청
  B->>R: review.js 실행 (전역 Review 준비)
  B->>A: app.js 실행
  A->>P: fetch data/glossary.json, i18n/ko.json (동시에)
  A->>A: replaced_by 있는 용어는 목록에서 뺌
  A->>R: Review.ensureLog(모든 id)
  R->>L: fw:v1:log_built 가 없으면 용어별 이력으로 일지를 한 번 되살림
  A->>A: 앱 안 브라우저 안내, 강조 스타일 적용
  A->>A: hashchange 연결 → route()
```

- 불러오기에 실패하면 "데이터를 불러오지 못했어요" 문구를 보여 준다.

### 4-2. 화면이 바뀔 때 (`route()`)

1. 읽던 음성을 멈추고, 타이머를 끈다.
2. 주소(`location.hash`)를 보고 화면 함수 하나를 부른다.
3. 화면 함수는 `#app` 안을 통째로 다시 그린다(`replaceChildren`).

### 4-3. 화면과 규칙의 경계

- 화면(`app.js`)은 학습 기록을 직접 쓰지 않는다. `Review.record`, `Review.practice`, `Review.setSettings` 등을 부른다.
- 예외: 첫 안내를 봤는지(`fw:v1:notice_seen`)만 `app.js`가 직접 `localStorage`에 쓴다.
- 규칙을 바꾸면 `node --test tests/review.test.js`로 시험한다. 시험은 가짜 저장소(`useStore`)와 가짜 날짜(`useClock`)를 끼워 넣는다.

## 5. 보안 경계

| 경계 | 지키는 방법 |
|---|---|
| API 키 | 공개 사이트에 없다. 키는 `.env`에만 둔다(`.gitignore`). 지금 파이프라인 코드는 `.env`를 읽지 않는다 |
| 승인 전 데이터 | `pipeline/candidates/`, `pipeline/reports/`, `pipeline/inbox/`는 `.gitignore` |
| 개인정보 | 로그인 없음. 학습 기록은 브라우저 밖으로 나가지 않는다. 공개 파일의 전화번호·주민번호 모양은 `check_all.py`가 찾는다 |
| 다른 기획 자료 | `research/`는 저장소 밖. `.gitignore`에 남겨 두고 `check_all.py`가 Git에 있는지 검사 |
| 외부 스크립트 | 외부 서버 스크립트를 불러오지 않는다. `check_all.py`가 검사 |
| 게임 | 게임은 `/field-words/game/`에 함께 배포된다(ADR-0006). 필드워드 화면은 게임 코드를 불러오지 않고 맨 아래 링크 1개만 있다. 게임은 `glossary.json`을 읽기만 한다. 외부 스크립트 예외는 `/game/` 아래 파이썬 실행기(jsDelivr, 버전 고정, 동의한 뒤, Web Worker 안) 1개뿐이고, 필드워드 화면은 계속 0개다(AC-107). Web Worker는 localStorage에 접근하지 못한다. 게임 기록(`cm:v1:*`)과 필드워드 기록(`fw:v1:*`)은 주소 경로가 달라도 같은 출처(origin: 주소의 앞부분 `https://githubleejungah.github.io`)라 한 localStorage에 같이 있다. 접두어로 나눈다 |
| 검색 노출 | `index.html`의 `noindex, nofollow`. 넓게 공개할 때 지운다 |
