// Pump: how many litres an amount of money buys
const amount = document.querySelector("#amount");
const fuel = document.querySelector("#fuel");

function updateLitres() {
  const money = Math.max(Number(amount.value) || 0, 0);
  for (const cell of document.querySelectorAll("[data-petrol]")) {
    const litres = money / Number(cell.dataset[fuel.value]);
    cell.firstChild.data = litres.toFixed(2);
  }
}
amount.addEventListener("input", updateLitres);
fuel.addEventListener("change", updateLitres);
updateLitres();

// Chart: a stepped line per fuel, drawn from the days the price changed
const DAY = 86400000;
const FUELS = [["petrol", "Petrol", "#eb6834"], ["diesel", "Diesel", "#2a78d6"]];
const figure = document.querySelector(".chart");
const cityButtons = [...document.querySelectorAll("[data-city]")];
const rangeButtons = [...document.querySelectorAll("[data-years]")];
const cache = {};
const state = { city: figure.dataset.start, years: 0, data: null };

const showDate = (t) =>
  new Date(t).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

function priceAt(points, t) {
  let low = 0, high = points.length - 1;
  while (low < high) {
    const middle = Math.ceil((low + high) / 2);
    if (points[middle][0] <= t) low = middle; else high = middle - 1;
  }
  return points[low][1];
}

async function load(city) {
  if (!cache[city]) {
    const response = await fetch(`${figure.dataset.root}data/${city.toLowerCase()}.json`);
    if (!response.ok) throw new Error(response.status);
    const json = await response.json();
    const parse = (rows) => rows.map(([day, price]) => [Date.parse(day), price]);
    cache[city] = { first: Date.parse(json.from), last: Date.parse(json.to), petrol: parse(json.petrol), diesel: parse(json.diesel) };
  }
  return cache[city];
}

function draw() {
  const { data } = state;
  if (!data) return;
  const width = figure.clientWidth, height = 380;
  const box = { left: 38, right: width - 104, top: 16, bottom: height - 34 };
  let start = data.first;
  if (state.years) {
    const from = new Date(data.last);
    from.setUTCFullYear(from.getUTCFullYear() - state.years);
    start = Math.max(start, from.getTime());
  }

  const lines = FUELS.map(([key, name, color]) => ({
    name, color, all: data[key],
    points: [[start, priceAt(data[key], start)], ...data[key].filter((p) => p[0] > start)],
  }));
  const values = lines.flatMap((line) => line.points.map((p) => p[1]));
  const step = Math.max(...values) - Math.min(...values) > 30 ? 10 : 5;
  const low = Math.floor(Math.min(...values) / step) * step;
  const high = Math.ceil((Math.max(...values) + 0.5) / step) * step;
  const x = (t) => box.left + ((t - start) / (data.last - start)) * (box.right - box.left);
  const y = (v) => box.bottom - ((v - low) / (high - low)) * (box.bottom - box.top);

  let svg = "";
  for (let v = low; v <= high; v += step) {
    svg += `<path d="M${box.left} ${y(v)}H${box.right}" stroke="#dbe2ec"/><text x="${box.left - 8}" y="${y(v) + 5}" text-anchor="end">${v}</text>`;
  }
  const months = state.years === 1 ? 3 : 12;
  const cursor = new Date(start);
  cursor.setUTCDate(1);
  cursor.setUTCMonth(months === 12 ? 12 : cursor.getUTCMonth() + 1);
  let lastLabel = -Infinity;
  for (; cursor <= data.last; cursor.setUTCMonth(cursor.getUTCMonth() + months)) {
    const at = x(cursor.getTime());
    if (at - lastLabel < 58 || at > box.right - 12) continue;
    const label = months === 12 ? cursor.getUTCFullYear() : cursor.toLocaleDateString("en-IN", { month: "short", year: "2-digit", timeZone: "UTC" });
    svg += `<text x="${at}" y="${height - 8}" text-anchor="middle">${label}</text>`;
    lastLabel = at;
  }

  const ends = lines.map((line) => y(line.points.at(-1)[1]));
  const overlap = Math.max(0, 18 - (ends[1] - ends[0]));
  lines.forEach((line, i) => {
    let path = "";
    for (const [t, v] of line.points) path += path ? `H${x(t).toFixed(1)}V${y(v).toFixed(1)}` : `M${x(t).toFixed(1)} ${y(v).toFixed(1)}`;
    const labelY = ends[i] + 5 + (i ? overlap / 2 : -overlap / 2);
    svg += `<path d="${path}H${box.right}" fill="none" stroke="${line.color}" stroke-width="2" stroke-linejoin="round"/>`;
    svg += `<circle cx="${box.right}" cy="${ends[i]}" r="4.5" fill="${line.color}" stroke="#fff" stroke-width="2"/>`;
    svg += `<text class="end" x="${box.right + 10}" y="${labelY}">${line.name} ${line.points.at(-1)[1].toFixed(2)}</text>`;
  });
  svg += `<g class="hover" visibility="hidden"><path stroke="#52627a"/>${lines.map((l) => `<circle r="4.5" fill="${l.color}" stroke="#fff" stroke-width="2"/>`).join("")}</g>`;

  figure.innerHTML = `<svg viewBox="0 0 ${width} ${height}" tabindex="0" role="img" aria-label="Petrol and diesel prices in ${state.city} from ${showDate(start)} to ${showDate(data.last)}. Use the left and right arrow keys to read values.">${svg}</svg><div class="tip" aria-live="polite" hidden></div>`;
  const chart = figure.querySelector("svg");
  const hover = figure.querySelector(".hover");
  const tip = figure.querySelector(".tip");
  let current = data.last;

  function show(t) {
    current = Math.min(Math.max(Math.round(t / DAY) * DAY, start), data.last);
    const at = x(current);
    hover.setAttribute("visibility", "visible");
    hover.querySelector("path").setAttribute("d", `M${at} ${box.top}V${box.bottom}`);
    const rows = lines.map((line, i) => {
      const price = priceAt(line.all, current);
      const dot = hover.querySelectorAll("circle")[i];
      dot.setAttribute("cx", at);
      dot.setAttribute("cy", y(price));
      return `<br><span class="key ${line.name.toLowerCase()}">${line.name}</span> <b>₹${price.toFixed(2)}</b>`;
    });
    tip.hidden = false;
    tip.innerHTML = showDate(current) + rows.join("");
    const left = at + 14 + tip.offsetWidth > width ? at - 14 - tip.offsetWidth : at + 14;
    tip.style.transform = `translate(${Math.max(left, 0)}px, ${box.top}px)`;
  }
  function hide() {
    hover.setAttribute("visibility", "hidden");
    tip.hidden = true;
  }
  const point = (event) => {
    const offset = event.clientX - chart.getBoundingClientRect().left;
    show(start + ((offset - box.left) / (box.right - box.left)) * (data.last - start));
  };
  chart.addEventListener("pointermove", point);
  chart.addEventListener("pointerdown", point);
  chart.addEventListener("pointerleave", hide);
  chart.addEventListener("blur", hide);
  chart.addEventListener("keydown", (event) => {
    const direction = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (event.key === "Escape") hide();
    if (!direction) return;
    event.preventDefault();
    show(current + direction * DAY * Math.max(1, Math.round((data.last - start) / DAY / 100)));
  });
}

async function refresh() {
  for (const b of cityButtons) b.setAttribute("aria-pressed", b.dataset.city === state.city);
  for (const b of rangeButtons) b.setAttribute("aria-pressed", Number(b.dataset.years) === state.years);
  const { city } = state;
  try {
    const data = await load(city);
    if (city !== state.city) return;
    state.data = data;
    draw();
  } catch {
    figure.textContent = "The chart could not load. Check your connection and reload the page. The tables below have the same prices.";
  }
}
for (const b of cityButtons) b.addEventListener("click", () => { state.city = b.dataset.city; refresh(); });
for (const b of rangeButtons) b.addEventListener("click", () => { state.years = Number(b.dataset.years); refresh(); });
let drawnWidth = 0;
new ResizeObserver(() => {
  if (figure.clientWidth !== drawnWidth) { drawnWidth = figure.clientWidth; draw(); }
}).observe(figure);
refresh();
