import path from 'node:path';
import { cdpConnect, resolveWsEndpoint, attachPage, evaluate, sleep, screenshot } from './lib.mjs';

const [ep, sub, filePath, out] = process.argv.slice(2);
const absolute = path.resolve(filePath);
const c = await cdpConnect(await resolveWsEndpoint(ep));

try {
  const p = await attachPage(c, sub);
  await c.send('Page.enable', {}, p.sessionId);
  await c.send('DOM.enable', {}, p.sessionId);
  await c.send('Page.setInterceptFileChooserDialog', { enabled: true }, p.sessionId);

  let chooser = null;
  c.on((msg) => {
    if (msg.method === 'Page.fileChooserOpened') chooser = msg.params;
  });

  // 菜单里点“上传文件”
  const target = await evaluate(c, p.sessionId, `(() => {
    const b = [...document.querySelectorAll('[role="menuitem"], button, [role="button"]')]
      .find(x => (x.innerText || '').trim() === '上传文件');
    if (!b) return null;
    const r = b.getBoundingClientRect();
    return { x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2) };
  })()`);
  if (!target) throw new Error('menu item 上传文件 not found (open the 新建 menu first)');

  for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) {
    await c.send('Input.dispatchMouseEvent', {
      type, x: target.x, y: target.y, button: type === 'mouseMoved' ? 'none' : 'left',
      clickCount: type === 'mouseMoved' ? 0 : 1,
    }, p.sessionId);
    await sleep(80);
  }

  for (let i = 0; i < 40 && !chooser; i += 1) await sleep(100);
  if (!chooser) throw new Error('file chooser did not open');

  await c.send('DOM.setFileInputFiles', { files: [absolute], backendNodeId: chooser.backendNodeId }, p.sessionId);
  await sleep(6000);

  const state = await evaluate(c, p.sessionId, `(() => ({
    text: document.body.innerText.slice(-260),
    hasName: document.body.innerText.includes(${JSON.stringify(path.basename(absolute))})
  }))()`);
  if (out) await screenshot(c, p.sessionId, out);
  console.log(JSON.stringify({ file: absolute, chooser: !!chooser, ...state }, null, 1));
} finally { c.close(); }
