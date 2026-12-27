const { chromium } = require("playwright"),
  assert = require("node:assert/strict"),
  path = require("node:path");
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
      viewport: { width: 1340, height: 900 },
      reducedMotion: "reduce",
      deviceScaleFactor: process.env.THUMBS ? 0.32 : 1,
    });
    let errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    await p.goto("file://" + path.resolve("../preview/index.html"));
    await p.addStyleTag({
      content:
        "*{transition:none!important;animation:none!important;backdrop-filter:none!important}.fog{filter:blur(20px)!important}",
    });
    const pick = async (i) => {
      await p.locator(".presetTrigger").evaluate((e) => e.click());
      assert.equal(await p.locator(".choices button").count(), 8);
      await p
        .locator(".choices button")
        .nth(i)
        .evaluate((e) => e.click());
      await p.waitForTimeout(75);
    };
    await p.evaluate(() => document.fonts.ready);
    for (const [i, id] of [
      "glass",
      "analysis",
      "vortex",
      "violet",
      "smoke",
      "amber",
      "lagoon",
      "ice",
    ].entries()) {
      await pick(i);
      assert.equal(await p.locator("main").getAttribute("data-design"), id);
      assert.equal(await p.locator(".face").count(), 16);
      if (process.env.THUMBS)
        await p.screenshot({
          path: "src/covers/" + id + ".jpg",
          quality: 92,
          animations: "disabled",
        });
      else if (process.env.SHOTS)
        await p.screenshot({
          path: "/tmp/checked/" + id + ".jpg",
          quality: 88,
          animations: "disabled",
        });
      if (!process.env.THUMBS) {
        for (const width of [390, 800, 1340]) {
          await p.setViewportSize({ width, height: 900 });
          const w = await p.evaluate(
            () => document.documentElement.scrollWidth,
          );
          assert.equal(w, width, id + " " + width + "px");
        }
      }
      console.log(id, "passed");
    }
    if (!process.env.THUMBS) {
      await p.waitForTimeout(350);
      await p.reload();
      await p.waitForTimeout(320);
      assert.equal(await p.locator("main").getAttribute("data-design"), "ice");
      await p.locator(".presetTrigger").click();
      assert(
        await p
          .locator(".choices img")
          .evaluateAll((xs) => xs.every((x) => x.naturalWidth > 200)),
      );
      if (process.env.SHOTS)
        await p.screenshot({ path: "/tmp/checked/gallery.jpg", quality: 92 });
      await p.keyboard.press("Escape");
      await pick(1);
      await p.locator(".targetCards button").nth(2).click();
      assert.equal(
        await p.locator('.targetCards button[aria-pressed="true"]').count(),
        1,
      );
      await p.locator(".face").nth(1).click();
      assert.equal(await p.locator('.device[aria-pressed="true"]').count(), 1);
      await p.locator(".presetTrigger").click();
      await p.locator(".choices button").nth(2).click();
      assert.equal(await p.locator('.device[aria-pressed="true"]').count(), 1);
      console.log(
        "Reload, thumbnails, Escape, single-card selection, form preservation passed.",
      );
    }
    assert.deepEqual(errors, []);
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
