#!/usr/bin/env node
// Scene JSON -> hand-drawn SVG. Text becomes glyph outlines, so the file needs no font to render.
// usage: node sketch.mjs scene.json [-o out.svg]     (default out: scene file with .svg)
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve, COLORS, INK } from './scene.mjs';
import { check } from './check.mjs';

// deterministic PRNG so the same scene always draws the same wobble
function rng(seed) {
  let a = seed >>> 0;
  return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
const n = (v) => +v.toFixed(1);

// rough.js-style line: one cubic with a bowed middle and jittered ends. Returns the 8 numbers of "M x y C ..."
function strokeLine(R, x1, y1, x2, y2, rough, pinEnd = false, pinStart = false) {
  const len = Math.hypot(x2 - x1, y2 - y1);
  const gain = len < 200 ? 1 : len > 500 ? 0.4 : -0.0016668 * len + 1.233334;
  const off = (v) => rough * gain * (R() * 2 * v - v);
  let o = 2;
  if (o * o * 100 > len * len) o = len / 10;
  const j = o;
  const dv = 0.2 + R() * 0.2;
  const mx = off((o * (y2 - y1)) / 200), my = off((o * (x1 - x2)) / 200);
  const e = (v) => (pinEnd ? 0 : off(v)), b = (v) => (pinStart ? 0 : off(v)); // pin: 화살촉 꼭짓점은 흔들지 않는다
  return [x1 + b(j), y1 + b(j), mx + x1 + (x2 - x1) * dv + off(j), my + y1 + (y2 - y1) * dv + off(j), mx + x1 + 2 * (x2 - x1) * dv + off(j), my + y1 + 2 * (y2 - y1) * dv + off(j), x2 + e(j), y2 + e(j)];
}
const fmtCubic = (c) => `M${n(c[0])} ${n(c[1])}C${n(c[2])} ${n(c[3])} ${n(c[4])} ${n(c[5])} ${n(c[6])} ${n(c[7])}`;
// 덧획: 주 획과 시작·끝점이 같고 제어점만 살짝 달라서 두 선이 한 몸통처럼 보인다 (중심선 차이 0.4px 안쪽)
const overlayCubic = (R, c) => c.map((v, i) => (i === 0 || i === 1 || i === 6 || i === 7 ? v : v + (R() - 0.5)));

// closed curve through points (Catmull-Rom -> cubic)
function smooth(pts, closed = true) {
  const P = closed ? [pts[pts.length - 1], ...pts, pts[0], pts[1]] : [pts[0], ...pts, pts[pts.length - 1]];
  let d = `M${n(P[1].x)} ${n(P[1].y)}`;
  for (let i = 1; i < P.length - 2; i++) {
    const [p0, p1, p2, p3] = [P[i - 1], P[i], P[i + 1], P[i + 2]];
    d += `C${n(p1.x + (p2.x - p0.x) / 6)} ${n(p1.y + (p2.y - p0.y) / 6)} ${n(p2.x - (p3.x - p1.x) / 6)} ${n(p2.y - (p3.y - p1.y) / 6)} ${n(p2.x)} ${n(p2.y)}`;
  }
  return d;
}

// 둥근 사각형 윤곽을 한 번에 이어 그린 닫힌 곡선의 점들. 긴 변에는 간격 36px마다 점을 두고 amp만큼만 흔든다
function roundedRectPoints(x, y, w, h, r, R, amp) {
  const J = (a) => (R() * 2 - 1) * a;
  const pts = [];
  const edge = (x1, y1, x2, y2) => {
    const k = Math.max(0, Math.round(Math.hypot(x2 - x1, y2 - y1) / 36) - 1);
    for (let i = 1; i <= k; i++) { const t = i / (k + 1); pts.push({ x: x1 + (x2 - x1) * t + J(amp), y: y1 + (y2 - y1) * t + J(amp) }); }
  };
  const corner = (cx, cy, a0) => {
    for (const da of [0, Math.PI / 4, Math.PI / 2]) pts.push({ x: cx + Math.cos(a0 + da) * r + J(amp * 0.5), y: cy + Math.sin(a0 + da) * r + J(amp * 0.5) });
  };
  corner(x + r, y + r, Math.PI); edge(x + r, y, x + w - r, y);
  corner(x + w - r, y + r, -Math.PI / 2); edge(x + w, y + r, x + w, y + h - r);
  corner(x + w - r, y + h - r, 0); edge(x + w - r, y + h, x + r, y + h);
  corner(x + r, y + h - r, Math.PI / 2); edge(x, y + h - r, x, y + r);
  return pts;
}

// 채움과 주 획이 같은 윤곽(main)을 쓴다. 덧획(overlay)은 변위를 줄여 한 번 더 긋는다
export function boxStroke(R, b) {
  const { x, y, w, h } = b;
  const r = Math.min(b.radius ?? 12, Math.min(w, h) * 0.3);
  const main = smooth(roundedRectPoints(x, y, w, h, r, R, 0.5)) + 'Z';
  const overlay = smooth(roundedRectPoints(x, y, w, h, r, R, 0.4)) + 'Z';
  return { fill: main, stroke: main, overlay };
}

function ellipsePoints(R, cx, cy, rx, ry, jit, start, overshoot) {
  const steps = Math.max(10, Math.round((Math.PI * (rx + ry)) / 18));
  const pts = [];
  for (let i = 0; i <= steps + overshoot; i++) {
    const t = start + (i / steps) * Math.PI * 2;
    pts.push({ x: cx + Math.cos(t) * rx + (R() * 2 - 1) * jit, y: cy + Math.sin(t) * ry + (R() * 2 - 1) * jit });
  }
  return pts;
}
function ellipseStroke(R, cx, cy, rx, ry) {
  const jit = Math.min(0.7, Math.min(rx, ry) * 0.06);
  const main = smooth(ellipsePoints(R, cx, cy, rx, ry, jit, R() * Math.PI * 2, 0).slice(0, -1)) + 'Z';
  const overlay = smooth(ellipsePoints(R, cx, cy, rx, ry, jit * 0.6, R() * Math.PI * 2, 0).slice(0, -1)) + 'Z';
  return { fill: main, stroke: main, overlay };
}

// 화살촉 날개는 몸통 끝(꼭짓점)에서 정확히 출발한다. 몸통 d/d2(덧획), 촉 h
function arrowPath(R, pts, head, dashed) {
  let d = '', d2 = '';
  const last = pts.length - 2;
  const both = head === 'both';
  for (let i = 0; i < pts.length - 1; i++) {
    const [a, b] = [pts[i], pts[i + 1]];
    const pinEnd = head !== 'none' && i === last, pinStart = both && i === 0;
    const main = strokeLine(R, a.x, a.y, b.x, b.y, dashed ? 0.6 : 1, pinEnd, pinStart);
    d += fmtCubic(main);
    if (!dashed) d2 += fmtCubic(overlayCubic(R, main));
  }
  const heads = [];
  if (head !== 'none') heads.push([pts[pts.length - 2], pts[pts.length - 1]]);
  if (both) heads.push([pts[1], pts[0]]);
  let h = '';
  for (const [a, b] of heads) {
    const ang = Math.atan2(b.y - a.y, b.x - a.x);
    const L = Math.min(10, Math.hypot(b.x - a.x, b.y - a.y) * 0.4);
    for (const s of [-1, 1]) {
      const t = ang + Math.PI + s * 0.5;
      const ex = b.x + Math.cos(t) * L + (R() - 0.5) * 0.8, ey = b.y + Math.sin(t) * L + (R() - 0.5) * 0.8;
      h += `M${n(b.x)} ${n(b.y)}L${n(ex)} ${n(ey)}`;
    }
  }
  return { d, d2, h };
}

export function render(scene) {
  const S = resolve(scene);
  const R = rng(scene.seed ?? 1);
  const defs = new Map();
  const glyphId = (g) => {
    const id = `${g.font.key}${g.cp.toString(36)}`;
    if (!defs.has(id)) defs.set(id, `<path id="${id}" d="${g.font.path(g.cp)}"/>`);
    return id;
  };
  const textSvg = (t) => {
    let out = '';
    for (const line of t.lines) {
      for (const g of line.glyphs) {
        const x = n(line.left + g.x), y = n(line.baseline);
        if (g.fallback) { out += `<text x="${x}" y="${y}" font-size="${g.size}" font-family="sans-serif">${g.ch.replace(/[<&]/g, (c) => (c === '<' ? '&lt;' : '&amp;'))}</text>`; continue; }
        if (g.ch === ' ') continue;
        if (!g.font.path(g.cp)) continue;
        out += `<use href="#${glyphId(g)}" transform="translate(${x} ${y}) scale(${+(g.size / 100).toFixed(3)})"/>`;
      }
    }
    return `<g fill="${t.color}">${out}</g>`;
  };
  const body = [];
  const sw = scene.strokeWidth ?? 1.6;
  const layer = (it) => (it.shape ? 0 : it.type === 'arrow' ? 1 : 2);
  for (const it of [...S.items].sort((a, b) => layer(a) - layer(b) || a.i - b.i)) {
    if (it.skip) continue;
    if (it.shape) {
      const [fill, stroke0] = COLORS[it.color];
      const stroke = it.strokeColor ?? stroke0;
      const w0 = it.strokeWidth ?? sw;
      const shape = it.shape === 'ellipse' ? ellipseStroke(R, it.x + it.w / 2, it.y + it.h / 2, it.w / 2, it.h / 2) : boxStroke(R, it);
      if (fill !== 'none') body.push(`<path d="${shape.fill}" fill="${fill}"/>`);
      const dash = it.dashed ? ' stroke-dasharray="8 8"' : '';
      body.push(`<path d="${shape.stroke}" fill="none" stroke="${stroke}" stroke-width="${w0}" stroke-linecap="round" stroke-linejoin="round"${dash}/>`);
      if (!it.dashed) body.push(`<path d="${shape.overlay}" fill="none" stroke="${stroke}" stroke-width="${+(w0 / 2).toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>`);
      if (it.text) body.push(textSvg(it.text));
    } else if (it.type === 'arrow') {
      const color = INK[it.color ?? 'ink'] ?? it.color;
      const { d, d2, h } = arrowPath(R, it.pts, it.head ?? 'end', it.dashed);
      const aw = it.strokeWidth ?? sw;
      body.push(`<path d="${d}" fill="none" stroke="${color}" stroke-width="${aw}" stroke-linecap="round"${it.dashed ? ' stroke-dasharray="8 9"' : ''}/>`);
      if (d2) body.push(`<path d="${d2}" fill="none" stroke="${color}" stroke-width="${+(aw / 2).toFixed(2)}" stroke-linecap="round"/>`);
      if (h) body.push(`<path d="${h}" fill="none" stroke="${color}" stroke-width="${aw}" stroke-linecap="round"/>`);
      if (it.text) body.push(textSvg(it.text));
    } else if (it.type === 'badge') {
      const e = ellipseStroke(R, it.x, it.y, it.r, it.r);
      body.push(`<path d="${e.fill}" fill="#1e1e1e"/><path d="${e.stroke}" fill="none" stroke="#1e1e1e" stroke-width="1.5"/>`);
      body.push(textSvg(it.text));
    } else if (it.type === 'text') body.push(textSvg(it.text));
  }
  const esc = (s) => s.replace(/[<&"]/g, (c) => ({ '<': '&lt;', '&': '&amp;', '"': '&quot;' })[c]);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${S.W} ${S.H}" width="${S.W}" height="${S.H}" role="img"${S.title ? ` aria-label="${esc(S.title)}"` : ''}>
${S.title ? `<title>${esc(S.title)}</title>\n` : ''}<defs>${[...defs.values()].join('')}</defs>
<rect width="${S.W}" height="${S.H}" fill="${scene.background ?? '#ffffff'}"/>
${body.join('\n')}
</svg>
`;
  return { svg, S };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const args = process.argv.slice(2);
  const file = args.find((a) => !a.startsWith('-'));
  if (!file) { console.error('usage: node sketch.mjs scene.json [-o out.svg]'); process.exit(2); }
  const oi = args.indexOf('-o');
  const out = oi >= 0 ? args[oi + 1] : file.replace(/\.json$/, '') + '.svg';
  const scene = JSON.parse(readFileSync(file, 'utf8'));
  const { svg } = render(scene);
  writeFileSync(out, svg);
  const issues = check(scene, svg);
  for (const i of issues) console.log(`  ${i.severity}: ${i.msg}`);
  const errors = issues.filter((i) => i.severity === 'error').length;
  console.log(`${errors ? 'FAIL' : 'OK  '} ${out} (${(Buffer.byteLength(svg) / 1000).toFixed(0)} KB, ${errors} errors, ${issues.length - errors} warnings)`);
  process.exit(errors ? 1 : 0);
}
