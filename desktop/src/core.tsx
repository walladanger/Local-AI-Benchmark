import { createContext, useContext, ComponentProps } from "react";
import { invoke, isTauri } from "@tauri-apps/api/core";
import { Slot } from "@radix-ui/react-slot";
import { cva } from "class-variance-authority";
import { twMerge } from "tailwind-merge";
import {
  BrainCircuit,
  SquareTerminal,
  LockKeyholeOpen,
  ArrowRightLeft,
  Gauge,
  CodeXml,
  Activity,
  Thermometer,
  ChartNoAxesCombined,
  Trophy,
  Cpu,
  Monitor,
  Brain,
  Server,
  Workflow,
  Layers3,
  Boxes,
  Origami,
  Rabbit,
  Zap,
  Bot,
  MonitorCog,
  Network,
  Flame,
  Hexagon,
  Orbit,
  SlidersHorizontal,
  Box,
  Layers,
  Plug,
  Radio,
} from "lucide-react";
import list from "./Catalog.json";
import pins from "../workers/pins.json";
export type Obj = Record<string, any>;
export const icons = [
  BrainCircuit,
  SquareTerminal,
  LockKeyholeOpen,
  ArrowRightLeft,
  Gauge,
  CodeXml,
  Activity,
  Thermometer,
  ChartNoAxesCombined,
  Trophy,
  Cpu,
  Monitor,
  Brain,
  Server,
  Workflow,
  Layers3,
  Boxes,
  Origami,
  Rabbit,
  Zap,
  Bot,
  MonitorCog,
  Network,
  Flame,
  Hexagon,
  Orbit,
  SlidersHorizontal,
  Box,
  Layers,
  Plug,
  Radio,
];
const titles = [
  "Local LLM",
  "llama-bench",
  "GPU Unlock",
  "nvbandwidth",
  "MLPerf Client",
  "gBench",
  "OCCT",
  "HWiNFO64",
  "UL Procyon",
  "LocalScore",
  "gpu-bench",
  "AIDA64",
  "Geekbench AI",
  "llmservebench",
  "GuideLLM",
  "3DMark",
  "llama.cpp",
  "Qwen Engine",
  "llamAmpere",
  "DFlash",
  "Ollama",
  "LM Studio",
  "ExLlamaV3",
  "KoboldCpp",
  "Kobold variants",
  "NInfer-3090",
  "Unsloth",
  "vLLM",
  "Strata",
  "Custom provider",
];
const hues = [
  "#bc98ff",
  "#82c6ff",
  "#80dec1",
  "#f4b376",
  "#f196ba",
  "#a59aff",
  "#fc8887",
  "#73d2ed",
  "#f1b66f",
  "#e8ce7a",
  "#93db9f",
  "#87aaff",
  "#d197ff",
  "#6ddaca",
  "#89bcff",
  "#ff9f87",
];
export const apps = [
  ...list.map((a, i) => ({
    ...a,
    title: titles[i],
    Icon: icons[i],
    color: hues[i % 16],
  })),
  {
    ...list[0],
    id: "API",
    title: "Endpoint test",
    name: "Local endpoint test",
    description: "Streaming chat completions",
    url: "",
    Icon: Radio,
    color: hues[2],
  },
];
export type Tool = (typeof apps)[number];
export const byId = (id: string) => apps.find((x) => x.id === id)!;
export const desktop = isTauri();
export const runTools = [
  "llama",
  "QwenEngine",
  "Ampere",
  "DFlash",
  "KoboldCpp",
  "KoboldVariants",
  "Ninfer",
  "ExLlamaV3",
  "llama-bench",
  "nvbandwidth",
  "Ollama",
  "gpu-bench",
  "llmservebench",
];
export const native = [
  "OCCT",
  "AIDA64",
  "3DMark",
  "Procyon",
  "MLPerf",
  "HWiNFO",
  "LMStudio",
  "KoboldCpp",
  "GeekbenchAI",
];
export const pin = (id: string) =>
  (pins as Obj)[["llama-bench", "DFlash"].includes(id) ? "llama" : id];
export const initial = {
  cpu: "Ryzen 7 7800X3D",
  ram: 64,
  gpus: [0, 1, 2].map((i) => ({
    name: "NVIDIA GeForce RTX " + (i < 2 ? "3090" : "4070"),
    uuid: "preview-" + i,
    total: (i < 2 ? 24 : 12) * 1024,
    width: i < 2 ? 8 : 1,
  })),
};
export const defaultForm = (id: string, gpus: Obj[], build = "") => ({
  tool: id,
  build,
  model: "",
  gpus: gpus
    .filter((g) => g.name.endsWith("RTX 3090"))
    .slice(0, ["Ninfer", "gpu-bench", "nvbandwidth"].includes(id) ? 1 : 2)
    .map((g) => g.uuid),
  mixed: false,
  draftModel: "",
  draftTokens: 3,
  spec: id === "DFlash" ? "draft-dflash" : "none",
  powerStop: 0,
  stressSeconds: 10,
  series: "Single",
  phase: "Diagnostic",
  experiment: "",
  notes: "",
  mode: "Shared",
  preset: "Standard",
  prompt: id === "API" ? 128 : 2048,
  generation: 128,
  repeats: 3,
  layers: 999,
  batch: 512,
  ubatch: 256,
  threads: 8,
  parallel: 1,
  port: id === "Ollama" ? 11434 : id === "LMStudio" ? 1234 : 8080,
  context: 8192,
  temperature: 82,
  reserve: 3584,
  timeout: 60,
  duration: 0,
  cooldown: 10,
  ratio: "",
  split: "layer",
  flash: "auto",
  kv: "default",
  buffer: 512,
  test: "host_to_device_memcpy_ce",
});
const styles = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-sm font-medium transition-colors disabled:opacity-40 disabled:cursor-not-allowed",
  {
    variants: {
      variant: {
        default: "btn",
        primary: "btn primary",
        ghost: "btn ghost",
        danger: "btn danger",
      },
    },
    defaultVariants: { variant: "default" },
  },
);
export function Button({
  asChild = false,
  variant,
  className,
  ...p
}: ComponentProps<"button"> & {
  asChild?: boolean;
  variant?: "default" | "primary" | "ghost" | "danger";
}) {
  const C = asChild ? Slot : "button";
  return <C className={twMerge(styles({ variant }), className)} {...p} />;
}
export const context = createContext<Obj>({});
export const useCenter = () => useContext(context);
export async function rpc(action: string, data: Obj = {}): Promise<any> {
  if (desktop) return invoke("request", { action, data });
  if (action === "prefs") {
    localStorage.setItem("bench-preview", JSON.stringify(data));
    return;
  }
  if (action === "link") {
    window.open(byId(data.tool).url, "_blank", "noopener");
    return;
  }
  if (action === "export") {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([data.text]));
    a.download = "Benchmark-Results." + data.format;
    a.click();
    return;
  }
  throw new Error(
    "Open the Windows app for local files, hardware and runtime controls.",
  );
}
export function Mark({ tool }: { tool: Tool }) {
  const I = tool.Icon;
  return (
    <span className="mark" style={{ "--tone": tool.color } as any}>
      <I size={29} strokeWidth={1.65} />
    </span>
  );
}
export function Pick({
  label,
  value,
  options,
  set,
}: {
  label: string;
  value: any;
  options: any[];
  set: (v: string) => void;
}) {
  return (
    <label>
      {label}
      <select value={value} onChange={(e) => set(e.target.value)}>
        {options.map((x) => (
          <option key={x.value ?? x} value={x.value ?? x}>
            {x.label ?? x}
          </option>
        ))}
      </select>
    </label>
  );
}
export function Search({ value, set, placeholder = "Search tools" }: Obj) {
  return (
    <input
      type="search"
      aria-label={placeholder}
      value={value}
      placeholder={placeholder}
      onChange={(e) => set(e.target.value)}
    />
  );
}
