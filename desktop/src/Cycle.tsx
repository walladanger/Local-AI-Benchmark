import { useState } from "react";
import { Button, defaultForm, desktop, Obj, useCenter } from "./core";
import { ChevronDown, Layers, FolderOpen, Play } from "lucide-react";
import "./cycle.css";

export function Cycle() {
  const { state, call, notify } = useCenter(),
    cards: Obj[] = state.system.gpus || [],
    busy = !!state.jobs.length;
  const [expanded, show] = useState(false),
    [models, setModels] = useState<string[]>([]),
    [selected, setGroups] = useState<string[] | null>(null),
    [formats, setFormats] = useState(["pdf", "xlsx", "csv", "txt"]),
    [level, setLevel] = useState(2),
    [parallel, setParallel] = useState(false),
    [gpu, choose] = useState(""),
    [query, filter] = useState(""),
    [hash, build] = useState("");
  const tools = state.builds || {},
    builds: Obj[] = tools["llama-bench"] || [],
    setup = state.setupStatus || {},
    last = state.lastCycle,
    driver = state.driverResult;
  const singles = cards.filter((g) => /RTX (3090|4070)$/.test(g.name)),
    pair = singles.filter((g) => g.name.endsWith("3090")).slice(0, 2);
  const groups = singles.map((g) => ({
    key: g.uuid,
    label: g.name.split(" ").pop() + " · " + g.bus,
    ids: [g.uuid],
  }));
  if (pair.length === 2)
    groups.splice(2, 0, {
      key: "pair",
      label: "Dual 3090 · 50/50",
      ids: pair.map((g) => g.uuid),
    });
  const choices = selected ?? (groups.length ? [groups[0].key] : []),
    ids = groups.filter((g) => choices.includes(g.key)).map((g) => g.ids);
  const files = (state.catalog || [])
    .filter((x: Obj) => x.kind === "GGUF")
    .map((x: Obj) => x.path as string);
  const toggle = (a: string[], v: string) =>
    a.includes(v) ? a.filter((x) => x !== v) : [...a, v];
  const prompts = [512, 2048, 8192, 32768].slice(0, level),
    canTriple =
      ids.filter((g) => g.length === 1).length === 3 && models.length >= 3;
  const chosen = builds.find((b) => b.sha === hash) || builds[0];
  const ready =
    desktop && !busy && chosen && ids.length && models.length && formats.length;
  return (
    <section className="cycleBox glass">
      <button
        className="cyHead"
        aria-expanded={expanded}
        onClick={() => show(!expanded)}
      >
        <Layers size={17} /> Automated benchmarks{" "}
        <small>
          {busy
            ? "In progress"
            : last?.summary ||
              (builds.length
                ? "Ready to configure"
                : "Tool setup & model queue")}
        </small>
        <ChevronDown size={16} />
      </button>
      {expanded && (
        <div className="cyBody">
          {!desktop && (
            <p>Preview only. Open the installed Windows app to run tests.</p>
          )}
          <div className="cyGrid">
            <div>
              <h3>01　Benchmark tools</h3>
              {["llama-bench", "nvbandwidth"].map((t) => (
                <p key={t}>
                  <strong>{t}</strong> ·{" "}
                  {tools[t]?.length
                    ? tools[t][0].version
                    : setup[t] || "Awaiting setup"}
                </p>
              ))}
              <Button
                disabled={busy || !desktop}
                onClick={() => call("prepare")}
              >
                Prepare missing tools
              </Button>
              <p>
                Includes llama.cpp CUDA. NVIDIA source builds require CMake,
                Visual Studio C++ and the CUDA Toolkit.
              </p>
              <details>
                <summary>Optional runtime downloads</summary>
                {["KoboldCpp", "Ninfer", "Ollama"].map((t) => (
                  <Button
                    key={t}
                    disabled={!desktop || busy}
                    onClick={() => call("install", { tool: t })}
                  >
                    {t}
                  </Button>
                ))}
              </details>
            </div>
            <div>
              <h3>02　PCIe transfer check</h3>
              <p>
                Built-in CUDA driver test · 64 MiB · median of 7 copies each
                way. Independent of nvbandwidth.
              </p>
              <select
                aria-label="Transfer GPU"
                value={gpu || singles[0]?.uuid || ""}
                onChange={(ev) => choose(ev.target.value)}
              >
                {singles.map((g) => (
                  <option key={g.uuid} value={g.uuid}>
                    {g.name} · {g.bus}
                  </option>
                ))}
              </select>
              <Button
                disabled={!desktop || busy || !singles.length}
                onClick={() =>
                  call("driver", { gpus: [gpu || singles[0].uuid] })
                }
              >
                Run driver test
              </Button>
              {driver?.date && (
                <p>
                  {driver.gpu} · {driver.date}
                  <br />
                  To GPU {driver.HtoD} GB/s · To host {driver.DtoH} GB/s
                </p>
              )}
            </div>
          </div>
          <h3>03　Model queue · {models.length} selected</h3>
          <Button
            disabled={!desktop || busy}
            onClick={async () => {
              const msg = await call("scan");
              if (msg) {
                setModels([]);
                notify(msg);
              }
            }}
          >
            <FolderOpen />
            Scan model folder
          </Button>
          <input
            placeholder="Filter GGUF files"
            value={query}
            onChange={(ev) => filter(ev.target.value)}
          />
          <Button
            onClick={() =>
              setModels(
                files
                  .filter((x: string) =>
                    x.toLowerCase().includes(query.toLowerCase()),
                  )
                  .slice(0, 100),
              )
            }
          >
            Select filtered (max 100)
          </Button>
          <Button onClick={() => setModels([])}>Clear</Button>
          <div className="cyList">
            {files
              .filter((x: string) =>
                x.toLowerCase().includes(query.toLowerCase()),
              )
              .map((x: string) => (
                <label key={x}>
                  <input
                    type="checkbox"
                    disabled={!models.includes(x) && models.length >= 100}
                    checked={models.includes(x)}
                    onChange={() => setModels(toggle(models, x))}
                  />
                  {models.includes(x) ? models.indexOf(x) + 1 + " · " : ""}
                  {x}
                </label>
              ))}
          </div>
          {!files.length && (
            <p>
              Scan D:\MODELS or another folder containing local GGUF weights.
              Selection order sets the queue.
            </p>
          )}
          <div className="cyGrid">
            <div>
              <h3>04　GPU configurations</h3>
              {groups.map((g) => (
                <label key={g.key}>
                  <input
                    type="checkbox"
                    checked={choices.includes(g.key)}
                    onChange={() => setGroups(toggle(choices, g.key))}
                  />
                  {g.label}
                </label>
              ))}
              <label>
                <input
                  type="checkbox"
                  disabled={!canTriple}
                  checked={parallel && canTriple}
                  onChange={() => setParallel(!parallel)}
                />
                Finish with three concurrent benchmarks
              </label>
              <p>
                Requires three distinct models verified separately on three
                individual GPUs. The 4070 keeps 3.5 GiB of display headroom.
              </p>
            </div>
            <div>
              <h3>05　Workload & reports</h3>
              <select
                aria-label="Benchmark build"
                value={chosen?.sha || ""}
                onChange={(ev) => build(ev.target.value)}
              >
                {!chosen && <option>Waiting for llama-bench</option>}
                {builds.map((b) => (
                  <option key={b.path} value={b.sha}>
                    {b.version} · {b.path}
                  </option>
                ))}
              </select>
              <select
                aria-label="Prompt sweep"
                value={level}
                onChange={(ev) => setLevel(+ev.target.value)}
              >
                <option value="2">Quick · 512 / 2K</option>
                <option value="3">Standard · 512 / 2K / 8K</option>
                <option value="4">Extended · 512 / 2K / 8K / 32K</option>
              </select>
              <p>
                128 generation tokens · 3 repeats · 82°C stop · automatic VRAM
                recovery check
              </p>
              {["pdf", "xlsx", "csv", "txt"].map((f) => (
                <Button
                  key={f}
                  aria-pressed={formats.includes(f)}
                  onClick={() => setFormats(toggle(formats, f))}
                >
                  {f.toUpperCase()}
                </Button>
              ))}
            </div>
          </div>
          <Button
            variant="primary"
            disabled={!ready}
            onClick={() =>
              call("cycle", {
                models,
                groups: ids,
                prompts,
                parallelTest: parallel && canTriple,
                formats,
                settings: defaultForm("llama-bench", cards, chosen.sha),
              })
            }
          >
            <Play />
            Start cycle · {models.length * ids.length * level} tests
            {parallel && canTriple ? " + 3 conditional" : ""}
          </Button>
          <Button disabled={!desktop} onClick={() => call("reports")}>
            Open reports
          </Button>
          <p>
            Keep this window open. Stop cancels the queue and saves partial
            results. Close unrelated models before starting.
          </p>
          {last?.summary && (
            <p>
              {last.summary} · {last.count} tests · {last.folder}
            </p>
          )}
          {state.suiteError && <p role="alert">{state.suiteError}</p>}
        </div>
      )}
    </section>
  );
}
