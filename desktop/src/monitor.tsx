import { useState, useEffect } from "react";
import {
  LineChart,
  Line,
  CartesianGrid,
  XAxis,
  YAxis,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import { desktop, Button, Obj, useCenter, rpc } from "./core";
import { Activity, Pause, Play } from "lucide-react";

const colors = ["#c8a4ff", "#74ddcb", "#ffab86"];
const measures = [
  ["util", "GPU utilization", "%"],
  ["watts", "Board power", "W"],
  ["used", "VRAM in use", "GiB"],
  ["temp", "Temperature", "°C"],
];
function read(g: Obj, k: string) {
  const n = g[k];
  return n == null
    ? null
    : k === "used"
      ? Math.round((n / 1024) * 100) / 100
      : n;
}
function sum(cards: Obj[], key: string) {
  return cards.length && cards.every((g) => g[key] != null)
    ? (
        cards.reduce((v, g) => v + g[key], 0) / (key === "watts" ? 1 : 1024)
      ).toFixed(1)
    : "—";
}

export function Charts({
  samples,
  cards,
  live = false,
}: {
  samples: Obj[];
  cards: Obj[];
  live?: boolean;
}) {
  const [hidden, hide] = useState<string[]>([]);
  return (
    <>
      <div className="row">
        {cards.map((g, i) => (
          <Button
            key={g.uuid}
            aria-pressed={!hidden.includes(g.uuid)}
            onClick={() =>
              hide(
                hidden.includes(g.uuid)
                  ? hidden.filter((id) => id !== g.uuid)
                  : [...hidden, g.uuid],
              )
            }
          >
            <i className="gpuKey" style={{ background: colors[i % 3] }} />
            {g.label || g.name.replace("NVIDIA GeForce ", "")} · GPU {i + 1}
          </Button>
        ))}
      </div>
      <div className="chartGrid">
        {measures.map(([k, title, unit]) => {
          const series = samples.map((s) => {
            const row: Obj = {
              label: live
                ? new Date(s.elapsed * 1000).toLocaleTimeString()
                : s.elapsed.toFixed(1) + "s",
            };
            for (const g of s.devices) row[g.uuid] = read(g, k);
            return row;
          });
          return (
            <section className="sub" key={k}>
              <h3>
                {title} · {unit}
              </h3>
              <ResponsiveContainer width="100%" height={170}>
                <LineChart
                  data={series}
                  margin={{ left: -18, top: 12, right: 14, bottom: 0 }}
                >
                  <CartesianGrid stroke="#ffffff12" vertical={false} />
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 10, fill: "#b5b2c7" }}
                    minTickGap={30}
                  />
                  <YAxis
                    domain={k === "util" ? [0, 100] : [0, "auto"]}
                    tick={{ fontSize: 11, fill: "#b5b2c7" }}
                  />
                  <Tooltip
                    contentStyle={{
                      background: "#13121e",
                      border: "1px solid #ffffff30",
                      borderRadius: "8px",
                    }}
                  />
                  {cards.map((g, i) => (
                    <Line
                      hide={hidden.includes(g.uuid)}
                      key={g.uuid}
                      dataKey={g.uuid}
                      name={"GPU " + (i + 1)}
                      stroke={colors[i % 3]}
                      strokeWidth={2}
                      isAnimationActive={false}
                      dot={samples.length === 1}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
              <div className="row">
                {cards.map(
                  (g, i) =>
                    !hidden.includes(g.uuid) && (
                      <span style={{ color: colors[i % 3] }} key={g.uuid}>
                        GPU {i + 1} · {read(g, k) ?? "—"} {unit}
                      </span>
                    ),
                )}
              </div>
            </section>
          );
        })}
      </div>
    </>
  );
}
const defaults = {
  interval: 2,
  cpu: 95,
  ram: 90,
  temp: 82,
  vram: 95,
  logging: true,
  sensors: false,
  servers: false,
};
function fmt(v: any, unit = "", digits = 1) {
  return typeof v === "number" && Number.isFinite(v)
    ? v.toFixed(digits) + unit
    : "—";
}
function Grid({ heads, rows }: { heads: string[]; rows: any[][] }) {
  return (
    <div className="sheet resourceSheet">
      <table>
        <thead>
          <tr>
            {heads.map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((v, j) => (
                <td key={j}>{v ?? "—"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function Spark({
  series,
  title,
  keys,
  unit,
}: {
  series: Obj[];
  title: string;
  keys: string[][];
  unit: string;
}) {
  const rows = series.map((s) => ({
    ...s.values,
    label: new Date(s.elapsed * 1000).toLocaleTimeString(),
  }));
  return (
    <section className="sub">
      <h3>{title}</h3>
      <ResponsiveContainer width="100%" height={145}>
        <LineChart data={rows} margin={{ left: -18, right: 10, top: 8 }}>
          <CartesianGrid vertical={false} stroke="#ffffff10" />
          <XAxis
            dataKey="label"
            tick={{ fontSize: 10, fill: "#adaabf" }}
            minTickGap={30}
          />
          <YAxis
            tick={{ fontSize: 10, fill: "#adaabf" }}
            domain={unit === "%" ? [0, 100] : [0, "auto"]}
          />
          <Tooltip
            contentStyle={{
              background: "#151422",
              border: "1px solid #ffffff22",
            }}
          />
          {keys.map(([k, name], i) => (
            <Line
              key={k}
              dataKey={k}
              name={name}
              isAnimationActive={false}
              stroke={colors[i]}
              strokeWidth={2}
              dot={rows.length < 2}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
      <div className="row">
        {keys.map(([k, name], i) => (
          <span key={k} style={{ color: colors[i] }}>
            {name} · {fmt(rows.at(-1)?.[k], unit)}
          </span>
        ))}
      </div>
    </section>
  );
}
export default function Monitor({ detached = false }: { detached?: boolean }) {
  const { state } = useCenter();
  const [live, set] = useState<Obj>({}),
    [snapshot, freeze] = useState<Obj | null>(null),
    [range, zoom] = useState(300),
    [msg, say] = useState(""),
    [config, edit] = useState<Obj | null>(null),
    [filter, search] = useState(""),
    [sort, order] = useState("cpu"),
    [tab, select] = useState("Overview");
  useEffect(() => {
    if (!desktop) return;
    let stop = false,
      t: any;
    async function poll() {
      let delay = 2;
      try {
        const data = await rpc("snapshot", { seconds: range });
        if (data && !stop) {
          set(data);
          delay = data.settings?.interval || 2;
        }
      } catch (e) {
        if (!stop) say(String(e));
      }
      if (!stop) t = setTimeout(poll, delay * 1000);
    }
    poll();
    return () => {
      stop = true;
      clearTimeout(t);
    };
  }, [range]);
  const data = snapshot || live,
    sys = state?.system || {},
    all: Obj[] = data.devices || sys.gpus || [],
    samples: Obj[] = data.history || state?.samples || [],
    v = data.values || {},
    cfg = config || live.settings || defaults;
  const procs: Obj[] = (data.processes || [])
    .filter((p: Obj) =>
      (p.name + " " + p.pid).toLowerCase().includes(filter.toLowerCase()),
    )
    .sort((a: Obj, b: Obj) =>
      sort === "gpu"
        ? b.gpu.length - a.gpu.length
        : (b[sort] ?? -1) - (a[sort] ?? -1),
    );
  const threads = Object.keys(v).filter((k) => k.startsWith("cpu:thread:"));
  const volumes = Object.keys(v).filter(
    (k) => k.startsWith("disk:volume:") && k.endsWith(":free"),
  );
  const disks = Object.keys(v).filter(
    (k) => k.startsWith("disk:physical:") && k.endsWith(":read"),
  );
  const invoke = async (op: string, args: Obj = {}) => {
    try {
      return await rpc(op, args);
    } catch (e) {
      say(String(e));
    }
  };
  return (
    <section className="panel glass resources">
      <div className="toolbar">
        <h2>
          <Activity size={20} /> Resource monitor
        </h2>
        <select
          aria-label="History window"
          value={range}
          disabled={!!snapshot}
          onChange={(e) => zoom(+e.target.value)}
        >
          {[60, 300, 900, 3600].map((n) => (
            <option key={n} value={n}>
              Last {n / 60} min
            </option>
          ))}
        </select>
        <Button
          disabled={!desktop}
          onClick={() =>
            freeze(
              snapshot ? null : { ...live, devices: all, history: samples },
            )
          }
        >
          {snapshot ? (
            <>
              <Play />
              Resume
            </>
          ) : (
            <>
              <Pause />
              Freeze view
            </>
          )}
        </Button>
        {!detached && (
          <Button disabled={!desktop} onClick={() => invoke("detach")}>
            Pop out ↗
          </Button>
        )}
      </div>
      <p>
        {desktop
          ? (snapshot ? "Frozen" : "Live") +
            " · " +
            (data.elapsed
              ? new Date(data.elapsed * 1000).toLocaleTimeString()
              : "Waiting for first sample") +
            " · " +
            (live.settings?.interval || 2) +
            " s target · " +
            (live.settings?.logging === false ? "Logging off" : "Logging on")
          : "Design preview · hardware readings require Windows"}
      </p>
      {msg && (
        <button className="warn" onClick={() => say("")}>
          {msg} ×
        </button>
      )}
      {[...(data.alerts || []), ...(data.notes || []), sys.warning]
        .filter(Boolean)
        .map((x, i) => (
          <p className="warn" key={i}>
            {String(x)}
          </p>
        ))}
      <div className="row segments">
        {[
          "Overview",
          "CPU & storage",
          "GPU sensors",
          "Processes",
          "AI servers",
          "Preferences",
        ].map((t) => (
          <Button key={t} aria-pressed={tab === t} onClick={() => select(t)}>
            {t}
          </Button>
        ))}
      </div>
      {tab === "Overview" && (
        <>
          <div className="resTotals">
            {[
              {
                title: "3090 compute cards",
                group: all.filter((g) => g.name.endsWith("RTX 3090")),
              },
              {
                title: "4070 display",
                group: all.filter((g) => g.name.endsWith("RTX 4070")),
              },
              { title: "All GPUs", group: all },
            ].map(({ title, group }) => (
              <div key={title} className="sub">
                <small>{title}</small>
                <h2>
                  {sum(group, "used")} / {sum(group, "total")} GiB
                </h2>
                <p>
                  {sum(group, "free")} GiB free · {sum(group, "watts")} W
                </p>
              </div>
            ))}
          </div>
          <div className="resSparks">
            <Spark
              series={samples}
              title="Host utilization"
              unit="%"
              keys={[
                ["cpu:total", "CPU"],
                ["ram:used_pct", "RAM"],
              ]}
            />
            <Spark
              series={samples}
              title="Network · all adapters"
              unit=" MiB/s"
              keys={[
                ["rx", "Down"],
                ["tx", "Up"],
              ]}
            />
            <Spark
              series={samples}
              title="Disk throughput"
              unit=" MiB/s"
              keys={[
                ["disk:total:read", "Read"],
                ["disk:total:write", "Write"],
              ]}
            />
            <Spark
              series={samples}
              title="Processor clock"
              unit=" GHz"
              keys={[["cpu:clock", "System clock"]]}
            />
          </div>
          <Charts samples={samples} cards={all} live />
        </>
      )}
      {tab === "CPU & storage" && (
        <>
          <h3>
            {data.cpu || sys.cpu} · {fmt(v["cpu:clock"], " GHz", 2)} ·{" "}
            {fmt(v["cpu:temp"], " °C")}
          </h3>
          <p>
            RAM · {fmt(v["ram:used"])} / {fmt(v["ram:total"], " GiB")} ·{" "}
            {fmt(v["ram:available"], " GiB")} available
          </p>
          <h3>Logical processors</h3>
          <div className="threadGrid">
            {threads.map((k) => (
              <div key={k}>
                <small>CPU {k.split(":")[2]}</small> {fmt(v[k], "%", 0)}
                <progress max={100} value={v[k] ?? 0} />
              </div>
            ))}
          </div>
          <h3>Volume capacity</h3>
          <Grid
            heads={["Volume", "Free", "Used", "Total"]}
            rows={volumes.map((k) => [
              k.split(":")[2],
              ...["free", "used", "total"].map((f) =>
                fmt(v[k.slice(0, -4) + f], " GiB"),
              ),
            ])}
          />
          <h3>Physical drives</h3>
          <Grid
            heads={["Disk", "Read", "Write"]}
            rows={disks.map((k) => [
              k.split(":")[2],
              fmt(v[k], " MiB/s"),
              fmt(v[k.slice(0, -4) + "write"], " MiB/s"),
            ])}
          />
          <p>
            Enable Libre Hardware Monitor in Preferences for supported
            temperature readings.
          </p>
        </>
      )}
      {tab === "GPU sensors" && (
        <>
          {all.map((g) => (
            <section className="sub" key={g.uuid}>
              <h3>{g.label || g.name}</h3>
              <p>
                {g.uuid} · Driver {g.driver} · Gen {g.gen} ×{g.width}
              </p>
              <Grid
                heads={[
                  "Core",
                  "Memory",
                  "Fan",
                  "GPU",
                  "Junction",
                  "Hotspot",
                  "Thermal throttle",
                ]}
                rows={[
                  [
                    fmt(g.clock, " MHz", 0),
                    fmt(g.memclock, " MHz", 0),
                    fmt(g.fan, "%"),
                    fmt(g.temp, " °C"),
                    fmt(g.junction, " °C"),
                    fmt(g.hotspot, " °C"),
                    g.thermal == null ? "—" : g.thermal ? "Active" : "No",
                  ],
                ]}
              />
              <p>
                PCIe receive {fmt(g.pcieRx, " MiB/s")} · transmit{" "}
                {fmt(g.pcieTx, " MiB/s")}
              </p>
            </section>
          ))}
          <p>
            Missing readings are shown as —. Temperature readings without a
            unique device match are omitted.
          </p>
        </>
      )}
      {tab === "Processes" && (
        <>
          <div className="toolbar">
            <input
              type="search"
              value={filter}
              placeholder="Process or PID"
              onChange={(e) => search(e.target.value)}
            />
            <select
              aria-label="Sort process list"
              value={sort}
              onChange={(e) => order(e.target.value)}
            >
              <option value="cpu">Highest CPU</option>
              <option value="rss">Highest RAM</option>
              <option value="gpu">GPU processes first</option>
            </select>
          </div>
          <Grid
            heads={[
              "Process",
              "PID",
              "CPU",
              "Working set",
              "Private",
              "Compute GPU · VRAM",
            ]}
            rows={procs.map((p) => [
              p.name,
              p.pid,
              fmt(p.cpu, "%"),
              fmt(p.rss, " MiB"),
              fmt(p.private, " MiB"),
              p.gpu
                .map((g: Obj) => g.label + " · " + fmt(g.used, " MiB"))
                .join(", ") || "—",
            ])}
          />
          <p>
            {procs.length} processes · CPU is normalized to the full system.
            Windows may withhold per-process VRAM.
          </p>
        </>
      )}
      {tab === "AI servers" && (
        <>
          <h3>Managed servers</h3>
          <Grid
            heads={["Runtime", "Port", "Selected model", "Status"]}
            rows={(data.managed || []).map((j: Obj) => [
              j.tool,
              j.port,
              j.model || "—",
              j.status,
            ])}
          />
          <h3>Local model inventory</h3>
          <Grid
            heads={["Port", "Model", "Evidence", "VRAM"]}
            rows={(data.servers || []).map((x: Obj) => [
              x.port,
              x.model,
              x.loaded ? "Loaded" : "Advertised",
              x.vram == null ? "—" : fmt(x.vram / 2 ** 30, " GiB"),
            ])}
          />
          <p>
            {cfg.servers
              ? "Ollama reports resident models. Compatible API lists may include unloaded models. No key is sent."
              : "Enable local model checks in Preferences to inspect existing servers."}
          </p>
        </>
      )}
      {tab === "Preferences" && (
        <>
          <div className="fields">
            <label>
              Sampling interval
              <select
                value={cfg.interval}
                onChange={(e) => edit({ ...cfg, interval: +e.target.value })}
              >
                {[1, 2, 5, 10].map((n) => (
                  <option value={n} key={n}>
                    {n} seconds
                  </option>
                ))}
              </select>
            </label>
            {Object.entries({
              cpu: "CPU %",
              ram: "RAM %",
              temp: "GPU °C",
              vram: "VRAM %",
            }).map(([key, title]) => (
              <label key={key}>
                Warn at {title}
                <input
                  type="number"
                  value={cfg[key]}
                  onChange={(e) => edit({ ...cfg, [key]: +e.target.value })}
                />
              </label>
            ))}
          </div>
          {Object.entries({
            logging: "Record sensor data while the app is running",
            servers: "Check local servers on ports 11434, 1234, 8080 and 8081",
            sensors: "Read Libre Hardware Monitor on localhost port 8085",
          }).map(([k, label]) => (
            <label className="check" key={k}>
              <input
                type="checkbox"
                checked={cfg[k]}
                onChange={() => edit({ ...cfg, [k]: !cfg[k] })}
              />
              {label}
            </label>
          ))}
          <p>
            Warnings are informational. Benchmark stop thresholds are separate.
            Resource logs exclude process names and server model lists.
          </p>
          <div className="row">
            <Button
              variant="primary"
              disabled={!desktop}
              onClick={async () => {
                const x = await invoke("monitorsettings", cfg);
                if (x) {
                  set({ ...live, settings: x });
                  edit(null);
                  say("Monitor settings saved");
                }
              }}
            >
              Save monitor settings
            </Button>
            <Button onClick={() => invoke("logdir")}>Open central logs</Button>
          </div>
          <p>{live.logRoot} · resources / system.jsonl</p>
        </>
      )}
    </section>
  );
}
