"""후보: FDE 입문 경로 넣기 (2026-12-10)
- 경로 내용(PATHS)은 2026-12-09 사용자 승인("승인, 넣기") 그대로다. pipeline/seeds/batch_2026-12-09_fde-path.py에서 옮겼다.
- 그때는 경로 코드가 없어 카드만 넣었다. 2026-12-10 스키마 1.3, validate 경로 검사, promote PATHS가 생겨 경로를 넣는다.
- 요구: docs/requirements.md "요구: FDE 입문 경로" AC-201~AC-203, AC-219, AC-221. 결정: ADR-0011

미리보기: python pipeline/preview.py pipeline/candidates/2026-12-10_fde-path-paths.py
검사:     python pipeline/promote.py pipeline/candidates/2026-12-10_fde-path-paths.py --dry-run
"""

PATHS = [
    dict(id="fde-intro", title="FDE 입문",
         summary="현장 배치 엔지니어(FDE)가 매일 쓰는 도구, 데이터, 팔란티어 제품, 현장 소통 용어를 배울 순서로 묶었습니다.",
         sections=[
             dict(id="basics", title="기초 도구",
                  terms=["sql", "join", "group-by", "python", "pandas", "json", "api",
                         "git", "branch", "commit", "pull-request",
                         "binary", "ip-address", "subnet-mask", "cidr", "subnet", "vnet", "firewall", "dns", "authentication"]),
             dict(id="data", title="데이터 엔지니어링과 데이터 모델링",
                  terms=["pipeline", "etl", "batch-processing", "incremental-load", "idempotency", "dag", "airflow",
                         "rdb", "schema", "primary-key", "erd", "normalization", "data-modeling",
                         "data-warehouse", "data-lake", "knowledge-graph", "graph-db",
                         "data-quality-check", "health-check", "data-lineage"]),
             dict(id="palantir", title="팔란티어 도구",
                  terms=["ontology", "digital-twin", "semantic-layer",
                         "palantir-foundry", "pipeline-builder", "palantir-workshop", "palantir-aip",
                         "llm", "tool-calling", "ai-agent", "rag", "human-in-the-loop"]),
             dict(id="field", title="현장 소통",
                  terms=["fde", "stakeholder", "kickoff-meeting", "user-interview", "requirements-elicitation",
                         "pain-point", "as-is-to-be", "requirements", "ears", "acceptance-criteria",
                         "assumption-log", "scope-creep", "poc", "pilot", "mvp",
                         "sme", "escalation", "adr", "trade-off", "deliverable"]),
         ],
         created_at="2026-12-09", updated_at="2026-12-09"),
]
