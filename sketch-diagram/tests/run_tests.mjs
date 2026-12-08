#!/usr/bin/env node
// sketch.mjs가 같은 장면에서 같은 SVG를 내는지, check.mjs가 잡아야 할 것을 잡는지 본다.
// 표준 라이브러리(node:test)만 쓴다. 파일을 쓰지 않는다.   node tests/run_tests.mjs
// fixture는 커밋하지 않는다. assets/scene-template.json에 변형을 가해 만든다.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { render, boxStroke } from '../scripts/sketch.mjs';
import { resolve } from '../scripts/scene.mjs';
import { check } from '../scripts/check.mjs';
import { loadFont } from '../scripts/font.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const TEMPLATE = JSON.parse(readFileSync(join(ROOT, 'assets', 'scene-template.json'), 'utf8'));
const scene = (patch) => { const s = structuredClone(TEMPLATE); patch?.(s); return s; };
const el = (s, id) => s.elements.find((e) => e.id === id);
const run = (s) => check(s, render(s).svg);
const errors = (issues) => issues.filter((i) => i.severity === 'error').map((i) => i.msg);
const warnings = (issues) => issues.filter((i) => i.severity === 'warning').map((i) => i.msg);

test('template과 examples/*.json은 error와 warning 없이 통과한다', () => {
  const files = readdirSync(join(ROOT, 'examples')).filter((f) => f.endsWith('.json'));
  assert.ok(files.length >= 2);
  assert.deepEqual(run(TEMPLATE), []);
  for (const f of files) assert.deepEqual(run(JSON.parse(readFileSync(join(ROOT, 'examples', f), 'utf8'))), [], f);
});

test('커밋된 예시 SVG는 지금 스크립트로 다시 그린 것과 같다', () => {
  for (const f of readdirSync(join(ROOT, 'examples')).filter((f) => f.endsWith('.json'))) {
    const svg = render(JSON.parse(readFileSync(join(ROOT, 'examples', f), 'utf8'))).svg;
    assert.equal(svg, readFileSync(join(ROOT, 'examples', f.replace(/\.json$/, '.svg')), 'utf8'), `${f}: node scripts/sketch.mjs examples/${f} 로 다시 그린다`);
  }
});

test('같은 장면과 seed는 같은 SVG, seed가 다르면 선만 다르다', () => {
  assert.equal(render(TEMPLATE).svg, render(TEMPLATE).svg);
  const other = render(scene((s) => { s.seed = 2; })).svg;
  assert.notEqual(render(TEMPLATE).svg, other);
  const glyphs = (svg) => svg.match(/<defs>.*<\/defs>/s)[0];
  assert.equal(glyphs(render(TEMPLATE).svg), glyphs(other));
});

test('SVG는 글꼴 없이 그려진다: 글자는 path, 외부 참조와 script 없음', () => {
  const { svg } = render(TEMPLATE);
  assert.match(svg, /^<svg xmlns="http:\/\/www\.w3\.org\/2000\/svg" viewBox="0 0 640 200"/);
  assert.match(svg, /<title>요청은 API를 거쳐 DB에 저장된다<\/title>/);
  assert.doesNotMatch(svg, /<text|<script|@font-face|https?:\/\/(?!www\.w3\.org)/);
  assert.match(svg, /<use href="#k/); // 한글 글리프
  assert.match(svg, /<use href="#e/); // 라틴 글리프
});

test('글꼴: 한글은 Gaegu, 라틴은 Excalifont에서 윤곽선을 읽는다', () => {
  const ex = loadFont(join(ROOT, 'assets', 'fonts', 'Excalifont-Regular-latin.woff2'));
  const ko = loadFont(join(ROOT, 'assets', 'fonts', 'Gaegu-Bold.ttf.gz'));
  for (const ch of 'AZaz09') assert.ok(ex.path(ch.codePointAt(0)).length > 20, ch);
  for (const ch of '가힝한글') assert.ok(ko.path(ch.codePointAt(0)).length > 20, ch);
  assert.equal(ex.has('가'.codePointAt(0)), false);
  assert.equal(ko.has('똠'.codePointAt(0)), false); // KS X 1001 밖
});

const caught = [
  ['라벨이 상자를 넘침', (s) => { el(s, 'api').label = '아주 긴 라벨이 상자를 넘어간다'; }, /does not fit/],
  ['캔버스 밖', (s) => { el(s, 'db').x = 560; }, /outside the 640x200 canvas/],
  ['없는 id', (s) => { s.elements.push({ type: 'arrow', from: 'api', to: 'cache' }); }, /"to" id "cache" not found/],
  ['겹치는 id', (s) => { s.elements.push({ ...el(s, 'db'), y: 0, h: 40 }); }, /duplicate id "db"/],
  ['손글씨 글리프 없는 글자', (s) => { el(s, 'db').label = '똠'; }, /no hand-drawn glyph for "똠"/],
  ['컨테이너 라벨과 자식이 겹침', (s) => { s.height = 300; s.elements.push({ type: 'box', id: 'grp', x: 20, y: 150, w: 300, h: 140, label: '그룹', labelAlign: 'top-left' }, { type: 'box', id: 'kid', x: 30, y: 155, w: 100, h: 50, label: 'kid', color: 'white' }); }, /its label overlaps box "kid"/],
  ['모르는 색', (s) => { el(s, 'api').color = 'pink'; }, /unknown color "pink"/],
  ['모르는 type', (s) => { s.elements.push({ type: 'star', x: 0, y: 0 }); }, /unknown type "star"/],
];
for (const [name, patch, re] of caught) {
  test(`error: ${name}`, () => {
    const e = errors(run(scene(patch)));
    assert.ok(e.some((m) => re.test(m)), e.join('\n') || '(no errors)');
  });
}

const warned = [
  ['상자가 일부만 겹침', (s) => { el(s, 'api').x = 150; }, /partly overlap/],
  ['화살표가 다른 상자를 뚫음', (s) => { s.elements.push({ type: 'arrow', from: 'client', to: 'db', fromSide: 'right', toSide: 'left' }); }, /passes through box "api"/],
  ['글자끼리 겹침', (s) => { s.elements.push({ type: 'text', x: 320, y: 152, text: '겹친 글자', size: 14, align: 'center' }); }, /text overlaps/],
  ['짧은 화살표', (s) => { el(s, 'api').x = 180; el(s, 'api').w = 270; }, /px long/],
  ['라벨이 화살표보다 김', (s) => { s.elements[3].label = '아주 길고 긴 요청 라벨'; }, /longer than its arrow/],
  ['상자 라벨 좌우 여백이 12px 미만', (s) => { el(s, 'api').label = 'API 서버 요청 처리'; el(s, 'api').w = 186; el(s, 'api').x = 227; }, /side padding/],
  ['작은 글자', (s) => { s.elements[5].size = 10; }, /font size 10/],
];
for (const [name, patch, re] of warned) {
  test(`warning: ${name}`, () => {
    const issues = run(scene(patch));
    assert.ok(warnings(issues).some((m) => re.test(m)), issues.map((i) => i.msg).join('\n') || '(no issues)');
  });
}

test('상자 채움은 외곽선과 같은 윤곽이고 상자 경계 ±1px 안에 머문다', () => {
  for (const [w, h, r] of [[220, 48, 12], [280, 366, 24], [120, 60, 12]]) {
    const { fill, stroke } = boxStroke((() => { let a = 7; return () => (a = (a * 16807) % 2147483647) / 2147483647; })(), { x: 100, y: 50, w, h, radius: r });
    assert.equal(fill, stroke);
    // 베지어 곡선을 직접 표본 추출해 실제로 그려지는 범위를 잰다
    const seg = fill.match(/[MC][^MCZ]*/g).map((t) => t.slice(1).split(/[\s,]+/).filter(Boolean).map(Number));
    let cur = seg[0];
    for (const c of seg.slice(1)) {
      for (let t = 0; t <= 1; t += 0.05) {
        const u = 1 - t;
        const px = u ** 3 * cur[0] + 3 * u * u * t * c[0] + 3 * u * t * t * c[2] + t ** 3 * c[4];
        const py = u ** 3 * cur[1] + 3 * u * u * t * c[1] + 3 * u * t * t * c[3] + t ** 3 * c[5];
        assert.ok(px >= 99 && px <= 100 + w + 1 && py >= 49 && py <= 50 + h + 1, `(${px}, ${py})`);
      }
      cur = c.slice(4);
    }
  }
});

test('컨테이너 안 상자는 기본 크기 -2, 컨테이너 라벨은 기본 크기, fontSize를 주면 그 값', () => {
  const S = resolve(scene((s) => {
    s.elements.push({ type: 'box', id: 'grp', x: 20, y: 300, w: 300, h: 140, label: '그룹', labelAlign: 'top-left', color: 'lightgreen' },
      { type: 'box', id: 'kid', x: 30, y: 350, w: 100, h: 50, label: 'kid', color: 'white' },
      { type: 'box', id: 'kid2', x: 150, y: 350, w: 100, h: 50, label: 'kid', color: 'white', fontSize: 20 });
  }));
  const it = (id) => S.shapes.get(id);
  assert.equal(it('grp').text.size, 20);
  assert.equal(it('grp').radius, 24);
  assert.equal(it('kid').text.size, 18);
  assert.equal(it('kid2').text.size, 20);
  assert.equal(it('kid').strokeColor, '#2f9e44'); // 컨테이너 테두리색을 따른다
  assert.equal(it('api').text.size, 20);
  assert.equal(it('api').radius, 12);
});

test('가로 화살표 라벨은 내림 글자까지 포함한 윤곽 아래가 선 중심에서 6~8px 위, 세로는 왼쪽 윤곽이 6~8px 오른쪽', () => {
  const S = resolve(scene((s) => {
    s.height = 400;
    s.elements.push({ type: 'box', id: 'a', x: 20, y: 220, w: 100, h: 40 }, { type: 'box', id: 'b', x: 260, y: 220, w: 100, h: 40 },
      { type: 'box', id: 'c', x: 20, y: 330, w: 100, h: 40 },
      { type: 'arrow', from: 'a', to: 'b', label: 'runs directly' }, { type: 'arrow', from: 'a', to: 'b', label: '직접 실행' }, { type: 'arrow', from: 'a', to: 'c', label: 'gypq' });
  }));
  const arrows = S.items.filter((i) => i.type === 'arrow' && i.text && i.label !== 'PR' && ['runs directly', '직접 실행', 'gypq'].includes(i.label));
  assert.equal(arrows.length, 3);
  for (const a of arrows) {
    const my = (a.pts[0].y + a.pts[1].y) / 2, mx = (a.pts[0].x + a.pts[1].x) / 2;
    if (Math.abs(a.pts[1].x - a.pts[0].x) >= Math.abs(a.pts[1].y - a.pts[0].y)) {
      const gap = my - a.text.ink.y1;
      assert.ok(gap >= 6.5 && gap <= 7.5, `${a.label}: ${gap}`);
    } else {
      const gap = a.text.ink.x0 - mx;
      assert.ok(gap >= 6.5 && gap <= 7.5, `${a.label}: ${gap}`);
    }
  }
});

test('화살표 몸통: 주 획과 덧획이 시작·끝점을 공유하고 중심선이 0.8px 안에 있다', () => {
  const pts = (d) => d.match(/-?\d+(\.\d+)?/g).map(Number);
  const cub = (c, t) => { const u = 1 - t; return [0, 1].map((k) => u ** 3 * c[k] + 3 * u * u * t * c[2 + k] + 3 * u * t * t * c[4 + k] + t ** 3 * c[6 + k]); };
  for (const f of ['before-after', 'numbered-flow-en']) {
    const { svg } = render(JSON.parse(readFileSync(join(ROOT, 'examples', f + '.json'), 'utf8')));
    const paths = [...svg.matchAll(/<path d="(M[^"]*)" fill="none" stroke="#1e1e1e" stroke-width="([\d.]+)" stroke-linecap="round"\/>/g)];
    let checked = 0;
    for (let i = 0; i < paths.length - 1; i++) {
      const [a, b] = [paths[i], paths[i + 1]];
      if (!/^M[\d. -]+C[\d. -]+$/.test(a[1]) || !/^M[\d. -]+C[\d. -]+$/.test(b[1]) || +a[2] !== 1.6 || +b[2] !== 0.8) continue;
      const [ca, cb] = [pts(a[1]), pts(b[1])];
      if (ca.length !== 8 || cb.length !== 8) continue;
      checked++;
      assert.deepEqual([ca[0], ca[1], ca[6], ca[7]], [cb[0], cb[1], cb[6], cb[7]]);
      for (let t = 0; t <= 1; t += 0.1) { const [p, q] = [cub(ca, t), cub(cb, t)]; assert.ok(Math.hypot(p[0] - q[0], p[1] - q[1]) <= 0.8, `${f} t=${t}`); }
    }
    assert.ok(checked >= 3, `${f}: ${checked}`);
  }
});
