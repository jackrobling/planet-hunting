(function () {
  const sel = id => document.getElementById(id);
  const query = sel('find-star'), group = sel('result-type'), subset = sel('subset');
  const rows = Array.from(sel('signals').tBodies[0].rows);
  const result = sel('result-count');
  function apply() {
    let count = 0;
    const tics = new Set();
    const text = query.value.trim().toLowerCase().replace(/^tic\s*/, '');
    for (const row of rows) {
      const d = row.dataset;
      row.hidden = !row.textContent.toLowerCase().includes(text) ||
        (group.value && d.result !== group.value) ||
        (subset.value && !d.set.split(' ').includes(subset.value)) || false;
      if (!row.hidden) { count++; tics.add(d.tic); }
    }
    result.textContent = count + (count === 1 ? ' signal on ' : ' signals on ') + tics.size + (tics.size === 1 ? ' star' : ' stars');
    sel('no-rows').hidden = count !== 0;
  }
  function reset() { query.value = group.value = subset.value = ''; apply(); }
  [query, group, subset].forEach(e => e.addEventListener('input',apply));
  sel('reset').addEventListener('click',reset);
  document.querySelectorAll('#v41 [data-pick]').forEach(a => a.addEventListener('click', () => {
    reset(); group.value = a.dataset.pick; apply();
  }));
  sel('filters').hidden = false;
  apply();
})();
