"""승인 대기 후보 묶음을 공개 데이터(glossary.json)에 넣는다. 사람이 검토하고 승인한 뒤에만 실행한다.

사용법
  python pipeline/promote.py pipeline/candidates/2026-11-16.py --dry-run   # 임시 복사본에 넣어 검사만 (원본 그대로)
  python pipeline/promote.py pipeline/candidates/2026-11-16.py             # 실제로 추가 (승인 후)

실제로 추가할 때
  - 넣기 전 원본을 기억해 두고, 검사에서 오류가 나면 원래대로 되돌린다
  - 성공하면 후보 파일을 pipeline/seeds/ 로 옮겨 기록으로 남긴다 (Git에 올라감)
  - 커밋은 하지 않는다. 사람이 확인하고 커밋한다

품질 검사 (content_lint.py)
  - 넣기 전에 새 카드에 콘텐츠 품질 검사를 돌린다. 오류(Q1~Q8)가 있으면 넣지 않고 멈춘다 (--dry-run도 실패)
  - 경고(W1 · W2)는 보여 주기만 한다
"""
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
PIPELINE = Path(__file__).resolve().parent
sys.path.insert(0, str(PIPELINE))
import seedlib   # noqa: E402
import aicheck   # noqa: E402
import validate  # noqa: E402
import content_lint  # noqa: E402


def load_batch(path):
    spec = importlib.util.spec_from_file_location("candidate_batch", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)   # 후보 파일은 `if __name__ == "__main__"`일 때만 추가하므로 불러오기만 해도 안전
    return getattr(module, "TERMS", []), getattr(module, "PAIRS", [])


def load_checks(path):
    """후보 파일의 AI 답 검수 목록 (AI_CHECKS). 없으면 빈 목록."""
    spec = importlib.util.spec_from_file_location("candidate_batch_checks", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, "AI_CHECKS", [])


def load_paths(path):
    """후보 파일의 학습 경로 목록 (PATHS, 2026-12-10). 없으면 빈 목록."""
    spec = importlib.util.spec_from_file_location("candidate_batch_paths", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, "PATHS", [])


def add_all(terms, pairs, checks, paths=()):
    """용어 · 혼동 쌍을 넣고, AI 답 검수 문제를 넣고, 경로를 넣는다 (seedlib.PATH 기준).
    경로는 카드가 들어간 뒤에 넣는다. 없는 카드를 가리키면 check()의 validate가 되돌린다 (AC-203)."""
    if terms or pairs:
        seedlib.add(terms, pairs)
    if checks:
        raw = seedlib.PATH.read_text(encoding="utf-8")
        seedlib.PATH.write_text(aicheck.add_checks(raw, checks, seedlib.TODAY), encoding="utf-8", newline="\n")
        print(f"추가: AI 답 검수 {len(checks)}개")
    if paths:
        seedlib.add_paths(paths)


def check(data_path):
    schema = json.loads(validate.SCHEMA_PATH.read_text(encoding="utf-8"))
    data = json.loads(Path(data_path).read_text(encoding="utf-8"))
    errors = validate.check_schema(data, schema)
    warnings = []
    if not errors:
        ref_errors, warnings = validate.check_references(data)
        errors += ref_errors
    return errors, warnings, data


def lint_ok(terms):
    """새 카드 품질 검사. 오류가 없으면 True. 경고 · 오류를 화면에 보여 준다.
    Q9(이름 겹침)는 기존 용어집 전체와 견준다."""
    existing = json.loads(content_lint.DATA.read_text(encoding="utf-8"))["terms"]
    new_ids = {t["id"] for t in terms}
    rows = content_lint.lint_terms(terms, [t for t in existing if t["id"] not in new_ids])
    errors = [r for r in rows if r[2] == "오류"]
    warns = [r for r in rows if r[2] == "경고"]
    for tid, q, lvl, msg in errors:
        print(f"❌ [품질 {q} {content_lint.NAME[q]}] {tid}: {msg}")
    if warns:
        by = content_lint.summary(warns)
        print("⚠️  [품질 경고] " + " · ".join(f"{q} {content_lint.NAME[q]} {len(ids)}개" for q, ids in by.items()))
    if not errors:
        print(f"품질 검사 통과: 새 카드 {len(terms)}개 (오류 0개 · 경고 {len(warns)}개)")
    return not errors


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    if not args:
        sys.exit(__doc__)
    batch = Path(args[0]).resolve()
    terms, pairs = load_batch(batch)
    checks = load_checks(batch)
    paths = load_paths(batch)
    print(f"후보: 용어 {len(terms)}개, 혼동 쌍 {len(pairs)}개, AI 답 검수 {len(checks)}개, 경로 {len(paths)}개 ({batch.name})")
    if terms and not lint_ok(terms):
        sys.exit("품질 검사 오류가 있어 넣지 않았습니다. 후보 파일을 고친 뒤 다시 실행하세요. (기준: docs/콘텐츠_작성_가이드.md 10절)")

    if dry:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "glossary.json"
            shutil.copy(seedlib.PATH, copy)
            seedlib.PATH = copy
            add_all(terms, pairs, checks, paths)
            errors, warnings, data = check(copy)
        for w in warnings:
            print(f"⚠️  {w}")
        for e in errors:
            print(f"❌ {e}")
        print(f"\n[검사만] {'실패' if errors else '통과'}: 넣으면 용어 {len(data['terms'])}개가 됩니다. 원본은 바뀌지 않았습니다.")
        sys.exit(1 if errors else 0)

    original = seedlib.PATH.read_text(encoding="utf-8")
    add_all(terms, pairs, checks, paths)
    errors, warnings, data = check(seedlib.PATH)
    if errors:
        seedlib.PATH.write_text(original, encoding="utf-8", newline="\n")
        for e in errors:
            print(f"❌ {e}")
        sys.exit("검사 오류가 있어 원래대로 되돌렸습니다. 후보 파일을 고친 뒤 다시 실행하세요.")

    target = PIPELINE / "seeds" / f"batch_{batch.stem}.py"
    shutil.move(str(batch), target)
    for w in warnings:
        print(f"⚠️  {w}")
    print(f"✅ 추가 완료: 용어 {len(data['terms'])}개. 후보 파일은 {target.relative_to(PIPELINE.parent)} 로 옮겼습니다. 앱에서 확인한 뒤 커밋하세요.")


if __name__ == "__main__":
    main()
