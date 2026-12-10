"""이름 겹침 41개 고치기 (2026-12-09): 다른 이름 38개 빼기 + 2개 바꾸기 + 혼동 쌍 3개
- 수정안: pipeline/candidates/2026-12-09_이름겹침_수정안.md (사용자 승인 "수정안대로")
- 찾은 방법: content_lint.py 규칙 Q9(이름 겹침). 고친 뒤 Q9 0개가 목표.
- 원칙(가이드 1절 aliases): 다른 카드의 이름은 다른 이름으로 쓰지 않는다. 관계는 related에 둔다.
- 거의 같은 카드 3쌍(acceptance-test/uat, availability/uptime, siem/scim)은 합치지 않고 혼동 쌍으로 차이를 보여 준다
  (합치면 복습 기록을 옮길 코드가 없어 기록이 끊긴다: data-model 결정 11).

미리보기:  python pipeline/seeds/update_2026-12-09_이름겹침.py --preview
승인 후:   python pipeline/seeds/update_2026-12-09_이름겹침.py --apply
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
sys.path.insert(0, str(ROOT / "pipeline"))

# 대상 카드 id → 더할 이름 (뺀 이름 대신)
ADD = {
    "multi-turn": ["단일 턴"],      # '싱글턴'은 singleton 카드 이름이고 뜻도 다르다
    "azure-cli": ["az 명령"],      # 'az'는 가용 영역 'AZ'와 대소문자만 다르다
}

# 대상 카드 id → 뺄 이름. 주석: 그 이름의 주인 카드
REMOVE = {
    # 가. 다른 카드의 이름
    "iac": ["Bicep"],                                   # bicep
    "bicep": ["Bicep"],                                 # 자기 영어 이름과 같은 다른 이름
    "full-text-search": ["BM25"],                       # bm25
    "statefulset": ["Deployment"],                      # deployment
    "schema": ["JSON 스키마"],                          # json-schema
    "llmops": ["MLOps"],                                # mlops
    "azure-managed-redis": ["Redis", "레디스"],          # redis
    "multi-turn": ["싱글턴"],                           # singleton
    "github-actions": ["워크플로"],                     # workflow
    "ingress": ["진입점"],                              # entry-point
    "cache": ["캐시 버스팅"],                           # cache-busting
    "container": ["컨테이너 이미지"],                   # container-image
    "multi-tenancy": ["테넌트"],                        # entra-tenant
    "llm-token": ["토큰"],                              # token
    "availability": ["uptime", "가동률", "업타임"],      # uptime
    # 나. 두 카드가 나눠 쓴 이름 → 한쪽만
    "rate-limit": ["429"],                              # http-429
    "short-lived-token": ["access token"],              # token
    "permission-rule": ["allowlist"],                   # ip-allowlist
    "azure-cli": ["az"],                                # availability-zone (AZ)
    "gpl": ["copyleft", "카피레프트"],                  # open-source-license
    "cspm": ["Defender for Cloud"],                     # microsoft-defender
    "secret-management": ["Key Vault"],                 # key-vault
    "litellm": ["LLM 프록시"],                          # ai-gateway
    "nosql": ["MongoDB"],                               # document-db
    "soar": ["playbook"],                               # runbook
    "de-identification": ["마스킹"],                    # data-masking
    "orchestration": ["멀티 에이전트"],                 # multi-agent-system
    "api-versioning": ["버전 관리"],                    # git
    "computer-use": ["브라우저 자동화"],                # playwright-electron
    "budget-cap": ["사용 한도"],                        # quota
    "scim": ["심"],                                     # siem
    "data-labeling": ["어노테이션"],                    # annotation
    "pwa": ["웹앱"],                                    # app-service ('웹 앱')
    "distributed-tracing": ["트레이스 ID"],             # correlation-id
    "north-star-metric": ["핵심 지표"],                 # kpi
    # 다. 거의 같은 카드 두 장 → 서로 이름을 빼고 혼동 쌍으로
    "acceptance-test": ["UAT", "사용자 인수 테스트"],    # uat
    "uat": ["인수 테스트"],                             # acceptance-test
}

# 다. 혼동 쌍 3개. 기준: 이름이나 발음이 같거나 뜻이 거의 겹쳐 섞어 말한다
PAIRS = [
    dict(id="acceptance-test-vs-uat", a="acceptance-test", b="uat",
         difference="인수 테스트는 만든 것을 받아도 되는지 수용 기준으로 확인하는 시험 전체이고, UAT는 그중 실제 사용자나 고객사가 직접 써 보며 확인하는 시험입니다."),
    dict(id="availability-vs-uptime", a="availability", b="uptime",
         difference="가동률은 시스템이 정상으로 돌아간 시간의 비율이고, 가용성은 사용자가 실제로 쓸 수 있었던 비율입니다. 시스템이 돌아가도 너무 느리거나 연결이 막히면 가용성은 떨어집니다."),
    dict(id="siem-vs-scim", a="siem", b="scim",
         difference="SIEM은 보안 로그를 모아 수상한 흐름을 찾는 시스템이고, SCIM은 계정 목록을 여러 앱에 자동으로 맞추는 표준입니다. 둘 다 '심'으로 읽어 말로만 들으면 섞입니다."),
]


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
        for p in PAIRS:
            print(f"  + 혼동 쌍 {p['id']} ({len(p['difference'])}자)")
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
    from seedlib import add  # 혼동 쌍은 seedlib가 기존 모양 그대로 덧붙인다
    add([], PAIRS)


if __name__ == "__main__":
    main()
