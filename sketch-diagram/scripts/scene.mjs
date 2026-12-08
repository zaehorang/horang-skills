// Scene JSON -> resolved geometry (boxes, text blocks, arrows). Shared by sketch.mjs and check.mjs.
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadFont } from './font.mjs';

const FONT_DIR = join(dirname(fileURLToPath(import.meta.url)), '..', 'assets', 'fonts');
let fonts;
export function getFonts() {
  // first font that has the glyph wins: Excalifont for Latin, Gaegu for Hangul and the rest
  fonts ??= [
    Object.assign(loadFont(join(FONT_DIR, 'Excalifont-Regular-latin.woff2')), { key: 'e', scale: 1, track: 1 }),
    Object.assign(loadFont(join(FONT_DIR, 'Gaegu-Bold.ttf.gz')), { key: 'k', scale: 1.18, track: 0.91 }),
  ];
  return fonts;
}

export const COLORS = {
  // name: [fill, stroke]
  gray: ['#e9ecef', '#1e1e1e'],
  white: ['#ffffff', '#1e1e1e'],
  green: ['#b2f2bb', '#2f9e44'],
  lightgreen: ['#e9f9ec', '#2f9e44'], // 컨테이너 바탕용 옅은 초록
  blue: ['#a5d8ff', '#1971c2'],
  yellow: ['#ffec99', '#f08c00'],
  red: ['#ffc9c9', '#e03131'],
  violet: ['#d0bfff', '#6741d9'],
  none: ['none', '#1e1e1e'],
};
export const INK = { ink: '#1e1e1e', gray: '#626b73', red: '#c92a2a', blue: '#1971c2', green: '#2f9e44', orange: '#f08c00', violet: '#6741d9', white: '#ffffff' };

export const LINE_HEIGHT = 1.3;
const PAD = 10;

// one line of text -> glyph runs and width
export function shapeLine(str, size) {
  const glyphs = [];
  const missing = [];
  let x = 0;
  for (const ch of str) {
    const cp = ch.codePointAt(0);
    const f = getFonts().find((f) => f.has(cp));
    if (!f) {
      missing.push(ch);
      glyphs.push({ ch, x, size, fallback: true });
      x += size * (cp < 0x1100 ? 0.55 : 1);
      continue;
    }
    const s = size * f.scale;
    glyphs.push({ ch, cp, font: f, x, size: s });
    x += f.advance(cp) * s * f.track;
  }
  return { glyphs, width: x, missing };
}

// text block: lines, anchor point and alignment -> positioned lines and bbox
export function layoutText(text, size, { x, y, align = 'left', valign = 'top' }) {
  const lines = String(text).split('\n').map((l) => shapeLine(l, size));
  const lh = size * LINE_HEIGHT;
  const h = lines.length * lh;
  const w = Math.max(0, ...lines.map((l) => l.width));
  const top = valign === 'middle' ? y - h / 2 : valign === 'bottom' ? y - h : y;
  const placed = lines.map((l, i) => {
    const left = align === 'center' ? x - l.width / 2 : align === 'right' ? x - l.width : x;
    return { ...l, left, baseline: top + i * lh + lh / 2 + size * 0.33 };
  });
  const left = align === 'center' ? x - w / 2 : align === 'right' ? x - w : x;
  // 실제 글자 윤곽이 닿는 범위(ink). 내림 글자(y, g)와 한글 받침까지 포함한다
  let ink = null;
  for (const l of placed) for (const g of l.glyphs) {
    const k = g.font?.ink(g.cp);
    if (!k) continue;
    const b = { x0: l.left + g.x + k.x0 * g.size, x1: l.left + g.x + k.x1 * g.size, y0: l.baseline - k.y1 * g.size, y1: l.baseline - k.y0 * g.size };
    ink = ink ? { x0: Math.min(ink.x0, b.x0), x1: Math.max(ink.x1, b.x1), y0: Math.min(ink.y0, b.y0), y1: Math.max(ink.y1, b.y1) } : b;
  }
  return { lines: placed, bbox: { x: left, y: top, w, h }, ink, size, missing: lines.flatMap((l) => l.missing) };
}

const center = (b) => ({ x: b.x + b.w / 2, y: b.y + b.h / 2 });
function sidePoint(b, side) {
  const c = center(b);
  return { top: { x: c.x, y: b.y }, bottom: { x: c.x, y: b.y + b.h }, left: { x: b.x, y: c.y }, right: { x: b.x + b.w, y: c.y } }[side];
}
// where the ray from the centre of b towards p leaves b
function clipToBox(b, p) {
  const c = center(b);
  const dx = p.x - c.x, dy = p.y - c.y;
  if (b.shape === 'ellipse') {
    const t = 1 / Math.sqrt((dx * dx) / ((b.w / 2) ** 2) + (dy * dy) / ((b.h / 2) ** 2));
    return { x: c.x + dx * t, y: c.y + dy * t };
  }
  const t = Math.min(dx ? b.w / 2 / Math.abs(dx) : Infinity, dy ? b.h / 2 / Math.abs(dy) : Infinity);
  return { x: c.x + dx * t, y: c.y + dy * t };
}
const towards = (a, b, d) => { const L = Math.hypot(b.x - a.x, b.y - a.y) || 1; return { x: a.x + ((b.x - a.x) / L) * d, y: a.y + ((b.y - a.y) / L) * d }; };

function connect(A, B, fromSide, toSide) {
  let p, q;
  if (fromSide || toSide) {
    p = fromSide ? sidePoint(A, fromSide) : clipToBox(A, center(B));
    q = toSide ? sidePoint(B, toSide) : clipToBox(B, center(A));
    // straighten when only one side was given and the other box is in line
    if (fromSide && !toSide && (fromSide === 'left' || fromSide === 'right') && p.y > B.y && p.y < B.y + B.h) q = { x: fromSide === 'right' ? B.x : B.x + B.w, y: p.y };
    if (fromSide && !toSide && (fromSide === 'top' || fromSide === 'bottom') && p.x > B.x && p.x < B.x + B.w) q = { x: p.x, y: fromSide === 'bottom' ? B.y : B.y + B.h };
  } else {
    const oy = [Math.max(A.y, B.y), Math.min(A.y + A.h, B.y + B.h)];
    const ox = [Math.max(A.x, B.x), Math.min(A.x + A.w, B.x + B.w)];
    if (oy[1] - oy[0] > 12 && (A.x + A.w <= B.x || B.x + B.w <= A.x)) {
      const y = (oy[0] + oy[1]) / 2;
      const right = A.x + A.w <= B.x;
      p = { x: right ? A.x + A.w : A.x, y }; q = { x: right ? B.x : B.x + B.w, y };
    } else if (ox[1] - ox[0] > 12 && (A.y + A.h <= B.y || B.y + B.h <= A.y)) {
      const x = (ox[0] + ox[1]) / 2;
      const down = A.y + A.h <= B.y;
      p = { x, y: down ? A.y + A.h : A.y }; q = { x, y: down ? B.y : B.y + B.h };
    } else {
      p = clipToBox(A, center(B)); q = clipToBox(B, center(A));
    }
  }
  return [towards(p, q, 3), towards(q, p, 5)];
}

export function resolve(scene) {
  const issues = [];
  const err = (msg) => issues.push({ severity: 'error', msg });
  const W = scene.width, H = scene.height;
  if (!(W > 0 && H > 0)) err('scene needs positive "width" and "height"');
  const base = scene.fontSize ?? 20;
  const shapes = new Map();
  const items = [];
  // 컨테이너: 다른 상자를 통째로 품은 box. 가장 작은 컨테이너가 부모
  const rects = (scene.elements ?? []).map((e) => (e.type === 'box' || e.type === 'ellipse') && ['x', 'y', 'w', 'h'].every((k) => typeof e[k] === 'number') ? e : null);
  const within = (a, b) => a !== b && a.x >= b.x && a.y >= b.y && a.x + a.w <= b.x + b.w && a.y + a.h <= b.y + b.h && (a.w < b.w || a.h < b.h);
  const parentOf = (e) => rects.filter((o) => o && o.type === 'box' && within(e, o)).sort((a, b) => a.w * a.h - b.w * b.h)[0];
  const isContainer = (e) => rects.some((o) => o && within(o, e));
  (scene.elements ?? []).forEach((e, i) => {
    const where = e.id ? `${e.type} "${e.id}"` : `elements[${i}] (${e.type})`;
    const it = { ...e, i, where };
    if (e.type === 'box' || e.type === 'ellipse') {
      for (const k of ['x', 'y', 'w', 'h']) if (typeof e[k] !== 'number') err(`${where}: "${k}" must be a number`);
      it.shape = e.type === 'ellipse' ? 'ellipse' : 'box';
      it.color = e.color ?? 'gray';
      if (!COLORS[it.color]) { err(`${where}: unknown color "${it.color}" (use ${Object.keys(COLORS).join(', ')})`); it.color = 'gray'; }
      const parent = rects[i] && parentOf(e);
      it.radius = rects[i] && e.type === 'box' && isContainer(e) ? 24 : 12;
      // 컨테이너 안의 흰 카드는 컨테이너 테두리색을 따른다
      if (parent && it.color === 'white') { const ps = COLORS[parent.color ?? 'gray']?.[1]; if (ps && ps !== COLORS.white[1]) it.strokeColor = ps; }
      if (e.label !== undefined) {
        // 컨테이너 안 상자는 기본 크기 -2, 컨테이너 라벨은 기본 크기
        const size = e.fontSize ?? (parent ? base - 2 : base);
        const align = e.labelAlign ?? 'center';
        const at = align === 'top-left' ? { x: e.x + 16, y: e.y + 8, align: 'left', valign: 'top' }
          : align === 'top' ? { x: e.x + e.w / 2, y: e.y + 8, align: 'center', valign: 'top' }
          : { x: e.x + e.w / 2, y: e.y + e.h / 2, align: 'center', valign: 'middle' };
        it.text = layoutText(e.label, size, at);
        it.text.color = INK[e.labelColor ?? (it.color === 'none' ? 'ink' : 'ink')] ?? INK.ink;
      }
      if (e.id) { if (shapes.has(e.id)) err(`duplicate id "${e.id}"`); shapes.set(e.id, it); }
    } else if (e.type === 'text') {
      it.text = layoutText(e.text ?? '', e.size ?? base, { x: e.x, y: e.y, align: e.align ?? 'left', valign: 'top' });
      it.text.color = INK[e.color ?? 'ink'] ?? e.color;
    } else if (e.type === 'badge') {
      it.r = e.r ?? 12;
      it.text = layoutText(String(e.text ?? ''), e.size ?? 14, { x: e.x, y: e.y, align: 'center', valign: 'middle' });
      it.text.color = INK.white;
    } else if (e.type !== 'arrow') err(`${where}: unknown type "${e.type}" (box, ellipse, text, arrow, badge)`);
    items.push(it);
  });
  for (const it of items) {
    if (it.type !== 'arrow') continue;
    let pts;
    if (Array.isArray(it.points) && it.points.length >= 2) {
      pts = it.points.map(([x, y]) => ({ x, y }));
      if (it.from && shapes.has(it.from)) pts[0] = towards(clipToBox(shapes.get(it.from), pts[1]), pts[1], 3);
      if (it.to && shapes.has(it.to)) pts[pts.length - 1] = towards(clipToBox(shapes.get(it.to), pts[pts.length - 2]), pts[pts.length - 2], 5);
    } else {
      const A = shapes.get(it.from), B = shapes.get(it.to);
      if (!A) err(`${it.where}: "from" id "${it.from}" not found`);
      if (!B) err(`${it.where}: "to" id "${it.to}" not found`);
      if (!A || !B) { it.skip = true; continue; }
      pts = connect(A, B, it.fromSide, it.toSide);
    }
    it.pts = pts;
    if (it.label !== undefined) {
      const [a, b] = [pts[0], pts[1]];
      const m = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
      const horizontal = Math.abs(b.x - a.x) >= Math.abs(b.y - a.y);
      const size = it.fontSize ?? Math.round(base * 0.8);
      // 글자 윤곽의 가장 낮은 점(내림 글자 포함)이 선 중심에서 7px 위, 세로선은 가장 왼쪽 점이 선에서 7px 오른쪽
      const GAP = 7;
      if (horizontal) {
        const t0 = layoutText(it.label, size, { x: m.x, y: m.y - GAP, align: 'center', valign: 'bottom' });
        it.text = t0.ink ? layoutText(it.label, size, { x: m.x, y: m.y - GAP + (m.y - GAP - t0.ink.y1), align: 'center', valign: 'bottom' }) : t0;
      } else {
        const t0 = layoutText(it.label, size, { x: m.x + GAP, y: m.y, align: 'left', valign: 'middle' });
        it.text = t0.ink ? layoutText(it.label, size, { x: m.x + GAP + (m.x + GAP - t0.ink.x0), y: m.y, align: 'left', valign: 'middle' }) : t0;
      }
      it.text.color = INK[it.labelColor ?? 'gray'] ?? it.labelColor;
    }
  }
  return { W, H, items, shapes, issues, title: scene.title ?? '' };
}

export { PAD };
