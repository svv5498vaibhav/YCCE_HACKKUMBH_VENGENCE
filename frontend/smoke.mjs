// Read-only smoke test of the local demo workspace. Requires running API and Vite.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || "msedge",
  headless: true,
});
try {
  const page = await browser.newPage({
    viewport: { width: 1340, height: 900 },
  });
  page.setDefaultTimeout(16000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("response", (r) => {
    if (r.status() >= 400)
      errors.push(String(r.status()) + " " + new URL(r.url()).pathname);
  });
  const start = "http://127.0.0.1:5173";
  await page.goto(start + "/projects");
  if (process.env.GENEARK_ACCESS_KEY) {
    await page.locator("input[name=key]").fill(process.env.GENEARK_ACCESS_KEY);
    await page.getByRole("button", { name: "Unlock" }).click();
  }
  await page.locator(".project").first().waitFor();
  const api = async (path) => {
    const res = await page.request.get("http://127.0.0.1:8000/api/" + path);
    assert.ok(res.ok());
    return res.json();
  };
  const projects = await api("projects");
  let charts = 0,
    maps = 0,
    demos = 0;
  const tested = new Set();
  for (const project of projects) {
    const data = await api("projects/" + project.id + "/report");
    await page.goto(start + "/projects/" + project.id);
    await page
      .getByText("Project dashboard & reports", { exact: false })
      .click();
    await page.locator(".stages").waitFor();
    assert.equal(await page.locator(".stages a").count(), 7);
    assert.equal(
      await page.locator("select[aria-label='Report project']").inputValue(),
      project.id,
    );
    const downloaded = page.waitForEvent("download");
    await page.getByText("Download project report").click();
    assert.equal(
      (await downloaded).suggestedFilename(),
      "project-" + project.id + ".md",
    );
    if (data.synthetic) {
      await page.locator(".demoFlag").first().waitFor();
      demos++;
    }
    if (data.runs.some((r) => r.status === "completed")) {
      await page.locator(".js-plotly-plot").waitFor();
      charts++;
    }
    for (const route of [
      "datasets",
      "genomics",
      "crispr",
      "population",
      "breeding",
      "ecology",
    ]) {
      if (tested.has(route)) continue;
      if (
        ["genomics", "crispr"].includes(route) &&
        !data.runs.some((r) => r.task === "pairwise_mafft")
      )
        continue;
      if (["population", "breeding"].includes(route) && !data.synthetic)
        continue;
      if (route === "ecology" && !data.runs.some((r) => r.task === "habitat"))
        continue;
      await page.goto(start + "/" + route + "?project=" + project.id);
      await page.locator("main h1,main h2").first().waitFor();
      if (route === "ecology") {
        await page.waitForFunction(
          () =>
            document.querySelector(".leaflet-image-layer")?.naturalWidth > 0,
        );
        maps++;
      }
      if (route === "genomics") {
        await page.locator('a[href^="/genomics/"]').first().click();
        await page.getByText("Alignment report").waitFor();
      }
      if (route === "crispr") await page.getByText("Analysis status").waitFor();
      if (["population", "breeding"].includes(route))
        await page.locator(".demoFlag").first().waitFor();
      tested.add(route);
    }
  }
  assert.equal(tested.size, 6);
  assert.ok(charts && maps && demos);
  await page.setViewportSize({ width: 390, height: 820 });
  await page.goto(start + "/reports");
  await page.locator(".js-plotly-plot").waitFor();
  assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
  assert.deepEqual(errors, []);
  console.log(
    JSON.stringify({
      browser: browser.version(),
      projects: projects.length,
      charts,
      maps,
      demos,
      routes: [...tested],
    }),
  );
} finally {
  await browser.close();
}
