"use strict";

// Note data is text and numbers only. All calculations live here.
(() => {
  const node = (tag, text = "", cls = "") => {
    const el = document.createElement(tag);
    el.textContent = text;
    el.className = cls;
    return el;
  };
  const fmt = n => Number(n.toPrecision(5)).toLocaleString("en-US", {maximumSignificantDigits: 5});
  const list = a => Array.isArray(a) && a.length >= 2 && a.length <= 100;
  const number = n => Number.isFinite(n) && Math.abs(n) <= 1e12;
  const label = s => typeof s === "string" && s.trim() && s.length <= 150;
  function check(ok) {
    if (!ok) throw Error("Invalid template data");
  }
  function mount(box, spec) {
    const controls = node("div", "", "lab-controls");
    const view = node("div", "", "lab-view");
    const summary = node("output");
    summary.setAttribute("aria-live", "polite");
    check(label(spec.title));
    box.replaceChildren(node("strong", spec.title), controls, view, summary);
    const inputs = [];
    function slider(name, max, start = 0, min = 0, show = String) {
      check(label(name) && [min, max, start].every(Number.isSafeInteger) &&
        min < max && start >= min && start <= max && max <= 1e6 && min >= 0);
      const wrap = node("label", name);
      const input = node("input");
      input.type = "range";
      Object.assign(input, {min, max, value: start});
      const value = node("b");
      input.oninput = refresh;
      inputs.push({input, value, show});
      wrap.append(input, value);
      controls.append(wrap);
      return () => input.valueAsNumber;
    }
    function refresh() {
      inputs.forEach(({input, value, show}) => value.textContent = show(input.valueAsNumber));
      view.replaceChildren();
      draw();
    }
    function bar(name, n, max) {
      const meter = node("div", "", "lab-meter");
      const fill = node("i");
      fill.style.width = (max ? 100 * n / max : 0) + "%";
      meter.append(fill);
      view.append(node("div", name + " · " + fmt(n)), meter);
    }
    // One pressed button at a time. Returns the selected index.
    function choices(names) {
      let current = 0;
      const buttons = names.map((name, i) => {
        const btn = node("button", name);
        btn.type = "button";
        btn.onclick = () => { current = i; mark(); refresh(); };
        controls.append(btn);
        return btn;
      });
      const mark = () => buttons.forEach((btn, i) => btn.setAttribute("aria-pressed", String(i === current)));
      mark();
      return () => current;
    }
    function drawing(viewBox, name) {
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", viewBox);
      svg.setAttribute("role", "img");
      svg.setAttribute("aria-label", name);
      view.append(svg);
      return (tag, attrs, text = "") => {
        const el = document.createElementNS(svg.namespaceURI, tag);
        for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
        el.textContent = text;
        svg.append(el);
      };
    }
    let draw;
    switch (spec.kind) {
      case "parameters": {
        const {factors, unit, divisor = 1} = spec;
        check(list(factors) && factors.length <= 5 && number(divisor) && divisor >= 1e-12 && label(unit));
        const knobs = factors.map(f => slider(f.name, f.max, f.value, f.min ?? 1));
        draw = () => {
          const values = knobs.map(get => get());
          const product = a => a.reduce((x, y) => x * y, 1) / divisor;
          bar(unit, product(values), product(factors.map(f => f.max)));
          summary.textContent = values.join(" × ") + " ÷ " + divisor + " = " + fmt(product(values)) + " " + unit;
        };
        break;
      }
      case "tensor": {
        const {a, b} = spec;
        for (const m of [a,b]) check(list(m) && m.length <= 4 && m.every(row =>
          list(row) && row.length === m[0].length && row.length <= 4 &&
          row.every(v => number(v) && Math.abs(v) <= 99)));
        check(a[0].length === b.length);
        const result = a.map(row => b[0].map((_, j) => row.reduce((s, x, k) => s + x*b[k][j], 0)));
        const cell = slider("Output cell", a.length * b[0].length, 1, 1);
        const animate = node("button", "Trace cells");
        animate.type = "button";
        let timer;
        function pause() {
          clearInterval(timer);
          timer = null;
          animate.textContent = "Trace cells";
        }
        controls.append(animate);
        controls.querySelector("input").addEventListener("input", pause);
        animate.onclick = () => {
          if (timer) return pause();
          const input = controls.querySelector("input");
          input.value = 1;
          refresh();
          animate.textContent = "Pause";
          timer = setInterval(() => {
            input.stepUp();
            refresh();
            if (input.value === input.max) pause();
          }, 1100);
        };
        draw = () => {
          const i = Math.floor((cell()-1)/b[0].length), j = (cell()-1)%b[0].length;
          [a,b,result].forEach((m,t) => {
            const grid = node("div", "", "lab-matrix");
            grid.style.gridTemplateColumns = "repeat(" + m[0].length + ", 1fr)";
            m.forEach((row,r) => row.forEach((v,c) => {
              const active = [r===i,c===j,r===i && c===j][t];
              grid.append(node("span", fmt(v), active ? "lit" : ""));
            }));
            view.append(node("b", ["A","× B","= A·B"][t]),grid);
          });
          summary.textContent = a[i].map((x,k) => x + " × " + b[k][j]).join(" + ") + " = " + fmt(result[i][j]);
        };
        break;
      }
      case "queue": {
        const arrivals = slider("Requests / s", 200, spec.arrivals);
        const workers = slider("Workers", 16, spec.workers, 1);
        const rate = slider("Per worker / s", 100, spec.rate, 1);
        const seconds = slider("Seconds", 60, spec.seconds, 1);
        draw = () => {
          const capacity = workers()*rate(), done = Math.min(arrivals(), capacity)*seconds();
          const total = arrivals()*seconds();
          bar("Completed",done,total);
          bar("Waiting",total-done,total);
          summary.textContent = "Capacity " + capacity + "/s · " + (total>done ? "Queue growing" : "Keeping up") + ". Empty start, constant rates and no overhead.";
        };
        break;
      }
      case "loop": {
        const {nodes, signs} = spec;
        check(list(nodes) && nodes.length <= 6 && nodes.every(label) &&
          Array.isArray(signs) && signs.length === nodes.length && signs.every(s => s===1 || s===-1));
        const step = slider("Follow links", nodes.length, 1);
        draw = () => {
          let sign = 1;
          for (let i=0;i<=step();i++) {
            if (i) sign *= signs[i-1];
            view.append(node("div", (i ? (signs[i-1]>0 ? "(+) " : "(−) ") : "") +
              nodes[i%nodes.length] + (sign>0 ? " ↑" : " ↓"), "lab-link"));
          }
          summary.textContent = (step()===nodes.length ? (sign>0 ? "Reinforcing" : "Balancing") + " loop. " : "") +
            "Start with an increase. (+) moves together, (−) moves oppositely. Direction only.";
        };
        break;
      }
      case "architecture": {
        const {variants} = spec;
        check(list(variants) && variants.length<=5 && variants.every(v => label(v.name) && list(v.steps) &&
          v.steps.length<=8 && v.steps.every(label) && label(v.reason)));
        const current = choices(variants.map(v => v.name));
        draw = () => {
          const chosen = variants[current()];
          for (const step of chosen.steps) {
            const shared = variants.every(v => v.steps.includes(step));
            view.append(node("div", step, shared ? "lab-link" : "lab-link lit"));
          }
          summary.textContent = chosen.reason + " Highlighted stages vary across designs.";
        };
        break;
      }
      case "timeline": {
        const {points, metric} = spec;
        check(list(points) && label(metric) && points.every((p,i) => number(p.step) && number(p.value) &&
          (!i || p.step>points[i-1].step) && (!p.note || label(p.note))));
        const index = slider("Checkpoint index", points.length, 1, 1);
        const low = Math.min(...points.map(p=>p.value)), high = Math.max(...points.map(p=>p.value));
        const x = p => 8 + 284*(p.step-points[0].step)/(points.at(-1).step-points[0].step);
        const y = p => high===low ? 60 : 110-100*(p.value-low)/(high-low);
        draw = () => {
          const p = points[index()-1];
          const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
          svg.setAttribute("viewBox","0 0 300 120");
          svg.setAttribute("aria-label",metric+" by step");
          points.forEach(q => {
            const dot = document.createElementNS(svg.namespaceURI,"circle");
            dot.setAttribute("cx",x(q)); dot.setAttribute("cy",y(q));
            dot.setAttribute("r",q===p ? 6 : 3);
            dot.setAttribute("fill",q===p ? "#ac421a" : "#185343");
            svg.append(dot);
          });
          view.append(node("div",metric+" · range "+fmt(low)+" to "+fmt(high)),svg,
            node("div","Steps "+points[0].step+" to "+points.at(-1).step));
          summary.textContent = "Step "+p.step+" · "+metric+" "+fmt(p.value)+" "+(p.note || "");
        };
        break;
      }
      case "power": {
        // y = floor + scale * (x / 10^reference)^-exponent, on a log10 x axis.
        const {floor, scale, exponent, reference, min, max, x, y} = spec;
        check([floor, scale, exponent].every(number) && scale > 0 && exponent > 0 && exponent < 1 &&
          [reference, min, max].every(Number.isSafeInteger) && min >= 0 && max <= 40 && min < max &&
          reference >= min && reference <= max && label(x) && label(y));
        const at = (log, b) => floor + scale * 10 ** (-b * (log - reference));
        const fitted = Math.round(exponent * 1000);
        const compute = slider("log10 " + x, max * 10, reference * 10, min * 10, n => (n / 10).toFixed(1));
        const power = slider("Exponent β", Math.min(999, fitted * 2), fitted, 1, n => (n / 1000).toFixed(3));
        draw = () => {
          const b = power() / 1000, log = compute() / 10;
          const top = Math.max(at(min, exponent), at(min, b));
          const px = l => 10 + 280 * (l - min) / (max - min);
          const py = v => 145 - 125 * (v - floor) / (top - floor);
          const curve = e => Array.from({length: 61}, (_, i) => min + (max - min) * i / 60)
            .map(l => px(l) + "," + py(at(l, e))).join(" ");
          const add = drawing("0 0 300 165", y + " against " + x);
          add("line", {x1: 10, x2: 290, y1: 145, y2: 145, stroke: "#185343", "stroke-dasharray": "2 4"});
          add("polyline", {points: curve(exponent), fill: "none", stroke: "#648879", "stroke-width": 2, "stroke-dasharray": "6 4"});
          add("polyline", {points: curve(b), fill: "none", stroke: "#185343", "stroke-width": 3});
          add("circle", {cx: px(log), cy: py(at(log, b)), r: 6, fill: "#ac421a"});
          add("text", {x: 10, y: 160, "font-size": 11, fill: "#185343"}, "10^" + min);
          add("text", {x: 290, y: 160, "font-size": 11, fill: "#185343", "text-anchor": "end"}, "10^" + max + " " + x);
          view.append(node("div", "Solid: your β. Dashed: fitted β = " + exponent + ". Dotted: floor " + fmt(floor) + "."));
          summary.textContent = "At 10^" + log.toFixed(1) + " " + x + ", " + y + " ≈ " + at(log, b).toFixed(3) +
            ". Each 10× more removes " + (100 * (1 - 10 ** -b)).toFixed(0) + "% of the remaining gap to the floor.";
        };
        break;
      }
      case "orthogonalize": {
        // X <- aX + b(XX')X + c(XX')^2 X keeps singular vectors and maps each singular value by f.
        const {weak, steps, coefficients} = spec;
        check(list(coefficients) && coefficients.length === 3 && coefficients.every(v => number(v) && Math.abs(v) <= 10) &&
          Number.isSafeInteger(steps) && steps >= 1 && steps <= 10);
        const [a, b, c] = coefficients;
        const ratio = slider("Weak direction, % of strong", 100, weak, 1);
        const step = slider("Iterations", steps, 0);
        const [cu, su, cv, sv] = [Math.cos(.6), Math.sin(.6), Math.cos(.2), Math.sin(.2)];
        draw = () => {
          const w = ratio() / 100, norm = Math.hypot(1, w);
          let values = [1 / norm, w / norm];
          for (let i = 0; i < step(); i++) values = values.map(v => a*v + b*v**3 + c*v**5);
          const [p, q] = values;
          const m = [[p*cu*cv + q*su*sv, p*cu*sv - q*su*cv], [p*su*cv - q*cu*sv, p*su*sv + q*cu*cv]];
          const points = Array.from({length: 73}, (_, i) => i * Math.PI / 36).map(t => {
            const [x, y] = [Math.cos(t), Math.sin(t)];
            return (150 + 60*(m[0][0]*x + m[0][1]*y)) + "," + (85 - 60*(m[1][0]*x + m[1][1]*y));
          }).join(" ");
          const add = drawing("0 0 300 170", "Unit circle after applying the matrix");
          add("circle", {cx: 150, cy: 85, r: 60, fill: "none", stroke: "#648879", "stroke-width": 2, "stroke-dasharray": "5 4"});
          add("polygon", {points, fill: "#185343", "fill-opacity": .25, stroke: "#185343", "stroke-width": 3});
          const grid = node("div", "", "lab-matrix");
          grid.style.gridTemplateColumns = "repeat(2, 1fr)";
          m.flat().forEach(v => grid.append(node("span", v.toFixed(2))));
          view.append(grid);
          const most = Math.max(1.25, p, q);
          bar("Strong direction", p, most);
          bar("Weak direction", q, most);
          summary.textContent = "After " + step() + " iterations the strong direction is " + fmt(p / q) +
            "× the weak one. Dashed circle: a perfectly orthogonal update.";
        };
        break;
      }
      case "results": {
        const {models, metrics} = spec;
        check(list(models) && models.length <= 4 && models.every(label) && list(metrics) && metrics.length <= 8 &&
          metrics.every(m => label(m.name) && Number.isSafeInteger(m.total) && m.total > 0 &&
            typeof m.note === "string" && m.note.length <= 350 &&
            Array.isArray(m.values) && m.values.length === models.length &&
            m.values.every(v => Number.isSafeInteger(v) && v >= 0 && v <= m.total)));
        const current = choices(metrics.map(m => m.name));
        draw = () => {
          const {name, total, values, note} = metrics[current()];
          view.append(node("b", name + ", out of " + total));
          values.forEach((v, i) => bar(models[i], v, total));
          summary.textContent = note;
        };
        break;
      }
      default: throw Error("Unknown template");
    }
    refresh();
    box.dataset.ready = "true";
  }
  for (const box of document.querySelectorAll("[data-lab]")) {
    try { mount(box,JSON.parse(box.dataset.lab)); }
    catch { box.textContent = "Interactive figure unavailable. Check the template configuration."; }
  }
})();
