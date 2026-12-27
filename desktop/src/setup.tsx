import { useState } from "react";
import {
  ArrowLeft,
  FolderOpen,
  ExternalLink,
  Download,
  Play,
  Save,
  Trash2,
  ArrowRight,
  Upload,
  RotateCcw,
  HardDrive,
  SlidersHorizontal,
  Activity,
  ShieldCheck,
} from "lucide-react";
import {
  apps,
  desktop,
  Mark,
  Button,
  Pick,
  Search,
  runTools,
  native,
  pin,
  byId,
  useCenter,
  defaultForm,
  type Obj,
  type Tool,
} from "./core";
function Tools({ tool, choose }: { tool: Tool; choose?: (v: string) => void }) {
  const { call, notify, state } = useCenter(),
    id = tool.id,
    spec = pin(id);
  return (
    <div className="row">
      {id === "nvbandwidth" && (
        <Button onClick={() => call("prepare", { tools: ["nvbandwidth"] })}>
          Prepare missing tools
        </Button>
      )}
      {state.discovered?.[id] && !state.builds[id]?.length && (
        <Button
          title={state.discovered[id]}
          onClick={async () => {
            const x = await call("register", {
              tool: id,
              candidate: state.discovered[id],
            });
            if (x) choose?.(x.sha);
          }}
        >
          Review detected build
        </Button>
      )}
      {spec && (
        <Button
          onClick={async () => {
            if (await call("install", { tool: id }))
              notify("Staging verified package. See Logs for details.");
          }}
        >
          <Download />
          {spec.version} ·{" "}
          {Math.ceil(
            spec.assets.reduce((n: number, a: Obj) => n + a.size, 0) / 1e6,
          )}{" "}
          MB
        </Button>
      )}
      {(runTools.includes(id) || native.includes(id)) && (
        <Button
          onClick={async () => {
            const x = await call("register", { tool: id });
            if (x) {
              choose?.(x.sha);
              notify("Build registered");
            }
          }}
        >
          <FolderOpen />
          Locate build
        </Button>
      )}
      {tool.url && (
        <Button variant="ghost" onClick={() => call("link", { tool: id })}>
          Project site
          <ExternalLink />
        </Button>
      )}
    </div>
  );
}
export function AutoSetup() {
  const { call, notify } = useCenter();
  const [expanded, expand] = useState(false);
  const [mode, select] = useState("guided");
  const [busy, setBusy] = useState(false);
  const levels = [
    ["review", "Review only", "Detect installed tools and show setup status. No downloads."],
    ["guided", "Guided setup", "Detect tools and install the pinned llama-bench package if missing."],
    ["automatic", "Automatic tools", "Prepare llama-bench and NVIDIA bandwidth tools. Bandwidth compilation may require CUDA, CMake and Visual Studio."],
  ];
  return <section className="glass panel">
    <div className="toolbar"><div><h2>First-run setup</h2>
      <p>Choose how much setup to automate. No models, drivers or benchmark runs are started.</p></div>
      <Button onClick={() => expand(!expanded)}><ShieldCheck /> Auto setup</Button>
    </div>
    {expanded && <div className="sub">
      {levels.map(([value, title, description]) => <p key={value}>
        <label><input type="radio" name="setup-level" value={value} checked={mode === value}
          onChange={() => select(value)} /> <b>{title}</b> � {description}</label>
      </p>)}
      <Button disabled={busy} onClick={async () => {
        setBusy(true);
        try {
          if (await call("autosetup", { mode })) {
            notify("Setup started. Follow progress in the terminal.");
            expand(false);
          }
        } finally { setBusy(false); }
      }}><Play /> Review and open setup terminal</Button>
    </div>}
  </section>;
}
export function Installer() {
  const { status, open, call, notify } = useCenter(),
    [report, reportSet] = useState<Obj>({}),
    [busy, setBusy] = useState(false),
    [q, set] = useState("");
  return (
    <>
    <AutoSetup />
    <section className="glass panel">
      <div className="toolbar">
        <h2>Install & repair</h2>
        <Search value={q} set={set} />
      </div>
      <p>
        Downloads are verified against pinned SHA-256 checksums and staged side
        by side. Reinstall to repair a package or locate a trusted existing
        build. No model downloads.
      </p>
      <div className="sub">
        <h3>Local diagnostics</h3>
        <p>
          Verify the installed files and history database. A database backup
          includes settings, paths and saved results. The support ZIP includes
          hardware details, build counts and session totals. Both stay in Data /
          exports.
        </p>
        <div className="row">
          {Object.entries({
            health: "Check installation",
            backup: "Back up database",
            support: "Create support ZIP",
          }).map(([op, label]) => (
            <Button
              key={op}
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                try {
                  const result = await call(op);
                  if (result)
                    op === "health" ? reportSet(result) : notify(result);
                } finally {
                  setBusy(false);
                }
              }}
            >
              {label}
            </Button>
          ))}
          <Button variant="ghost" onClick={() => call("folder")}>
            <FolderOpen />
            Open Data
          </Button>
        </div>
        {busy && <p>Working…</p>}
        {Object.entries(report).map(([k, v]) => (
          <p key={k}>
            <b>{k}</b> · {String(v)}
          </p>
        ))}
      </div>
      {apps
        .filter(
          (a) =>
            a.id !== "API" &&
            (a.name + a.title).toLowerCase().includes(q.toLowerCase()),
        )
        .map((a) => (
          <div className="install" key={a.id}>
            <Mark tool={a} />
            <button onClick={() => open(a.id)}>
              {a.name}
              <small>{status(a.id)}</small>
            </button>
            <Tools tool={a} />
          </div>
        ))}
    </section>
    </>
  );
}
export function Dashboard({ tool }: { tool: Tool }) {
  const { state, open, go, draft, save, prefs, status, call, notify } =
    useCenter();
  const id = tool.id,
    gpus: Obj[] = state.system.gpus,
    builds: Obj[] = state.builds[id] || [],
    runtime = tool.category === "runtime",
    client = id === "llmservebench",
    gpu = id === "gpu-bench",
    ollama = id === "Ollama",
    api = id === "API" || client,
    bench = id === "llama-bench",
    nv = id === "nvbandwidth",
    auto = runTools.includes(id) && !client,
    canNative = native.includes(id),
    endpoint =
      runtime ||
      api ||
      id === "LocalLLM" ||
      id === "llmservebench" ||
      id === "GuideLLM",
    llama = bench || ["llama", "QwenEngine", "Ampere", "DFlash"].includes(id),
    kob = id.startsWith("Kobold");
  const defaults = () => defaultForm(id, gpus, builds[0]?.sha);
  const [accessKey, key] = useState("");
  const [s, set] = useState<Obj>({
      ...defaults(),
      ...draft,
      tool: id,
      mixed: false,
    }),
    [filter, setFilter] = useState(""),
    [names, models] = useState<string[]>([]),
    [model, select] = useState(draft.apiModel || ""),
    [tab, setTab] = useState("Setup"),
    [score, setScore] = useState(""),
    [name, setName] = useState(""),
    [pending, wait] = useState(false);
  const patch = (v: Obj) => set((x) => ({ ...x, ...v })),
    presets: Obj = prefs.presets?.[id] || {};
  const choose = (key: string, label: string, options: any[]) => (
    <Pick
      label={label}
      options={options}
      value={s[key]}
      set={(v) => patch({ [key]: v, mixed: false })}
    />
  );
  const field = (
    key: string,
    label: string,
    type = "number",
    placeholder = "",
  ) => (
    <label>
      {label}
      <input
        type={type}
        placeholder={placeholder}
        value={s[key] ?? ""}
        onChange={(e) =>
          patch({
            [key]:
              type === "number"
                ? e.target.value === ""
                  ? ""
                  : Number(e.target.value)
                : e.target.value,
          })
        }
      />
    </label>
  );
  const selected = gpus.filter((g) => s.gpus.includes(g.uuid)),
    mixed =
      s.mode === "Shared" &&
      selected.some((g) => g.name.includes("4070")) &&
      selected.some((g) => g.name.includes("3090"));
  const blocked = api
    ? !s.model ||
      !names.includes(s.model) ||
      (client && !builds.some((b) => b.sha === s.build))
    : auto &&
      (!s.gpus.length ||
        s.gpus.length !== selected.length ||
        !builds.some((b) => b.sha === s.build) ||
        (!nv && !gpu && !ollama && !s.model) ||
        (id === "DFlash" && !s.draftModel) ||
        (gpu && s.mode === "Shared" && s.gpus.length !== 1) ||
        (bench && s.mode === "Independent" && s.series !== "Single") ||
        (mixed && !s.mixed));
  const updatePresets = (del = false) => {
    let group = { ...presets };
    if (del) delete group[name];
    else group[name] = { ...s, mixed: false };
    save({ presets: { ...prefs.presets, [id]: group } });
    notify(del ? "Preset removed" : "Preset saved");
  };
  const begin = async () => {
    wait(true);
    try {
      const a = {
        ...s,
        animate: !!prefs.animate,
        mixed: mixed && s.mixed,
        gpus: api ? [] : s.gpus,
      };
      if (await call("start", { ...a, accessKey })) {
        patch({ mixed: false });
        setTab("Live & history");
        notify("Submitted for validation");
      }
    } finally {
      wait(false);
    }
  };
  const candidates: Obj[] = (state.catalog || []).filter(
    (f: Obj) =>
      f.kind ===
        (id === "Ninfer"
          ? "NINFER"
          : id === "ExLlamaV3"
            ? "EXL3 candidate"
            : "GGUF") && f.path.toLowerCase().includes(filter.toLowerCase()),
  );
  const rows = state.runs.filter((r: Obj) => r.tool === id);
  const localAPI = (
    <>
      <h3>{api ? "Server connection" : "Connect to a running server"}</h3>
      <p>
        Local OpenAI-compatible API. External placement stays unverified.
        Starting a test sends a synthetic prompt to the selected server.
      </p>
      {!client && (
        <details>
          <summary>Optional local API key</summary>
          <label>
            Used for this dashboard only. Re-enter after changing tools.
            <input
              type="password"
              value={accessKey}
              autoComplete="off"
              onChange={(e) => {
                key(e.target.value);
                models([]);
              }}
            />
          </label>
        </details>
      )}
      <div className="fields">
        <label>
          127.0.0.1 · Port
          <input
            type="number"
            value={s.port}
            onChange={(e) => {
              models([]);
              key("");
              patch({ port: +e.target.value });
            }}
          />
        </label>
        <Button
          onClick={async () => {
            models([]);
            const xs = await call("models", { port: s.port, accessKey });
            if (xs) {
              models(xs);
              const m = xs.includes(api ? s.model : model)
                ? api
                  ? s.model
                  : model
                : xs[0] || "";
              select(m);
              if (api) patch({ model: m });
              notify(xs.length + " models advertised");
            }
          }}
        >
          Check connection
        </Button>
      </div>
      <Pick
        label="Advertised model"
        options={[{ value: "", label: "Check connection first" }, ...names]}
        value={api ? s.model : model}
        set={(v) => {
          select(v);
          if (api) patch({ model: v });
        }}
      />
      {(!api || client) && (
        <Button
          disabled={!names.includes(client ? s.model : model)}
          onClick={() =>
            open("API", {
              port: s.port,
              model: client ? s.model : model,
              provider: id,
              providerBuild: s.build,
              origin: { ...s, mixed: false },
            })
          }
        >
          Send to benchmark
          <ArrowRight />
        </Button>
      )}
    </>
  );
  return (
    <>
      <div className="toolbar">
        <Button onClick={() => go(runtime ? 1 : 0)}>
          <ArrowLeft />
          Back
        </Button>
        <h2>{tool.name}</h2>
        <span className="status">
          <i data-state={status(id)} />
          {id === "API" ? "Built in" : status(id)}
        </span>
      </div>
      <div className="columns">
        <section className="panel glass">
          <div className="row segments">
            {[
              "Setup",
              ...(auto || api ? ["Advanced"] : []),
              "Live & history",
              "Diagnostics",
            ].map((x) => (
              <Button
                key={x}
                aria-pressed={x === tab}
                onClick={() => setTab(x)}
              >
                {x}
              </Button>
            ))}
          </div>
          {tab === "Setup" && (
            <>
              {api && localAPI}
              {(auto || client || canNative) && (
                <>
                  <h3>Application build</h3>
                  {choose("build", "Registered executable", [
                    { value: "", label: "Select a trusted build" },
                    ...builds.map((b) => ({
                      label: b.version + " · " + b.path,
                      value: b.sha,
                    })),
                  ])}
                  <Tools tool={tool} choose={(build) => patch({ build })} />
                  {canNative && (
                    <>
                      <Button
                        disabled={!s.build}
                        onClick={() =>
                          call("native", { tool: id, build: s.build })
                        }
                      >
                        <ExternalLink />
                        Open native GUI
                      </Button>
                      <p>
                        Manual operation uses the vendor’s GPU settings. No
                        automatic placement checks or scores.
                      </p>
                    </>
                  )}
                </>
              )}
              {!api && !auto && !canNative && <Tools tool={tool} />}
              {!api && !auto && (
                <>
                  <h3>{runtime ? "Existing server" : "Manual workflow"}</h3>
                  <p>
                    {runtime
                      ? "Connect to an existing service. Automatic process control is unavailable for this provider."
                      : "Direct automation for this edition has not been qualified. Use the vendor tool separately, then import a CSV or JSON record. Imported data stays unverified."}
                  </p>
                </>
              )}
              {ollama && (
                <p>
                  Starts a local Ollama server on the port below. Use a free
                  port or connect to your existing server. Select an installed
                  model after checking the connection. The managed server
                  disables cloud access and uses D:\MODELS\Ollama when present.
                </p>
              )}
              {client && (
                <p>
                  Select a trusted llmservebench.exe. For authenticated servers
                  use the built-in Endpoint test.
                </p>
              )}
              {gpu && (
                <>
                  <p className="warn">
                    Supervised load test · FP32, BF16, FP16 and memory. Select
                    one GPU per process. Sweep tests each card in order.
                  </p>
                  {field("stressSeconds", "Minimum seconds per phase (1–180)")}
                </>
              )}
              {auto && !nv && !gpu && !ollama && (
                <>
                  <h3>
                    {id === "ExLlamaV3"
                      ? "EXL3 directory"
                      : id === "Ninfer"
                        ? "NInfer artifact"
                        : "GGUF model"}
                  </h3>
                  <div className="row">
                    <input
                      aria-label="Selected model"
                      readOnly
                      placeholder="D:\MODELS"
                      value={s.model}
                    />
                    <Button
                      onClick={async () => {
                        let v = await call("model", { tool: id });
                        if (v) patch({ model: v });
                      }}
                    >
                      <FolderOpen />
                      Browse
                    </Button>
                  </div>
                  <div className="row">
                    <Button
                      onClick={async () => {
                        let msg = await call("scan");
                        if (msg) {
                          notify(msg);
                          setFilter("");
                        }
                      }}
                    >
                      <FolderOpen />
                      Scan model folder
                    </Button>
                    {!!state.catalog?.length && (
                      <Search
                        value={filter}
                        set={setFilter}
                        placeholder="Find a local model"
                      />
                    )}
                  </div>
                  {!!state.catalog?.length && (
                    <Pick
                      label={"Local candidates · " + candidates.length}
                      value={s.model}
                      set={(v) => patch({ model: v })}
                      options={[
                        { label: "Choose a scanned model", value: "" },
                        ...candidates.map((x) => ({
                          label: x.path,
                          value: x.path,
                        })),
                      ]}
                    />
                  )}
                </>
              )}
              {id === "DFlash" && (
                <>
                  <h3>Draft model</h3>
                  <div className="fields">
                    <label>
                      Matching draft GGUF
                      <input
                        readOnly
                        value={s.draftModel}
                        placeholder="Choose a separate draft model"
                      />
                    </label>
                    <Button
                      onClick={async () => {
                        let v = await call("model", { tool: id });
                        if (v) patch({ draftModel: v });
                      }}
                    >
                      <FolderOpen />
                      Browse draft
                    </Button>
                    {choose("spec", "Method", [
                      "draft-dflash",
                      "draft-dflash2",
                    ])}
                    {field("draftTokens", "Maximum draft tokens")}
                  </div>
                </>
              )}
              {auto && (
                <>
                  <h3>Compute devices</h3>
                  <p>
                    Selected in CUDA order. Click a card to add or remove it.
                  </p>
                  {gpus.map((g, i) => {
                    const idx = s.gpus.indexOf(g.uuid),
                      dis = id === "Ninfer" && !g.name.endsWith("3090");
                    return (
                      <button
                        disabled={dis}
                        className="device"
                        aria-pressed={idx >= 0}
                        key={g.uuid}
                        onClick={() =>
                          patch({
                            gpus:
                              idx >= 0
                                ? s.gpus.filter((x: string) => x !== g.uuid)
                                : id === "Ninfer"
                                  ? [g.uuid]
                                  : [...s.gpus, g.uuid],
                            mixed: false,
                          })
                        }
                      >
                        <span>{idx >= 0 ? idx + 1 : "–"}</span>
                        <section>
                          <b>
                            {g.name.replace("NVIDIA GeForce ", "")} · GPU{" "}
                            {i + 1}
                          </b>
                          <small>{desktop ? g.uuid : "Preview only"}</small>
                        </section>
                        <small>
                          {g.free != null
                            ? Math.round(g.free / 102.4) / 10 + " GiB free"
                            : "PCIe ×" + (g.width || "—")}
                        </small>
                      </button>
                    );
                  })}
                  {!gpus.length && (
                    <p className="warn">
                      No NVIDIA inventory. Check the driver before launching.
                    </p>
                  )}
                  {(bench || nv || gpu) &&
                    choose("mode", "Execution", [
                      "Shared",
                      "Sweep",
                      "Independent",
                    ])}
                  {s.mode !== "Shared" && (
                    <p>
                      {s.mode === "Sweep"
                        ? "One card at a time, in selection order."
                        : "One separate process per selected GPU at the same time."}
                    </p>
                  )}
                  {mixed && (
                    <label className="warn check">
                      <input
                        type="checkbox"
                        checked={s.mixed}
                        onChange={() => patch({ mixed: !s.mixed })}
                      />
                      Allow shared use of the display GPU this time. PCIe ×1 can
                      limit speed and reduce desktop VRAM. Windows will ask
                      again.
                    </label>
                  )}
                </>
              )}
              {nv &&
                choose("test", "Memory transfer", [
                  "host_to_device_memcpy_ce",
                  "device_to_host_memcpy_ce",
                  "device_to_device_memcpy_read_ce",
                ])}
              {(bench || api) && (
                <>
                  <h3>Workload</h3>
                  <div className="row">
                    {["Quick", "Standard", "Thorough"].map((x, i) => (
                      <Button
                        key={x}
                        aria-pressed={s.preset === x}
                        onClick={() =>
                          patch({
                            preset: x,
                            prompt: api
                              ? [32, 128, 512][i]
                              : [512, 2048, 8192][i],
                            generation: 128,
                            repeats: [1, 3, 5][i],
                          })
                        }
                      >
                        {x}
                      </Button>
                    ))}
                  </div>
                </>
              )}
              {(bench || api) && (
                <>
                  {choose(
                    "series",
                    "Run sequence",
                    api
                      ? ["Single", "Prompt sweep", "Concurrency sweep"]
                      : ["Single", "Prompt sweep"],
                  )}
                  {s.series === "Prompt sweep" && (
                    <p>
                      Queues lengths 512, 2048 and 8192 in order, overriding the
                      prompt field.{" "}
                      {id === "API"
                        ? "Lengths count repeated text blocks."
                        : "Lengths count tokens."}{" "}
                      Choose a sufficient context window. Use Shared or Sweep.
                    </p>
                  )}
                  {s.series === "Concurrency sweep" && (
                    <p>
                      Queues 1, 2, 4 and 8 simultaneous requests in separate
                      runs, overriding concurrency.
                    </p>
                  )}
                </>
              )}
              {(auto || api) && (
                <div className="fields">
                  {(bench || api) && (
                    <>
                      {field(
                        "prompt",
                        id === "API" ? "Prompt blocks (1234)" : "Prompt tokens",
                      )}
                      {field("generation", "Output tokens")}
                    </>
                  )}
                  {(bench || nv || api) && field("repeats", "Repeats")}
                  {nv && field("buffer", "Buffer in MiB")}
                  {runtime && field("context", "Context limit")}
                  {(llama || kob) && field("layers", "GPU layers")}
                  {(api || (runtime && !kob && id !== "ExLlamaV3")) &&
                    field("parallel", "Concurrency")}
                </div>
              )}
              {endpoint && !api && localAPI}
              {!runtime && id !== "API" && (
                <>
                  <h3>External results</h3>
                  {id === "HWiNFO" && (
                    <p>
                      Import a sensor CSV with English headings to collect peak
                      GPU temperature, allocated memory, power and utilization.
                    </p>
                  )}
                  <details>
                    <summary>Record a score manually</summary>
                    <p>
                      Enter the measurement and describe its units and test in
                      Notes. This record stays unverified.
                    </p>
                    <div className="fields">
                      <label>
                        Score
                        <input
                          type="number"
                          min="0"
                          value={score}
                          onChange={(e) => setScore(e.target.value)}
                        />
                      </label>
                      {field("experiment", "Experiment", "text")}
                      {choose("phase", "Phase", ["Diagnostic", "PRE", "POST"])}
                      {field("notes", "Notes", "text")}
                    </div>
                    <Button
                      disabled={!score || Number(score) < 0}
                      onClick={async () => {
                        const msg = await call("manual", {
                          tool: id,
                          score: Number(score),
                          notes: s.notes,
                          phase: s.phase,
                          experiment: s.experiment,
                        });
                        if (msg) {
                          notify(msg);
                          setScore("");
                        }
                      }}
                    >
                      Save score
                    </Button>
                  </details>
                </>
              )}
              {!runtime && id !== "API" && (
                <Button
                  onClick={async () => {
                    let msg = await call("import", { tool: id });
                    if (msg) notify(msg);
                  }}
                >
                  <Upload />
                  Import results
                </Button>
              )}
            </>
          )}
          {tab === "Advanced" && (
            <>
              <h3>Execution settings</h3>
              <div className="fields">
                {(llama || kob) && field("batch", "Batch size")}
                {llama && (
                  <>
                    {field("ubatch", "Microbatch")}
                    {field("threads", "CPU threads")}
                    {choose("flash", "Flash attention", ["auto", "on", "off"])}
                    {choose("kv", "KV precision", [
                      "default",
                      "f16",
                      "q8_0",
                      "q4_0",
                    ])}
                  </>
                )}
                {id === "Ninfer" && (
                  <>
                    {choose("spec", "Speculative decoding", [
                      "none",
                      "mtp",
                      "dflash",
                      "dflash2",
                    ])}
                    {s.spec !== "none" && field("draftTokens", "Draft tokens")}
                    {choose("kv", "KV type", [
                      "default",
                      "bf16",
                      "int8",
                      "fp8",
                      "rk8v4",
                      "rk4v4",
                      "nvfp4",
                      "k8v4",
                    ])}
                  </>
                )}
                {(ollama || kob) &&
                  choose("kv", "KV precision", [
                    "default",
                    "f16",
                    "q8_0",
                    "q4_0",
                  ])}
                {ollama &&
                  choose("flash", "Flash attention", ["auto", "on", "off"])}
                {llama && !bench && id !== "DFlash" && (
                  <>
                    {choose("spec", "Speculative decoding", [
                      "none",
                      "draft-mtp",
                    ])}
                    {s.spec !== "none" &&
                      field("draftTokens", "Maximum draft tokens")}
                  </>
                )}
                {(llama || kob || id === "ExLlamaV3") &&
                  choose("split", "Multi-GPU split", ["layer", "tensor"])}
                {(llama || kob) &&
                  field("ratio", "GPU proportions", "text", "Equal · e.g. 3:1")}
                {auto && (
                  <>
                    {field("temperature", "Stop at °C")}
                    {field("powerStop", "Stop at watts per card (0 = off)")}
                    {field("reserve", "4070 reserve in MiB")}
                  </>
                )}
                {field("timeout", "Timeout in minutes")}
                {(bench || nv) && (
                  <>
                    {field("duration", "Repeat for minutes (0 = once)")}
                    {field("cooldown", "Cooldown in seconds")}
                  </>
                )}
              </div>
              <p>
                Shared ratios follow your GPU selection order. Unsupported flags
                stop the run. Legacy row mode is disabled. Power limits remain
                unchanged.
              </p>
              <h3>Effective request</h3>
              <pre>{JSON.stringify(s, null, 2)}</pre>
            </>
          )}
          {tab === "Live & history" && (
            <>
              <h3>Recent sessions</h3>
              {!rows.length && <p>No sessions for this tool yet.</p>}
              {rows.slice(0, 8).map((r: Obj) => (
                <div className="sub" key={r.id}>
                  <b>
                    {r.status} · {r.started}
                  </b>
                  <p>{r.message}</p>
                </div>
              ))}
              <Button onClick={() => go(2)}>
                All results
                <ArrowRight />
              </Button>
            </>
          )}
          {tab === "Diagnostics" && (
            <>
              <h3>Support details</h3>
              <p>{tool.description}</p>
              <pre>
                {JSON.stringify(
                  {
                    build: builds.find((b) => b.sha === s.build),
                    pin: pin(id),
                    devices: selected,
                    last: rows[0],
                  },
                  null,
                  2,
                )}
              </pre>
              <Button onClick={() => go(3)}>Open logs</Button>
            </>
          )}
        </section>
        <aside className="panel glass">
          <div className="row">
            <Mark tool={tool} />
            <h2>{tool.title}</h2>
          </div>
          {"dashboardNotes" in tool && <p>{String(tool.dashboardNotes)}</p>}
          {id === "ExLlamaV3" && (
            <p>
              Requires a trusted TabbyAPI checkout with .venv, EXL3 support and
              a compatible local model list. Expert mode is unavailable.
            </p>
          )}
          {id === "DFlash" && (
            <p>
              Choose a matching target and draft. Launch requires a server that
              lists the requested method. Model compatibility is checked by the
              server.
            </p>
          )}
          {auto || api ? (
            <>
              {choose("phase", "Test phase", ["Diagnostic", "PRE", "POST"])}
              {field("experiment", "Experiment", "text", "e.g. Driver update")}
              {field("notes", "Notes", "text", "What changed?")}
              <Button
                variant="primary"
                className="w-full"
                disabled={blocked || pending || !desktop}
                onClick={begin}
              >
                <Play />
                {runtime ? "Start server" : "Run benchmark"}
              </Button>
              <p>
                {!desktop
                  ? "Run controls require the Windows application."
                  : blocked
                    ? client && !s.build
                      ? "Locate a trusted llmservebench.exe first."
                      : api
                        ? "Check the connection and select a model."
                        : "Select a registered build, any required model and available devices. Confirm any mixed selection."
                    : runtime
                      ? "The server stops when you close the app."
                      : "Review the settings before starting."}
              </p>
              <h3>Saved presets</h3>
              <Pick
                label="Load preset"
                options={[
                  { value: "", label: "Choose a preset" },
                  ...Object.keys(presets),
                ]}
                value={Object.hasOwn(presets, name) ? name : ""}
                set={(v) => {
                  setName(v);
                  if (v) {
                    set({ ...defaults(), ...presets[v], mixed: false });
                    key("");
                    models([]);
                  }
                }}
              />
              <input
                aria-label="Preset name"
                value={name}
                maxLength={64}
                placeholder="Name your preset"
                onChange={(e) => setName(e.target.value)}
              />
              <div className="row">
                <Button disabled={!name.trim()} onClick={() => updatePresets()}>
                  <Save />
                  {Object.hasOwn(presets, name) ? "Update" : "Save"}
                </Button>
                <Button
                  disabled={!Object.hasOwn(presets, name)}
                  onClick={() => updatePresets(true)}
                >
                  <Trash2 />
                  Delete
                </Button>
                <Button
                  onClick={() => {
                    set(defaults());
                    setName("");
                    key("");
                    models([]);
                  }}
                >
                  <RotateCcw />
                  Reset
                </Button>
              </div>
            </>
          ) : (
            <p>
              {tool.description} ·{" "}
              {runtime ? "Endpoint connection only" : "Manual results only"}
            </p>
          )}
        </aside>
      </div>
    </>
  );
}
