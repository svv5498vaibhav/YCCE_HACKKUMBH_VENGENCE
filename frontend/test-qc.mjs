// Exercise the production UI with synthetic API responses and no workspace data.
import assert from "node:assert/strict";
import { test } from "node:test";
import { chromium } from "playwright-core";
import { preview } from "vite";

test("dataset evidence and QC report states", async (t) => {
  const server = await preview({ preview: { host: "127.0.0.1", port: 0 } });
  t.after(() => server.close());
  const origin = server.resolvedUrls.local[0];
  const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || "msedge" });
  t.after(() => browser.close());
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  const file = { id: "fixture", project_id: "project", format: "fasta", filename: "synthetic.fa",
    attributes: { origin: "synthetic" }, size_bytes: 12, source: "Synthetic test fixture" };
  let report;
  let waitForRelease;
  await page.route(url => url.pathname === "/session" || url.pathname.startsWith("/api/"), async route => {
    const path = new URL(route.request().url()).pathname;
    let payload;
    if (path === "/session") payload = { locked: false };
    else if (path === "/api/projects") payload = [{ id: "project", name: "Synthetic test project" }];
    else if (path === "/api/datasets") payload = [file];
    else if (path === "/api/datasets/fixture") payload = file;
    else if (path.endsWith("/report")) {
      await waitForRelease;
      payload = report;
    } else return route.abort();
    await route.fulfill({ contentType: "application/json", body: JSON.stringify(payload) });
  });
  const envelope = { dataset: { id: file.id, integrity: "verified" } };
  for (const [name, qc, message] of [
    ["missing QC", undefined, "QC report not available"],
    ["null QC", null, "QC report not available"],
    ["old API without summary", { status: "valid" }, "QC report not available"],
    ["null summary", { summary: null }, "QC report not available"],
    ["malformed metrics", { summary: { records: {}, ambiguous: -1 } }, "QC report not available"],
    ["pending", { status: "queued" }, "QC validation is pending."],
    ["failed", { status: "failed" }, "QC validation failed."],
  ]) {
    await t.test(name, async () => {
      report = { ...envelope, qc };
      await page.goto(origin + "crispr");
      await page.getByText(message, { exact: true }).waitFor();
      assert.equal(await page.getByText("FASTA records", { exact: true }).count(), 0);
      await page.getByText("Open dataset", { exact: true }).waitFor();
    });
  }
  await t.test("loading, partial summary, recorded zero", async () => {
    let release;
    waitForRelease = new Promise(resolve => { release = resolve; });
    report = { ...envelope, qc: { status: "warning", summary: { records: 1, ambiguous: 0 } } };
    await page.goto(origin + "crispr");
    try { await page.getByText("Checking file integrity", { exact: false }).waitFor(); }
    finally { release(); }
    await page.getByText("FASTA records", { exact: true }).waitFor();
    const metric = label => page.locator("dl div").filter({ has: page.getByText(label, { exact: true }) }).locator("dd").innerText();
    assert.equal(await metric("FASTA records"), "1");
    assert.equal(await metric("Ambiguous symbols"), "0");
    assert.equal(await metric("Duplicate record IDs"), "Unspecified");
  });
  await t.test("malformed envelope, retry and empty report", async () => {
    report = {};
    await page.goto(origin + "crispr");
    await page.getByText("The API returned an invalid dataset report.", { exact: false }).waitFor();
    report = null;
    await page.getByRole("button", { name: "Retry" }).click();
    await page.getByText("QC report not available", { exact: true }).waitFor();
  });
  await t.test("valid summary and recovery from an unexpected render exception", async () => {
    const timestamp = "2001-02-03T04:05:06Z";
    report = { ...envelope, generated_at: timestamp, qc: { status: "valid",
      summary: { records: 1, molecule: "DNA", total_length: 12, ambiguous: 0, duplicates: 0 } } };
    await page.addInitScript(stamp => {
      const format = Date.prototype.toLocaleString;
      Date.prototype.toLocaleString = function (...args) {
        if (this.valueOf() === Date.parse(stamp) && !sessionStorage.getItem("allow-date"))
          throw Error("Synthetic render failure");
        return format.apply(this, args);
      };
    }, timestamp);
    await page.goto(origin + "crispr");
    await page.getByText("Unable to display this dataset report.", { exact: false }).waitFor();
    await page.evaluate(() => sessionStorage.setItem("allow-date", "1"));
    await page.getByRole("button", { name: "Retry" }).click();
    await page.getByText("DNA", { exact: true }).waitFor();
    await page.getByText("valid", { exact: true }).waitFor();
  });
  await t.test("legacy dataset detail", async () => {
    file.attributes.qc = { status: "warning", summary: null, warnings: null };
    await page.goto(origin + "datasets/fixture");
    await page.getByText("QC report not available", { exact: true }).waitFor();
  });
  assert.deepEqual(errors, []);
});
