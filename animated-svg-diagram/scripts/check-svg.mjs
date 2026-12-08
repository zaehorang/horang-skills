#!/usr/bin/env node
// Lints animated SVG diagrams for the mistakes that fail silently in a browser.
// usage: node check-svg.mjs <file.svg> [more.svg ...]
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';

const files = process.argv.slice(2);
if (!files.length) {
  console.error('usage: node check-svg.mjs <file.svg> [more.svg ...]');
  process.exit(2);
}

const list = (v) => v.split(';').map((s) => s.trim()).filter((s) => s !== '');
const seconds = (v) => {
  const m = /^(\d*\.?\d+)(ms|s)$/.exec(v.trim());
  return m ? Number(m[1]) / (m[2] === 'ms' ? 1000 : 1) : null;
};

let failed = false;
for (const file of files) {
  const src = readFileSync(file, 'utf8');
  const errors = [];
  const warns = [];
  const at = (i) => `line ${src.slice(0, i).split('\n').length}`;

  try {
    execFileSync('xmllint', ['--noout', file], { stdio: 'pipe' });
  } catch (e) {
    if (e.code === 'ENOENT') warns.push('xmllint not found, XML well-formedness was not checked');
    else errors.push('not well-formed XML: ' + String(e.stderr).trim().split('\n')[0]);
  }

  const root = /<svg\b[^>]*>/.exec(src)?.[0] ?? '';
  if (!root) errors.push('no <svg> root element');
  if (root && !/xmlns="http:\/\/www\.w3\.org\/2000\/svg"/.test(root)) errors.push('<svg> is missing xmlns="http://www.w3.org/2000/svg" (it will not render in <img>)');
  if (root && !/viewBox="/.test(root)) errors.push('<svg> is missing viewBox (it will not scale)');
  if (/xlink:href=/.test(src) && !/xmlns:xlink=/.test(root)) errors.push('xlink:href is used but xmlns:xlink is not declared on <svg>');

  for (const m of src.matchAll(/<script\b/g)) errors.push(`${at(m.index)}: <script> never runs inside <img>`);
  for (const m of src.matchAll(/\son(?:click|load|mouse\w+|pointer\w+|focus\w*|begin|end|repeat|error)\s*=/g)) errors.push(`${at(m.index)}: event handler attributes never run inside <img>`);
  for (const m of src.matchAll(/(?:\s|:)(?:href|src)\s*=\s*["']\s*(?:https?:)?\/\//g)) errors.push(`${at(m.index)}: external resource, it will not load inside <img>`);
  for (const m of src.matchAll(/@import|url\(\s*["']?\s*(?:https?:)?\/\//g)) errors.push(`${at(m.index)}: external CSS resource, it will not load inside <img>`);
  for (const m of src.matchAll(/<foreignObject\b/g)) warns.push(`${at(m.index)}: <foreignObject> renders inconsistently inside <img>, use <text>`);

  const durations = [];
  let animCount = 0;
  for (const m of src.matchAll(/<(animate|animateTransform|animateMotion)\b([^>]*)>/g)) {
    animCount++;
    const where = `${at(m.index)} <${m[1]}>`;
    const a = Object.fromEntries([...m[2].matchAll(/([\w:-]+)\s*=\s*"([^"]*)"/g)].map((x) => [x[1], x[2]]));
    if (!a.dur) errors.push(`${where}: missing dur`);
    else {
      const d = seconds(a.dur);
      if (d === null) warns.push(`${where}: dur="${a.dur}" is not in s or ms, loop sync was not checked`);
      else durations.push({ d, where });
    }
    if (a.repeatCount !== 'indefinite') warns.push(`${where}: repeatCount is not "indefinite", it will stop after one run`);
    const calc = a.calcMode ?? (m[1] === 'animateMotion' ? 'paced' : 'linear');
    const values = a.values ? list(a.values) : null;
    const times = a.keyTimes ? list(a.keyTimes).map(Number) : null;
    const frames = values?.length ?? (a.keyPoints ? list(a.keyPoints).length : null);
    if (times) {
      if (times.some((t) => Number.isNaN(t) || t < 0 || t > 1)) errors.push(`${where}: keyTimes must be numbers from 0 to 1`);
      if (times[0] !== 0) errors.push(`${where}: keyTimes must start at 0`);
      if (calc !== 'discrete' && times.at(-1) !== 1) errors.push(`${where}: keyTimes must end at 1 unless calcMode="discrete"`);
      if (times.some((t, i) => i > 0 && t < times[i - 1])) errors.push(`${where}: keyTimes must not go backwards`);
      if (frames !== null && frames !== times.length) errors.push(`${where}: ${frames} values but ${times.length} keyTimes (the browser drops the whole animation)`);
    }
    if (calc === 'spline') {
      const splines = a.keySplines ? list(a.keySplines) : null;
      if (!splines) errors.push(`${where}: calcMode="spline" needs keySplines`);
      else {
        if (frames !== null && splines.length !== frames - 1) errors.push(`${where}: ${frames} values need ${frames - 1} keySplines, found ${splines.length}`);
        for (const s of splines) {
          const n = s.split(/[\s,]+/).map(Number);
          if (n.length !== 4 || n.some((v) => Number.isNaN(v) || v < 0 || v > 1)) errors.push(`${where}: bad keySpline "${s}" (need 4 numbers from 0 to 1)`);
        }
      }
      if (!times) errors.push(`${where}: calcMode="spline" needs keyTimes`);
    } else if (a.keySplines) warns.push(`${where}: keySplines is ignored without calcMode="spline"`);
  }

  const css = [...src.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/g)].map((m) => m[1]).join('\n');
  for (const m of css.matchAll(/animation\s*:\s*([^;}]+)/g)) {
    animCount++;
    if (/^\s*none\b/.test(m[1])) { animCount--; continue; }
    const t = /(\d*\.?\d+)(ms|s)\b/.exec(m[1]);
    if (t) durations.push({ d: seconds(t[0]), where: `CSS animation "${m[1].trim()}"` });
    if (!/\binfinite\b/.test(m[1])) warns.push(`CSS animation "${m[1].trim()}" is not infinite, it will stop after one run`);
  }
  // reduced motion: parse what the @media rule really hides, then check every moving element sits inside it
  const blank = (t) => t.replace(/[^\n]/g, ' ');
  const markup = src.replace(/<!--[\s\S]*?-->|<!\[CDATA\[[\s\S]*?\]\]>/g, blank).replace(/(<style\b[^>]*>)([\s\S]*?)(<\/style>)/g, (_, a, b, c) => a + blank(b) + c);
  const hidden = new Set();      // classes hidden under reduced motion
  const stopped = new Set();     // classes whose CSS animation is switched off under reduced motion
  let hasReducedRule = false;
  for (const mq of css.matchAll(/@media[^{]*prefers-reduced-motion\s*:\s*reduce[^{]*\{((?:[^{}]*\{[^}]*\})*)\s*\}/g)) {
    hasReducedRule = true;
    for (const r of mq[1].matchAll(/([^{}]+)\{([^}]*)\}/g)) {
      const hides = /display\s*:\s*none|visibility\s*:\s*hidden/.test(r[2]);
      const stops = /animation(?:-name)?\s*:\s*none/.test(r[2]);
      for (const sel of r[1].split(',')) for (const c of sel.matchAll(/\.([\w-]+)/g)) { if (hides) hidden.add(c[1]); if (stops) stopped.add(c[1]); }
    }
  }
  const smilTags = new Set(['animate', 'animateTransform', 'animateMotion', 'set']);
  const stack = [];
  const classed = [];            // {classes, hidden, line}
  const smilOutside = [];
  for (const m of markup.matchAll(/<(\/?)([\w:-]+)([^>]*?)(\/?)>/g)) {
    const [, close, tag, attrs, self] = m;
    if (close) { stack.pop(); continue; }
    const classes = (/\sclass\s*=\s*"([^"]*)"/.exec(attrs)?.[1] ?? '').split(/\s+/).filter(Boolean);
    const covered = classes.some((c) => hidden.has(c)) || stack.some((e) => e.covered);
    if (smilTags.has(tag) && !covered) smilOutside.push(`${at(m.index)} <${tag}>`);
    if (classes.length) classed.push({ classes, covered, line: at(m.index) });
    if (!self) stack.push({ tag, covered });
  }
  if (/@keyframes/.test(css) && !hasReducedRule) warns.push('CSS animations have no @media (prefers-reduced-motion: reduce) fallback');
  if (smilOutside.length || /<(animate|animateTransform|animateMotion|set)\b/.test(markup)) {
    if (!hasReducedRule) warns.push('SMIL animations are not hidden under reduced motion: put them in a class="motion" group and add @media (prefers-reduced-motion: reduce) { .motion { display: none } }');
    else if (!hidden.size) warns.push('the prefers-reduced-motion rule does not hide anything (use display: none on the motion class)');
    else if (smilOutside.length) warns.push(`SMIL animations outside the class hidden by reduced motion (.${[...hidden].join(', .')}): ${smilOutside.slice(0, 6).join(', ')}${smilOutside.length > 6 ? ` and ${smilOutside.length - 6} more` : ''}`);
  }
  for (const m of css.matchAll(/([^{}@]+)\{[^}]*\banimation(?:-name)?\s*:\s*(?!none)[^;}]+/g)) {
    for (const c of new Set([...m[1].matchAll(/\.([\w-]+)/g)].map((x) => x[1]))) {
      if (hidden.has(c) || stopped.has(c)) continue;
      const bad = classed.filter((e) => e.classes.includes(c) && !e.covered);
      if (bad.length) warns.push(`CSS-animated class .${c} is not hidden under reduced motion (${bad.slice(0, 4).map((e) => e.line).join(', ')}): wrap it in the motion group or add it to the reduced-motion rule`);
    }
  }

  if (!animCount) warns.push('no animation found, this is a static SVG');
  if (durations.length) {
    const master = Math.max(...durations.map((x) => x.d));
    const off = new Map();
    for (const { d } of durations) {
      const ratio = master / d;
      if (Math.abs(ratio - Math.round(ratio)) > 0.01) off.set(d, (off.get(d) ?? 0) + 1);
    }
    for (const [d, n] of off) warns.push(`${n} animation(s) run on ${d}s, which does not divide the ${master}s master loop: fine for an ambient loop, wrong for anything that must stay in step`);
  }
  for (const m of src.matchAll(/font-size="(\d*\.?\d+)"/g)) if (Number(m[1]) < 14) warns.push(`${at(m.index)}: font-size ${m[1]} is hard to read in a 680px column, keep text at 14 or more (key labels 19+)`);
  if (Buffer.byteLength(src) > 100_000) warns.push(`file is ${(Buffer.byteLength(src) / 1000).toFixed(0)} KB, keep diagrams under 100 KB`);

  console.log(`${errors.length ? 'FAIL' : 'OK  '} ${file} (${animCount} animations, ${errors.length} errors, ${warns.length} warnings)`);
  for (const e of errors) console.log('  error: ' + e);
  for (const w of warns) console.log('  warn:  ' + w);
  if (errors.length) failed = true;
}
process.exit(failed ? 1 : 0);
