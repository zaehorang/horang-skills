#!/usr/bin/env node
// check-svg.mjs 가 조용히 깨지는 SVG를 잡고, 정상 SVG는 통과시키는지 본다.
// 표준 라이브러리(node:test)만 쓴다. 임시 폴더만 쓴다.   node tests/run_tests.mjs
// fixture는 커밋하지 않는다. assets/template.svg와 references/patterns.md의 조각에 변형을 가해 만든다.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const CHECK = join(ROOT, 'scripts', 'check-svg.mjs');
const TEMPLATE = readFileSync(join(ROOT, 'assets', 'template.svg'), 'utf8');
const MOTION_RULE = '<style>@media (prefers-reduced-motion: reduce) { .motion { display: none } }</style>\n';
const dir = mkdtempSync(join(tmpdir(), 'check-svg-'));
let n = 0;

function run(svg) {
  const file = join(dir, `t${n++}.svg`);
  writeFileSync(file, svg);
  const r = spawnSync(process.execPath, [CHECK, file], { encoding: 'utf8' });
  return { code: r.status, out: r.stdout };
}
const wrap = (body) => `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 920 460"><rect width="920" height="460" fill="#fff"/>\n${body}</svg>\n`;
const swap = (from, to) => {
  assert.ok(TEMPLATE.includes(from), `template에 "${from}"이 없다`);
  return TEMPLATE.replace(from, to);
};

test('template은 error와 warning 없이 통과한다', () => {
  const r = run(TEMPLATE);
  assert.equal(r.code, 0, r.out);
  assert.match(r.out, /0 errors, 0 warnings/);
});

test('patterns.md의 조각은 모두 통과한다', () => {
  const md = readFileSync(join(ROOT, 'references', 'patterns.md'), 'utf8');
  const snippets = [...md.matchAll(/```svg\n([\s\S]*?)```/g)].map((m) => m[1]);
  assert.equal(snippets.length, 10); // 공통 reduced-motion 규칙 1 + 패턴 9
  for (const s of snippets) {
    const withRule = /prefers-reduced-motion/.test(s) ? s : MOTION_RULE + s; // 조각마다 공통 규칙을 붙여 본다
    const r = run(wrap(withRule));
    assert.equal(r.code, 0, s.slice(0, 80));
    if (/<animate|animation:/.test(s)) assert.match(r.out, /0 warnings/, r.out); // 모든 움직임이 .motion 안에 있다
  }
});

const broken = [
  ['xmlns 누락', () => swap(' xmlns="http://www.w3.org/2000/svg"', ''), /missing xmlns/],
  ['viewBox 누락', () => swap(' viewBox="0 0 920 350"', ''), /missing viewBox/],
  ['values와 keyTimes 개수 불일치', () => swap('values="190;334;478;622;766"', 'values="190;334;478;622"'), /4 values but 5 keyTimes/],
  ['keySplines 개수 불일치', () => swap('0 0 1 1;0 0 1 1" dur="5s"', '0 0 1 1" dur="5s"'), /need 10 keySplines, found 9/],
  ['keyTimes가 0에서 시작하지 않음', () => swap('keyTimes="0;0.03;0.94;0.98;1"', 'keyTimes="0.01;0.03;0.94;0.98;1"'), /must start at 0/],
  ['spline인데 keyTimes가 1로 안 끝남', () => swap('keyTimes="0;0.03;0.94;0.98;1"', 'keyTimes="0;0.03;0.94;0.98;0.995"'), /must end at 1/],
  ['dur 누락', () => swap(' calcMode="discrete" dur="5s" repeatCount="indefinite"/></rect>', ' calcMode="discrete" repeatCount="indefinite"/></rect>'), /missing dur/],
  ['script', () => swap('</svg>', '<script>alert(1)</script></svg>'), /<script> never runs/],
  ['이벤트 속성', () => swap('<rect width="920"', '<rect onclick="x()" width="920"'), /event handler/],
  ['외부 이미지', () => swap('</svg>', '<image href="https://example.com/a.png"/></svg>'), /external resource/],
  ['외부 CSS', () => swap('<style>', '<style>@import url("https://example.com/a.css");'), /external CSS/],
  ['xmlns:xlink 없이 xlink:href', () => swap('</svg>', '<use xlink:href="#arrow"/></svg>'), /xmlns:xlink is not declared/],
  ['깨진 XML', () => swap('</defs>', '</def>'), /not well-formed|xmllint not found/],
];
for (const [name, make, expected] of broken) {
  test(`잡는다: ${name}`, () => {
    const r = run(make());
    assert.match(r.out, expected, r.out);
    if (!/xmllint not found/.test(r.out) || name !== '깨진 XML') assert.equal(r.code, 1, r.out);
  });
}

const warned = [
  ['SMIL 그룹에서 class="motion"을 뺌', () => swap('<g class="motion">\n    <rect x="190" y="204"', '<g>\n    <rect x="190" y="204"'), /SMIL animations outside the class hidden by reduced motion \(\.motion\): line \d+ <animate>/],
  ['reduced-motion 규칙이 display:block', () => swap('.motion { display: none }', '.motion { display: block }'), /does not hide anything/],
  ['CSS 애니메이션 요소가 motion 밖', () => swap('<g class="motion">\n    <circle class="packet"', '<g>\n    <circle class="packet"'), /CSS-animated class \.packet is not hidden under reduced motion \(line \d+/],
  ['SMIL <set>이 motion 밖', () => swap('</svg>', '<rect width="9" height="9"><set attributeName="fill" to="#000" begin="0s" dur="1s"/></rect></svg>'), /outside the class hidden by reduced motion.*<set>/],
  ['루프에 안 맞는 dur', () => swap('travel 2.5s linear', 'travel 1.5s linear'), /does not divide the 5s master loop/],
  ['reduced-motion 없음', () => swap(/@media \(prefers-reduced-motion[^\n]*\n/.exec(TEMPLATE)[0], ''), /prefers-reduced-motion/],
  ['14 미만 글자', () => swap('font-size="16" fill="#4B5563">1초마다', 'font-size="12" fill="#4B5563">1초마다'), /font-size 12/],
  ['SMIL이 reduced-motion에 안 숨겨짐', () => swap('@media (prefers-reduced-motion: reduce) { .motion { display: none } }', '').replace('@keyframes travel', '@keyframes travel'), /SMIL animations are not hidden/],
  ['반복 안 함', () => swap('calcMode="discrete" dur="5s" repeatCount="indefinite"/></rect>', 'calcMode="discrete" dur="5s"/></rect>'), /will stop after one run/],
];
for (const [name, make, expected] of warned) {
  test(`경고한다(통과는 함): ${name}`, () => {
    const r = run(make());
    assert.equal(r.code, 0, r.out);
    assert.match(r.out, expected, r.out);
  });
}

const passed = [
  ['숨기는 클래스 이름이 달라도 선택자를 읽는다', () => swap('.motion { display: none }', '.moving, .motion { display: none }').replaceAll('class="motion"', 'class="moving"'), /0 warnings/],
  ['CSS 애니메이션을 animation: none으로 끄는 규칙', () => swap('.motion { display: none }', '.motion { display: none } .packet { animation: none }').replace('<g class="motion">\n    <circle class="packet"', '<g>\n    <circle class="packet"'), /0 warnings/],
];
for (const [name, make, expected] of passed) {
  test(`통과한다: ${name}`, () => {
    const r = run(make());
    assert.equal(r.code, 0, r.out);
    assert.match(r.out, expected, r.out);
  });
}
