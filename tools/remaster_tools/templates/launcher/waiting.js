// Waiting signal between two scenes, in the style of the game (page of a web build or of an app with a WebView).
// A long wait gets the whole transition at once, a short one only a small mark near the last touch: a transition that
// starts after half a second of frozen picture looks like a fault, one shown for 0.2 s like a flicker.
// The engine says: start(scene cost, cached?) at the click, end() at the first frame of the new scene.
// Only `transform` and `opacity` with CSS delays: they keep moving while the engine holds the page's thread.

// ---- forecast (pure: tested with node) ----
// cost: {background, rest}, in any unit (e.g. megapixels to decode, files to read). One coefficient (ms per unit) for
// each: devices split the work differently. A return to a cached background only teaches about the rest.
function createForecast(saved) {
  const c = { background: { k: 0, n: 0 }, rest: { k: 0, n: 0 }, ...JSON.parse(JSON.stringify(saved || {})) };
  const learn = (o, sample) => {
    if (!(sample > 0) || !isFinite(sample)) return;
    const s = o.n ? Math.min(Math.max(sample, o.k / 4), o.k * 4) : sample;   // a page left in background, a debugger
    o.k += (s - o.k) * Math.max(1 / (o.n + 1), 0.2);
    o.n = Math.min(o.n + 1, 4);                     // saved ones weigh as four samples: a new device adapts soon
  };
  const work = (cost, cached) => (cached ? 0 : cost.background);
  return {
    // null: nothing measured yet, better no promise than a wrong one
    expected(cost, cached) {
      if (!cost || (!c.background.n && work(cost, cached)) || (!c.rest.n && cost.rest && !c.background.n)) return null;
      return work(cost, cached) * c.background.k + cost.rest * c.rest.k;
    },
    measured(cost, cached, ms) {
      if (!cost || !(ms > 0)) return;
      const bg = work(cost, cached);
      if (!bg) { if (cost.rest) learn(c.rest, ms / cost.rest); return; }
      const rest = cost.rest * c.rest.k;
      learn(c.background, Math.max(ms - rest, ms / 5) / bg);
    },
    save: () => JSON.parse(JSON.stringify(c)),
  };
}

const WAITING = { threshold: 600, unknownDelay: 300, rescueDelay: 800 };

// ms: expected wait or null. Returns {small, delay}: delay = when the whole transition starts.
function pickSignal(ms, o = WAITING) {
  if (ms === null || ms === undefined) return { small: false, delay: o.unknownDelay };
  return ms >= o.threshold ? { small: false, delay: 0 } : { small: true, delay: o.rescueDelay };
}

// ---- drawing ----
// iris: the scale shrinks the black ring too, so it stops at a small hole (600 * .12 = 72vmax still covers the corners)
// and a plain cover shuts it: down to scale(0) the ring itself would vanish and the scene would show again.
const WAITING_CSS = `
.rw{position:absolute;inset:0;overflow:hidden;pointer-events:none;z-index:5;--c:#111;--e:#c9a227;--t:.35s;--d:0s}
.rw i{position:absolute;display:block;background:var(--c);animation:var(--t) ease-in var(--d) both}
.rw.open i{animation-direction:reverse;animation-timing-function:ease-out;animation-delay:0s}
.rw-curtain i{top:0;bottom:0;width:50.5%}
.rw-curtain i:first-of-type{left:0;border-right:3px solid var(--e);animation-name:rw-left}
.rw-curtain i:last-of-type{right:0;border-left:3px solid var(--e);animation-name:rw-right}
.rw-slide i{inset:0;border-right:3px solid var(--e);animation-name:rw-left}
.rw-slide.open i{animation-name:rw-right}
.rw-iris i:first-of-type{left:50%;top:50%;width:144vmax;height:144vmax;margin:-72vmax;border-radius:50%;background:none;box-shadow:0 0 0 600vmax var(--c);animation-name:rw-iris}
.rw-iris i:last-of-type{inset:0;animation-name:rw-shut}
.rw-fade i{inset:0;animation-name:rw-fade}
.rw b{position:absolute;width:22px;height:22px;margin:-11px;border-radius:50%;background:var(--e);animation:rw-pulse .7s ease-in-out infinite alternate}
@keyframes rw-left{from{transform:translateX(-101%)}to{transform:none}}
@keyframes rw-right{from{transform:translateX(101%)}to{transform:none}}
@keyframes rw-iris{from{transform:scale(1)}to{transform:scale(.12)}}
@keyframes rw-shut{0%,80%{opacity:0}to{opacity:1}}
@keyframes rw-fade{from{opacity:0}to{opacity:1}}
@keyframes rw-pulse{from{opacity:.35;transform:scale(.7)}to{opacity:1;transform:scale(1.1)}}`;

// style: "curtain" (theatre, farce), "slide" (comic pages, travel), "iris" (cartoon, silent film), "fade" (sober, dark)
function createWaiting(host, { style = "fade", color, edge, closeMs = 350, ...times } = {}) {
  const STYLES = { curtain: 2, slide: 1, iris: 2, fade: 1 };
  if (!STYLES[style]) throw new Error(`stile «${style}»: ${Object.keys(STYLES).join(", ")}`);
  const o = { ...WAITING, ...times }, doc = host.ownerDocument, win = doc.defaultView;
  if (!doc.getElementById("rw-css")) {
    const s = doc.createElement("style"); s.id = "rw-css"; s.textContent = WAITING_CSS; doc.head.append(s);
  }
  let box = null, timer = 0, full = 0;
  const clear = () => { win.clearTimeout(timer); if (box) box.remove(); box = null; };
  return {
    start(ms, at) {
      clear();
      const sig = pickSignal(ms, o), kind = win.matchMedia("(prefers-reduced-motion: reduce)").matches ? "fade" : style;
      box = doc.createElement("div");
      box.className = `rw rw-${kind}`;
      box.style.cssText = `--t:${closeMs}ms;--d:${sig.delay}ms${color ? `;--c:${color}` : ""}${edge ? `;--e:${edge}` : ""}`;
      for (let i = 0; i < STYLES[kind]; i++) box.append(doc.createElement("i"));
      if (sig.small) {
        const b = doc.createElement("b");
        b.style.left = at ? `${at.x}px` : "50%"; b.style.top = at ? `${at.y}px` : "50%";
        box.prepend(b);
      }
      host.append(box);
      full = win.performance.now() + sig.delay;
    },
    end() {
      const mine = box;
      if (!mine) return;
      // two frames: inside a task that held the thread the clock of the animations is still the old one
      win.requestAnimationFrame(() => win.requestAnimationFrame(() => {
        if (box !== mine) return;                                 // another scene is already loading
        const seen = win.performance.now() - full;
        if (seen <= 0) { clear(); return; }                       // never came down: nothing to open
        timer = win.setTimeout(() => {
          for (const b of mine.querySelectorAll("b")) b.remove();
          for (const i of mine.querySelectorAll("i")) { const n = i.cloneNode(); i.replaceWith(n); }   // restart
          mine.classList.add("open");
          timer = win.setTimeout(clear, closeMs + 50);
        }, Math.max(0, closeMs - seen));
      }));
    },
  };
}

if (typeof module !== "undefined") module.exports = { createForecast, pickSignal, createWaiting };
