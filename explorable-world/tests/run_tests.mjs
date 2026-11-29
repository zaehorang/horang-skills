#!/usr/bin/env node
// 표준 라이브러리 node:test. 네트워크 없음, 임시 폴더만 쓴다.   node tests/run_tests.mjs
// check_world.mjs · new_world.mjs 를 실제로 실행해 종료 코드와 ✗/? 줄로 판정한다.
// 경계 테스트는 기준 바로 안/밖 쌍으로 만든다 (예: tip 90자는 통과, 91자는 권고).
import test, { after } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { cpSync, existsSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const CHECK = join(ROOT, "scripts", "check_world.mjs");
const NEW = join(ROOT, "scripts", "new_world.mjs");
const ENGINE = readdirSync(join(ROOT, "engine")).sort();
const TOPIC = ["world.js", "content.js", "world.css"];

const tmps = [];
after(() => tmps.forEach(d => rmSync(d, { recursive: true, force: true })));
const tmp = () => { const d = mkdtempSync(join(tmpdir(), "ew-")); tmps.push(d); return d; };
const node = (script, args) => spawnSync(process.execPath, [script, ...args], { encoding: "utf8" });

// 템플릿으로 새 세계를 만든다. 이후 edit 로 한 곳씩 망가뜨린다.
function makeWorld(from) {
  const d = join(tmp(), "w");
  const r = node(NEW, from ? [d, "--from", from] : [d]);
  assert.equal(r.status, 0, r.stdout + r.stderr);
  return d;
}
function edit(dir, file, old, neu) {
  const p = join(dir, file), t = readFileSync(p, "utf8");
  assert.equal(t.split(old).length - 1, 1, `${file} 에서 정확히 한 번 나와야 함: ${old}`);
  writeFileSync(p, t.replace(old, neu));
}
function check(dir) {
  const r = node(CHECK, [dir]);
  const lines = r.stdout.split("\n");
  return {
    code: r.status, out: r.stdout,
    fails: lines.filter(l => l.startsWith("  ✗ ")),
    warns: lines.filter(l => l.startsWith("  ? ")),
  };
}
const has = (list, sub) => list.some(l => l.includes(sub));
function assertFails(dir, sub) {
  const r = check(dir);
  assert.equal(r.code, 1, r.out);
  assert.ok(has(r.fails, sub), `✗ '${sub}' 가 없음:\n${r.out}`);
  return r;
}
function assertWarns(dir, sub, yes = true) {
  const r = check(dir);
  assert.equal(r.code, 0, r.out);                       // 권고만으로는 실패하지 않는다
  assert.equal(has(r.warns, sub), yes, `? '${sub}' ${yes ? "있어야" : "없어야"} 함:\n${r.out}`);
}

// ── 통과 쪽: 기준 예시 ────────────────────────────────────
test("examples/k8s-harbor 는 통과하고 권고도 없다 (엔진이 최신본과 같다)", () => {
  const r = check(join(ROOT, "examples", "k8s-harbor"));
  assert.equal(r.code, 0, r.out);
  assert.match(r.out, /^OK /);
  assert.deepEqual(r.warns, [], r.out);
});

test("new_world 로 만든 최소 템플릿은 통과한다 (권고는 TODO · 미사용 부품 2개뿐)", () => {
  const r = check(makeWorld());
  assert.equal(r.code, 0, r.out);
  assert.equal(r.warns.length, 2, r.out);
  assert.ok(has(r.warns, "TODO 가 남아 있음"));
  assert.ok(has(r.warns, "desk(접수 창구)"));
});

test("--from examples/k8s-harbor 로 만든 세계도 통과한다", () => {
  const r = check(makeWorld("examples/k8s-harbor"));
  assert.equal(r.code, 0, r.out);
  assert.deepEqual(r.warns, [], r.out);
});

// ── 실패 쪽: 일부러 깨뜨린 세계 ───────────────────────────
test("파일이 없으면 실패 (엔진 파일 · 주제 파일 각각)", () => {
  for (const f of ["world.js", "gsap.min.js", "index.html"]) {
    const d = makeWorld(); rmSync(join(d, f));
    assertFails(d, `파일 없음: ${f}`);
  }
});

test("문법 오류는 파일 이름과 함께 실패", () => {
  for (const f of ["content.js", "world.js", "engine.js"]) {
    const d = makeWorld(); writeFileSync(join(d, f), readFileSync(join(d, f), "utf8") + "\nvar = ;");
    const r = assertFails(d, `${f} 문법 오류`);
    assert.equal(r.fails.length, 1, r.out);              // 문법이 깨지면 뒤 단계로 가지 않고 거기서 멈춘다
  }
});

test("불러올 때 DOM 을 건드리면 실패", () => {
  const d = makeWorld();
  edit(d, "world.js", "window.WORLD = {", "document.body.style.x = 1;\nwindow.WORLD = {");
  assertFails(d, "world.js 실행 오류");
});

test("window.CONTENT · window.WORLD 를 정의하지 않으면 실패", () => {
  let d = makeWorld(); edit(d, "content.js", "window.CONTENT = {", "window.NOPE = {");
  assertFails(d, "window.CONTENT 를 정의하지 않음");
  d = makeWorld(); edit(d, "world.js", "window.WORLD = {", "window.NOPE = {");
  assertFails(d, "window.WORLD 를 정의하지 않음");
});

test("CONTENT 필수 필드가 없으면 실패", () => {
  let d = makeWorld(); edit(d, "content.js", '  subtitle:"요청 하나가 처리되기까지",\n', "");
  assert.equal(check(d).code, 0);                       // subtitle 은 필수가 아니다
  d = makeWorld(); edit(d, "content.js", 'title:"작은 마을",', "");
  assertFails(d, "CONTENT.title 없음");
  d = makeWorld(); edit(d, "content.js", 'body:"<b>창구</b>', 'bodi:"<b>창구</b>');
  assertFails(d, "CONTENT.intro.body 없음");
});

test("actor 필드 형태가 틀리면 실패", () => {
  let d = makeWorld(); edit(d, "content.js", 'name:"작업장", real:"Worker"', 'name:"작업장", real:7');
  assertFails(d, "actors.worker.real 가 문자열이 아님");
  d = makeWorld(); edit(d, "content.js", 'talks:[["접수 창구","HTTP","요청 받기 · 결과 돌려주기"]]', 'talks:[["접수 창구","HTTP"]]');
  assertFails(d, "actors.worker.talks");
  d = makeWorld(); edit(d, "content.js", 'steps:["요청 받기","처리","결과 응답"]', "steps:[]");
  assertFails(d, "actors.worker.steps");
  d = makeWorld(); edit(d, "content.js", 'xr:[{l:"처리 로그", code:"order-7f3a2 created  <span class=\'g\'>200 OK</span>"}]', 'xr:[{l:"처리 로그"}]');
  assertFails(d, "actors.worker.xr");
});

test("talks 는 정확히 3칸이어야 한다 (2칸 · 4칸 실패, 3칸 통과)", () => {
  const old = 'talks:[["접수 창구","HTTP","요청 받기 · 결과 돌려주기"]]';
  for (const bad of ['["접수 창구","HTTP"]', '["접수 창구","HTTP","a","b"]']) {
    const d = makeWorld(); edit(d, "content.js", old, `talks:[${bad}]`);
    assertFails(d, "actors.worker.talks");
  }
});

test("myth 가 없으면 권고만 (실패 아님)", () => {
  const d = makeWorld();
  edit(d, "content.js", '    myth:"작업장은 하나뿐이다? — 보통 여러 개를 두고 나눠 받아요." }', "    x:1 }");
  assertWarns(d, "actors.worker.myth 없음");
});

test("사건 ↔ 장면: id 없음 · 중복 · 장면 없음 · beats 개수 불일치", () => {
  let d = makeWorld(); edit(d, "content.js", "beats:SEND_BEATS}\n  ],", "beats:SEND_BEATS},\n {title:'x'}\n  ],");
  assertFails(d, "events 항목에 id 없음");
  d = makeWorld(); edit(d, "content.js", "beats:SEND_BEATS}\n  ],", "beats:SEND_BEATS},\n {id:'send', ready:false}\n  ],");
  assertFails(d, "events id 중복: send");
  d = makeWorld(); edit(d, "content.js", "beats:SEND_BEATS}\n  ],", "beats:SEND_BEATS},\n {id:'other', beats:SEND_BEATS}\n  ],");
  assertFails(d, "사건 'other' 의 장면이 world.js scenes 에 없음");
  d = makeWorld(); edit(d, "content.js", "beats:SEND_BEATS}", "beats:[]}");
  assertFails(d, "beats 비어 있음");
  // 개수 쌍: 장면 함수가 beats 보다 하나 많아도 · 하나 적어도 실패, 같으면 통과
  d = makeWorld(); edit(d, "content.js", "beats:SEND_BEATS}", "beats:SEND_BEATS.concat(SEND_BEATS[0])}");
  assertFails(d, "beats 3개 ↔ 장면 함수 2개");
  d = makeWorld(); edit(d, "content.js", "beats:SEND_BEATS}", "beats:SEND_BEATS.slice(0,1)}");
  assertFails(d, "beats 1개 ↔ 장면 함수 2개");
});

test("ready:false 사건은 장면이 없어도 된다", () => {
  const d = makeWorld();
  edit(d, "content.js", "beats:SEND_BEATS}\n  ],", "beats:SEND_BEATS},\n {id:'later', title:'나중', ready:false}\n  ],");
  assert.equal(check(d).code, 0);
});

test("장면(beat) 필드: actor 없음 · text 없음 · xray 없음/불완전", () => {
  let d = makeWorld(); edit(d, "content.js", '{ actor:"client",', '{ actor:"ghost",');
  assertFails(d, "send[1]: actor 'ghost' 가 actors 에 없음");
  d = makeWorld(); edit(d, "content.js", '    text:"요청하는 사람이 요청서를 <b>접수 창구</b>로 보내요.",\n', "");
  assertFails(d, "send[1]: text 없음");
  d = makeWorld(); edit(d, "content.js", 'xray:[{l:"실제 요청", code:"POST /orders HTTP/1.1\\nHost: api.example.com"}]', "xray:[]");
  assertFails(d, "send[1]: xray");
  d = makeWorld(); edit(d, "content.js", 'xray:[{l:"실제 요청", code:"POST /orders HTTP/1.1\\nHost: api.example.com"}]', 'xray:[{l:"실제 요청"}]');
  assertFails(d, "send[1]: xray");
});

test("world.js 가 쓰는 actor 가 actors 에 없으면 실패 (act 호출 · data-actor 둘 다)", () => {
  let d = makeWorld(); edit(d, "world.js", 'act(L.front, "client", "요청하는 사람")', 'act(L.front, "ghost", "요청하는 사람")');
  assertFails(d, "world.js 가 쓰는 actor 'ghost'");
  d = makeWorld(); edit(d, "world.js", "window.WORLD = {", 'var g = {"data-actor":"ghost"};\nwindow.WORLD = {');
  assertFails(d, "world.js 가 쓰는 actor 'ghost'");
  d = makeWorld(); edit(d, "world.js", "window.WORLD = {", 'var g = {"data-actor":"client"};\nwindow.WORLD = {');
  assert.equal(check(d).code, 0);
});

test("WORLD.reset 이 없으면 실패", () => {
  const d = makeWorld(); edit(d, "world.js", "reset:function", "rst:function");
  assertFails(d, "WORLD.reset 없음");
});

test("지도에 클릭할 물체가 없는 actor 는 권고만", () => {
  const d = makeWorld();
  edit(d, "content.js", "var SEND_BEATS", 'ACTORS.extra = Object.assign({}, ACTORS.worker, {name:"추가"});\nvar SEND_BEATS');
  assertWarns(d, "actors.extra 는 지도에 클릭할 물체가 없음");
});

test("names.patterns: 잘못된 정규식 · parts 함수 없음은 실패", () => {
  let d = makeWorld(); edit(d, "content.js", 're:"order-[0-9a-f]{5}"', 're:"order-[0-9a-f"');
  assertFails(d, "names.patterns 정규식 오류");
  d = makeWorld(); edit(d, "content.js", "parts:function(m){", 'parts:"x", zz:function(m){');
  assertFails(d, "에 parts 함수 없음");
});

// ── 권고 경계: 기준 바로 안(통과) / 바로 밖(권고) ─────────
function withText(file, old, len) { const d = makeWorld(); edit(d, file, old, "가".repeat(len)); return d; }

test("tip 길이 경계: 90자는 조용, 91자는 권고", () => {
  const old = "넘겨받은 요청을 실제로 처리하는 곳이에요.";
  assertWarns(withText("content.js", old, 90), "actors.worker.tip", false);
  assertWarns(withText("content.js", old, 91), "actors.worker.tip 91자");
});

test("what 길이 경계: 260자는 조용, 261자는 권고", () => {
  const old = "창구가 넘긴 요청을 <b>실제로 처리</b>하고 결과를 돌려줘요.";
  assertWarns(withText("content.js", old, 260), "actors.worker.what", false);
  assertWarns(withText("content.js", old, 261), "actors.worker.what 261자");
});

test("자막 길이 경계: 170자는 조용, 171자는 권고 (태그는 세지 않음)", () => {
  const old = "요청하는 사람이 요청서를 <b>접수 창구</b>로 보내요.";
  assertWarns(withText("content.js", old, 170), "send[1]: 자막", false);
  assertWarns(withText("content.js", old, 171), "send[1]: 자막 171자");
  const d = makeWorld(); edit(d, "content.js", old, "<b>" + "가".repeat(170) + "</b>");
  assertWarns(d, "send[1]: 자막", false);
});

test("steps 개수 경계: 8개는 조용, 9개는 권고", () => {
  const old = 'steps:["요청 받기","처리","결과 응답"]';
  const steps = n => `steps:[${Array.from({ length: n }, (_, i) => `"s${i}"`)}]`;
  let d = makeWorld(); edit(d, "content.js", old, steps(8));
  assertWarns(d, "actors.worker.steps", false);
  d = makeWorld(); edit(d, "content.js", old, steps(9));
  assertWarns(d, "actors.worker.steps 9개");
});

test("사건 장면 개수 경계: 9개는 조용, 10개는 권고", () => {
  const make = n => {
    const d = makeWorld();
    edit(d, "content.js", "beats:SEND_BEATS}", `beats:Array.from({length:${n}},function(_,i){return SEND_BEATS[i%2];})}`);
    edit(d, "world.js", "window.WORLD = {", "var WORLD = window.WORLD = {");
    edit(d, "world.js", "\n})();", `\nvar s = WORLD.scenes.send; WORLD.scenes.send = Array.from({length:${n}}, function(_, i){ return s[i%2]; });\n})();`);
    return d;
  };
  assertWarns(make(9), "장면 9개", false);
  assertWarns(make(10), "사건 'send' 장면 10개");
});

test("names.examples 가 없으면 권고", () => {
  const d = makeWorld(); edit(d, "content.js", '    examples:{o:"POST", c:"api.example.com", a:"order-7f3a2"},\n', "");
  assertWarns(d, "names.examples 없음");
});

test("TODO 는 content.js · world.js 어디에 남아도 권고", () => {
  let d = makeWorld(); edit(d, "content.js", "/* TODO(내용)", "/* (내용)");
  assertWarns(d, "TODO 가 남아 있음");                 // world.js 에 남음
  d = makeWorld(); edit(d, "world.js", "/* TODO(세계관)", "/* (세계관)");
  assertWarns(d, "TODO 가 남아 있음");                 // content.js 에 남음
  d = makeWorld(); edit(d, "content.js", "/* TODO(내용)", "/* (내용)"); edit(d, "world.js", "/* TODO(세계관)", "/* (세계관)");
  assertWarns(d, "TODO 가 남아 있음", false);
});

test("공식 용어처럼 보이는 예시 파일 이름은 권고 (web.yaml 은 권고, order.yaml 은 조용)", () => {
  let d = makeWorld(); edit(d, "content.js", "작은 마을", "web.yaml 마을");
  assertWarns(d, "예시 파일·리소스 이름");
  d = makeWorld(); edit(d, "content.js", "작은 마을", "order.yaml 마을");
  assertWarns(d, "예시 파일·리소스 이름", false);
  for (const n of ["app", "test", "foo", "bar"]) {
    d = makeWorld(); edit(d, "content.js", "작은 마을", `${n}.yaml 마을`);
    assertWarns(d, "예시 파일·리소스 이름");
  }
});

test("엔진 파일이 스킬 최신본과 다르면 권고 (실패 아님)", () => {
  const d = makeWorld(); writeFileSync(join(d, "iso.js"), readFileSync(join(d, "iso.js"), "utf8") + "\n// local edit\n");
  assertWarns(d, "엔진 파일이 스킬 최신본과 다름: iso.js");
});

// ── 이름 일관성 (9번) ─────────────────────────────────────
const XR_OLD = '{l:"처리 로그", code:"order-7f3a2 created  <span class=\'g\'>200 OK</span>"}';
const xr = code => `{l:"처리 로그", code:"${code}"}`;

test("규칙에 안 걸리는 이름이 xr 코드에 있으면 권고, 규칙에 넣으면 조용", () => {
  let d = makeWorld(); edit(d, "content.js", XR_OLD, xr("pod web-1a2b3-x9y8z ready"));
  assertWarns(d, "'web-1a2b3-x9y8z'");
  d = makeWorld(); edit(d, "content.js", XR_OLD, xr("pod web-1a2b3-x9y8z ready"));
  edit(d, "content.js", 'custom:{"api.example.com":"c",', 'custom:{"web-1a2b3-x9y8z":"c", "api.example.com":"c",');
  assertWarns(d, "web-1a2b3-x9y8z", false);
});

test("대시 식별자는 숫자가 든 조각이 있어야 이름으로 본다 (foo-b2 는 권고, foo-bar 는 조용)", () => {
  let d = makeWorld(); edit(d, "content.js", XR_OLD, xr("run foo-b2"));
  assertWarns(d, "'foo-b2'");
  d = makeWorld(); edit(d, "content.js", XR_OLD, xr("run foo-bar"));
  assertWarns(d, "foo-bar", false);
});

test("호스트명도 규칙에 안 걸리면 권고, 태그 속 속성은 세지 않는다", () => {
  let d = makeWorld(); edit(d, "content.js", XR_OLD, xr("curl shop.example.com"));
  assertWarns(d, "'shop.example.com'");
  d = makeWorld(); edit(d, "content.js", XR_OLD, xr("<span class='web-1a2b3-x9y8z'>ok</span>"));
  assertWarns(d, "web-1a2b3-x9y8z", false);
});

test("경로 안의 이름(/…/web-1a2b3-x9y8z)은 이름 후보로 세지 않는다", () => {
  const d = makeWorld(); edit(d, "content.js", XR_OLD, xr("cat /var/web-1a2b3-x9y8z"));
  assertWarns(d, "web-1a2b3-x9y8z", false);
});

test("names.auto 에 있는 이름은 규칙에 걸린 것으로 본다", () => {
  const d = makeWorld(); edit(d, "content.js", XR_OLD, xr("pod web-1a2b3-x9y8z ready"));
  edit(d, "content.js", "auto:{}", 'auto:{"web-1a2b3-x9y8z":"a"}');
  assertWarns(d, "web-1a2b3-x9y8z", false);
});

test("beat 의 xray 코드도 같은 규칙으로 본다", () => {
  const d = makeWorld();
  edit(d, "content.js", 'code:"POST /orders HTTP/1.1\\nHost: api.example.com"', 'code:"POST /orders HTTP/1.1\\nHost: shop.example.com"');
  assertWarns(d, "send[1].xray[0]");
});

test("규칙 밖 이름이 9개 이상이면 8개만 풀어 쓰고 나머지는 개수로 알린다", () => {
  const names = Array.from({ length: 9 }, (_, i) => `h${i}-a${i}b`).join(" ");
  const d = makeWorld(); edit(d, "content.js", XR_OLD, xr(names));
  const r = check(d);
  assert.equal(r.code, 0, r.out);
  assert.equal(r.warns.filter(w => w.includes("names 규칙")).length, 8, r.out);
  assert.ok(has(r.warns, "규칙 밖 이름이 1개 더 있음"), r.out);
});

// ── 주인공이 없는 부품 (10번) ─────────────────────────────
const DESK = 'desk:{ name:"접수 창구", real:"API Gateway",';
const DESK_TIP = "모든 요청이 처음 도착하는 곳이에요.";
const withLater = d => edit(d, "content.js", "beats:SEND_BEATS}\n  ],", "beats:SEND_BEATS},\n {id:'later', title:'예약 보내기', ready:false}\n  ],");

test("장면에서 한 번도 주인공이 아닌 부품은 권고 · hero:false 면 조용", () => {
  let d = makeWorld(); assertWarns(d, "desk(접수 창구)");
  d = makeWorld(); edit(d, "content.js", DESK, 'desk:{ hero:false, name:"접수 창구", real:"API Gateway",');
  assertWarns(d, "desk(", false);
});

test("준비 중 사건의 beats 에 나오는 것은 주인공으로 치지 않는다", () => {
  const d = makeWorld();
  edit(d, "content.js", "beats:SEND_BEATS}\n  ],", "beats:SEND_BEATS},\n {id:'later', title:'나중', ready:false, beats:[{actor:'desk'}]}\n  ],");
  assertWarns(d, "desk(접수 창구)");
});

test("준비 중 사건 제목이 tip 에 통째로 있으면 조용 (일부만 있으면 권고)", () => {
  let d = makeWorld(); withLater(d); edit(d, "content.js", DESK_TIP, "예약 보내기 때 쓰는 곳이에요.");
  assertWarns(d, "desk(", false);
  d = makeWorld(); withLater(d); edit(d, "content.js", DESK_TIP, "예약 때 쓰는 곳이에요.");
  assertWarns(d, "desk(접수 창구)");
});

// ── new_world.mjs ─────────────────────────────────────────
const sameFile = (a, b) => readFileSync(a).equals(readFileSync(b));

test("new_world: 엔진 6개 + 주제 3개를 만들고 엔진은 스킬 최신본과 같다", () => {
  const d = makeWorld();
  assert.deepEqual(ENGINE.length, 6);
  for (const f of ENGINE) assert.ok(sameFile(join(d, f), join(ROOT, "engine", f)), f);
  for (const f of TOPIC) assert.ok(sameFile(join(d, f), join(ROOT, "template", f)), f);
});

test("new_world --engine-only: 주제 파일을 건드리지 않고 엔진만 덮어쓴다", () => {
  const d = makeWorld();
  for (const f of TOPIC) writeFileSync(join(d, f), `// 내가 쓴 ${f}\n`);
  writeFileSync(join(d, "notes.txt"), "메모");
  writeFileSync(join(d, "engine.js"), "// 낡은 엔진");
  const before = Object.fromEntries(TOPIC.map(f => [f, readFileSync(join(d, f), "utf8")]));
  const r = node(NEW, [d, "--engine-only"]);
  assert.equal(r.status, 0, r.stderr);
  for (const f of TOPIC) assert.equal(readFileSync(join(d, f), "utf8"), before[f], f);
  assert.equal(readFileSync(join(d, "notes.txt"), "utf8"), "메모");
  assert.ok(sameFile(join(d, "engine.js"), join(ROOT, "engine", "engine.js")));
  assert.ok(!/복사|유지/.test(r.stdout), r.stdout);
});

test("new_world --engine-only: 주제 파일이 없는 폴더에도 새로 만들지 않는다", () => {
  const d = join(tmp(), "empty");
  const r = node(NEW, [d, "--engine-only"]);
  assert.equal(r.status, 0, r.stderr);
  for (const f of ENGINE) assert.ok(existsSync(join(d, f)), f);
  for (const f of TOPIC) assert.ok(!existsSync(join(d, f)), f);
});

test("new_world (기본): 있는 주제 파일은 유지하고 없는 것만 채운다", () => {
  const d = makeWorld();
  writeFileSync(join(d, "world.js"), "// 내 세계");
  rmSync(join(d, "world.css"));
  const r = node(NEW, [d]);
  assert.equal(r.status, 0, r.stderr);
  assert.equal(readFileSync(join(d, "world.js"), "utf8"), "// 내 세계");
  assert.ok(sameFile(join(d, "world.css"), join(ROOT, "template", "world.css")));
  assert.match(r.stdout, /유지\s+world\.js/);
  assert.match(r.stdout, /복사\s+world\.css/);
});

test("new_world --from examples/k8s-harbor: 그 예시의 주제 파일을 복사한다", () => {
  const d = makeWorld("examples/k8s-harbor");
  for (const f of TOPIC) assert.ok(sameFile(join(d, f), join(ROOT, "examples", "k8s-harbor", f)), f);
});

test("new_world: 대상 폴더는 플래그 앞뒤 어디에 와도 된다", () => {
  for (const mk of [d => [d, "--from", "template"], d => ["--from", "template", d], d => ["--engine-only", d]]) {
    const d = join(tmp(), "w");
    const r = node(NEW, mk(d));
    assert.equal(r.status, 0, r.stderr);
    assert.ok(existsSync(join(d, "engine.js")));
  }
});

test("new_world: 대상이 없거나 출발점이 없으면 종료 코드 2", () => {
  let r = node(NEW, []);
  assert.equal(r.status, 2);
  assert.match(r.stderr, /사용법/);
  r = node(NEW, [join(tmp(), "w"), "--from", "nowhere"]);
  assert.equal(r.status, 2);
  assert.match(r.stderr, /없는 출발점/);
});

test("check_world: 낡은 엔진을 --engine-only 로 갱신하면 권고가 사라지고 주제 파일은 그대로다", () => {
  const d = makeWorld();
  const fresh = check(d);
  const topic = Object.fromEntries(TOPIC.map(f => [f, readFileSync(join(d, f), "utf8")]));
  for (const f of ENGINE) writeFileSync(join(d, f), readFileSync(join(d, f), "utf8") + "\n// 낡음\n");
  const stale = check(d);
  assert.equal(stale.warns.filter(w => w.includes("엔진 파일이 스킬 최신본과 다름")).length, ENGINE.length, stale.out);
  const r = node(NEW, [d, "--engine-only"]);
  assert.equal(r.status, 0, r.stderr);
  for (const f of ENGINE) assert.ok(sameFile(join(d, f), join(ROOT, "engine", f)), f);
  for (const f of TOPIC) assert.equal(readFileSync(join(d, f), "utf8"), topic[f], f);
  assert.deepEqual(check(d), fresh);
});
