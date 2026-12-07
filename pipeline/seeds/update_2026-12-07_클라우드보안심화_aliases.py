"""후보: 클라우드 보안 심화 1일차 — 기존 카드 4개에 다른 이름 더하기 + 잘못 붙은 다른 이름 5개 빼기 (2026-12-07)
- 분류안: pipeline/candidates/2026-12-07_클라우드보안심화_용어후보.md 2절 · 4절 (사용자 승인)
- 빼기(드리프트): resource-group의 '관리 그룹' · '구독' · 'management group' · 'subscription'(계층의 다른 단계,
  새 management-group · azure-subscription 카드가 맡음), rate-limit의 'TPM'(보안의 Trusted Platform Module과 겹침)
- 새 카드 묶음(2026-12-07_클라우드보안심화_1일차.py)과 같은 커밋에서 반영한다.
- 이미 있는 이름(term_en · term_ko · aliases와 대소문자 무시 같음)은 건너뛴다.

미리보기:  python pipeline/seeds/update_2026-12-07_클라우드보안심화_aliases.py --preview
승인 후:   python pipeline/seeds/update_2026-12-07_클라우드보안심화_aliases.py --apply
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
    "passkey": ["FIDO", "FIDO 보안 키"],
    "rbac": ["사용자 지정 역할", "custom role"],
    "xdr": ["Microsoft Defender XDR", "Defender XDR"],
    "audit-log": ["Azure Activity Log"],
}

# 대상 카드 id → 뺄 이름 (뜻이 다른 이름이 잘못 붙음)
REMOVE = {
    "resource-group": ["관리 그룹", "구독", "management group", "subscription"],
    "rate-limit": ["TPM"],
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
