// Automated WCAG 2.0–2.2 A/AA checks for the account, team and assignment screens (BIO-708).
// Runs after browser.spec.ts and leaves the fixture tournaments as it found them.
import { test, expect } from "@playwright/test";
import type { Page } from "@playwright/test";
import { createRequire } from "node:module";

const axe = createRequire(import.meta.url).resolve("axe-core/axe.min.js");
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
// 320 CSS pixels is the width WCAG 1.4.10 (Reflow) requires without sideways scrolling.
const SIZES = [[320, 640], [390, 844], [1280, 720]];
// The spacing a reader may apply under WCAG 1.4.12 without losing content.
const SPACING = `* { line-height: 1.5 !important; letter-spacing: 0.12em !important; word-spacing: 0.16em !important; }
  p { margin-bottom: 2em !important; }`;

async function scan(page: Page, state: string) {
  for (const [width, height] of SIZES) {
    await page.setViewportSize({ width, height });
    await page.evaluate(() => document.fonts.ready);  // measure the layout a reader ends up with
    await page.addScriptTag({ path: axe });
    const violations = await page.evaluate(async (tags) => {
      const result = await (window as any).axe.run(document, { runOnly: { type: "tag", values: tags } });
      return result.violations.flatMap((violation: any) =>
        violation.nodes.map((node: any) => `${violation.id} ${node.target.join(" ")}`));
    }, TAGS);
    expect.soft(violations, `${state} at ${width}px`).toEqual([]);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    expect.soft(overflow, `${state} at ${width}px scrolls sideways`).toBeLessThanOrEqual(0);
    const style = await page.addStyleTag({ content: SPACING });
    const spaced = await page.evaluate(() => {
      const clipped: string[] = [];
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        const range = document.createRange();
        range.selectNodeContents(node);
        const text = range.getBoundingClientRect();
        if (!node.textContent!.trim() || !text.width) continue;
        for (let box = node.parentElement; box && box !== document.body; box = box.parentElement) {
          const { overflowX, overflowY } = getComputedStyle(box);
          // Text in a scrolling box stays reachable; a one-pixel box is hidden from sight on purpose.
          if ([overflowX, overflowY].some((value) => value === "auto" || value === "scroll") || box.clientWidth <= 1) break;
          const edge = box.getBoundingClientRect();
          const hides = (value: string) => value === "hidden" || value === "clip";
          if ((hides(overflowX) && (text.left < edge.left - 1 || text.right > edge.right + 1)) ||
              (hides(overflowY) && (text.top < edge.top - 1 || text.bottom > edge.bottom + 1))) {
            clipped.push(`${box.tagName}.${box.className} ${node.textContent!.trim().slice(0, 40)}`);
            break;
          }
        }
      }
      return { overflow: document.documentElement.scrollWidth - innerWidth, clipped };
    });
    expect.soft(spaced.clipped, `${state} at ${width}px with text spacing clips text`).toEqual([]);
    expect.soft(spaced.overflow, `${state} at ${width}px with text spacing scrolls sideways`).toBeLessThanOrEqual(0);
    await style.evaluate((node) => (node as HTMLStyleElement).remove());
  }
}

async function signIn(page: Page, username: string) {
  await page.context().clearCookies();
  const session = await (await page.request.get("/api/v1/auth/session/")).json();
  const login = await page.request.post("/api/v1/auth/login/", {
    data: { username, password: "test-fixture-passphrase" }, headers: { "X-CSRFToken": session.csrf },
  });
  expect(login.ok()).toBe(true);
}

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
});

// The fallback fonts are wider than the condensed headline face, so layout must not depend on the download.
test("public screens reflow when the web fonts cannot be loaded", async ({ page }) => {
  let blocked = 0;
  await page.route(/\.woff2?(\?.*)?$/, (route) => {
    blocked += 1;
    return route.abort();
  });
  for (const path of ["/", "/login", "/register", "/verify-email", "/reset-password"]) {
    await page.goto(path);
    await expect(page.locator("h1").first()).toBeVisible();
    await scan(page, `${path} without web fonts`);
  }
  expect(blocked).toBeGreaterThan(0);
});

test("sign-in, registration and verification states pass the automated checks", async ({ page }) => {
  await page.goto("/");
  await scan(page, "landing");

  await signIn(page, "admin");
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
    name: "Accessibility fixture", description: "",
    registration_deadline: days(2), submission_deadline: days(3),
  });
  const root = `/api/v1/tournaments/${cup.id}`;
  const approved = await send(`${root}/approve/`, { confirm: true, expected_version: cup.version });
  await send(`${root}/open-registration/`, { expected_version: approved.version });
  const email = `a11y-${cup.id}@uni.edu`;
  await send(`${root}/roster/import/`, { rows: [
    { email, team_key: `a11y-${cup.id.slice(0, 8)}`, team_name: "Accessibility", member_number: 1, role: "captain" },
  ] });
  const roster = await (await page.request.get(`${root}/roster/`)).json();
  const code = (await send(`${root}/invitation-codes/`, { roster_entry_ids: [roster.items[0].id] })).issued[0].code;
  await page.context().clearCookies();

  const password = page.getByLabel("Password", { exact: true });
  await page.goto("/login");
  await page.getByLabel("Email or username", { exact: true }).fill("captain-a");
  await password.fill("wrong-password-fixture");
  await scan(page, "sign-in");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await scan(page, "sign-in error");

  await page.goto(`/register?tournament=${cup.id}`);
  await scan(page, "registration");
  await page.getByLabel("Official email").fill(email);
  await page.getByLabel("Invitation code").fill("AAAAA-AAAAA-AAAAA-AAAAA");
  await password.fill("accessible-signup-passphrase");
  await page.getByLabel("Repeat password").fill("accessible-signup-passphrase");
  const register = page.getByRole("button", { name: "Register", exact: true });
  await register.click();
  await expect(page.getByRole("alert")).toBeVisible();
  await scan(page, "registration error");
  await page.getByLabel("Invitation code").fill(code);
  await register.click();
  await expect(page.getByRole("heading", { name: "You're in." })).toBeVisible();
  await scan(page, "registration complete");

  await page.goto("/reset-password");
  await scan(page, "password reset request");
  await page.getByLabel("Official email").fill("nobody@uni.edu");
  await page.getByRole("button", { name: "Request a reset link" }).click();
  await expect(page.getByRole("heading", { name: "Ask your Organizer." })).toBeVisible();
  await scan(page, "password reset requested");
  await page.goto("/reset-password#token=fixture");
  await page.getByLabel("New password").fill("accessible-reset-passphrase");
  await page.getByLabel("Repeat password").fill("accessible-reset-passphrase");
  await page.getByRole("button", { name: "Save new password" }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await scan(page, "password reset refused");

  await page.goto("/verify-email");
  await expect(page.getByRole("heading", { name: "Open your link." })).toBeVisible();
  await scan(page, "verification without a link");
  await page.getByRole("link", { name: "request a new verification link" }).click();
  await scan(page, "verification resend request");
  await page.getByLabel("Official email").fill(email);
  await page.getByRole("button", { name: "Request a verification link" }).click();
  await expect(page.getByRole("heading", { name: "Ask your Organizer." })).toBeFocused();
  await scan(page, "verification resend requested");
  await page.goto("/verify-email#token=not-a-token");
  await scan(page, "verification");
  await password.fill("accessible-signup-passphrase");
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await scan(page, "verification error");
});

test("assignment, team deletion and account deletion states pass the automated checks", async ({ page }) => {
  await signIn(page, "admin");
  await page.goto("/admin/manage-tournaments/zz-team-archive/organizers");
  await expect(page.getByRole("table", { name: "Current assignments" })).toBeVisible();
  await scan(page, "assignments");
  await page.getByRole("region", { name: "Assign an Organizer" })
    .getByLabel("Organizer").selectOption({ label: "relief-organizer" });
  await scan(page, "assignment form");
  await page.getByRole("button", { name: "Revoke organizer", exact: true }).click();
  await scan(page, "revocation form");

  await page.goto("/admin/manage-tournaments/zz-team-archive/settings");
  const permanent = page.getByRole("region", { name: "Delete permanently" });
  await permanent.getByRole("button", { name: "Review what would be removed" }).click();
  await expect(permanent.getByLabel("Reason")).toBeVisible();
  await scan(page, "permanent deletion review");

  await signIn(page, "organizer");
  await page.goto("/organizer/tournaments/zz-team-archive/teams");
  const panel = page.getByRole("region", { name: "Delete team profile" });
  await expect(panel.getByLabel("Reason")).toBeVisible();
  await scan(page, "team deletion form");
  await panel.getByLabel("Reason").fill("Accessibility fixture");
  await panel.getByRole("checkbox").check();
  await panel.getByRole("button", { name: "Delete team profile" }).click();
  await expect(page.getByRole("region", { name: "Deleted team" }).getByRole("status")).toBeVisible();
  await scan(page, "deleted team");

  await signIn(page, "admin");
  await page.goto("/admin/manage-tournaments/zz-team-archive/teams");
  const deleted = page.getByRole("region", { name: "Deleted team" });
  await expect(deleted.getByLabel("Reason")).toBeVisible();
  await scan(page, "team restore form");
  await deleted.getByLabel("Reason").fill("Accessibility fixture restore");
  await deleted.getByRole("checkbox").check();
  await deleted.getByRole("button", { name: "Restore team" }).click();
  await expect(panel.getByRole("status")).toBeVisible();

  await signIn(page, "captain-a");
  await page.goto("/account/settings");
  const request = page.getByRole("button", { name: "Request deletion" });
  await expect(request).toBeVisible();
  await scan(page, "account settings");
  await page.getByRole("checkbox", { name: "I want to delete my account" }).check();
  await page.getByLabel("Password to confirm deletion").fill("test-fixture-passphrase");
  await request.click();
  const cancel = page.getByRole("button", { name: "Cancel deletion request" });
  await expect(cancel).toBeVisible();
  await scan(page, "queued deletion");
  await cancel.click();
  await expect(request).toBeVisible();
});

test("the role change form passes the automated checks", async ({ page }) => {
  await signIn(page, "admin");
  await page.goto("/admin/accounts");
  await page.getByRole("button", { name: "Change role of relief-organizer" }).click();
  await page.getByLabel("New role").selectOption({ label: "Participant" });
  await scan(page, "role change");
});

// Every console route, opened by a role that may use it. A new route belongs in this list.
const ROUTES: Record<string, string[]> = {
  "captain-a": [
    "/dashboard", "/notifications", "/account/settings", "/#console", "/#analytics", "/#disputes", "/bracket",
    "/participant/team", "/participant/submissions", "/participant/tournaments/cup", "/matches/{match}", "/matches/{match}/replay",
    "/matches/{match}/logs",
  ],
  organizer: [
    "/staff/notifications", "/account/settings",
    "/organizer", "/organizer/tournaments/new", "/organizer/tournaments/organizer-draft",
    "/organizer/tournaments/roster-fixture/roster", "/organizer/tournaments/round-fixture/rounds",
    "/organizer/tournaments/tie-fixture/rounds", "/organizer/tournaments/tie-open-fixture/rounds",
    "/organizer/tournaments/organizer-archive/teams", "/organizer/tournaments/issue-fixture/audit",
    "/announcements/new",
  ],
  admin: [
    "/staff/notifications", "/account/settings",
    "/admin", "/admin/accounts", "/admin/approvals", "/admin/audit", "/admin/manage-tournaments", "/admin/manage-tournaments/new",
    "/admin/manage-tournaments/roster-fixture/settings", "/admin/manage-tournaments/roster-fixture/roster",
    "/admin/manage-tournaments/roster-fixture/teams", "/admin/manage-tournaments/roster-fixture/audit",
    "/admin/manage-tournaments/roster-fixture/organizers", "/admin/tournaments/deadline-fixture", "/admin/invitations",
  ],
};

test("every console route passes the automated checks", async ({ page }) => {
  test.setTimeout(240_000);
  await signIn(page, "admin");
  const bracket = await (await page.request.get("/api/v1/tournaments/cup/bracket/")).json();
  const match = bracket.bracket.rounds[0].matches[0].series.games[0].match_id;
  for (const [user, paths] of Object.entries(ROUTES)) {
    await signIn(page, user);
    for (const path of paths) {
      await page.goto(path.replace("{match}", match));
      await expect(page.locator("main h1, main h2").first(), `${user} ${path}`).toBeVisible();
      await expect(page.getByRole("status").filter({ hasText: /Loading|Checking/ }), `${user} ${path}`)
        .toHaveCount(0);
      await expect(page.getByText("Access required"), `${user} ${path}`).toHaveCount(0);
      await scan(page, `${user} ${path}`);
    }
  }
});

// BIO-712: one main region and one top heading on every page, with the page header and navigation as landmarks.
test("every route has its landmarks and one top heading", async ({ page }) => {
  test.setTimeout(240_000);
  await signIn(page, "admin");
  const bracket = await (await page.request.get("/api/v1/tournaments/cup/bracket/")).json();
  const match = bracket.bracket.rounds[0].matches[0].series.games[0].match_id;
  const settled = async (path: string) => {
    await expect(page.locator("main h1").first(), path).toBeVisible();
    await expect(page.getByRole("status").filter({ hasText: /Loading|Checking/ }), path).toHaveCount(0);
    await expect.soft(page.getByRole("main"), `${path} main`).toHaveCount(1);
    await expect.soft(page.locator("h1"), `${path} h1`).toHaveCount(1);
    const first = await page.locator("h1, h2, h3, h4").first().evaluate((node) => node.tagName);
    expect.soft(first, `${path} starts with its top heading`).toBe("H1");
  };

  await page.context().clearCookies();
  for (const path of ["/", "/login", "/register", "/verify-email", "/reset-password", "/resend-verification"]) {
    await page.goto(path);
    await settled(path);
  }
  await page.goto("/");
  await expect(page.getByRole("banner")).toHaveCount(1);
  await expect(page.getByRole("navigation", { name: "Main navigation" })).toHaveCount(1);
  await expect(page.getByRole("contentinfo")).toHaveCount(1);
  await expect(page.getByRole("button"), "the public page only navigates").toHaveCount(0);

  for (const [user, paths] of Object.entries(ROUTES)) {
    await signIn(page, user);
    for (const path of paths) {
      await page.goto(path.replace("{match}", match));
      await settled(`${user} ${path}`);
      await expect.soft(page.getByRole("banner"), `${user} ${path} header`).toHaveCount(1);
      await expect.soft(page.getByRole("navigation", { name: "Console" }), `${user} ${path} navigation`).toHaveCount(1);
      await expect.soft(page.locator("th:not([scope])"), `${user} ${path} table headers`).toHaveCount(0);
    }
  }
});

// BIO-713: only the public page may be indexed, and a title names the kind of page, never its records.
test("each page has its own title and only the public page can be indexed", async ({ page }) => {
  const robots = page.locator('meta[name="robots"]');
  await page.context().clearCookies();
  for (const path of ["/", "/#rules"]) {
    await page.goto(path);
    await expect(page).toHaveTitle("Battle It Out · INNOFEST Python bot competition");
    await expect(robots).toHaveCount(0);
  }
  for (const [path, title] of [["/login", "Sign in"], ["/register", "Register"], ["/verify-email", "Verify your email"],
    ["/resend-verification", "Request a verification link"], ["/reset-password", "Reset your password"],
    ["/dashboard", "Sign in"]]) {
    await page.goto(path);
    await expect(page).toHaveTitle(`${title} · Battle It Out`);
    await expect(robots).toHaveAttribute("content", "noindex");
  }
  await page.goto("/no-such-page");
  await expect(robots).toHaveAttribute("content", "noindex");

  await signIn(page, "admin");
  for (const [path, title] of [["/admin", "Operations"], ["/admin/audit", "Audit log"],
    ["/admin/manage-tournaments/roster-fixture/roster", "Official roster"]]) {
    await page.goto(path);
    await expect(page).toHaveTitle(`${title} · Battle It Out`);
    await expect(robots).toHaveAttribute("content", "noindex");
  }
  const icon = await page.request.get("/favicon.svg");
  expect(icon.headers()["content-type"]).toContain("image/svg+xml");
  expect(await (await page.request.get("/robots.txt")).text()).toContain("Disallow: /api/");
});

test("long audit identifiers leave event details reachable by keyboard", async ({ page }) => {
  await signIn(page, "admin");
  const items = Array.from({ length: 3 }, (_, index) => ({
    id: `audit-focus-${index}`, source: "tournament", action: "extend_deadline",
    actor_id: `worker-${"a".repeat(57)}`, tournament_id: `tournament-${"b".repeat(29)}`,
    created_at: "2026-11-27T10:00:00Z", detail: { reason: "Fixture deadline extension" },
  }));
  await page.route("**/api/v1/admin/audit-logs/**", (route) => route.fulfill({ json: { items, next_offset: null } }));
  for (const width of [1280, 390]) {
    await page.setViewportSize({ width, height: 720 });
    await page.goto("/admin/audit");
    const region = page.getByRole("region", { name: "Global audit table" });
    const details = region.getByText("Event details", { exact: true });
    await expect(details).toHaveCount(items.length);
    await page.evaluate(() => document.fonts.ready);
    if (width === 1280) {
      expect(await region.evaluate((element) => element.scrollWidth - element.clientWidth)).toBeLessThanOrEqual(1);
    }
    await region.focus();
    for (let index = 0; index < items.length; index += 1) {
      await page.keyboard.press("Tab");
      const summary = details.nth(index);
      await expect(summary).toBeFocused();
      await expect.poll(() => summary.evaluate((element) => {
        const box = element.getBoundingClientRect();
        const hit = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
        return hit !== null && element.contains(hit);
      })).toBe(true);
    }
    await page.keyboard.press("Enter");
    await expect(region.getByText("Fixture deadline extension").last()).toBeVisible();
  }
});

// WCAG 2.4.7 and 2.4.11: every Tab stop shows a focus indicator and is not entirely covered, and Tab never sticks.
async function walk(page: Page, state: string) {
  const faults: string[] = [];
  let repeats = 0;
  let stops = 0;
  await page.evaluate(() => { (document.activeElement as HTMLElement | null)?.blur(); (window as any).lastStop = null; });
  for (let press = 0; press < 300; press += 1) {
    await page.keyboard.press("Tab");
    const stop = await page.evaluate(() => {
      const element = document.activeElement as HTMLElement | null;
      if (!element || element === document.body) return null;
      const same = (window as any).lastStop === element;
      (window as any).lastStop = element;
      const seen = (window as any).seenStops ??= new WeakSet<Element>();
      const revisit = seen.has(element) && !same;
      seen.add(element);
      const style = getComputedStyle(element);
      const marked = (style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0) || style.boxShadow !== "none";
      // A box can wrap over several lines, so each of its rectangles is probed at the middle and near the corners.
      const reachable = [...element.getClientRects()].some((box) =>
        [[0.5, 0.5], [0.1, 0.5], [0.9, 0.5], [0.5, 0.15], [0.5, 0.85]].some(([x, y]) => {
          const hit = document.elementFromPoint(box.left + box.width * x, box.top + box.height * y);
          return Boolean(hit && (element.contains(hit) || hit.closest("label")?.contains(element)));
        }));
      return { same, revisit, marked, reachable,
        name: `${element.tagName}.${element.className} ${(element.getAttribute("aria-label") || element.textContent || "").trim().slice(0, 30)}` };
    });
    if (!stop || stop.revisit) break;
    repeats = stop.same ? repeats + 1 : 0;
    // A date and time field takes several Tab presses for its parts.
    if (repeats > 12) { faults.push(`keyboard stuck on ${stop.name}`); break; }
    if (stop.same) continue;
    stops += 1;
    if (!stop.marked) faults.push(`no focus indicator: ${stop.name}`);
    if (!stop.reachable) faults.push(`focus covered or off screen: ${stop.name}`);
  }
  expect.soft(faults, state).toEqual([]);
  return stops;
}

test("every console route can be walked with the keyboard", async ({ page }) => {
  test.setTimeout(240_000);
  await signIn(page, "admin");
  const bracket = await (await page.request.get("/api/v1/tournaments/cup/bracket/")).json();
  const match = bracket.bracket.rounds[0].matches[0].series.games[0].match_id;
  const pages: [string, string][] = [["", "/"], ["", "/login"], ["", "/register"], ["", "/verify-email#token=fixture"],
    ["", "/reset-password"], ["", "/reset-password#token=fixture"], ["", "/resend-verification"],
    ...Object.entries(ROUTES).flatMap(([user, paths]) => paths.map((path): [string, string] => [user, path]))];
  for (const [width, height] of [[390, 844], [1280, 720]]) {
    await page.setViewportSize({ width, height });
    let current = "";
    for (const [user, path] of pages) {
      if (user && user !== current) await signIn(page, user);
      if (!user) await page.context().clearCookies();
      current = user;
      await page.goto("about:blank");
      await page.goto(path.replace("{match}", match));
      await expect(page.locator("h1, main h2").first(), `${user} ${path}`).toBeVisible();
      await expect(page.getByRole("status").filter({ hasText: /Loading|Checking/ })).toHaveCount(0);
      expect(await walk(page, `${user} ${path} at ${width}px`), `${user} ${path} at ${width}px`).toBeGreaterThan(0);
    }
  }
});
