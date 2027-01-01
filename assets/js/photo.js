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
// Two fingers zoom with the zoom of the browser, which takes the whole page with it: while it is larger the style hides all but the picture.
// The browser has taken the copy that is as large as the screen, and zooming does not make it ask for another one.
const img = document.querySelector('.view img[srcset]');
visualViewport.addEventListener('resize', () => {
  const near = visualViewport.scale > 1;
  document.documentElement.classList.toggle('near', near);
  if (near && img) img.sizes = '200vw';
});
