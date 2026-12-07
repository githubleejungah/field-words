"""후보: 남은 후보 92개 중 '기존 카드의 다른 이름' 10개 더하기 + 잘못 붙은 다른 이름 3개 빼기 (2026-12-06)
- 분류안: pipeline/candidates/2026-12-06_남은후보92_분류안.md 2절 · 4절
- 빼기(드리프트, 사용자 승인): dynamic-analysis의 '정적 분석' · 'SAST'(반대 개념),
  worktree의 '작업 트리'(working tree의 번역, 다른 개념). 새 static-analysis · working-tree 카드가 이 이름을 맡는다.
- 이미 있는 이름(term_en · term_ko · aliases와 대소문자 무시 같음)은 건너뛴다.

미리보기:  python pipeline/seeds/update_2026-12-06_남은후보92_aliases.py --preview
승인 후:   python pipeline/seeds/update_2026-12-06_남은후보92_aliases.py --apply
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "site" / "data" / "glossary.json"
TODAY = date.today().isoformat()

# 대상 카드 id → 더할 이름 (주석은 후보 id)
ADD = {
    "data-masking": ["PII 마스킹", "개인정보 가림", "PII Masking"],          # pii-masking
    "requirements-traceability": ["추적성", "traceability"],                # traceability
    "drift": ["명세 드리프트", "spec drift"],                                  # spec-drift
    "structured-log": ["구조화 로그"],                                        # structured-logging
    "sync-async": ["논블로킹 I/O", "non-blocking I/O"],                       # non-blocking-io
    "openapi": ["API 명세서", "API 설계서", "API specification"],             # api-specification
    "claim-verification": ["근거성", "groundedness"],                         # groundedness
    "http-429": ["Retry-After", "재시도 대기 헤더"],                           # retry-after
    "rate-limit": ["TPM", "분당 토큰 한도", "Tokens Per Minute"],              # tpm
    "retry": ["일시적 오류", "다시 시도해도 되는 오류", "retryable error"],      # retryable-error
}

# 대상 카드 id → 뺄 이름 (뜻이 다른 이름이 잘못 붙음)
REMOVE = {
    "dynamic-analysis": ["정적 분석", "SAST"],
    "worktree": ["작업 트리"],
}


def j(v):
    return json.dumps(v, ensure_ascii=False)


def plan(terms):
    by_id = {t["id"]: t for t in terms}
    out = {}
    for tid in dict.fromkeys([*ADD, *REMOVE]):
        if tid not in by_id:
            raise SystemExit(f"대상 카드가 없습니다: {tid}")
        t = by_id[tid]
        old = t.get("aliases", [])
        gone = set(REMOVE.get(tid, []))
        missing = gone - set(old)
        if missing:
            raise SystemExit(f"{tid}에 뺄 이름이 없습니다: {missing}")
        kept = [a for a in old if a not in gone]
        seen = {x.lower() for x in [t["term_en"], t["term_ko"], *kept]}
        new = kept + [n for n in ADD.get(tid, []) if n.lower() not in seen]
        if new != old:
            out[tid] = (old, new)
    return out


def main():
    raw = DATA.read_text(encoding="utf-8")
    terms = json.loads(raw)["terms"]
    changes = plan(terms)
    if "--apply" not in sys.argv:
        for tid, (a, b) in changes.items():
            plus = [x for x in b if x not in a]
            minus = [x for x in a if x not in b]
            print(f"- {tid}:" + (f" + {', '.join(plus)}" if plus else "") + (f" − {', '.join(minus)}" if minus else ""))
        print(f"\n카드 {len(changes)}개를 고칩니다. (--apply 로 반영)")
        return
    for tid, (old, new) in changes.items():
        start = raw.index(f'    {{\n      "id": {j(tid)},')
        end = raw.index("\n    }", start)
        block = raw[start:end]
        block = re.sub(r'      "aliases": \[.*?\]', lambda m: f'      "aliases": {j(new)}', block, count=1)
        block = re.sub(r'"updated_at": "[^"]+"', f'"updated_at": "{TODAY}"', block)
        raw = raw[:start] + block + raw[end:]
    got = {t["id"]: t for t in json.loads(raw)["terms"]}
    for tid, (_, new) in changes.items():
        assert got[tid]["aliases"] == new, tid
    DATA.write_text(raw, encoding="utf-8", newline="\n")
    print(f"반영: 카드 {len(changes)}개")


if __name__ == "__main__":
    main()
