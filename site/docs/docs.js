const PLAIN = "crate-docs:plain";
const SHOWN = 12;
const EXCERPT_WORDS = 14;
const WAIT_MS = 150;
const COPIED_MS = 2000;
const CLOCK_MS = 30000;

const root = document.documentElement;
const search = document.getElementById("q");
const toc = document.getElementById("toc");
const results = document.getElementById("results");
const tocTitle = document.getElementById("toc-title");
const tocToggle = document.getElementById("toc-toggle");
const fontKey = document.getElementById("fontkey");
const state = { engine: null, asked: 0, finding: Promise.resolve() };

function escaped(text) {
  const holder = document.createElement("span");
  holder.textContent = text;
  return holder.innerHTML;
}

function setPlain(plain) {
  root.classList.toggle("plain", plain);
  fontKey.setAttribute("aria-pressed", String(plain));
  try {
    localStorage.setItem(PLAIN, plain ? "1" : "0");
  } catch {
    return;
  }
}

function showContents(open) {
  document.body.classList.toggle("toc-open", open);
  tocToggle.setAttribute("aria-expanded", String(open));
}

function follow(rel) {
  const link = document.querySelector(`.pager a[rel="${rel}"]`);
  if (link) {
    location.assign(link.href);
  }
}

function engine() {
  state.engine ??= import(new URL(`${root.dataset.root}pagefind/pagefind.js`, location.href).href)
    .then(async (found) => {
      await found.options({ excerptLength: EXCERPT_WORDS });
      return found;
    })
    .catch(() => null);
  return state.engine;
}

function pageLink(url) {
  const place = url.indexOf("docs/");
  return `${root.dataset.root}${place < 0 ? url.replace(/^\//, "") : url.slice(place)}`;
}

function bestPart(found) {
  const parts = found.sub_results ?? [];
  return parts.reduce(
    (best, part) => (part.locations.length > best.locations.length ? part : best),
    parts[0] ?? null,
  );
}

function resultRow(found) {
  const part = bestPart(found);
  const page = found.meta.title ?? "";
  const heading = part && part.title !== page ? `${page} › ${part.title}` : page;
  return `<a href="${escaped(pageLink(part?.url ?? found.url))}"><b>${escaped(heading)}</b><span>${part?.excerpt ?? found.excerpt}</span></a>`;
}

function titleRow(link) {
  return `<a href="${escaped(link.getAttribute("href"))}"><b>${escaped(link.textContent)}</b></a>`;
}

function byTitle(words) {
  return [...toc.querySelectorAll("li a")]
    .filter((link) => {
      const text =
        `${link.closest("details").querySelector("summary").textContent} ${link.textContent}`.toLowerCase();
      return words.every((word) => text.includes(word));
    })
    .slice(0, SHOWN)
    .map(titleRow);
}

async function byContent(found, query) {
  const answer = await found.search(query);
  const pages = await Promise.all(answer.results.slice(0, SHOWN).map((result) => result.data()));
  return pages.map(resultRow);
}

function showResults(rows) {
  toc.hidden = true;
  results.hidden = false;
  tocTitle.textContent = "Search";
  results.innerHTML = rows.length ? rows.join("") : "<p>No pages match. Esc clears the search.</p>";
  showContents(true);
}

function clearResults() {
  toc.hidden = false;
  results.hidden = true;
  results.innerHTML = "";
  tocTitle.textContent = "Contents";
}

async function find() {
  const asked = ++state.asked;
  const query = search.value.trim();
  if (!query) {
    clearResults();
    return;
  }
  await new Promise((resolve) => setTimeout(resolve, WAIT_MS));
  if (asked !== state.asked) {
    return;
  }
  const found = await engine();
  const rows = found ? await byContent(found, query) : byTitle(query.toLowerCase().split(/\s+/));
  if (asked === state.asked) {
    showResults(rows);
  }
}

function ask() {
  state.finding = find();
}

function leaveSearch() {
  search.value = "";
  state.asked += 1;
  clearResults();
  showContents(false);
}

function searchKeys(event) {
  const handlers = {
    Escape: () => {
      leaveSearch();
      search.blur();
    },
    Enter: () => void state.finding.then(() => results.querySelector("a")?.click()),
    ArrowDown: () => results.querySelector("a")?.focus(),
  };
  const handler = handlers[event.key];
  if (handler) {
    event.preventDefault();
    handler();
  }
}

function resultKeys(event) {
  const moves = {
    ArrowDown: "nextElementSibling",
    ArrowUp: "previousElementSibling",
  };
  const move = moves[event.key];
  if (move && event.target.matches("a")) {
    event.preventDefault();
    (event.target[move] ?? search).focus();
  }
  if (event.key === "Escape") {
    search.focus();
  }
}

async function copy(button) {
  try {
    await navigator.clipboard.writeText(button.dataset.copy);
    button.textContent = "Copied";
  } catch {
    button.textContent = "Select it";
  }
  setTimeout(() => (button.textContent = "Copy"), COPIED_MS);
}

function tick() {
  const now = new Date();
  const clock = document.getElementById("clock");
  clock.dateTime = now.toISOString();
  clock.textContent = now.toLocaleTimeString("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function revealCurrent() {
  const current = toc.querySelector("a.on");
  const pane = toc.parentElement;
  if (current && current.offsetTop > pane.clientHeight - 48) {
    pane.scrollTop = current.offsetTop - pane.clientHeight / 2;
  }
}

const ACTIONS = {
  search: () => search.focus(),
  prev: () => follow("prev"),
  next: () => follow("next"),
  font: () => setPlain(!root.classList.contains("plain")),
  top: () => scrollTo(0, 0),
  contents: () => {
    leaveSearch();
    showContents(true);
    (toc.querySelector("a.on") ?? toc.querySelector("summary")).focus();
  },
};
const KEYS = {
  "/": "search",
  p: "prev",
  n: "next",
  f: "font",
  t: "top",
  c: "contents",
};

document.querySelectorAll("[data-do]").forEach((button) => {
  button.addEventListener("click", () => ACTIONS[button.dataset.do]());
});
document.querySelectorAll(".copy").forEach((button) => {
  button.addEventListener("click", () => void copy(button));
});
tocToggle.addEventListener("click", () => showContents(!document.body.classList.contains("toc-open")));
search.addEventListener("focus", () => void engine(), { once: true });
search.addEventListener("input", ask);
search.addEventListener("keydown", searchKeys);
results.addEventListener("keydown", resultKeys);
addEventListener("keydown", (event) => {
  const typing = event.target.closest("input, textarea, select");
  const action = KEYS[event.key.toLowerCase()];
  if (typing || !action || event.metaKey || event.ctrlKey || event.altKey) {
    return;
  }
  event.preventDefault();
  ACTIONS[action]();
});

function askedInAddress() {
  const asked = new URLSearchParams(location.search).get("q");
  if (asked) {
    search.value = asked;
    ask();
  }
}

setPlain(root.classList.contains("plain"));
revealCurrent();
askedInAddress();
tick();
setInterval(tick, CLOCK_MS);
