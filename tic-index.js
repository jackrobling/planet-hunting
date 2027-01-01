(() => {
  const byId = id => document.getElementById(id);
  const rows = [...byId("tic-list").tBodies[0].rows];
  const input = byId("tic"), filter = byId("filter"), clear = byId("reset");
  function update() {
    const query = input.value.trim().replace(/^tic\s*[-#:]?\s*/i, "").replace(/[ ,]/g, "");
    let shown = 0;
    for (const row of rows) {
      row.hidden = !row.cells[0].dataset.v.includes(query) ||
        Boolean(filter.value && filter.value !== row.dataset.group);
      if (!row.hidden) shown++;
    }
    clear.hidden = !input.value && !filter.value;
    byId("count").textContent = shown === rows.length ? shown + " stars" : shown + " of " + rows.length + " stars";
    byId("empty").hidden = shown > 0;
  }
  clear.addEventListener("click", () => {
    input.value = filter.value = "";
    update();
    input.focus();
  });
  input.addEventListener("input", update);
  filter.addEventListener("change", update);
  window.addEventListener("pageshow", update);
  byId("tools").hidden = false;
  update();
})();
