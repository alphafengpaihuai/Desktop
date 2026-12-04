import fs from 'node:fs';
import { cdpConnect, resolveWsEndpoint, attachPage, evaluate, sleep, screenshot } from './lib.mjs';
const [ep, sub, textFile, out] = process.argv.slice(2);
const lines = fs.readFileSync(textFile, 'utf8').replace(/\r/g, '').split('\n').filter((l) => l.trim());
const c = await cdpConnect(await resolveWsEndpoint(ep));
const key = async (p, k, code, vk, mods = 0) => {
  await c.send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: k, code, windowsVirtualKeyCode: vk, modifiers: mods }, p.sessionId);
  await c.send('Input.dispatchKeyEvent', { type: 'keyUp', key: k, code, windowsVirtualKeyCode: vk, modifiers: mods }, p.sessionId);
  await sleep(70);
};
try {
  const p = await attachPage(c, sub);
  const r = await evaluate(c, p.sessionId, `(() => {
    const e = [...document.querySelectorAll('div.ProseMirror[contenteditable="true"]')].filter(x => x.getBoundingClientRect().width > 400)[0];
    if (!e) return null; const b = e.getBoundingClientRect();
    return { x: Math.round(b.x + 60), y: Math.round(b.y + 18), len: (e.innerText || '').length };
  })()`);
  if (!r) throw new Error('editor not found');
  for (const t of ['mouseMoved','mousePressed','mouseReleased']) {
    await c.send('Input.dispatchMouseEvent', { type: t, x: r.x, y: r.y, button: t==='mouseMoved'?'none':'left', clickCount: t==='mouseMoved'?0:1 }, p.sessionId);
    await sleep(80);
  }
  await key(p, 'ArrowDown', 'ArrowDown', 40, 4); // Cmd+Down = 文末
  await sleep(200);
  await key(p, 'Enter', 'Enter', 13, 8);
  await key(p, 'Enter', 'Enter', 13, 8);
  for (const [i, line] of lines.entries()) {
    await c.send('Input.insertText', { text: line }, p.sessionId);
    if (i < lines.length - 1) await key(p, 'Enter', 'Enter', 13, 8);
    await sleep(60);
  }
  await sleep(1500);
  const st = await evaluate(c, p.sessionId, `(() => {
    const e = [...document.querySelectorAll('div.ProseMirror')].filter(x => x.getBoundingClientRect().width > 400)[0];
    return { before: ${r.len}, after: (e.innerText || '').length, tail: (e.innerText || '').slice(-160) };
  })()`);
  if (out) await screenshot(c, p.sessionId, out);
  console.log(JSON.stringify(st, null, 1));
} finally { c.close(); }
