// the button that copies the shooting data, the arrow keys that go from picture to picture, and the zoom of a picture
for (const b of document.querySelectorAll('[data-copy]')) {
  b.hidden = false;
  b.addEventListener('click', async () => {
    await navigator.clipboard.writeText(document.getElementById(b.dataset.copy).textContent);
    const was = b.textContent;
    b.textContent = b.dataset.done;
    setTimeout(() => { b.textContent = was; }, 1500);
  });
}
addEventListener('keydown', e => {
  if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
  const rel = { ArrowLeft: 'prev', ArrowRight: 'next' }[e.key];
  if (rel) document.querySelector(`a[rel=${rel}]`)?.click();
});
// Two fingers on a picture put it in a box over the page, where it grows under them. The box scrolls as any other, so it stops at the edges of
// the picture. The zoom of the browser would take the whole page with it, and does not know where the picture ends.
const box = document.createElement('div');
let pic, wide, high, size, at = { x: 0, y: 0 }, from;  // wide, high: as on the page; size: how many times that; at: where it begins on the screen, when there is black around it
box.className = 'near';
const fingers = e => { const [a, b] = e.touches; return { x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2, far: Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY) }; };
function put(times, x, y) {
  const within = (v, room) => Math.max(0, Math.min(v, room));
  size = times;
  at = { x: within(x, box.clientWidth - wide * size), y: within(y, box.clientHeight - high * size) };
  pic.style.transform = `translate(${at.x}px, ${at.y}px) scale(${size})`;
  box.scrollTo(-x, -y);
}
function start(e) {
  if (e.touches.length !== 2) return;
  if (!box.isConnected) {
    const img = e.currentTarget.querySelector('img'), r = img.getBoundingClientRect();
    [pic, wide, high] = [img.cloneNode(), r.width, r.height];
    pic.style.width = `${wide}px`;
    pic.decoding = 'sync';
    box.replaceChildren(pic);
    document.body.append(box);
    put(1, r.left, r.top);
    pic.sizes = '200vw';  // the copy that the page has is as large as the screen: now the larger one comes
  }
  from = { ...fingers(e), size, left: at.x - box.scrollLeft, top: at.y - box.scrollTop };
}
function move(e) {
  if (!from || e.touches.length !== 2) return;
  e.preventDefault();
  const to = fingers(e), times = Math.max(1, from.size * to.far / from.far), k = times / from.size;
  put(times, to.x - (from.x - from.left) * k, to.y - (from.y - from.top) * k);
}
function end(e) {
  if (e.touches.length > 1) return;
  from = null;
  if (size === 1) box.remove();
}
for (const e of [box, ...document.querySelectorAll('.view, .single a')]) {
  e.addEventListener('touchstart', start, { passive: true });
  e.addEventListener('touchmove', move, { passive: false });
  e.addEventListener('touchend', end);
  e.addEventListener('touchcancel', end);
}
box.addEventListener('click', () => box.remove());
matchMedia('(orientation: portrait)').addEventListener('change', () => box.remove());  // the page has made it as large as the other screen
