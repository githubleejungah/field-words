// 학습 기록 규칙 시험 (단위 테스트, Unit Test: 작은 부분 하나를 따로 떼어 확인하는 시험)
// 실행: node --test tests/
const test = require("node:test");
const assert = require("node:assert/strict");
const Review = require("../site/js/review.js");

// 시험마다 빈 저장소와 정해진 날짜로 시작한다
function fresh(date = "2026-11-10") {
  const mem = new Map();
  Review.useStore({ get: (k) => mem.get(k) ?? null, set: (k, v) => mem.set(k, v) });
  const [y, m, d] = date.split("-").map(Number);
  Review.useClock(() => new Date(y, m - 1, d, 9, 0));
  return mem;
}
const setDate = (date) => {
  const [y, m, d] = date.split("-").map(Number);
  Review.useClock(() => new Date(y, m - 1, d, 9, 0));
};

test("5단계 상태: 확신도 × 정답", () => {
  assert.equal(Review.classify("sure", true), "known");
  assert.equal(Review.classify("sure", false), "misconception");
  assert.equal(Review.classify("unsure", true), "shaky");
  assert.equal(Review.classify("unsure", false), "confused");
  assert.equal(Review.classify("dontknow", false), "unknown");
});

test("상자 이동: 앎은 한 칸 올림, 장기 기억(8)에서 멈춤", () => {
  assert.equal(Review.nextBox(0, "known"), 1);
  assert.equal(Review.nextBox(7, "known"), 8);
  assert.equal(Review.nextBox(8, "known"), 8);
});

test("상자 이동: 불안한 앎은 그대로, 틀리면 1번 / 상자 4 이상이면 두 칸만", () => {
  assert.equal(Review.nextBox(3, "shaky"), 3);
  assert.equal(Review.nextBox(0, "shaky"), 1);
  assert.equal(Review.nextBox(3, "confused"), 1);
  assert.equal(Review.nextBox(5, "misconception"), 3);
  assert.equal(Review.nextBox(8, "unknown"), 6);
});

test("복습 간격: 1·2·4·7·15·30·60일, 장기 기억 120일", () => {
  assert.deepEqual([1, 2, 3, 4, 5, 6, 7, 8].map(Review.intervalFor), [1, 2, 4, 7, 15, 30, 60, 120]);
});

test("기록: 처음 맞히면 상자 1, 다음 복습은 내일", () => {
  fresh();
  const r = Review.record("webhook", { confidence: "sure", correct: true });
  assert.equal(r.status, "known");
  assert.equal(r.record.box, 1);
  assert.equal(r.record.next_review_at, "2026-11-11");
  assert.equal(r.firstToday, true);
});

test("오늘 기록: 틀렸다가 다시 맞히면 '바로잡은 것'", () => {
  fresh();
  Review.record("oauth", { confidence: "sure", correct: false });
  let t = Review.getToday();
  assert.deepEqual(t.misconceptions, ["oauth"]);
  const again = Review.record("oauth", { confidence: "unsure", correct: true });
  assert.equal(again.firstToday, false);              // 같은 날 두 번째는 목표 개수에 다시 세지 않음
  t = Review.getToday();
  assert.deepEqual(t.corrected, ["oauth"]);
  assert.equal(t.seen.length, 1);
});

test("장기 기억: 상자 6 이상에서 맞히면 표시", () => {
  const mem = fresh();
  mem.set("fw:v1:review:api", JSON.stringify({ box: 6, lapses: 0, history: [], status: "known" }));
  const r = Review.record("api", { confidence: "sure", correct: true });
  assert.equal(r.record.box, 7);
  assert.equal(r.record.long_term_at, "2026-11-10");
});

test("날짜가 바뀌면 오늘 기록이 새로 시작", () => {
  fresh();
  Review.record("json", { confidence: "sure", correct: true });
  setDate("2026-11-11");
  assert.equal(Review.getToday().seen.length, 0);
});

test("오늘 할 카드: 복습 예정(급한 순) 먼저, 남는 자리에 새 카드, 목표 개수까지", () => {
  const mem = fresh("2026-11-12");
  const terms = ["a", "b", "c", "d", "e"].map((id) => ({ id, stage: "design", level: 2 }));
  mem.set("fw:v1:settings", JSON.stringify({ daily_goal: 3 }));
  mem.set("fw:v1:review:a", JSON.stringify({ box: 2, status: "known", next_review_at: "2026-11-12", history: [], lapses: 0 }));
  mem.set("fw:v1:review:b", JSON.stringify({ box: 1, status: "misconception", next_review_at: "2026-11-12", history: [], lapses: 0 }));
  mem.set("fw:v1:review:c", JSON.stringify({ box: 3, status: "known", next_review_at: "2026-11-20", history: [], lapses: 0 }));
  const p = Review.plan(terms);
  assert.deepEqual(p.queue, ["b", "a", "d"]);          // 착각 b → 복습 a → 새 카드 d (c는 아직 날짜 안 됨)
  assert.equal(p.reviewCount, 2);
  assert.equal(p.newCount, 1);
});

test("확인 문제: 보기 4개, 정답 1개, 혼동 쌍이 오답 보기에 꼭 들어감", () => {
  fresh();
  const terms = ["poc", "mvp", "x1", "x2", "x3", "x4"].map((id) => ({ id, stage: "discovery", level: 3 }));
  const pairs = [{ a: "poc", b: "mvp" }];
  for (let i = 0; i < 20; i++) {
    const q = Review.makeQuiz(terms[0], terms, pairs);
    assert.equal(q.options.length, 4);
    assert.equal(q.options.filter((o) => o.correct).length, 1);
    assert.ok(q.options.some((o) => o.id === "mvp"));
  }
});

test("확인 문제 종류: 상자 3부터는 뜻 → 용어 고르기", () => {
  const mem = fresh();
  const terms = ["t1", "t2", "t3", "t4"].map((id) => ({ id, stage: "build", level: 2 }));
  assert.equal(Review.makeQuiz(terms[0], terms, []).kind, "def");
  mem.set("fw:v1:review:t1", JSON.stringify({ box: 3, history: [], lapses: 0 }));
  assert.equal(Review.makeQuiz(terms[0], terms, []).kind, "term");
});

// ----- 날짜별 일지와 성장 통계 (2026-11-11 추가) -----
const T = (id, stage = "build") => ({ id, stage });

test("일지: 날짜가 바뀌어도 지난 날 기록이 남는다", () => {
  fresh("2026-11-10");
  Review.record("api", { confidence: "sure", correct: true });
  Review.record("poc", { confidence: "sure", correct: false });
  setDate("2026-11-11");
  Review.record("poc", { confidence: "sure", correct: true });
  const log = Review.getLog();
  assert.deepEqual(log["2026-11-10"].seen, ["api", "poc"]);
  assert.deepEqual(log["2026-11-10"].new, ["api", "poc"]);
  assert.deepEqual(log["2026-11-10"].misconceptions, ["poc"]);
  assert.deepEqual(log["2026-11-11"].seen, ["poc"]);
  assert.deepEqual(log["2026-11-11"].new, []);            // 다시 본 것은 새 용어가 아님
  assert.equal(Review.get("poc").first_at, "2026-11-10");
});

test("일지 되살리기: 일지가 없던 때의 이력으로 날짜별 기록을 만든다", () => {
  const mem = fresh("2026-11-08");
  Review.record("api", { confidence: "unsure", correct: false });
  setDate("2026-11-09");
  Review.record("api", { confidence: "sure", correct: true });
  // 일지가 생기기 전 상태로 만들기: 일지와 first_at 지우기
  mem.delete("fw:v1:log");
  const rec = JSON.parse(mem.get("fw:v1:review:api"));
  delete rec.first_at;
  mem.set("fw:v1:review:api", JSON.stringify(rec));

  assert.equal(Review.ensureLog(["api", "poc"]), true);
  const log = Review.getLog();
  assert.deepEqual(log["2026-11-08"].new, ["api"]);
  assert.deepEqual(log["2026-11-08"].wrong, ["api"]);
  assert.deepEqual(log["2026-11-09"].seen, ["api"]);
  assert.equal(Review.ensureLog(["api"]), false);        // 한 번만 한다
});

test("성장 통계: 연속 공부일, 누적, 단계별", () => {
  fresh("2026-11-09");
  Review.record("api", { confidence: "sure", correct: true });
  setDate("2026-11-10");
  Review.record("poc", { confidence: "sure", correct: true });
  setDate("2026-11-11");
  Review.record("mvp", { confidence: "dontknow", correct: false });
  const s = Review.stats([T("api"), T("poc", "discovery"), T("mvp", "discovery"), T("kpi", "discovery")]);
  assert.equal(s.studyDays, 3);
  assert.equal(s.streak, 3);
  assert.equal(s.seenTerms, 3);
  assert.deepEqual(s.cumulative.map((c) => c.seen), [1, 2, 3]);
  assert.deepEqual(s.byStage.discovery, { total: 3, seen: 2, known: 1, longTerm: 0 });
  setDate("2026-11-13");                                   // 하루 건너뜀
  assert.equal(Review.stats([T("api")]).streak, 0);
});

test("백업: 내보낸 기록을 빈 저장소에 가져오면 그대로 돌아온다", () => {
  const mem = fresh("2026-11-11");
  Review.useStore({ get: (k) => mem.get(k) ?? null, set: (k, v) => mem.set(k, v), keys: () => [...mem.keys()] });
  Review.record("api", { confidence: "sure", correct: true });
  const backup = JSON.parse(JSON.stringify(Review.exportAll()));
  const mem2 = new Map();
  Review.useStore({ get: (k) => mem2.get(k) ?? null, set: (k, v) => mem2.set(k, v), keys: () => [...mem2.keys()] });
  assert.ok(Review.importAll(backup) >= 3);
  assert.equal(Review.get("api").status, "known");
  assert.throws(() => Review.importAll({ app: "other" }));
});

// ----- 오늘의 마무리 (2026-11-11 추가) -----
test("마무리: 착각·틀림을 먼저 담고, 맞힌 카드로 끝낸다", () => {
  fresh("2026-11-11");
  Review.record("api", { confidence: "sure", correct: true });
  Review.record("poc", { confidence: "sure", correct: false });        // 착각
  Review.record("mvp", { confidence: "unsure", correct: false });      // 헷갈림
  Review.record("kpi", { confidence: "sure", correct: true });
  const pairs = [{ a: "api", b: "sdk" }];
  const plan = Review.planWrap(pairs, () => 0.3);
  assert.ok(plan.includes("poc") && plan.includes("mvp"));
  assert.ok(["api", "kpi"].includes(plan.at(-1)));                     // 마지막은 맞힌 카드
  assert.equal(new Set(plan).size, plan.length);                       // 중복 없음
});

test("마무리: 복습 상자는 바꾸지 않고, 다시 맞히면 바로잡은 것으로 센다", () => {
  fresh("2026-11-11");
  Review.record("poc", { confidence: "sure", correct: false });
  const before = Review.get("poc");
  Review.practice("poc", true);
  assert.deepEqual(Review.get("poc"), before);
  assert.deepEqual(Review.getToday().corrected, ["poc"]);
  assert.deepEqual(Review.getLog()["2026-11-11"].corrected, ["poc"]);
  Review.markWrapped(["poc"]);
  assert.deepEqual(Review.planWrap([]), []);                           // 이미 마무리한 것은 다시 내지 않음
});

test("마무리: 본 카드가 적고 틀린 것도 없으면 건너뛴다", () => {
  fresh("2026-11-11");
  Review.record("api", { confidence: "sure", correct: true });
  assert.deepEqual(Review.planWrap([]), []);
});

// ----- 새 카드 최소 자리와 섞기 (2026-11-12 추가) -----
test("복습이 목표만큼 쌓여도 새 카드 3장은 나오고, 복습 2장마다 새 카드 1장씩 섞인다", () => {
  fresh("2026-11-11");
  const terms = Array.from({ length: 30 }, (_, i) => ({ id: `t${i}`, stage: "build", level: 2 }));
  for (let i = 0; i < 12; i++) Review.record(`t${i}`, { confidence: "sure", correct: true });  // 내일 복습 12장
  setDate("2026-11-12");
  const p = Review.plan(terms);
  assert.equal(p.queue.length, 10);
  assert.equal(p.newCount, 3);
  assert.equal(p.reviewCount, 7);
  const kinds = p.queue.map((id) => (Number(id.slice(1)) < 12 ? "R" : "N")).join("");
  assert.equal(kinds, "RRNRRNRRNR");
});

test("복습이 목표의 2배 넘게 밀리면 새 카드는 1장만", () => {
  fresh("2026-11-11");
  const terms = Array.from({ length: 40 }, (_, i) => ({ id: `t${i}`, stage: "build", level: 2 }));
  for (let i = 0; i < 25; i++) Review.record(`t${i}`, { confidence: "sure", correct: true });
  setDate("2026-11-12");
  const p = Review.plan(terms);
  assert.equal(p.newCount, 1);
  assert.equal(p.reviewCount, 9);
});

// ----- AI 답 검수 (2026-11-24, 요구 AC-01 · 04 · 06 · 07 · 13, 설계 D-2 · D-4 · D-5 · D-6) -----
const CHK = (id, extra = {}) => ({ id, type: "fact", recheck_at: "2027-11-24", ...extra });

test("AC-01: 하루 1개만, 같은 날 다시 불러도 같은 문제", () => {
  fresh("2026-11-24");
  const checks = [CHK("a"), CHK("b"), CHK("c")];
  const p1 = Review.planCheck(checks);
  const p2 = Review.planCheck(checks);
  assert.equal(p1.id, "a");
  assert.equal(p1.kind, "new");
  assert.equal(p2.id, "a");
  Review.recordCheck("a", { confidence: "sure", correct: true, chosen: 1 });
  assert.equal(Review.planCheck(checks).done, true);   // 오늘 것은 이미 품 → 새로 더 내지 않음
  assert.equal(Review.planCheck(checks).id, "a");
});

test("AC-04: 몰라요는 모름으로 기록하고, 목표 장 수(today.seen)에 세지 않는다 (D-2)", () => {
  fresh("2026-11-24");
  const r = Review.recordCheck("a", { confidence: "dontknow", correct: false });
  assert.equal(r.status, "unknown");
  assert.equal(Review.getCheck("a").history[0].chosen, null);
  assert.deepEqual(Review.getToday().seen, []);
  assert.equal(Review.get("a"), null);                 // 용어 기록과 섞이지 않음 (D-4)
  assert.deepEqual(Review.getLog()["2026-11-24"].aic, ["a"]);
});

test("AC-06: 확실해요 + 못 맞힘 = 착각으로 기록", () => {
  fresh("2026-11-24");
  assert.equal(Review.recordCheck("a", { confidence: "sure", correct: false, chosen: 2 }).status, "misconception");
  assert.deepEqual(Review.getLog()["2026-11-24"].aic_misconceptions, ["a"]);
});

test("AC-07: 용어와 같은 상자 간격으로 다시 나온다 (복습이 새 문제보다 먼저)", () => {
  fresh("2026-11-24");
  const checks = [CHK("a"), CHK("b")];
  Review.planCheck(checks);
  Review.recordCheck("a", { confidence: "sure", correct: true, chosen: 0 });   // 상자 1 → 1일 뒤
  setDate("2026-11-25");
  const p = Review.planCheck(checks);
  assert.equal(p.id, "a");
  assert.equal(p.kind, "review");
});

test("AC-13: 다시 확인할 날이 지난 문제는 새로 내지 않지만 복습은 낸다 · 내린 문제는 뺀다", () => {
  fresh("2026-11-24");
  const checks = [CHK("old", { recheck_at: "2026-11-24" }), CHK("gone", { retired_at: "2026-11-20" }), CHK("ok")];
  assert.equal(Review.planCheck(checks).id, "ok");     // old(지남) · gone(내림)은 새 문제로 안 나옴
  fresh("2026-11-20");
  Review.recordCheck("old", { confidence: "sure", correct: true, chosen: 0 });
  setDate("2026-11-24");
  assert.equal(Review.planCheck(checks).id, "old");    // 이미 푼 사람에게는 복습으로 나옴
});

test("D-5: 링크로 열었을 때 처음이거나 복습 날짜면 기록, 아니면 연습", () => {
  fresh("2026-11-24");
  assert.equal(Review.shouldRecordCheck("a"), true);
  Review.recordCheck("a", { confidence: "sure", correct: true, chosen: 0 });
  assert.equal(Review.shouldRecordCheck("a"), false);  // 오늘 이미 품
  setDate("2026-11-25");
  assert.equal(Review.shouldRecordCheck("a"), true);   // 복습 날짜
  Review.recordCheck("a", { confidence: "sure", correct: true, chosen: 0 });   // 상자 2 → 2일 뒤
  setDate("2026-11-26");
  assert.equal(Review.shouldRecordCheck("a"), false);  // 아직 복습 날짜 전
});

// ----- 학습 경로 (2026-12-10, 경로 요구 AC-204~AC-215) -----
const PT = (id, extra = {}) => ({ id, ...extra });
const PATH_TERMS = ["a1", "a2", "b1", "b2", "c1", "x1", "x2"].map((id) => PT(id));
const BY_ID = Object.fromEntries([...PATH_TERMS, PT("old", { replaced_by: "b2" })].map((x) => [x.id, x]));
const PATHS = [{ id: "p", title: "경로", sections: [
  { id: "A", title: "마디 A", terms: ["a1", "a2"] },
  { id: "B", title: "마디 B", terms: ["b1", "old", "ghost"] },   // old → b2, ghost는 모르는 id
  { id: "C", title: "마디 C", terms: ["c1"] },
] }];
const seeCard = (id) => Review.record(id, { confidence: "sure", correct: true });
const order = () => Review.pathOrder(PATH_TERMS, PATHS, BY_ID).terms.map((x) => x.id);

test("경로: 처음엔 꺼져 있고 순서를 바꾸지 않는다 (AC-214)", () => {
  fresh();
  assert.equal(Review.getPath().on, false);
  assert.deepEqual(order(), ["a1", "a2", "b1", "b2", "c1", "x1", "x2"]);
});

test("경로: 대체된 용어는 새 용어로, 모르는 id는 건너뛴다 (AC-204, AC-205)", () => {
  fresh();
  const prog = Review.pathProgress(PATHS[0], BY_ID);
  assert.deepEqual(prog.sections[1].ids, ["b1", "b2"]);
  assert.equal(prog.total, 5);
});

test("경로: 켜면 지금 마디 → 뒤 마디 → 앞 마디 → 경로 밖 순서 (AC-209, AC-207)", () => {
  fresh();
  Review.setPath({ on: true, path: "p" });
  assert.deepEqual(order().slice(0, 5), ["a1", "a2", "b1", "b2", "c1"]);
  Review.setPath({ section: "B" });   // 손으로 고른 마디 (AC-208: 잠금 없음)
  assert.deepEqual(order().slice(0, 5), ["b1", "b2", "c1", "a1", "a2"]);
  assert.deepEqual(order().slice(5), ["x1", "x2"]);
});

test("경로: 지금 마디를 다 보면 다음 마디로, 본 카드 수와 비율 (AC-211, AC-206, AC-213)", () => {
  fresh();
  Review.setPath({ on: true, path: "p", section: "A" });
  seeCard("a1"); seeCard("a2");
  const prog = Review.pathProgress(PATHS[0], BY_ID);
  assert.equal(prog.current, "B");
  assert.deepEqual(prog.sections.map((x) => x.seen), [2, 0, 0]);
  assert.equal(prog.seenPct, 40);
  assert.equal(order()[0], "b1");
});

test("경로: 4마디를 다 보면 done, 순서는 원래대로 (AC-212)", () => {
  fresh();
  Review.setPath({ on: true, path: "p" });
  for (const id of ["a1", "a2", "b1", "b2", "c1"]) seeCard(id);
  const r = Review.pathOrder(PATH_TERMS, PATHS, BY_ID);
  assert.equal(r.done, true);
  assert.deepEqual(r.terms.map((x) => x.id), PATH_TERMS.map((x) => x.id));
});

test("경로: 하루 목표와 새 카드 몫은 그대로, 새 카드만 경로 순서 (AC-210)", () => {
  fresh();
  const many = Array.from({ length: 30 }, (_, i) => PT(`t${i}`));
  const paths = [{ id: "p", title: "경로", sections: [{ id: "S", title: "마디", terms: ["t20", "t21", "t22"] }] }];
  const by = Object.fromEntries(many.map((x) => [x.id, x]));
  const off = Review.plan(many);
  Review.setPath({ on: true, path: "p" });
  const on = Review.plan(Review.pathOrder(many, paths, by).terms);
  assert.equal(on.queue.length, off.queue.length);
  assert.equal(on.goal, 10);
  assert.deepEqual(on.queue.slice(0, 3), ["t20", "t21", "t22"]);
});

test("경로: 상태는 fw:v1:path 하나에만, 백업에 함께 담긴다 (AC-216, AC-217)", () => {
  const mem = fresh();
  Review.useStore({ get: (k) => mem.get(k) ?? null, set: (k, v) => mem.set(k, v), keys: () => [...mem.keys()] });
  Review.setPath({ on: true, path: "p", section: "B" });
  assert.deepEqual([...mem.keys()], ["fw:v1:path"]);
  assert.ok(Review.exportAll().data["fw:v1:path"]);
});

test("경로: 목표를 채우면 꺼낼 카드 0장, 5장 더 하면 고른 마디부터 (AC-222, PQ12)", () => {
  fresh();
  const many = Array.from({ length: 30 }, (_, i) => PT(`t${i}`));
  const paths = [{ id: "p", title: "경로", sections: [{ id: "S", title: "마디", terms: ["t20", "t21", "t22"] }] }];
  const by = Object.fromEntries(many.map((x) => [x.id, x]));
  for (let i = 0; i < 10; i++) seeCard(`t${i}`);   // 오늘 목표 10장을 채움
  Review.setPath({ on: true, path: "p", section: "S" });
  const terms = Review.pathOrder(many, paths, by).terms;
  assert.equal(Review.plan(terms).queue.length, 0);   // 이 상태로 시작하면 곧바로 마무리 (고치기 전 증상)
  const more = Review.plan(terms, { extra: 5 });       // app.js가 목표를 채운 뒤 시작하면 extra를 5장 늘린다
  assert.equal(more.queue.length, 5);
  assert.deepEqual(more.queue.slice(0, 3), ["t20", "t21", "t22"]);
});
