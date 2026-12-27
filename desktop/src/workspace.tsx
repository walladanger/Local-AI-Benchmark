import { useEffect, useState } from "react";
import "./workspace.css";

const tips: Record<string, string> = {
  Slideshow:
    "Automatically rotate palettes in sequence or at random. Choose off to hold the current colors.",
  "Interval in minutes":
    "Set the delay between automatic palette changes, from 1 minute to 24 hours.",
  "Next palette":
    "Switch to the next color scheme using the current rotation order.",
  "Reset appearance":
    "Restore the default colors, glass settings and motion preferences.",
  "Open data folder":
    "Open the local folder containing settings, reports and benchmark history.",
  "List view": "Arrange tools in a vertical list with their descriptions.",
  "Grid view": "Arrange tools in rows of equally sized cards.",
  "Search benchmarks": "Filter benchmark cards by name or description.",
  "Search runtimes": "Filter providers by name or description.",
  "Refresh status":
    "Request the latest local hardware readings, job status and saved run history. This leaves active tests running.",
  "Glass opacity":
    "Increase the value to make panels more solid. Lower it to let more of the background show through.",
  "Backdrop blur":
    "Adjust how softly the background appears through transparent panels. Higher values soften more detail.",
  "Fog contrast":
    "Adjust the intensity of the colored light behind the panels. Lower values give a more neutral backdrop.",
  "Vortex cycle":
    "Set the time in seconds for one background animation cycle. Longer cycles move more slowly.",
  "Animate background":
    "Enable motion in the selected background. Reduced motion preferences still apply.",
  "Pause effects during tests":
    "Suspend animation and palette rotation while measuring performance to reduce visual overhead.",
  "Visual presets":
    "Choose a layout and color scheme. The app remembers appearance settings for each preset.",
  Benchmarks:
    "Choose a benchmark, review its requirements and configure a run.",
  "Model runtimes":
    "Review available inference engines and configure a provider.",
  Results:
    "Compare measurements, filter previous runs and export selected data.",
  Logs: "Inspect activity and diagnostic messages for failed or incomplete runs.",
  Settings:
    "Adjust appearance and measurement preferences or review detected hardware.",
  "Install & repair":
    "Inspect installed tools, register an existing build or repair a missing dependency.",
  Resources:
    "Inspect live host and GPU utilization, processes and sensor history.",
};
export function Guide() {
  const [tip, show] = useState<{
    name: string;
    body: string;
    x: number;
    y: number;
  } | null>(null);
  useEffect(() => {
    let current: HTMLElement | null = null,
      timer = 0;
    function clear() {
      clearTimeout(timer);
      current = null;
      show(null);
    }
    function enter(e: Event) {
      const el = (e.target as Element)?.closest<HTMLElement>(
        "button,input,select,label,.hardware>div,[data-help]",
      );
      if (
        !el ||
        el === current ||
        el.closest("dialog") ||
        (e instanceof PointerEvent && (e.buttons || e.pointerType === "touch"))
      )
        return;
      clear();
      current = el;
      const label = el.closest("label");
      const name = (
        el.getAttribute("aria-label") ||
        label?.firstChild?.textContent?.trim() ||
        (label?.classList.contains("check") && label.innerText.trim()) ||
        el.querySelector("strong,small")?.textContent ||
        el.getAttribute("title") ||
        el.innerText ||
        el.getAttribute("placeholder") ||
        ""
      ).trim();
      const body =
        tips[name] ||
        (name.startsWith("Visual presets") && tips["Visual presets"]) ||
        (el.closest(".palettes") &&
          "Apply the " +
            name +
            " palette to this layout. Glass and motion settings remain available below.") ||
        (name.startsWith("Favorite ") &&
          "Toggle this tool in your favorites.") ||
        el.dataset.help ||
        el.getAttribute("title") ||
        el.querySelector(".detail")?.textContent ||
        (el.closest(".hardware") && el.innerText) ||
        "";
      if (!body || body === name) return;
      timer = window.setTimeout(() => {
        if (!el.isConnected) return clear();
        const r = el.getBoundingClientRect(),
          w = Math.min(400, innerWidth - 32),
          h = Math.min(380, innerHeight - 32);
        show({
          name,
          body,
          x: Math.max(
            16,
            Math.min(
              innerWidth - w - 16,
              r.right + w + 32 <= innerWidth ? r.right + 16 : r.left - w - 16,
            ),
          ),
          y: Math.max(
            16,
            Math.min(innerHeight - h - 16, r.top + r.height / 2 - h / 2),
          ),
        });
      }, 650);
    }
    function leave(e: Event) {
      if (current && !current.contains((e as MouseEvent).relatedTarget as Node))
        clear();
    }
    const events: Record<string, EventListener> = {
      pointerover: enter,
      pointerout: leave,
      focusin: enter,
      focusout: leave,
      pointerdown: clear,
      keydown: clear,
      scroll: clear,
      resize: clear,
      blur: clear,
    };
    for (const k in events) window.addEventListener(k, events[k], true);
    return () => {
      clearTimeout(timer);
      for (const k in events) window.removeEventListener(k, events[k], true);
    };
  }, []);
  return tip ? (
    <div className="helpShade">
      <div role="tooltip" style={{ left: tip.x, top: tip.y }}>
        <small>CONTROL CENTER HELP</small>
        <h2>{tip.name}</h2>
        <p>{tip.body}</p>
      </div>
    </div>
  ) : null;
}
export function MonitorRail({ sys, jobs }: { sys: any; jobs: number }) {
  function row(name: string, value: any, detail: string, key = name) {
    return (
      <div key={key} data-help={detail}>
        <strong>{name}</strong>
        <b>{value == null ? "—" : Math.round(value) + "%"}</b>
        <meter min={0} max={100} value={value ?? 0} hidden={value == null} />
        <span>{detail}</span>
      </div>
    );
  }
  return (
    <aside className="monitorRail">
      <section className="glass">
        <h2>
          System monitor <small>{jobs} active</small>
        </h2>
        {row("CPU", sys.util, sys.cpu)}
        {row(
          "Memory",
          sys.ram && sys.used != null ? (100 * sys.used) / sys.ram : null,
          sys.used != null ? sys.used + " / " + sys.ram + " GB" : "Unavailable",
        )}
        {sys.gpus.map((g: any, i: number) =>
          row(
            "GPU " + (i + 1) + " · " + g.name.replace("NVIDIA GeForce ", ""),
            g.util,
            [
              g.temp != null && g.temp + " °C",
              g.watts != null && g.watts + " W",
              g.free != null && g.free + " MiB free",
            ]
              .filter(Boolean)
              .join(" · ") || "Sensors unavailable",
            g.uuid,
          ),
        )}
      </section>
      <section className="glass" aria-hidden="true" />
    </aside>
  );
}
