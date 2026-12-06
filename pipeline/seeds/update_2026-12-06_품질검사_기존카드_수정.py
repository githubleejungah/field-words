"""후보: 품질 검사(content_lint, ADR-0010)에 걸린 공개 카드 28개 고치기 (2026-12-06)
드리프트 규칙: 규칙(가이드 · ADR)이 맞고 데이터가 틀린 경우라 규칙은 그대로 두고 카드만 고친다. 사람 승인 뒤 반영.

- Q1 금지어 2개: 개인 수강 맥락 · 강의 낱말을 일반 표현으로 (ADR-0008)
- Q3 용어 포함 9개: 예문 하나에 용어 이름을 넣거나, 이미 쓰는 표현을 다른 이름(aliases)에 더함
- Q7 연결 17개: 관련 용어(related)를 2개 이상으로

미리보기:  python pipeline/seeds/update_2026-12-06_품질검사_기존카드_수정.py --preview
승인 후:   python pipeline/seeds/update_2026-12-06_품질검사_기존카드_수정.py --apply
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "site" / "data" / "glossary.json"
sys.path.insert(0, str(ROOT / "pipeline"))
import content_lint  # noqa: E402

TODAY = date.today().isoformat()

# 칸 글 바꾸기: id → {칸: (옛 글 조각, 새 글 조각)}
TEXT = {
    "dogfooding": {"interview_a": ("수강생 의견도 함께 받습니다.", "실제 사용자 의견도 함께 받습니다.")},
    "microsoft-foundry": {"pitfall": ("강의 · 블로그에서 'AI Studio'라고 하면", "블로그 · 영상에서 'AI Studio'라고 하면")},
}

# 예문 바꾸기: id → (상황, 새 문장)
EXAMPLE = {
    "session-export": ("meeting", "세션 내보내기로 VM에서 하던 작업을 노트북의 Claude Desktop으로 옮겨 이어 가겠습니다."),
    "session-fork": ("meeting", "세션 포크로 대화를 두 갈래로 나누고, A안과 B안을 각각 다른 워크트리에서 만들어 보겠습니다."),
    "open-source-license": ("review", "이 패키지의 오픈소스 라이선스가 AGPL이에요. 서버로만 제공해도 공개 의무가 생길 수 있어 검토가 필요해요."),
    "api-versioning": ("meeting", "응답 구조가 바뀌니 API 버전 관리 규칙대로 /v2로 내고, v1은 3개월 뒤 닫겠습니다."),
    "dev-prod-parity": ("field", "운영과 같은 구성을 docker compose로 로컬에 띄워 개발 · 운영 환경 일치를 지키면, 배포 전에 환경 차이 문제를 대부분 미리 잡습니다."),
    "alerting": ("meeting", "오류율 5%가 5분 넘게 이어지면 당번에게 전화가 가도록 알림 설정을 하겠습니다."),
    "prompt-variant": ("meeting", "예시 3개를 넣은 프롬프트 변형과 뺀 변형을 같은 평가셋으로 비교하겠습니다."),
    "segment-evaluation": ("meeting", "새 모델은 평균 말고 환불 · 배송 · 상품 질문으로 나눈 세그먼트별 평가로 보겠습니다."),
}

# 다른 이름 더하기 (예문이 이미 쓰는 자연스러운 표현)
ALIASES = {
    "ip-allowlist": ["IP 허용 목록"],
}

# 관련 용어 더하기
RELATED = {
    "polling": ["api", "sync-async"],
    "webhook": ["api", "idempotency"],
    "design-token": ["design-system", "css", "ui-ux"],
    "poc": ["pilot", "hypothesis-validation"],
    "baseline": ["kpi", "ab-test"],
    "adr": ["requirements", "sdd"],
    "static-site": ["spa", "cdn"],
    "single-source-of-truth": ["reference-data", "normalization"],
    "library": ["open-source-license", "sdk"],
    "pipeline": ["github-actions", "etl"],
    "cache": ["cache-busting", "cdn", "redis"],
    "data-minimization": ["pii", "data-retention"],
    "de-identification": ["pii", "data-masking"],
    "i18n": ["ui-ux", "frontend"],
    "l10n": ["ui-ux", "frontend"],
    "technical-debt": ["legacy-system", "code-review"],
    "onboarding": ["retention", "ui-ux"],
}


def j(v):
    return json.dumps(v, ensure_ascii=False)


def new_term(t):
    """고친 뒤 카드(dict). 원본은 건드리지 않는다."""
    t = json.loads(json.dumps(t))
    for k, (old, new) in TEXT.get(t["id"], {}).items():
        assert old in t[k], (t["id"], k)
        t[k] = t[k].replace(old, new)
    if t["id"] in EXAMPLE:
        ctx, s = EXAMPLE[t["id"]]
        e = next(e for e in t["examples"] if e["context"] == ctx)
        e["sentence"] = s
    if t["id"] in ALIASES:
        t["aliases"] = t.get("aliases", []) + [a for a in ALIASES[t["id"]] if a not in t.get("aliases", [])]
    if t["id"] in RELATED:
        t["related"] = t.get("related", []) + [r for r in RELATED[t["id"]] if r not in t.get("related", [])]
    return t


def apply_block(block, old, new):
    """카드 블록 글에서 바뀐 칸만 바꾼다 (glossary.json 모양 유지)."""
    for k in ("definition", "pitfall", "interview_a"):
        if old.get(k) != new.get(k):
            block = block.replace(f'      "{k}": {j(old[k])}', f'      "{k}": {j(new[k])}', 1)
    for a, b in zip(old["examples"], new["examples"]):
        if a["sentence"] != b["sentence"]:
            block = block.replace(f'"sentence": {j(a["sentence"])}', f'"sentence": {j(b["sentence"])}', 1)
    for k, after in (("aliases", "term_ko"), ("related", "tags")):
        if old.get(k) != new.get(k):
            if k in old:
                block = re.sub(rf'      "{k}": \[.*?\]', lambda m: f'      "{k}": {j(new[k])}', block, count=1)
            else:
                line = re.search(rf'      "{after}": .*', block).group()
                block = block.replace(line, f'{line.rstrip(",")},\n      "{k}": {j(new[k])}' + ("," if line.endswith(",") else ""), 1)
    return re.sub(r'"updated_at": "[^"]+"', f'"updated_at": "{TODAY}"', block)


def main():
    raw = DATA.read_text(encoding="utf-8")
    terms = {t["id"]: t for t in json.loads(raw)["terms"]}
    ids = list(dict.fromkeys([*TEXT, *EXAMPLE, *ALIASES, *RELATED]))
    lines = [f"# 품질 검사에 걸린 기존 카드 {len(ids)}개 수정안 (2026-12-06)", ""]
    for tid in ids:
        old, new = terms[tid], new_term(terms[tid])
        before = sorted({q for q, _ in content_lint.lint_term(old) if content_lint.LEVEL[q] == "오류"})
        after = sorted({q for q, _ in content_lint.lint_term(new) if content_lint.LEVEL[q] == "오류"})
        lines.append(f"## `{tid}` {old['term_ko']} — 걸린 규칙 {', '.join(before)} → 고친 뒤 {'통과' if not after else ', '.join(after)}")
        for k in ("pitfall", "interview_a"):
            if old[k] != new[k]:
                lines += [f"- {k}", f"  - 전: {old[k]}", f"  - 후: {new[k]}"]
        for a, b in zip(old["examples"], new["examples"]):
            if a["sentence"] != b["sentence"]:
                lines += [f"- 예문({a['context']})", f"  - 전: {a['sentence']}", f"  - 후: {b['sentence']}"]
        for k in ("aliases", "related"):
            if old.get(k) != new.get(k):
                lines.append(f"- {k}: + {', '.join(x for x in new[k] if x not in old.get(k, []))}")
        lines.append("")
        if "--apply" in sys.argv:
            start = raw.index(f'    {{\n      "id": {j(tid)},')
            end = raw.index("\n    }", start)
            raw = raw[:start] + apply_block(raw[start:end], old, new) + raw[end:]
    if "--apply" in sys.argv:
        got = {t["id"]: t for t in json.loads(raw)["terms"]}
        for tid in ids:
            want = new_term(terms[tid])
            for k in ("pitfall", "interview_a", "examples", "aliases", "related"):
                assert got[tid].get(k) == want.get(k), (tid, k)
        DATA.write_text(raw, encoding="utf-8", newline="\n")
        print(f"반영: 카드 {len(ids)}개")
        return
    out = Path(__file__).with_name(Path(__file__).stem + "_미리보기.md")
    out.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"미리보기: {out}")


if __name__ == "__main__":
    main()
