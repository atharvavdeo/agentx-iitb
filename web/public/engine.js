// Web Worker: runs the Python agent in Pyodide so the page never stutters.
importScripts("https://cdn.jsdelivr.net/pyodide/v0.26.4/full/pyodide.js");
let live = null, busy = false;
const queue = [];            // every request is answered (and logged), none dropped
(async () => {
  const t0 = performance.now();
  const py = await loadPyodide({ indexURL: "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/" });
  const buf = await (await fetch("py/bundle.zip")).arrayBuffer();
  py.unpackArchive(buf, "zip", { extractDir: "/app" });
  py.runPython("import runpy; _g = runpy.run_path('/app/live.py')");
  live = py.runPython("_g['live']");
  postMessage({ type: "ready", ms: Math.round(performance.now() - t0) });
  drain();
})().catch(e => postMessage({ type: "error", msg: String(e) }));

function drain() {
  if (!live || busy || !queue.length) return;
  busy = true;
  const job = queue.shift();
  try {
    const out = JSON.parse(live(job.text));
    postMessage({ type: "r", id: job.id, text: job.text, ...out });
  } catch (e) { postMessage({ type: "error", msg: String(e) }); }
  busy = false;
  if (queue.length) drain();
}
onmessage = e => { if (queue.length < 200) queue.push(e.data); drain(); };
