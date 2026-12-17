// Browser driver for the blind live auditor. Usage: node probe.mjs steps.json
// Reads probe.config.json next to itself ({playwright, browser, base_url}) and prints one JSON
// report: each step's outcome plus every page error, console error, HTTP 5xx and broken image seen.
import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const config = JSON.parse(readFileSync(join(here, "probe.config.json"), "utf8"));
const { chromium } = createRequire(config.playwright)(config.playwright);
const plan = JSON.parse(readFileSync(process.argv[2] ?? "steps.json", "utf8"));

const report = { base_url: config.base_url, steps: [], page_errors: [], console_errors: [], http_5xx: [], broken_images: [] };
const browser = await chromium.launch({ headless: true, ...(config.browser ? { executablePath: config.browser } : {}) });
const [width, height] = plan.viewport ?? [1280, 800];
const context = await browser.newContext({ baseURL: config.base_url, viewport: { width, height } });
const page = await context.newPage();
page.on("pageerror", (e) => report.page_errors.push(e.message));
page.on("console", (m) => {
  if (m.type() === "error" && !/status of 4\d\d/.test(m.text())) report.console_errors.push(m.text());
});
page.on("response", (r) => { if (r.status() >= 500) report.http_5xx.push(`${r.status()} ${r.url()}`); });

const locate = (target) => {
  if (typeof target === "string") return page.getByText(target, { exact: false }).first();
  if (target.role) return page.getByRole(target.role, { name: target.name, exact: target.exact ?? false }).first();
  if (target.label) return page.getByLabel(target.label, { exact: target.exact ?? false }).first();
  if (target.text) return page.getByText(target.text, { exact: target.exact ?? false }).first();
  if (target.css) return page.locator(target.css).first();
  throw new Error(`cannot locate ${JSON.stringify(target)}`);
};

for (const step of plan.steps ?? []) {
  const entry = { step, ok: true };
  try {
    if (step.goto) entry.status = (await page.goto(step.goto, { waitUntil: "networkidle" }))?.status();
    else if (step.click) await locate(step.click).click({ timeout: 8000 });
    else if (step.fill) await locate(step.fill).fill(String(step.fill.value), { timeout: 8000 });
    else if (step.select) await locate(step.select).selectOption(String(step.select.value), { timeout: 8000 });
    else if (step.upload) {
      const file = join(here, step.upload.name);
      writeFileSync(file, step.upload.content ?? "");
      await locate(step.upload).setInputFiles(file, { timeout: 8000 });
    } else if (step.press) await page.keyboard.press(step.press);
    else if (step.reload) entry.status = (await page.reload({ waitUntil: "networkidle" }))?.status();
    else if (step.wait) await page.waitForTimeout(Math.min(Number(step.wait), 15000));
    else if (step.viewport) await page.setViewportSize({ width: step.viewport[0], height: step.viewport[1] });
    else if (step.expect_text) await page.getByText(step.expect_text).first().waitFor({ timeout: 8000 });
    else if (step.screenshot) await page.screenshot({ path: join(here, step.screenshot), fullPage: true });
    else if (step.text) entry.text = (await page.locator(step.text).first().innerText({ timeout: 8000 })).slice(0, 4000);
    await page.waitForLoadState("networkidle", { timeout: 5000 }).catch(() => {});
  } catch (error) {
    entry.ok = false;
    entry.error = String(error.message ?? error).split("\n")[0];
  }
  entry.url = page.url();
  entry.title = await page.title().catch(() => "");
  entry.visible_text = (await page.locator("body").innerText().catch(() => "")).replace(/\s+/g, " ").slice(0, 600);
  report.steps.push(entry);
}
report.broken_images = await page.evaluate(() =>
  Array.from(document.images).filter((i) => i.complete && i.naturalWidth === 0 && i.getAttribute("src")).map((i) => i.src),
).catch(() => []);
await browser.close();
console.log(JSON.stringify(report, null, 1));
