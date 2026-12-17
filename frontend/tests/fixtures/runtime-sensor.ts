// Runtime sensor for browser tests: a test fails when the page it drove threw an uncaught error,
// logged a console error, received an HTTP 5xx response or showed a broken image.
//
//   import { test, expect } from "./fixtures/runtime-sensor";
//
// The browser logs "Failed to load resource ... status of 4xx" for expected refusals (403, 404,
// 410); those are not errors of the page. A test that deliberately provokes another console error
// lists it: test.use({ allowedConsoleErrors: [/expected message/] }).
import { test as base, expect } from "@playwright/test";
import type { Page } from "@playwright/test";

type SensorOptions = { allowedConsoleErrors: RegExp[] };
type Sensor = { problems: string[] };

const EXPECTED_REFUSAL = /Failed to load resource: the server responded with a status of 4\d\d/;

async function brokenImages(page: Page): Promise<string[]> {
  if (page.isClosed()) return [];
  return page
    .evaluate(() =>
      Array.from(document.images)
        .filter((image) => image.complete && image.naturalWidth === 0 && image.getAttribute("src"))
        .map((image) => image.currentSrc || image.src),
    )
    .catch(() => []);
}

export const test = base.extend<SensorOptions & { runtimeSensor: Sensor }>({
  allowedConsoleErrors: [[], { option: true }],
  runtimeSensor: [
    async ({ page, allowedConsoleErrors }, use, testInfo) => {
      const problems: string[] = [];
      page.on("pageerror", (error) => problems.push(`uncaught page error: ${error.message}`));
      page.on("console", (message) => {
        if (message.type() !== "error") return;
        const text = message.text();
        if (EXPECTED_REFUSAL.test(text) || allowedConsoleErrors.some((pattern) => pattern.test(text))) return;
        problems.push(`console error: ${text}`);
      });
      page.on("response", (response) => {
        if (response.status() >= 500) problems.push(`HTTP ${response.status()} from ${response.url()}`);
      });
      const sensor = { problems };
      await use(sensor);
      for (const source of await brokenImages(page)) problems.push(`broken image: ${source}`);
      if (problems.length && testInfo.status === testInfo.expectedStatus) {
        throw new Error(`Runtime sensor found ${problems.length} problem(s):\n- ${problems.join("\n- ")}`);
      }
    },
    { auto: true },
  ],
});

export { expect };
