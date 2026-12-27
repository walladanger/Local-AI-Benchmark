// Capture the unmodified UI with a simulated read-only desktop bridge.
const { chromium } = require("playwright"),
  path = require("node:path");
(async () => {
  const c = process.env.CHROMIUM_MODULE
    ? (await import(process.env.CHROMIUM_MODULE)).default
    : null;
  const b = await chromium.launch(
    c ? { executablePath: await c.executablePath(), args: c.args } : {},
  );
  try {
    const p = await b.newPage({
      viewport: { width: 1440, height: 940 },
      reducedMotion: "reduce",
      timezoneId: "UTC",
    });
    p.on("pageerror", (e) => console.error(e));
    await p.addInitScript(() => {
      const history = Array.from({ length: 121 }, (_, i) => {
        const phase = (i > 12 && i < 48) || (i > 57 && i < 105),
          load = phase ? 0.83 + 0.07 * Math.sin(i * 0.4) : 0.09;
        const devices = [0, 1, 2].map((j) => {
          const display = j === 2,
            total = display ? 12288 : 24576,
            bus = ["01", "03", "07"][j],
            x = display
              ? 0.12 + 0.05 * Math.sin(i * 0.25)
              : load * (1 - j * 0.12) + 0.04 * Math.cos(i * 2 + j),
            used = Math.round(
              display ? 2590 + 80 * Math.cos(i / 6) : 3600 + 11000 * x,
            );
          return {
            uuid: "sample-" + j,
            name: "NVIDIA GeForce RTX " + (display ? "4070" : "3090"),
            bus: "00000000:" + bus + ":00.0",
            width: display ? 1 : 8,
            gen: 4,
            maxGen: 4,
            maxWidth: 16,
            total,
            used,
            free: total - used,
            util: Math.round(100 * x),
            temp: Math.round(39 + 26 * x + j),
            watts: Math.round(23 + x * 320),
            label:
              (display ? "RTX 4070" : "RTX 3090") +
              " · " +
              bus +
              ":00.0 ×" +
              (display ? 1 : 8),
          };
        });
        return {
          elapsed: 1770000000 + i * 2,
          devices,
          values: {
            "cpu:total": Math.round(14 + load * 37 + 6 * Math.sin(i)),
            "ram:used_pct": Math.round(28 + load * 17 + Math.cos(i / 6)),
            rx: 3 + Math.sin(i) + 12 * Math.pow(Math.sin(i / 9), 14),
            tx: 1 + Math.cos(i * 0.3),
            "disk:total:read": 10 + 400 * Math.pow(Math.sin(i * 0.07), 32),
            "disk:total:write": 3 + 25 * Math.pow(Math.cos(i * 0.2), 6),
            "cpu:clock": 4.1 + load * 0.8 + 0.12 * Math.cos(i),
          },
        };
      });
      const point = history.at(-1);
      window.isTauri = true;
      window.__TAURI_INTERNALS__ = {
        invoke: async (_, r) =>
          r.action === "state"
            ? {
                prefs: { theme: { preset: "amethyst", intensity: 75 } },
                builds: {},
                jobs: [],
                system: {
                  cpu: "AMD Ryzen 7 7800X3D",
                  ram: 64,
                  used: 19,
                  util: point.values["cpu:total"],
                  gpus: point.devices,
                },
                runs: [],
                logs: [],
              }
            : r.action === "snapshot"
              ? { ...point, history, settings: { interval: 2, logging: true } }
              : null,
      };
    });
    const url = "file://" + path.resolve("../preview/index.html");
    async function shot(name) {
      await p.evaluate(() => document.fonts.ready);
      await p.waitForTimeout(850);
      await p.screenshot({
        path: "docs/screenshots/" + name + ".jpg",
        type: "jpeg",
        quality: 90,
        fullPage: true,
        animations: "disabled",
      });
    }
    await p.goto(url);
    await p.locator(".face").first().waitFor();
    await shot("dashboard");
    await p.locator("nav button").nth(1).click();
    await shot("runtimes");
    await p.locator("nav button").nth(5).click();
    await shot("appearance");
    await p.goto("about:blank");
    await p.goto(url + "#monitor");
    await p
      .locator(".chartGrid .recharts-wrapper")
      .first()
      .waitFor({ timeout: 6000 });
    await shot("monitor");
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
