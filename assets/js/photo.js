// the button that copies the shooting data, and the arrow keys that go from picture to picture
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
