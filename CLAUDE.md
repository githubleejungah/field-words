# 필드워드 (Field Words)

예문으로 익히는 FDE 실무 용어 학습 앱. FDE 강의 수강생과 함께 쓴다.

- 앱 이름: **필드워드 (Field Words)**. 2026-11-10 변경. 이전 이름 "현장어"는 한글만 쓰면 어색하다는 사용자 판단으로 바꿨다. 옛 문서에 "현장어"가 남아 있으면 같은 앱이다.

## 먼저 읽을 문서
0. `docs/requirements.md` 6절 "이어서 하기" — **진행 중인 새 기능(AI 답 검수)의 현재 단계와 다음 할 일. 작업을 이어받으면 이것부터 본다.**
   - FDE 입문 경로(학습 경로, 2026-12-09 설계 승인, 2026-12-10 코드와 경로 데이터)는 같은 문서 맨 아래 P6 "이어서 하기"를 본다.
1. `docs/Must_기능_목록.md` — **지금 만들 기능 한 장 요약. 가장 먼저 본다.**
2. `fde-glossary/MVP_범위.md` — 범위, 데이터 모델, 일정의 배경. **맨 위 "범위 변경 v3" → "v2" → 본문 순서로 우선한다.**
3. `docs/data-model.md` + `schema/glossary.schema.json` — 정본 표(데이터·정본·주인·사본)와 glossary.json 구조
3-1. `docs/architecture.md` — 구성도·구성요소 역할·호출 흐름. `docs/flows.md` — 기능별 순서도
4. `docs/콘텐츠_작성_가이드.md` — 용어·예문·발음·단계·등급을 쓰는 기준 (LLM 프롬프트의 기준)
5. `docs/adr/` — 구조 결정 (0001 정적 사이트, 0002 용어 그림과 색, 0003 음성은 브라우저 내장 음성, 0004 운영 자동화는 점검과 제안까지, 0005 예문 상황에 "현장에선" 추가, 0006 게임은 별도 저장소, 0007 용어 후보는 candidates 한 곳에, 0008 현장에선은 일반 현업 장면 — 예문에 개인 강의·실습 이름 금지, 0009 강의 출처는 화면에서 숨김, 0010 콘텐츠 품질은 본보기 카드와 자동 검사로, 0011 학습 경로는 glossary 안 paths[])
5-2. `pipeline/candidates/00_후보_목록.md` — 앱에 넣을 용어 후보 한 장 목록(Git 밖). **용어 후보는 이 폴더 한 곳에만 모은다(ADR-0007).** GitHub `field-words-inbox`는 2026-11-27부터 쓰지 않는다.
5-1. `docs/운영_자동화.md` — 매주 자동 점검·후보 작성 흐름. 사용자가 "주간 보고 보여 줘"라고 하면 `pipeline/reports/`의 최신 주간보고를 읽고 요약한다.
6. `docs/learning/00_개념_지도.md` — 사용자가 배울 개념 7가지와 순서
7. `docs/공개_체크리스트.md` — 수강생 공개 직전에 확인

## 확정된 결정
- 구조: **관리자 파이프라인(로컬, Python + LLM) + 공개용 정적 사이트(HTML·CSS·JS)**. Streamlit은 쓰지 않는다.
- 둘을 잇는 것은 `glossary.json` 하나뿐이다.
- 복습 기록은 각 브라우저의 localStorage에 둔다. 로그인 없음.
- 배포: GitHub Pages + GitHub Actions. Azure는 쓰지 않는다(크레딧 2026-12-02 만료, 강의는 12-04까지).
- 혼동 쌍은 glossary.json의 `confusable_pairs`에 한 번만 적는다(용어별 `confusable_with`는 사이트가 계산). Claude가 객관적 기준 + 이중 검사로 정한다. 그 밖의 용어·예문·그림은 사람이 승인한 뒤 공개한다.
- 용어 그림: Mermaid(1순위)와 직접 SVG + Lucide/Tabler 아이콘(2순위). 비용·저작권 문제가 있는 방법(AI 이미지, unDraw, 남의 화면 캡처)은 쓰지 않는다. ADR-0002.
- 혼동 쌍 색: A쪽 `#f2e9e4`(베이지), B쪽 `#a7c4b5`(세이지) + 진한 테두리 + 아이콘. CSS 디자인 토큰으로만 관리하고 데이터에는 넣지 않는다.
- 광고: 지금은 자리만 설계한다. 학습 도중(카드·퀴즈·음성 흐름) 광고 금지, 걷기 모드는 소리 없는 광고만, 보상형 광고는 쓰지 않는다. 실제 탑재 때 ADR을 새로 쓴다.
- 기획 과정, 화면, 그림 자체도 학습 재료다. 그 과정에서 나온 용어는 시드 데이터 후보로 모은다.
- 학습 모드: 보기·듣기·쓰기·말하기를 출력/입력별로 따로 고른다. 말하기는 기본 꺼짐.
- 체크는 카드 하나당 **판단 1번 + 확인 1번**(확신도 → 확인 문제). "몰라요"는 1번으로 끝. 2026-11-10 A안 승인 (`docs/설계_체크화면.md`). 쓰기·말하기는 선택.
- `site/js/*.js`나 `site/css/style.css`를 고치면 `site/index.html`의 `?v=` 값을 올린다(캐시 버스팅). 안 올리면 사용자가 옛 화면을 본다.
- 날짜별 학습 일지(`fw:v1:log`)는 지우지 않는다. 성장 대시보드(내 기록)의 근거다. 기록은 브라우저에만 있으니 백업(파일 저장·가져오기)을 안내한다.
- 학습 기록 규칙은 `site/js/review.js`(화면 없음)에, 화면은 `site/js/app.js`에 둔다. 규칙을 바꾸면 `node --test tests/review.test.js`로 시험한다.
- 유튜브 영상은 Phase 3(강의 후). 구글 플레이는 PWA 이후 검토.
- 설계 문서 6종(README · CLAUDE.md · architecture · data-model · flows · ADR)을 유지한다. 목록은 README "문서 목록". 구조·데이터·흐름을 바꾸면 **같은 커밋에서** 해당 문서도 고친다. ADR은 고치지 않고 새 ADR로 대체한다.

## 자주 쓰는 명령
```bash
python -m http.server 8000 --directory site            # 사이트 띄우기 → http://localhost:8000
python pipeline/check_all.py                            # 종합 점검 11가지 (보고서는 pipeline/reports/, Git 밖)
python pipeline/validate.py                             # 데이터 검사만 (스키마 + 참조)
python pipeline/content_lint.py [id ...]               # 콘텐츠 품질 검사 (가이드 10절, 새 카드는 promote가 자동으로)
node --test tests/review.test.js                        # 학습 기록 규칙 시험
python pipeline/preview.py pipeline/candidates/<파일>.py           # 후보 미리보기 .md
python pipeline/promote.py pipeline/candidates/<파일>.py --dry-run # 넣어 보기만 (원본 그대로)
python pipeline/promote.py pipeline/candidates/<파일>.py           # 승인 후 실제 추가 (커밋은 사람이). TERMS · PAIRS · AI_CHECKS · PATHS
python pipeline/recheck.py <문제 id> --ok | --retire               # AI 답 검수: 다시 확인함 / 내리기
python -m unittest discover -s tests -p "test_*.py"               # 파이프라인 시험 (AI 답 검수)
```
- 검사 도구 설치: `python -m venv .venv` → `.venv/Scripts/pip install -r pipeline/requirements.txt`
- `main`에 push하면 GitHub Actions가 검사 후 `site/`만 GitHub Pages에 배포한다(`.github/workflows/pages.yml`).

## 일정
- **v0.1 공개: 2026-11-11(화)** — 카드·검색·시드 데이터·발음 듣기. 강의 1회차 전에 수강생에게 공유.
- **Phase 1(Must 완성): 2026-11-14(토, 강의 2회차)** — 복습, 확신도, 혼동 쌍 퀴즈, 학습 프리셋. (2026-11-10 결정: 11/20 → 11/16 → 11/14로 앞당김. 사용자는 하루 종일 작업하며 진척이 빠르다. **완료일을 넉넉하게 뒤로 잡지 않는다.**)
- 아이디어 회의는 아직 진행 중이다. 범위 동결을 제안하지 않는다. 새 아이디어는 MVP v3에 기록하고 우선순위만 정한다.
- 이후 강의마다 용어를 추가한다. 자동 수집 → 사람 승인 → 배포.
- **수강생에게 공개·배포하는 작업을 할 때는 먼저 `docs/공개_체크리스트.md`를 열고, 사용자에게 "데이터 한계 안내문을 올렸는지" 확인한다.** (2026-11-10 사용자 요청: 서버가 없어 오답 데이터를 자동으로 못 모은다는 점을 수강생에게 꼭 알릴 것)
- FDE 강의: 2026-11-13(금)부터 매주 금·토, 7회, 마지막 12-04(금).

## 사용자와 일하는 방식
- 사용자는 FDE 취업 준비생이며 개발 용어가 약하다. 배우는 것이 목적이다.
- 응답은 한국어, 짧은 문장. **전문용어를 빼지 말고 더 쓴다.** 처음 나올 때 "약어(원어: 한 줄 뜻)" 형식으로 풀어 쓴다. 예: ADR(Architecture Decision Record: 왜 그렇게 결정했는지 남기는 문서)
- 진행 방식: ① 개념을 비유로 설명 → ② 코드 작성과 줄별 설명 → ③ 사용자에게 작은 수정 과제 → ④ 사용자가 30초 설명 → ⑤ 배운 용어를 현장어 카드로 추가
- 중요한 구조 결정은 `docs/adr/`에 ADR로 남긴다.
- 작업이 끝나면 다음 할 일을 알려 준다.

## 주의
- 다른 기획의 조사 자료는 2026-11-10에 저장소 밖으로 옮겼다. 개인정보가 섞여 있으니 **이 저장소로 다시 가져오지 않는다.** `.gitignore`에도 `research/`를 남겨 둔다.
- 나만 보는 문서(면접 준비 등)는 `private/`에 둔다. Git에 올리지 않는다.
- 콘텐츠 출처: Claude 지식·다른 세션 대화는 사람 승인 후 사용. 유튜브·뉴스는 용어와 출처 링크만. 강의 PDF는 용어 목록만 쓰고 문장은 새로 쓴다.
- API 키는 `.env`에만 두고 `.gitignore`에 넣는다.
- 강의 슬라이드·문장은 그대로 싣지 않는다. 업계 용어와 새로 쓴 설명·예문만 싣는다.
