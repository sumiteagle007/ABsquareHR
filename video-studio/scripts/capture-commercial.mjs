/**
 * Live ABsquareHR capture for the 60-second commercial cut.
 * Reads DEMO_PASSWORD from the environment. Never writes credentials or MFA secrets.
 */
import { chromium } from "playwright";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const BASE = process.env.DEMO_URL ?? "https://hrms.joinabsquare.com";
const PASSWORD = process.env.DEMO_PASSWORD;
const OUT = process.env.CLIP_DIR ?? "/tmp/absquarehr-ad/clips";
const ONLY = process.env.SCENE;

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
  document.documentElement.appendChild(dot);
  window.addEventListener("mousemove", (e) => {
    dot.style.transform = "translate(" + e.clientX + "px," + e.clientY + "px)";
  }, true);
})();
`;

const HIDE_UAT_SCRIPT = `
(() => {
  const hide = () => {
    const nodes = Array.from(document.querySelectorAll("body *"));
    for (const el of nodes) {
      if (!(el instanceof HTMLElement)) continue;
      const text = (el.textContent || "").replace(/\\s+/g, " ").trim();
      const sandbox = /SANDBOX DRY-RUN MODE/i.test(text) && text.length < 420;
      const uat = /UAT Testing Environment/i.test(text) && text.length <= 420;
      if (!sandbox && !uat) continue;
      if (sandbox && text.length < 420) {
        el.style.setProperty("display", "none", "important");
        continue;
      }
      const card = el.closest("[role='status'], section, article, [class*='card'], [class*='Card']") || el;
      if (!(card instanceof HTMLElement) || card === document.body || card === document.documentElement) continue;
      const cardText = (card.textContent || "").replace(/\\s+/g, " ").trim();
      if (cardText.length > 520) continue;
      card.style.setProperty("display", "none", "important");
    }
  };
  hide();
  if (!window.__absHideObs) {
    window.__absHideObs = new MutationObserver(hide);
    window.__absHideObs.observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  }
})();
`;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function totp(secret) {
  const result = spawnSync(
    "python3",
    ["-c", "import os,pyotp; print(pyotp.TOTP(os.environ['ABS_TMP_TOTP']).now())"],
    { encoding: "utf8", env: { ...process.env, ABS_TMP_TOTP: secret } },
  );
  if (result.status !== 0) {
    throw new Error("TOTP generation failed");
  }
  return result.stdout.trim();
}

async function hideTestBanner(page) {
  await page.evaluate(HIDE_UAT_SCRIPT);
}

async function moveTo(page, locator) {
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  if (!box) throw new Error("No box for locator");
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 24 });
  await sleep(360);
}

async function clickHuman(page, locator) {
  await moveTo(page, locator);
  await page.mouse.down();
  await sleep(70);
  await page.mouse.up();
  await sleep(420);
}

async function typeHuman(page, locator, text) {
  await clickHuman(page, locator);
  await locator.fill("");
  for (const ch of text) {
    await page.keyboard.type(ch, { delay: 45 });
  }
}

async function completeMfaIfNeeded(page) {
  const enroll = page.getByText("Mandatory Role MFA Enrollment");
  const verify = page.getByRole("button", { name: "Verify & Sign In" });
  if (await enroll.isVisible().catch(() => false)) {
    const body = await page.locator("body").innerText();
    const match = body.match(/authenticator app[^\n]*\n+([A-Z2-7]{16,64})/i);
    if (!match) throw new Error("MFA enrollment secret was not visible");
    const secret = match[1];
    fs.writeFileSync("/tmp/absquarehr-ad/payroll-mfa.secret", secret, { mode: 0o600 });
    await typeHuman(page, page.getByLabel(/6-Digit Authenticator Code/i), totp(secret));
    await clickHuman(page, verify);
    return;
  }
  if (await verify.isVisible().catch(() => false)) {
    const secretPath = "/tmp/absquarehr-ad/payroll-mfa.secret";
    const secret = fs.existsSync(secretPath)
      ? fs.readFileSync(secretPath, "utf8").trim()
      : process.env.UAT_DEMO_MFA_SECRET;
    if (!secret) throw new Error("Payroll MFA is required and no capture secret is available");
    await typeHuman(page, page.getByLabel(/6-Digit Authenticator Code/i), totp(secret));
    await clickHuman(page, verify);
  }
}

async function login(page, email) {
  await page.goto(`${BASE}/login`, { waitUntil: "networkidle" });
  await page.evaluate(CURSOR_SCRIPT);
  await typeHuman(page, page.locator('input[name="email"]'), email);
  await typeHuman(page, page.locator('input[name="password"]'), PASSWORD);
  await typeHuman(page, page.locator('input[name="tenant_slug"]'), "acme-india");
  await clickHuman(page, page.getByRole("button", { name: "Continue", exact: true }));
  await sleep(900);
  await completeMfaIfNeeded(page);
  await page.waitForURL("**/dashboard", { timeout: 30000 });
  await hideTestBanner(page);
}

async function recordScene(browser, name, viewport, email, run) {
  if (ONLY && ONLY !== name) return;
  const stateFile = `/tmp/absquarehr-ad/${name}-state.json`;
  const setup = await browser.newContext({
    viewport,
    locale: "en-IN",
    timezoneId: "Asia/Kolkata",
  });
  const setupPage = await setup.newPage();
  await login(setupPage, email);
  await setup.storageState({ path: stateFile });
  await setup.close();

  const dir = path.join(OUT, name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  const context = await browser.newContext({
    viewport,
    deviceScaleFactor: viewport.width < 500 ? 3 : 2,
    recordVideo: { dir, size: viewport },
    locale: "en-IN",
    timezoneId: "Asia/Kolkata",
    storageState: stateFile,
  });
  await context.addInitScript(CURSOR_SCRIPT);
  await context.addInitScript(HIDE_UAT_SCRIPT);
  const page = await context.newPage();
  page.setDefaultTimeout(25000);
  try {
    await run(page);
    await sleep(700);
  } catch (err) {
    await page.screenshot({ path: path.join(OUT, `${name}-failed.png`), fullPage: true });
    throw err;
  } finally {
    await context.close();
  }
  const video = fs.readdirSync(dir).find((file) => file.endsWith(".webm"));
  if (!video) throw new Error(`No video for ${name}`);
  fs.renameSync(path.join(dir, video), path.join(OUT, `${name}.webm`));
  fs.rmSync(dir, { recursive: true, force: true });
  console.log("captured", name);
}

const desktop = { width: 1440, height: 900 };
const mobile = { width: 390, height: 844 };
const browser = await chromium.launch({
  headless: true,
  args: ["--disable-dev-shm-usage"],
});

try {
  await recordScene(browser, "01-night-shift", desktop, "manager@acmeindia.in", async (page) => {
    await page.goto(`${BASE}/shifts`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    const row = page.locator("tr", { hasText: "17:00" }).first();
    await row.waitFor();
    await moveTo(page, row);
    await sleep(8000);
  });

  await recordScene(browser, "06-org-chart", desktop, "manager@acmeindia.in", async (page) => {
    await page.goto(`${BASE}/org-chart`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    await page.getByText("Vikram Mehta").first().waitFor();
    await moveTo(page, page.getByText("Vikram Mehta").first());
    await sleep(8000);
  });

  await recordScene(browser, "07-assets", desktop, "manager@acmeindia.in", async (page) => {
    await page.goto(`${BASE}/onboarding`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    await clickHuman(page, page.getByRole("tab", { name: "Asset Register" }));
    await page.getByText("ABS-LT-1042").waitFor();
    await moveTo(page, page.getByText("ABS-LT-1042"));
    await sleep(8000);
  });

  await recordScene(browser, "11-payroll-lock", desktop, "payroll@acmeindia.in", async (page) => {
    await page.goto(`${BASE}/payroll`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    const runConsole = page.getByRole("tab", { name: /Payroll Run Console/ });
    if (await runConsole.isVisible().catch(() => false)) {
      await clickHuman(page, runConsole);
    }
    const lockTab = page.getByRole("tab", { name: /2-Stage Lock/ });
    if (!(await lockTab.isVisible().catch(() => false))) {
      const recent = page.getByRole("button", { name: /2026-12/ }).first();
      if (await recent.isVisible().catch(() => false)) {
        await clickHuman(page, recent);
      }
    }
    if (!(await lockTab.isVisible().catch(() => false))) {
      const mode = page.getByRole("button", { name: /Live Payroll Run|Sandbox Dry-Run/ }).first();
      if (await mode.isVisible().catch(() => false)) {
        const label = await mode.innerText();
        if (/Live Payroll Run/.test(label)) await clickHuman(page, mode);
      }
      await clickHuman(page, page.getByRole("button", { name: /Run Sandbox Preview|Compute/ }).first());
      await page.getByText(/Sandbox Dry-Run computed|Processed Headcount|Recent Runs/).first().waitFor({ timeout: 30000 });
    }
    await lockTab.waitFor({ timeout: 20000 });
    await clickHuman(page, lockTab);
    const card = page.getByText("2-Stage Maker-Checker Lock Governance");
    await card.waitFor({ timeout: 20000 });
    await moveTo(page, card);
    await sleep(7000);
    const exportsCard = page.getByText("Disbursement & Statutory Return Files");
    if (await exportsCard.isVisible().catch(() => false)) {
      await moveTo(page, exportsCard);
    }
    await sleep(7000);
  });

  await recordScene(browser, "12-cmdk", desktop, "payroll@acmeindia.in", async (page) => {
    await page.goto(`${BASE}/dashboard`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    await page.getByRole("button", { name: "Search pages, employees, actions" }).waitFor();
    await sleep(900);
    await clickHuman(page, page.getByRole("button", { name: "Search pages, employees, actions" }));
    const input = page.getByPlaceholder("Search pages, employees, actions...");
    await input.waitFor();
    await typeHuman(page, input, "pay");
    const payrollHit = page.locator("[cmdk-item]").filter({ hasText: /^Payroll$/ }).first();
    await payrollHit.waitFor();
    await sleep(900);
    await clickHuman(page, payrollHit);
    await page.waitForURL("**/payroll", { timeout: 20000 });
    await page.getByText(/Review, lock, and disburse payroll|My Payslips/).first().waitFor({ timeout: 20000 });
    await hideTestBanner(page);
    await page.evaluate(() => {
      const hideBanner = () => {
        for (const el of Array.from(document.querySelectorAll("[role='status']"))) {
          if (!(el instanceof HTMLElement)) continue;
          const text = (el.textContent || "").replace(/\s+/g, " ").trim();
          if (/SANDBOX DRY-RUN MODE/i.test(text)) {
            el.style.setProperty("display", "none", "important");
          }
        }
      };
      hideBanner();
      window.__absHideBanner = window.setInterval(hideBanner, 150);
    });
    await sleep(5000);
  });

  await recordScene(browser, "13-leave", desktop, "employee@acmeindia.in", async (page) => {
    await page.goto(`${BASE}/leave`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    await page.getByText("Casual Leave").first().waitFor();
    await moveTo(page, page.getByText("Earned / Privilege Leave").first());
    await sleep(7000);
  });

  await recordScene(browser, "10-mobile", mobile, "employee@acmeindia.in", async (page) => {
    await page.goto(`${BASE}/dashboard`, { waitUntil: "networkidle" });
    await page.evaluate(CURSOR_SCRIPT);
    await hideTestBanner(page);
    await page.getByText("Not Punched").first().waitFor({ timeout: 20000 });
    await page.addStyleTag({
      content: "section span.inline-flex{font-size:11px!important;padding:1px 8px!important;white-space:nowrap!important;}",
    });
    await sleep(1800);
    await moveTo(page, page.getByRole("button", { name: "Punch In" }).first());
    await sleep(10000);
  });
} finally {
  await browser.close();
}

console.log("commercial capture done", OUT);
