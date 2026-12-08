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

// rough.js-style line: one cubic with a bowed middle and jittered ends
function strokeLine(R, x1, y1, x2, y2, rough, overlay) {
  const len = Math.hypot(x2 - x1, y2 - y1);
  const gain = len < 200 ? 1 : len > 500 ? 0.4 : -0.0016668 * len + 1.233334;
  const off = (v) => rough * gain * (R() * 2 * v - v);
  let o = 2;
  if (o * o * 100 > len * len) o = len / 10;
  const j = overlay ? o / 2 : o;
  const dv = 0.2 + R() * 0.2;
  const mx = off((o * (y2 - y1)) / 200), my = off((o * (x1 - x2)) / 200);
  return `M${n(x1 + off(j))} ${n(y1 + off(j))}C${n(mx + x1 + (x2 - x1) * dv + off(j))} ${n(my + y1 + (y2 - y1) * dv + off(j))} ${n(mx + x1 + 2 * (x2 - x1) * dv + off(j))} ${n(my + y1 + 2 * (y2 - y1) * dv + off(j))} ${n(x2 + off(j))} ${n(y2 + off(j))}`;
}
const doubleLine = (R, x1, y1, x2, y2, rough = 1) => strokeLine(R, x1, y1, x2, y2, rough, false) + strokeLine(R, x1, y1, x2, y2, rough, true);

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

function roundedRectPoints(x, y, w, h, r, R, jit) {
  const J = () => (R() * 2 - 1) * jit;
  const k = 0.3;
  return [
    { x: x + r, y }, { x: x + w - r, y }, { x: x + w - r * k, y: y + r * k }, { x: x + w, y: y + r }, { x: x + w, y: y + h - r }, { x: x + w - r * k, y: y + h - r * k },
    { x: x + w - r, y: y + h }, { x: x + r, y: y + h }, { x: x + r * k, y: y + h - r * k }, { x, y: y + h - r }, { x, y: y + r }, { x: x + r * k, y: y + r * k },
  ].map((p) => ({ x: p.x + J(), y: p.y + J() }));
}

function boxStroke(R, b) {
  const r = Math.min(16, Math.min(b.w, b.h) * 0.25);
  const { x, y, w, h } = b;
  let d = '';
  for (let pass = 0; pass < 2; pass++) {
    const J = () => (R() * 2 - 1) * (pass ? 0.8 : 1.4);
    // straight edges as rough lines, corners as jittered quadratics
    d += strokeLine(R, x + r, y, x + w - r, y, 1, !!pass);
    d += `M${n(x + w - r + J())} ${n(y + J())}Q${n(x + w + J())} ${n(y + J())} ${n(x + w + J())} ${n(y + r + J())}`;
    d += strokeLine(R, x + w, y + r, x + w, y + h - r, 1, !!pass);
    d += `M${n(x + w + J())} ${n(y + h - r + J())}Q${n(x + w + J())} ${n(y + h + J())} ${n(x + w - r + J())} ${n(y + h + J())}`;
    d += strokeLine(R, x + w - r, y + h, x + r, y + h, 1, !!pass);
    d += `M${n(x + r + J())} ${n(y + h + J())}Q${n(x + J())} ${n(y + h + J())} ${n(x + J())} ${n(y + h - r + J())}`;
    d += strokeLine(R, x, y + h - r, x, y + r, 1, !!pass);
    d += `M${n(x + J())} ${n(y + r + J())}Q${n(x + J())} ${n(y + J())} ${n(x + r + J())} ${n(y + J())}`;
  }
  return { fill: smooth(roundedRectPoints(x, y, w, h, r, R, 0.6)) + 'Z', stroke: d };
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
  const jit = Math.min(1.5, Math.min(rx, ry) * 0.06);
  const a = R() * Math.PI * 2;
  return {
    fill: smooth(ellipsePoints(R, cx, cy, rx, ry, jit * 0.4, 0, 0).slice(0, -1)) + 'Z',
    stroke: smooth(ellipsePoints(R, cx, cy, rx, ry, jit, a, 1), false) + smooth(ellipsePoints(R, cx, cy, rx * 1.01, ry * 0.99, jit, a + 0.3, 1), false),
  };
}

function arrowPath(R, pts, head, dashed) {
  let d = '';
  for (let i = 0; i < pts.length - 1; i++) {
    const [a, b] = [pts[i], pts[i + 1]];
    d += dashed ? strokeLine(R, a.x, a.y, b.x, b.y, 0.6, false) : doubleLine(R, a.x, a.y, b.x, b.y);
  }
  const heads = [];
  if (head !== 'none') heads.push([pts[pts.length - 2], pts[pts.length - 1]]);
  if (head === 'both') heads.push([pts[1], pts[0]]);
  let h = '';
  for (const [a, b] of heads) {
    const ang = Math.atan2(b.y - a.y, b.x - a.x);
    const L = Math.min(15, Math.hypot(b.x - a.x, b.y - a.y) * 0.4);
    for (const s of [-1, 1]) {
      const t = ang + Math.PI + s * 0.45;
      h += doubleLine(R, b.x, b.y, b.x + Math.cos(t) * L, b.y + Math.sin(t) * L, 0.5);
    }
  }
  return { d, h };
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
  const sw = scene.strokeWidth ?? 2;
  const layer = (it) => (it.shape ? 0 : it.type === 'arrow' ? 1 : 2);
  for (const it of [...S.items].sort((a, b) => layer(a) - layer(b) || a.i - b.i)) {
    if (it.skip) continue;
    if (it.shape) {
      const [fill, stroke] = COLORS[it.color];
      const shape = it.shape === 'ellipse' ? ellipseStroke(R, it.x + it.w / 2, it.y + it.h / 2, it.w / 2, it.h / 2) : boxStroke(R, it);
      if (fill !== 'none') body.push(`<path d="${shape.fill}" fill="${fill}"/>`);
      body.push(`<path d="${shape.stroke}" fill="none" stroke="${stroke}" stroke-width="${it.strokeWidth ?? sw}" stroke-linecap="round" stroke-linejoin="round"${it.dashed ? ' stroke-dasharray="8 8"' : ''}/>`);
      if (it.text) body.push(textSvg(it.text));
    } else if (it.type === 'arrow') {
      const color = INK[it.color ?? 'ink'] ?? it.color;
      const { d, h } = arrowPath(R, it.pts, it.head ?? 'end', it.dashed);
      body.push(`<path d="${d}" fill="none" stroke="${color}" stroke-width="${it.strokeWidth ?? sw}" stroke-linecap="round"${it.dashed ? ' stroke-dasharray="8 9"' : ''}/>`);
      if (h) body.push(`<path d="${h}" fill="none" stroke="${color}" stroke-width="${it.strokeWidth ?? sw}" stroke-linecap="round"/>`);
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
