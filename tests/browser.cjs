/* Optional end-to-end check. Run against quartzlab html output or the loopback demo. */
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const target = process.argv[2],
  out = process.argv[3] || "work/browser";
const offline = !target.startsWith("http://127.0.0.1:");
const url = offline ? pathToFileURL(path.resolve(target)).href : target;
fs.mkdirSync(out, { recursive: true });
(async () => {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 960 },
      offline,
      acceptDownloads: true,
    });
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("request", (req) => {
      if (
        /^https?:/.test(req.url()) &&
        (offline || new URL(req.url()).origin !== new URL(url).origin)
      )
        errors.push("unexpected request");
    });
    await page.goto(url, { waitUntil: "load" });
    await page.locator("#work").waitFor({ timeout: 12000 });
    await page.evaluate(() => document.fonts.ready);
    for (const [width, height] of [
      [1440, 960],
      [768, 1024],
      [390, 844],
      [320, 680],
    ]) {
      await page.setViewportSize({ width, height });
      await page.evaluate(
        () =>
          new Promise((ok) =>
            requestAnimationFrame(() => requestAnimationFrame(ok)),
          ),
      );
      const check = await page.evaluate(() => ({
        overflow: document.documentElement.scrollWidth - innerWidth,
        font: document.fonts.check('14px "DM Sans"'),
        graphs: ["spectrum", "waterfall", "clock"].map((id) => {
          const c = document.getElementById(id);
          return [
            c.clientWidth,
            c.clientHeight,
            c
              .getContext("2d")
              .getImageData(0, 0, c.width, c.height)
              .data.some((x) => x > 0),
          ];
        }),
      }));
      console.log(width, check);
      await page.screenshot({
        path: path.join(out, "replay-" + width + ".png"),
        fullPage: true,
      });
      assert.ok(
        check.overflow <= 1 &&
          check.font &&
          check.graphs.every((x) => x[0] > 0 && x[1] > 0 && x[2]),
      );
    }
    await page.setViewportSize({ width: 1440, height: 960 });
    const text = (id) => page.locator("#" + id).innerText();
    assert.equal(await text("index"), "Frame 31");
    await page.locator("#next").click();
    assert.equal(await text("frequency"), "Withheld");
    assert.equal(await text("time"), "4.000 s");
    assert.match(await text("reference"), /Receiver drift/);
    await page.screenshot({
      path: path.join(out, "drift.png"),
      fullPage: true,
    });
    await page.getByRole("button", { name: /Recalibrated/ }).click();
    assert.equal(await text("index"), "Frame 48");
    assert.match(await text("frequency"), /100,001,024/);
    await page.locator("#spectrum").click({ position: { x: 120, y: 90 } });
    await page.locator("#spectrum").click({ position: { x: 300, y: 90 } });
    assert.match(await text("cursor"), /Δ/);
    await page.locator("#clear").click();
    await page.locator("#zoom").selectOption("8");
    await page.locator("#mode").selectOption("hold");
    await page.locator("#waterfall").click({ position: { x: 200, y: 42 } });
    await page.locator("#clock").click({ position: { x: 240, y: 75 } });
    for (const trend of ["source", "drift", "snr", "power", "clock"]) {
      await page.locator("#trend").selectOption(trend);
      assert.ok((await text("rangeLegend")).length);
    }
    await page.locator("#more").click();
    assert.match(await text("body"), /Stream sample/);
    await page.keyboard.press("Escape");
    await page.locator("#play").click();
    await page.waitForFunction(
      (i) => document.querySelector("#index").innerText !== i,
      await text("index"),
    );
    await page.locator("#play").click();
    await page.locator("#export").click();
    for (const ext of ["csv", "json"]) {
      const event = page.waitForEvent("download");
      await page.getByText("Download " + ext.toUpperCase()).click();
      const download = await event;
      const source = fs.readFileSync(await download.path(), "utf8");
      if (ext === "json")
        assert.equal(JSON.parse(source).frames[32].frequency_hz, null);
      else assert.equal(source.trim().split("\n").length, 129);
    }
    await page.locator("#close").click();
    await page.setViewportSize({ width: 390, height: 844 });
    await page.locator("#jump").selectOption("72");
    assert.equal(await text("time"), "9.250 s");
    await page.locator("#info").click();
    assert.match(await text("body"), /2,048/);
    assert.deepEqual(errors, []);
    console.log(
      "Playback, markers, timing, validity, data exports and narrow navigation passed",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
