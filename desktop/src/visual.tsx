/// <reference types="vite/client" />
import { useRef, useEffect } from "react";
import { Button, useCenter, Obj } from "./core";
import { Palette, X, Check } from "lucide-react";
export const styles = [
  ["glass", "Black Glass", "Hardware cards · four columns", "obsidian", 76, 78],
  [
    "analysis",
    "Performance Analysis",
    "GPU selection · detailed tool cards",
    "burgundy",
    75,
    65,
  ],
  ["vortex", "Vortex", "Left navigation · blue orbit", "midnight", 74, 89],
  [
    "violet",
    "Purple Vortex",
    "Vertical hardware rail · violet mist",
    "amethyst",
    60,
    98,
  ],
  [
    "smoke",
    "Animated Dark Glass",
    "Compact launcher · graphite waves",
    "stealth",
    60,
    84,
  ],
  ["amber", "Copper Console", "Numbered rows · warm amber", "burgundy", 86, 32],
  ["lagoon", "Lagoon", "Wide shortcuts · teal illumination", "teal", 57, 95],
  ["ice", "Daylight", "Light dashboard · indigo icons", "midnight", 80, 48],
] as const;
export function styleFor(id: string) {
  return styles.find((x) => x[0] === id) || styles[0];
}
const covers = import.meta.glob("./covers/*.jpg", {
  eager: true,
  import: "default",
  query: "?inline",
}) as Record<string, string>;
export function Picker({
  current,
  apply,
  close,
}: {
  current: string;
  apply: (id: string) => void;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current!;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog
      className="visualDialog"
      ref={ref}
      aria-label="Visual presets"
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <section>
        <div className="toolbar">
          <h2>
            <Palette />
            Visual presets
          </h2>
          <Button aria-label="Close presets" onClick={close}>
            <X />
          </Button>
        </div>
        <p>
          Choose a dashboard. Each layout remembers its own palette and glass
          settings.
        </p>
        <div className="choices">
          {styles.map(([id, title, info], i) => (
            <button
              key={id}
              aria-pressed={id === current}
              onClick={() => apply(id)}
            >
              <img alt="" src={covers["./covers/" + id + ".jpg"]} />
              <b>
                <span>{String.fromCharCode(65 + i)}</span>
                {title}
                {current === id && <Check size={16} />}
              </b>
              <small>{info}</small>
            </button>
          ))}
        </div>
      </section>
    </dialog>
  );
}
export function Selector() {
  const { state, target, setTarget } = useCenter();
  const cards: Obj[] = state.system.gpus;
  return (
    <section className="targetPanel glass">
      <div className="row">
        <b>Benchmark GPUs</b>
        <Button onClick={() => setTarget(null)}>Use defaults</Button>
      </div>
      <div className="targetCards">
        {cards.map((g, i) => {
          const picked =
            target ??
            cards
              .filter((x) => x.name.endsWith("3090"))
              .slice(0, 2)
              .map((x) => x.uuid);
          const yes = picked.includes(g.uuid);
          return (
            <button
              key={g.uuid}
              aria-pressed={yes}
              onClick={() => {
                const same = cards
                  .filter((x) => x.name === g.name && picked.includes(x.uuid))
                  .map((x) => x.uuid);
                setTarget(
                  yes
                    ? same.length > 1
                      ? same.filter((x) => x !== g.uuid)
                      : null
                    : [...same, g.uuid],
                );
              }}
            >
              <span>{yes ? "✓" : "○"}</span>
              <div>
                <b>
                  {g.name.replace("NVIDIA GeForce ", "")} · GPU {i + 1}
                </b>
                <small>
                  {g.bus?.replace(/^0+:/, "") || "PCIe ×" + g.width} ·{" "}
                  {g.name.endsWith("4070") ? "Display · solo only" : "Compute"}
                </small>
              </div>
            </button>
          );
        })}
      </div>
      <small>
        Applies to the next compatible setup. Review devices before starting.
      </small>
    </section>
  );
}
