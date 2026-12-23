// Runs the Python engine off the page's main thread, so the plot stays responsive.
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const say = (type, data) => postMessage({ type, data });

async function start() {
  const began = performance.now();
  say("status", "Loading Python");
  const [py, engine] = await Promise.all([
    loadPyodide(),
    fetch(new URL("engine.json", import.meta.url)).then((r) => {
      if (!r.ok) throw new Error("The model engine could not be downloaded.");
      return r.json();
    }),
  ]);
  say("status", "Loading number libraries");
  await py.loadPackage(["numpy", "pandas", "pyyaml"], { messageCallback() {} });
  say("status", "Starting the model engine");
  for (const [path, text] of Object.entries(engine.sources)) {
    const full = "/engine/" + path;
    py.FS.mkdirTree(full.slice(0, full.lastIndexOf("/")));
    py.FS.writeFile(full, text);
  }
  py.runPython("import sys; sys.path.insert(0, '/engine'); from pypva.live import run_live");
  say("ready", { seconds: (performance.now() - began) / 1000 });
  return { runLive: py.globals.get("run_live"), configs: engine.configs };
}

const ready = start();
ready.catch((e) => say("error", String(e.message || e)));

onmessage = async ({ data }) => {
  try {
    const { runLive, configs } = await ready;
    const text = runLive(configs[data.scenario], data.replicates, (t) => say("update", JSON.parse(t)));
    say("done", JSON.parse(text));
  } catch (e) {
    say("error", String(e.message || e));
  }
};
