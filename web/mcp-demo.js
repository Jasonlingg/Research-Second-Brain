// The How it works demo. Every frame is drawn from one clock, so it can also be exported as a video.
(() => {
  const demo = document.querySelector(".mcp-demo");
  if (!demo) return;
  const LENGTH = 17, STILL = 9;
  const ease = (time, start, span = .35) => {
    const x = Math.min(1, Math.max(0, (time - start) / span));
    return 1 - (1 - x) ** 3;
  };
  const typed = [...demo.querySelectorAll("[data-type]")].map(node => {
    const [start, end] = node.dataset.type.split(" ").map(Number);
    const text = node.textContent, seen = document.createElement("span"), rest = document.createElement("span");
    rest.style.visibility = "hidden";
    node.replaceChildren(seen, rest);
    return { node, text, start, end, seen, rest };
  });
  const shown = [...demo.querySelectorAll("[data-at]")];
  const steps = [...demo.querySelectorAll("[data-done]")];
  const [chat, blog] = demo.querySelectorAll(".demo-scene");

  function draw(time) {
    for (const item of typed) {
      const part = Math.min(1, Math.max(0, (time - item.start) / (item.end - item.start)));
      const count = Math.round(part * item.text.length);
      item.seen.textContent = item.text.slice(0, count);
      item.rest.textContent = item.text.slice(count);
      item.node.classList.toggle("typing", part > 0 && part < 1);
    }
    for (const node of shown) {
      const amount = ease(time, Number(node.dataset.at));
      node.style.opacity = amount;
      node.style.transform = `translateY(${(1 - amount) * 10}px)`;
    }
    for (const node of steps) node.classList.toggle("done", time >= Number(node.dataset.done));
    const swap = ease(time, 12, .5), end = 1 - ease(time, LENGTH - .5, .4);
    chat.style.opacity = 1 - swap;
    blog.style.opacity = swap * end;
  }

  const button = demo.querySelector("button");
  let clock = 0, last = null, frame = 0, visible = false;
  let playing = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  function tick(now) {
    clock = (clock + Math.min(.1, (now - (last ?? now)) / 1000)) % LENGTH;
    last = now;
    draw(clock);
    frame = requestAnimationFrame(tick);
  }
  function update() {
    cancelAnimationFrame(frame);
    last = null;
    button.textContent = playing ? "Pause" : "Play";
    if (playing && visible) frame = requestAnimationFrame(tick);
  }
  button.hidden = false;
  button.addEventListener("click", () => { playing = !playing; update(); });
  new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; update(); }, { threshold: .25 }).observe(demo);
  if (!playing) clock = STILL;
  draw(clock);
  demo.addEventListener("demo-seek", event => { playing = false; update(); draw(event.detail); });
})();
