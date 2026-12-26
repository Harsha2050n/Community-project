// Progressive enhancement: every page still works with JavaScript off.
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

// Mobile menu
const menu = $('.menu');
menu?.addEventListener('click', () =>
  menu.setAttribute('aria-expanded', $('nav').classList.toggle('open')));

// Dismissible messages
$$('[role=status]').forEach(m => {
  const x = document.createElement('button');
  x.type = 'button'; x.className = 'close'; x.textContent = '×';
  x.setAttribute('aria-label', 'Dismiss');
  x.onclick = () => m.remove();
  m.append(x);
});

// Ask before actions that are hard to undo
$$('form[data-confirm]').forEach(f => f.addEventListener('submit', e => {
  if (!confirm(f.dataset.confirm)) e.preventDefault();
}));

// Show / hide password
$$('input[type=password]').forEach(input => {
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'link reveal'; b.textContent = 'Show password';
  b.onclick = () => {
    const hidden = input.type === 'password';
    input.type = hidden ? 'text' : 'password';
    b.textContent = hidden ? 'Hide password' : 'Show password';
  };
  input.closest('label').after(b);
});

// Live search and filter for cards and table rows
$$('[data-filter]').forEach(box => {
  const items = $$(box.dataset.filter);
  const search = $('input[type=search]', box), chips = $$('[data-kind]', box);
  const empty = $('.empty', box);
  let kind = '';
  const apply = () => {
    const text = search.value.trim().toLowerCase();
    let shown = 0;
    items.forEach(it => {
      const ok = it.textContent.toLowerCase().includes(text) && (!kind || it.dataset.type === kind);
      it.hidden = !ok;
      if (ok) shown++;
    });
    empty.hidden = shown > 0 || items.length === 0;
  };
  search.addEventListener('input', apply);
  chips.forEach(c => c.addEventListener('click', () => {
    kind = c.dataset.kind;
    chips.forEach(o => o.setAttribute('aria-pressed', o === c));
    apply();
  }));
  box.hidden = false;
});

// Count up the headline numbers
if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
  $$('.stat b').forEach(el => {
    const end = Number(el.textContent);
    if (!end) return;
    const t0 = performance.now();
    const step = t => {
      const p = Math.max(0, Math.min((t - t0) / 700, 1));
      el.textContent = p < 1 ? Math.round(end * p) : end;
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });
}

// New activity: check times as they are typed, and count description characters
const start = $('[name=start]'), end = $('[name=end]');
if (start && end) {
  const check = () => end.setCustomValidity(
    start.value && end.value && end.value <= start.value ? 'End time must be after start time.' : '');
  start.addEventListener('input', check);
  end.addEventListener('input', check);
}
$$('textarea[maxlength]').forEach(t => {
  const n = document.createElement('small');
  const update = () => n.textContent = `${t.value.length} / ${t.maxLength} characters`;
  t.addEventListener('input', update); update(); t.after(n);
});
