/* =========================================================
   필드워드 — 학습 기록과 복습 규칙 (화면 없음)
   화면(app.js)과 나눠 둔 이유: 규칙만 따로 시험할 수 있게 (관심사 분리)
   브라우저에서는 전역 Review로, Node.js 시험에서는 require()로 쓴다.

   저장 이름 규칙 (docs/data-model.md)
     fw:v1:review:<용어 id>  복습 기록
     fw:v1:today             오늘 기록
     fw:v1:settings          하루 목표 등 설정
     fw:v1:path              학습 경로 상태 (2026-12-10, ADR-0011)
   ========================================================= */

const Review = (() => {
  const PREFIX = "fw:v1:";

  // 라이트너 상자 7개의 복습 간격(일). 상자 8 = 🏅 장기 기억 유지(120일마다 확인)
  const INTERVALS = [1, 2, 4, 7, 15, 30, 60];
  const MAINTAIN_BOX = 8;
  const MAINTAIN_DAYS = 120;
  const LONG_TERM_FROM_BOX = 6;     // 상자 6(30일 간격)에서 맞히면 = 30일 넘게 기억한 것 → 장기 기억
  const DROP_TWO_FROM_BOX = 4;      // 상자 4 이상에서 틀리면 1번으로 가지 않고 두 칸만 내린다
  const HISTORY_KEEP = 20;

  const DEFAULT_SETTINGS = { daily_goal: 10, min_goal: 3 };
  const SECONDS_PER_CARD = 30;      // 남은 시간 계산용 (한 장에 약 30초)
  const MIN_NEW_RATIO = 0.3;        // 하루 목표 중 새 카드에 남겨 둘 비율

  // ----- 저장소 -----
  // 브라우저 localStorage를 쓰되, 못 쓰는 환경(사생활 보호 창, 시험)에서는 메모리에 둔다.
  const memory = new Map();
  let store = {
    get: (k) => { try { return localStorage.getItem(k); } catch { return memory.get(k) ?? null; } },
    set: (k, v) => { try { localStorage.setItem(k, v); } catch { memory.set(k, v); } },
    keys: () => { try { return Object.keys(localStorage); } catch { return [...memory.keys()]; } },
  };
  function useStore(custom) { store = custom; }          // 시험에서 가짜 저장소를 끼울 때

  const read = (key, fallback) => {
    const raw = store.get(PREFIX + key);
    if (raw == null) return fallback;
    try { return JSON.parse(raw); } catch { return fallback; }
  };
  const write = (key, value) => store.set(PREFIX + key, JSON.stringify(value));

  // ----- 날짜 (기기 시간대 기준 "YYYY-MM-DD") -----
  let clock = () => new Date();
  function useClock(fn) { clock = fn; }                    // 시험에서 날짜를 정할 때
  const pad = (n) => String(n).padStart(2, "0");
  function dateOf(d) { return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; }
  function today() { return dateOf(clock()); }
  function addDays(date, n) {
    const [y, m, d] = date.split("-").map(Number);
    return dateOf(new Date(y, m - 1, d + n));
  }

  // ----- 5단계 상태: 확신도 × 정답 여부 -----
  // confidence: "sure"(확실해요) / "unsure"(헷갈려요) / "dontknow"(몰라요)
  function classify(confidence, correct) {
    if (confidence === "dontknow") return "unknown";        // ⚪ 모름
    if (confidence === "sure") return correct ? "known" : "misconception"; // ✅ 앎 / 🚨 착각
    return correct ? "shaky" : "confused";                  // 🟡 불안한 앎 / 🟠 헷갈림
  }

  // ----- 상자 이동 규칙 -----
  function nextBox(box, status) {
    if (status === "known") return Math.min(Math.max(box, 0) + 1, MAINTAIN_BOX);
    if (status === "shaky") return Math.max(box, 1);        // 같은 간격으로 한 번 더
    return box >= DROP_TWO_FROM_BOX ? box - 2 : 1;          // 헷갈림·착각·모름
  }
  function intervalFor(box) {
    return box >= MAINTAIN_BOX ? MAINTAIN_DAYS : INTERVALS[Math.max(box, 1) - 1];
  }

  function get(id) { return read(`review:${id}`, null); }

  // 한 번 체크한 결과를 기록한다. 돌려주는 값: { status, record, firstToday }
  function record(id, { confidence, correct, quiz = "def", confusedWith = null }) {
    const now = today();
    const prev = get(id) ?? { box: 0, lapses: 0, history: [] };
    const status = classify(confidence, correct);
    const box = nextBox(prev.box, status);

    const rec = {
      ...prev,
      box,
      status,
      last_at: now,
      next_review_at: addDays(now, intervalFor(box)),
      lapses: prev.lapses + (status !== "known" && status !== "shaky" && prev.box >= DROP_TWO_FROM_BOX ? 1 : 0),
      history: [...prev.history, { at: now, confidence, correct, quiz, confused_with: confusedWith }].slice(-HISTORY_KEEP),
    };
    rec.first_at = prev.first_at ?? prev.history[0]?.at ?? now;   // 처음 본 날 (이력이 20개를 넘어 잘려도 남게)
    const becameLongTerm = status === "known" && prev.box >= LONG_TERM_FROM_BOX && !prev.long_term_at;
    if (becameLongTerm) rec.long_term_at = now;
    write(`review:${id}`, rec);

    const firstToday = markToday(id, status);
    markLog(now, id, status, { isNew: prev.history.length === 0, becameLongTerm });
    return { status, record: rec, firstToday };
  }

  // ----- AI 답 검수 (2026-11-24, 요구 docs/requirements.md · 설계 docs/flows.md 8절) -----
  // 기록 이름은 용어와 다르게 fw:v1:aic:<문제 id> (D-4). 상태 분류 · 상자 이동은 용어와 같은 classify · nextBox (D-3).
  // 오늘 기록(today.seen)에 넣지 않는다 → "오늘 n / 10장" 목표에 세지 않는다 (D-2, AS-2).
  function getCheck(id) { return read(`aic:${id}`, null); }

  // 오늘 낼 AI 답 검수 1개 (AC-01: 새 · 복습 합쳐 하루 1개, 사용자 승인 2026-11-24)
  //   복습 날짜가 된 문제가 있으면 가장 급한 것, 없으면 새 문제.
  //   다시 확인할 날(recheck_at)이 지난 문제는 새 문제로 내지 않고, 복습은 그대로 낸다 (AC-13). 내린 문제는 뺀다 (D-6).
  //   돌려주는 값: { id, kind: "review" | "new", done } 또는 null. 같은 날 여러 번 불러도 같은 문제.
  function planCheck(checks) {
    const now = today();
    const t = getToday();
    const done = (id) => getCheck(id)?.last_at === now;
    if (t.aic) {
      const fixed = checks.find((c) => c.id === t.aic);
      if (fixed) return { id: fixed.id, kind: t.aic_kind ?? "new", done: done(fixed.id) };
    }
    const active = checks.filter((c) => !c.retired_at);
    const due = active
      .map((c) => ({ c, rec: getCheck(c.id) }))
      .filter((x) => x.rec && x.rec.next_review_at <= now)
      .sort((a, b) => URGENCY[a.rec.status] - URGENCY[b.rec.status] || a.rec.next_review_at.localeCompare(b.rec.next_review_at));
    let pick = null;
    if (due.length) pick = { id: due[0].c.id, kind: "review" };
    else {
      const fresh = active.find((c) => !getCheck(c.id) && c.recheck_at > now);
      if (fresh) pick = { id: fresh.id, kind: "new" };
    }
    if (!pick) return null;
    t.aic = pick.id;
    t.aic_kind = pick.kind;
    write("today", t);
    return { ...pick, done: false };
  }

  // 용어 카드 링크로 열었을 때 기록할지 (D-5): 처음 푸는 문제이거나 복습 날짜가 된 문제만. 오늘 이미 푼 문제는 연습.
  function shouldRecordCheck(id) {
    const rec = getCheck(id);
    if (!rec) return true;
    return rec.last_at !== today() && rec.next_review_at <= today();
  }

  // AI 답 검수 한 문제 기록 (AC-04 · 06 · 07). chosen: 고른 문장 번호 (몰라요면 null)
  function recordCheck(id, { confidence, correct, chosen = null }) {
    const now = today();
    const prev = getCheck(id) ?? { box: 0, history: [] };
    const status = classify(confidence, correct);
    const box = nextBox(prev.box, status);
    const rec = {
      ...prev,
      box,
      status,
      first_at: prev.first_at ?? now,
      last_at: now,
      next_review_at: addDays(now, intervalFor(box)),
      history: [...prev.history, { at: now, confidence, correct, chosen }].slice(-HISTORY_KEEP),
    };
    write(`aic:${id}`, rec);
    // 일지: 날짜마다 aic[] · aic_misconceptions[] (내 기록 화면의 용어 숫자와 섞이지 않게 따로)
    const log = getLog();
    const day = { ...emptyDay(), ...log[now] };
    day.aic = [...new Set([...(day.aic ?? []), id])];
    if (status === "misconception") day.aic_misconceptions = [...new Set([...(day.aic_misconceptions ?? []), id])];
    log[now] = day;
    write("log", log);
    return { status, record: rec };
  }

  // ----- 오늘의 마무리 (Must #15) -----
  // 하루 학습 끝에 2~3분, 오늘 본 카드를 "다시 읽기"가 아니라 "다시 떠올리기"로 한 번 더 푼다.
  // 순서: 🚨 착각 → 🟠 틀림·헷갈림 → 혼동 쌍이 있는 오늘 용어 → 맞힌 것 2개 (섞어서) → 마지막은 맞힌 카드로 끝내기
  // 마무리 답은 복습 상자(다음 복습 날짜)를 바꾸지 않는다. 같은 날 두 번 올리면 간격 반복이 무너지기 때문이다.
  const WRAP_MAX_HARD = 3;   // 착각·틀림은 최대 3장
  const WRAP_GOOD = 2;       // 맞힌 것 2장

  function planWrap(pairs = [], rnd = Math.random) {
    const t = getToday();
    const done = new Set(t.wrapped ?? []);
    const fresh = (ids) => ids.filter((id) => !done.has(id));
    const seen = fresh(t.seen);
    if (seen.length === 0) return [];

    const hard = [...new Set([...fresh(t.misconceptions), ...fresh(t.wrong)])].slice(0, WRAP_MAX_HARD);
    const goodAll = shuffle(seen.filter((id) => !t.wrong.includes(id)), rnd);
    const hasPair = (id) => pairs.some((p) => p.a === id || p.b === id);
    const pairPick = shuffle(seen.filter((id) => hasPair(id) && !hard.includes(id)), rnd)[0];
    const good = goodAll.filter((id) => id !== pairPick).slice(0, WRAP_GOOD);

    // 틀린 것이 없고 본 카드도 3장보다 적으면 마무리할 것이 거의 없으니 건너뛴다
    if (hard.length === 0 && seen.length < 3) return [];

    const body = shuffle([...hard, ...(pairPick ? [pairPick] : []), ...good.slice(0, -1)], rnd);
    const last = good.at(-1);   // 확실히 맞힐 카드로 끝낸다 (끝이 좋아야 다음 날 다시 온다: 피크엔드 법칙)
    return [...new Set([...body, ...(last ? [last] : [])])];
  }

  // 마무리에서 푼 결과: 오늘 기록과 일지에만 남긴다 (복습 상자는 그대로)
  function practice(id, correct) {
    const status = correct ? "known" : "confused";
    markToday(id, status);
    markLog(today(), id, status, {});
    return status;
  }
  function markWrapped(ids) {
    const t = getToday();
    t.wrapped = [...new Set([...(t.wrapped ?? []), ...ids])];
    write("today", t);
  }

  // ----- 날짜별 학습 일지 (성장 기록용, 지우지 않고 계속 쌓는다) -----
  // fw:v1:log = { "2026-11-11": { seen:[id], new:[id], wrong:[id], misconceptions:[id], corrected:[id], long_term:[id] } }
  // "오늘 기록(today)"은 날짜가 바뀌면 새로 시작하지만, 일지는 날짜마다 남는다. 하루 약 1KB, 1년 약 0.3MB.
  const LOG_FIELDS = ["seen", "new", "wrong", "misconceptions", "corrected", "long_term"];
  const emptyDay = () => Object.fromEntries(LOG_FIELDS.map((f) => [f, []]));
  const BAD = new Set(["confused", "unknown", "misconception"]);

  function getLog() { return read("log", {}); }

  function addToDay(day, id, status, { isNew = false, becameLongTerm = false } = {}) {
    const push = (f) => { if (!day[f].includes(id)) day[f].push(id); };
    push("seen");
    if (isNew) push("new");
    if (BAD.has(status)) push("wrong");
    if (status === "misconception") push("misconceptions");
    if (!BAD.has(status) && day.wrong.includes(id)) push("corrected");
    if (becameLongTerm) push("long_term");
  }

  function markLog(date, id, status, flags) {
    const log = getLog();
    const day = { ...emptyDay(), ...log[date] };
    addToDay(day, id, status, flags);
    log[date] = day;
    write("log", log);
  }

  // 일지가 생기기 전(2026-11-11 이전)에 공부한 날짜를 용어별 이력에서 되살린다. 한 번만 한다.
  function ensureLog(ids) {
    if (read("log_built", false)) return false;
    const log = getLog();
    for (const id of ids) {
      const rec = get(id);
      if (!rec) continue;
      rec.history.forEach((hx, k) => {
        const status = classify(hx.confidence, hx.correct);
        const day = (log[hx.at] = { ...emptyDay(), ...log[hx.at] });
        addToDay(day, id, status, { isNew: k === 0 && !rec.first_at, becameLongTerm: rec.long_term_at === hx.at });
      });
    }
    write("log", log);
    write("log_built", true);
    return true;
  }

  // ----- 성장 통계 (내 기록 화면) -----
  function stats(terms) {
    const log = getLog();
    const dates = Object.keys(log).filter((d) => log[d].seen.length > 0).sort();
    const recs = new Map(terms.map((term) => [term.id, get(term.id)]));

    // 연속 공부일: 오늘(또는 어제)부터 거꾸로 하루도 빠지지 않은 날 수
    let streak = 0;
    let d = log[today()]?.seen.length ? today() : addDays(today(), -1);
    while (log[d]?.seen.length) { streak += 1; d = addDays(d, -1); }

    // 날짜별 누적: 그날까지 본 용어 수, 장기 기억 수
    const firstSeen = new Map();
    const longAt = new Map();
    for (const date of dates) {
      for (const id of log[date].seen) if (!firstSeen.has(id)) firstSeen.set(id, date);
      for (const id of log[date].long_term) if (!longAt.has(id)) longAt.set(id, date);
    }
    for (const [id, rec] of recs) if (rec?.long_term_at && !longAt.has(id)) longAt.set(id, rec.long_term_at);
    const cumulative = dates.map((date) => ({
      date,
      seen: [...firstSeen.values()].filter((x) => x <= date).length,
      longTerm: [...longAt.values()].filter((x) => x <= date).length,
    }));

    const byStage = {};
    for (const term of terms) {
      const s = (byStage[term.stage] ??= { total: 0, seen: 0, known: 0, longTerm: 0 });
      const rec = recs.get(term.id);
      s.total += 1;
      if (rec) s.seen += 1;
      if (rec && (rec.status === "known" || rec.status === "shaky")) s.known += 1;
      if (rec?.long_term_at) s.longTerm += 1;
    }

    const sum = (f) => dates.reduce((n, date) => n + log[date][f].length, 0);
    return {
      log, dates, streak,
      studyDays: dates.length,
      firstDate: dates[0] ?? null,
      seenTerms: [...recs.values()].filter(Boolean).length,
      longTerm: [...recs.values()].filter((r) => r?.long_term_at).length,
      totalChecks: sum("seen"),
      totalCorrected: sum("corrected"),
      totalMisconceptions: sum("misconceptions"),
      cumulative, byStage,
    };
  }

  // ----- 백업: 기록 전체를 파일로 내보내고 다시 가져오기 -----
  // 브라우저 데이터를 지우거나 휴대폰을 바꾸면 기록이 사라지므로, 사용자가 직접 파일로 보관할 수 있게 한다.
  function exportAll() {
    const data = {};
    for (const key of store.keys?.() ?? []) if (key.startsWith(PREFIX)) data[key] = store.get(key);
    return { app: "field-words", format: 1, exported_at: today(), data };
  }
  function importAll(backup) {
    if (backup?.app !== "field-words" || backup.format !== 1 || typeof backup.data !== "object") {
      throw new Error("필드워드 백업 파일이 아닙니다");
    }
    const entries = Object.entries(backup.data).filter(([k, v]) => k.startsWith(PREFIX) && typeof v === "string");
    for (const [, v] of entries) JSON.parse(v);           // 깨진 값이 있으면 아무것도 바꾸지 않는다
    for (const [k, v] of entries) store.set(k, v);
    return entries.length;
  }

  // ----- 오늘 기록 (날짜가 바뀌면 새로 시작) -----
  function getToday() {
    const t = read("today", null);
    if (t && t.date === today()) return t;
    return { date: today(), seen: [], wrong: [], misconceptions: [], corrected: [] };
  }
  function markToday(id, status) {
    const t = getToday();
    const firstToday = !t.seen.includes(id);
    if (firstToday) t.seen.push(id);
    const bad = status === "confused" || status === "unknown" || status === "misconception";
    if (bad && !t.wrong.includes(id)) t.wrong.push(id);
    if (status === "misconception" && !t.misconceptions.includes(id)) t.misconceptions.push(id);
    // 오늘 틀렸던 것을 오늘 다시 맞히면 "바로잡은 것"
    if (!bad && t.wrong.includes(id) && !t.corrected.includes(id)) t.corrected.push(id);
    write("today", t);
    return firstToday;
  }

  function getSettings() { return { ...DEFAULT_SETTINGS, ...read("settings", {}) }; }
  function setSettings(patch) { write("settings", { ...getSettings(), ...patch }); }

  // ----- 오늘 할 카드 목록 만들기 -----
  // 복습 예정 카드를 먼저(급한 상태 순), 남는 자리만큼 새 카드. 오늘 이미 본 카드는 다시 넣지 않는다.
  const URGENCY = { misconception: 0, confused: 1, unknown: 2, shaky: 3, known: 4 };
  // extra: 목표를 채운 뒤 "더 하기"를 눌렀을 때 오늘만 늘리는 장 수
  function plan(terms, { extra = 0 } = {}) {
    const daily_goal = getSettings().daily_goal + extra;
    const t = getToday();
    const now = today();
    const due = [], fresh = [];
    for (const term of terms) {
      if (t.seen.includes(term.id)) continue;
      const rec = get(term.id);
      if (!rec) fresh.push(term);
      else if (rec.next_review_at <= now) due.push({ term, rec });
    }
    due.sort((a, b) =>
      URGENCY[a.rec.status] - URGENCY[b.rec.status] || a.rec.next_review_at.localeCompare(b.rec.next_review_at));
    const left = Math.max(daily_goal - t.seen.length, 0);
    const dueIds = due.map((d) => d.term.id);

    // 새 카드 최소 자리 (2026-11-12 사용자 의견: "어제 본 만큼 복습을 끝내야 새 단어가 나와서 지루하다")
    //   하루 목표의 30%(10장이면 3장)는 새 카드에 남겨 둔다. 새로움이 동기를 지켜 준다.
    //   복습이 밀리면(목표의 2배 넘게 쌓이면) 복습 빚을 막으려고 새 카드는 1장만.
    //   밀려난 복습은 가장 안정된 카드(✅ 앎, 상자가 높은 것)라서 하루 늦어져도 손해가 작다.
    const newToday = t.seen.filter((id) => (get(id)?.first_at ?? today()) === now).length;
    const minNew = dueIds.length > daily_goal * 2 ? 1 : Math.max(1, Math.round(daily_goal * MIN_NEW_RATIO));
    const reserve = Math.min(Math.max(minNew - newToday, 0), fresh.length, left);
    const reviewPart = dueIds.slice(0, left - reserve);
    const newPart = fresh.slice(0, Math.max(left - reviewPart.length, 0)).map((x) => x.id);
    return {
      goal: daily_goal,
      done: t.seen.length,
      queue: interleave(reviewPart, newPart),
      reviewCount: reviewPart.length,
      newCount: newPart.length,
      dueTotal: dueIds.length,
      minutesLeft: Math.ceil(((reviewPart.length + newPart.length) * SECONDS_PER_CARD) / 60),
    };
  }

  // 복습과 새 카드를 섞는다: 복습 2장마다 새 카드 1장 (예: 복 복 새 복 복 새 …)
  // 한쪽을 몰아서 내지 않으면 지루함이 덜하고, 섞어 풀기(교차 학습)가 구별하는 힘을 키운다.
  function interleave(reviews, fresh) {
    const out = [];
    let r = 0, f = 0;
    while (r < reviews.length || f < fresh.length) {
      for (let k = 0; k < 2 && r < reviews.length; k++) out.push(reviews[r++]);
      if (f < fresh.length) out.push(fresh[f++]);
    }
    return out;
  }

  // ----- 학습 경로 (2026-12-10, 요구 "FDE 입문 경로", 설계 docs/flows.md 10절, ADR-0011) -----
  // 저장하는 것은 켜짐 · 경로 id · 고른 마디뿐이다. 진행(본 카드, 장기 기억)은 복습 기록에서 매번 계산한다 (DP-3).
  // 경로는 새 카드의 순서만 바꾼다. 복습 규칙과 하루 목표는 그대로다 (AC-210).
  const PATH_OFF = { on: false, path: null, section: null };   // 처음엔 꺼짐 (AC-214, AS-202)
  function getPath() { return { ...PATH_OFF, ...read("path", {}) }; }
  // localStorage를 못 쓰면 store가 메모리에 둔다 (AC-218)
  function setPath(patch) {
    const next = { ...getPath(), ...patch, updated_at: today() };
    write("path", next);
    return next;
  }

  // 대체된 용어(replaced_by)는 새 용어로 따라가고, 모르는 id는 null (AC-204, AC-205)
  // byId: id → 용어 (대체된 용어 포함). Map 또는 보통 객체.
  function resolveId(id, byId) {
    const look = (k) => (byId instanceof Map ? byId.get(k) : byId[k]);
    let t = look(id);
    for (let hop = 0; t?.replaced_by && hop < 5; hop++) t = look(t.replaced_by);
    return t && !t.replaced_by ? t.id : null;
  }

  // 마디마다 진행: { sections:[{id,title,ids,total,seen,longTerm,fresh}], current, done, total, seen, longTerm, seenPct, longPct }
  //   current: 손으로 고른 마디에 새 카드가 남았으면 그 마디, 아니면 새 카드가 남은 첫 마디 (AC-207, AS-204). 없으면 null.
  //   한 경로 안에서 같은 용어(대체 뒤 같아진 것 포함)는 처음 나온 마디에서만 센다.
  function pathProgress(path, byId, chosen = getPath().section) {
    const used = new Set();
    const sections = path.sections.map((sec) => {
      const ids = [];
      for (const raw of sec.terms) {
        const id = resolveId(raw, byId);
        if (id && !used.has(id)) { used.add(id); ids.push(id); }
      }
      const recs = ids.map((id) => get(id));
      const seen = recs.filter(Boolean).length;
      return { id: sec.id, title: sec.title, ids, total: ids.length, seen,
               longTerm: recs.filter((r) => r?.long_term_at).length, fresh: ids.length - seen };
    });
    const pick = sections.find((x) => x.id === chosen && x.fresh > 0) ?? sections.find((x) => x.fresh > 0) ?? null;
    const sum = (f) => sections.reduce((n, x) => n + x[f], 0);
    const total = sum("total"), seen = sum("seen"), longTerm = sum("longTerm");
    const pct = (n) => (total ? Math.round((n / total) * 100) : 0);
    return { sections, current: pick?.id ?? null, done: !pick, total, seen, longTerm, seenPct: pct(seen), longPct: pct(longTerm) };
  }

  // 오늘의 학습에 넘길 용어 순서 (AC-209, AC-211, AC-212)
  //   지금 마디의 안 본 카드 → 뒤 마디들 → 앞 마디들 → 나머지 용어(원래 순서). plan은 이 순서대로 새 카드를 꺼낸다.
  //   돌려주는 값: { terms, active, current, done }. 경로가 꺼져 있거나 못 찾으면 terms를 그대로 돌려준다.
  function pathOrder(terms, paths = [], byId = {}) {
    const st = getPath();
    const path = st.on ? paths.find((p) => p.id === st.path) : null;
    if (!path) return { terms, active: false, current: null, done: false };
    const prog = pathProgress(path, byId, st.section);
    if (prog.done) return { terms, active: true, current: null, done: true };
    const k = prog.sections.findIndex((x) => x.id === prog.current);
    const rotated = [...prog.sections.slice(k), ...prog.sections.slice(0, k)];
    const inTerms = new Map(terms.map((x) => [x.id, x]));
    const first = [];
    for (const sec of rotated) for (const id of sec.ids) if (!get(id) && inTerms.has(id)) first.push(inTerms.get(id));
    const picked = new Set(first.map((x) => x.id));
    return { terms: [...first, ...terms.filter((x) => !picked.has(x.id))], active: true, current: prog.current, done: false };
  }

  // ----- 현황: 상태별 개수 -----
  function counts(terms) {
    const c = { known: 0, shaky: 0, confused: 0, misconception: 0, unknown: 0, longTerm: 0, unseen: 0 };
    for (const term of terms) {
      const rec = get(term.id);
      if (!rec) { c.unseen += 1; continue; }
      c[rec.status] += 1;
      if (rec.long_term_at) c.longTerm += 1;
    }
    return c;
  }

  // ----- 확인 문제 만들기 (퀴즈 사다리) -----
  // 상자 0~2: 용어 → 뜻 고르기 / 상자 3 이상: 뜻 → 용어 고르기
  // 오답 보기(그럴듯한 틀린 보기): 혼동 쌍 → 같은 단계·같은 등급 → 같은 단계 → 나머지
  // force: 문제 종류를 정해서 낼 때 (오늘의 마무리는 한 칸 쉬운 "def"로 낸다)
  function makeQuiz(term, terms, pairs, rnd = Math.random, force = null) {
    const rec = get(term.id);
    const kind = force ?? ((rec?.box ?? 0) >= 3 ? "term" : "def");
    const others = terms.filter((x) => x.id !== term.id);
    const pairIds = pairs.filter((p) => p.a === term.id || p.b === term.id).map((p) => (p.a === term.id ? p.b : p.a));

    const pick = [];
    const add = (list) => { for (const x of shuffle(list, rnd)) if (pick.length < 3 && !pick.includes(x)) pick.push(x); };
    add(others.filter((x) => pairIds.includes(x.id)));
    add(others.filter((x) => x.stage === term.stage && x.level === term.level));
    add(others.filter((x) => x.stage === term.stage));
    add(others);

    const options = shuffle([term, ...pick], rnd).map((x) => ({ id: x.id, correct: x.id === term.id }));
    return { kind, options, pairIds };
  }

  function shuffle(list, rnd) {
    const a = [...list];
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(rnd() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  }

  return {
    classify, nextBox, intervalFor, record, get, getToday, getSettings, setSettings,
    plan, counts, makeQuiz, today, addDays, useStore, useClock,
    getLog, ensureLog, stats, exportAll, importAll, planWrap, practice, markWrapped,
    getCheck, planCheck, shouldRecordCheck, recordCheck,
    getPath, setPath, resolveId, pathProgress, pathOrder,
    INTERVALS, MAINTAIN_BOX,
  };
})();

if (typeof module !== "undefined") module.exports = Review;
