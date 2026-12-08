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
  assert.equal(snippets.length, 9);
  for (const s of snippets) assert.equal(run(wrap(s)).code, 0, s.slice(0, 80));
});

const broken = [
  ['xmlns 누락', () => swap(' xmlns="http://www.w3.org/2000/svg"', ''), /missing xmlns/],
  ['viewBox 누락', () => swap(' viewBox="0 0 920 320"', ''), /missing viewBox/],
  ['values와 keyTimes 개수 불일치', () => swap('values="190;334;478;622;766"', 'values="190;334;478;622"'), /4 values but 5 keyTimes/],
  ['keySplines 개수 불일치', () => swap('0 0 1 1;0 0 1 1" dur="5s"', '0 0 1 1" dur="5s"'), /need 10 keySplines, found 9/],
  ['keyTimes가 0에서 시작하지 않음', () => swap('keyTimes="0;0.07;0.93;0.99;1"', 'keyTimes="0.01;0.07;0.93;0.99;1"'), /must start at 0/],
  ['spline인데 keyTimes가 1로 안 끝남', () => swap('keyTimes="0;0.07;0.93;0.99;1"', 'keyTimes="0;0.07;0.93;0.99;0.995"'), /must end at 1/],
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
  ['루프에 안 맞는 dur', () => swap('dash 1s linear', 'dash 1.5s linear'), /does not divide the 5s master loop/],
  ['reduced-motion 없음', () => swap(/@media \(prefers-reduced-motion[^\n]*\n/.exec(TEMPLATE)[0], ''), /prefers-reduced-motion/],
  ['10 미만 글자', () => swap('font-size="12" fill="#4B5563">1초마다', 'font-size="9" fill="#4B5563">1초마다'), /font-size 9/],
  ['반복 안 함', () => swap('calcMode="discrete" dur="5s" repeatCount="indefinite"/></rect>', 'calcMode="discrete" dur="5s"/></rect>'), /will stop after one run/],
];
for (const [name, make, expected] of warned) {
  test(`경고한다(통과는 함): ${name}`, () => {
    const r = run(make());
    assert.equal(r.code, 0, r.out);
    assert.match(r.out, expected, r.out);
  });
}
