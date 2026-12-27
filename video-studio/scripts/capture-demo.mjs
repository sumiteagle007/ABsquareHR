/**
 * Live ABsquareHR capture for the launch ad.
 * Reads DEMO_PASSWORD from the environment. Never writes credentials into clip metadata.
 */
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.DEMO_URL ?? "https://hrms.joinabsquare.com";
const PASSWORD = process.env.DEMO_PASSWORD;
const OUT = process.env.CLIP_DIR ?? "/tmp/absquarehr-ad/clips";
const META = [];

if (!PASSWORD) {
  console.error("DEMO_PASSWORD is required");
  process.exit(1);
}

fs.mkdirSync(OUT, { recursive: true });

const CURSOR_SCRIPT = `
(() => {
  if (window.__absCursor) return;
  window.__absCursor = true;
  const dot = document.createElement("div");
  dot.id = "abs-ad-cursor";
  dot.style.cssText = "position:fixed;left:0;top:0;width:26px;height:26px;margin:-4px 0 0 -4px;border-radius:50%;background:rgba(15,23,42,.92);border:2px solid #fff;box-shadow:0 6px 16px rgba(15,23,42,.28);pointer-events:none;z-index:2147483647;transform:translate(-100px,-100px);";
  const ring = document.createElement("div");
  ring.id = "abs-ad-ring";
  ring.style.cssText = "position:fixed;left:0;top:0;width:18px;height:18px;border-radius:50%;border:2px solid rgba(37,99,235,.85);pointer-events:none;z-index:2147483646;opacity:0;transform:translate(-100px,-100px);";
  document.documentElement.appendChild(dot);
  document.documentElement.appendChild(ring);
  window.addEventListener("mousemove", (e) => {
    dot.style.transform = "translate(" + e.clientX + "px," + e.clientY + "px)";
    ring.style.transform = "translate(" + (e.clientX - 4) + "px," + (e.clientY - 4) + "px)";
  }, true);
  window.addEventListener("mousedown", (e) => {
    ring.style.opacity = "1";
    ring.style.transition = "none";
    ring.style.width = "18px";
    ring.style.height = "18px";
    requestAnimationFrame(() => {
      ring.style.transition = "width .35s ease, height .35s ease, opacity .35s ease";
      ring.style.width = "42px";
      ring.style.height = "42px";
      ring.style.opacity = "0";
      ring.style.transform = "translate(" + (e.clientX - 16) + "px," + (e.clientY - 16) + "px)";
    });
  }, true);
})();
`;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

const HIDE_UAT_SCRIPT = `
(() => {
  const hide = () => {
    const nodes = Array.from(document.querySelectorAll("body *"));
    for (const el of nodes) {
      if (!(el instanceof HTMLElement)) continue;
      const text = (el.textContent || "").replace(/\\s+/g, " ").trim();
      if (!/UAT Testing Environment/i.test(text) || text.length > 420) continue;
      const card = el.closest("section, article, [class*='card'], [class*='Card']") || el;
      if (!(card instanceof HTMLElement) || card === document.body || card === document.documentElement) continue;
      const cardText = (card.textContent || "").replace(/\\s+/g, " ").trim();
      if (cardText.length > 520) continue;
      card.style.setProperty("display", "none", "important");
      card.setAttribute("data-abs-hide-uat", "1");
    }
  };
  hide();
  if (!window.__absHideObs) {
    window.__absHideObs = new MutationObserver(hide);
    window.__absHideObs.observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  }
})();
`;

async function hideTestBanner(page) {
  await page.evaluate(HIDE_UAT_SCRIPT);
}

async function moveTo(page, locator) {
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  if (!box) throw new Error("No box for locator");
  const x = box.x + box.width / 2;
  const y = box.y + box.height / 2;
  await page.mouse.move(x, y, { steps: 28 });
  await sleep(420);
  return { x: Math.round(x), y: Math.round(y) };
}

async function clickHuman(page, locator, label) {
  const point = await moveTo(page, locator);
  await page.mouse.down();
  await sleep(80);
  await page.mouse.up();
  META.push({ label, ...point, at: new Date().toISOString() });
  await sleep(500);
  return point;
}

async function typeHuman(page, locator, text) {
  await clickHuman(page, locator, "focus");
  await locator.fill("");
  for (const ch of text) {
    await page.keyboard.type(ch, { delay: 55 });
  }
  await sleep(300);
}

async function login(page, email) {
  await page.goto(`${BASE}/login`, { waitUntil: "networkidle" });
  await page.addInitScript(CURSOR_SCRIPT);
  await page.evaluate(CURSOR_SCRIPT);
  await typeHuman(page, page.locator('input[name="email"]'), email);
  await typeHuman(page, page.locator('input[name="password"]'), PASSWORD);
  await typeHuman(page, page.locator('input[name="tenant_slug"]'), "acme-india");
  await clickHuman(page, page.getByRole("button", { name: "Continue", exact: true }), "login");
  await page.waitForURL("**/dashboard", { timeout: 30000 });
  await page.getByRole("button", { name: /Punch (In|Out)/ }).first().waitFor({ timeout: 20000 });
  await hideTestBanner(page);
  await sleep(700);
}

async function ensureSession(browser, email, file) {
  if (fs.existsSync(file) && process.env.RESUME === "1") return file;
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    locale: "en-IN",
    timezoneId: "Asia/Kolkata",
  });
  const page = await context.newPage();
  await login(page, email);
  await context.storageState({ path: file });
  await context.close();
  return file;
}

async function recordScene(browser, name, viewport, run, email) {
  const storageState = `/tmp/absquarehr-ad/${name}-state.json`;
  await ensureSession(browser, email, storageState);
  const only = (process.env.SCENES || "").split(",").map((s) => s.trim()).filter(Boolean);
  if (only.length && !only.includes(name)) {
    console.log("skip", name);
    return path.join(OUT, `${name}.webm`);
  }
  const existing = path.join(OUT, `${name}.webm`);
  if (process.env.RESUME === "1" && fs.existsSync(existing)) {
    console.log("skip", name);
    return existing;
  }
  const dir = path.join(OUT, name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  const context = await browser.newContext({
    viewport,
    deviceScaleFactor: 2,
    recordVideo: { dir, size: viewport },
    locale: "en-IN",
    timezoneId: "Asia/Kolkata",
    storageState,
  });
  await context.addInitScript(CURSOR_SCRIPT);
  await context.addInitScript(HIDE_UAT_SCRIPT);
  const page = await context.newPage();
  page.setDefaultTimeout(25000);
  try {
    await run(page);
    await sleep(800);
  } catch (err) {
    await page.screenshot({ path: path.join(OUT, `${name}-failed.png`), fullPage: true });
    throw err;
  } finally {
    await context.close();
  }
  const video = fs.readdirSync(dir).find((f) => f.endsWith(".webm"));
  if (!video) throw new Error(`No video for ${name}`);
  const dest = path.join(OUT, `${name}.webm`);
  fs.renameSync(path.join(dir, video), dest);
  fs.rmSync(dir, { recursive: true, force: true });
  console.log("captured", name);
  return dest;
}

const desktop = { width: 1440, height: 900 };
const mobile = { width: 390, height: 844 };

const browser = await chromium.launch({
  headless: true,
  args: ["--disable-dev-shm-usage"],
});

const managerState = "/tmp/absquarehr-ad/manager-state.json";
const employeeState = "/tmp/absquarehr-ad/employee-state.json";

try {
  await recordScene(browser, "01-night-shift", desktop, async (page) => {
    await page.goto(`${BASE}/shifts`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    await page.getByText("Night", { exact: true }).first().waitFor();
    const row = page.locator("tr", { hasText: "17:00" }).first();
    await moveTo(page, row);
    await sleep(4200);
  }, "manager@acmeindia.in");

  await recordScene(browser, "02-dashboard-punch", desktop, async (page) => {
    await page.goto(`${BASE}/dashboard`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await page.getByText("Today").first().waitFor({ timeout: 20000 });
    await page.getByRole("button", { name: /Punch (In|Out)/ }).first().waitFor({ timeout: 20000 });
    await page.getByText(/General Shift|Night|Morning|Working|Not Punched/).first().waitFor({ timeout: 20000 });
    await hideTestBanner(page);
    await sleep(700);
    await hideTestBanner(page);
    const punchIn = page.getByRole("button", { name: "Punch In" }).first();
    const punchOut = page.getByRole("button", { name: "Punch Out" }).first();
    if (await punchIn.isVisible().catch(() => false)) {
      await sleep(700);
      await clickHuman(page, punchIn, "punch-in");
      await punchOut.waitFor({ timeout: 20000 });
    } else {
      await punchOut.waitFor({ timeout: 20000 });
      await moveTo(page, punchOut);
    }
    await hideTestBanner(page);
    await sleep(6200);
  }, "employee@acmeindia.in");

  await recordScene(browser, "03-roster", desktop, async (page) => {
    await page.goto(`${BASE}/shifts?tab=roster`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    await page.getByRole("tab", { name: "Roster" }).click();
    await page.getByText("EMP-0006").first().waitFor();
    const night = page.getByRole("cell", { name: "Night" }).first();
    await night.waitFor();
    await moveTo(page, night);
    await sleep(4200);
  }, "manager@acmeindia.in");

  await recordScene(browser, "04-break", desktop, async (page) => {
    await page.goto(`${BASE}/breaks`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    const start = page.getByRole("button", { name: "Start Break" }).first();
    await start.waitFor();
    await clickHuman(page, start, "start-break");
    await page.getByRole("button", { name: "End Break" }).first().waitFor();
    await sleep(3200);
    await clickHuman(page, page.getByRole("button", { name: "End Break" }).first(), "end-break");
    await page.getByRole("button", { name: "Start Break" }).first().waitFor();
    await sleep(2800);
  }, "employee@acmeindia.in");

  await recordScene(browser, "05-team-attendance", desktop, async (page) => {
    await page.goto(`${BASE}/attendance`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    await clickHuman(page, page.getByRole("tab", { name: "Team Attendance" }), "team-tab");
    const fromDate = page.getByLabel("From date");
    await fromDate.fill("2026-12-26");
    await page.getByLabel("To date").fill("2026-12-27");
    const night = page.locator("td", { hasText: "Night" }).first();
    await night.waitFor({ timeout: 15000 });
    await moveTo(page, night);
    await sleep(4200);
  }, "manager@acmeindia.in");

  await recordScene(browser, "06-org-chart", desktop, async (page) => {
    await page.goto(`${BASE}/org-chart`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    await page.getByText("Vikram Mehta").first().waitFor();
    await typeHuman(page, page.getByPlaceholder("Search people"), "Priya");
    await page.getByText("Priya Sharma").first().waitFor();
    await moveTo(page, page.getByText("Priya Sharma").first());
    await sleep(3600);
  }, "manager@acmeindia.in");

  await recordScene(browser, "07-assets", desktop, async (page) => {
    await page.goto(`${BASE}/onboarding`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    await clickHuman(page, page.getByRole("tab", { name: "Asset Register" }), "assets-tab");
    await page.getByText("ABS-LT-1042").waitFor();
    await moveTo(page, page.getByText("ABS-LT-1042"));
    await sleep(4000);
  }, "manager@acmeindia.in");

  await recordScene(browser, "08-inbox", desktop, async (page) => {
    await page.goto(`${BASE}/inbox`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    await page.getByText("Leave Request").first().waitFor();
    await sleep(2200);
    await clickHuman(page, page.getByRole("button", { name: "Approve" }).first(), "approve");
    await page.getByText("Decision recorded").waitFor({ timeout: 15000 });
    await sleep(2800);
  }, "manager@acmeindia.in");

  const onlyScenes = (process.env.SCENES || "").split(",").map((s) => s.trim()).filter(Boolean);
  if (!onlyScenes.length || onlyScenes.includes("09-production")) {
    const state = "/tmp/absquarehr-ad/09-production-state.json";
    await ensureSession(browser, "employee@acmeindia.in", state);
    const prep = await browser.newContext({
      viewport: desktop,
      locale: "en-IN",
      timezoneId: "Asia/Kolkata",
      storageState: state,
    });
    const prepPage = await prep.newPage();
    await prepPage.goto(`${BASE}/production`, { waitUntil: "networkidle" });
    await prepPage.getByText("Worked").first().waitFor();
    const formula = await prepPage.getByText(/Worked /).first().innerText();
    if (!/Training 0\.[1-9]|Training [1-9]/.test(formula)) {
      await prepPage.getByLabel("Minutes").fill("30");
      await prepPage.getByLabel("Start (optional)").fill("2026-12-27T10:00");
      await prepPage.getByLabel("End (optional)").fill("2026-12-27T10:30");
      await prepPage.getByRole("button", { name: "Add aux row" }).click();
      await prepPage.getByText("TRAINING · COMPLIANCE_TRAINING · 30 min").waitFor();
      const remarks = prepPage.getByLabel(/Remarks/);
      if ((await remarks.inputValue()).trim().length < 10) {
        await remarks.fill("Demo duty counts only.");
      }
      await prepPage.getByRole("button", { name: "Save draft" }).click();
      await prepPage.getByText("Draft saved").waitFor({ timeout: 15000 });
      await prepPage.getByText(/Training 0\.[1-9]|Training [1-9]/).first().waitFor({ timeout: 15000 });
    }
    await prep.close();
  }

  await recordScene(browser, "09-production", desktop, async (page) => {
    await page.goto(`${BASE}/production`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    await page.getByText(/Training 0\.[1-9]|Training [1-9]/).first().waitFor();
    await page.getByText("Worked").first().scrollIntoViewIfNeeded();
    await moveTo(page, page.getByText(/Net /).first());
    await sleep(1600);
    await moveTo(page, page.getByText("Adjusted").first());
    await sleep(900);
    const qty = page.getByLabel("Submitted qty").first();
    await moveTo(page, qty);
    await sleep(800);
    await page.getByText("Worked").first().scrollIntoViewIfNeeded();
    await moveTo(page, page.getByText("Utilization").first());
    await sleep(4200);
  }, "employee@acmeindia.in");

  await recordScene(browser, "10-mobile", mobile, async (page) => {
    await page.goto(`${BASE}/dashboard`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    await page.getByRole("button", { name: /Punch (In|Out)/ }).first().waitFor({ timeout: 20000 });
    await sleep(1600);
    await moveTo(page, page.getByRole("button", { name: /Punch (In|Out)/ }).first());
    await sleep(1400);
    await moveTo(page, page.getByRole("button", { name: "Start Break" }).first());
    await sleep(2800);
  }, "employee@acmeindia.in");
} finally {
  await browser.close();
}

fs.writeFileSync(path.join(OUT, "clicks.json"), JSON.stringify(META, null, 2));
console.log("done", OUT);
