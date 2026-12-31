"use strict";

// Keep source available on demand, including when the renderer is offline.
const figureURL = new URL("figure.html", document.currentScript.src);

function renderFigure(source, preview = false) {
  const frame = document.createElement("iframe");
  frame.title = { math: "Equation", katex: "Equation", svg: "Illustration", mermaid: "Diagram", "vega-lite": "Chart" }[source.dataset.figure];
  frame.sandbox = "allow-scripts";
  frame.referrerPolicy = "no-referrer";
  frame.src = figureURL;
  frame.className = "note-figure";
  frame.addEventListener("load", () => {
    frame.contentWindow.postMessage({ kind: source.dataset.figure, text: source.dataset.spec || source.textContent }, "*");
  }, { once: true });
  function resize(event) {
    if (event.source !== frame.contentWindow) return;
    const height = event.data?.height;
    if (!Number.isFinite(height) || height <= 0) return;
    frame.style.height = Math.min(1600, Math.ceil(height) + 8) + "px";
    if (preview) {
      source.hidden = true;
      frame.parentElement.classList.add("rendered");
    }
  }
  window.addEventListener("message", resize);
  if (preview) {
    source.before(frame);
  } else {
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "View " + frame.title.toLowerCase() + " source";
    source.replaceWith(frame, details);
    details.append(summary, source);
  }
  return () => window.removeEventListener("message", resize);
}

for (const source of document.querySelectorAll("pre[data-figure]")) {
  renderFigure(source);
}

// An optional view of a two-way split. Only the final counts are observations.
function stockFlow(text, preview = false) {
  let chart;
  try { chart = JSON.parse(text); } catch { return null; }
  const spec = chart?.usermeta?.flow;
  if (!spec || (preview && !spec.cover)) return null;
  const rows = chart.data?.values;
  if (!Array.isArray(rows) || rows.length !== 2 ||
      !rows.every(row => Number.isSafeInteger(row.n) && row.n >= 0)) return null;
  const total = spec.total ?? rows[0].n + rows[1].n;
  if (!Number.isSafeInteger(total) || total < 1 || total > 10000 ||
      rows.some(row => row.n > total)) return null;
  const box = document.createElement("div");
  box.className = "stock-flow";
  box.innerHTML = `<svg viewBox="0 0 360 248" role="img">
    <g fill="none" stroke="#0d2b71" stroke-width="8">
      <path d="M180 65V117H85V158 M180 117H275V158"/>
      <path class="pipe" d="M180 65V117H85V158"/>
      <path class="pipe" d="M180 65V117H275V158"/>
    </g>
    <g fill="#ddecff" stroke="#2447b0" stroke-width="2">
      <rect x="86" y="10" width="188" height="56"/>
      <rect x="15" y="157" width="140" height="68"/>
      <rect x="205" y="157" width="140" height="68"/>
    </g>
    <g fill="#9cb5f0"><rect x="88" width="184"/><rect x="17" width="136" fill="#95c8eb"/><rect x="207" width="136"/></g>
    <path fill="#dfedff" stroke="#2447b0" stroke-width="2" d="M169 81L191 103V81L169 103Z M191 92H204 M204 84V100"/>
    <g class="flow-labels"><text x="180" y="45"/><text x="85" y="209"/><text x="275" y="209"/>
      <text x="85" y="181"/><text x="275" y="181"/></g>
    </svg>`;
  const svg = box.querySelector("svg");
  const labels = svg.querySelectorAll("text");
  const tanks = svg.querySelectorAll("g:nth-of-type(3) rect");
  const pipes = svg.querySelectorAll(".pipe");
  const draw = (done, passed) => {
    const counts = [total - done, done - passed, passed];
    counts.forEach((count, i) => {
      const h = (i ? 64 : 52) * count / total;
      tanks[i].setAttribute("height", h);
      tanks[i].setAttribute("y", (i ? 223 : 64) - h);
      labels[i].textContent = i ? count : count + " left";
    });
  };
  let target, step, timer;
  const play = document.createElement("button");
  const speed = document.createElement("input");
  speed.type = "range";
  speed.min = 1;
  speed.max = 4;
  speed.value = 2;
  function stop() {
    clearInterval(timer);
    timer = null;
    box.classList.remove("running");
    play.textContent = step === total ? "Replay" : "Resume";
  }
  function select(index) {
    step = total;
    stop();
    target = rows[index].n;
    labels[3].textContent = spec.total ? spec.other : rows[0].label;
    labels[4].textContent = spec.total ? spec.result : rows[1].label;
    svg.setAttribute("aria-label", total + " " + spec.unit + ". " +
      (total - target) + " " + labels[3].textContent + ", " + target + " " + labels[4].textContent);
    draw(total, target);
  }
  select(1);
  function run() {
    if (step === total) { step = 0; draw(0, 0); }
    play.textContent = "Pause";
    box.classList.add("running");
    timer = setInterval(() => {
      if (!box.isConnected) return stop();
      const before = Math.round(step * target / total);
      const after = Math.round(++step * target / total);
      pipes.forEach((pipe, i) => pipe.classList.toggle("active", i === after - before));
      draw(step, after);
      if (step === total) stop();
    }, 220 / Number(speed.value));
  }
  if (preview) {
    const caption = document.createElement("small");
    caption.textContent = (spec.total ? rows[1].label + " · " : "") + total + " " + spec.unit + " · Illustrative order";
    box.append(caption);
  } else {
    const controls = document.createElement("div");
    controls.className = "flow-controls";
    play.type = "button";
    play.onclick = () => timer ? stop() : run();
    controls.append(play);
    if (spec.total) {
      const model = document.createElement("select");
      model.setAttribute("aria-label", "Model");
      rows.forEach((row, i) => model.add(new Option(row.label, i)));
      model.value = "1";
      model.onchange = () => select(Number(model.value));
      controls.append(model);
    }
    const label = document.createElement("label");
    label.append("Speed ", speed);
    speed.oninput = () => { if (timer) { stop(); run(); } };
    controls.append(label);
    const caption = document.createElement("small");
    caption.textContent = total + " " + spec.unit + " · Recorded totals, illustrative order";
    box.append(controls, caption);
  }
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches && "IntersectionObserver" in window) {
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting && box.isConnected) { observer.disconnect(); run(); }
    }, {threshold: 0.5});
    observer.observe(box);
  }
  return box;
}

for (const source of document.querySelectorAll('pre[data-source="vega-lite"],pre[data-figure="vega-lite"]')) {
  const flow = stockFlow(source.textContent);
  const sourcePanel = source.closest("details");
  if (!flow || !sourcePanel) continue;
  const chart = sourcePanel.previousElementSibling;
  if (chart?.matches("img.print-figure")) {
    const panel = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "View bar chart";
    chart.before(flow, panel);
    panel.append(summary, chart);
  } else {
    sourcePanel.before(flow);
  }
}

// A route describes an illustrative transformation, never an executed model.
function routeDiagram(text, preview = false) {
  let routes;
  try { routes = JSON.parse(text).routes; } catch { return null; }
  if (!Array.isArray(routes) || !routes.length || routes.some(r => !r?.choice)) return null;
  const box = document.createElement("div");
  box.className = "route-map";
  const tabs = document.createElement("div");
  tabs.className = "flow-controls";
  const path = document.createElement("div");
  path.className = "route-path";
  const result = document.createElement("div");
  result.className = "route-result";
  result.setAttribute("aria-live", "polite");
  function choose(index) {
    const route = routes[index];
    [...tabs.children].forEach((b, i) => b.setAttribute("aria-pressed", String(i === index)));
    path.classList.toggle("loop", route.loop === true);
    path.replaceChildren();
    for (const key of ["input", "action", "output"]) {
      const node = document.createElement("span");
      node.textContent = route[key];
      path.append(node);
    }
    result.textContent = preview ? "Illustration · " + route.choice : route.why;
  }
  if (!preview) {
    for (const [i, route] of routes.entries()) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = route.choice;
      button.onclick = () => choose(i);
      tabs.append(button);
    }
    const caption = document.createElement("small");
    caption.textContent = "Illustration · Select a path";
    box.append(caption, tabs);
  }
  box.append(path, result);
  choose(0);
  return box;
}

for (const slot of document.querySelectorAll("[data-system]")) {
  const diagram = routeDiagram(slot.dataset.system);
  if (!diagram) continue;
  slot.replaceWith(diagram);
  const image = diagram.nextElementSibling;
  if (image?.matches("img.print-figure")) {
    const panel = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "View original diagram";
    image.before(panel);
    panel.append(summary, image);
  }
}
