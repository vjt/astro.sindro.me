#!/usr/bin/env -S node --experimental-websocket --no-warnings
// Open every page of a site on phone-size screens and say what sticks out sideways or is too small to tap.
// tools/check-mobile.mjs [https://astro.sindro.me] [http://127.0.0.1:9222]   (a Chrome with remote debugging)
const [site = 'https://astro.sindro.me', chrome = 'http://127.0.0.1:9222'] = process.argv.slice(2);
const widths = [320, 375, 430];
const get = async url => (await fetch(url)).text();
const pages = [];
for (const lang of ['en', 'it']) for (const m of (await get(`${site}/${lang}/sitemap.xml`)).matchAll(/<loc>([^<]+)/g)) pages.push(site + new URL(m[1]).pathname);
const socket = new WebSocket(JSON.parse(await get(chrome + '/json/version')).webSocketDebuggerUrl);
await new Promise(ok => { socket.onopen = ok; });
let last = 0; const waiting = new Map(), loaded = new Map();
socket.onmessage = e => {
  const m = JSON.parse(e.data);
  if (m.id) { const [ok, no] = waiting.get(m.id); waiting.delete(m.id); m.error ? no(new Error(m.error.message)) : ok(m.result); }
  else if (m.method === 'Page.loadEventFired') loaded.get(m.sessionId)?.();
};
const send = (method, params = {}, sessionId) => new Promise((ok, no) => { waiting.set(++last, [ok, no]); socket.send(JSON.stringify({ id: last, method, params, sessionId })); });
const look = `(() => {
  const w = document.documentElement.clientWidth, name = e => e.tagName.toLowerCase() + (e.className ? '.' + e.className : '') + ' "' + e.textContent.trim().replace(/\\s+/g, ' ').slice(0, 30) + '"', bad = [];
  if (document.documentElement.scrollWidth > w) bad.push('page ' + document.documentElement.scrollWidth + ' wide');
  for (const e of document.querySelectorAll('body *')) { const r = e.getBoundingClientRect(); if (r.width && (r.right > w + 1 || r.left < -1) && !e.closest('.types')) bad.push('out: ' + name(e) + ' to ' + Math.round(r.right)); }
  for (const e of document.querySelectorAll('nav a, .do *, .brand')) { const r = e.getBoundingClientRect(); if (r.height && r.height < 40 && !e.closest('small') && e.tagName !== 'SMALL') bad.push('low: ' + name(e) + ' ' + Math.round(r.height)); }
  return bad.slice(0, 6);
})()`;
const { browserContextId } = await send('Target.createBrowserContext');
const found = new Map(); let next = 0;
async function worker() {
  const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId, background: true });
  const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
  await send('Page.enable', {}, sessionId);
  while (next < pages.length) {
    const url = pages[next++], load = new Promise(ok => loaded.set(sessionId, ok));
    await send('Emulation.setDeviceMetricsOverride', { width: widths[0], height: 700, deviceScaleFactor: 1, mobile: true }, sessionId);
    await send('Page.navigate', { url }, sessionId); await load;
    for (const width of widths) {
      await send('Emulation.setDeviceMetricsOverride', { width, height: 700, deviceScaleFactor: 1, mobile: true }, sessionId);
      const { result } = await send('Runtime.evaluate', { expression: look, returnByValue: true }, sessionId);
      for (const what of result.value) { const k = `${width}: ${what}`; found.set(k, [...(found.get(k) ?? []), url]); }
    }
  }
}
try { await Promise.all(Array.from({ length: 6 }, worker)); } finally { await send('Target.disposeBrowserContext', { browserContextId }); socket.close(); }
for (const [what, where] of [...found].sort()) console.log(`${what}  (${where.length} pages, ${where[0]})`);
console.log(`${pages.length} pages, ${widths.join(' ')} px: ${found.size} things to fix`);
process.exitCode = found.size ? 1 : 0;
