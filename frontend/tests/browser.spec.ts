import { test as base, expect } from "@playwright/test";
import type { BrowserContext, Page } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { gunzipSync } from "node:zlib";
import { execFile } from "node:child_process";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { boardChanges } from "../src/board-changes";
import { createHmac } from "node:crypto";

type UseSession = (page: Page, username: string) => Promise<void>;
type Cookies = Awaited<ReturnType<BrowserContext["cookies"]>>;

async function accountLink(command: "verification_link" | "password_reset_link", email: string) {
  const { stdout } = await promisify(execFile)(
    "backend/.venvs/web/bin/python",
    ["backend/webapp/manage.py", command, email, "--reason", "Browser fixture delivery"],
    { cwd: fileURLToPath(new URL("../..", import.meta.url)) },
  );
  return stdout.trim();
}

const test = base.extend<{}, { useSession: UseSession }>({
  useSession: [async ({ browser }, use, worker) => {
    const sessions = new Map<string, Cookies>();
    await use(async (page, username) => {
      let cookies = sessions.get(username);
      if (!cookies) {
        const context = await browser.newContext({ baseURL: worker.project.use.baseURL });
        try {
          const session = await context.request.get("/api/v1/auth/session/");
          const login = await context.request.post("/api/v1/auth/login/", {
            data: { username, password: "test-fixture-passphrase" },
            headers: { "X-CSRFToken": (await session.json()).csrf },
          });
          expect(login.ok()).toBe(true);
          cookies = await context.cookies();
          sessions.set(username, cookies);
        } finally {
          await context.close();
        }
      }
      await page.context().addCookies(cookies);
    });
  }, { scope: "worker" }],
});

test("public landing is responsive, keyboard accessible and clearly labels its illustration", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", {
      name: "YOUR CODE. YOUR STRATEGY. THEIR PROBLEM.",
    }),
  ).toBeVisible();
  await expect(
    page.getByText("Illustrated arena. Real matches are visible"),
  ).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(
    page.getByRole("link", { name: "Skip to content" }),
  ).toBeFocused();
  await page.keyboard.press("Tab");
  await page.screenshot({
    path: test.info().outputPath("landing-desktop.png"),
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(
    page.getByRole("link", { name: "Competition console", exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: test.info().outputPath("landing-mobile.png"),
    fullPage: true,
  });
});

test("participant signs in, sees recorded analytics and opens a match dispute", async ({
  page,
  browser,
  useSession,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/#console");
  await page.getByLabel("Email or username", { exact: true }).fill("captain-a");
  await page
    .getByLabel("Password", { exact: true })
    .fill("test-fixture-passphrase");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "The match room" }),
  ).toBeVisible();
  await expect(
    page.getByRole("option", { name: "QA FIXTURE — not a real competition" }),
  ).toBeAttached();
  await page.getByRole("link", { name: "Analytics", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Beyond the scoreboard" }),
  ).toBeVisible();
  await expect(
    page
      .getByRole("table", { name: "Team performance" })
      .getByRole("rowheader", { name: "ta", exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: test.info().outputPath("analytics-desktop.png"),
    fullPage: true,
  });
  await page
    .getByRole("link", { name: "Match disputes", exact: true })
    .click();
  await page
    .getByLabel("Title", { exact: true })
    .fill("Browser fixture review");
  await page
    .getByLabel("What should staff review?")
    .fill("Review the recorded local fixture match.");
  await page.getByRole("button", { name: "Open dispute", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Browser fixture review", exact: true }),
  ).toBeVisible();
  await page.getByLabel("Add a comment").fill("Additional fixture context.");
  await page.getByRole("button", { name: "Send comment" }).click();
  await expect(
    page.getByText("Additional fixture context.", { exact: true }),
  ).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: test.info().outputPath("disputes-mobile.png"),
    fullPage: true,
  });

  const organizer = await browser.newPage({ baseURL: new URL(page.url()).origin });
  try {
    await useSession(organizer, "organizer");
    await organizer.goto("/dashboard");
    await organizer.getByLabel("Tournament", { exact: true }).selectOption("cup");
    const openings = organizer.getByRole("region", { name: "Dispute notices" });
    await expect(openings.getByText("Dispute opened", { exact: true })).toBeVisible();
    await expect(openings.getByText("Browser fixture review", { exact: true })).toBeVisible();
    await organizer.getByRole("link", { name: "Staff notices" }).click();
    const filing = organizer.getByRole("region", { name: "Staff notices inbox" }).getByRole("listitem")
      .filter({ hasText: "Browser fixture review" });
    await expect(filing.getByRole("heading", { name: "Dispute opened" })).toBeVisible();
    await expect(filing.getByText("Additional fixture context.")).toHaveCount(0);
    await filing.getByRole("link", { name: "View match disputes" }).click();
    await expect(organizer).toHaveURL("/tournaments/cup/disputes");
    await organizer.getByRole("button", { name: /Browser fixture review/ }).click();
    await organizer.getByLabel("Reason / resolution").fill("Checking the recorded game.");
    const decision = organizer.waitForResponse((response) =>
      response.request().method() === "POST" && response.url().includes("/disputes/"));
    await organizer.getByRole("button", { name: "Record review decision" }).click();
    expect((await decision).ok()).toBe(true);
  } finally {
    await organizer.close();
  }

  await page.getByRole("link", { name: "Dashboard", exact: true }).click();
  const reviews = page.getByRole("region", { name: "Dispute notices" });
  await expect(reviews.getByText("Review updated", { exact: true })).toBeVisible();
  await expect(reviews.getByText("Browser fixture review", { exact: true })).toBeVisible();
  await expect(reviews.getByText("Checking the recorded game.")).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await reviews.getByRole("link", { name: "Open match disputes" }).click();
  await expect(page).toHaveURL("/tournaments/cup/disputes");
  await page.getByRole("button", { name: /Browser fixture review/ }).click();
  await expect(page.getByText("Checking the recorded game.")).toBeVisible();

  await page.getByRole("link", { name: "Notifications", exact: true }).click();
  const notice = page.getByRole("region", { name: "Inbox" }).getByRole("listitem")
    .filter({ hasText: "A match dispute was updated" });
  await expect(notice.getByRole("heading", { name: "A match dispute was updated" })).toBeVisible();
  await expect(notice.getByText("Checking the recorded game.")).toHaveCount(0);

  await page
    .getByRole("link", { name: "Bot submissions", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Your next contender" }),
  ).toBeVisible();
  await expect(
    page.getByText("biohelpers / 1.0.0", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Back to the arena." }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});

test("Admin sees paused-match incidents, dead jobs and recent audit", async ({
  page,
  useSession,
}) => {
  await useSession(page, "admin");
  await page.goto("/#console");
  await page.getByRole("link", { name: "Operations", exact: true }).click();
  await expect(page).toHaveURL("/admin");
  await expect(page.getByRole("heading", { name: "Operations", exact: true })).toBeVisible();
  const match = page.getByRole("table", { name: "Open incidents" }).getByRole("row", { name: /paused-fixture/ });
  await expect(match.getByRole("rowheader")).toHaveText("retry cap reached");
  await expect(match.getByRole("cell", { name: "1", exact: true })).toBeVisible();
  await expect(match.getByRole("cell", { name: "Pending", exact: true })).toBeVisible();
  const job = page.getByRole("table", { name: "Dead jobs" }).getByRole("row", { name: /run round/ });
  await expect(job.getByRole("cell", { name: "1", exact: true })).toBeVisible();
  const refresh = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/v1/admin/operations/");
  await page.getByRole("button", { name: "Refresh operations" }).click();
  const response = await refresh;
  expect(response.ok()).toBe(true);
  const { status } = await response.json();
  const worker = page.getByRole("table", { name: "Worker queue" });
  const email = page.getByRole("table", { name: "Email delivery" });
  for (const [label, count] of [
    ["Queued", status.queue.queued], ["Running", status.queue.running],
    ["Completed", status.queue.done], ["Dead", status.queue.dead],
  ]) {
    await expect(worker.getByRole("row", { name: `${label} ${count}` })).toBeVisible();
  }
  for (const [label, count] of [
    ["Pending", status.email.pending], ["Sending", status.email.sending],
    ["Sent", status.email.sent], ["Failed", status.email.failed], ["Skipped", status.email.skipped],
  ]) {
    await expect(email.getByRole("row", { name: `${label} ${count}` })).toBeVisible();
  }
  await expect(
    page.getByRole("heading", { name: "Recent audit events" }),
  ).toBeVisible();
  await page.screenshot({
    path: test.info().outputPath("operations-desktop.png"),
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  const incidents = page.getByRole("region", { name: "Open incidents" });
  await incidents.focus();
  await expect(incidents).toBeFocused();
  await incidents.press("ArrowRight");
  await expect.poll(() => incidents.evaluate((element) => element.scrollLeft)).toBeGreaterThan(0);
  await page.screenshot({ path: test.info().outputPath("operations-mobile.png"), fullPage: true });

  const resume = match.getByRole("button", { name: "Resume match" });
  await resume.click();
  const reason = page.getByRole("textbox", { name: "Recovery reason" });
  await expect(reason).toBeFocused();
  await page.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(resume).toBeFocused();
  await resume.click();
  await reason.fill("Restored the fixture worker.");
  await page.getByRole("button", { name: "Confirm resume" }).click();
  await expect(page.getByText(/Round queued as job j\d+/)).toBeVisible();
  await expect(match).toHaveCount(0);

  await job.getByRole("button", { name: "Revive job" }).click();
  await reason.fill("Restored the fixture engine.");
  await page.getByRole("button", { name: "Confirm revival" }).click();
  await expect(page.getByText(/Job j\d+ returned to the queue/)).toBeVisible();
  await expect(job).toHaveCount(0);
  const dead = page.getByRole("table", { name: "Dead jobs" });
  await expect(dead.getByRole("rowheader")).toHaveCount(1);
  await expect(dead.getByRole("row", { name: /check submission/ })).toBeVisible();

  const lost = page.getByRole("table", { name: "Open incidents" }).getByRole("row", { name: /close-fixture/ });
  await lost.getByRole("button", { name: "Close incident" }).click();
  await page.getByRole("textbox", { name: "Closing reason" }).fill("The fixture replay is gone for good.");
  await page.getByRole("button", { name: "Confirm closing" }).click();
  await expect(page.getByText("Incident closed.")).toBeVisible();
  await expect(lost).toHaveCount(0);
});

test("participant sees tournament notices and manages a private inbox on mobile", async ({ page, browser }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL("/login");
  await page.getByRole("textbox", { name: "Email or username", exact: true }).waitFor();
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
  await page.screenshot({ path: test.info().outputPath("sign-in-desktop.png"), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("sign-in-mobile.png"), fullPage: true });
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.getByLabel("Email or username", { exact: true }).fill("captain-a");
  await page.getByLabel("Password", { exact: true }).fill("test-fixture-passphrase");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL("/dashboard");
  await page.goto("/login");
  await expect(page).toHaveURL("/dashboard");
  await expect(page.getByRole("heading", { name: "Dashboard", exact: true })).toBeVisible();
  await expect(page.getByText("Registration deadline", { exact: true })).toBeVisible();
  await expect(page.getByText("Submission deadline", { exact: true })).toBeVisible();
  await expect(page.getByText(/^Timezone /)).toBeVisible();
  const preview = page.getByRole("region", { name: "Tournament notices" });
  await expect(preview.getByRole("heading", { name: "Fixture notice 22" })).toBeVisible();
  await expect(preview.getByText("Historical fixture notice")).toHaveCount(0);
  await preview.getByRole("link", { name: "Open inbox" }).click();
  await expect(page).toHaveURL(/\/notifications$/);
  await page.setViewportSize({ width: 390, height: 844 });
  const inbox = page.getByRole("region", { name: "Inbox" });
  await expect(inbox.getByRole("heading", { name: "Historical fixture notice" })).toBeVisible();
  const initialFeed = await page.request.get("/api/v1/notifications/?limit=1");
  expect(initialFeed.ok()).toBe(true);
  const { total, unread: initialUnread } = await initialFeed.json();
  expect(total).toBeGreaterThan(20);
  await expect(inbox.getByText(`${initialUnread} unread`, { exact: true })).toBeVisible();
  const prefs = page.getByRole("checkbox", { name: "Email notifications" });
  await expect(prefs).toBeChecked();
  await prefs.focus();
  await page.keyboard.press("Space");
  await expect(page.getByText("Email notifications disabled.")).toBeVisible();
  await expect(prefs).not.toBeChecked();
  await expect(prefs).toBeFocused();
  await expect(page.getByText("Dashboard notifications are always on.")).toBeVisible();

  const newer = inbox.getByRole("button", { name: "Previous", exact: true });
  const older = inbox.getByRole("button", { name: "Next", exact: true });
  await older.focus();
  await page.keyboard.press("Enter");
  const pages = inbox.getByRole("navigation", { name: "Notification pages" });
  await expect(pages.getByRole("status")).toHaveText(`21–${total} of ${total}`);
  await expect(inbox.getByRole("heading", { name: "Fixture notice 01" })).toBeVisible();
  await expect(older).toBeFocused();
  await expect(older).toBeDisabled();
  await expect(older).toBeInViewport();
  await page.keyboard.press("Shift+Tab");
  await expect(newer).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(pages.getByRole("status")).toHaveText(`1–20 of ${total}`);
  await expect(newer).toBeFocused();
  await expect(newer).toBeDisabled();
  await expect(newer).toBeInViewport();
  const refresh = inbox.getByRole("button", { name: "Refresh", exact: true });
  await refresh.focus();
  await page.keyboard.press("Enter");
  await expect(pages.getByRole("status")).toHaveText(`1–20 of ${total}`);
  await expect(refresh).toBeFocused();
  const row = inbox.getByRole("listitem").filter({ hasText: "Fixture notice 22" });
  await row.getByRole("button", { name: "Mark read", exact: true }).click();
  await expect(row.getByRole("button", { name: "Mark unread", exact: true })).toBeVisible();

  await page.reload();
  await expect(prefs).not.toBeChecked();
  await expect(row.getByRole("button", { name: "Mark unread", exact: true })).toBeVisible();
  const unread = inbox.getByRole("button", { name: "Unread", exact: true });
  await unread.focus();
  await page.keyboard.press("Enter");
  await expect(unread).toHaveAttribute("aria-pressed", "true");
  await expect(inbox.getByText(`${initialUnread - 1} unread`, { exact: true })).toBeVisible();
  await expect(row).toHaveCount(0);

  await inbox.getByRole("button", { name: "All", exact: true }).click();
  await row.getByRole("button", { name: "Mark unread", exact: true }).click();
  await expect(inbox.getByText(`${initialUnread} unread`, { exact: true })).toBeVisible();
  await prefs.click();
  await expect(page.getByText("Email notifications enabled.")).toBeVisible();
  await expect(prefs).toBeChecked();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("inbox-mobile.png"), fullPage: true });
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(row).toHaveCount(0);

  const other = await browser.newPage();
  await other.goto(new URL("/notifications", page.url()).href);
  await other.getByLabel("Email or username", { exact: true }).fill("captain-b");
  await other.getByLabel("Password", { exact: true }).fill("test-fixture-passphrase");
  await other.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(other.getByText("Fixture notice 22")).toHaveCount(0);
  const result = other.getByRole("listitem").filter({ hasText: /tb (won|lost) round 1 against ta/ });
  await result.getByRole("button", { name: "Mark read", exact: true }).click();
  await expect(result.getByRole("button", { name: "Mark unread", exact: true })).toBeVisible();
  const inboxResult = result.getByRole("link", { name: "View match result" });
  await expect(inboxResult).toHaveAttribute("href", /^\/matches\/[^/]+$/);
  const href = await inboxResult.getAttribute("href");
  const resultUrl = new URL(href!, other.url()).href;
  await other.getByRole("link", { name: "Dashboard", exact: true }).click();
  await other.getByLabel("Tournament", { exact: true }).selectOption("cup");
  const dashboardResult = other.getByRole("region", { name: "Tournament notices" })
    .getByRole("link", { name: "View match result" });
  await expect(dashboardResult).toHaveAttribute("href", href!);
  await dashboardResult.focus();
  await other.keyboard.press("Enter");
  await expect(other).toHaveURL(resultUrl);
  await expect(other.getByRole("region", { name: "Series result" })).toBeVisible();
  await expect(other.getByRole("region", { name: "Games in this series" }).getByText("Selected game", { exact: true })).toBeVisible();
  await other.close();
});

test("notifications deep link keeps unlinked accounts out of the personal feed", async ({ page }) => {
  await page.goto("/notifications");
  await page.getByLabel("Email or username", { exact: true }).fill("outsider");
  await page.getByLabel("Password", { exact: true }).fill("test-fixture-passphrase");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("alert")).toHaveText(
    "Notifications are available to signed-in participants with a linked tournament account.",
  );
  await expect(page.getByRole("checkbox", { name: "Email notifications" })).toHaveCount(0);
  await page.goto("/account/settings");
  await expect(page.getByRole("alert")).toHaveText(
    "Notifications are available to signed-in participants with a linked tournament account.",
  );
  await expect(page.getByRole("checkbox", { name: "Email notifications" })).toHaveCount(0);
});

test("account settings shares the linked participant's email preference with the inbox", async ({ page, useSession }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await useSession(page, "captain-a");
  await page.goto("/account/settings");
  await expect(page).toHaveURL("/account/settings");
  await expect(page.getByRole("heading", { name: "Account settings", exact: true })).toBeVisible();
  const toggle = page.getByRole("checkbox", { name: "Email notifications" });
  await expect(toggle).toBeChecked();
  await toggle.focus();
  await page.keyboard.press("Space");
  await expect(page.getByText("Email notifications disabled.")).toBeVisible();
  await expect(toggle).not.toBeChecked();
  await expect(page.getByText("Dashboard notifications are always on.")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("account-settings-mobile.png"), fullPage: true });
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.screenshot({ path: test.info().outputPath("account-settings-desktop.png"), fullPage: true });

  await page.getByRole("link", { name: "Notifications", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Fixture notice 22" })).toBeVisible();
  await expect(toggle).not.toBeChecked();
  await toggle.click();
  await expect(page.getByText("Email notifications enabled.")).toBeVisible();
  await page.getByRole("link", { name: "Account settings", exact: true }).click();
  await expect(toggle).toBeChecked();
});

test("a signed-in account changes its password and keeps only this session", async ({ page, browser }) => {
  const signIn = async (target: typeof page, password: string) => {
    await target.goto("/login");
    await target.getByLabel("Email or username", { exact: true }).fill("password-fixture");
    await target.getByLabel("Password", { exact: true }).fill(password);
    await target.getByRole("button", { name: "Sign in", exact: true }).click();
  };
  const context = await browser.newContext();
  const other = await context.newPage();
  try {
    for (const target of [page, other]) {
      await signIn(target, "test-fixture-passphrase");
      // Leaving the page before sign-in answers would cancel it.
      await expect(target).toHaveURL(/\/dashboard$/);
    }
    await page.goto("/account/settings");
    const current = page.getByLabel("Current password", { exact: true });
    const next = page.getByLabel("New password", { exact: true });
    const repeat = page.getByLabel("Repeat new password", { exact: true });
    const change = page.getByRole("button", { name: "Change password" });
    await current.fill("test-fixture-passphrase");
    await next.fill("replacement-fixture-passphrase");
    await repeat.fill("replacement-fixture-passphrasf");
    await change.press("Enter");
    await expect(page.getByRole("alert").filter({ hasText: "do not match" })).toBeVisible();
    await repeat.fill("replacement-fixture-passphrase");
    await change.press("Enter");
    await expect(page.getByText("Password changed. Other signed-in sessions of this account have ended."))
      .toBeVisible();
    await expect(page.getByRole("heading", { name: "Change password" })).toBeFocused();
    await expect(current).toHaveValue("");

    await page.reload();
    await expect(page.getByRole("heading", { name: "Change password" })).toBeVisible();
    await other.reload();
    await expect(other.getByRole("button", { name: "Sign in", exact: true })).toBeVisible();
    await signIn(other, "replacement-fixture-passphrase");
    await expect(other.getByRole("button", { name: "Sign in", exact: true })).toHaveCount(0);
  } finally {
    await context.close();
  }
});

test("private console opens by keyboard and guards a direct Operations link", async ({ page }) => {
  const adminRequests: string[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname === "/api/v1/admin/operations/") adminRequests.push(request.url());
  });
  await page.goto("/#operations");
  await page.getByLabel("Email or username", { exact: true }).fill("captain-a");
  await page.getByLabel("Password", { exact: true }).fill("test-fixture-passphrase");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("alert")).toHaveText("Admin access is required to open Operations.");
  await expect(page.getByRole("link", { name: "Operations", exact: true })).toHaveCount(0);
  await expect(page).toHaveURL(/#operations$/);

  await page.setViewportSize({ width: 390, height: 844 });
  const skip = page.getByRole("link", { name: "Skip to content" });
  await page.keyboard.press("Tab");
  await expect(skip).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
  await expect(page).toHaveURL(/#operations$/);
  await page.getByRole("link", { name: "Open Dashboard" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard", exact: true })).toBeVisible();
  await page.goto("/admin");
  await expect(page.getByRole("alert")).toHaveText("Admin access is required to open Operations.");
  expect(adminRequests).toEqual([]);
});

test("staff notification route is guarded before fetching a participant inbox", async ({ page, useSession }) => {
  const privateRequests: string[] = [];
  page.on("request", (request) => {
    if (["/api/v1/notifications/", "/api/v1/me/notification-preferences/"].includes(new URL(request.url()).pathname)) {
      privateRequests.push(request.url());
    }
  });
  await useSession(page, "organizer");
  await page.goto("/notifications");
  await expect(page.getByRole("alert")).toHaveText("Notifications are available to linked participant accounts.");
  await expect(page.getByRole("link", { name: "Notifications", exact: true })).toHaveCount(0);
  await page.goto("/account/settings");
  await expect(page.getByRole("heading", { name: "Change password" })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "Email notifications" })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Delete account" })).toHaveCount(0);
  expect(privateRequests).toEqual([]);
});

test("staff notices require a staff account before fetching the inbox", async ({ page, useSession }) => {
  const staffRequests: string[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname === "/api/v1/staff/notifications/") staffRequests.push(request.url());
  });
  await useSession(page, "captain-a");
  await page.goto("/staff/notifications");
  await expect(page.getByRole("alert")).toHaveText("Tournament staff access is required to view staff notices.");
  await expect(page.getByRole("link", { name: "Staff notices" })).toHaveCount(0);
  expect(staffRequests).toEqual([]);
});

test("console navigation reveals the current section and moves keyboard focus to the page", async ({ page, useSession }) => {
  await useSession(page, "admin");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/admin/manage-tournaments/cup/teams");
  const nav = page.getByRole("navigation", { name: "Console", exact: true });
  const manage = nav.getByRole("link", { name: "Manage tournaments", exact: true });
  await expect(manage).toHaveAttribute("aria-current", "location");
  await expect(manage).toBeInViewport({ ratio: 1 });
  const signOut = page.getByRole("button", { name: "Sign out", exact: true });
  const target = await signOut.boundingBox();
  expect(target?.height).toBeGreaterThanOrEqual(24);
  expect(target?.width).toBeGreaterThanOrEqual(24);
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
  await page.screenshot({ path: test.info().outputPath("console-navigation-mobile.png"), fullPage: true });

  const operations = nav.getByRole("link", { name: "Operations", exact: true });
  await operations.focus();
  await expect(operations).toBeFocused();
  await operations.press("Enter");
  await expect(page).toHaveURL("/admin");
  await expect(page.getByRole("main")).toBeFocused();
  await expect(operations).toHaveAttribute("aria-current", "page");
  await expect(operations).toBeInViewport({ ratio: 1 });
  await page.setViewportSize({ width: 1280, height: 560 });
  await expect(operations).toBeInViewport({ ratio: 1 });
  await expect(page.getByRole("button", { name: "Sign out" })).toBeInViewport({ ratio: 1 });
  await page.screenshot({ path: test.info().outputPath("console-navigation-desktop.png"), fullPage: true });
});

test("resizing the current console link keeps the keyboard-focused link visible", async ({ page, useSession }) => {
  await useSession(page, "admin");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/admin/manage-tournaments/cup/teams");
  const nav = page.getByRole("navigation", { name: "Console", exact: true });
  const current = nav.getByRole("link", { name: "Manage tournaments", exact: true });
  await expect(current).toBeInViewport({ ratio: 1 });
  const focused = nav.getByRole("link", { name: "Dashboard", exact: true });
  await focused.focus();
  await expect(focused).toBeInViewport({ ratio: 1 });
  await current.evaluate((element) => new Promise<void>((resolve) => {
    const observer = new ResizeObserver(() => {
      observer.disconnect();
      requestAnimationFrame(() => resolve());
    });
    observer.observe(element);
    (element as HTMLElement).style.width = `${element.getBoundingClientRect().width + 32}px`;
  }));
  await expect(focused).toBeFocused();
  await expect(focused).toBeInViewport({ ratio: 1 });
});

test("a failed API request shows its server request ID with the message", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email or username", { exact: true }).fill("captain-a");
  await page.getByLabel("Password", { exact: true }).fill("incorrect-test-password");
  const failedLogin = page.waitForResponse((response) => new URL(response.url()).pathname === "/api/v1/auth/login/");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  const response = await failedLogin;
  expect(response.status()).toBe(401);
  const requestId = response.headers()["x-request-id"];
  expect(requestId).toMatch(/^req_[0-9a-f]{32}$/);
  await expect(page.getByRole("alert")).toHaveText(`Invalid username or password. Request ID ${requestId}.`);
  await expect(page.getByRole("alert")).toHaveCSS("color", "rgb(139, 48, 42)");
  await expect(page).toHaveURL("/login");
});

test("team and submission deep links show the selected roster and current deadline", async ({ page }) => {
  await page.goto("/participant/team");
  await page.getByLabel("Email or username", { exact: true }).fill("captain-b");
  await page.getByLabel("Password", { exact: true }).fill("test-fixture-passphrase");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "My team", exact: true })).toBeVisible();
  await expect(page.getByText("Eliminated", { exact: true })).toBeVisible();
  const members = page.getByRole("table", { name: "Verified team members" });
  await expect(members.getByRole("cell", { name: "Captain" })).toBeVisible();
  await expect(page.getByText("a@uni.edu")).toHaveCount(0);

  await page.getByRole("link", { name: "Bot submissions" }).click();
  await expect(page).toHaveURL(/\/participant\/submissions$/);
  await expect(page.getByText("Submissions are locked. The deadline has passed.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Download v1" })).toBeVisible();
  await page.getByLabel("Tournament", { exact: true }).selectOption("upload-fixture");
  await expect(page.getByText("Only the team captain can upload a bot.")).toBeVisible();
  await expect(page.getByLabel("Python bot or bundle")).toHaveCount(0);
  await page.getByRole("link", { name: "My team" }).click();
  await expect(page.getByRole("heading", { name: "Fixture Upload Team" })).toBeVisible();
  await expect(members.getByRole("cell", { name: "member", exact: true })).toBeVisible();
  await expect(page.getByText("Awaiting bracket draw", { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("captain sees an invalid upload and queued validation without losing the active bot", async ({ page, useSession }) => {
  await useSession(page, "captain-a");
  await page.goto("/participant/submissions");
  await page.getByLabel("Tournament", { exact: true }).selectOption("upload-fixture");
  const history = page.getByRole("region", { name: "Submission history" });
  await expect(history.getByText("Active version: v1")).toBeVisible();
  const file = page.getByLabel("Python bot or bundle");
  const upload = page.getByRole("button", { name: "Upload for validation" });
  await file.setInputFiles({ name: "bot.py", mimeType: "text/x-python", buffer: Buffer.from("def broken(") });
  await upload.click();
  const rejected = history.getByRole("row").filter({ has: page.getByRole("rowheader", { name: "v2" }) });
  await rejected.locator("summary").click();
  await expect(rejected.getByText(/Line 1:/)).toBeVisible();
  await expect(history.getByText("Active version: v1")).toBeVisible();

  await file.setInputFiles({
    name: "bot.py", mimeType: "text/x-python", buffer: Buffer.from("def turn():\n    return None\n"),
  });
  await upload.click();
  await expect(page.getByText("Version 3 queued for validation.")).toBeVisible();
  await expect(history.getByText("Queued for validation", { exact: true })).toBeVisible();
  await history.getByRole("button", { name: "Refresh submissions" }).click();
  await expect(history.getByText("Active version: v1")).toBeVisible();
});

test("a participant opens one tournament's overview by its address", async ({ page, useSession }) => {
  await useSession(page, "captain-a");
  await page.goto("/participant/tournaments/cup");
  await expect(page.getByRole("heading", { name: "Tournament overview", level: 1 })).toBeVisible();
  await expect(page.getByRole("combobox", { name: "Tournament" })).toHaveValue("cup");
  await expect(page.getByText("Submission deadline", { exact: true })).toBeVisible();

  await page.goto("/participant/tournaments/no-such-cup");
  await expect(page.getByText("This tournament is unavailable.")).toBeVisible();
  await expect(page.getByText("Submission deadline", { exact: true })).toHaveCount(0);
  await page.getByRole("combobox", { name: "Tournament" }).selectOption("cup");
  await expect(page).toHaveURL("/dashboard");
});

test("a participant can read the bracket's maps and final tie-break order by keyboard", async ({ page, useSession }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await useSession(page, "captain-a");
  await page.goto("/participant/tournaments/cup/bracket");
  const summary = page.getByText("Maps and tie-break order", { exact: true });
  await summary.focus();
  await page.keyboard.press("Enter");
  const maps = page.locator("details.bracket-maps");
  await expect(maps.getByText("one", { exact: true })).toBeVisible();
  await expect(maps.getByRole("listitem")).toHaveText(["two", "three", "four"]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("live polling waits for each response and clears the board on denied access", async ({ page, useSession }) => {
  await useSession(page, "captain-a");
  const startedAt = Date.now();
  await page.clock.install({ time: startedAt });
  await page.clock.pauseAt(startedAt + 60_000);
  let polls = 0;
  let releaseFirst = () => {};
  const firstResponse = new Promise<void>((resolve) => { releaseFirst = resolve; });
  await page.route("**/api/v1/tournaments/cup/live/", async (route) => {
    const number = ++polls;
    if (number === 1) await firstResponse;
    if (number === 2) {
      await route.fulfill({ status: 404, json: { error: { message: "This tournament is unavailable." } } });
      return;
    }
    // Leave one request pending to exercise the browser's timeout and retry.
    if (number === 4) return;
    const response = await route.fetch();
    const data = await response.json();
    data.items[0].board = {
      width: 6, height: 6, round: 8, updated_at: Date.now() / 1000,
      finished: false, delayed: number === 3, robots: [], walls: [], dirt: [],
    };
    await route.fulfill({ response, json: data });
  });
  const picker = page.getByRole("combobox", { name: "Match", exact: true });
  const board = page.getByRole("img", { name: /^Match board at round 8/ });
  try {
    await page.goto("/#console");
    await page.getByLabel("Tournament", { exact: true }).selectOption("cup");
    await page.clock.runFor(20);
    await expect.poll(() => polls).toBe(1);
    await page.clock.runFor(3000);
    await page.evaluate(() => fetch("/api/v1/auth/session/"));
    expect(polls).toBe(1);
  } finally {
    releaseFirst();
  }
  await expect(picker).toBeVisible();
  await expect(board).toBeVisible();
  const delayed = page.getByText("Updates delayed", { exact: true });
  await expect(delayed).toHaveCount(0);
  const textView = page.getByText("Read board as text", { exact: true });
  await textView.click();
  await expect(page.getByText("Snapshot of engine round 8.")).toBeVisible();
  await page.clock.runFor(1500);
  await expect(page.getByRole("alert")).toHaveText("This tournament is unavailable.");
  await expect(picker).toHaveCount(0);
  await expect(board).toHaveCount(0);
  await expect(textView).toHaveCount(0);
  await expect(page.getByText("Snapshot of engine round 8.")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Match details" })).toHaveCount(0);
  await page.clock.runFor(1500);
  await expect(picker).toBeVisible();
  await expect(board).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(delayed).toBeVisible();
  await page.clock.runFor(1500);
  await expect.poll(() => polls).toBe(4);
  await page.clock.runFor(10_100);
  await expect(page.getByRole("alert")).toHaveText("Live updates timed out. Retrying.");
  await expect(board).toHaveCount(0);
  await page.clock.runFor(1500);
  await expect(board).toBeVisible();
});

test("live board animates adjacent motion and respects reduced motion", async ({ page, useSession }) => {
  await useSession(page, "captain-a");
  await page.addInitScript(() => {
    const positions: number[] = [];
    const arc = CanvasRenderingContext2D.prototype.arc;
    CanvasRenderingContext2D.prototype.arc = function (x, y, radius, ...angles) {
      if (radius === 7 && this.canvas.classList.contains("arena")) positions.push(x);
      arc.call(this, x, y, radius, ...angles);
    };
    Object.defineProperty(window, "fixtureRobotDraws", { value: positions });
  });
  const robotDraws = () => page.evaluate(() => Array.from(
    (window as unknown as { fixtureRobotDraws: number[] }).fixtureRobotDraws));
  const startedAt = Date.now();
  await page.clock.install({ time: startedAt });
  await page.clock.pauseAt(startedAt + 60_000);
  let round = 8;
  await page.route("**/api/v1/tournaments/cup/live/", async (route) => {
    const response = await route.fetch();
    const data = await response.json();
    data.items[0].board = {
      width: 6, height: 6, round, updated_at: Date.now() / 1000, finished: false, delayed: false,
      walls: [], dirt: [], robots: [
        { id: 7, team: 1, kind: 1, x: round - 7, y: 2, health: 50, cheese: 0, dir: 5 },
      ],
    };
    await route.fulfill({ response, json: data });
  });
  await page.goto("/#console");
  await page.getByLabel("Tournament", { exact: true }).selectOption("cup");
  await page.clock.runFor(20);
  await expect(page.getByRole("img", { name: /^Match board at round 8/ })).toBeVisible();
  await expect.poll(robotDraws).toContain(36);

  const firstDraws = (await robotDraws()).length;
  round = 9;
  await page.clock.runFor(1100);
  await expect(page.getByRole("img", { name: /^Match board at round 9/ })).toBeVisible();
  await page.clock.runFor(180);
  const animated = (await robotDraws()).slice(firstDraws);
  expect(animated.some((x) => x > 36 && x < 60)).toBe(true);
  expect(animated.at(-1)).toBe(60);

  await page.emulateMedia({ reducedMotion: "reduce" });
  const secondDraws = (await robotDraws()).length;
  round = 10;
  await page.clock.runFor(1100);
  await expect(page.getByRole("img", { name: /^Match board at round 10/ })).toBeVisible();
  await expect.poll(async () => (await robotDraws()).slice(secondDraws)).toEqual([84]);

  await page.emulateMedia({ reducedMotion: "no-preference" });
  const thirdDraws = (await robotDraws()).length;
  round = 12;
  await page.clock.runFor(1100);
  await expect(page.getByRole("img", { name: /^Match board at round 12/ })).toBeVisible();
  await expect.poll(async () => (await robotDraws()).slice(thirdDraws)).toEqual([132]);
});

test("the match room rechecks access after returning to a hidden tab", async ({ page, useSession }) => {
  await useSession(page, "captain-a");
  await page.addInitScript(() => {
    let hidden = false;
    Object.defineProperty(document, "hidden", { get: () => hidden });
    document.addEventListener("fixture-visibility", (event) => {
      hidden = (event as CustomEvent<boolean>).detail;
      document.dispatchEvent(new Event("visibilitychange"));
    });
  });
  const setHidden = (hidden: boolean) => page.evaluate((detail) => {
    document.dispatchEvent(new CustomEvent("fixture-visibility", { detail }));
  }, hidden);
  const startedAt = Date.now();
  await page.clock.install({ time: startedAt });
  await page.clock.pauseAt(startedAt + 60_000);
  const livePath = "/api/v1/tournaments/cup/live/";
  let polls = 0;
  let cancelled = 0;
  let releaseReturn = () => {};
  const returnResponse = new Promise<void>((resolve) => { releaseReturn = resolve; });
  page.on("requestfailed", (request) => {
    if (new URL(request.url()).pathname === livePath) cancelled++;
  });
  await page.route(`**${livePath}`, async (route) => {
    const number = ++polls;
    if (number === 2) return; // Keep this poll pending until hiding the document cancels it.
    if (number === 3) {
      await returnResponse;
      await route.fulfill({ status: 404, json: { error: { message: "This tournament is unavailable." } } });
      return;
    }
    const response = await route.fetch();
    const data = await response.json();
    data.items[0].board = {
      width: 6, height: 6, round: number === 1 ? 8 : 12, updated_at: Date.now() / 1000,
      finished: false, delayed: false, robots: [], walls: [], dirt: [],
    };
    await route.fulfill({ response, json: data });
  });
  const oldBoard = page.getByRole("img", { name: /^Match board at round 8/ });
  const matchPicker = page.getByRole("combobox", { name: "Match", exact: true });
  try {
    await page.goto("/#console");
    await page.getByLabel("Tournament", { exact: true }).selectOption("cup");
    await page.clock.runFor(20);
    await expect(oldBoard).toBeVisible();
    await page.getByText("Read board as text", { exact: true }).press("Enter");
    await expect(page.getByText("Snapshot of engine round 8.")).toBeVisible();
    await page.clock.runFor(1100);
    await expect.poll(() => polls).toBe(2);

    await setHidden(true);
    await expect(oldBoard).toHaveCount(0);
    await expect(matchPicker).toHaveCount(0);
    await expect(page.getByText("Snapshot of engine round 8.")).toHaveCount(0);
    await expect.poll(() => cancelled).toBe(1);
    await page.clock.runFor(12_000);
    expect(polls).toBe(2);

    await setHidden(false);
    await page.clock.runFor(20);
    await expect.poll(() => polls).toBe(3);
    await expect(page.getByRole("status").filter({ hasText: "Checking live match access…" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Match details" })).toHaveCount(0);
  } finally {
    releaseReturn();
  }
  await expect(page.getByRole("alert")).toHaveText("This tournament is unavailable.");
  await expect(oldBoard).toHaveCount(0);
  await page.clock.runFor(1100);
  await expect(page.getByRole("img", { name: /^Match board at round 12/ })).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("board changes name movement, damage, arrivals and totals, kings first", () => {
  const rat = { id: 5, x: 1, y: 1, team: 2, kind: 1, health: 100, cheese: 0, dir: 1 };
  const before = {
    width: 9, height: 9, round: 3, delayed: false, finished: false, walls: [], dirt: [], cheese: [{ x: 0, y: 0 }],
    teams: [{ team: 2, alive_kings: 1, alive_rats: 1, cheese_reserve: 50, cheese_transferred: 0, cat_damage: 0 }],
    robots: [rat, { ...rat, id: 9, team: 1, kind: 2, health: 500 }],
  };
  const after = {
    ...before, round: 4, cheese: [], dirt: [1, 2, 3, 4, 5].map((x) => ({ x, y: 8 })),
    traps: [{ x: 3, y: 3, team: 1 as const, kind: 1 as const }],
    teams: [{ ...before.teams[0], alive_rats: 2, cheese_reserve: 40 }],
    robots: [
      { ...rat, x: 2, health: 90, cheese: 5, dir: 3 },
      { ...rat, id: 9, team: 1, kind: 2, health: 450 },
      { ...rat, id: 11, x: 7, y: 7 },
    ],
  };
  expect(boardChanges(before, after, ["Alpha", "Beta"])).toEqual([
    "Beta: rats 1 to 2, cheese in reserve 50 to 40.",
    "Rat 11 (Beta) appeared at (7, 7).",
    "Rat king 9 (Alpha): health 500 to 450.",
    "Rat 5 (Beta): moved from (1, 1) to (2, 1), health 100 to 90, cheese carried 0 to 5.",
    "Cat trap (Alpha) was placed at (3, 3).",
    "Dirt appeared at 5 tiles.",
    "Cheese disappeared at (0, 0).",
  ]);
  expect(boardChanges(after, after, ["Alpha", "Beta"])).toEqual([]);
});

test("the match room offers a stable board text snapshot by keyboard", async ({ page, useSession }) => {
  await useSession(page, "captain-a");
  await page.setViewportSize({ width: 390, height: 844 });
  let round = 8;
  let teamA = "";
  let teamB = "";
  await page.route("**/api/v1/tournaments/cup/live/", async (route) => {
    const response = await route.fetch();
    const data = await response.json();
    teamA = data.items[0].a;
    teamB = data.items[0].b;
    data.items[0].board = {
      width: 6, height: 9, round, updated_at: Date.now() / 1000, finished: false,
      walls: [{ x: 4, y: 1 }], dirt: [], cheese: [{ x: 5, y: 3 }],
      cheese_mines: [{ x: 5, y: 3 }],
      traps: round === 8 ? [{ x: 2, y: 4, team: 1, kind: 0 }, { x: 2, y: 4, team: 2, kind: 1 }] : [],
      teams: [{ team: 1, alive_kings: 1, alive_rats: 4, cheese_reserve: 2498, cheese_transferred: 12, cat_damage: 0 }],
      robots: round === 8 ? [
        { id: 17, x: 1, y: 5, team: 1, kind: 2, health: 80, cheese: 9, dir: 7 },
        { id: 42, x: 3, y: 0, team: 0, kind: 3, health: 100, cheese: 0, dir: 0 },
      ] : [],
    };
    await route.fulfill({ response, json: data });
  });
  await page.goto("/#console");
  await page.getByLabel("Tournament", { exact: true }).selectOption("cup");
  const summary = page.getByText("Read board as text", { exact: true });
  const table = page.getByRole("table", { name: "Robots on the board" });
  await expect(summary).toBeVisible();
  await expect(page.getByText("1 king · 4 rats · 2498 cheese in reserve · 12 cheese transferred · 0 cat damage")).toBeVisible();
  await expect(table).toHaveCount(0);
  await summary.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByText("Snapshot of engine round 8.")).toBeVisible();
  await expect(table.getByRole("columnheader", { name: "Position (x, y)" })).toBeVisible();
  await expect(table.getByRole("columnheader", { name: "Facing", exact: true })).toBeVisible();
  await expect(table.getByRole("row").filter({ has: page.getByRole("rowheader", { name: "17", exact: true }) })
    .getByRole("cell")).toHaveText([teamA, "Rat king", "(1, 5)", "North", "80", "9"]);
  await expect(table.getByRole("row").filter({ has: page.getByRole("rowheader", { name: "42", exact: true }) })
    .getByRole("cell")).toHaveText(["Neutral", "Cat", "(3, 0)", "No facing", "100", "0"]);
  const board = page.getByRole("img", { name: /^Match board at round 8/ });
  const kingPixels = await board.evaluate((canvas: HTMLCanvasElement) => {
    const context = canvas.getContext("2d")!;
    return [78, 90].map((y) => Array.from(context.getImageData(36, y, 1, 1).data));
  });
  expect(kingPixels).toEqual([[25, 26, 43, 255], [231, 240, 107, 255]]);
  await expect(page.getByText(/6 columns by 9 rows/)).toBeVisible();
  await expect(page.getByText("Triangles mark rat traps. Diamonds mark cat traps.")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);

  round = 12;
  await expect(page.getByRole("img", { name: /^Match board at round 12/ })).toBeVisible();
  await expect(page.getByText("Snapshot of engine round 8.")).toBeVisible();
  await page.keyboard.press("Tab");
  const update = page.getByRole("button", { name: "Update snapshot" });
  await expect(update).toBeFocused();
  const column = page.getByRole("spinbutton", { name: "Column (x)" });
  const row = page.getByRole("spinbutton", { name: "Row (y)" });
  const inspect = page.getByRole("button", { name: "Inspect tile" });
  const contents = page.getByRole("status", { name: "Tile contents" });
  await column.fill("1");
  await row.fill("5");
  await inspect.press("Enter");
  await expect(contents).toHaveText("Tile (1, 5) contains Rat king 17 (North).");

  await column.fill("2");
  await row.fill("4");
  await inspect.press("Enter");
  await expect(contents).toHaveText(`Tile (2, 4) contains rat trap (${teamA}), cat trap (${teamB}).`);

  const changes = page.getByRole("list", { name: "Changes since the last snapshot" });
  await expect(page.getByText("Update the snapshot after play moves on to read what changed.")).toBeVisible();
  await expect(changes).toHaveCount(0);
  await update.press("Enter");
  await expect(page.getByText("Snapshot of engine round 12.")).toBeVisible();
  await expect(page.getByText("4 changes from round 8 to round 12.")).toBeVisible();
  await expect(changes.getByRole("listitem")).toHaveText([
    `Rat king 17 (${teamA}) is no longer on the board; last seen at (1, 5).`,
    "Cat 42 (neutral) is no longer on the board; last seen at (3, 0).",
    `Rat trap (${teamA}) is gone at (2, 4).`,
    `Cat trap (${teamB}) is gone at (2, 4).`,
  ]);
  await expect(update).toBeFocused();
  await expect(page.getByText("No robots on the board.")).toBeVisible();
  await expect(table).toHaveCount(0);
  await expect(contents).toHaveText("Tile (2, 4) contains open ground.");
  await column.fill("4");
  await row.fill("1");
  await inspect.press("Enter");
  await expect(contents).toHaveText("Tile (4, 1) contains wall.");
  await column.fill("5");
  await row.fill("3");
  await inspect.press("Enter");
  await expect(contents).toHaveText("Tile (5, 3) contains cheese, cheese mine.");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.unrouteAll({ behavior: "wait" });
});

test("bracket links show match results and a recorded coin flip after replay archive", async ({ page, useSession }) => {
  await useSession(page, "admin");
  await page.goto("/participant/tournaments/tied-fixture/bracket");
  await expect(page.getByRole("heading", { name: "Bracket & results" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Final" }).getByText("Game wins 0–0")).toBeVisible();
  await page.getByRole("link", { name: "Match details" }).click();
  const matchUrl = page.url();
  const path = `/api/v1${new URL(matchUrl).pathname}/`;
  const before = await page.request.get(path);
  expect(before.ok()).toBe(true);
  const recordedResult = await before.json();
  const analyticsPath = "/api/v1/tournaments/tied-fixture/analytics";
  const recordedAnalytics = await (await page.request.get(analyticsPath + "/")).json();
  expect(recordedAnalytics.totals.coin_flips).toBe(1);
  const recordedCsv = await page.request.get(analyticsPath + ".csv");
  expect(recordedCsv.ok()).toBe(true);
  expect(recordedCsv.headers()["cache-control"]).toBe("private, no-store");
  const recordedCsvText = await recordedCsv.text();
  expect(recordedCsvText.split("\r\n")[0]).toBe("team,played,wins,losses,byes,win_rate");
  expect(recordedCsvText.trim().split("\r\n")).toHaveLength(recordedAnalytics.totals.teams + 1);
  await expect(page.getByRole("heading", { name: "Recorded coin flip" })).toBeVisible();
  await expect(page.getByText(/each team had a 50% chance/i)).toBeVisible();
  const games = page.getByRole("region", { name: "Games in this series" });
  await expect(games.getByRole("listitem")).toHaveCount(4);
  await expect(games.getByText("Selected game")).toBeVisible();
  await expect(games.getByText(/Decided by the engine's own coin flip, so the game counts as tied/)).toHaveCount(4);
  await expect(games.getByText(/3 robots alive · 1234 cheese in reserve/)).toHaveCount(8);
  await expect(games.getByText(/arbitrarily/i)).toHaveCount(0);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);

  await page.getByRole("link", { name: "Replay", exact: true }).click();
  const replayUrl = page.url();
  const downloadEvent = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download replay" }).click();
  const download = await downloadEvent;
  expect(download.suggestedFilename()).toMatch(/\.bc26$/);
  expect(gunzipSync(await readFile(await download.path())).toString()).toBe("Local browser download fixture.".repeat(40));
  await page.getByRole("button", { name: "Open browser replay" }).click();
  await expect(page.getByRole("alert")).toHaveText("This file cannot be played in the browser.");
  await expect(page.getByRole("link", { name: "Download replay" })).toBeVisible();

  await page.goto("/admin/manage-tournaments/tied-fixture/settings");
  const archive = page.getByRole("region", { name: "Tournament archive" });
  const action = archive.getByRole("button", { name: "Archive tournament" });
  await expect(action).toBeDisabled();
  await expect(archive.getByText(/permanently removes replay files/)).toBeVisible();
  await archive.screenshot({ path: test.info().outputPath("archive-mobile.png") });
  await archive.getByLabel("Confirm archive and replay removal").check();
  await action.click();
  await expect(archive.getByRole("status")).toHaveText("Tournament archived. Replay files were removed from the vault.");
  await expect(archive.getByRole("link", { name: "View retained results" })).toHaveAttribute(
    "href", "/participant/tournaments/tied-fixture/bracket",
  );
  await page.goto(replayUrl);
  await expect(page.getByText("Replay no longer available. The tournament is archived.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Download replay" })).toHaveCount(0);
  expect((await page.request.get(path + "replay/")).status()).toBe(410);
  const after = await page.request.get(path);
  expect(after.ok()).toBe(true);
  expect(await after.json()).toEqual(recordedResult);
  expect(await (await page.request.get(analyticsPath + "/")).json()).toEqual(recordedAnalytics);
  const archivedCsv = await page.request.get(analyticsPath + ".csv");
  expect(archivedCsv.ok()).toBe(true);
  expect(await archivedCsv.text()).toBe(recordedCsvText);
  await page.getByRole("link", { name: "Back to match" }).click();
  await expect(page).toHaveURL(matchUrl);
  await expect(page.getByRole("heading", { name: "Recorded coin flip" })).toBeVisible();
});

test("private browser replay plays native rounds and closes when archived", async ({ page, browser, useSession }) => {
  await useSession(page, "captain-a");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/participant/tournaments/playback-fixture/bracket");
  await page.getByRole("link", { name: "Match details" }).click();
  await page.getByRole("link", { name: "Replay", exact: true }).click();
  await page.getByRole("button", { name: "Open browser replay" }).press("Enter");
  const playback = page.getByRole("region", { name: "Browser replay playback" });
  await expect(playback.getByText("Round 0 of 3")).toBeVisible();
  await playback.getByRole("button", { name: "Next round" }).press("Enter");
  await expect(playback.getByText("Round 1 of 3")).toBeVisible();
  await expect(playback.getByRole("img", { name: /^Match board at round 1/ })).toBeVisible();
  await playback.getByText("Read board as text", { exact: true }).press("Enter");
  await expect(playback.getByRole("table", { name: "Robots on the board" }).getByText("Rat king")).toBeVisible();
  await playback.getByRole("spinbutton", { name: "Column (x)" }).fill("2");
  await playback.getByRole("spinbutton", { name: "Row (y)" }).fill("3");
  await playback.getByRole("button", { name: "Inspect tile" }).press("Enter");
  await expect(playback.getByRole("status", { name: "Tile contents" }))
    .toHaveText("Tile (2, 3) contains rat trap (Team A), cat trap (Team B).");
  await playback.getByRole("spinbutton", { name: "Round number" }).fill("3");
  await playback.getByRole("button", { name: "Go to round" }).press("Enter");
  await expect(playback.getByText("Round 3 of 3")).toBeVisible();
  await playback.getByRole("button", { name: "Update snapshot" }).press("Enter");
  await expect(playback.getByRole("status", { name: "Tile contents" }))
    .toHaveText("Tile (2, 3) contains open ground.");
  await playback.getByRole("button", { name: "Play", exact: true }).click();
  await expect(playback.getByText("Round 0 of 3")).toBeVisible();
  await expect(playback.getByText("Round 3 of 3")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);

  const staff = await browser.newContext({ baseURL: test.info().project.use.baseURL });
  try {
    const admin = await staff.newPage();
    await useSession(admin, "admin");
    await admin.goto("/admin/manage-tournaments/playback-fixture/settings");
    const archive = admin.getByRole("region", { name: "Tournament archive" });
    await archive.getByLabel("Confirm archive and replay removal").check();
    await archive.getByRole("button", { name: "Archive tournament" }).click();
    await expect(archive.getByRole("status")).toHaveText("Tournament archived. Replay files were removed from the vault.");
    await expect(page.getByText("Replay no longer available. The tournament is archived.")).toBeVisible({ timeout: 10_000 });
    await expect(playback).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Download replay" })).toHaveCount(0);
  } finally {
    await staff.close();
  }
});

test("assigned Organizer archives a completed tournament and can verify the purge after reload", async ({ page, useSession }) => {
  const path = "/organizer/tournaments/organizer-archive";
  await useSession(page, "organizer");
  await page.goto("/organizer/tournaments/tied-fixture");
  await expect(page.getByRole("alert")).toContainText("The requested resource was not found.");
  await expect(page.getByRole("region", { name: "Tournament archive" })).toHaveCount(0);
  await page.goto(path);
  const archive = page.getByRole("region", { name: "Tournament archive" });
  await archive.screenshot({ path: test.info().outputPath("archive-desktop.png") });
  await page.route("**/api/v1/tournaments/organizer-archive/archive/", async (route) => {
    const result = await route.fetch();
    expect(result.ok()).toBe(true);
    await route.fulfill({ response: result, json: { ...await result.json(), replays_deleted: false } });
  }, { times: 1 });
  await archive.getByLabel("Confirm archive and replay removal").check();
  await archive.getByRole("button", { name: "Archive tournament" }).click();
  await expect(archive.getByRole("status")).toContainText("Maintenance will retry file removal.");
  await expect(archive.getByRole("button", { name: "Check replay purge" })).toBeVisible();
  await page.reload();
  await archive.getByRole("button", { name: "Check replay purge" }).click();
  await expect(archive.getByRole("status")).toContainText("Replay files were removed from the vault.");
  await expect(archive.getByRole("button", { name: "Archive tournament" })).toHaveCount(0);
});

test("match logs show verified attempts and the current viewer's own team output", async ({ page, useSession }) => {
  await useSession(page, "captain-a");
  await page.goto("/participant/tournaments/cup/bracket");
  await page.getByRole("link", { name: "Match details", exact: true }).click();
  const matchPath = new URL(page.url()).pathname;
  const result = await page.request.get(`/api/v1${matchPath}/`);
  expect(result.ok()).toBe(true);
  const isTeamA = (await result.json()).series.teams.A === "ta";
  const own = isTeamA ? "A" : "B";
  const other = isTeamA ? "B" : "A";
  await page.getByRole("link", { name: "Structured match log" }).click();
  await expect(page).toHaveURL(`${matchPath}/logs`);
  await expect(page.getByRole("heading", { name: "Attempt 1" })).toBeVisible();
  await page.getByText(`Team ${own} output`, { exact: true }).click();
  await expect(page.getByText(isTeamA ? "First side output" : "Second side output", { exact: true })).toBeVisible();
  await expect(page.getByText(`Team ${other} output`, { exact: true })).toHaveCount(0);
  await expect(page.getByText("Platform diagnostics", { exact: true })).toHaveCount(0);
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
  await page.screenshot({ path: test.info().outputPath("match-logs-desktop.png"), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("match-logs-mobile.png"), fullPage: true });

  const number = page.getByRole("spinbutton", { name: "Attempt number" });
  await number.fill("2");
  await page.getByRole("button", { name: "View attempt" }).click();
  await expect(page.getByRole("status")).toHaveText("This attempt log is unavailable to your account.");
  await page.getByRole("button", { name: "Latest recorded log" }).click();
  await expect(page.getByRole("heading", { name: "Attempt 1" })).toBeVisible();

  await useSession(page, "organizer");
  await page.reload();
  await expect(page.getByText("Team A output", { exact: true })).toBeVisible();
  await expect(page.getByText("Team B output", { exact: true })).toBeVisible();
  await expect(page.getByText("Platform diagnostics", { exact: true })).toHaveCount(0);
  await useSession(page, "admin");
  await page.reload();
  await expect(page.getByText("Platform diagnostics", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Back to match" }).click();
  await expect(page).toHaveURL(matchPath);
});

test("scoped bracket navigation shows pending draws and keeps foreign tournaments hidden", async ({ page, useSession }) => {
  await useSession(page, "captain-a");
  await page.goto("/participant/tournaments/tied-fixture/bracket");
  await expect(page.getByText("This tournament is unavailable.")).toBeVisible();
  await page.getByLabel("Tournament", { exact: true }).selectOption("upload-fixture");
  await expect(page).toHaveURL(/\/bracket$/);
  await expect(page.getByRole("heading", { name: "Awaiting bracket draw" })).toBeVisible();
});

test("Admin approval queue confirms approval, requires a reason, and refuses a stale review", async ({
  page, useSession,
}) => {
  await useSession(page, "admin");
  await page.goto("/admin/approvals");
  await expect(page.getByRole("heading", { name: "Tournament approvals" })).toBeVisible();
  const pending = page.getByLabel("Pending tournament");
  const approve = page.getByRole("button", { name: "Approve tournament", exact: true });
  await pending.selectOption("approval-approve");
  await expect(page.getByRole("heading", { name: "Fixture to approve", exact: true })).toBeVisible();
  await expect(approve).toBeDisabled();
  await page.getByLabel("Confirm tournament approval").check();
  await approve.click();
  await expect(page.getByText("Fixture to approve approved. Registration can now be opened separately.")).toBeVisible();
  await expect(pending.locator('option[value="approval-approve"]')).toHaveCount(0);
  const approved = await page.request.get("/api/v1/tournaments/approval-approve/");
  expect((await approved.json()).status).toBe("approved");

  await pending.selectOption("approval-reject");
  await expect(page.getByRole("heading", { name: "Fixture to reject", exact: true })).toBeVisible();
  await page.getByLabel("Decision").selectOption("reject");
  const reject = page.getByRole("button", { name: "Reject tournament", exact: true });
  await expect(reject).toBeDisabled();
  await page.getByLabel("Rejection reason").fill("Correct the fixture schedule.");
  await reject.click();
  await expect(page.getByText("Fixture to reject rejected. The Organizer can edit and resubmit it.")).toBeVisible();
  const rejected = await page.request.get("/api/v1/tournaments/approval-reject/");
  expect((await rejected.json()).rejection_reason).toBe("Correct the fixture schedule.");

  await expect(page.getByRole("heading", { name: "Fixture to changed", exact: true })).toBeVisible();
  await page.getByLabel("Confirm tournament approval").check();
  const stale = (await (await page.request.get("/api/v1/tournaments/approval-changed/")).json()).version;
  const csrf = (await (await page.request.get("/api/v1/auth/session/")).json()).csrf;
  const external = await page.request.post("/api/v1/tournaments/approval-changed/reject/", {
    data: { expected_version: stale, reason: "Another reviewer already decided." },
    headers: { "X-CSRFToken": csrf },
  });
  expect(external.ok()).toBe(true);
  await approve.click();
  await expect(page.getByRole("alert")).toContainText(/version|changed/i);
  await expect(approve).toBeDisabled();
  await page.getByRole("button", { name: "Reload tournament details" }).click();
  await expect(page.getByText("This tournament is now rejected. Refresh the queue.")).toBeVisible();
  await page.getByRole("button", { name: "Refresh queue" }).click();
  await expect(page.getByText("No tournaments are awaiting approval.")).toBeVisible();
});

test("a participant cannot open the Admin approval queue", async ({ page, useSession }) => {
  await useSession(page, "captain-a");
  await page.goto("/admin/approvals");
  await expect(page.getByRole("alert")).toHaveText("Admin access is required to review tournaments.");
  await expect(page.getByRole("link", { name: "Approvals", exact: true })).toHaveCount(0);
  await expect(page.getByLabel("Pending tournament")).toHaveCount(0);
});

test("Organizer creates, revises and opens an approved tournament", async ({ page, browser, useSession }) => {
  await useSession(page, "organizer");
  await page.goto("/organizer");
  await page.getByRole("link", { name: "New tournament", exact: true }).click();
  await page.getByLabel("Tournament name").fill("Organizer browser fixture");
  await page.getByLabel("Description", { exact: true }).fill("Initial fixture description.");
  const deadlines = await page.evaluate(() => [2, 3].map((days) => {
    const date = new Date(Date.now() + days * 86_400_000);
    return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
  }));
  await page.getByLabel("Registration deadline").fill(deadlines[0]);
  await page.getByLabel("Submission deadline").fill(deadlines[1]);
  await page.getByRole("button", { name: "Create draft" }).click();
  await expect(page.getByRole("heading", { name: "Organizer browser fixture" })).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: /^Draft$/ })).toBeVisible();
  const id = new URL(page.url()).pathname.split("/").at(-1)!;
  await page.getByRole("button", { name: "Submit for approval", exact: true }).click();
  await expect(page.getByText("The Admin is reviewing this version.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Open registration" })).toHaveCount(0);

  const admin = await browser.newPage({ baseURL: new URL(page.url()).origin });
  try {
    await useSession(admin, "admin");
    await admin.goto("/admin/approvals");
    await admin.getByLabel("Pending tournament").selectOption(id);
    await admin.getByLabel("Decision").selectOption("reject");
    await admin.getByLabel("Rejection reason").fill("Update the fixture description.");
    await admin.getByRole("button", { name: "Reject tournament" }).click();
    await expect(admin.getByText(/Organizer browser fixture rejected/)).toBeVisible();

    await page.getByRole("button", { name: "Refresh tournament" }).click();
    await expect(page.getByText("Update the fixture description.")).toBeVisible();
    await page.getByRole("textbox", { name: "Description", exact: true }).fill("Revised fixture description.");
    await page.getByRole("button", { name: "Save settings" }).click();
    await expect(page.getByText("Tournament settings saved.")).toBeVisible();
    await page.getByRole("button", { name: "Resubmit for approval" }).click();
    // The revised text was already on screen; wait for the server to accept the resubmission
    // before the Admin refreshes the queue, or the queue can still be empty.
    await expect(page.getByText("The Admin is reviewing this version.")).toBeVisible();
    await expect(page.getByText("Revised fixture description.")).toBeVisible();

    await admin.getByRole("button", { name: "Refresh queue" }).click();
    await admin.getByLabel("Pending tournament").selectOption(id);
    await expect(admin.getByText("Revised fixture description.")).toBeVisible();
    await admin.getByLabel("Confirm tournament approval").check();
    await admin.getByRole("button", { name: "Approve tournament" }).click();
    await expect(admin.getByText(/Organizer browser fixture approved/)).toBeVisible();
    await page.getByRole("button", { name: "Refresh tournament" }).click();
    await page.getByRole("button", { name: "Open registration" }).click();
    await expect(page.getByText("Registration is open.")).toBeVisible();
    await expect(page.getByText("Registration open", { exact: true })).toBeVisible();
  } finally {
    await admin.close();
  }

  await page.getByRole("link", { name: "All tournaments" }).click();
  const created = page.getByRole("row").filter({ hasText: "Organizer browser fixture" });
  await expect(created.getByText("Registration open", { exact: true })).toBeVisible();
  const decisions = page.getByRole("region", { name: "Recent approval decisions" });
  const reviews = decisions.getByRole("listitem").filter({ hasText: "Organizer browser fixture" });
  await expect(reviews).toHaveCount(2);
  await expect(reviews.nth(0).getByText("Approved", { exact: true })).toBeVisible();
  await expect(reviews.nth(1).getByText("Update the fixture description.")).toBeVisible();
  await expect(reviews.nth(0).getByRole("link")).toHaveAttribute("href", `/organizer/tournaments/${id}`);
  await page.route("**/api/v1/staff/notifications/?*", async (route) => {
    const response = await route.fetch();
    const query = new URL(route.request().url()).searchParams;
    const feed = await response.json();
    // The first page has real decisions. Simulate a following page without seeding twenty more.
    await route.fulfill({ response, json: query.get("offset") === "0" ? { ...feed, next_offset: 20 } : feed });
  });
  await page.getByRole("link", { name: "Staff notices" }).click();
  const inbox = page.getByRole("region", { name: "Staff notices inbox" });
  const inboxReviews = inbox.getByRole("listitem").filter({ hasText: "Organizer browser fixture" });
  await expect(inboxReviews).toHaveCount(2);
  await expect(inboxReviews.nth(0).getByRole("heading", { name: "Tournament approved" })).toBeVisible();
  await expect(inboxReviews.nth(1).getByText("Update the fixture description.")).toBeVisible();
  await expect(inboxReviews.nth(0).getByRole("link")).toHaveAttribute("href", `/organizer/tournaments/${id}`);
  await page.setViewportSize({ width: 390, height: 844 });
  const pages = inbox.getByRole("navigation", { name: "Staff notice pages" });
  const next = pages.getByRole("button", { name: "Next", exact: true });
  const previous = pages.getByRole("button", { name: "Previous", exact: true });
  await next.focus();
  await page.keyboard.press("Enter");
  await expect(inbox.getByText("No staff notices.")).toBeVisible();
  await expect(next).toBeFocused();
  await expect(next).toBeDisabled();
  await expect(next).toBeInViewport();
  await page.keyboard.press("Shift+Tab");
  await expect(previous).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(inboxReviews).toHaveCount(2);
  await expect(previous).toBeFocused();
  await expect(previous).toBeDisabled();
  await expect(previous).toBeInViewport();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("Organizer routes enforce role and tournament assignment", async ({ page, useSession }) => {
  await useSession(page, "organizer");
  await page.goto("/organizer/tournaments/tied-fixture");
  await expect(page.getByRole("alert")).toContainText("The requested resource was not found.");
  await expect(page.getByRole("heading", { name: "Edit tournament" })).toHaveCount(0);
  await useSession(page, "captain-a");
  await page.goto("/organizer/tournaments/new");
  await expect(page.getByRole("alert")).toHaveText("Organizer access is required to manage tournaments.");
  await expect(page.getByRole("button", { name: "Create draft" })).toHaveCount(0);
});

test("Admin imports a tournament roster, views a verified team and downloads audited source", async ({ page, useSession }) => {
  const base = "/admin/manage-tournaments";
  await useSession(page, "admin");
  await page.goto(`${base}/invite-fixture/settings`);
  await page.getByRole("link", { name: "Manage roster" }).click();
  await expect(page).toHaveURL(`${base}/invite-fixture/roster`);
  await page.getByLabel("Roster file", { exact: true }).setInputFiles({
    name: "admin-roster.csv", mimeType: "text/csv",
    buffer: Buffer.from("email,team_key,team_name,member_number,role\nadmin-fixture@uni.edu,admin-import,Admin Import,1,captain\n"),
  });
  await page.getByRole("button", { name: "Import roster", exact: true }).click();
  await expect(page.getByRole("table", { name: "Official roster entries" })
    .getByRole("rowheader", { name: "admin-fixture@uni.edu" })).toBeVisible();
  await page.getByRole("link", { name: "Back to tournament" }).click();
  await expect(page).toHaveURL(`${base}/invite-fixture/settings`);

  await page.goto(`${base}/cup/settings`);
  await page.getByRole("link", { name: "View teams" }).click();
  await expect(page).toHaveURL(`${base}/cup/teams`);
  await page.getByRole("combobox", { name: "Team", exact: true }).selectOption("ta");
  await expect(page.getByRole("table", { name: "Verified team members" }).getByText("Captain")).toBeVisible();
  await expect(page.getByText("a@uni.edu")).toHaveCount(0);
  await expect(page.getByLabel("Python bot or bundle")).toHaveCount(0);
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
  await page.screenshot({ path: test.info().outputPath("admin-team-desktop.png"), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("admin-team-mobile.png"), fullPage: true });
  const downloadEvent = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download v1", exact: true }).click();
  const download = await downloadEvent;
  expect(await readFile(await download.path(), "utf8")).toBe("def turn():\n    pass\n");
  const audit = await page.request.get("/api/v1/tournaments/cup/audit-logs/?limit=200");
  expect(audit.ok()).toBe(true);
  expect((await audit.json()).items).toContainEqual(expect.objectContaining({
    source: "submissions", action: "download", detail: expect.objectContaining({ submission_id: "ta-v1", role: "admin" }),
  }));
  await page.getByRole("link", { name: "Back to tournament" }).click();
  await expect(page).toHaveURL(`${base}/cup/settings`);

  await page.goto("about:blank");
  await useSession(page, "organizer");
  const scopedReads: string[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname.startsWith("/api/v1/tournaments/cup/")) scopedReads.push(request.url());
  });
  for (const screen of ["roster", "teams"]) {
    await page.goto(`${base}/cup/${screen}`);
    await expect(page.getByRole("alert")).toHaveText("Admin access is required to manage tournaments here.");
  }
  expect(scopedReads).toEqual([]);
});

test("Organizer publishes one announcement despite a lost response", async ({ page, useSession }) => {
  await useSession(page, "organizer");
  await page.goto("/announcements/new");
  const tournament = page.getByLabel("Tournament", { exact: true });
  await tournament.selectOption("approval-changed");
  await expect(page.getByText("Announcements are available after approval and before archive.")).toBeVisible();
  await tournament.selectOption("cup");

  const keys: string[] = [];
  await page.route("**/api/v1/tournaments/cup/announcements/", async (route) => {
    keys.push(route.request().headers()["idempotency-key"]);
    if (keys.length === 1) {
      const response = await route.fetch();
      expect(response.status()).toBe(201);
      await route.abort("failed");
    } else {
      await route.continue();
    }
  });
  await page.getByRole("textbox", { name: "Headline" }).fill("Fixture captain briefing");
  await page.getByRole("textbox", { name: "Message" }).fill("Meet in the fixture lobby before the round.");
  const publish = page.getByRole("button", { name: "Publish announcement" });
  await publish.click();
  await expect(page.getByRole("alert")).toBeVisible();
  await publish.click();
  await expect(page.getByRole("status")).toHaveText("Inbox notices posted: 2. Emails queued: 2.");
  expect(keys).toHaveLength(2);
  expect(keys[1]).toBe(keys[0]);

  await useSession(page, "captain-a");
  await page.goto("/notifications");
  await expect(page.getByRole("heading", { name: "Fixture captain briefing" })).toHaveCount(1);
  await expect(page.getByText("Meet in the fixture lobby before the round.")).toBeVisible();
  await page.goto("/announcements/new");
  await expect(page.getByRole("alert")).toHaveText("Tournament staff access is required to post announcements.");
  await expect(page.getByRole("button", { name: "Publish announcement" })).toHaveCount(0);
});

test("Admin paginates global audit and filters retained events for a deleted tournament", async ({ page, useSession }) => {
  await useSession(page, "admin");
  await page.goto("/admin/audit");
  const table = page.getByRole("table", { name: "Global audit events" });
  const pages = page.getByRole("navigation", { name: "Audit pages" });
  await expect(table).toBeVisible();
  await pages.getByRole("button", { name: "Next" }).click();
  await expect(pages.getByText("Page 2", { exact: true })).toBeVisible();
  await expect(table).toBeVisible();
  await pages.getByRole("button", { name: "Previous" }).click();
  await expect(pages.getByText("Page 1", { exact: true })).toBeVisible();

  await page.getByRole("combobox", { name: "Tournament ID" }).fill("retired-fixture");
  await page.getByRole("button", { name: "Apply filter" }).click();
  const deleted = table.getByRole("row").filter({ has: page.getByRole("rowheader", { name: "delete", exact: true }) });
  await expect(deleted.getByRole("cell", { name: "retired-fixture", exact: true })).toBeVisible();
  await deleted.locator("summary").click();
  await expect(deleted.getByText("deleted", { exact: true })).toBeVisible();
  await expect(table.getByText("Private approval-suite deletion reason")).toHaveCount(0);
  await expect(pages.getByRole("button", { name: "Next" })).toBeDisabled();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);

  await useSession(page, "captain-a");
  await page.goto("/admin/audit");
  await expect(page.getByRole("alert")).toHaveText("Admin access is required to open the global audit log.");
  await expect(table).toHaveCount(0);
});

test("staff open their scoped tournament audit from management", async ({ page, useSession }) => {
  await useSession(page, "organizer");
  await page.goto("/organizer/tournaments/cup");
  await page.getByRole("link", { name: "Tournament audit log" }).click();
  await expect(page).toHaveURL("/organizer/tournaments/cup/audit");
  const events = page.getByRole("table", { name: "Tournament audit events" });
  const completed = events.getByRole("row")
    .filter({ has: page.getByRole("rowheader", { name: "completed", exact: true }) })
    .filter({ has: page.getByRole("cell", { name: "series", exact: true }) });
  await expect(completed).toBeVisible();
  await completed.getByText("Event details", { exact: true }).click();
  await expect(completed.getByText("winner team", { exact: true })).toBeVisible();
  await expect(events.getByRole("rowheader", { name: "incident opened", exact: true })).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Audit filters" })).toHaveCount(0);
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
  await page.screenshot({ path: test.info().outputPath("tournament-audit-desktop.png"), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("tournament-audit-mobile.png"), fullPage: true });
  await page.getByRole("link", { name: "Back to tournament" }).click();
  await expect(page).toHaveURL("/organizer/tournaments/cup");

  const foreignReads: string[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname === "/api/v1/tournaments/tied-fixture/audit-logs/") foreignReads.push(request.url());
  });
  await page.goto("/organizer/tournaments/tied-fixture/audit");
  await expect(page.getByText("This tournament is unavailable.")).toBeVisible();
  await expect(events).toHaveCount(0);
  expect(foreignReads).toEqual([]);

  await useSession(page, "admin");
  await page.goto("/admin/manage-tournaments/cup/settings");
  await page.getByRole("link", { name: "Tournament audit log" }).click();
  await expect(page).toHaveURL("/admin/manage-tournaments/cup/audit");
  await expect(events).toBeVisible();
  await page.getByRole("link", { name: "Back to tournament" }).click();
  await expect(page).toHaveURL("/admin/manage-tournaments/cup/settings");
});

test("Admin confirms a deadline extension and publishes a participant notice with email off", async ({ page, useSession }) => {
  await useSession(page, "captain-a");
  await page.goto("/account/settings");
  const email = page.getByRole("checkbox", { name: "Email notifications" });
  await expect(email).toBeChecked();
  await email.click();
  await expect(page.getByText("Email notifications disabled.")).toBeVisible();

  await useSession(page, "admin");
  await page.goto("/admin/tournaments/deadline-fixture");
  await expect(page.getByRole("heading", { name: "Deadline controls" })).toBeVisible();
  const path = "/api/v1/tournaments/deadline-fixture/";
  const before = await (await page.request.get(path)).json();

  await page.getByRole("combobox", { name: "Action", exact: true }).selectOption("emergency-override");
  await page.getByRole("textbox", { name: "Replacement name" }).fill("Updated deadline fixture");
  await page.getByRole("textbox", { name: "Reason", exact: true }).fill("Correct the displayed fixture name.");
  const override = page.getByRole("button", { name: "Apply emergency override" });
  await expect(override).toBeDisabled();
  await page.getByRole("checkbox", { name: /Confirm this change/ }).check();
  await override.click();
  await expect(page.getByRole("status")).toHaveText("Change recorded. Affected accounts: 2. Dashboard notices published.");
  const changed = await (await page.request.get(path)).json();
  expect(changed.name).toBe("Updated deadline fixture");
  expect(changed.submission_deadline).toBe(before.submission_deadline);

  await page.getByRole("combobox", { name: "Action", exact: true }).selectOption("extend-deadline");
  const next = await page.evaluate(() => {
    const date = new Date(Date.now() + 86_400_000);
    return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
  });
  await page.getByLabel("New deadline", { exact: true }).fill(next);
  await page.getByRole("textbox", { name: "Reason", exact: true }).fill("Allow another fixture submission.");
  const extend = page.getByRole("button", { name: "Extend deadline", exact: true });
  await expect(extend).toBeDisabled();
  await page.getByRole("checkbox", { name: /Confirm this change/ }).check();
  await extend.click();
  await expect(page.getByRole("status")).toHaveText("Change recorded. Affected accounts: 2. Dashboard notices published.");
  const after = await (await page.request.get(path)).json();
  expect(Date.parse(after.submission_deadline)).toBeGreaterThan(Date.parse(changed.submission_deadline));
  expect(after.registration_deadline).toBe(before.registration_deadline);

  await useSession(page, "captain-a");
  await page.goto("/notifications");
  await expect(page.getByRole("heading", { name: "Submission deadline extended" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "A setting of deadline-fixture was changed by an emergency override" })).toBeVisible();
  await expect(email).not.toBeChecked();
  const feed = await page.request.get("/api/v1/notifications/?tournament_id=deadline-fixture");
  expect(feed.ok()).toBe(true);
  expect((await feed.json()).items).toEqual(expect.arrayContaining([
    expect.objectContaining({ event_type: "deadline_extended", email_status: "disabled" }),
    expect.objectContaining({ event_type: "emergency_override", email_status: "disabled" }),
  ]));
  await email.click();
  await expect(page.getByText("Email notifications enabled.")).toBeVisible();
  await page.goto("/admin/tournaments/deadline-fixture");
  await expect(page.getByRole("alert")).toHaveText("Admin access is required to change deadlines and locked settings.");
});

test.describe("Staff deadline entry in a timezone with daylight saving", () => {
  test.use({ timezoneId: "America/New_York" });

  test("rejects skipped local times before creating a draft or extending a deadline", async ({ page, useSession }) => {
    await useSession(page, "admin");
    const year = new Date().getUTCFullYear() + 1;
    const marchFirst = new Date(Date.UTC(year, 2, 1)).getUTCDay();
    const day = String(8 + (7 - marchFirst) % 7).padStart(2, "0");
    const springChange = `${year}-03-${day}`;
    const skipped = `${springChange}T02:30`;
    const message = "must be a valid time in your browser's timezone.";
    let writes = 0;
    page.on("request", (request) => {
      const path = new URL(request.url()).pathname;
      if (request.method() === "POST" && (path === "/api/v1/tournaments/" || path.endsWith("/extend-deadline/"))) {
        writes++;
      }
    });

    await page.goto("/admin/manage-tournaments/new");
    await expect(page.getByText("Timezone America/New_York")).toBeVisible();
    await page.getByLabel("Tournament name").fill("Clock change fixture");
    const registration = page.getByLabel("Registration deadline");
    const create = page.getByRole("button", { name: "Create draft" });
    await registration.fill(skipped);
    await page.getByLabel("Submission deadline").fill(`${springChange}T01:45`);
    await create.click();
    await expect(page.getByRole("alert")).toHaveText(`Registration deadline ${message}`);
    expect(writes).toBe(0);
    await registration.fill(`${springChange}T01:30`);
    const draftRequest = page.waitForRequest((request) => request.method() === "POST" && request.url().endsWith("/api/v1/tournaments/"));
    await create.click();
    expect((await draftRequest).postDataJSON().registration_deadline).toBe(`${springChange}T06:30:00.000Z`);
    await expect(page.getByRole("heading", { name: "Clock change fixture" })).toBeVisible();
    await page.getByLabel("Confirm tournament approval").check();
    await page.getByRole("button", { name: "Approve tournament" }).click();
    await expect(page.getByText("Tournament approved.")).toBeVisible();
    const deadlineLink = page.getByRole("link", { name: "Deadline controls", exact: true }).last();
    const controls = (await deadlineLink.getAttribute("href"))!;
    await deadlineLink.click();

    const tournamentId = controls.split("/").at(-1)!;
    const path = `/api/v1/tournaments/${tournamentId}/extend-deadline/`;
    const extension = page.getByLabel("New deadline", { exact: true });
    const extend = page.getByRole("button", { name: "Extend deadline", exact: true });
    await extension.fill(skipped);
    await page.getByRole("textbox", { name: "Reason", exact: true }).fill("Fixture test around a clock change.");
    await page.getByRole("checkbox", { name: /Confirm this change/ }).check();
    await extend.click();
    await expect(page.getByRole("alert")).toHaveText(`New deadline ${message}`);
    expect(writes).toBe(1);
    await extension.fill(`${springChange}T03:30`);
    const saved = page.waitForResponse((response) => response.request().method() === "POST" && response.url().endsWith(path));
    await extend.click();
    const response = await saved;
    expect(response.ok()).toBe(true);
    expect(response.request().postDataJSON().new_deadline).toBe(`${springChange}T07:30:00.000Z`);
    await expect(page.getByRole("status")).toContainText("Change recorded.");
  });
});

test("Admin replaces and revokes invitations with plaintext visible only after replacement", async ({ page, useSession }) => {
  await useSession(page, "admin");
  await page.goto("/admin/invitations");
  await page.getByLabel("Tournament", { exact: true }).selectOption("invite-fixture");
  const path = "/api/v1/tournaments/invite-fixture/invitation-codes/";
  const initial = (await (await page.request.get(path)).json()).items;
  expect(initial).toHaveLength(1);
  const originalId = initial[0].id;
  await page.getByRole("button", { name: `Manage code ${originalId}` }).click();
  await page.getByRole("combobox", { name: "Action", exact: true }).selectOption("replace");
  await page.getByRole("textbox", { name: "Reason", exact: true }).fill("Replace the fixture invitation.");
  const replace = page.getByRole("button", { name: "Replace invitation" });
  await expect(replace).toBeDisabled();
  await page.getByRole("checkbox", { name: "Confirm this invitation change" }).check();
  await replace.click();
  const replacement = page.getByRole("region", { name: "Replacement code" });
  await expect(replacement.getByLabel("New invitation code")).toHaveText(/^[A-Z0-9-]+$/);
  const secret = (await replacement.getByLabel("New invitation code").textContent())!;
  const table = page.getByRole("table", { name: "Invitation metadata" });
  await expect(table.getByText("Replaced", { exact: true })).toBeVisible();
  const list = (await page.request.get(path));
  const metadata = await list.json();
  expect(JSON.stringify(metadata)).not.toContain(secret);
  expect(JSON.stringify(metadata)).not.toContain("Replace the fixture invitation.");
  const activeId = metadata.items.find((item: { status: string }) => item.status === "issued").id;
  await page.getByRole("button", { name: "Dismiss replacement code" }).click();
  await expect(page.getByText(secret, { exact: true })).toHaveCount(0);

  await page.getByRole("button", { name: `Manage code ${activeId}` }).click();
  await page.getByRole("textbox", { name: "Reason", exact: true }).fill("Revoke the fixture invitation.");
  await page.getByRole("checkbox", { name: "Confirm this invitation change" }).check();
  await page.getByRole("button", { name: "Revoke invitation" }).click();
  await expect(page.getByText("Invitation revoked.", { exact: true })).toBeVisible();
  await expect(table.getByText("revoked", { exact: true })).toBeVisible();

  await useSession(page, "organizer");
  await page.goto("/admin/invitations");
  await expect(page.getByRole("alert")).toHaveText("Admin access is required to manage invitation codes.");
  await expect(table).toHaveCount(0);
});

test("Organizer imports CSV and JSON rosters, corrects an unlocked row and sees the report", async ({ page, useSession }) => {
  await useSession(page, "organizer");
  await page.goto("/organizer/tournaments/roster-fixture");
  await page.getByRole("link", { name: "Manage roster" }).click();
  await expect(page.getByRole("heading", { name: "Official roster" })).toBeVisible();
  const entries = page.getByRole("table", { name: "Official roster entries" });
  const claimed = entries.getByRole("row").filter({ has: page.getByRole("rowheader", { name: "a@uni.edu", exact: true }) });
  await expect(claimed.getByText("Locked", { exact: true })).toBeVisible();

  const file = page.getByLabel("Roster file", { exact: true });
  await file.setInputFiles({
    name: "roster.csv", mimeType: "text/csv",
    buffer: Buffer.from("email,team_key,team_name,member_number,role\n" +
      "fixture-new@uni.edu,new-roster-team,New Fixture Team,1,captain\n" +
      "fixture-invalid@uni.edu,invalid-roster-team,Invalid Fixture Team,1,coach\n"),
  });
  await page.getByRole("button", { name: "Import roster", exact: true }).click();
  await expect(page.getByText("Created 1. Updated 0. Unchanged 0. Rejected 1.")).toBeVisible();
  await expect(page.getByRole("list", { name: "Rejected roster rows" }).getByText(/^Row 2:/)).toBeVisible();
  await expect(page.getByText("Teams awaiting a verified captain: new-roster-team.")).toBeVisible();
  await page.getByRole("button", { name: "Correct fixture-new@uni.edu", exact: true }).click();
  await page.getByRole("textbox", { name: "Official email", exact: true }).fill("fixture-corrected@uni.edu");
  await page.getByRole("button", { name: "Save correction" }).click();
  await expect(entries.getByRole("rowheader", { name: "fixture-corrected@uni.edu" })).toBeVisible();

  await file.setInputFiles({
    name: "roster.json", mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify({ rows: [
      { email: "fixture-json@uni.edu", team_key: "json-roster-team", team_name: "JSON Fixture Team",
        member_number: 1, role: "captain" },
    ] })),
  });
  await page.getByRole("button", { name: "Import roster", exact: true }).click();
  await expect(entries.getByRole("rowheader", { name: "fixture-json@uni.edu" })).toBeVisible();
  await page.goto("/organizer/tournaments/invite-fixture/roster");
  await expect(page.getByText("This tournament is unavailable.")).toBeVisible();
  await expect(entries).toHaveCount(0);
});

test("Organizer selects maps, generates a bracket and separately queues the ready round", async ({ page, useSession }) => {
  await useSession(page, "organizer");
  await page.goto("/organizer/tournaments/roster-fixture/rounds");
  await page.getByRole("combobox", { name: "Available map pools", exact: true }).selectOption("browser-map-pool");
  await page.getByRole("button", { name: "Save map pool", exact: true }).click();
  await expect(page.getByText("Map pool selected.", { exact: true })).toBeVisible();
  await expect(page.getByText("Selected pool: browser-map-pool", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Generate bracket" })).toHaveCount(0);

  await page.goto("/organizer/tournaments/round-fixture");
  await page.getByRole("link", { name: "Manage rounds" }).click();
  const draw = page.getByRole("button", { name: "Generate bracket", exact: true });
  await expect(draw).toBeDisabled();
  await page.getByRole("checkbox", { name: "Confirm bracket generation" }).check();
  await draw.click();
  await expect(page.getByText("Bracket generated. No rounds have been started.")).toBeVisible();
  const start = page.getByRole("button", { name: "Start round 1", exact: true });
  await expect(start).toBeDisabled();
  await page.getByRole("checkbox", { name: "Confirm start of round 1" }).check();
  await start.click();
  await expect(page.getByText("Round 1 queued.", { exact: true })).toBeVisible();
  await expect(page.getByText("running · 1 pairing", { exact: true })).toBeVisible();
  await expect(start).toHaveCount(0);

  await page.goto("/organizer/tournaments/invite-fixture/rounds");
  await expect(page.getByText("This tournament is unavailable.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Generate bracket" })).toHaveCount(0);
});

test("Organizer draws without a team whose upload check stopped", async ({ page, useSession }) => {
  await useSession(page, "organizer");
  await page.goto("/organizer/tournaments/stopped-fixture/rounds");
  const draw = page.getByRole("button", { name: "Generate bracket", exact: true });
  const skip = page.getByRole("checkbox", { name: /^Draw without the stopped checks of stop-c\./ });
  await page.getByRole("checkbox", { name: "Confirm bracket generation" }).check();
  await expect(skip).toHaveCount(0);
  await draw.click();
  await expect(page.getByRole("alert")).toContainText("The pending submission checks stopped without a result.");
  await expect(skip).not.toBeChecked();
  await skip.check();
  await draw.click();
  await expect(page.getByText("Bracket generated. Excluded teams: stop-c.", { exact: true })).toBeVisible();
  await expect(page.getByText("2 teams in the draw.", { exact: true })).toBeVisible();
});

test("Organizer views assigned teams and downloads verified source with audit", async ({ page, useSession }) => {
  await useSession(page, "organizer");
  await page.goto("/organizer/tournaments/cup");
  await page.getByRole("link", { name: "View teams", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Tournament teams" })).toBeVisible();
  const select = page.getByRole("combobox", { name: "Team", exact: true });
  const profile = page.getByRole("region", { name: "Selected team" });
  await select.selectOption("tb");
  await expect(profile.getByRole("heading", { name: "TB", exact: true })).toBeVisible();
  await expect(profile.getByText("Eliminated", { exact: true })).toBeVisible();
  await select.selectOption("ta");
  await expect(profile.getByRole("heading", { name: "TA", exact: true })).toBeVisible();
  await expect(profile.getByRole("table", { name: "Verified team members" }).getByText("Captain")).toBeVisible();
  await expect(page.getByText("a@uni.edu")).toHaveCount(0);
  await expect(page.getByLabel("Python bot or bundle")).toHaveCount(0);

  const downloadEvent = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download v1", exact: true }).click();
  const download = await downloadEvent;
  expect(download.suggestedFilename()).toBe("bot.py");
  expect(await readFile(await download.path(), "utf8")).toBe("def turn():\n    pass\n");
  const response = await page.request.get("/api/v1/tournaments/cup/audit-logs/?limit=200");
  expect(response.ok()).toBe(true);
  const audit = (await response.json()).items;
  expect(audit).toContainEqual(expect.objectContaining({
    source: "submissions", action: "download", detail: expect.objectContaining({ submission_id: "ta-v1", role: "organizer" }),
  }));

  await page.goto("/organizer/tournaments/invite-fixture/teams");
  await expect(page.getByText("This tournament is unavailable.")).toBeVisible();
  await expect(page.getByRole("link", { name: /Download v/ })).toHaveCount(0);
});

test("Organizer and Admin issue only eligible first codes through scoped console views", async ({ page, useSession }) => {
  await useSession(page, "organizer");
  await page.goto("/organizer/tournaments/issue-fixture/roster");
  const issuance = page.getByRole("region", { name: "Issue first invitation codes" });
  await expect(issuance.getByRole("checkbox", { name: "already-issued@uni.edu" })).toHaveCount(0);
  await issuance.getByRole("checkbox", { name: "first-ready@uni.edu" }).check();
  await issuance.getByRole("button", { name: "Issue selected codes" }).click();
  const receipt = issuance.getByRole("region", { name: "Initial invitation receipt" });
  await expect(receipt.getByRole("status")).toHaveText("Issued 1. Skipped 0.");
  const codeRow = receipt.getByRole("row").filter({
    has: page.getByRole("rowheader", { name: "first-ready@uni.edu", exact: true }),
  });
  const code = (await codeRow.locator("code").textContent())!;
  expect(code).toMatch(/^[A-Z0-9-]+$/);
  await expect(issuance.getByRole("checkbox", { name: "first-ready@uni.edu" })).toHaveCount(0);
  const path = "/api/v1/tournaments/issue-fixture/invitation-codes/";
  const metadata = await (await page.request.get(path)).json();
  expect(JSON.stringify(metadata)).not.toContain(code);
  await receipt.getByRole("button", { name: "Dismiss issuance receipt" }).click();
  await expect(page.getByText(code, { exact: true })).toHaveCount(0);

  await useSession(page, "admin");
  await page.goto("/admin/invitations");
  await page.getByLabel("Tournament", { exact: true }).selectOption("issue-fixture");
  await issuance.getByRole("checkbox", { name: "second-ready@uni.edu" }).check();
  // No sender is configured here; report a failed handoff on the real response to check how it is shown.
  await page.route(`**${path}`, async (route) => {
    if (route.request().method() !== "POST") return route.fallback();
    const response = await route.fetch();
    const body = await response.json();
    expect(body.issued[0]).not.toHaveProperty("delivery");
    body.issued[0].delivery = "failed";
    await route.fulfill({ response, json: body });
  });
  await issuance.getByRole("button", { name: "Issue selected codes" }).click();
  await expect(receipt.getByRole("status")).toHaveText("Issued 1. Skipped 0.");
  await expect(receipt.getByRole("cell", { name: "Not sent" })).toBeVisible();
  await expect(receipt.getByText("Match each code to its roster entry and share it privately.")).toBeVisible();
  await expect(issuance.getByText("No roster entries are eligible for first issuance.")).toBeVisible();
  const finalList = (await (await page.request.get(path)).json()).items;
  expect(finalList).toHaveLength(3);
});

test("Admin creates, edits, directly approves and opens a tournament", async ({ page, useSession }) => {
  const list = "/admin/manage-tournaments";
  await useSession(page, "admin");
  await page.goto("/admin/approvals");
  await page.getByRole("link", { name: "Manage tournaments", exact: true }).click();
  await expect(page.getByRole("table", { name: "All tournaments" })).toBeVisible();
  await page.getByRole("link", { name: "Unsubmitted Organizer fixture" }).click();
  await expect(page.getByRole("heading", { name: "Unsubmitted Organizer fixture" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Edit tournament" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Approve tournament" })).toHaveCount(0);

  await page.getByRole("link", { name: "All tournaments" }).click();
  await page.getByRole("link", { name: "New tournament", exact: true }).click();
  await expect(page).toHaveURL(`${list}/new`);
  await page.getByLabel("Tournament name").fill("Admin browser fixture");
  const deadlines = await page.evaluate(() => [2, 3].map((days) => {
    const date = new Date(Date.now() + days * 86_400_000);
    return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
  }));
  await page.getByLabel("Registration deadline").fill(deadlines[0]);
  await page.getByLabel("Submission deadline").fill(deadlines[1]);
  await page.getByRole("button", { name: "Create draft" }).click();
  await expect(page.getByRole("heading", { name: "Admin browser fixture" })).toBeVisible();
  const settings = new URL(page.url()).pathname;
  const id = settings.split("/").at(-2)!;
  const path = `/api/v1/tournaments/${id}/`;
  const draft = await (await page.request.get(path)).json();
  expect(draft).toMatchObject({ status: "draft", created_by_role: "admin" });
  const csrf = (await (await page.request.get("/api/v1/auth/session/")).json()).csrf;
  expect((await page.request.patch(path, {
    headers: { "X-CSRFToken": csrf },
    data: { expected_version: draft.version, description: "Concurrent fixture edit." },
  })).ok()).toBe(true);

  const description = page.getByRole("textbox", { name: "Description", exact: true });
  await description.fill("Stale fixture edit.");
  const save = page.getByRole("button", { name: "Save settings" });
  await save.click();
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(save).toBeDisabled();
  await page.getByRole("button", { name: "Refresh tournament" }).click();
  await expect(description).toHaveValue("Concurrent fixture edit.");
  await description.fill("Reviewed fixture settings.");
  await save.click();
  await expect(page.getByText("Tournament settings saved.")).toBeVisible();

  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
  await expect(page.getByRole("button", { name: "Sign out" })).toBeInViewport();
  await page.screenshot({ path: test.info().outputPath("admin-settings-desktop.png"), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("admin-settings-mobile.png"), fullPage: true });
  const approve = page.getByRole("button", { name: "Approve tournament" });
  await expect(approve).toBeDisabled();
  await page.getByLabel("Confirm tournament approval").check();
  await approve.click();
  await expect(page.getByText("Tournament approved.")).toBeVisible();
  await page.getByRole("button", { name: "Open registration" }).click();
  await expect(page.getByText("Registration is open.")).toBeVisible();
  expect(await (await page.request.get(path)).json()).toMatchObject({
    status: "registration_open", description: "Reviewed fixture settings.",
  });
  await page.getByRole("link", { name: "Deadline controls", exact: true }).last().click();
  await expect(page).toHaveURL(`/admin/tournaments/${id}`);
  await page.getByRole("link", { name: "Tournament settings", exact: true }).click();
  await expect(page).toHaveURL(settings);

  await useSession(page, "organizer");
  await page.goto(`${list}/new`);
  await expect(page.getByRole("alert")).toHaveText("Admin access is required to manage tournaments here.");
  await expect(page.getByRole("button", { name: "Create draft" })).toHaveCount(0);
});

test("a rostered participant registers with an invitation and signs in", async ({
  page, browser, useSession,
}) => {
  const staff = await browser.newContext({ baseURL: test.info().project.use.baseURL });
  let code = "";
  try {
    const admin = await staff.newPage();
    await useSession(admin, "admin");
    const csrf = (await (await admin.request.get("/api/v1/auth/session/")).json()).csrf;
    const send = async (path: string, data: object) => {
      const response = await admin.request.post(path, {
        data, headers: { "X-CSRFToken": csrf, "Idempotency-Key": crypto.randomUUID() },
      });
      expect(response.ok(), `${path}: ${await response.text()}`).toBe(true);
      return response.json();
    };
    const days = (count: number) => new Date(Date.now() + count * 86_400_000).toISOString();
    const cup = await send("/api/v1/tournaments/", {
      name: "Signup browser fixture", description: "", registration_deadline: days(2), submission_deadline: days(3),
    });
    const root = `/api/v1/tournaments/${cup.id}`;
    const approved = await send(`${root}/approve/`, { confirm: true, expected_version: cup.version });
    await send(`${root}/open-registration/`, { expected_version: approved.version });
    await send(`${root}/roster/import/`, { rows: [
      { email: "signup@uni.edu", team_key: "signup-team", team_name: "Signup Team", member_number: 1, role: "captain" },
    ] });
    const roster = await (await admin.request.get(`${root}/roster/`)).json();
    code = (await send(`${root}/invitation-codes/`, { roster_entry_ids: [roster.items[0].id] })).issued[0].code;

    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/");
    await page.getByRole("link", { name: "Register with an invitation" }).click();
    await expect(page).toHaveURL("/register");
    await page.goto(`/register?tournament=${cup.id}`);
    await expect(page.getByLabel("Tournament ID")).toHaveValue(cup.id);
    await page.getByLabel("Official email").fill("Signup@uni.edu");
    await page.getByLabel("Invitation code").fill("AAAAA-AAAAA-AAAAA-AAAAA");
    await page.getByLabel("Password", { exact: true }).fill("browser-signup-passphrase");
    await page.getByLabel("Repeat password").fill("browser-signup-passphrasf");
    const submit = page.getByRole("button", { name: "Register", exact: true });
    await submit.click();
    await expect(page.getByRole("alert")).toContainText("The passwords do not match.");
    await page.getByLabel("Repeat password").fill("browser-signup-passphrase");
    await submit.click();
    await expect(page.getByRole("alert")).toContainText("The email and the invitation code do not match the roster.");
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.screenshot({ path: test.info().outputPath("register-mobile.png"), fullPage: true });
    await page.getByLabel("Invitation code").fill(code.toLowerCase());
    await page.getByLabel("Invitation code").press("Enter");
    // The code was sent only to this address, so it proves the address: there is no email step.
    await expect(page.getByRole("heading", { name: "You're in." })).toBeFocused();
    await page.screenshot({ path: test.info().outputPath("register-complete-mobile.png"), fullPage: true });
  } finally {
    await staff.close();
  }

  await page.setViewportSize({ width: 1280, height: 720 });
  await page.getByRole("link", { name: "Sign in" }).click();
  await page.getByLabel("Email or username", { exact: true }).fill("Signup@uni.edu");
  await page.getByLabel("Password", { exact: true }).fill("browser-signup-passphrase");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL("/dashboard");
  await expect(page.getByRole("heading", { name: "Signup browser fixture" })).toBeVisible();
});

// Unfinished sign-ups come from the optional email step; the fixture seeds them.
test("an unfinished sign-up is verified by its link and password", async ({ page }) => {
  await page.goto("/resend-verification");
  await page.getByLabel("Official email").fill("verify-pending@uni.edu");
  await page.getByRole("button", { name: "Request a verification link" }).click();
  await expect(page.getByRole("heading", { name: "Ask your Organizer." })).toBeFocused();
  await expect(page.getByText("Ask your Organizer for a verification link.")).toBeVisible();
  // No email sender is configured, so the operator command supplies the link.
  const verificationLink = await accountLink("verification_link", "verify-pending@uni.edu");
  await page.goto("/verify-email");
  await expect(page.getByRole("heading", { name: "Open your link." })).toBeVisible();
  await page.goto(verificationLink);
  await page.getByLabel("Password", { exact: true }).fill("not-the-chosen-passphrase");
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page.getByRole("alert")).toContainText("Enter the password chosen at registration.");
  await page.screenshot({ path: test.info().outputPath("verify-desktop.png"), fullPage: true });
  await page.getByLabel("Password", { exact: true }).fill("pending-fixture-passphrase");
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page.getByRole("heading", { name: "Email verified." })).toBeFocused();
  await expect(page).toHaveURL("/verify-email");
});

test("a participant resets a forgotten password", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/login");
  await page.getByRole("link", { name: "Forgot your password?" }).click();
  await expect(page).toHaveURL("/reset-password");
  await page.getByLabel("Official email").fill("signup@uni.edu");
  await page.getByRole("button", { name: "Request a reset link" }).click();
  // No email sender is configured, so the operator command supplies the link.
  await expect(page.getByRole("heading", { name: "Ask your Organizer." })).toBeFocused();
  const resetLink = await accountLink("password_reset_link", "signup@uni.edu");
  await page.goto(resetLink);
  const password = page.getByLabel("New password");
  const save = page.getByRole("button", { name: "Save new password" });
  await password.fill("browser-replacement-passphrase");
  await page.getByLabel("Repeat password").fill("browser-replacement-passphrasf");
  await save.click();
  await expect(page.getByRole("alert")).toContainText("The passwords do not match.");
  await page.getByLabel("Repeat password").fill("browser-replacement-passphrase");
  await save.click();
  await expect(page.getByRole("heading", { name: "Password changed." })).toBeFocused();
  await expect(page).toHaveURL("/reset-password");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("password-changed-mobile.png"), fullPage: true });

  // The link works once, including when it is opened afresh.
  await page.goto("about:blank");
  await page.goto(resetLink);
  await password.fill("browser-second-passphrase");
  await page.getByLabel("Repeat password").fill("browser-second-passphrase");
  await save.click();
  await expect(page.getByRole("alert")).toContainText("This reset link is not valid.");
  await page.getByRole("link", { name: "Request a new link" }).click();
  await expect(page.getByRole("heading", { name: "Reset your password." })).toBeVisible();

  await page.goto("/login");
  await page.getByLabel("Email or username", { exact: true }).fill("signup@uni.edu");
  await page.getByLabel("Password", { exact: true }).fill("browser-replacement-passphrase");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL("/dashboard");
});

test("password recovery verifies a pending registration and opens the dashboard", async ({ page }) => {
  const email = "pending-recovery@uni.edu";
  const original = "pending-fixture-passphrase";
  const replacement = "verified-fixture-passphrase";
  await page.setViewportSize({ width: 390, height: 844 });
  const verification = await accountLink("verification_link", email);

  await page.goto("/login");
  const signIn = async (password: string) => {
    await page.getByLabel("Email or username", { exact: true }).fill(email);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
  };
  await signIn(original);
  await expect(page.getByRole("alert")).toContainText("Invalid username or password.");
  await page.getByRole("link", { name: "Forgot your password?" }).click();
  await page.getByLabel("Official email").fill(email);
  await page.getByRole("button", { name: "Request a reset link" }).click();
  await expect(page.getByRole("heading", { name: "Ask your Organizer." })).toBeFocused();
  await page.goto(await accountLink("password_reset_link", email));
  await page.getByLabel("New password").fill(replacement);
  await page.getByLabel("Repeat password").fill(replacement);
  await page.getByRole("button", { name: "Save new password" }).press("Enter");
  await expect(page.getByRole("heading", { name: "Password changed." })).toBeFocused();
  await expect(page.getByText("Your email is verified. Sign in with the new password to open your tournament dashboard.")).toBeVisible();
  await expect(page).toHaveURL("/reset-password");

  await page.goto(verification);
  await page.getByLabel("Password", { exact: true }).fill(original);
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page.getByRole("alert")).toContainText("This verification link is not valid.");
  await page.goto("/login");
  await signIn(replacement);
  await expect(page).toHaveURL("/dashboard");
  await expect(page.getByRole("heading", { name: "Tournament pending-recovery-fixture" })).toBeVisible();
});

test("an Organizer deletes an archived team and only an Admin restores it", async ({ page, browser, useSession }) => {
  await useSession(page, "organizer");
  await page.goto("/organizer/tournaments/zz-team-archive/teams");
  const panel = page.getByRole("region", { name: "Delete team profile" });
  const remove = panel.getByRole("button", { name: "Delete team profile" });
  await expect(remove).toBeDisabled();
  await panel.getByLabel("Reason").fill("Browser fixture withdrawal");
  await panel.getByRole("checkbox", { name: "Confirm deleting retiring-team" }).check();
  await remove.click();
  const deleted = page.getByRole("region", { name: "Deleted team" });
  await expect(deleted.getByRole("status")).toHaveText("Team profile deleted.");
  await expect(deleted.getByRole("heading", { name: "Deleted team" })).toBeFocused();
  await expect(deleted.getByText("Only an Admin can restore it.")).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("deleted-team-mobile.png"), fullPage: true });

  const member = await browser.newContext({ baseURL: test.info().project.use.baseURL });
  try {
    const captain = await member.newPage();
    await useSession(captain, "captain-a");
    const profile = "/api/v1/tournaments/zz-team-archive/teams/retiring-team/";
    expect((await captain.request.get(profile)).status()).toBe(404);

    const admin = await member.browser()!.newContext({ baseURL: test.info().project.use.baseURL });
    try {
      const staff = await admin.newPage();
      await useSession(staff, "admin");
      await staff.goto("/admin/manage-tournaments/zz-team-archive/teams");
      const restore = staff.getByRole("region", { name: "Deleted team" });
      await restore.getByLabel("Reason").fill("Browser fixture restore");
      await restore.getByRole("checkbox", { name: "Confirm restoring retiring-team" }).check();
      await restore.getByRole("button", { name: "Restore team" }).click();
      await expect(staff.getByRole("region", { name: "Delete team profile" }).getByRole("status"))
        .toHaveText("Team profile restored.");
    } finally {
      await admin.close();
    }
    expect((await captain.request.get(profile)).status()).toBe(200);
  } finally {
    await member.close();
  }
});

test("a competing participant queues account deletion by keyboard and cancels it", async ({ page, useSession }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await useSession(page, "captain-a");
  await page.goto("/account/settings");
  const panel = page.getByRole("region", { name: "Delete account" });
  const request = panel.getByRole("button", { name: "Request deletion" });
  await expect(request).toBeDisabled();
  await panel.getByRole("checkbox", { name: "I want to delete my account" }).focus();
  await page.keyboard.press("Space");
  await panel.getByLabel("Password to confirm deletion").fill("test-fixture-passphrase");
  await request.focus();
  await page.keyboard.press("Enter");
  await expect(panel.getByRole("status")).toHaveText("Deletion requested.");
  await expect(panel.getByRole("heading", { name: "Delete account" })).toBeFocused();
  await expect(panel.getByText(/^Waiting while your team competes in /)).toBeVisible();
  await page.reload();
  await expect(panel.getByText(/^Waiting while your team competes in /)).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("deletion-queued-mobile.png"), fullPage: true });
  const staff = await page.context().browser()!.newContext({ baseURL: test.info().project.use.baseURL });
  try {
    const admin = await staff.newPage();
    await useSession(admin, "admin");
    await admin.goto("/admin");
    const counts = admin.getByRole("table", { name: "Unfinished requests" });
    await expect(counts.getByRole("row").filter({ hasText: "Waiting for the team" }).getByRole("cell"))
      .toHaveText("1");
  } finally {
    await staff.close();
  }
  await panel.getByRole("button", { name: "Cancel deletion request" }).click();
  await expect(panel.getByRole("status")).toHaveText("Deletion request cancelled.");
  await expect(request).toBeDisabled();
  await expect(panel.getByLabel("Password to confirm deletion")).toHaveValue("");
});

test("Admin assigns and revokes a tournament Organizer with a reason", async ({ page, browser, useSession }) => {
  await useSession(page, "admin");
  await page.goto("/admin/manage-tournaments/zz-team-archive/settings");
  await page.getByRole("link", { name: "Assigned Organizers" }).click();
  await expect(page).toHaveURL("/admin/manage-tournaments/zz-team-archive/organizers");
  const table = page.getByRole("table", { name: "Current assignments" });
  await expect(table.getByRole("rowheader", { name: "organizer", exact: true })).toBeVisible();
  const assign = page.getByRole("region", { name: "Assign an Organizer" });
  await assign.getByLabel("Organizer").selectOption({ label: "relief-organizer" });
  await expect(assign.getByRole("button", { name: "Assign Organizer" })).toBeDisabled();
  await assign.getByLabel("Reason").fill("Browser fixture cover");
  await assign.getByRole("checkbox", { name: "Confirm assigning relief-organizer" }).check();
  await assign.getByRole("button", { name: "Assign Organizer" }).click();
  await expect(page.getByRole("status").filter({ hasText: /^Organizer assigned\.$/ })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Assigned Organizers", level: 1 })).toBeFocused();
  await expect(table.getByRole("rowheader", { name: "relief-organizer" })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("assignments-mobile.png"), fullPage: true });

  const relief = await browser.newContext({ baseURL: test.info().project.use.baseURL });
  try {
    const other = await relief.newPage();
    await useSession(other, "relief-organizer");
    const tournament = "/api/v1/tournaments/zz-team-archive/";
    expect((await other.request.get(tournament)).status()).toBe(200);
    await page.getByRole("button", { name: "Revoke relief-organizer" }).click();
    const current = page.getByRole("region", { name: "Current access" });
    await current.getByLabel("Reason").fill("Browser fixture cover ended");
    await current.getByRole("checkbox", { name: "Confirm revoking relief-organizer" }).check();
    await current.getByRole("button", { name: "Revoke assignment" }).click();
    await expect(page.getByRole("status").filter({ hasText: /^Assignment revoked\.$/ })).toBeVisible();
    await expect(table.getByRole("rowheader", { name: "relief-organizer" })).toHaveCount(0);
    expect((await other.request.get(tournament)).status()).toBe(404);
  } finally {
    await relief.close();
  }
});

test("Admin reaches Organizer accounts and assignments beyond the first API page", async ({ page, useSession }) => {
  await useSession(page, "admin");
  const organizers = Array.from({ length: 200 }, (_, index) => ({
    id: String(100_000 + index), username: `Fixture Organizer ${index + 1}`,
  }));
  let mixedRevision = true;
  await page.route(/\/api\/v1\/admin\/organizers\/\?/, async (route) => {
    const url = new URL(route.request().url());
    const second = url.searchParams.get("offset") === "200";
    url.searchParams.set("offset", "0");
    const response = await route.fetch({ url: url.href });
    const data = await response.json();
    await route.fulfill({
      response, json: second ? data : { items: organizers, next_offset: 200 },
    });
  });
  await page.route(/\/api\/v1\/tournaments\/zz-team-archive\/organizer-assignments\/\?/, async (route) => {
    const url = new URL(route.request().url());
    const second = url.searchParams.get("offset") === "200";
    url.searchParams.set("offset", "0");
    const response = await route.fetch({ url: url.href });
    const data = await response.json();
    await route.fulfill({
      response, json: second
        ? { ...data, access_version: data.access_version + Number(mixedRevision) }
        : {
          ...data, next_offset: 200,
          items: organizers.map((organizer, index) => ({
            id: String(200_000 + index), organizer_user_id: organizer.id,
            assigned_at: "2026-01-01T00:00:00Z", active: true,
          })),
        },
    });
  });

  await page.goto("/admin/manage-tournaments/zz-team-archive/organizers");
  await expect(page.getByRole("alert")).toContainText("Organizer assignments changed while loading.");
  const current = page.getByRole("region", { name: "Current access" });
  await expect(current).toHaveCount(0);
  mixedRevision = false;
  await page.getByRole("button", { name: "Refresh assignments" }).click();
  const table = page.getByRole("table", { name: "Current assignments" });
  await expect(table.getByRole("rowheader", { name: "Fixture Organizer 1", exact: true })).toBeVisible();

  const assign = page.getByRole("region", { name: "Assign an Organizer" });
  await assign.getByLabel("Organizer").selectOption({ label: "relief-organizer" });
  await assign.getByLabel("Reason").fill("Browser fixture assignment on a later page");
  await assign.getByRole("checkbox", { name: "Confirm assigning relief-organizer" }).check();
  await assign.getByRole("button", { name: "Assign Organizer" }).click();
  await expect(page.getByRole("status").filter({ hasText: /^Organizer assigned\.$/ })).toBeVisible();

  const pages = current.getByRole("navigation", { name: "Organizer assignment pages" });
  for (let next = 2; next <= 5; next += 1) {
    await pages.getByRole("button", { name: "Next" }).click();
    await expect(pages.getByText(`Page ${next}`, { exact: true })).toBeVisible();
  }
  await expect(table.getByRole("rowheader", { name: "organizer", exact: true })).toBeVisible();
  await expect(table.getByRole("rowheader", { name: "relief-organizer", exact: true })).toBeVisible();
  await current.getByRole("button", { name: "Revoke relief-organizer", exact: true }).click();
  await current.getByLabel("Reason").fill("Browser fixture assignment ended");
  await current.getByRole("checkbox", { name: "Confirm revoking relief-organizer" }).check();
  await current.getByRole("button", { name: "Revoke assignment" }).click();
  await expect(page.getByRole("status").filter({ hasText: /^Assignment revoked\.$/ })).toBeVisible();
  await expect(table.getByRole("rowheader", { name: "organizer", exact: true })).toBeVisible();
  await expect(table.getByRole("rowheader", { name: "relief-organizer", exact: true })).toHaveCount(0);
});

test("Admin reviews the counts and permanently deletes a tournament", async ({ page, useSession }) => {
  await useSession(page, "admin");
  const csrf = (await (await page.request.get("/api/v1/auth/session/")).json()).csrf;
  const send = async (path: string, data: object) => {
    const response = await page.request.post(path, {
      data, headers: { "X-CSRFToken": csrf, "Idempotency-Key": crypto.randomUUID() },
    });
    expect(response.ok(), `${path}: ${await response.text()}`).toBe(true);
    return response.json();
  };
  const days = (count: number) => new Date(Date.now() + count * 86_400_000).toISOString();
  const cup = await send("/api/v1/tournaments/", {
    name: "Disposable browser fixture", description: "", registration_deadline: days(2), submission_deadline: days(3),
  });
  await send(`/api/v1/tournaments/${cup.id}/roster/import/`, { rows: [
    { email: "gone@uni.edu", team_key: `gone-${cup.id.slice(0, 8)}`, team_name: "Gone", member_number: 1, role: "captain" },
  ] });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`/admin/manage-tournaments/${cup.id}/settings`);
  const panel = page.getByRole("region", { name: "Delete permanently" });
  await panel.getByRole("button", { name: "Review what would be removed" }).click();
  await expect(panel.getByRole("heading", { name: "Delete permanently" })).toBeFocused();
  await expect(panel.locator("dl > div").filter({ hasText: "Roster entries" }).locator("dd")).toHaveText("1");
  const remove = panel.getByRole("button", { name: "Delete tournament permanently" });
  await expect(remove).toBeDisabled();
  await panel.getByLabel("Reason").fill("Browser fixture cleanup");
  await expect(remove).toBeDisabled();
  await panel.getByRole("checkbox", { name: "Confirm permanently deleting Disposable browser fixture" }).check();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("deletion-review-mobile.png"), fullPage: true });
  await remove.click();
  await expect(panel.getByRole("status"))
    .toHaveText("Disposable browser fixture was permanently deleted. Its audit history is kept.");
  await expect(panel.getByRole("heading", { name: "Delete permanently" })).toBeFocused();
  expect((await page.request.get(`/api/v1/tournaments/${cup.id}/`)).status()).toBe(404);
  await panel.getByRole("link", { name: "All tournaments" }).click();
  await expect(page.getByRole("table", { name: "All tournaments" })).toBeVisible();
  await expect(page.getByText("Disposable browser fixture")).toHaveCount(0);
  const audit = await (await page.request.get(`/api/v1/admin/audit-logs/?tournament_id=${cup.id}`)).json();
  expect(audit.items.map((item: { action: string }) => item.action))
    .toEqual(expect.arrayContaining(["roster_import", "delete", "tournament_data_removed"]));
});

test("Admin suspends an account and reactivates it", async ({ page, useSession }) => {
  await useSession(page, "admin");
  await page.goto("/admin/accounts");
  const table = page.getByRole("table", { name: "Account list" });
  const row = table.getByRole("row").filter({ has: page.getByRole("rowheader", { name: "password-fixture" }) });
  await expect(row).toContainText("active");
  await expect(page.getByRole("button", { name: "Suspend admin" })).toHaveCount(0);

  const apply = async (verb: "Suspend" | "Reactivate", confirmation: string) => {
    await page.getByRole("button", { name: `${verb} password-fixture` }).press("Enter");
    const form = page.getByRole("region", { name: `${verb} password-fixture` });
    await expect(form.getByRole("heading")).toBeFocused();
    const submit = form.getByRole("button", { name: verb, exact: true });
    await form.getByLabel("Reason").fill("Browser fixture access change");
    await expect(submit).toBeDisabled();
    await form.getByRole("checkbox", { name: confirmation }).check();
    await submit.press("Enter");
  };

  await page.setViewportSize({ width: 390, height: 844 });
  await apply("Suspend", "Confirm suspending password-fixture");
  await expect(page.getByRole("status").filter({ hasText: "password-fixture was suspended." })).toBeVisible();
  await expect(row).toContainText("suspended");
  await expect(page.getByRole("button", { name: "Change role of password-fixture" })).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await apply("Reactivate", "Confirm reactivating password-fixture");
  await expect(page.getByRole("status").filter({ hasText: "password-fixture was reactivated." })).toBeVisible();
  await expect(row).toContainText("active");
});

test("Admin changes an account role and keeps the last Admin", async ({ page, browser, useSession }) => {
  await useSession(page, "admin");
  await page.goto("/admin");
  await page.getByRole("navigation", { name: "Console" }).getByRole("link", { name: "Accounts and roles" }).click();
  await expect(page).toHaveURL("/admin/accounts");
  const table = page.getByRole("table", { name: "Account list" });
  const row = table.getByRole("row").filter({ has: page.getByRole("rowheader", { name: "relief-organizer" }) });
  const role = row.getByRole("cell").first();
  await expect(role).toContainText("Organizer");

  const change = async (account: string, role: string, confirmation: string, view: Page = page) => {
    await view.getByRole("button", { name: `Change role of ${account}` }).click();
    await expect(view.getByRole("heading", { name: `Change role of ${account}` })).toBeFocused();
    const form = view.getByRole("region", { name: `Change role of ${account}` });
    await form.getByLabel("New role").selectOption({ label: role });
    const submit = form.getByRole("button", { name: "Change role", exact: true });
    await expect(submit).toBeDisabled();
    await form.getByLabel("Reason").fill("Browser fixture role change");
    await form.getByRole("checkbox", { name: confirmation }).check();
    await submit.click();
  };

  await page.setViewportSize({ width: 390, height: 844 });
  await change("relief-organizer", "Participant", "Confirm making relief-organizer a Participant");
  const confirmation = page.getByRole("status").filter({ hasText: /^Role of relief-organizer changed to Participant\.$/ });
  await expect(confirmation).toBeVisible();
  await expect(page.getByRole("heading", { name: "Accounts and roles", level: 1 })).toBeFocused();
  await expect(role).toContainText("Participant");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("accounts-mobile.png"), fullPage: true });
  await change("relief-organizer", "Organizer", "Confirm making relief-organizer an Organizer");
  await expect(role).toContainText("Organizer");

  // The only Admin cannot step down; the refusal is shown and the form waits for a refresh.
  await change("admin", "Organizer", "Confirm making admin an Organizer");
  await expect(page.getByRole("alert")).toContainText("The last active Admin cannot lose that role.");
  await expect(page.getByText("Refresh accounts before trying again.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Change role", exact: true })).toBeDisabled();
  await page.getByRole("button", { name: "Refresh accounts" }).click();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Change role of admin" })).toHaveCount(0);

  // An Admin who gives up their own role leaves the screen at once.
  await change("relief-organizer", "Admin", "Confirm making relief-organizer an Admin");
  await expect(role).toContainText("Admin");
  const other = await browser.newContext({ baseURL: test.info().project.use.baseURL });
  try {
    const relief = await other.newPage();
    await useSession(relief, "relief-organizer");
    await relief.goto("/admin/accounts");
    await change("relief-organizer", "Organizer", "Confirm making relief-organizer an Organizer", relief);
    await expect(relief).toHaveURL("/dashboard");
    await relief.goto("/admin/accounts");
    await expect(relief.getByRole("alert")).toHaveText("Admin access is required to manage accounts.");
  } finally {
    await other.close();
  }
});

test("the dispute queue pages to older reviews", async ({ page, useSession }) => {
  await useSession(page, "organizer");
  const requested: string[] = [];
  // Fifty-one real disputes would be slow to seed, so the first page reports that another one follows.
  await page.route("**/api/v1/tournaments/cup/disputes/?*", async (route) => {
    const query = new URL(route.request().url()).searchParams;
    requested.push(`${query.get("limit")}:${query.get("offset")}`);
    const response = await route.fetch();
    const body = await response.json();
    await route.fulfill({ response, json: query.get("offset") === "0" ? { ...body, next_offset: 50 } : body });
  });
  await page.goto("/tournaments/cup/disputes");
  const pages = page.getByRole("navigation", { name: "Dispute pages" });
  await expect(pages.getByText("Page 1")).toBeVisible();
  await expect(pages.getByRole("button", { name: "Newer" })).toBeDisabled();
  await pages.getByRole("button", { name: "Older" }).click();
  await expect(pages.getByText("Page 2")).toBeVisible();
  await expect(page.getByText("No disputes visible to your account.")).toBeVisible();
  await expect(pages.getByRole("button", { name: "Older" })).toBeDisabled();
  await pages.getByRole("button", { name: "Newer" }).click();
  await expect(pages.getByText("Page 1")).toBeVisible();
  await expect(page.getByRole("button", { name: /Browser fixture review/ })).toBeVisible();
  expect(requested).toContain("50:50");
});

test("network users are offered the deployed source when its address is set", async ({ page, useSession }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("link", { name: /Source code/ })).toHaveCount(0);
  // The server gets the address from its environment; here the session answer is rewritten instead.
  await page.route("**/api/v1/auth/session/", async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...await response.json(), source_url: "https://example.org/source" } });
  });
  await page.reload();
  await expect(page.getByRole("link", { name: "Source code (AGPL-3.0)" }))
    .toHaveAttribute("href", "https://example.org/source");
  await useSession(page, "captain-a");
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/dashboard");
  const link = page.getByRole("link", { name: "Source code", exact: true });
  await expect(link).toBeVisible();
  await expect(link).toHaveAttribute("href", "https://example.org/source");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect((await link.boundingBox())!.height).toBeGreaterThanOrEqual(24);
  await page.screenshot({ path: test.info().outputPath("source-link-mobile.png") });
});

test("an Organizer runs the qualification draw once and members see it", async ({ page, browser, useSession }) => {
  await useSession(page, "organizer");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/organizer/tournaments/tie-fixture/rounds");
  const panel = page.getByRole("region", { name: "Qualification draw" });
  const run = panel.getByRole("button", { name: "Run qualification draw" });
  await expect(run).toBeDisabled();
  await panel.getByRole("checkbox", { name: "TIE-ONE (tie-one)" }).check();
  await panel.getByRole("checkbox", { name: "TIE-TWO (tie-two)" }).check();
  await panel.getByRole("checkbox", { name: "TIE-THREE (tie-three)" }).check();
  await panel.getByLabel("Free places").fill("3");
  await expect(panel.getByRole("checkbox", { name: "Choose at least two tied teams and fewer places than teams" }))
    .toBeDisabled();
  await panel.getByLabel("Free places").fill("2");
  await panel.getByRole("checkbox", { name: "Confirm one final draw of 2 places among 3 teams" }).check();
  await run.click();
  await expect(panel.getByRole("heading", { name: "Qualification draw" })).toBeFocused();
  await expect(panel.getByText("3 tied teams drew for 2 places")).toBeVisible();
  const through = (await panel.getByRole("definition").first().textContent())!;
  expect(through.split(", ")).toHaveLength(2);
  await expect(run).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("qualification-mobile.png"), fullPage: true });
  await page.reload();
  await expect(panel.getByRole("definition").first()).toHaveText(through);
  const response = await page.request.get("/api/v1/tournaments/tie-fixture/qualification-draw/");
  expect(response.ok()).toBe(true);
  const { draw } = await response.json();

  const member = await browser.newContext({ baseURL: test.info().project.use.baseURL });
  try {
    const captain = await member.newPage();
    await useSession(captain, "captain-a");
    await captain.goto("/participant/tournaments/tie-fixture/bracket");
    const result = captain.getByRole("region", { name: "Qualification draw" });
    await expect(result.getByRole("definition").first()).toHaveText(through);
    await expect(captain.getByRole("button", { name: "Run qualification draw" })).toHaveCount(0);
    await captain.goto("/notifications");
    await expect(captain.getByRole("heading", { name: draw.selected.includes("tie-one")
      ? "Your team was selected in the qualification draw"
      : "Your team missed a place in the qualification draw" })).toBeVisible();
  } finally {
    await member.close();
  }
});

test("the tournament picker stays readable on the narrowest phone", async ({ page, useSession }) => {
  await useSession(page, "captain-a");
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/dashboard");
  const picker = page.getByLabel("Tournament", { exact: true });
  await expect(picker).toBeVisible();
  expect((await picker.boundingBox())!.width).toBeGreaterThan(150);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("picker-320.png") });
});

test("roster and invitation lists page, while code issuing still sees the whole roster", async ({ page, useSession }) => {
  await useSession(page, "admin");
  const csrf = (await (await page.request.get("/api/v1/auth/session/")).json()).csrf;
  const send = async (path: string, data: object) => {
    const response = await page.request.post(path, {
      data, headers: { "X-CSRFToken": csrf, "Idempotency-Key": crypto.randomUUID() },
    });
    expect(response.ok(), `${path}: ${await response.text()}`).toBe(true);
    return response.json();
  };
  const days = (count: number) => new Date(Date.now() + count * 86_400_000).toISOString();
  const cup = await send("/api/v1/tournaments/", {
    name: "Paging fixture", description: "", registration_deadline: days(2), submission_deadline: days(3),
  });
  const root = `/api/v1/tournaments/${cup.id}`;
  const approved = await send(`${root}/approve/`, { confirm: true, expected_version: cup.version });
  await send(`${root}/open-registration/`, { expected_version: approved.version });
  const number = (value: number) => String(value).padStart(2, "0");
  const tag = cup.id.slice(0, 8);
  const email = (value: number) => `paging-${number(value)}-${tag}@uni.edu`;
  await send(`${root}/roster/import/`, { rows: Array.from({ length: 55 }, (_, index) => ({
    email: email(index), team_key: `paging-team-${number(index)}-${tag}`,
    team_name: `Paging team ${number(index)}`, member_number: 1, role: "captain",
  })) });
  const roster = await (await page.request.get(`${root}/roster/?limit=200`)).json();
  expect(roster.items).toHaveLength(55);
  // Fifty-two codes make a second page of two; three entries stay eligible, and they sit on the roster's second page.
  await send(`${root}/invitation-codes/`, { roster_entry_ids: roster.items.slice(0, 52).map((entry: { id: string }) => entry.id) });

  await page.goto(`/admin/manage-tournaments/${cup.id}/roster`);
  const entries = page.getByRole("table", { name: "Official roster entries" });
  const pages = page.getByRole("navigation", { name: "Roster pages" });
  await expect(pages.getByText("Page 1")).toBeVisible();
  await expect(entries.getByRole("row")).toHaveCount(51);
  await expect(pages.getByRole("button", { name: "Previous" })).toBeDisabled();
  for (const index of [52, 53, 54]) await expect(page.getByLabel(email(index), { exact: true })).toBeVisible();
  await expect(page.getByLabel(email(0), { exact: true })).toHaveCount(0);
  await pages.getByRole("button", { name: "Next" }).click();
  await expect(pages.getByText("Page 2")).toBeVisible();
  await expect(entries.getByRole("row")).toHaveCount(6);
  await expect(entries.getByRole("rowheader", { name: email(54) })).toBeVisible();
  await expect(pages.getByRole("button", { name: "Next" })).toBeDisabled();
  await pages.getByRole("button", { name: "Previous" }).click();
  await expect(pages.getByText("Page 1")).toBeVisible();

  await page.goto("/admin/invitations");
  await page.getByLabel("Tournament", { exact: true }).selectOption(cup.id);
  const codes = page.getByRole("table", { name: "Invitation metadata" });
  const codePages = page.getByRole("navigation", { name: "Invitation pages" });
  await expect(codes.getByRole("row")).toHaveCount(51);
  await codePages.getByRole("button", { name: "Next" }).click();
  await expect(codePages.getByText("Page 2")).toBeVisible();
  await expect(codes.getByRole("row")).toHaveCount(3);
  await expect(codePages.getByRole("button", { name: "Next" })).toBeDisabled();
});

/** The same six-digit code an authenticator app shows (RFC 6238). */
function appCode(key: string, stepsAgo = 0) {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...key.replaceAll(" ", "")].map((c) => alphabet.indexOf(c).toString(2).padStart(5, "0")).join("");
  const secret = Buffer.from(bits.match(/.{8}/g)!.map((byte) => parseInt(byte, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000) - stepsAgo));
  const mac = createHmac("sha1", secret).update(counter).digest();
  const value = mac.readUInt32BE(mac[mac.length - 1] & 15) & 0x7fffffff;
  return String(value % 1_000_000).padStart(6, "0");
}

test("an Organizer sets up an authenticator and then needs its code to sign in", async ({ page }) => {
  const signIn = async () => {
    await page.goto("/login");
    await page.getByLabel("Email or username").fill("authenticator-fixture");
    await page.getByLabel("Password").fill("test-fixture-passphrase");
    await page.getByRole("button", { name: "Sign in" }).click();
  };
  await signIn();
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  await page.goto("/account/settings");
  const panel = page.getByRole("region", { name: "Authenticator app" });
  await panel.getByRole("button", { name: "Set up authenticator" }).click();
  await panel.getByLabel("Your password").fill("test-fixture-passphrase");
  await panel.getByRole("button", { name: "Start set-up" }).click();
  const key = await panel.getByRole("status", { name: "Setup key" }).textContent();
  await panel.getByLabel("Six-digit code from the app").fill(appCode(key!, 1));
  await panel.getByRole("button", { name: "Turn on" }).click();
  await expect(panel.getByRole("list", { name: "Backup codes" }).getByRole("listitem")).toHaveCount(10);
  await panel.getByRole("button", { name: "I have saved these codes" }).click();
  await expect(panel.getByText(/^On\. Signing in asks for a code\./)).toBeVisible();

  await page.context().clearCookies();
  await signIn();
  const code = page.getByLabel("Authenticator or backup code");
  await expect(code).toBeFocused();
  await code.fill(appCode(key!));
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByLabel("Authenticator or backup code")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
});

test("Admin imports a form response sheet and downloads one invitation per person", async ({ page, useSession }) => {
  await useSession(page, "admin");
  const csrf = (await (await page.request.get("/api/v1/auth/session/")).json()).csrf;
  const send = async (path: string, data: object) => {
    const response = await page.request.post(path, {
      data, headers: { "X-CSRFToken": csrf, "Idempotency-Key": crypto.randomUUID() },
    });
    expect(response.ok(), `${path}: ${await response.text()}`).toBe(true);
    return response.json();
  };
  const days = (count: number) => new Date(Date.now() + count * 86_400_000).toISOString();
  const cup = await send("/api/v1/tournaments/", {
    name: "Form import fixture", description: "", registration_deadline: days(2), submission_deadline: days(3),
  });
  const approved = await send(`/api/v1/tournaments/${cup.id}/approve/`, { confirm: true, expected_version: cup.version });
  await send(`/api/v1/tournaments/${cup.id}/open-registration/`, { expected_version: approved.version });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`/admin/manage-tournaments/${cup.id}/roster`);
  const panel = page.getByRole("region", { name: "Import the registration form" });
  const responses = [
    "Timestamp,Team name,Captain name,Captain email,Member 2 name,Member 2 email",
    `today,Sheet Raiders,=SUM(A1),form-cap-${cup.id}@uni.edu,Mate,form-mate-${cup.id}@uni.edu`,
    "today,Broken,Nobody,not-an-address,,",
  ].join("\n");
  await panel.getByLabel("Response sheet").setInputFiles({
    name: "responses.csv", mimeType: "text/csv", buffer: Buffer.from(responses),
  });
  await expect(panel.getByRole("status")).toHaveText("1 team. 2 people to add. 1 response left out.");
  await expect(panel.getByRole("combobox", { name: "Team name", exact: true })).toHaveValue("1");
  await expect(panel.getByRole("list", { name: "Responses left out" })).toContainText("Row 3");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: test.info().outputPath("sheet-preview-mobile.png"), fullPage: true });

  const saved = page.waitForEvent("download");
  await panel.getByRole("button", { name: "Add people and create codes" }).click();
  const file = await saved;
  expect(file.suggestedFilename()).toBe(`invitations-${cup.id}.csv`);
  const sheet = await readFile(await file.path(), "utf8");
  const lines = sheet.trim().split("\r\n");
  expect(lines).toHaveLength(3);
  expect(sheet).toContain(`"'=SUM(A1)","form-cap-${cup.id}@uni.edu","Sheet Raiders"`);
  expect(sheet).toContain(`/register?tournament=${cup.id}`);
  await expect(panel.getByRole("heading", { name: "Done" })).toBeFocused();
  await expect(panel.getByRole("status")).toContainText("Added 2. Codes created: 2.");
  await expect(page.getByRole("table", { name: "Official roster entries" }).getByRole("row")).toHaveCount(3);
  await page.screenshot({ path: test.info().outputPath("sheet-done-mobile.png"), fullPage: true });
});
