import { Charts } from "./monitor";
import { useMemo, useRef, useState } from "react";
import {
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
  flexRender,
  ColumnDef,
  SortingState,
} from "@tanstack/react-table";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import {
  Table2,
  ChartColumn,
  Upload,
  Download,
  Copy,
  Trophy,
  Columns3,
  History,
  ArrowRight,
  X,
} from "lucide-react";
import { Button, Search, useCenter, byId, type Obj } from "./core";
const labels: Obj = {
  decode: "Decode t/s",
  prefill: "Prompt t/s",
  rate: "End-to-end t/s",
  aggregate: "Total t/s",
  p95: "P95 latency ms",
  ttft: "First token ms",
  latency: "Latency ms",
  tokens: "Output tokens",
  input: "Actual input",
  bandwidth: "GB/s",
  maxTemp: "Peak °C",
  maxPower: "Peak W",
  peakVRAM: "VRAM MiB",
  score: "Manual score",
  energyWh: "Sampled Wh",
  maxLoad: "Peak load %",
  fp32: "FP32 TFLOP/s",
  fp16: "FP16 TFLOP/s",
  bf16: "BF16 TFLOP/s",
  streaming: "Streaming GB/s",
  decodeSD: "Decode SD",
  prefillSD: "Prompt SD",
  decodeBest: "Best decode t/s",
  prefillBest: "Best prompt t/s",
};
function signature(r: Obj) {
  const { phase, notes, preset, experiment, mixed, origin, ...params } =
    r.settings;
  return JSON.stringify([
    r.tool,
    r.modelHash,
    r.draftHash,
    r.version,
    params,
    r.devices?.map((g: Obj) => [g.uuid, g.driver, g.maxWidth]),
  ]);
}
function flat(r: Obj) {
  const s = r.settings;
  return {
    "Start · UTC": r.started,
    Test: r.tool,
    Phase: s.phase,
    Status: r.status,
    Placement: r.verified ? "Verified" : "Unverified",
    ...Object.fromEntries(
      Object.keys(labels).map((k) => [labels[k], r.metrics[k]]),
    ),
    Model: s.model,
    Experiment: s.experiment,
    Provider: s.provider || r.tool,
    Build: r.version || s.build,
    Selected: s.gpus?.join(" / "),
    Observed: r.observed?.join(" / "),
    PCIe: r.devices?.map((g: Obj) => g.bus + " ×" + g.width).join(", "),
    Preset: s.preset,
    Context: s.context,
    Prompt: s.prompt,
    Batch: s.batch,
    Repeats: s.repeats,
    Notes: s.notes,
    "Run ID": r.id,
  };
}
function csvVal(v: any) {
  let s = String(v ?? "");
  if (/^[\s\u0000-\u001f]*[=+@-]/.test(s)) s = "'" + s;
  return '"' + s.replaceAll('"', '""') + '"';
}
export default function Results() {
  const { state, open, notify, call } = useCenter();
  const [q, setQ] = useState(""),
    [metric, setMetric] = useState("decode"),
    [graph, toggle] = useState(false),
    [best, rank] = useState(false),
    [phase, filter] = useState("All phases"),
    [sel, select] = useState<string[]>([]),
    [detail, show] = useState<Obj | null>(null),
    [traces, setTraces] = useState<Obj>({}),
    [page, setPage] = useState(0),
    [raw, view] = useState(""),
    [sorting, sort] = useState<SortingState>([]),
    [columns, customize] = useState(false);
  const plot = useRef<HTMLDivElement>(null);
  const rows: Obj[] = useMemo(() => {
    const items = state.runs.filter(
      (r: Obj) =>
        (phase === "All phases" || r.settings.phase === phase) &&
        JSON.stringify(r).toLowerCase().includes(q.toLowerCase()),
    );
    if (!best) return items;
    const winners = new Map<string, Obj>();
    for (const r of items) {
      if (!r.verified || r.status !== "Complete" || r.metrics[metric] == null)
        continue;
      const key = signature(r),
        old = winners.get(key);
      if (
        !old ||
        (r.metrics[metric] - old.metrics[metric]) *
          ([
            "latency",
            "p95",
            "ttft",
            "maxTemp",
            "maxPower",
            "peakVRAM",
            "energyWh",
            "decodeSD",
            "prefillSD",
          ].includes(metric)
            ? -1
            : 1) >
          0
      )
        winners.set(key, r);
    }
    return [...winners.values()];
  }, [state.runs, phase, q, best, metric]);
  const cols = useMemo<ColumnDef<Obj>[]>(
    () =>
      Object.keys(flat({ settings: {}, metrics: {} })).map((k, i) => ({
        id: k,
        header: k,
        accessorFn: (r) => (flat(r) as Obj)[k] ?? undefined,
        size: i === 0 ? 206 : 132,
        sortUndefined: "last",
        cell: (info) => {
          const v = info.getValue();
          return typeof v === "number"
            ? Number(v.toFixed(3))
            : String(v ?? "—");
        },
      })),
    [],
  );
  const table = useReactTable({
    columns: cols,
    data: rows,
    state: { sorting },
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    onSortingChange: sort,
    columnResizeMode: "onChange",
  });
  const sorted = table.getRowModel().rows,
    selected = sorted.map((x) => x.original).filter((r) => sel.includes(r.id)),
    targets = selected.length ? selected : sorted.map((x) => x.original);
  const heads = table.getVisibleLeafColumns().map((c) => c.id);
  const cursor = Math.min(
    page,
    Math.max(0, Math.ceil(sorted.length / 100) - 1),
  );
  const sheet = () => [
    heads,
    ...targets.map((r) => {
      const line: Obj = flat(r);
      return heads.map((k) => line[k]);
    }),
  ];
  const csv = () =>
    sheet()
      .map((x) => x.map(csvVal).join(","))
      .join("\r\n");
  const data = [...selected]
    .sort((a, b) => a.started.localeCompare(b.started))
    .map((r, i) => ({
      name: (r.settings.phase || "Run") + " #" + (i + 1),
      value: r.metrics[metric],
      r,
    }));
  const valid =
    data.length > 0 &&
    data.every(
      (x) => x.value != null && ["Complete", "Imported"].includes(x.r.status),
    ) &&
    (data.length === 1 ||
      data.every(
        (x) =>
          x.r.status === "Complete" &&
          signature(x.r) === signature(data[0].r) &&
          x.r.settings.experiment === data[0].r.settings.experiment,
      ));
  const pre = data.find((x) => x.r.settings.phase === "PRE"),
    post = data.find((x) => x.r.settings.phase === "POST");
  const delta =
    valid && data.length === 2 && pre?.value > 0 && post
      ? (
          (post.value / pre!.value - 1) *
          100 *
          ([
            "latency",
            "p95",
            "ttft",
            "maxTemp",
            "maxPower",
            "peakVRAM",
            "energyWh",
            "decodeSD",
            "prefillSD",
          ].includes(metric)
            ? -1
            : 1)
        ).toFixed(2)
      : null;
  function mark(id: string) {
    select(sel.includes(id) ? sel.filter((x) => x !== id) : [...sel, id]);
  }
  return (
    <section className="panel glass">
      <div className="toolbar">
        <h2>
          Results <em>{rows.length}</em>
        </h2>
        <Button aria-pressed={best} onClick={() => rank(!best)}>
          <Trophy />
          High scores
        </Button>
        <Button
          onClick={async () => {
            const m = await call("import");
            if (m) notify(m);
          }}
        >
          <Upload />
          Import
        </Button>
        <Button
          disabled={!targets.length}
          onClick={() =>
            call("export", { format: "csv", text: "\ufeff" + csv() })
          }
        >
          <Download />
          CSV
        </Button>
        <Button
          disabled={!targets.length}
          onClick={() =>
            call("export", {
              format: "json",
              text: JSON.stringify(targets, null, 2),
            })
          }
        >
          JSON
        </Button>
        <Button
          disabled={!targets.length || !heads.length}
          onClick={async () => {
            const m = await call("workbook", { rows: sheet() });
            if (m) notify(m);
          }}
        >
          Excel
        </Button>
      </div>
      <div className="row">
        <Search value={q} set={setQ} placeholder="Search runs" />
        <select
          aria-label="Phase"
          value={phase}
          onChange={(e) => filter(e.target.value)}
        >
          {["All phases", "PRE", "POST", "Diagnostic"].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
        <select
          aria-label="Metric"
          value={metric}
          onChange={(e) => setMetric(e.target.value)}
        >
          {Object.keys(labels).map((x) => (
            <option key={x} value={x}>
              {labels[x]}
            </option>
          ))}
        </select>
        <Button onClick={() => customize(!columns)}>
          <Columns3 />
          Columns
        </Button>
        <Button
          disabled={!targets.length}
          onClick={() =>
            navigator.clipboard
              .writeText(csv())
              .then(() => notify("Copied"))
              .catch(() => notify("Clipboard unavailable"))
          }
        >
          <Copy />
          Copy
        </Button>
        <Button aria-pressed={!graph} onClick={() => toggle(false)}>
          <Table2 />
          List
        </Button>
        <Button aria-pressed={graph} onClick={() => toggle(true)}>
          <ChartColumn />
          Graph
        </Button>
      </div>
      {columns && (
        <div className="row">
          {table.getAllLeafColumns().map((c) => (
            <label className="check" key={c.id}>
              <input
                type="checkbox"
                checked={c.getIsVisible()}
                onChange={c.getToggleVisibilityHandler()}
              />
              {c.id}
            </label>
          ))}
        </div>
      )}
      {best && (
        <p>
          Best verified result for each matching workload, hardware and build.
          Unverified or incomplete runs are excluded.
        </p>
      )}
      {!rows.length ? (
        <div className="empty">
          <History size={42} />
          <h2>
            {state.runs.length ? "No matching results" : "No measurements yet"}
          </h2>
          <p>Run a benchmark or import a saved CSV or JSON file.</p>
          <Button onClick={() => open("llama-bench")}>
            Set up llama-bench
            <ArrowRight />
          </Button>
        </div>
      ) : !graph ? (
        <>
          <p>
            {selected.length} selected · Select comparable runs for a graph.
            Click a row for its settings and diagnostics.
          </p>
          {sorted.length > 100 && (
            <div className="row">
              <Button
                disabled={cursor === 0}
                onClick={() => setPage(cursor - 1)}
              >
                Previous
              </Button>{" "}
              Page {cursor + 1} of {Math.ceil(sorted.length / 100)}{" "}
              <Button
                disabled={(cursor + 1) * 100 >= sorted.length}
                onClick={() => setPage(cursor + 1)}
              >
                Next
              </Button>
            </div>
          )}
          <div className="sheet">
            <table style={{ width: table.getTotalSize() + 46 }}>
              <thead>
                <tr>
                  <th>
                    <input
                      aria-label="Select all visible"
                      type="checkbox"
                      checked={selected.length === rows.length}
                      onChange={(e) =>
                        select(e.target.checked ? rows.map((r) => r.id) : [])
                      }
                    />
                  </th>
                  {table.getHeaderGroups()[0].headers.map((h) => (
                    <th key={h.id} style={{ width: h.getSize() }}>
                      <button onClick={h.column.getToggleSortingHandler()}>
                        {h.id}{" "}
                        {h.column.getIsSorted() === "asc"
                          ? "↑"
                          : h.column.getIsSorted()
                            ? "↓"
                            : ""}
                      </button>
                      <i
                        onMouseDown={h.getResizeHandler()}
                        onTouchStart={h.getResizeHandler()}
                      />
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {sorted.slice(cursor * 100, cursor * 100 + 100).map((row) => (
                  <tr
                    key={row.original.id}
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") show(row.original);
                    }}
                    onClick={() => show(row.original)}
                  >
                    <td onClick={(e) => e.stopPropagation()}>
                      <input
                        type="checkbox"
                        aria-label={"Select " + row.original.id}
                        checked={sel.includes(row.original.id)}
                        onChange={() => mark(row.original.id)}
                      />
                    </td>
                    {row.getVisibleCells().map((cell) => (
                      <td key={cell.id} title={String(cell.getValue() ?? "")}>
                        {flexRender(
                          cell.column.columnDef.cell,
                          cell.getContext(),
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : !valid ? (
        <p className="warn">
          Select one run with this metric, or complete runs with matching
          settings, build, model, devices and experiment. Unavailable data
          cannot be plotted.
        </p>
      ) : (
        <>
          <h3>
            {labels[metric]}{" "}
            {delta !== null ? " · POST improvement " + delta + "%" : ""}
          </h3>
          <div ref={plot}>
            <ResponsiveContainer width="100%" height={275}>
              <BarChart data={data}>
                <CartesianGrid stroke="#ffffff15" vertical={false} />
                <XAxis dataKey="name" />
                <YAxis />
                <Tooltip
                  cursor={{ fill: "#ffffff09" }}
                  contentStyle={{ background: "#14131d" }}
                />
                <Bar
                  dataKey="value"
                  name={labels[metric]}
                  fill="#b49aea"
                  maxBarSize={85}
                  radius={[6, 6, 0, 0]}
                  onClick={(_, i) => show(data[i].r)}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <Button
            onClick={() =>
              call("export", {
                format: "svg",
                text: plot.current?.querySelector("svg")?.outerHTML,
              })
            }
          >
            Export SVG
          </Button>
          {data.map((x) => (
            <Button key={x.r.id} onClick={() => show(x.r)}>
              {x.name} · {x.value}
            </Button>
          ))}
        </>
      )}
      {detail && (
        <div
          className="overlay"
          onMouseDown={() => {
            show(null);
            view("");
          }}
        >
          <section
            className="dialog panel"
            role="dialog"
            onMouseDown={(e) => e.stopPropagation()}
          >
            <div className="toolbar">
              <h2>
                {detail.tool} · {detail.status}
              </h2>
              <Button
                onClick={() => {
                  show(null);
                  view("");
                }}
              >
                <X />
                Close
              </Button>
            </div>
            <p>{detail.message}</p>
            <div className="row">
              {detail.status !== "Imported" && byId(detail.tool) && (
                <Button onClick={() => open(detail.tool, detail.settings)}>
                  Review & repeat
                </Button>
              )}
              <Button
                onClick={async () =>
                  view((await call("raw", { id: detail.id })) || "No output")
                }
              >
                Raw output
              </Button>
            </div>
            {detail.devices?.length > 0 && (
              <Button
                onClick={async () => {
                  const samples = await call("trace", { id: detail.id });
                  if (samples?.length) setTraces({ [detail.id]: samples });
                }}
              >
                View sensor history
              </Button>
            )}
            {traces[detail.id] && (
              <Charts
                samples={traces[detail.id]}
                cards={traces[detail.id].at(-1).devices}
              />
            )}
            <pre>{raw || JSON.stringify(detail, null, 2)}</pre>
          </section>
        </div>
      )}
    </section>
  );
}
