import fs from 'node:fs';
import { cdpConnect, resolveWsEndpoint, attachPage, evaluate, sleep, screenshot } from './lib.mjs';
const [ep, sub, bodyFile, out] = process.argv.slice(2);
const lines = fs.readFileSync(bodyFile, 'utf8').replace(/\r/g, '').split('\n');
const c = await cdpConnect(await resolveWsEndpoint(ep));
const pressEnter = async (p) => {
  await c.send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, modifiers: 8 }, p.sessionId);
  await c.send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, modifiers: 8 }, p.sessionId);
  await sleep(60);
};
try {
  const p = await attachPage(c, sub);
  const r = await evaluate(c, p.sessionId, `(() => {
    const eds = [...document.querySelectorAll('div.ProseMirror[contenteditable="true"]')]
      .map(e => ({ e, b: e.getBoundingClientRect() }))
      .filter(o => o.b.width > 400);
    const main = eds[0];
    if (!main) return null;
    return { x: Math.round(main.b.x + 60), y: Math.round(main.b.y + 18) };
  })()`);
  if (!r) throw new Error('body editor not found');
  for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) {
    await c.send('Input.dispatchMouseEvent', { type, x: r.x, y: r.y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: type === 'mouseMoved' ? 0 : 1 }, p.sessionId);
    await sleep(80);
  }
  await sleep(300);
  // 清空
  await c.send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: 'a', code: 'KeyA', modifiers: 4, windowsVirtualKeyCode: 65 }, p.sessionId);
  await c.send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'a', code: 'KeyA', modifiers: 4, windowsVirtualKeyCode: 65 }, p.sessionId);
  await sleep(120);
  await c.send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: 'Backspace', code: 'Backspace', windowsVirtualKeyCode: 8 }, p.sessionId);
  await c.send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Backspace', code: 'Backspace', windowsVirtualKeyCode: 8 }, p.sessionId);
  await sleep(300);

  for (const [i, line] of lines.entries()) {
    if (line.trim()) await c.send('Input.insertText', { text: line }, p.sessionId);
    if (i < lines.length - 1) await pressEnter(p);
  }
  await sleep(2500);
  const st = await evaluate(c, p.sessionId, `(() => {
    const e = [...document.querySelectorAll('div.ProseMirror[contenteditable="true"]')].filter(x => x.getBoundingClientRect().width > 400)[0];
    return { len: (e.innerText || '').length, text: (e.innerText || '').slice(0, 400) };
  })()`);
  if (out) await screenshot(c, p.sessionId, out);
  console.log(JSON.stringify(st, null, 1));
} finally { c.close(); }
