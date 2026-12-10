"""시드 용어를 glossary.json에 기존 파일 모양 그대로 추가하는 도구.

사용법 (다른 스크립트에서):
    from seedlib import ex, src, add
    add(TERMS, PAIRS)

- 이미 있는 id는 추가하지 않고 멈춘다 (덮어쓰기 방지)
- 추가한 뒤 올바른 JSON인지 확인하고 저장한다
- 내용 검사는 따로 pipeline/validate.py로 한다
"""
import json
import sys
from datetime import date
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "site" / "data" / "glossary.json"
TODAY = date.today().isoformat()
AI_ANCHOR = ',\n  "ai_checks": ['   # aicheck.ANCHOR와 같다
PATHS_ANCHOR = ',\n  "paths": ['      # aicheck.PATHS_ANCHOR와 같다. 학습 경로는 파일 맨 끝 (2026-12-10)

ORDER = ["id", "term_en", "term_ko", "aliases", "expansion", "expansion_ko", "pronunciation", "stage", "also_stages",
         "level", "definition", "analogy", "pitfall", "interview_q", "interview_a", "examples", "tags", "related",
         "prerequisites", "sources", "learn_more"]
CHECK = {"decided_by": "claude", "judged_by": "claude 자체 검토 (별도 프롬프트 검사 전)"}


def ex(*pairs):
    """("meeting", "예문") 쌍들을 예문 목록으로"""
    return [{"context": c, "sentence": s} for c, s in pairs]


def src(kind, label, when=None):
    return [{"type": kind, "label": label, "date": when or TODAY}]


def _j(v):
    return json.dumps(v, ensure_ascii=False)


def _inline(obj):
    return "{ " + ", ".join(f"{_j(k)}: {_j(v)}" for k, v in obj.items()) + " }"


def term_text(t):
    lines = []
    for k in ORDER:
        if k not in t:
            continue
        if k == "examples":
            inner = ",\n".join(f'        {{ "context": {_j(e["context"])}, "sentence": {_j(e["sentence"])} }}' for e in t[k])
            lines.append(f'      "examples": [\n{inner}\n      ]')
        elif k == "pronunciation":
            lines.append(f'      "pronunciation": {_inline(t[k])}')
        elif k in ("sources", "learn_more"):
            lines.append(f'      {_j(k)}: [' + ", ".join(_inline(x) for x in t[k]) + "]")
        else:
            lines.append(f"      {_j(k)}: {_j(t[k])}")
    unknown = [k for k in t if k not in ORDER and k not in ("created_at", "updated_at")]   # 날짜는 아래에서 새로 쓴다
    if unknown:   # 모르는 칸을 말없이 버리지 않는다 (2026-12-10: learn_more가 빠졌던 일)
        sys.exit(f"seedlib.ORDER에 없는 칸이라 멈춥니다: {t['id']} {unknown}")
    lines += [f'      "created_at": "{TODAY}"', f'      "updated_at": "{TODAY}"']
    return "    {\n" + ",\n".join(lines) + "\n    }"


def pair_text(p):
    check = _inline({**CHECK, "judged_at": TODAY})
    return ("    {\n"
            f'      "id": {_j(p["id"])},\n      "a": {_j(p["a"])},\n      "b": {_j(p["b"])},\n'
            f'      "difference": {_j(p["difference"])},\n      "check": {check}\n'
            "    }")


def add(terms, pairs=()):
    sys.stdout.reconfigure(encoding="utf-8")
    raw = PATH.read_text(encoding="utf-8")
    data = json.loads(raw)
    have_terms = {t["id"] for t in data["terms"]}
    have_pairs = {p["id"] for p in data["confusable_pairs"]}
    dup = [t["id"] for t in terms if t["id"] in have_terms] + [p["id"] for p in pairs if p["id"] in have_pairs]
    if dup:
        sys.exit(f"이미 있는 id라서 멈춥니다: {dup}")

    # ai_checks 목록(2026-11-24)과 경로 paths(2026-12-10)가 맨 뒤에 있으면 잠시 떼어 두고, 다 붙인 뒤 다시 붙인다
    tail = ""
    cut = [raw.index(a) for a in (AI_ANCHOR, PATHS_ANCHOR) if a in raw]
    if cut:
        i = min(cut)
        tail, raw = raw[i:], raw[:i] + "\n}\n"

    anchor = '    }\n  ],\n  "confusable_pairs": ['
    if raw.count(anchor) != 1:
        sys.exit("용어 목록의 끝을 찾지 못했습니다. 파일 모양이 바뀌었는지 확인하세요.")
    if terms:
        raw = raw.replace(anchor, "    },\n" + ",\n".join(term_text(t) for t in terms) + '\n  ],\n  "confusable_pairs": [')

    if pairs:
        end = "    }\n  ]\n}"
        body = raw.rstrip()
        if not body.endswith(end):
            sys.exit("혼동 쌍 목록의 끝을 찾지 못했습니다.")
        raw = body[: -len(end)] + "    },\n" + ",\n".join(pair_text(p) for p in pairs) + "\n  ]\n}\n"

    if tail:
        raw = raw.rstrip()[:-2] + tail      # 끝의 "\n}"를 떼고 ai_checks 꼬리를 붙인다
    json.loads(raw)  # 올바른 JSON인지 확인
    PATH.write_text(raw, encoding="utf-8", newline="\n")
    print(f"추가: 용어 {len(terms)}개, 혼동 쌍 {len(pairs)}개")


# ----- 학습 경로 (2026-12-10, 스키마 1.3, ADR-0011) -----
def path_text(p):
    """경로 1개를 기존 파일 모양(들여쓰기 4칸)으로. 마디의 용어 목록은 한 줄에 쓴다."""
    secs = ",\n".join(
        "        { " + f'"id": {_j(s["id"])}, "title": {_j(s["title"])},\n          "terms": {_j(s["terms"])}' + " }"
        for s in p["sections"])
    return ("    {\n"
            f'      "id": {_j(p["id"])},\n      "title": {_j(p["title"])},\n      "summary": {_j(p["summary"])},\n'
            f'      "sections": [\n{secs}\n      ],\n'
            f'      "created_at": "{p.get("created_at", TODAY)}",\n      "updated_at": "{TODAY}"\n'
            "    }")


def add_paths(paths):
    """경로를 파일 맨 끝 paths 목록에 더한다. 이미 있는 경로 id면 멈춘다. 스키마 버전을 1.3으로 올린다."""
    import re
    raw = PATH.read_text(encoding="utf-8")
    data = json.loads(raw)
    have = {p["id"] for p in data.get("paths", [])}
    dup = [p["id"] for p in paths if p["id"] in have]
    if dup:
        sys.exit(f"이미 있는 경로 id라서 멈춥니다: {dup}")
    body = raw.rstrip()
    if not body.endswith("\n}"):
        sys.exit("glossary.json 끝 모양을 알 수 없습니다.")
    items = ",\n".join(path_text(p) for p in paths)
    if PATHS_ANCHOR in raw and not data.get("paths"):   # 빈 목록 "paths": [] 이면 그 자리를 새 목록으로 바꾼다
        raw = raw[: raw.index(PATHS_ANCHOR)] + PATHS_ANCHOR + "\n" + items + "\n  ]\n}\n"
    elif PATHS_ANCHOR in raw:
        if not body.endswith("    }\n  ]\n}"):
            sys.exit("경로 목록의 끝을 찾지 못했습니다.")
        raw = body[: -len("\n  ]\n}")] + ",\n" + items + "\n  ]\n}\n"
    else:
        raw = body[:-2] + PATHS_ANCHOR + "\n" + items + "\n  ]\n}\n"
    cur = re.search(r'"schema_version": "([0-9]+)\.([0-9]+)"', raw)
    if not cur or tuple(map(int, cur.groups())) < (1, 3):   # 이미 더 높으면 그대로 둔다 (aicheck.set_version과 같은 규칙)
        raw = re.sub(r'"schema_version": "[0-9.]+"', '"schema_version": "1.3"', raw, count=1)
    json.loads(raw)
    PATH.write_text(raw, encoding="utf-8", newline="\n")
    print(f"추가: 경로 {len(paths)}개 (마디 {sum(len(p['sections']) for p in paths)}개)")
