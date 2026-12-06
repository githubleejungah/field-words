"""후보: 11/28 후보 파일 중 '기존 카드의 다른 이름'으로 분류한 103개를 aliases에 더하기 (2026-12-06)
- 분류안: pipeline/candidates/2026-12-06_강의1128_분류안.md 2절
- 새 카드 4묶음(2026-12-06_강의1128_1~4차.py)을 넣은 뒤에 실행한다. 대상 카드 일부가 그 묶음에 있다.
- 이미 있는 이름(term_en · term_ko · aliases와 대소문자 무시 같음)은 건너뛴다.

미리보기:  python pipeline/candidates/2026-12-06_강의1128_aliases.py --preview
승인 후:   python pipeline/candidates/2026-12-06_강의1128_aliases.py --apply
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

# 대상 카드 id → 더할 이름 (후보 id는 주석)
ADD = {
    "hybrid-search": ["Hybrid RAG", "하이브리드 RAG"],                                   # hybrid-rag
    "authorization": ["Access Control", "접근 통제"],                                    # access-control
    "timeout": ["구간별 타임아웃", "Gateway Timeout", "게이트웨이 타임아웃"],            # timeout-per-hop, gateway-timeout
    "quota": ["Usage Limit", "사용량 한도", "구독 할당량", "vCPU 할당량"],               # usage-limit, subscription-quota, vcpu-quota
    "staging": ["Dev / Staging / Prod", "개발 · 스테이징 · 운영 환경"],                 # dev-staging-prod
    "trade-off": ["대안 비교", "1 · 2 · 3안 비교"],                                     # option-comparison
    "load-test": ["분산 부하 생성기", "Distributed Load Generator"],                    # distributed-load-generator
    "autoscaling": ["Autoscaler", "오토스케일러", "예측된 피크", "Planned Peak"],         # autoscaler, planned-peak
    "keda": ["큐 길이 기반 확장", "Queue Length"],                                       # queue-length
    "rollback": ["kubectl rollout", "쿠버네티스 롤아웃"],                                # kubectl-rollout
    "air-gapped-network": ["폐쇄망 반입"],                                                # air-gapped-import
    "hotfix": ["Hotfix Branch", "핫픽스 브랜치"],                                        # hotfix-branch
    "multi-agent-system": ["P2P 에이전트", "에이전트 직접 통신"],                         # p2p-topology
    "model-routing": ["Model Assignment", "모델 배정"],                                  # model-assignment
    "handoff": ["Handoff Schema", "핸드오프 스키마", "transfer_to_agent", "이관 도구"],   # handoff-schema, transfer-to-agent
    "prompt-chaining": ["Fixed Chaining", "고정 체이닝"],                                 # fixed-chaining
    "guardrail": ["입출력 검증", "Input / Output Validation", "완료 전 검증"],            # input-output-validation, pre-completion-check
    "escalation": ["Human Handoff", "사람 연결"],                                        # human-handoff
    "rubric": ["Evaluation Criteria", "평가 기준"],                                      # evaluation-criteria
    "quality-gate": ["AI 리뷰 게이트", "CI Gate", "CI 게이트"],                           # ai-review-gate, ci-gate
    "instruction-conflict": ["Rule Conflict", "규칙 충돌"],                               # rule-conflict
    "code-based-grading": ["코드 채점", "Code Grading"],                                  # code-model-grading
    "shadow-deployment": ["Mirroring", "트래픽 미러링"],                                   # mirroring
    "drift": ["Prediction Drift", "예측 드리프트", "Configuration Diff", "설정 비교"],     # prediction-drift, config-diff
    "ai-gateway": ["Enterprise Proxy", "기업 프록시", "Model Allowlist", "허용 모델 목록"],  # enterprise-proxy, model-allowlist
    "permission-mode": ["Auto Mode", "자동 모드", "Permission Prompt", "권한 승인 요청"],   # auto-mode, permission-prompt
    "sub-agent": ["서브에이전트 정의 파일", "Subagent Definition"],                        # subagent-definition
    "tool-gateway": ["Policy Check", "길목 검사"],                                        # policy-check
    "least-privilege": ["Scope Narrowing", "범위 축소 위임"],                              # scope-narrowing
    "correlation-id": ["Trace ID", "Transaction ID", "추적 ID"],                          # trace-id
    "human-in-the-loop": ["Approval Request", "승인 요청"],                                # approval-request
    "api-gateway": ["게이트웨이 토큰 검증", "Path-based Routing", "경로 기반 라우팅", "Spring Cloud Gateway"],  # gateway-token-validation, path-routing, spring-cloud-gateway
    "api-key": ["Key Scope", "키 범위"],                                                  # key-scope
    "mcp": ["MCP Allowlist", "MCP 허용 목록"],                                            # mcp-allowlist
    "harness": ["Harness Engineering", "하네스 엔지니어링"],                               # harness-engineering
    "ai-agent": ["Agentic AI", "에이전틱 AI"],                                            # agentic-ai
    "multi-region": ["Cross-region Load Balancing", "교차 리전 부하 분산"],               # cross-region-lb
    "prometheus": ["Managed Prometheus", "관리형 프로메테우스"],                           # managed-prometheus-grafana
    "baseline": ["Quality Baseline", "품질 기준선"],                                       # quality-baseline
    "data-quality-check": ["Quality Rule Catalog", "품질 규칙 목록", "DQ 규칙", "DQM", "데이터 품질 관리"],  # quality-rule-catalog, dq-rule, dqm
    "managed-identity": ["사용자 할당 관리 ID", "시스템 할당 관리 ID", "User-assigned Managed Identity", "System-assigned Managed Identity"],  # user-/system-assigned-mi
    "dev-prod-parity": ["Dev Environment", "개발 환경"],                                  # dev-environment
    "entra-id": ["Entra Token", "엔트라 토큰"],                                           # entra-token
    "knowledge-graph": ["Graph Extraction", "그래프 추출 · 적재"],                         # graph-extraction
    "evaluation-dataset": ["Golden Query", "기준 질의"],                                   # golden-query
    "ci-runner": ["Build Server", "빌드 서버"],                                           # build-server
    "container-image": ["Image Build", "이미지 빌드"],                                    # image-build
    "cloud-billing": ["AKS Stop", "AKS 정지", "VM Deallocate", "VM 할당 해제"],           # aks-stop, vm-deallocate
    "validation": ["Evaluation", "이밸류에이션"],                                         # evaluation
    "container-apps": ["Container Apps Jobs", "컨테이너 앱스 작업"],                       # container-apps-jobs
    "sku": ["Premium Tier", "프리미엄 등급"],                                             # premium-tier
    "orchestration": ["Agent Orchestrator", "에이전트 오케스트레이터"],                     # agent-orchestrator
    "design-pattern": ["GoF Design Patterns", "GoF 디자인 패턴"],                         # design-patterns-gof
    "sse": ["text/event-stream"],                                                         # text-event-stream
    "langgraph": ["Graph State", "그래프 상태"],                                           # graph-state
    "query-routing": ["Intent Router", "의도 라우터", "Intent Classification", "의도 분류"],  # intent-router, intent-classification
    "system-prompt": ["SystemMessage", "HumanMessage", "시스템 · 사용자 메시지"],          # system-human-message
    "pmo": ["PM / PMO", "프로젝트 관리자"],                                                # pm-pmo
    "airflow": ["Airflow Job", "에어플로우 잡"],                                          # airflow-dag-job
    "llmops": ["GenAIOps", "생성형 AI 운영"],                                             # genaiops
    "architecture": ["Resource Diagram", "리소스 구성도"],                                 # resource-diagram
    "nginx": ["Nginx Rewrite", "rewrite 규칙"],                                           # nginx-rewrite
    "batch-processing": ["Daily Batch", "일 배치"],                                        # daily-batch
    "kubernetes-secret": ["Secrets Store CSI Driver", "시크릿 CSI 드라이버"],              # csi-driver
    "control-plane": ["kube-apiserver", "쿠버네티스 API 서버"],                            # kube-api-server
    "rbac": ["Azure RBAC Role", "Azure 역할"],                                            # azure-rbac-role
    "etl": ["Ingest", "적재"],                                                             # ingest
    "smoke-test": ["Deployment Verification", "배포 검증"],                                # deployment-verification
    "eclipse-sts": ["이클립스 계열 IDE"],                                                  # sts-eclipse
    "pair-programming": ["Driver / Navigator", "드라이버 · 내비게이터"],                   # driver-navigator
    "port": ["Port 80", "HTTP 포트"],                                                      # port-80
    "context-injection": ["Context Data", "맥락 자료"],                                    # context-data
    "supply-chain-attack": ["Supply Chain Security", "공급망 보안"],                        # supply-chain-security
    "sbom": ["License Scanning", "라이선스 스캔"],                                         # license-scanning
    "legacy-system": ["Legacy Code", "레거시 코드"],                                       # legacy-code
    # 새 카드 안에 이미 넣은 것: azure-ml-studio, config-server, dynamic-decomposition, coordinator-agent,
    # delegation-tool, context-fork, puppeteer, k3d, netty, hybrid-app, svelte → 아래 검사에서 '이미 있음'으로 건너뜀
    "azure-ml": ["Azure ML Studio"], "externalized-config": ["Config Server"], "task-decomposition": ["Dynamic Decomposition"],
    "coordinator": ["Coordinator Agent", "Delegation Tool"], "context-isolation": ["Context Fork"],
    "playwright-electron": ["Puppeteer"], "kind": ["k3d"], "webflux": ["Netty"], "native-app": ["Hybrid App"], "vue": ["Svelte"],
}


def j(v):
    return json.dumps(v, ensure_ascii=False)


def plan(raw, terms):
    by_id = {t["id"]: t for t in terms}
    out = {}
    for tid, names in ADD.items():
        if tid not in by_id:
            raise SystemExit(f"대상 카드가 없습니다: {tid} (새 카드 묶음을 먼저 넣으세요)")
        t = by_id[tid]
        seen = {x.lower() for x in [t["term_en"], t["term_ko"], *t.get("aliases", [])]}
        new = [n for n in names if n.lower() not in seen]
        if new:
            out[tid] = (t.get("aliases", []), t.get("aliases", []) + new)
    return out


def main():
    raw = DATA.read_text(encoding="utf-8")
    terms = json.loads(raw)["terms"]
    changes = plan(raw, terms)
    added = sum(len(b) - len(a) for a, b in changes.values())
    if "--apply" not in sys.argv:
        for tid, (a, b) in changes.items():
            print(f"- {tid}: + {', '.join(b[len(a):])}")
        print(f"\n카드 {len(changes)}개에 이름 {added}개를 더합니다. (--apply 로 반영)")
        return
    for tid, (old, new) in changes.items():
        start = raw.index(f'    {{\n      "id": {j(tid)},')
        end = raw.index("\n    }", start)
        block = raw[start:end]
        if '"aliases": ' in block:
            block2 = re.sub(r'      "aliases": \[.*?\]', lambda m: f'      "aliases": {j(new)}', block, count=1)
        else:
            block2 = block.replace(f'      "term_ko": {j(by_ko(terms, tid))},', f'      "term_ko": {j(by_ko(terms, tid))},\n      "aliases": {j(new)},', 1)
        block2 = re.sub(r'"updated_at": "[^"]+"', f'"updated_at": "{TODAY}"', block2)
        raw = raw[:start] + block2 + raw[end:]
    json.loads(raw)  # 올바른 JSON인지 확인
    DATA.write_text(raw, encoding="utf-8", newline="\n")
    print(f"반영: 카드 {len(changes)}개, 이름 {added}개")


def by_ko(terms, tid):
    return next(t["term_ko"] for t in terms if t["id"] == tid)


if __name__ == "__main__":
    main()
