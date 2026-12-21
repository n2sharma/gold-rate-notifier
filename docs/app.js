// Gold & silver dashboard. Reads data/history.csv (Rs per gram) written by the notifier.
const UNIT = { gold: 1, silver: 1 };               // everything per 1 gram
const UNIT_LABEL = { gold: "gram", silver: "gram" };
const charts = {};
let rows = [];

const css = (name) => getComputedStyle(document.querySelector(".viz-root")).getPropertyValue(name).trim();

function rupees(n) {
  const opts = Math.abs(n) < 1000 ? { minimumFractionDigits: 2, maximumFractionDigits: 2 }
                                   : { maximumFractionDigits: 0 };
  return "₹" + n.toLocaleString("en-IN", opts);
}
function pct(now, before) {
  return before ? ((now - before) / before) * 100 : null;
}
function changeHtml(p) {
  if (p === null || !isFinite(p)) return '<span class="muted">–</span>';
  if (Math.abs(p) < 0.005) return '<span class="muted">0.00%</span>';
  const cls = p > 0 ? "up" : "down";
  const arrow = p > 0 ? "▲" : "▼";
  return `<span class="${cls}">${arrow} ${Math.abs(p).toFixed(2)}%</span>`;
}

function parseCsv(text) {
  const lines = text.trim().split(/\r?\n/);
  const header = lines.shift().split(",");
  const idx = (k) => header.indexOf(k);
  return lines.map((line) => {
    const c = line.split(",");
    return {
      t: new Date(c[idx("timestamp_utc")]),
      day: c[idx("timestamp_ist")].slice(0, 10),
      ist: c[idx("timestamp_ist")],
      gold: parseFloat(c[idx("gold_inr_per_g")]) * UNIT.gold,
      silver: parseFloat(c[idx("silver_inr_per_g")]) * UNIT.silver,
    };
  }).filter((r) => !isNaN(r.t) && r.gold > 0 && r.silver > 0)
    .sort((a, b) => a.t - b.t);
}

function closestBefore(target) {
  let best = null;
  for (const r of rows) if (r.t <= target) best = r;
  return best;
}

function renderTiles() {
  const last = rows[rows.length - 1];
  const prev = rows[rows.length - 2];
  const dayAgo = closestBefore(new Date(last.t - 24 * 3600 * 1000));
  const tile = (metal, name, swatch, perUnitLine) => `
    <div class="tile" style="--swatch: var(${swatch})">
      <div class="label">${name} · per ${UNIT_LABEL[metal]}</div>
      <div class="value">${rupees(last[metal])}</div>
      <div class="sub">${perUnitLine}
        Since last check: ${changeHtml(pct(last[metal], prev && prev[metal]))}<br>
        Since 24 hours ago: ${changeHtml(pct(last[metal], dayAgo && dayAgo !== last ? dayAgo[metal] : null))}
      </div>
    </div>`;
  document.getElementById("tiles").innerHTML =
    tile("gold", "Gold", "--gold", "") +
    tile("silver", "Silver", "--silver", "");
  document.getElementById("updated").textContent =
    `Last checked ${last.ist} IST · ${rows.length} checks recorded`;
}

function inRange(days) {
  if (!days) return rows;
  const last = rows[rows.length - 1].t;
  const from = new Date(last - days * 24 * 3600 * 1000);
  return rows.filter((r) => r.t >= from);
}

function renderChart(metal, data) {
  const color = css(metal === "gold" ? "--gold" : "--silver");
  const grid = css("--grid");
  const text2 = css("--text-secondary");
  const points = data.map((r) => ({ x: r.t, y: r[metal], ist: r.ist }));
  const values = data.map((r) => r[metal]);
  const hi = Math.max(...values), lo = Math.min(...values);
  document.getElementById(`${metal}-stats`).innerHTML =
    `<span>High ${rupees(hi)}</span> · <span>Low ${rupees(lo)}</span> · <span>Change ${changeHtml(pct(values[values.length - 1], values[0]))}</span>`;

  if (charts[metal]) charts[metal].destroy();
  charts[metal] = new Chart(document.getElementById(`${metal}-chart`), {
    type: "line",
    data: { datasets: [{ data: points, borderColor: color, backgroundColor: color, borderWidth: 2,
      pointRadius: points.length < 40 ? 3 : 0, pointHoverRadius: 5, tension: 0.2 }] },
    options: {
      maintainAspectRatio: false,
      animation: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: {
          displayColors: false,
          callbacks: {
            title: (items) => items[0].raw.ist + " IST",
            label: (item) => `${rupees(item.raw.y)} per ${UNIT_LABEL[metal]}`,
          },
        },
      },
      scales: {
        x: { type: "time", time: { tooltipFormat: "dd MMM yyyy HH:mm" },
             grid: { display: false }, ticks: { color: text2, maxTicksLimit: 7 } },
        y: { grid: { color: grid }, border: { display: false },
             ticks: { color: text2, maxTicksLimit: 6, callback: (v) => rupees(v) } },
      },
    },
  });
}

function renderMatrix(data) {
  // Group checks by IST day. Change compares with the previous day in ALL data.
  const byDay = new Map();
  for (const r of rows) {
    if (!byDay.has(r.day)) byDay.set(r.day, []);
    byDay.get(r.day).push(r);
  }
  const days = [...byDay.keys()].sort();
  const shown = new Set(data.map((r) => r.day));
  const out = [];
  days.forEach((day, i) => {
    if (!shown.has(day)) return;
    const list = byDay.get(day);
    const prevList = i > 0 ? byDay.get(days[i - 1]) : null;
    const cells = ["gold", "silver"].map((m, k) => {
      const vals = list.map((r) => r[m]);
      const close = vals[vals.length - 1];
      const prevClose = prevList ? prevList[prevList.length - 1][m] : null;
      const sep = k === 1 ? ' class="sep"' : "";
      return `<td${sep}>${rupees(close)}</td><td>${changeHtml(pct(close, prevClose))}</td>` +
             `<td>${rupees(Math.max(...vals))}</td><td>${rupees(Math.min(...vals))}</td>`;
    }).join("");
    const label = new Date(day + "T00:00:00").toLocaleDateString("en-IN",
      { weekday: "short", day: "numeric", month: "short", year: "numeric" });
    out.push(`<tr><td>${label}</td>${cells}</tr>`);
  });
  document.querySelector("#matrix tbody").innerHTML = out.reverse().join("");
  document.querySelectorAll("#matrix thead tr:first-child th.grp")[1].classList.add("sep");
  document.querySelectorAll("#matrix thead tr:last-child th")[4].classList.add("sep");
}

function render(days) {
  const data = inRange(days);
  renderChart("gold", data);
  renderChart("silver", data);
  renderMatrix(data);
}

function showEmpty(message) {
  document.getElementById("updated").textContent = message;
  document.querySelector(".charts").innerHTML = "";
  document.querySelector(".filters").style.display = "none";
  document.querySelector("#matrix tbody").innerHTML =
    `<tr><td colspan="9" class="empty">${message}</td></tr>`;
}

async function init() {
  try {
    const resp = await fetch("data/history.csv?v=" + Date.now());
    if (!resp.ok) throw new Error("no data yet");
    rows = parseCsv(await resp.text());
  } catch (e) {
    rows = [];
  }
  if (!rows.length) {
    showEmpty("No prices recorded yet. They will appear here after the first scheduled check.");
    return;
  }
  renderTiles();
  const buttons = document.querySelectorAll(".filters button");
  buttons.forEach((b) => b.addEventListener("click", () => {
    buttons.forEach((x) => x.classList.toggle("active", x === b));
    render(Number(b.dataset.days));
  }));
  render(30);
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () =>
    render(Number(document.querySelector(".filters button.active").dataset.days)));
}

init();
