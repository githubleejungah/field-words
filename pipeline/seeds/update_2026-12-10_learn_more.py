"""팔란티어 카드 5장에 공식 문서 링크(learn_more) 되살리기 (2026-12-10)
- 원인: seedlib.term_text가 ORDER에 없는 칸을 말없이 버렸다. 2026-12-09 batch_2026-12-09_fde-path.py의 learn_more가 빠진 채 공개됐다.
- 찾은 방법: content_lint.py 새 규칙 Q10(태그 palantir 카드에 공식 문서 링크, 경로 요구 AC-220).
- 고침: seedlib가 모르는 칸이면 멈추게 했고, 여기서 승인된 시드 파일의 learn_more를 그대로 옮긴다(새 내용 없음).

미리보기:  python pipeline/seeds/update_2026-12-10_learn_more.py
반영:      python pipeline/seeds/update_2026-12-10_learn_more.py --apply
"""
import importlib.util
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "site" / "data" / "glossary.json"
TODAY = date.today().isoformat()
SEED = Path(__file__).resolve().parent / "batch_2026-12-09_fde-path.py"


def wanted():
    spec = importlib.util.spec_from_file_location("seed_fde_path", SEED)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return {t["id"]: t["learn_more"] for t in m.TERMS if t.get("learn_more")}


def inline(x):
    return "{ " + ", ".join(f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}" for k, v in x.items()) + " }"


def main():
    raw = DATA.read_text(encoding="utf-8")
    links = wanted()
    have = {t["id"]: t for t in json.loads(raw)["terms"]}
    todo = {tid: v for tid, v in links.items() if tid in have and not have[tid].get("learn_more")}
    for tid, v in todo.items():
        print(f"- {tid}: " + ", ".join(x["url"] for x in v))
    if "--apply" not in sys.argv:
        print(f"\n카드 {len(todo)}개에 링크를 되살립니다. (--apply 로 반영)")
        return
    for tid, v in todo.items():
        start = raw.index(f'    {{\n      "id": {json.dumps(tid)},')
        end = raw.index("\n    }", start)
        block = raw[start:end]
        line = '      "learn_more": [' + ", ".join(inline(x) for x in v) + "]"
        block = re.sub(r'(      "sources": \[.*?\]\n?)(?=,\n      "created_at")', lambda m: m.group(1) + ",\n" + line, block, count=1)
        block = re.sub(r'"updated_at": "[^"]+"', f'"updated_at": "{TODAY}"', block)
        raw = raw[:start] + block + raw[end:]
    got = {t["id"]: t for t in json.loads(raw)["terms"]}
    for tid, v in todo.items():
        assert got[tid].get("learn_more") == v, tid
    DATA.write_text(raw, encoding="utf-8", newline="\n")
    print(f"반영: 카드 {len(todo)}개")


if __name__ == "__main__":
    main()
