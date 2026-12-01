(async () => {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmt = (v, d = 0) => (v === null || v === undefined || isNaN(v) ? '–' : Number(v).toLocaleString('en-GB', { maximumFractionDigits: d, minimumFractionDigits: d }));
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const CLUSTER_COL = { 'Clean & stable grids': '--green', 'Clean but fast-growing grids': '--lime', 'Fast decarbonisers': '--blue',
    'Large fossil-heavy grids': '--orange', 'Small fossil-dependent grids': '--red' };
  const ccol = (n) => `var(${CLUSTER_COL[n] || '--grey'})`;

  // ---------------------------------------------------------------- routing
  const VIEWS = ['siting', 'country', 'scenarios', 'ireland', 'about'];
  const charts = {};
  function route() {
    const v = VIEWS.includes(location.hash.slice(1)) ? location.hash.slice(1) : 'siting';
    VIEWS.forEach((x) => { $('v-' + x).hidden = x !== v; });
    document.querySelectorAll('#nav a').forEach((a) => a.classList.toggle('on', a.getAttribute('href') === '#' + v));
    ({ country: drawCountry, scenarios: drawScen, ireland: drawIreland })[v]?.();
  }

  const D = await fetch('data/data.json').then((r) => r.json());
  const C = D.countries;
  const names = Object.keys(C).sort();
  if (window.Chart) { Chart.defaults.font.family = 'Inter, system-ui, sans-serif'; Chart.defaults.color = css('--mute'); Chart.defaults.borderColor = css('--line'); }
  const mkChart = (id, cfg) => { if (!window.Chart) return; charts[id]?.destroy(); charts[id] = new Chart($(id), cfg); };

  // ---------------------------------------------------------------- siting
  const candidates = names.filter((n) => C[n].cluster);
  [...new Set(candidates.map((n) => C[n].cluster))].sort().forEach((c) => $('clusterFilter').insertAdjacentHTML('beforeend', `<option>${esc(c)}</option>`));
  const pctRank = (arr) => { const s = [...arr].sort((a, b) => a - b); return arr.map((v) => (s.filter((x) => x < v).length + (s.filter((x) => x === v).length + 1) / 2) / s.length); };
  function siting() {
    const mw = +$('mw').value || 100, pue = +$('pue').value || 1.2, util = (+$('util').value || 80) / 100;
    const gwh = mw * 8760 * util * pue / 1000;
    const rows = candidates.map((n) => {
      const fc = C[n].fc.filter((r) => r[0] >= 2026 && r[0] <= 2030);
      const ciAvg = fc.reduce((a, r) => a + r[1], 0) / fc.length;
      const f30 = C[n].fc.find((r) => r[0] === 2030);
      return { n, cluster: C[n].cluster, ci30: f30[1], unc: f30[3] - f30[2], kt: gwh * ciAvg / 1000, grid: gwh / 1000 / C[n].demand_2024 * 100 };
    });
    const re = pctRank(rows.map((r) => r.kt)), rg = pctRank(rows.map((r) => r.grid)), ru = pctRank(rows.map((r) => r.unc));
    rows.forEach((r, i) => { r.score = 100 * (1 - (0.7 * re[i] + 0.2 * rg[i] + 0.1 * ru[i])); });
    rows.sort((a, b) => b.score - a.score);
    rows.forEach((r, i) => { r.rank = i + 1; });
    const med = [...rows].sort((a, b) => a.kt - b.kt)[Math.floor(rows.length / 2)].kt;
    const best = rows[0];
    $('sitingStats').innerHTML = `
      <div class="stat"><div class="n">${fmt(gwh)} GWh</div><div class="l">Campus electricity per year</div></div>
      <div class="stat"><div class="n" style="color:var(--green)">${esc(best.n)}</div><div class="l">Best site: ${fmt(best.kt)} kt CO₂ a year</div></div>
      <div class="stat"><div class="n">${fmt(med - best.kt)} kt</div><div class="l">CO₂ avoided each year vs the median country (${fmt(med)} kt)</div></div>`;
    const f = $('clusterFilter').value, q = $('search').value.trim().toLowerCase();
    const show = rows.filter((r) => (!f || r.cluster === f) && (!q || r.n.toLowerCase().includes(q)));
    const maxKt = Math.max(...rows.map((r) => r.kt));
    $('rankTable').innerHTML = `<thead><tr><th class="r">Rank</th><th>Country</th><th>Group</th><th class="r">2030 gCO₂/kWh</th><th>kt CO₂ / year</th><th class="r">Grid share</th><th class="r">Score</th></tr></thead><tbody>` +
      show.map((r) => `<tr><td class="r">${r.rank}</td><td>${esc(r.n)}</td><td><span class="pill" style="--c:${ccol(r.cluster)}">${esc(r.cluster)}</span></td>
        <td class="r">${fmt(r.ci30)}</td><td class="bar-cell"><div style="display:flex;gap:8px;align-items:center"><i style="width:${Math.max(2, r.kt / maxKt * 110)}px;--c:${ccol(r.cluster)}"></i><span>${fmt(r.kt)}</span></div></td>
        <td class="r">${fmt(r.grid, 1)}%</td><td class="r">${fmt(r.score)}</td></tr>`).join('') + '</tbody>';
  }
  ['mw', 'pue', 'util', 'clusterFilter', 'search'].forEach((id) => $(id).addEventListener('input', siting));
  siting();

  // ---------------------------------------------------------------- country
  names.forEach((n) => { $('countrySel').insertAdjacentHTML('beforeend', `<option>${esc(n)}</option>`); $('compareSel').insertAdjacentHTML('beforeend', `<option>${esc(n)}</option>`); });
  $('countrySel').value = 'Ireland'; $('compareSel').value = 'France';
  function series(n, color) {
    const h = C[n].hist, f = C[n].fc;
    const years = [...h.map((r) => r[0]), ...f.map((r) => r[0])];
    const last = h[h.length - 1];
    return [
      { label: `${n} actual`, data: h.map((r) => ({ x: r[0], y: r[1] })), borderColor: color, backgroundColor: color, pointRadius: 0, borderWidth: 2 },
      { label: `${n} forecast`, data: [{ x: last[0], y: last[1] }, ...f.map((r) => ({ x: r[0], y: r[1] }))], borderColor: color, borderDash: [6, 4], pointRadius: 2, borderWidth: 2 },
      { label: `${n} 80% interval`, data: f.map((r) => ({ x: r[0], y: r[3] })), borderColor: 'transparent', backgroundColor: color + '33', pointRadius: 0, fill: '+1' },
      { label: '_lo', data: f.map((r) => ({ x: r[0], y: r[2] })), borderColor: 'transparent', pointRadius: 0, fill: false },
    ];
  }
  function drawCountry() {
    const a = $('countrySel').value, b = $('compareSel').value;
    const ds = [...series(a, '#1F7A4D'), ...(b && b !== a ? series(b, '#2E62C9') : [])];
    mkChart('countryChart', { type: 'line', data: { datasets: ds }, options: { maintainAspectRatio: false, parsing: false,
      scales: { x: { type: 'linear', ticks: { callback: (v) => String(v) } }, y: { beginAtZero: true, title: { display: true, text: 'gCO₂ per kWh' } } },
      plugins: { legend: { labels: { filter: (i) => !i.text.startsWith('_') } } } } });
    const c = C[a], h = c.hist, f30 = c.fc.find((r) => r[0] === 2030), h14 = h.find((r) => r[0] === 2014);
    $('countryStats').innerHTML = `
      <div class="stat"><div class="n">${fmt(h[h.length - 1][1])}</div><div class="l">${esc(a)} 2024, gCO₂/kWh${h14 ? ` (2014: ${fmt(h14[1])})` : ''}</div></div>
      <div class="stat"><div class="n">${fmt(f30[1])}</div><div class="l">Forecast 2030 (80% range ${fmt(f30[2])}–${fmt(f30[3])})</div></div>
      <div class="stat"><div class="n" style="font-size:22px;padding-top:8px"><span class="pill" style="--c:${ccol(c.cluster)}">${esc(c.cluster || 'Not a candidate (< 20 TWh)')}</span></div><div class="l">Siting group · demand ${fmt(c.demand_2024)} TWh</div></div>`;
  }
  ['countrySel', 'compareSel'].forEach((id) => $(id).addEventListener('change', drawCountry));

  // ---------------------------------------------------------------- scenarios
  const SC = { 'Lift-Off': '#B23B3B', Base: '#1F3864', 'High Efficiency': '#1F7A4D', Headwinds: '#8a8f98' };
  Object.keys(D.scenarios).forEach((s) => $('scenSel').insertAdjacentHTML('beforeend', `<option${s === 'Base' ? ' selected' : ''}>${esc(s)}</option>`));
  function drawScen() {
    mkChart('scenChart', { type: 'line', data: { datasets: Object.entries(D.scenarios).map(([s, v]) => ({ label: s, borderColor: SC[s], backgroundColor: SC[s], pointRadius: 0, borderWidth: 2.5,
      data: Object.entries(v).map(([y, t]) => ({ x: +y, y: t })) })) },
      options: { maintainAspectRatio: false, parsing: false, scales: { x: { type: 'linear', ticks: { callback: (v) => String(v) } }, y: { title: { display: true, text: 'TWh per year' } } },
        plugins: { title: { display: true, text: 'Global data-centre electricity (IEA scenarios)' } } } });
    scenStats();
  }
  function scenStats() {
    const s = $('scenSel').value, share = +$('shareClean').value / 100; $('shareOut').textContent = Math.round(share * 100) + '%';
    const newTwh = D.scenarios[s]['2030'] - 415;
    const bau = newTwh * D.ci_bau_2030 / 1000, mix = newTwh * ((1 - share) * D.ci_bau_2030 + share * D.ci_clean_2030) / 1000;
    $('scenStats').innerHTML = `
      <div class="stat"><div class="n">${fmt(newTwh)} TWh</div><div class="l">New data-centre demand in 2030 vs 2024 (${esc(s)})</div></div>
      <div class="stat"><div class="n">${fmt(bau)} Mt</div><div class="l">CO₂ per year if built where data centres are today</div></div>
      <div class="stat"><div class="n" style="color:var(--green)">${fmt(bau - mix)} Mt</div><div class="l">avoided by siting ${Math.round(share * 100)}% on clean grids (${fmt(mix)} Mt remains)</div></div>`;
  }
  $('scenSel').addEventListener('change', scenStats); $('shareClean').addEventListener('input', scenStats);

  // ---------------------------------------------------------------- Ireland
  function drawIreland() {
    const I = D.ireland, ann = I.annual;
    const cols = ['#2E62C9', '#1F7A4D', '#D98B1E', '#1F3864', '#B23B3B', '#8a8f98'];
    const fc = Object.entries(I.forecast_gwh), sh = Object.entries(I.forecast_share);
    mkChart('ieChart', { type: 'line', data: { datasets: [
      { label: 'Actual (CSO)', data: ann.filter((r) => r[0] <= 2025).map((r) => ({ x: r[0], y: r[1] })), borderColor: '#111', backgroundColor: '#111', borderWidth: 2.5 },
      ...fc.map(([k, v], i) => ({ label: k, data: Object.entries(v).map(([y, g]) => ({ x: +y, y: g })), borderColor: cols[i], borderDash: [6, 4], pointRadius: 0, borderWidth: 2 }))] },
      options: { maintainAspectRatio: false, parsing: false, scales: { x: { type: 'linear', ticks: { callback: (v) => String(v) } }, y: { title: { display: true, text: 'GWh per year' } } },
        plugins: { title: { display: true, text: 'Data-centre electricity in Ireland' }, legend: { labels: { boxWidth: 12, font: { size: 11 } } } } } });
    mkChart('ieShare', { type: 'line', data: { datasets: [
      { label: 'Actual (CSO)', data: ann.map((r) => ({ x: r[0], y: r[3] })), borderColor: '#111', backgroundColor: '#111', borderWidth: 2.5 },
      ...sh.map(([k, v], i) => ({ label: k, data: Object.entries(v).map(([y, g]) => ({ x: +y, y: g })), borderColor: cols[i], borderDash: [6, 4], pointRadius: 0, borderWidth: 2 }))] },
      options: { maintainAspectRatio: false, parsing: false, scales: { x: { type: 'linear', ticks: { callback: (v) => String(v) } }, y: { beginAtZero: true, title: { display: true, text: '% of metered electricity' } } },
        plugins: { title: { display: true, text: 'Share of Ireland’s electricity used by data centres' }, legend: { display: false } } } });
    const base = I.forecast_share['IEA Base growth'], holt = I.forecast_share['Damped trend (Holt)'];
    $('ieStats').innerHTML = `
      <div class="stat"><div class="n">5% → 23%</div><div class="l">Data-centre share of Irish electricity, 2015 → 2025</div></div>
      <div class="stat"><div class="n">${fmt(holt['2030'])}–${fmt(base['2030'])}%</div><div class="l">Share in 2030: damped trend to IEA Base growth</div></div>
      <div class="stat"><div class="n">+10%</div><div class="l">Growth in 2024 and 2025, down from 31–32% in 2021–22: grid limits are biting</div></div>`;
    $('ieTable').innerHTML = `<thead><tr><th>Model (trained 2015–2022)</th><th class="r">Test error 2023–24 (MAPE)</th><th class="r">2030 GWh</th><th class="r">2030 share</th></tr></thead><tbody>` +
      fc.map(([k, v]) => `<tr><td>${esc(k)}</td><td class="r">${I.test_mape[k] !== undefined ? fmt(I.test_mape[k], 1) + '%' : 'scenario'}</td><td class="r">${fmt(v['2030'])}</td><td class="r">${fmt(I.forecast_share[k]['2030'])}%</td></tr>`).join('') + '</tbody>';
  }

  // ---------------------------------------------------------------- about
  const M = D.meta;
  $('perfTable').innerHTML = `<thead><tr><th>Check</th><th class="r">Model</th><th class="r">No-change baseline</th></tr></thead><tbody>
    <tr><td>Locked test 2019–2024 (forecast made in 2018), MAE gCO₂/kWh</td><td class="r">${fmt(M.test_mae, 1)}</td><td class="r">${fmt(M.naive_mae, 1)}</td></tr>
    <tr><td>Live check on real 2025 data (${M.live_n} countries), MAE</td><td class="r">${fmt(M.live_mae, 1)}</td><td class="r">${fmt(M.live_naive_mae, 1)}</td></tr>
    <tr><td>Ranking accuracy 2024 (Spearman)</td><td class="r">${fmt(M.test_spearman, 2)}</td><td class="r">–</td></tr>
    <tr><td>80% interval coverage (test)</td><td class="r">${fmt(M.coverage * 100)}%</td><td class="r">–</td></tr></tbody>`;

  addEventListener('hashchange', route); route();
})();
