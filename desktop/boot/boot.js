const FRAMES = "▀▐▄▌";
const FRAME_MS = 150;

const views = {
  box: document.getElementById("box"),
  starting: document.getElementById("starting"),
  failed: document.getElementById("failed"),
  spinner: document.getElementById("spinner"),
  progress: document.getElementById("progress"),
  problem: document.getElementById("problem"),
  advice: document.getElementById("advice"),
  log: document.getElementById("log"),
  retry: document.getElementById("retry"),
  openLog: document.getElementById("open-log"),
};

function invoke(command) {
  const tauri = window.__TAURI__;
  return tauri ? tauri.core.invoke(command) : Promise.reject(new Error("Crate Sort isn't running in its app window"));
}

function spin() {
  views.spinner.textContent = FRAMES[Math.floor(performance.now() / FRAME_MS) % FRAMES.length];
}

function showStarting(line) {
  views.progress.textContent = line;
}

function showFailure(state) {
  views.problem.textContent = state.problem;
  views.advice.textContent = state.advice;
  views.log.textContent = state.log.join("\n");
  views.log.scrollTop = views.log.scrollHeight;
  views.retry.disabled = false;
  views.retry.focus();
}

const renderers = {
  starting: (state) => showStarting(state.line),
  ready: () => showStarting("Opening the review page"),
  failed: showFailure,
};

function show(state) {
  const failed = state.phase === "failed";
  views.starting.hidden = failed;
  views.failed.hidden = !failed;
  views.box.classList.toggle("wide", failed);
  renderers[state.phase](state);
}

function retry() {
  views.retry.disabled = true;
  show({ phase: "starting", line: "Starting the review server again" });
  invoke("retry").catch((error) => show({ phase: "failed", problem: "Couldn't try again.", advice: String(error), log: [] }));
}

function openLog() {
  invoke("open_log").catch((error) => {
    views.advice.textContent = `Couldn't open the log: ${error}`;
  });
}

const keys = { t: retry, o: openLog };

function onKey(event) {
  const action = views.failed.hidden ? undefined : keys[event.key.toLowerCase()];
  if (action && !event.metaKey && !event.ctrlKey) {
    event.preventDefault();
    action();
  }
}

views.retry.addEventListener("click", retry);
views.openLog.addEventListener("click", openLog);
document.addEventListener("keydown", onKey);
setInterval(spin, FRAME_MS);
window.boot = { show };
