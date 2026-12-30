"use strict";

(() => {
  const entries = document.getElementById("research-entries");
  const query = document.getElementById("research-query");
  const kind = document.getElementById("research-kind");
  const count = document.getElementById("research-count");
  let records = [];
  const cleanups = [];
  const byId = new Map();
  const el = (tag, text, className) => {
    const item = document.createElement(tag);
    if (text) item.textContent = text;
    if (className) item.className = className;
    return item;
  };
  const metrics = [
    { scores: [18, 39], total: 40, caption: "40 selected QASPER development questions. Errors include tool, runtime and endpoint failures." },
    { scores: [3, 3], total: 20, caption: "20 answerable questions. Provisional model-assisted review of answers and cited evidence." },
  ];
  const buttons = document.querySelectorAll(".metrics button");
  function compare(index) {
    const { scores, total, caption } = metrics[index];
    buttons.forEach((button, i) => button.setAttribute("aria-pressed", String(i === index)));
    const plot = document.getElementById("plot");
    plot.style.setProperty("--unit", (100 / total) + "%");
    plot.replaceChildren();
    scores.forEach((score, i) => {
      const row = el("div", null, "score");
      row.append(el("span", i ? "Fine-tuned · v5" : "Base Qwen"), el("strong", score + " / " + total));
      const bar = el("div", null, "meter");
      const fill = el("span");
      fill.style.width = (100 * score / total) + "%";
      bar.append(fill);
      plot.append(row, bar);
    });
    plot.append(el("p", caption));
  }
  buttons.forEach((button, i) => button.addEventListener("click", () => compare(i)));
  compare(0);

  // Shared components: adding content never requires a new layout or renderer.
  function postPreview(item, href) {
    const cover = el("a", null, "post-preview"); cover.href = href;
    cover.setAttribute("aria-label", `Read ${item.title}`);
    const visual = item.detail.match(/^```(mermaid|vega-lite|svg)\r?\n([\s\S]*?)^```/m);
    const caption = el("span", item.source_label, "cover-caption");
    cover.append(caption);
    const system = item.detail.match(/^```system\r?\n([\s\S]*?)^```/m);
    const flow = system ? routeDiagram(system[1], true) :
      visual?.[1] === "vega-lite" && stockFlow(visual[2], true);
    if (flow) {
      cover.classList.add("rendered");
      cover.replaceChildren(flow);
    } else if (visual && document.body.hasAttribute("data-static-figures")) {
      const image = new Image();
      image.alt = "";
      image.src = new URL("cover.png", href);
      image.onerror = () => { image.replaceWith(caption); };
      cover.classList.add("rendered");
      cover.replaceChildren(image);
    } else if (visual) {
      caption.dataset.figure = visual[1];
      caption.dataset.spec = visual[2];
      cleanups.push(renderFigure(caption, true));
    }
    return cover;
  }

  function postCard(item) {
    const article = el("article", null, "dispatch"); article.id = `note-${item.id}`;
    const meta = el("p", null, "research-meta");
    const time = el("time", item.date || "Date not recorded"); time.dateTime = item.date;
    meta.append(time, el("span", item.kind === "Experiment" ? "Experiment journal" : "Reading notes"));
    const title = el("h3"); const permalink = el("a", item.title); permalink.href = `notes/${encodeURIComponent(item.id)}/`;
    title.append(permalink);
    const cover = postPreview(item, permalink.href);
    const body = el("div", null, "post-body");
    body.append(meta, title, el("p", item.summary, "dispatch-summary"));
    article.append(body, cover);
    const words = (item.detail + " " + item.next_check).trim().split(/\s+/).length;
    meta.append(el("span", `${Math.max(1, Math.ceil(words / 220))} min read`));
    const read = el("a", "Read full note →", "text-link"); read.href = permalink.href;
    article.append(read);
    const links = (item.related_notes || []).map(id => byId.get(id)).filter(Boolean);
    for (const link of links) {
      const related = el("a", "Related → " + link.title, "related-link");
      related.href = "notes/" + encodeURIComponent(link.id) + "/";
      article.append(related);
    }
    return article;
  }

  function render() {
    const terms = query.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
    const selected = records.filter(item => (kind.value === "all" || item.kind === kind.value)
      && terms.every(term => [item.title, item.summary, item.detail, item.my_take, item.source_label, item.next_check].join(" ").toLowerCase().includes(term)));
    cleanups.splice(0).forEach(dispose => dispose());
    entries.replaceChildren();
    count.textContent = `${selected.length} of ${records.length} entries`;
    if (!selected.length) {
      entries.append(el("p", "No notes match these filters"));
      const clear = el("button", "Clear filters", "research-retry"); clear.type = "button";
      clear.addEventListener("click", () => { query.value = ""; kind.value = "all"; render(); query.focus(); });
      entries.append(clear);
    }
    entries.classList.add("blog-feed");
    const track = el("div", null, "feed-posts");
    track.setAttribute("aria-label", "Research posts");
    selected.forEach(item => track.append(postCard(item)));
    if (selected.length) entries.append(track);
  }

  async function load() {
    count.textContent = "Loading public research";
    try {
      const response = await fetch("research.json");
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      const required = ["id", "kind", "date", "title", "summary", "status", "detail", "next_check", "source_label"];
      if (!Array.isArray(data.entries) || !data.entries.every(item => item && required.every(key => typeof item[key] === "string"))) throw new Error("Invalid snapshot");
      records = data.entries.slice().sort((a, b) => b.date.localeCompare(a.date));
      records.forEach(item => byId.set(item.id, item));
      document.getElementById("research-date").textContent = `Snapshot · ${data.updated_at}`;
      document.getElementById("research-scope").textContent = data.scope;
      query.disabled = false; kind.disabled = false;
      render();
    } catch (_) {
      count.textContent = "Public research could not be loaded";
      const retry = el("button", "Retry", "research-retry"); retry.type = "button";
      retry.addEventListener("click", load);
      entries.replaceChildren(retry);
    }
  }
  query.addEventListener("input", render);
  kind.addEventListener("change", render);
  const revealAbout = () => {
    const about = document.getElementById('about');
    const target = document.getElementById(location.hash.slice(1));
    if (about && target && about.contains(target)) about.open = true;
  };
  window.addEventListener('hashchange', revealAbout);
  revealAbout();
  load();
})();
