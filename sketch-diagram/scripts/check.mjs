#!/usr/bin/env node
// Layout lint for a scene: text that does not fit, things off the canvas, overlaps, arrows through boxes, missing glyphs.
// usage: node check.mjs scene.json [more.json ...]     exit 1 when any error
import { readFileSync } from 'node:fs';
import { resolve } from './scene.mjs';

const inside = (a, b, m = 0) => a.x >= b.x + m && a.y >= b.y + m && a.x + a.w <= b.x + b.w - m && a.y + a.h <= b.y + b.h - m;
const overlaps = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const shrink = (b, d) => ({ x: b.x + d, y: b.y + d, w: b.w - 2 * d, h: b.h - 2 * d });
const r1 = (b) => `(${Math.round(b.x)},${Math.round(b.y)} ${Math.round(b.w)}x${Math.round(b.h)})`;

function segHitsRect(a, b, r) {
  // Liang-Barsky clip
  let t0 = 0, t1 = 1;
  const dx = b.x - a.x, dy = b.y - a.y;
  for (const [p, q] of [[-dx, a.x - r.x], [dx, r.x + r.w - a.x], [-dy, a.y - r.y], [dy, r.y + r.h - a.y]]) {
    if (p === 0) { if (q < 0) return false; continue; }
    const t = q / p;
    if (p < 0) { if (t > t1) return false; if (t > t0) t0 = t; } else { if (t < t0) return false; if (t < t1) t1 = t; }
  }
  return t1 - t0 > 0.02;
}

export function check(scene, svg) {
  const S = resolve(scene);
  const issues = [...S.issues];
  const err = (msg) => issues.push({ severity: 'error', msg });
  const warn = (msg) => issues.push({ severity: 'warning', msg });
  const canvas = { x: 0, y: 0, w: S.W, h: S.H };
  const shapes = S.items.filter((i) => i.shape);
  const contains = (outer, inner) => outer !== inner && inside(inner, outer);

  for (const it of S.items) {
    if (it.skip) continue;
    const boxes = [];
    if (it.shape) boxes.push(it);
    if (it.text) boxes.push(it.text.bbox);
    if (it.type === 'badge') boxes.push({ x: it.x - it.r, y: it.y - it.r, w: it.r * 2, h: it.r * 2 });
    if (it.pts) for (const p of it.pts) boxes.push({ x: p.x, y: p.y, w: 0, h: 0 });
    for (const b of boxes) if (!inside(b, canvas, -0.5)) err(`${it.where}: goes outside the ${S.W}x${S.H} canvas at ${r1(b)}. Move it or enlarge width/height`);
    if (it.text?.missing.length) err(`${it.where}: no hand-drawn glyph for "${[...new Set(it.text.missing)].join('')}". It falls back to a system font. Reword, or use a common syllable`);
    if (it.text && it.text.size < 12) warn(`${it.where}: font size ${it.text.size} is hard to read, keep 12 or more`);

    if (it.shape && it.text) {
      const room = it.shape === 'ellipse' ? { x: it.x + it.w * 0.15, y: it.y + it.h * 0.15, w: it.w * 0.7, h: it.h * 0.7 } : shrink(it, 6);
      if (!inside(it.text.bbox, room)) err(`${it.where}: label "${it.label}" (${Math.round(it.text.bbox.w)}x${Math.round(it.text.bbox.h)}) does not fit in ${Math.round(room.w)}x${Math.round(room.h)}. Widen the box, shorten the label, or break it with \\n`);
      else if (it.shape === 'box' && it.labelAlign !== 'top-left' && it.text.bbox.w + 24 > it.w && it.text.lines.length) warn(`${it.where}: label "${it.label}" leaves only ${Math.round((it.w - it.text.bbox.w) / 2)}px side padding (keep 16, minimum 12). Widen the box or shorten the label`);
      for (const child of shapes) if (contains(it, child) && overlaps(it.text.bbox, child)) err(`${it.where}: its label overlaps ${child.where} inside it. Move the child down or use labelAlign "top-left"`);
    }
  }

  for (let i = 0; i < shapes.length; i++) for (let j = i + 1; j < shapes.length; j++) {
    const [a, b] = [shapes[i], shapes[j]];
    if (overlaps(a, b) && !contains(a, b) && !contains(b, a)) warn(`${a.where} and ${b.where} partly overlap. Put one fully inside the other or move them apart`);
  }

  const texts = S.items.filter((i) => i.text && !i.skip && !i.shape);
  for (const t of texts) {
    if (t.type === 'badge') continue; // badges sit on a corner on purpose
    for (const s of shapes) {
      const tb = t.text.bbox;
      if (overlaps(tb, s) && !inside(tb, s)) warn(`${t.where}: text "${t.text.lines.map((l) => l.glyphs.map((g) => g.ch).join('')).join(' ')}" runs across the edge of ${s.where}`);
      else if (t.type === 'text' && inside(tb, s) && s.text && overlaps(tb, s.text.bbox)) warn(`${t.where}: text sits on top of the label of ${s.where}`);
    }
  }
  for (let i = 0; i < texts.length; i++) for (let j = i + 1; j < texts.length; j++) {
    if (overlaps(texts[i].text.bbox, texts[j].text.bbox)) warn(`${texts[i].where} and ${texts[j].where}: text overlaps`);
  }

  for (const a of S.items.filter((i) => i.pts)) {
    const ends = [S.shapes.get(a.from), S.shapes.get(a.to)].filter(Boolean);
    for (const s of shapes) {
      if (ends.includes(s) || ends.some((e) => contains(s, e))) continue;
      if (a.pts.some((p) => inside({ x: p.x, y: p.y, w: 0, h: 0 }, s))) continue;
      for (let k = 0; k < a.pts.length - 1; k++) if (segHitsRect(a.pts[k], a.pts[k + 1], shrink(s, 2))) { warn(`${a.where}: passes through ${s.where}. Route it with "points" or move the box`); break; }
    }
    for (const t of S.items.filter((i) => i.text && i !== a && !i.skip)) {
      const hit = a.pts.slice(1).some((p, k) => segHitsRect(a.pts[k], p, t.text.bbox));
      if (hit) warn(`${a.where}: crosses the text of ${t.where}. Move the arrow end or the text`);
    }
    if (a.text) {
      const [p0, p1] = a.pts;
      const horizontal = Math.abs(p1.x - p0.x) >= Math.abs(p1.y - p0.y);
      const seg = horizontal ? Math.abs(p1.x - p0.x) : Math.abs(p1.y - p0.y);
      const need = horizontal ? a.text.bbox.w : a.text.bbox.h;
      if (need > seg - 20) warn(`${a.where}: label "${a.label}" (${Math.round(need)}px) is longer than its arrow (${Math.round(seg)}px). Move the boxes apart or shorten the label`);
    }
    const L = a.pts.slice(1).reduce((s, p, k) => s + Math.hypot(p.x - a.pts[k].x, p.y - a.pts[k].y), 0);
    if (L < 24) warn(`${a.where}: only ${Math.round(L)}px long, the arrowhead will swallow it. Leave a gap of 30px or more`);
  }

  if (svg && Buffer.byteLength(svg) > 300_000) warn(`SVG is ${(Buffer.byteLength(svg) / 1000).toFixed(0)} KB. Fewer distinct characters or smaller canvas keeps it under 300 KB`);
  return issues;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const files = process.argv.slice(2);
  if (!files.length) { console.error('usage: node check.mjs scene.json [more.json ...]'); process.exit(2); }
  let failed = false;
  for (const f of files) {
    const issues = check(JSON.parse(readFileSync(f, 'utf8')));
    const errors = issues.filter((i) => i.severity === 'error').length;
    console.log(`${errors ? 'FAIL' : 'OK  '} ${f} (${errors} errors, ${issues.length - errors} warnings)`);
    for (const i of issues) console.log(`  ${i.severity}: ${i.msg}`);
    if (errors) failed = true;
  }
  process.exit(failed ? 1 : 0);
}
