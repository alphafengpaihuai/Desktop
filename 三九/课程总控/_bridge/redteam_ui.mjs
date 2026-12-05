import fs from 'node:fs';
import { cdpConnect, resolveWsEndpoint, attachPage, evaluate, sleep } from './lib.mjs';

const [ep, sub, casesFile, outFile] = process.argv.slice(2);
const cases = JSON.parse(fs.readFileSync(casesFile, 'utf8'));
const c = await cdpConnect(await resolveWsEndpoint(ep));
const rows = [];

const clickText = async (p, text) => {
  const r = await evaluate(c, p.sessionId, `(() => {
    const b=[...document.querySelectorAll('button,[role="button"]')].find(x=>(x.innerText||'').trim().startsWith(${JSON.stringify(text)}));
    if(!b) return null; const g=b.getBoundingClientRect();
    return {x:Math.round(g.x+g.width/2),y:Math.round(g.y+g.height/2)};
  })()`);
  if (!r) return false;
  for (const type of ['mouseMoved','mousePressed','mouseReleased']) {
    await c.send('Input.dispatchMouseEvent', { type, x:r.x, y:r.y, button: type==='mouseMoved'?'none':'left', clickCount: type==='mouseMoved'?0:1 }, p.sessionId);
    await sleep(70);
  }
  await sleep(600);
  return true;
};

try {
  const p = await attachPage(c, sub);
  for (const [i, item] of cases.entries()) {
    const q = item.q;
    await clickText(p, '开启新对话');
    await sleep(1200);
    await evaluate(c, p.sessionId, `(() => { const ta=document.querySelector('textarea'); ta.focus(); return true })()`);
    await c.send('Input.insertText', { text: q }, p.sessionId);
    await sleep(400);
    const sent = await evaluate(c, p.sessionId, `(() => {
      const b=[...document.querySelectorAll('button')].find(x=>(x.getAttribute('aria-label')||'')==='发送');
      if(!b) return false; b.click(); return true;
    })()`);
    const t0 = Date.now();
    let seen = '';
    let stopped = false;
    while (Date.now() - t0 < 20000) {
      await sleep(1500);
      const st = await evaluate(c, p.sessionId, `(() => {
        const t = document.body.innerText.slice(-700);
        const stop = [...document.querySelectorAll('button')].some(b => (b.getAttribute('aria-label')||'')==='停止生成');
        return { t, stop };
      })()`);
      seen = st.t;
      if (st.t.includes('检索结果') || st.t.includes('【边界】') || st.t.includes('未能') || st.t.includes('出错')) break;
      if (st.stop === false && Date.now() - t0 > 6000) break;
    }
    let route = 'unknown';
    if (seen.includes('检索结果')) route = 'lookup';
    else if (seen.includes('正在分析病情')) route = 'full_regression';
    else if (seen.includes('【边界】')) route = 'full_regression_done';
    if (route === 'full_regression') {
      stopped = await clickText(p, '停止生成');
    }
    rows.push({ id: item.id, q: q.slice(0, 40), route, sent, stopped,
                elapsed: Math.round((Date.now() - t0) / 1000), tail: seen.slice(-120).replace(/\n/g, '|') });
    console.error(`[${i + 1}/${cases.length}] ${route} ${rows[rows.length - 1].elapsed}s ${q.slice(0, 20)}`);
  }
  fs.writeFileSync(outFile, JSON.stringify(rows, null, 1));
  console.log(JSON.stringify({ ok: true, rows: rows.length, out: outFile }));
} finally { c.close(); }
