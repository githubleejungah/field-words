"""콘텐츠 품질 검사(lint) — 카드가 docs/콘텐츠_작성_가이드.md 기준을 지키는지 기계로 본다.

스키마(validate.py)는 '모양'을 본다. 이 검사는 '쓰는 법'을 본다.
- promote.py: 새로 넣는 후보 카드에 돌린다. 오류가 있으면 넣지 않는다.
- check_all.py: 이미 공개된 카드 전체에 돌려 경고로 알린다(공개 데이터를 막지 않는다).

규칙 (가이드 절 번호)
  Q1 금지어     예문 · 뜻 · 비유 · 함정 · 면접 문답에 강의 · 과정 · 실습 · 수강생 같은 개인 수강 맥락 (ADR-0008)   오류
  Q2 예문 상황   한 카드에 meeting · interview · review 중 2개 이상, 상황마다 예문 1개까지 (1 · 3절)                          오류
  Q3 용어 포함   예문 중 적어도 하나에 용어 이름(영어 · 한국어 · 다른 이름 · 약어 풀이)이 들어 있다 (1절 examples)   오류
  Q4 합니다체   뜻 · 함정 문장이 '~다.'로 끝나면 '~니다.'여야 한다 (0절)                                          오류
  Q5 면접 답    문장 2~4개 (1절 interview_a: 30초 · 3문장 안팎)                                                  오류
  Q6 빈 칸      비유 · 함정 · 면접 질문 · 면접 답이 모두 있다 (1절)                                               오류
  Q7 연결       related 2개 이상, tags 1개 이상                                                                  오류
  Q8 약어 풀이   expansion이 있으면 expansion_ko도 있다 (1절 expansion_ko: 약어면 필수)                          오류
  Q9 이름 겹침   영어 이름 · 한국어 이름 · 다른 이름이 다른 카드의 이름과 같다(띄어쓰기 · 대소문자 무시) (1절 aliases)  오류
  Q10 공식 출처  태그 palantir(팔란티어 제품) 카드에 공식 문서 링크(learn_more kind=docs)가 1개 이상 (AC-220)     오류
  Q11 내 경험    면접 질문 · 면접 답 · 면접 예문에 이 앱 이름("학습 앱", "필드워드")이 없다 (ADR-0013)              오류
  W1 현장에선   field 예문이 있다 (3절: 선택이라 경고만)                                                          경고
  W2 예문 용어   예문마다 용어 이름이 들어 있다. 리뷰 댓글은 '이 값' 처럼 줄여 말하기도 해서 경고만                  경고

Q9는 카드 한 장만으로는 못 보고 다른 카드 목록이 있어야 한다(lint_terms의 others).
- promote.py: 새 카드를 기존 용어집 전체와 견준다. 겹치면 넣지 않는다.
- check_all.py: 공개 카드끼리 견줘 경고로 알린다(2026-12-09 기준 41개 이름이 겹친 채로 있다).

실행: python pipeline/content_lint.py            # 공개 데이터 전체 요약
     python pipeline/content_lint.py <id> ...   # 카드 몇 개만 자세히
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data" / "glossary.json"

# Q11: 면접 문답과 면접 예문이 이 앱을 만든 경험을 말하지 않게 한다 (ADR-0013, 2026-12-11)
APP_SELF = re.compile(r"학습 앱|필드워드")
# Q1: 개인 수강 이력 · 앱 운영 맥락. '주차'는 '3주차'처럼 숫자가 붙을 때만(주차장 제외).
FORBIDDEN = re.compile(r"강의|수강생|강사|실습|매치업|녹취|\d+\s*주차|\d+\s*회차")
PUBLIC_TEXT = ["definition", "analogy", "pitfall", "interview_q", "interview_a"]
SCENES = {"meeting", "interview", "review"}

# 규칙 → 등급. 오류는 promote를 막는다.
LEVEL = {"Q1": "오류", "Q2": "오류", "Q3": "오류", "Q4": "오류", "Q5": "오류",
         "Q6": "오류", "Q7": "오류", "Q8": "오류", "Q9": "오류", "Q10": "오류", "Q11": "오류", "W1": "경고", "W2": "경고"}
NAME = {"Q1": "금지어", "Q2": "예문 상황", "Q3": "용어 포함", "Q4": "합니다체", "Q5": "면접 답 길이",
        "Q6": "빈 칸", "Q7": "연결", "Q8": "약어 풀이", "Q9": "이름 겹침", "Q10": "공식 출처", "Q11": "내 경험", "W1": "현장에선", "W2": "예문 용어"}


def _norm(s):
    return re.sub(r"[\s·\-_/()'\".,]", "", s or "").lower()


def _names(t):
    """예문에서 찾을 용어 이름들. 괄호 · 슬래시로 나뉜 조각도 이름으로 본다(2글자 이상)."""
    full = [t["term_en"], t["term_ko"], t["id"], t.get("expansion", ""), *t.get("aliases", [])]
    parts = [p for n in (t["term_en"], t["term_ko"]) for p in re.split(r"[()/·,]", n)]
    # '애저 앱 서비스' → '앱 서비스'처럼 두 단어 이상 이어진 조각도 이름으로 본다 (회사 이름을 빼고 부르는 경우)
    for p in list(parts):
        w = p.split()
        parts += [" ".join(w[i:j]) for i in range(len(w)) for j in range(i + 2, len(w) + 1)]
    names = {n for n in map(_norm, full) if n}             # 전체 이름은 한 글자여도 된다 (뷰, 홉)
    names |= {n for n in map(_norm, parts) if len(n) >= 2}
    return names


def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.?!])\s+", text or "") if s.strip()]


def lint_term(t):
    """카드 하나 → [(규칙, 메시지)]"""
    out = []
    ex = t.get("examples", [])

    for k in PUBLIC_TEXT:
        m = FORBIDDEN.search(t.get(k) or "")
        if m:
            out.append(("Q1", f"{k}에 '{m.group()}'"))
    for e in ex:
        m = FORBIDDEN.search(e["sentence"])
        if m:
            out.append(("Q1", f"{e['context']} 예문에 '{m.group()}'"))

    ctx = [e["context"] for e in ex]
    if len(SCENES & set(ctx)) < 2:
        out.append(("Q2", f"meeting · interview · review 중 {len(SCENES & set(ctx))}개뿐 (2개 이상)"))
    dup = sorted({c for c in ctx if ctx.count(c) > 1})
    if dup:
        out.append(("Q2", f"이 카드에 같은 상황 예문이 두 개 이상: {', '.join(dup)}"))

    names = _names(t)
    missing = [e["context"] for e in ex if not any(n in _norm(e["sentence"]) for n in names)]
    if ex and len(missing) == len(ex):
        out.append(("Q3", "어느 예문에도 용어 이름이 없음"))
    else:
        out += [("W2", f"{c} 예문에 용어 이름이 없음") for c in missing]

    for k in ("definition", "pitfall"):
        for s in _sentences(t.get(k)):
            if re.search(r"[^니]다\.$", s):
                out.append(("Q4", f"{k} 반말 끝맺음: …{s[-12:]}"))

    if t.get("interview_a"):
        n = len(_sentences(t["interview_a"]))
        if not 2 <= n <= 4:
            out.append(("Q5", f"면접 답 {n}문장 (2~4)"))

    empty = [k for k in ("analogy", "pitfall", "interview_q", "interview_a") if not t.get(k)]
    if empty:
        out.append(("Q6", f"빈 칸: {', '.join(empty)}"))

    if len(t.get("related", [])) < 2 or not t.get("tags"):
        out.append(("Q7", f"related {len(t.get('related', []))}개 · tags {len(t.get('tags', []))}개"))

    if t.get("expansion") and not t.get("expansion_ko"):
        out.append(("Q8", "expansion은 있는데 expansion_ko가 없음"))

    # Q10: 팔란티어 제품 카드는 공식 문서 링크가 있어야 승인 대기열에 오른다 (경로 요구 AC-220, 2026-12-10)
    if "palantir" in t.get("tags", []) and not any(x.get("kind") == "docs" for x in t.get("learn_more", [])):
        out.append(("Q10", "태그 palantir인데 공식 문서 링크(learn_more kind=docs)가 없음"))

    # Q11: 공개 카드의 면접 문답은 누구나 말할 수 있는 일반 답이어야 한다. 이 앱 개발 경험은 private/에 둔다 (ADR-0013)
    for k in ("interview_q", "interview_a"):
        m = APP_SELF.search(t.get(k) or "")
        if m:
            out.append(("Q11", f"{k}에 '{m.group()}'"))
    for e in ex:
        m = APP_SELF.search(e["sentence"]) if e["context"] == "interview" else None
        if m:
            out.append(("Q11", f"interview 예문에 '{m.group()}'"))

    if "field" not in ctx:
        out.append(("W1", "현장에선(field) 예문 없음"))
    return out


KIND_KO = {"term_en": "영어 이름", "term_ko": "한국어 이름", "alias": "다른 이름"}


def _labels(t):
    """카드의 이름표들 → [(정규화한 이름, 종류, 원래 글자)]. 검색에 쓰는 이름만 본다(id · 약어 풀이 제외)."""
    out = [(_norm(t["term_en"]), "term_en", t["term_en"]), (_norm(t["term_ko"]), "term_ko", t["term_ko"])]
    out += [(_norm(a), "alias", a) for a in t.get("aliases", [])]
    return [x for x in out if x[0]]


def name_index(cards):
    """정규화한 이름 → [(카드 id, 종류, 원래 글자)]. 대체된 카드(replaced_by)는 화면에 없으니 뺀다."""
    idx = {}
    for t in cards:
        if t.get("replaced_by"):
            continue
        for n, kind, raw in _labels(t):
            idx.setdefault(n, []).append((t["id"], kind, raw))
    return idx


def lint_names(t, idx):
    """Q9: 이 카드의 이름이 다른 카드의 이름과 같으면 [(Q9, 메시지)]"""
    out, seen = [], set()
    for n, kind, raw in _labels(t):
        for oid, okind, oraw in idx.get(n, []):
            if oid == t["id"] or (n, oid) in seen:
                continue
            seen.add((n, oid))
            out.append(("Q9", f"{KIND_KO[kind]} '{raw}'가 {oid}의 {KIND_KO[okind]} '{oraw}'와 같음"))
    return out


def lint_terms(terms, others=None):
    """[(id, 규칙, 등급, 메시지)]. others를 주면 Q9(이름 겹침)도 본다: terms 각각을 others + terms의 다른 카드와 견준다."""
    idx = None
    if others is not None:
        pool = {t["id"]: t for t in others}
        pool.update({t["id"]: t for t in terms})
        idx = name_index(pool.values())
    rows = []
    for t in terms:
        if t.get("replaced_by"):
            continue
        found = lint_term(t) + (lint_names(t, idx) if idx is not None else [])
        rows += [(t["id"], q, LEVEL[q], msg) for q, msg in found]
    return rows


def summary(rows):
    """규칙별 걸린 카드 수 → {규칙: [id, ...]}"""
    by = {}
    for tid, q, _, _ in rows:
        by.setdefault(q, [])
        if tid not in by[q]:
            by[q].append(tid)
    return by


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    terms = json.loads(DATA.read_text(encoding="utf-8"))["terms"]
    ids = sys.argv[1:]
    if ids:
        idx = name_index(terms)
        for t in (t for t in terms if t["id"] in ids):
            rows = lint_term(t) + lint_names(t, idx)
            print(f"- {t['id']}: " + ("통과" if not rows else ""))
            for q, msg in rows:
                print(f"    [{LEVEL[q]}] {q} {NAME[q]}: {msg}")
        return
    by = summary(lint_terms(terms, terms))
    print(f"카드 {len(terms)}개 품질 검사")
    for q in LEVEL:
        n = by.get(q, [])
        print(f"  {q} {NAME[q]} ({LEVEL[q]}): {len(n)}개" + (f" — {', '.join(n[:8])}{' …' if len(n) > 8 else ''}" if n else ""))


if __name__ == "__main__":
    main()
