import { Guide, MonitorRail } from "./workspace";
import { Cycle } from "./Cycle";
import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Cpu,
  MemoryStick,
  Gpu,
  LayoutGrid,
  Layers3,
  ChartColumn,
  ScrollText,
  Settings2,
  Wrench,
  RefreshCw,
  Search as Lens,
  SlidersHorizontal,
  Star,
  X,
  ArrowRight,
  ChevronRight,
  Activity,
  Radio,
  Palette,
  FolderOpen,
  Copy,
  List,
  Check,
  Download,
} from "lucide-react";
import {
  apps,
  desktop,
  rpc,
  context,
  Mark,
  Button,
  Pick,
  Search,
  initial,
  runTools,
  native,
  pin,
  byId,
  useCenter,
  type Obj,
  type Tool,
} from "./core";
import { AutoSetup, Dashboard, Installer } from "./setup";
import Monitor from "./monitor";
import Results from "./results";
import Theme from "./theme";
import logo from "./mark.svg";
import "@fontsource-variable/inter/index.css";
import "./style.css";
import { Picker, Selector, styleFor } from "./visual";
import "./visual.css";

if (desktop) {
  const diagnostic = (event: string, err?: unknown) => {
    void rpc("diagnostic", {
      event,
      stack: err instanceof Error ? err.stack?.slice(0, 5000) : "",
    }).catch(() => {});
  };
  diagnostic("Frontend loaded");
  window.addEventListener("error", (e) =>
    diagnostic("Front-end exception", e.error),
  );
  window.addEventListener("unhandledrejection", (e) =>
    diagnostic("Unhandled rejection", e.reason),
  );
}
const tabs = [
  "Benchmarks",
  "Model runtimes",
  "Results",
  "Logs",
  "Install & repair",
  "Settings",
  "Resources",
];
const glyphs = [
  LayoutGrid,
  Layers3,
  ChartColumn,
  ScrollText,
  Wrench,
  Settings2,
  Activity,
];
function Hardware({ sys }: { sys: Obj }) {
  const cards = [
    {
      label: "Processor",
      value: sys.cpu.replace(/(AMD |NVIDIA GeForce | \d+-Core Processor)/g, ""),
      detail: sys.util != null ? sys.util + "% utilization" : "CPU",
      icon: Cpu,
    },
    {
      label: "Memory",
      value: sys.ram ? sys.ram + " GB" : "—",
      detail:
        sys.used != null
          ? sys.used + " GB used"
          : !desktop
            ? "DDR5"
            : "System RAM",
      icon: MemoryStick,
    },
    ...sys.gpus.map((g: Obj, i: number) => ({
      label: "GPU " + (i + 1) + (g.name.includes("4070") ? " · Display" : ""),
      value: g.name.replace("NVIDIA GeForce ", ""),
      detail: [
        g.total ? Math.round(g.total / 1024) + " GB" : "",
        g.width ? "PCIe ×" + g.width : "",
        g.temp != null ? g.temp + "°C" : "",
      ]
        .filter(Boolean)
        .join("  ·  "),
      icon: Gpu,
      tip: [
        g.uuid,
        g.bus,
        g.free != null ? g.free + " MiB free" : "",
        g.util != null ? g.util + "% utilization" : "",
        g.watts != null ? g.watts + " W" : "",
        g.gen ? "Gen " + g.gen : "",
      ]
        .filter(Boolean)
        .join(" • "),
    })),
  ];
  return (
    <div className="glass hardware">
      {cards.map((x: any, i) => (
        <div key={i} title={x.tip}>
          <x.icon size={25} strokeWidth={1.45} />
          <section>
            <small>{x.label}</small>
            <b>{x.value}</b>
            <span>{x.detail}</span>
          </section>
        </div>
      ))}
      {!sys.gpus.length && (
        <div title={sys.warning}>
          <Gpu />
          <section>
            <small>GPU telemetry</small>
            <b>Unavailable</b>
            <span>Check NVIDIA driver</span>
          </section>
        </div>
      )}
    </div>
  );
}
function Settings() {
  const { prefs, save, theme, change, call, state, showVisual } = useCenter();
  return (
    <div className="columns">
      <section className="panel glass">
        <h2>
          <Palette />
          Appearance
        </h2>
        <Button onClick={showVisual}>
          <Palette />
          Visual presets · {styleFor(prefs.visual)[1]}
        </Button>
        <div className="palettes">
          {Object.entries(Theme.presets).map(([id, c]) => (
            <button
              key={id}
              onClick={() => change({ preset: id })}
              aria-pressed={theme.preset === id}
            >
              <i
                style={{
                  background:
                    "linear-gradient(125deg," + c.slice(0, 4).join(",") + ")",
                }}
              >
                {theme.preset === id && <Check />}
              </i>
              {id}
            </button>
          ))}
        </div>
        {Object.entries({
          opacity: ["Glass opacity", 0, 100, "%"],
          blur: ["Backdrop blur", 0, 40, " px"],
          intensity: ["Fog contrast", 0, 100, "%"],
          speed: ["Vortex cycle", 30, 240, " s"],
        }).map(([key, [name, min, max, u]]) => (
          <label key={key}>
            {name}
            <output>
              {theme[key]}
              {u}
            </output>
            <input
              type="range"
              min={min}
              max={max}
              value={theme[key]}
              onChange={(e) => change({ [key]: +e.target.value })}
            />
          </label>
        ))}
        <label className="check">
          <input
            type="checkbox"
            checked={theme.motion}
            onChange={() => change({ motion: !theme.motion })}
          />
          Animate background
        </label>
        <div className="fields">
          <Pick
            label="Slideshow"
            value={theme.rotation}
            options={["off", "sequential", "random"]}
            set={(rotation) => change({ rotation })}
          />
          <label>
            Interval in minutes
            <input
              type="number"
              min="1"
              max="1440"
              value={theme.minutes}
              onChange={(e) => change({ minutes: +e.target.value })}
            />
          </label>
        </div>
        <div className="row">
          <Button
            onClick={() =>
              change({
                preset: Theme.next(
                  theme.preset,
                  theme.rotation === "random" ? "random" : "sequential",
                ),
              })
            }
          >
            Next palette
          </Button>
          <Button onClick={() => change(Theme.defaults)}>
            Reset appearance
          </Button>
        </div>
      </section>
      <section className="panel glass">
        <h2>
          <Activity />
          Measurement settings
        </h2>
        <label className="check">
          <input
            type="checkbox"
            checked={!prefs.animate}
            onChange={() => save({ animate: !prefs.animate })}
          />
          Pause effects during tests
        </label>
        <p>
          Motion and palette rotation also pause when hidden. Your system’s
          reduced motion preference takes priority.
        </p>
        <h3>Local data</h3>
        <p>{state.root || "Preview preferences are saved in this browser."}</p>
        <Button disabled={!desktop} onClick={() => call("folder")}>
          <FolderOpen />
          Open data folder
        </Button>
        <h3>Hardware inventory</h3>
        {state.system.gpus.map((g: Obj) => (
          <div key={g.uuid} className="sub">
            <b>{g.name}</b>
            <p>
              {desktop ? g.uuid : "Target hardware only"}
              <br />
              {[
                g.bus,
                g.driver ? "Driver " + g.driver : "",
                g.free != null ? g.free + " MiB free" : "",
                g.gen
                  ? "PCIe Gen " +
                    g.gen +
                    " ×" +
                    g.width +
                    " (max Gen " +
                    g.maxGen +
                    " ×" +
                    g.maxWidth +
                    ")"
                  : "",
              ]
                .filter(Boolean)
                .join(" · ")}
            </p>
          </div>
        ))}
        {state.system.warning && <p>{state.system.warning}</p>}
      </section>
    </div>
  );
}
function Grid({ runtime }: { runtime: boolean }) {
  const { open, prefs, save, status, state, call } = useCenter();
  const live = state.liveBench || {};
  const [q, setQ] = useState(""),
    [filter, setFilter] = useState("All tools"),
    [layout, setLayout] = useState("grid");
  const fav: string[] = prefs.favorites || [];
  const items = apps
    .filter(
      (a) =>
        a.id !== "API" &&
        a.category === (runtime ? "runtime" : "benchmark") &&
        [a.id, a.name, a.title, a.description]
          .join(" ")
          .toLowerCase()
          .includes(q.toLowerCase()) &&
        (filter === "All tools" ||
          (filter === "Favorites" && fav.includes(a.id)) ||
          status(a.id) === filter),
    )
    .sort((a, b) => Number(fav.includes(b.id)) - Number(fav.includes(a.id)));
  return (
    <>
      {!runtime && (
        <section className="glass liveLaunch">
          <Button
            disabled={live.busy || !desktop}
            onClick={() =>
              call("install", { tool: "llmservebench", reopen: !!live.url })
            }
          >
            {live.busy
              ? "Preparing..."
              : live.url
                ? "Open live dashboard"
                : "Download benchmark"}
          </Button>
          <div>
            <strong>llmservebench</strong>
            <p role="status">
              {live.message ||
                "Watch live progress and charts in your browser. Requires a running OpenAI-compatible model server."}
            </p>
          </div>
          <Button onClick={() => open("llmservebench")}>Advanced CLI</Button>
        </section>
      )}
      <div className="toolbar">
        <h2>
          {runtime ? "Model runtimes" : "Benchmark suite"}
          <em>{items.length}</em>
        </h2>
        <div className="row">
          <div className="search">
            <Lens />
            <Search
              value={q}
              set={setQ}
              placeholder={runtime ? "Search runtimes" : "Search benchmarks"}
            />
          </div>
          <select
            aria-label="Filter tools"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            {[
              "All tools",
              "Favorites",
              "Registered",
              "Needs setup",
              "Manual",
              "Endpoint",
              "Active",
            ].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
          <Button
            title={layout === "grid" ? "List view" : "Grid view"}
            aria-label="Switch view"
            onClick={() => setLayout(layout === "grid" ? "list" : "grid")}
          >
            {layout === "grid" ? <List /> : <LayoutGrid />}
          </Button>
        </div>
      </div>
      <div
        className={"tiles " + layout}
        style={
          layout === "grid" ? { display: "flex", flexWrap: "wrap" } : undefined
        }
      >
        {items.map((a) => (
          <article className="tile glass" key={a.id}>
            <button
              className="face"
              data-help={a.name + " · " + a.description}
              onClick={() =>
                a.id === "llmservebench" && desktop
                  ? call("install", { tool: a.id, reopen: !!live.url })
                  : open(a.id)
              }
            >
              <Mark tool={a} />
              <strong>{a.title}</strong>
              <span className="detail">{a.description}</span>
              <span className="openBadge">
                {a.id === "llmservebench"
                  ? live.url
                    ? "Open live dashboard"
                    : "Download benchmark"
                  : "Set up"}
              </span>
              <span className="status">
                <i data-state={status(a.id)} />
                {status(a.id)}
              </span>
            </button>
            <button
              className={"star " + (fav.includes(a.id) ? "saved" : "")}
              aria-label={"Favorite " + a.title}
              aria-pressed={fav.includes(a.id)}
              onClick={() =>
                save({
                  favorites: fav.includes(a.id)
                    ? fav.filter((x) => x !== a.id)
                    : [...fav, a.id],
                })
              }
            >
              <Star size={14} />
            </button>
          </article>
        ))}
      </div>
      {!items.length && (
        <div className="empty glass">
          <h2>No matching tools</h2>
          <Button
            onClick={() => {
              setFilter("All tools");
              setQ("");
            }}
          >
            Clear filters
          </Button>
        </div>
      )}
      <div className="quick glass">
        <Radio />
        <div>
          <strong>Local endpoint test</strong>
          <span>Measure token speed and latency on a running server.</span>
        </div>
        <Button onClick={() => open("API")}>
          Set up test <ArrowRight />
        </Button>
      </div>
    </>
  );
}
function Logs() {
  const { state, call, notify } = useCenter();
  const [q, set] = useState(""),
    [raw, show] = useState("");
  const events: string[] = state.logs.filter((x: string) =>
    x.toLowerCase().includes(q.toLowerCase()),
  );
  return (
    <section className="panel glass">
      <div className="toolbar">
        <h2>Diagnostics</h2>
        <Button onClick={() => call("logdir")}>
          <FolderOpen />
          Open central logs
        </Button>
        <Search value={q} set={set} placeholder="Filter events" />
        <Button
          onClick={() =>
            navigator.clipboard
              .writeText(events.join("\n"))
              .then(() => notify("Copied events"))
              .catch(() => notify("Clipboard unavailable"))
          }
        >
          <Copy />
          Copy
        </Button>
      </div>
      <p>
        {state.logRoot} · startup.log records desktop startup and WebView2.
        Python failures go to python-stderr.log. Review logs before sharing.
      </p>
      <h3>Application output</h3>
      <select
        aria-label="Select run"
        onChange={async (e) =>
          show(
            e.target.value
              ? (await call("raw", { id: e.target.value })) ||
                  "No output available."
              : "",
          )
        }
      >
        <option value="">Choose a run</option>
        {state.runs.map((r: Obj) => (
          <option key={r.id} value={r.id}>
            {r.tool} · {r.started} · {r.status}
          </option>
        ))}
      </select>
      {raw && <pre>{raw}</pre>}
      <h3>Launcher events</h3>
      {events.map((x, i) => {
        const e = JSON.parse(x);
        return (
          <div key={i} className="log">
            <small>{e.time}</small>
            <b>{e.event}</b>
            {e.detail}
          </div>
        );
      })}
      {!events.length && <p>No events to display.</p>}
    </section>
  );
}
function App() {
  const [state, update] = useState<Obj>({
    system: desktop ? { cpu: "Scanning…", gpus: [] } : initial,
    jobs: [],
    runs: [],
    logs: [],
    builds: {},
  });
  const [picker, setPicker] = useState(false),
    [target, setTarget] = useState<string[] | null>(null);
  const [page, setPage] = useState(0),
    [tool, setTool] = useState(""),
    [draft, setDraft] = useState<Obj>({}),
    [prefs, setPrefs] = useState<Obj>({}),
    [hidden, hide] = useState(document.hidden),
    [toast, notify] = useState(""),
    [ready, setReady] = useState(false),
    [error, fail] = useState(""),
    [refreshing, busy] = useState(false);
  const historyVersion = useRef(""),
    first = useRef(true),
    polling = useRef(false);
  const save = (v: Obj) => setPrefs((p) => ({ ...p, ...v }));
  const style = styleFor(prefs.visual);
  function pick(id: string) {
    const next = styleFor(id);
    if (id !== style[0]) {
      const remembered = { ...prefs.appearanceByLayout, [style[0]]: theme };
      save({
        visual: id,
        appearanceByLayout: remembered,
        theme: remembered[id] || {
          ...theme,
          preset: next[3],
          opacity: next[4],
          intensity: next[5],
        },
      });
      setTarget(null);
    }
    setPicker(false);
  }
  const theme = Theme.normalize(prefs.theme),
    change = (patch: Obj) =>
      save({ theme: Theme.normalize({ ...theme, ...patch }) });
  const frozen =
    hidden || (!prefs.animate && state.jobs.some((j: Obj) => !j.install));
  async function refresh(manual = false) {
    if (polling.current) return;
    polling.current = true;
    try {
      if (manual) busy(true);
      if (desktop) {
        const s = await rpc("state", {
          historyVersion: manual ? "" : historyVersion.current,
        });
        historyVersion.current = s.historyVersion || "";
        update((prev: Obj) => {
          const samples = prev.samples || [],
            t = s.system.sampled;
          return {
            ...s,
            runs: s.runs ?? prev.runs,
            samples:
              t && samples.at(-1)?.elapsed !== t
                ? [
                    ...samples.slice(-89),
                    { elapsed: t, devices: s.system.gpus },
                  ]
                : samples,
          };
        });
        if (s.initial === "history") go(2);
        if (s.initial === "repair") go(4);
        fail("");
        if (first.current) {
          void rpc("diagnostic", { event: "Frontend ready" }).catch(() => {});
          setPrefs(s.prefs);
        }
      } else if (first.current) {
        try {
          setPrefs(JSON.parse(localStorage.getItem("bench-preview") || "{}"));
        } catch {}
      }
      first.current = false;
      setReady(true);
      if (manual)
        notify(
          desktop
            ? "Refreshed local status"
            : "Preview shows your target configuration.",
        );
    } catch (e) {
      fail(String(e));
    } finally {
      polling.current = false;
      busy(false);
    }
  }
  const call = async (op: string, data: Obj = {}) => {
    try {
      const x = await rpc(op, data);
      if (!["raw", "models", "export"].includes(op)) await refresh();
      return x;
    } catch (e) {
      notify(String(e));
      return null;
    }
  };
  useEffect(() => {
    refresh();
    const t = setInterval(() => {
      if (desktop && !document.hidden) refresh();
    }, 2000);
    const f = () => hide(document.hidden);
    document.addEventListener("visibilitychange", f);
    return () => {
      clearInterval(t);
      document.removeEventListener("visibilitychange", f);
    };
  }, []);
  useEffect(() => {
    if (ready) {
      const t = setTimeout(
        () => rpc("prefs", prefs).catch((e) => notify(String(e))),
        200,
      );
      return () => clearTimeout(t);
    }
  }, [prefs, ready]);
  useEffect(() => {
    if (toast) {
      let t = setTimeout(() => notify(""), 5500);
      return () => clearTimeout(t);
    }
  }, [toast]);
  useEffect(() => {
    const root = document.documentElement,
      p = (Theme.presets as Obj)[theme.preset];
    ["a", "b", "c", "d"].forEach((x, i) =>
      root.style.setProperty("--fog-" + x, p[i]),
    );
    for (const [k, v] of Object.entries({
      glass: theme.opacity / 100,
      blur: theme.blur + "px",
      intensity: theme.intensity / 100,
      cycle: theme.speed + "s",
      accent: p[4],
    }))
      root.style.setProperty("--" + k, String(v));
    root.dataset.motion = theme.motion && !frozen ? "on" : "off";
    if (!frozen && theme.rotation !== "off") {
      const t = setTimeout(
        () => change({ preset: Theme.next(theme.preset, theme.rotation) }),
        theme.minutes * 60000,
      );
      return () => clearTimeout(t);
    }
  }, [prefs.theme, frozen]);
  function go(n: number) {
    setTool("");
    setPage(n);
    window.scrollTo(0, 0);
  }
  function open(id: string, v: Obj = {}) {
    if (
      style[0] === "analysis" &&
      target &&
      runTools.includes(id) &&
      !["Ninfer", "llmservebench"].includes(id) &&
      !v.gpus
    ) {
      v = {
        ...v,
        gpus: ["gpu-bench", "nvbandwidth"].includes(id)
          ? target.slice(0, 1)
          : target,
      };
      setTarget(null);
    }
    setDraft(v);
    setPage(byId(id).category === "runtime" ? 1 : 0);
    setTool(id);
    window.scrollTo(0, 0);
  }
  function status(id: string) {
    return state.jobs.some((j: Obj) => j.tool === id)
      ? "Active"
      : state.builds[id]?.length
        ? "Registered"
        : runTools.includes(id) || native.includes(id)
          ? "Needs setup"
          : byId(id).category === "runtime"
            ? "Endpoint"
            : "Manual";
  }
  return (
    <context.Provider
      value={{
        state,
        page,
        prefs,
        save,
        theme,
        change,
        open,
        go,
        call,
        notify,
        status,
        draft,
        target,
        setTarget,
        showVisual: () => setPicker(true),
      }}
    >
      {picker && (
        <Picker
          current={style[0]}
          apply={pick}
          close={() => setPicker(false)}
        />
      )}
      <div className="ambient" data-design={style[0]}>
        <div className="orbit" />
        <div className="fog" />
        <div className="fog second" />
      </div>
      <Guide />
      <div className="benchSpace">
        <main
          data-design={style[0]}
          className={!tool && page < 2 ? "launcher" : ""}
        >
          <header>
            <img src={logo} width="43" alt="" />
            <h1>AI Benchmark Control Center</h1>
            <span className="version">v0.10</span>
            <span className="connection">
              <i data-state={desktop && ready && !error ? "Active" : ""} />
              {desktop
                ? error
                  ? "Disconnected"
                  : ready
                    ? "Local workspace"
                    : "Connecting"
                : "Hardware preview"}
            </span>
            <Button
              className="presetTrigger"
              aria-label="Visual presets"
              title="Visual presets"
              onClick={() => setPicker(true)}
            >
              <Palette />
              <span>Visual presets</span>
            </Button>
            <Button
              data-help="Refresh status"
              aria-label="Refresh status"
              onClick={() => refresh(true)}
            >
              <RefreshCw className={refreshing ? "spin" : ""} />
            </Button>
            <Button
              title="Appearance settings"
              aria-label="Appearance settings"
              onClick={() => go(5)}
            >
              <SlidersHorizontal />
            </Button>
          </header>
          {error && <p className="warn">{error}</p>}
          <Hardware sys={state.system} />
          <nav>
            {tabs.map((label, i) => {
              const Icon = glyphs[i];
              return (
                <button
                  key={label}
                  aria-current={page === i ? "page" : undefined}
                  onClick={() => go(i)}
                >
                  <Icon />
                  {label}
                </button>
              );
            })}
          </nav>
          {style[0] === "analysis" &&
            !tool &&
            page < 2 &&
            state.system.gpus.length > 0 && <Selector />}
          {!tool && page === 0 && <AutoSetup />}
          {!tool && page === 0 && <Cycle />}
          {state.jobs.map((j: Obj) => (
            <div className="job glass" key={j.id}>
              <Activity />
              <b>
                {j.tool}
                {j.count > 1 ? " · " + j.position + "/" + j.count : ""}
              </b>
              {j.count > 1 &&
                j.position ===
                  state.jobs.find((item: Obj) => item.group === j.group)
                    ?.position && (
                  <Button
                    onClick={() => call("cancel", { id: j.id, group: true })}
                  >
                    Stop group
                  </Button>
                )}
              {j.message}
              <Button
                variant="danger"
                onClick={() => call("cancel", { id: j.id })}
              >
                Stop
              </Button>
            </div>
          ))}
          {tool ? (
            <Dashboard key={tool} tool={byId(tool)} />
          ) : page < 2 ? (
            <Grid key={page} runtime={page === 1} />
          ) : page === 2 ? (
            <Results />
          ) : page === 3 ? (
            <Logs />
          ) : page === 4 ? (
            <Installer />
          ) : page === 6 ? (
            <Monitor />
          ) : (
            <Settings />
          )}
          <footer>
            <span>
              {desktop
                ? state.jobs.length
                  ? state.jobs.length + " active"
                  : "Idle"
                : "Interface preview · No live measurements"}
            </span>
            <span>16 benchmarks &nbsp; · &nbsp; 14 runtimes</span>
            <button onClick={() => go(2)}>
              {state.runs.length} runs <ChevronRight size={14} />
            </button>
          </footer>
        </main>
        <MonitorRail sys={state.system} jobs={state.jobs.length} />
      </div>
      {toast && (
        <button role="status" className="toast" onClick={() => notify("")}>
          {toast}
          <X size={16} />
        </button>
      )}
    </context.Provider>
  );
}
createRoot(document.getElementById("root")!).render(
  location.hash === "#monitor" ? (
    <main>
      <Monitor detached />
    </main>
  ) : (
    <App />
  ),
);
