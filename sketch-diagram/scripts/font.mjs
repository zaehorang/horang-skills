// Minimal TrueType / WOFF2 reader: codepoint -> advance + outline. Node standard library only.
import { readFileSync } from 'node:fs';
import { brotliDecompressSync, gunzipSync } from 'node:zlib';

class Reader {
  constructor(buf, pos = 0) { this.b = buf; this.p = pos; }
  u8() { return this.b[this.p++]; }
  i8() { const v = this.b.readInt8(this.p); this.p += 1; return v; }
  u16() { const v = this.b.readUInt16BE(this.p); this.p += 2; return v; }
  i16() { const v = this.b.readInt16BE(this.p); this.p += 2; return v; }
  u32() { const v = this.b.readUInt32BE(this.p); this.p += 4; return v; }
  f2dot14() { return this.i16() / 16384; }
  u255() {
    const c = this.u8();
    if (c === 253) return this.u16();
    if (c === 255) return this.u8() + 253;
    if (c === 254) return this.u8() + 506;
    return c;
  }
  base128() {
    let v = 0;
    for (let i = 0; i < 5; i++) {
      const b = this.u8();
      v = v * 128 + (b & 0x7f);
      if (!(b & 0x80)) return v;
    }
    throw new Error('bad UIntBase128');
  }
}

const KNOWN_TAGS = ['cmap', 'head', 'hhea', 'hmtx', 'maxp', 'name', 'OS/2', 'post', 'cvt ', 'fpgm', 'glyf', 'loca', 'prep', 'CFF ', 'VORG', 'EBDT', 'EBLC', 'gasp', 'hdmx', 'kern', 'LTSH', 'PCLT', 'VDMX', 'vhea', 'vmtx', 'BASE', 'GDEF', 'GPOS', 'GSUB', 'EBSC', 'JSTF', 'MATH', 'CBDT', 'CBLC', 'COLR', 'CPAL', 'SVG ', 'sbix', 'acnt', 'avar', 'bdat', 'bloc', 'bsln', 'cvar', 'fdsc', 'feat', 'fmtx', 'fvar', 'gvar', 'hsty', 'just', 'lcar', 'mort', 'morx', 'opbd', 'prop', 'trak', 'Zapf', 'Silf', 'Glat', 'Gloc', 'Feat', 'Sill'];

// composite glyph flags
const ARG_WORDS = 0x1, ARGS_XY = 0x2, HAVE_SCALE = 0x8, MORE = 0x20, XY_SCALE = 0x40, TWO_BY_TWO = 0x80, HAVE_INSTR = 0x100;

function readComponents(r) {
  const comps = [];
  let flags;
  do {
    flags = r.u16();
    const gid = r.u16();
    let a, b;
    if (flags & ARG_WORDS) { a = r.i16(); b = r.i16(); } else { a = r.i8(); b = r.i8(); }
    let m = [1, 0, 0, 1];
    if (flags & HAVE_SCALE) { const s = r.f2dot14(); m = [s, 0, 0, s]; }
    else if (flags & XY_SCALE) { m = [r.f2dot14(), 0, 0, r.f2dot14()]; }
    else if (flags & TWO_BY_TWO) { m = [r.f2dot14(), r.f2dot14(), r.f2dot14(), r.f2dot14()]; }
    comps.push({ gid, dx: flags & ARGS_XY ? a : 0, dy: flags & ARGS_XY ? b : 0, m });
  } while (flags & MORE);
  return { comps, hasInstr: !!(flags & HAVE_INSTR) };
}

// contours: [[{x, y, on}]]
function contoursToPath(contours, scale, ox, oy) {
  const X = (x) => Math.round(ox + x * scale);
  const Y = (y) => Math.round(oy - y * scale);
  let d = '';
  for (const pts of contours) {
    if (!pts.length) continue;
    // start from an on-curve point; synthesize one if none
    let start = pts.findIndex((p) => p.on);
    let seq;
    if (start === -1) {
      const a = pts[0], b = pts[1 % pts.length];
      seq = [{ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, on: true }, ...pts.slice(1), pts[0]];
    } else seq = [...pts.slice(start), ...pts.slice(0, start)];
    d += `M${X(seq[0].x)},${Y(seq[0].y)}`;
    let ctrl = null;
    const n = seq.length;
    for (let i = 1; i <= n; i++) {
      const p = seq[i % n];
      if (p.on) {
        d += ctrl ? `Q${X(ctrl.x)},${Y(ctrl.y)},${X(p.x)},${Y(p.y)}` : `L${X(p.x)},${Y(p.y)}`;
        ctrl = null;
      } else if (ctrl) {
        const mx = (ctrl.x + p.x) / 2, my = (ctrl.y + p.y) / 2;
        d += `Q${X(ctrl.x)},${Y(ctrl.y)},${X(mx)},${Y(my)}`;
        ctrl = p;
      } else ctrl = p;
    }
    d += 'Z';
  }
  return d;
}

class Font {
  constructor() { this.cache = new Map(); }
  has(cp) { return this.cmap.has(cp); }
  advance(cp) { const g = this.cmap.get(cp); return g === undefined ? null : this.adv(g) / this.upm; }
  adv(g) { return this.advances[Math.min(g, this.advances.length - 1)]; }
  contours(g, depth = 0) {
    if (depth > 8) return [];
    const raw = this.glyph(g);
    if (!raw) return [];
    if (raw.simple) return raw.simple;
    const out = [];
    for (const c of raw.comps) {
      for (const pts of this.contours(c.gid, depth + 1)) {
        out.push(pts.map((p) => ({ x: p.x * c.m[0] + p.y * c.m[2] + c.dx, y: p.x * c.m[1] + p.y * c.m[3] + c.dy, on: p.on })));
      }
    }
    return out;
  }
  // ink extent of a codepoint in em units, origin at baseline, y up: {x0,x1,y0,y1} or null (blank glyph)
  ink(cp) {
    const g = this.cmap.get(cp);
    if (g === undefined) return null;
    this.inkCache ??= new Map();
    if (!this.inkCache.has(g)) {
      let r = null;
      for (const c of this.contours(g)) for (const p of c) {
        const x = p.x / this.upm, y = p.y / this.upm;
        r = r ? { x0: Math.min(r.x0, x), x1: Math.max(r.x1, x), y0: Math.min(r.y0, y), y1: Math.max(r.y1, y) } : { x0: x, x1: x, y0: y, y1: y };
      }
      this.inkCache.set(g, r);
    }
    return this.inkCache.get(g);
  }
  // outline of a codepoint at 1px = 1/100 em, origin at baseline, y down
  path(cp) {
    const g = this.cmap.get(cp);
    if (g === undefined) return '';
    return contoursToPath(this.contours(g), 100 / this.upm, 0, 0);
  }
  readCommon(tables) {
    const head = tables.head; this.upm = head.readUInt16BE(18); this.locFormat = head.readInt16BE(50);
    this.numGlyphs = tables.maxp.readUInt16BE(4);
    this.ascent = tables.hhea.readInt16BE(4) / this.upm; this.descent = tables.hhea.readInt16BE(6) / this.upm;
    this.cmap = parseCmap(tables.cmap);
  }
}

function parseCmap(buf) {
  const r = new Reader(buf);
  r.u16(); const n = r.u16();
  const subs = [];
  for (let i = 0; i < n; i++) subs.push({ pid: r.u16(), eid: r.u16(), off: r.u32() });
  const pick = subs.find((s) => s.pid === 3 && s.eid === 10) ?? subs.find((s) => s.pid === 0 && buf.readUInt16BE(s.off) === 12) ?? subs.find((s) => s.pid === 3 && s.eid === 1) ?? subs.find((s) => s.pid === 0);
  const map = new Map();
  const t = new Reader(buf, pick.off);
  const format = t.u16();
  if (format === 12) {
    t.u16(); t.u32(); t.u32();
    const groups = t.u32();
    for (let i = 0; i < groups; i++) {
      const s = t.u32(), e = t.u32(), g = t.u32();
      for (let c = s; c <= e; c++) map.set(c, g + c - s);
    }
  } else if (format === 4) {
    t.u16(); t.u16();
    const segX2 = t.u16(); const seg = segX2 / 2; t.p += 6;
    const base = t.p;
    const end = (i) => buf.readUInt16BE(base + i * 2);
    const start = (i) => buf.readUInt16BE(base + segX2 + 2 + i * 2);
    const delta = (i) => buf.readInt16BE(base + segX2 * 2 + 2 + i * 2);
    const roPos = (i) => base + segX2 * 3 + 2 + i * 2;
    for (let i = 0; i < seg; i++) {
      const ro = buf.readUInt16BE(roPos(i));
      for (let c = start(i); c <= end(i) && c !== 0xffff; c++) {
        let g;
        if (!ro) g = (c + delta(i)) & 0xffff;
        else { g = buf.readUInt16BE(roPos(i) + ro + (c - start(i)) * 2); if (g) g = (g + delta(i)) & 0xffff; }
        if (g) map.set(c, g);
      }
    }
  } else throw new Error('unsupported cmap format ' + format);
  return map;
}

class TTF extends Font {
  constructor(buf) {
    super();
    const r = new Reader(buf, 4);
    const n = r.u16(); r.p += 6;
    const tables = {};
    for (let i = 0; i < n; i++) {
      const tag = buf.toString('latin1', r.p, r.p + 4); r.p += 8;
      const off = r.u32(), len = r.u32();
      tables[tag] = buf.subarray(off, off + len);
    }
    if (!tables.glyf) throw new Error('only TrueType outlines (glyf) are supported');
    this.readCommon(tables);
    const nh = tables.hhea.readUInt16BE(34);
    this.advances = Array.from({ length: nh }, (_, i) => tables.hmtx.readUInt16BE(i * 4));
    this.loca = tables.loca; this.glyfT = tables.glyf;
  }
  glyph(g) {
    if (this.cache.has(g)) return this.cache.get(g);
    const off = (i) => (this.locFormat ? this.loca.readUInt32BE(i * 4) : this.loca.readUInt16BE(i * 2) * 2);
    const a = off(g), b = off(g + 1);
    let res = null;
    if (b > a) {
      const r = new Reader(this.glyfT, a);
      const nc = r.i16(); r.p += 8;
      if (nc >= 0) {
        const ends = Array.from({ length: nc }, () => r.u16());
        const np = nc ? ends[nc - 1] + 1 : 0;
        const il = r.u16(); r.p += il;
        const flags = [];
        while (flags.length < np) { const f = r.u8(); flags.push(f); if (f & 8) { let k = r.u8(); while (k--) flags.push(f); } }
        const xs = [], ys = [];
        let v = 0;
        for (const f of flags) { if (f & 2) v += f & 16 ? r.u8() : -r.u8(); else if (!(f & 16)) v += r.i16(); xs.push(v); }
        v = 0;
        for (const f of flags) { if (f & 4) v += f & 32 ? r.u8() : -r.u8(); else if (!(f & 32)) v += r.i16(); ys.push(v); }
        const contours = []; let s = 0;
        for (const e of ends) { const pts = []; for (let i = s; i <= e; i++) pts.push({ x: xs[i], y: ys[i], on: !!(flags[i] & 1) }); contours.push(pts); s = e + 1; }
        res = { simple: contours };
      } else res = { comps: readComponents(r).comps };
    }
    this.cache.set(g, res);
    return res;
  }
}

class WOFF2 extends Font {
  constructor(buf) {
    super();
    if (buf.toString('latin1', 0, 4) !== 'wOF2') throw new Error('not WOFF2');
    const r = new Reader(buf, 12);
    const n = r.u16(); r.p = 48;
    const dir = [];
    for (let i = 0; i < n; i++) {
      const flags = r.u8();
      const tag = (flags & 0x3f) === 63 ? (r.p += 4, buf.toString('latin1', r.p - 4, r.p)) : KNOWN_TAGS[flags & 0x3f];
      const version = (flags >> 6) & 3;
      const orig = r.base128();
      const transformed = tag === 'glyf' || tag === 'loca' ? version === 0 : version !== 0;
      const len = transformed ? r.base128() : orig;
      dir.push({ tag, transformed, len });
    }
    const data = brotliDecompressSync(buf.subarray(r.p, r.p + buf.readUInt32BE(20)));
    const tables = {}; let p = 0;
    for (const t of dir) { tables[t.tag] = Object.assign(data.subarray(p, p + t.len), { transformed: t.transformed }); p += t.len; }
    this.readCommon(tables);
    const nh = tables.hhea.readUInt16BE(34);
    const hm = tables.hmtx;
    const hstart = hm.transformed ? 1 : 0;
    const stride = hm.transformed ? 2 : 4;
    this.advances = Array.from({ length: nh }, (_, i) => hm.readUInt16BE(hstart + i * stride));
    if (!tables.glyf.transformed) throw new Error('untransformed WOFF2 glyf is not supported');
    this.decodeGlyf(tables.glyf);
  }
  glyph(g) { return this.glyphs[g]; }
  decodeGlyf(buf) {
    const h = new Reader(buf, 4);
    const ng = h.u16(); h.u16();
    const sizes = Array.from({ length: 7 }, () => h.u32());
    let off = h.p;
    const s = sizes.map((len) => { const rr = new Reader(buf.subarray(off, off + len)); off += len; return rr; });
    const [nContour, nPoints, flagS, glyphS, compS, bboxS, instrS] = s;
    bboxS.p = ((ng + 31) >> 5) << 2;
    const bboxBitmap = bboxS.b;
    const W = (f, v) => (f & 1 ? v : -v);
    this.glyphs = [];
    for (let g = 0; g < ng; g++) {
      const nc = nContour.i16();
      const hasBbox = bboxBitmap[g >> 3] & (0x80 >> (g & 7));
      if (nc === 0) { this.glyphs.push(null); continue; }
      if (nc === -1) {
        const { comps, hasInstr } = readComponents(compS);
        bboxS.p += 8;
        if (hasInstr) instrS.p += glyphS.u255();
        this.glyphs.push({ comps });
        continue;
      }
      const counts = Array.from({ length: nc }, () => nPoints.u255());
      const contours = []; let x = 0, y = 0;
      for (const c of counts) {
        const pts = [];
        for (let i = 0; i < c; i++) {
          let f = flagS.u8(); const on = !(f >> 7); f &= 0x7f;
          let dx, dy;
          if (f < 10) { dx = 0; dy = W(f, ((f & 14) << 7) + glyphS.u8()); }
          else if (f < 20) { dx = W(f, (((f - 10) & 14) << 7) + glyphS.u8()); dy = 0; }
          else if (f < 84) { const b0 = f - 20, b1 = glyphS.u8(); dx = W(f, 1 + (b0 & 0x30) + (b1 >> 4)); dy = W(f >> 1, 1 + ((b0 & 0x0c) << 2) + (b1 & 0x0f)); }
          else if (f < 120) { const b0 = f - 84, a = glyphS.u8(), b = glyphS.u8(); dx = W(f, 1 + (Math.floor(b0 / 12) << 8) + a); dy = W(f >> 1, 1 + (((b0 % 12) >> 2) << 8) + b); }
          else if (f < 124) { const a = glyphS.u8(), b = glyphS.u8(), c2 = glyphS.u8(); dx = W(f, (a << 4) + (b >> 4)); dy = W(f >> 1, ((b & 0x0f) << 8) + c2); }
          else { const a = glyphS.u16(), b = glyphS.u16(); dx = W(f, a); dy = W(f >> 1, b); }
          x += dx; y += dy; pts.push({ x, y, on });
        }
        contours.push(pts);
      }
      instrS.p += glyphS.u255();
      if (hasBbox) bboxS.p += 8;
      this.glyphs.push({ simple: contours });
    }
  }
}

export function loadFont(file) {
  let buf = readFileSync(file);
  if (file.endsWith('.gz')) buf = gunzipSync(buf);
  return buf.toString('latin1', 0, 4) === 'wOF2' ? new WOFF2(buf) : new TTF(buf);
}
