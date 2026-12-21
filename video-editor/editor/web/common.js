// Shared helpers for the Claude Edit pages.
const CE = {
  async load() {
    const r = await fetch('/api/project');
    return r.json();
  },
  async post(url, body) {
    const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    return r.json();
  },
  fmt(t) {
    if (t == null || isNaN(t)) return '-';
    const m = Math.floor(t / 60), s = (t % 60).toFixed(2).padStart(5, '0');
    return `${m}:${s}`;
  },
  beatDur(b) {
    return b.ranges && b.ranges.length ? b.ranges.reduce((a, [s, e]) => a + (e - s), 0) : (b.duration || 3);
  },
  el(tag, attrs = {}, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === 'class') e.className = v;
      else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
      else if (v !== undefined && v !== null) e.setAttribute(k, v);
    }
    for (const k of kids.flat()) if (k != null) e.append(k.nodeType ? k : document.createTextNode(k));
    return e;
  },
  // A small form for one beat. Edits go straight into the beat object.
  beatForm(b, onChange) {
    const field = (label, key, type = 'text', opts) => {
      let input;
      if (type === 'select') {
        input = CE.el('select', {}, ...opts.map(o => CE.el('option', { value: o, ...(b[key] === o ? { selected: '' } : {}) }, o)));
      } else if (type === 'textarea') {
        input = CE.el('textarea', { rows: 2 });
        input.value = b[key] || '';
      } else {
        input = CE.el('input', { type });
        const v = b[key];
        input.value = Array.isArray(v) ? v.join('، ') : (v ?? '');
      }
      input.addEventListener('input', () => {
        let v = input.value;
        if (key === 'keywords') v = v.split(/[,،]/).map(x => x.trim()).filter(Boolean);
        else if (type === 'number') v = v === '' ? null : Number(v);
        else if (key === 'broll' && v.trim() === '') v = null;
        b[key] = v;
        onChange && onChange(b, key);
      });
      return CE.el('label', { class: 'f f-' + key }, CE.el('span', {}, label), input);
    };
    return CE.el('div', { class: 'form' },
      field('Type', 'type', 'select', ['hook', 'caption', 'stat', 'lowerthird', 'endcard']),
      field('Headline', 'headline'),
      field('Label', 'label'),
      field('Number', 'number', 'number'),
      field('Suffix', 'suffix'),
      field('Keywords (gold)', 'keywords'),
      field('B-roll file (broll/)', 'broll'),
      field('Notes for Claude', 'notes', 'textarea'),
    );
  },
  async pollJob(logEl, done) {
    const tick = async () => {
      const d = await CE.load();
      logEl.textContent = d.job.log || '';
      logEl.scrollTop = logEl.scrollHeight;
      if (d.job.running) setTimeout(tick, 1000);
      else done && done(d);
    };
    tick();
  },
};
