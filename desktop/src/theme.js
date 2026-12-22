const presets = {
  obsidian: ["#392452", "#421c2b", "#19233d", "#142c29", "#a8a0b5"],
  stealth: ["#29262e", "#30262a", "#202a32", "#25302d", "#a4a4aa"],
  amethyst: ["#694482", "#492738", "#252c50", "#32304a", "#b7a2ce"],
  burgundy: ["#74364c", "#49233b", "#302344", "#28232d", "#c0a1ab"],
  midnight: ["#334d80", "#392c62", "#162d45", "#24424e", "#9eafd0"],
  teal: ["#285f62", "#25464f", "#253853", "#233a3c", "#9ebfbc"],
};
const defaults = {
  preset: "obsidian",
  opacity: 62,
  blur: 24,
  intensity: 55,
  speed: 90,
  motion: true,
  rotation: "off",
  minutes: 5,
};
const number = (v, d, min, max) =>
  v === null || v === "" || !Number.isFinite(Number(v))
    ? d
    : Math.min(max, Math.max(min, Number(v)));
function normalize(s = {}) {
  s = s || {};
  return {
    preset: Object.hasOwn(presets, s.preset) ? s.preset : defaults.preset,
    opacity: number(s.opacity, 62, 0, 100),
    blur: number(s.blur, 24, 0, 40),
    intensity: number(s.intensity, 55, 0, 100),
    speed: number(s.speed, 90, 30, 240),
    motion: typeof s.motion === "boolean" ? s.motion : true,
    rotation: ["off", "sequential", "random"].includes(s.rotation)
      ? s.rotation
      : "off",
    minutes: number(s.minutes, 5, 1, 1440),
  };
}
function next(id, mode, rng = Math.random) {
  let ids = Object.keys(presets);
  if (mode === "off") return id;
  if (mode === "random") {
    let options = ids.filter((x) => x !== id);
    return options[
      Math.min(options.length - 1, Math.floor(rng() * options.length))
    ];
  }
  return ids[(ids.indexOf(id) + 1) % ids.length];
}
export default { presets, defaults, normalize, next };
