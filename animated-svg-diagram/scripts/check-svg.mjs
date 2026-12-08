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
  if (/@keyframes/.test(css) && !/prefers-reduced-motion/.test(css)) warns.push('CSS animations have no @media (prefers-reduced-motion: reduce) fallback');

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
  for (const m of src.matchAll(/font-size="(\d*\.?\d+)"/g)) if (Number(m[1]) < 10) warns.push(`${at(m.index)}: font-size ${m[1]} is hard to read, keep text at 10 or more`);
  if (Buffer.byteLength(src) > 100_000) warns.push(`file is ${(Buffer.byteLength(src) / 1000).toFixed(0)} KB, keep diagrams under 100 KB`);

  console.log(`${errors.length ? 'FAIL' : 'OK  '} ${file} (${animCount} animations, ${errors.length} errors, ${warns.length} warnings)`);
  for (const e of errors) console.log('  error: ' + e);
  for (const w of warns) console.log('  warn:  ' + w);
  if (errors.length) failed = true;
}
process.exit(failed ? 1 : 0);
