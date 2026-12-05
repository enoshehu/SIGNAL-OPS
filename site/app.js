// SIGNAL//OPS dashboard. Every number on the page comes from data/summary.json,
// which the pipeline rebuilds after each successful collection run. The page checks
// for a new file every 60 seconds and re-renders all text, charts and tables.

const REFRESH_SECONDS = 60;
const STALE_AFTER_HOURS = 3;
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const number = new Intl.NumberFormat("en-GB");
const CITY_COLOURS = { duesseldorf: "#c2410c", duisburg: "#0e7490", essen: "#4d7c0f", koeln: "#7e22ce" };
const CONDITION_COLOURS = { rain: "#0e7490", wind: "#c2410c", cold: "#4338ca", heat: "#b91c1c" };

const $ = (selector) => document.querySelector(selector);

function escapeHTML(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function pct(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "n/a";
  return `${(Number(value) * 100).toFixed(digits)}%`;
}

function change(ratio) {
  const diff = Math.round((Number(ratio) - 1) * 100);
  if (diff === 0) return "about the same";
  return diff > 0 ? `${diff}% more` : `${Math.abs(diff)}% fewer`;
}

function signed(ratio) {
  const diff = Math.round((Number(ratio) - 1) * 100);
  return `${diff > 0 ? "+" : ""}${diff}%`;
}

function day(value) {
  if (!value) return "n/a";
  return new Date(value.length === 10 ? `${value}T12:00:00Z` : value).toLocaleDateString("en-GB", {
    day: "numeric", month: "short", year: "numeric", timeZone: "UTC",
  });
}

function dateTime(value) {
  if (!value) return "n/a";
  return `${new Date(value).toLocaleString("en-GB", {
    day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "UTC",
  })} UTC`;
}

function sum(rows, field) {
  return rows.reduce((total, row) => total + Number(row[field] ?? 0), 0);
}

/* ---------- 1. Answer ---------- */

function renderAnswer(data) {
  const effect = data.weatherEffect;
  $("#answer-short").textContent = effect.answer.short;
  $("#answer-detail").textContent = effect.answer.detail;
  $("#hero-meta").textContent = effect.pairedHours
    ? `Based on ${number.format(effect.pairedHours)} station-hours over ${effect.days} days ` +
      `(${day(effect.window.start)} – ${day(effect.window.end)}). ` +
      `This page was last published on ${dateTime(data.generatedAt)}.`
    : `No station-hours with both weather and railway data yet. Published ${dateTime(data.generatedAt)}.`;

  const latest = [data.latestDbAt, data.latestDwdAt].filter(Boolean).sort()[0];
  const freshness = $("#freshness");
  if (!latest) {
    freshness.textContent = "";
    return;
  }
  const ageHours = (Date.now() - new Date(latest).getTime()) / 3_600_000;
  freshness.classList.toggle("stale", ageHours > STALE_AFTER_HOURS);
  freshness.textContent = ageHours > STALE_AFTER_HOURS
    ? `Data collection is currently paused. The newest data is from ${dateTime(latest)}, so the numbers below are frozen at that point.`
    : `Live: the newest data is from ${dateTime(latest)}, ${Math.max(1, Math.round(ageHours * 60))} minutes ago.`;
}

/* ---------- 2. Key figures ---------- */

function renderFigures(data) {
  const cities = data.cities;
  const planned = sum(cities, "plans");
  const ran = sum(cities, "ran");
  $("#fig-stops").textContent = number.format(planned);
  $("#fig-cancel").textContent = pct(planned ? sum(cities, "cancelled") / planned : null);
  $("#fig-late").textContent = pct(ran ? sum(cities, "late") / ran : null);
  $("#fig-hours").textContent = number.format(data.pairedHours);
}

/* ---------- 3. Chart 1: conditions ---------- */

function verdictBadge(condition) {
  if (!condition.enoughData) return `<span class="badge wait">Not enough data yet</span>`;
  const more = condition.outcomes.filter((outcome) => outcome.verdict === "more");
  const fewer = condition.outcomes.filter((outcome) => outcome.verdict === "fewer");
  if (more.length) return `<span class="badge more">Clear: more ${more.map((o) => o.key === "late" ? "late trains" : "cancellations").join(" and ")}</span>`;
  if (fewer.length) return `<span class="badge fewer">Clear: less disruption</span>`;
  return `<span class="badge none">No clear difference</span>`;
}

function outcomeSentence(condition, outcome) {
  const what = outcome.key === "cancellations"
    ? ["of planned stops were cancelled", "cancellations"]
    : ["of trains that ran were 6+ minutes late", "late trains"];
  const range = outcome.low !== null
    ? ` Allowing for chance, the true difference is likely between ${signed(outcome.low)} and ${signed(outcome.high)}` +
      (outcome.verdict === "no clear difference" ? ", which includes zero, so it is not a clear difference." : ".")
    : "";
  return `In ${condition.plural}, ${pct(outcome.observedRate)} ${what[0]}, compared with ` +
    `${pct(outcome.expectedRate)} in normal hours at the same stations and times: ${change(outcome.ratio)} ${what[1]}.${range}`;
}

function renderConditions(data) {
  const effect = data.weatherEffect;
  const scale = {};
  effect.conditions.forEach((condition) => condition.outcomes.forEach((outcome) => {
    scale[outcome.key] = Math.max(scale[outcome.key] ?? 0, outcome.observedRate ?? 0, outcome.expectedRate ?? 0);
  }));

  $("#conditions").innerHTML = effect.conditions.map((condition) => {
    const colour = CONDITION_COLOURS[condition.key] ?? "#334155";
    const header = `
      <header>
        <h3>${escapeHTML(condition.label)}</h3>
        ${verdictBadge(condition)}
      </header>
      <p class="definition">Counted as ${escapeHTML(condition.definition)}. Seen in
        <b>${number.format(condition.hours)}</b> station-hours on <b>${number.format(condition.days)}</b> different days.</p>`;
    if (!condition.enoughData) {
      return `<article class="condition" style="--accent:${colour}">${header}
        <p class="waiting">A fair test needs at least ${effect.minimumHours} ${escapeHTML(condition.plural)} on
        ${effect.minimumDays} different days. This card fills in automatically as data arrives.</p></article>`;
    }
    const rows = condition.outcomes.map((outcome) => {
      const max = scale[outcome.key] || 1;
      const label = outcome.key === "cancellations" ? "Cancelled" : "6+ min late";
      return `
        <div class="outcome">
          <h4>${label}</h4>
          <div class="pair" role="img" aria-label="${escapeHTML(label)}: ${pct(outcome.expectedRate)} in normal hours, ${pct(outcome.observedRate)} in ${escapeHTML(condition.plural)}">
            <div class="bar-line"><span>Normal</span><div class="track"><i class="fill normal" style="width:${(outcome.expectedRate / max) * 100}%"></i></div><b>${pct(outcome.expectedRate)}</b></div>
            <div class="bar-line"><span>${escapeHTML(condition.label)}</span><div class="track"><i class="fill" style="width:${(outcome.observedRate / max) * 100}%"></i></div><b>${pct(outcome.observedRate)}</b></div>
          </div>
          <p>${escapeHTML(outcomeSentence(condition, outcome))}</p>
        </div>`;
    }).join("");
    return `<article class="condition" style="--accent:${colour}">${header}${rows}</article>`;
  }).join("");

  const tests = effect.conditions.filter((c) => c.enoughData).length * 2;
  $("#limit-tests").textContent = tests
    ? `We currently run ${tests} comparisons. With that many, roughly one in twenty can look clear by pure chance, so a single borderline result deserves caution.`
    : "Once enough data arrives, several comparisons run at once, so one of them can look clear by chance.";
}

/* ---------- 4. Chart 2: daily ---------- */

function renderDaily(data) {
  const days = (data.daily ?? []).filter((d) => d.cancellationRate !== null);
  const target = $("#daily-chart");
  if (days.length < 2) {
    target.innerHTML = `<p class="waiting">The day-by-day chart appears after two days of paired data.</p>`;
    $("#daily-caption").textContent = "";
    return;
  }
  const width = 960;
  const height = 320;
  const left = 46;
  const right = 46;
  const top = 16;
  const lineBottom = 210;
  const barTop = 236;
  const barBottom = 296;
  const maxRate = Math.max(...days.map((d) => d.cancellationRate), 0.05);
  const tickStep = maxRate > 0.2 ? 0.1 : 0.05;
  const yMax = Math.ceil(maxRate / tickStep) * tickStep;
  const maxGust = Math.max(...days.map((d) => d.maxGustMs), 1);
  const step = (width - left - right) / (days.length - 1);
  const x = (i) => left + i * step;
  const y = (rate) => lineBottom - (rate / yMax) * (lineBottom - top);
  const path = days.map((d, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(d.cancellationRate).toFixed(1)}`).join("");
  const tickValues = Array.from({ length: Math.round(yMax / tickStep) + 1 }, (_, i) => i * tickStep);
  const ticks = tickValues.map((t) => `
    <line x1="${left}" x2="${width - right}" y1="${y(t)}" y2="${y(t)}" class="grid"/>
    <text x="${left - 8}" y="${y(t) + 4}" text-anchor="end">${Math.round(t * 100)}%</text>`).join("");
  const barWidth = Math.max(2, step * 0.7);
  const bars = days.map((d, i) => {
    const h = (d.maxGustMs / maxGust) * (barBottom - barTop);
    return `<rect class="gust" x="${(x(i) - barWidth / 2).toFixed(1)}" y="${(barBottom - h).toFixed(1)}" width="${barWidth.toFixed(1)}" height="${h.toFixed(1)}"><title>${day(d.date)}: strongest gust ${d.maxGustMs} m/s</title></rect>`;
  }).join("");
  const points = days.map((d, i) => `<circle cx="${x(i).toFixed(1)}" cy="${y(d.cancellationRate).toFixed(1)}" r="3"><title>${day(d.date)}: ${pct(d.cancellationRate)} cancelled, ${pct(d.lateRate)} late, gusts up to ${d.maxGustMs} m/s</title></circle>`).join("");
  const labelEvery = Math.max(1, Math.round(days.length / 6));
  const dates = days.map((d, i) => (i % labelEvery === 0 && days.length - 1 - i >= labelEvery / 2) || i === days.length - 1
    ? `<text x="${x(i)}" y="${height - 4}" text-anchor="middle">${new Date(`${d.date}T12:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" })}</text>` : "").join("");

  const worst = days.reduce((a, b) => (b.cancellationRate > a.cancellationRate ? b : a));
  const windiest = days.reduce((a, b) => (b.maxGustMs > a.maxGustMs ? b : a));
  const average = sum(days, "cancellationRate") / days.length;

  target.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Daily share of cancelled stops from ${day(days[0].date)} to ${day(days.at(-1).date)}, with daily strongest wind gust. Worst day ${day(worst.date)} at ${pct(worst.cancellationRate)}.">
      ${ticks}
      <text x="${left}" y="${barTop - 6}" class="axis-label">Strongest gust (up to ${maxGust} m/s)</text>
      ${bars}
      <path d="${path}" class="line"/>
      ${points}
      ${dates}
    </svg>`;
  $("#daily-caption").textContent =
    `On an average day, ${pct(average)} of planned stops were cancelled. The worst day was ${day(worst.date)}, ` +
    `with ${pct(worst.cancellationRate)} cancelled and gusts up to ${worst.maxGustMs} m/s. The windiest day was ` +
    `${day(windiest.date)} (${windiest.maxGustMs} m/s), when ${pct(windiest.cancellationRate)} were cancelled. ` +
    `Hover over a point for the exact figures.`;
}

/* ---------- 5. Chart 3: stations ---------- */

function stationBars(cities, field) {
  const max = Math.max(...cities.map((c) => c[field] ?? 0), 0.01);
  return cities.map((city) => `
    <div class="bar-line" style="--accent:${CITY_COLOURS[city.key]}">
      <span>${escapeHTML(city.name)}</span>
      <div class="track" role="img" aria-label="${escapeHTML(city.name)}: ${pct(city[field])}"><i class="fill" style="width:${((city[field] ?? 0) / max) * 100}%"></i></div>
      <b>${pct(city[field])}</b>
    </div>`).join("");
}

function renderStations(data) {
  const cities = data.cities.filter((c) => c.plans > 0);
  if (!cities.length) return;
  const byCancel = [...cities].sort((a, b) => b.cancellationRate - a.cancellationRate);
  const byLate = [...cities].sort((a, b) => b.lateRate - a.lateRate);
  $("#stations-sentence").textContent =
    `${byCancel[0].name} had the most cancellations (${pct(byCancel[0].cancellationRate)} of planned stops), ` +
    `${(byCancel[0].cancellationRate / Math.max(byCancel.at(-1).cancellationRate, 0.0001)).toFixed(1)} times as many as ` +
    `${byCancel.at(-1).name} (${pct(byCancel.at(-1).cancellationRate)}). ${byLate[0].name} had the most late trains ` +
    `(${pct(byLate[0].lateRate)}); ${byLate.at(-1).name} had the fewest (${pct(byLate.at(-1).lateRate)}).`;
  $("#station-cancel").innerHTML = stationBars(cities, "cancellationRate");
  $("#station-late").innerHTML = stationBars(cities, "lateRate");
  $("#station-table").innerHTML = cities.map((city) => `
    <tr>
      <th scope="row"><i class="dot" style="background:${CITY_COLOURS[city.key]}"></i>${escapeHTML(city.name)}</th>
      <td>${number.format(city.plans)}</td>
      <td>${number.format(city.cancelled)} (${pct(city.cancellationRate)})</td>
      <td>${number.format(city.ran)}</td>
      <td>${number.format(city.late)} (${pct(city.lateRate)})</td>
      <td>${pct(city.matchCoverage)}</td>
    </tr>`).join("");
}

/* ---------- 6. Weather now ---------- */

function reading(value, unit) {
  return value === null || value === undefined ? "n/a" : `${Number(value).toFixed(1)} ${unit}`;
}

function renderWeather(cities) {
  $("#weather-grid").innerHTML = cities.map((city) => `
    <article class="weather-card" style="--accent:${CITY_COLOURS[city.key]}">
      <h3>${escapeHTML(city.name)}</h3>
      <dl>
        <div><dt>Temperature</dt><dd>${reading(city.temperature, "°C")}</dd></div>
        <div><dt>Rain (hour)</dt><dd>${reading(city.precipitation, "mm")}</dd></div>
        <div><dt>Wind</dt><dd>${reading(city.windSpeed, "m/s")}</dd></div>
        <div><dt>Gusts</dt><dd>${reading(city.windGust, "m/s")}</dd></div>
      </dl>
      <p>Measured at <b>${escapeHTML(city.weatherStation ?? "n/a")}</b> · ${dateTime(city.latestWeatherAt)}</p>
    </article>`).join("");
}

/* ---------- 7. Data quality ---------- */

const CHECK_TEXT = {
  pairedHours: ["Enough data in total", "At least one week of station-hours across all stations.", (v) => `${number.format(v)} station-hours`],
  pairedHoursPerCity: ["Enough data at every station", "No station is left with too few hours to compare.", (v) => `lowest station: ${number.format(v)} hours`],
  overlapSpanHours: ["Covers more than a few days", "Short windows can be dominated by one event.", (v) => `${number.format(v)} hours from first to last`],
  overlapCoverage: ["Few gaps in collection", "Share of all possible station-hours that were actually collected. Gaps happen when GitHub's scheduler skips runs.", (v) => `${pct(v, 0)} collected`],
  matchCoverage: ["Live updates found for most stops", "Planned stops without a DB live update can't be classified as on time or late.", (v) => `lowest station: ${pct(v, 0)}`],
  sourceHealth: ["All sources up to date", "Weather and railway data both arrived recently and passed format checks.", (v) => (v ? "yes" : "no")],
};

function renderTrust(data) {
  const criteria = data.readiness.criteria;
  const passed = criteria.filter((c) => c.passed).length;
  $("#trust-sentence").textContent =
    `${passed} of ${criteria.length} checks pass. ` +
    (passed === criteria.length
      ? "The data meets every quality target."
      : "Open checks don't block the answer, but mean it should be read as provisional.");
  $("#checks").innerHTML = criteria.map((criterion) => {
    const [title, why, show] = CHECK_TEXT[criterion.key] ?? [criterion.label, "", (v) => String(v)];
    const target = typeof criterion.required === "boolean" ? "" : ` · target ${criterion.key.endsWith("Coverage") ? pct(criterion.required, 0) : number.format(criterion.required)}`;
    return `<li class="${criterion.passed ? "pass" : "open"}">
      <b>${criterion.passed ? "Pass" : "Open"}</b>
      <div><h3>${escapeHTML(title)}</h3><p>${escapeHTML(why)}</p><small>Now: ${escapeHTML(show(criterion.actual))}${target}</small></div>
    </li>`;
  }).join("");
  $("#sources").innerHTML = data.sources.filter((s) => s.name !== "Paired analysis").map((source) => `
    <article><span class="state ${String(source.state).toLowerCase()}">${escapeHTML(source.state)}</span>
      <h3>${escapeHTML(source.name)}</h3><p>Latest data: ${dateTime(source.latestAt)}</p></article>`).join("");
}

/* ---------- Load and refresh ---------- */

let lastGenerated;
let secondsLeft = REFRESH_SECONDS;

async function loadData() {
  const button = $("#data-refresh");
  button.disabled = true;
  const response = await fetch(`data/summary.json?t=${Date.now()}`, { cache: "no-store" });
  if (!response.ok) throw new Error("The published data could not be loaded.");
  const data = await response.json();

  renderAnswer(data);
  renderFigures(data);
  renderConditions(data);
  renderDaily(data);
  renderStations(data);
  renderWeather(data.cities);
  renderTrust(data);
  $("#provenance").textContent = `Published ${dateTime(data.generatedAt)} · build ${String(data.provenance.gitSha).slice(0, 7)}`;

  $("#refresh-result").textContent = lastGenerated && lastGenerated !== data.generatedAt
    ? "New data loaded."
    : `Next automatic check in ${REFRESH_SECONDS} seconds.`;
  lastGenerated = data.generatedAt;
  secondsLeft = REFRESH_SECONDS;
  button.disabled = false;
}

function showError(error) {
  $("#answer-short").textContent = "Data unavailable";
  $("#answer-detail").textContent = error.message;
  $("#data-refresh").disabled = false;
}

document.querySelectorAll('a[href^="#"]').forEach((link) => {
  link.addEventListener("click", (event) => {
    const target = document.querySelector(link.getAttribute("href"));
    if (!target) return;
    event.preventDefault();
    target.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
    target.setAttribute("tabindex", "-1");
    target.focus({ preventScroll: true });
  });
});

$("#data-refresh").addEventListener("click", () => loadData().catch(showError));
window.setInterval(() => {
  secondsLeft -= 1;
  if (secondsLeft <= 0) loadData().catch(showError);
}, 1000);
loadData().catch(showError);
