const { chromium } = require("playwright"),
  assert = require("assert/strict"),
  path = require("path");
(async () => {
  const c = process.env.CHROMIUM_MODULE
    ? (await import(process.env.CHROMIUM_MODULE)).default
    : null;
  const b = await chromium.launch(
    c
      ? {
          executablePath: await c.executablePath(),
          args: [...c.args, "--disable-gpu"],
        }
      : {},
  );
  try {
    const p = await b.newPage({
      viewport: { width: 1400, height: 1000 },
      reducedMotion: "reduce",
    });
    await p.addInitScript(() => {
      window.isTauri = true;
      window.__TAURI_INTERNALS__ = {
        invoke: async (cmd, { action, data }) => {
          if (action === "state")
            return {
              prefs: {},
              builds: {
                "llama-bench": [
                  { sha: "test", version: "b13171", path: "llama-bench.exe" },
                ],
              },
              setupStatus: {
                nvbandwidth: "Source verified · waiting for CUDA Toolkit",
              },
              catalog: ["Model A", "Model B", "Model C"].map((x) => ({
                kind: "GGUF",
                path: "D:\\MODELS\\" + x + ".gguf",
              })),
              system: {
                cpu: "Preview hardware",
                sampled: 1,
                gpus: [1, 3, 7].map((i) => ({
                  uuid: "gpu" + i,
                  name: "NVIDIA GeForce RTX " + (i === 7 ? "4070" : "3090"),
                  bus: "0" + i + ":00.0",
                  total: i === 7 ? 12288 : 24576,
                  used: 512,
                  free: 8192,
                  temp: 42,
                  watts: 12,
                  util: 0,
                })),
              },
              jobs: [],
              runs: [],
              logs: [],
            };
          if (action === "cycle") window.testData = data;
          return true;
        },
      };
    });
    await p.goto("file://" + path.resolve("../preview/index.html"));
    await p.addStyleTag({
      content:
        "*{animation:none!important;transition:none!important;backdrop-filter:none!important}",
    });
    await p.locator(".cyHead").click();
    await p.getByText("Select filtered", { exact: false }).click();
    for (const x of await p.locator(".cyGrid input[type=checkbox]").all())
      await x.check();
    await p.locator('[aria-label="Prompt sweep"]').selectOption("4");
    await p.getByText("Start cycle", { exact: false }).click();
    const data = await p.evaluate(() => window.testData);
    assert.deepEqual(data.groups, [
      ["gpu1"],
      ["gpu3"],
      ["gpu1", "gpu3"],
      ["gpu7"],
    ]);
    assert.equal(data.models.length, 3);
    assert.equal(data.parallelTest, true);
    assert.equal(data.prompts[3], 32768);
    assert.equal(data.formats.length, 4);
    if (process.env.SCREEN)
      await p.locator(".cycleBox").screenshot({ path: process.env.SCREEN });
    for (const width of [760, 390]) {
      await p.setViewportSize({ width, height: 950 });
      assert.equal(
        await p.evaluate(() => document.documentElement.scrollWidth),
        width,
      );
    }
    console.log(
      "Simulated bridge passed. Three files, four device groups, four prompt sizes, conditional launch and four formats.",
    );
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
