// Run with Playwright installed and the standalone preview built. No production fixtures.
const pw = require("playwright"),
  assert = require("node:assert/strict"),
  path = require("node:path");
(async () => {
  const c = process.env.CHROMIUM_MODULE
    ? (await import(process.env.CHROMIUM_MODULE)).default
    : null;
  const b = await pw.chromium.launch(
      c ? { executablePath: await c.executablePath(), args: c.args } : {},
    ),
    p = await b.newPage({
      viewport: { width: 1366, height: 860 },
      reducedMotion: "reduce",
    });
  let errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  const url = "file://" + path.resolve("../preview/index.html");
  await p.goto(url);
  await p.addStyleTag({
    content:
      "*{backdrop-filter:none!important;animation:none!important;transition:none!important}.ambient{display:none!important}",
  });
  const click = async (selector, n = 0) =>
    p
      .locator(selector)
      .nth(n)
      .evaluate((e) => e.click());
  const btn = async (name) =>
    p
      .getByRole("button", { name, exact: true })
      .first()
      .evaluate((e) => e.click());
  const count = async (n) => assert.equal(await p.locator(".face").count(), n);
  await count(16);
  await click(".face", 10);
  assert.equal(await p.locator(".device[aria-pressed=true]").count(), 1);
  assert.equal(await p.getByText(/Minimum seconds per phase/).count(), 1);
  await btn("Back");
  await click(".face", 13);
  assert.equal(await p.locator(".device").count(), 0);
  assert.equal(
    await p.getByRole("button", { name: "Locate build" }).count(),
    1,
  );
  await btn("Back");
  await click(".star", 1);
  await p.locator("select").selectOption("Favorites");
  await count(1);
  await click(".face");
  assert.equal(await p.locator(".device[aria-pressed=true]").count(), 2);
  await click(".device", 2);
  assert.equal(await p.locator(".warn input").count(), 1);
  await click(".warn input");
  await p.locator('[placeholder="Name your preset"]').fill("Mixed");
  await btn("Save");
  await btn("Reset");
  await p.locator("aside select").last().selectOption("Mixed");
  assert.equal(await p.locator(".warn input").isChecked(), false);
  await btn("Advanced");
  await btn("Diagnostics");
  await btn("Back");
  await click("nav button", 1);
  await count(14);
  await click(".face", 3);
  assert.equal(
    await p.getByRole("button", { name: "Browse draft" }).count(),
    1,
  );
  assert.equal(
    await p.getByRole("button", { name: "Scan model folder" }).count(),
    1,
  );
  await btn("Back");
  await click(".face", 4);
  assert.equal(await p.getByLabel("Selected model").count(), 0);
  assert.equal(
    await p.getByRole("button", { name: "Start server" }).count(),
    1,
  );
  await btn("Advanced");
  assert.equal(await p.getByText(/Stop at watts/).count(), 1);
  await btn("Back");
  await click(".face", 9);
  assert.equal(await p.locator(".device[aria-pressed=true]").count(), 1);
  assert.equal(await p.locator(".device[disabled]").count(), 1);
  await click("nav button", 5);
  await click(".palettes button", 4);
  await p.locator("input[type=range]").first().fill("0");
  await p.waitForFunction(
    () =>
      JSON.parse(localStorage.getItem("bench-preview") || "{}").theme
        ?.opacity === 0,
  );
  assert.equal(
    await p.evaluate(
      () => JSON.parse(localStorage.getItem("bench-preview")).theme.opacity,
    ),
    0,
  );
  await click("nav button", 2);
  await btn("Graph");
  await btn("List");
  await click("nav button", 4);
  assert.equal(await p.locator(".install").count(), 30);
  await p.setViewportSize({ width: 390, height: 844 });
  await click("nav button", 0);
  await count(16);
  assert.equal(
    await p.evaluate(() => document.documentElement.scrollWidth),
    390,
  );
  console.log(
    "Preview navigation, catalog counts, favorites, GPU defaults, mixed preset reset, appearance persistence and mobile width passed.",
  );
  await p.addInitScript(() => {
    const make = (phase, value) => ({
      tool: "llama-bench",
      id: phase,
      started: "2026-12-01",
      settings: { phase, experiment: "exp", gpus: [], notes: "=BAD()" },
      status: "Complete",
      verified: true,
      metrics: { decode: value },
    });
    window.isTauri = true;
    window.__TAURI_INTERNALS__ = {
      invoke: async (cmd, { action, data }) => {
        if (action === "snapshot")
          return {
            elapsed: 123,
            devices: [
              {
                uuid: "card",
                name: "NVIDIA GeForce RTX 3090",
                total: 24576,
                used: 8192,
                free: 16384,
                watts: 100,
                util: 28,
                temp: 55,
              },
            ],
            processes: [{ pid: 12, name: "unit.exe", cpu: 7, gpu: [] }],
            values: { "cpu:thread:0": 12, "ram:used": 7 },
            history: [
              { elapsed: 123, devices: [], values: { "cpu:total": 23 } },
            ],
          };
        if (action === "monitorsettings") return data;
        if (action === "export") {
          window.captured = data.text;
          return true;
        }
        if (action === "state")
          return {
            prefs: {},
            builds: {},
            system: {
              cpu: "CPU",
              sampled: 1000,
              gpus: [
                {
                  uuid: "card",
                  name: "NVIDIA GeForce RTX 3090",
                  total: 24576,
                  used: 8192,
                  free: 16384,
                  watts: 100,
                  util: 28,
                  temp: 55,
                },
              ],
            },
            jobs: [],
            runs: [make("PRE", 9), make("POST", 12)],
            logs: [],
          };
        return null;
      },
    };
  });
  await p.setViewportSize({ width: 1200, height: 800 });
  await p.reload();
  await p.addStyleTag({
    content:
      ".ambient{display:none!important}*{backdrop-filter:none!important}",
  });
  await click("nav button", 2);
  await p.locator("tbody tr").first().waitFor();
  await btn("Decode t/s");
  const values = await p.locator("tbody td:nth-child(7)").allTextContents();
  assert.equal(values.length, 2);
  await click("thead input");
  await btn("Graph");
  await p.locator(".recharts-wrapper").waitFor({ timeout: 8000 });
  assert((await p.locator("body").innerText()).includes("33.33%"));
  await btn("List");
  assert.equal(await p.locator("tbody input:checked").count(), 2);
  await btn("CSV");
  assert((await p.evaluate(() => window.captured)).includes("'=BAD()"));
  await btn("High scores");
  assert.equal(await p.locator("tbody tr").count(), 1);
  assert.equal(await p.locator("tbody td:nth-child(7)").innerText(), "12");
  await click("nav button", 6);
  await p.locator(".chartGrid .recharts-wrapper").first().waitFor();
  assert.equal(await p.locator(".chartGrid .recharts-wrapper").count(), 4);
  assert((await p.locator("body").innerText()).includes("8.0 / 24.0 GiB"));
  await btn("Freeze view");
  await btn("Resume");
  assert.equal(await p.locator(".resSparks .recharts-wrapper").count(), 4);
  await btn("Processes");
  await p.getByText("unit.exe").waitFor({ timeout: 4000 });
  await btn("CPU & storage");
  assert.equal(await p.locator(".threadGrid progress").count(), 1);
  await btn("GPU sensors");
  await btn("AI servers");
  await btn("Preferences");
  await btn("Save monitor settings");
  await p.getByText(/Monitor settings saved/).waitFor({ timeout: 4000 });
  await btn("Overview");
  console.log(
    "System charts, logical CPU meters, process table, GPU sensors, server panel and preferences passed.",
  );
  if (process.env.SHOT)
    await p.screenshot({ path: process.env.SHOT, fullPage: true });
  console.log(
    "DFlash, Ollama, local model picker, GPU load controls, CLI endpoint fields and four telemetry plots passed.",
  );
  assert.deepEqual(errors, []);
  console.log(
    "Simulated desktop bridge, graph delta, selection, formula escaping, high score and table passed.",
  );
  await b.close();
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
