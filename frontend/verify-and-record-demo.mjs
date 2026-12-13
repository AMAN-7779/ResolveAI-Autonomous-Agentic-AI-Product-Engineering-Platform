// Exercise the visible UI and record a self-contained demo in a fresh session.
import { chromium, expect } from "@playwright/test";
import { mkdir, mkdtemp } from "node:fs/promises";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { spawn } from "node:child_process";
import { createServer } from "node:net";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
await mkdir(resolve(root, "runtime"), { recursive: true });
const run = await mkdtemp(resolve(root, "runtime/browser-run-"));
const docs = resolve(root, "docs");
await mkdir(docs, { recursive: true });
const listener = createServer();
await new Promise((done) => listener.listen(0, "127.0.0.1", done));
const port = listener.address().port;
await new Promise((done) => listener.close(done));
const python =
  process.env.PYTHON_EXECUTABLE ||
  resolve(
    root,
    process.platform === "win32"
      ? ".venv/Scripts/python.exe"
      : ".venv/bin/python",
  );
const server = spawn(
  python,
  [
    "-m",
    "uvicorn",
    "workspace_api:app",
    "--app-dir",
    "backend",
    "--port",
    String(port),
  ],
  {
    cwd: root,
    env: {
      ...process.env,
      DATABASE_URL: "sqlite:///" + resolve(run, "demo.sqlite"),
      RELAY_RUNTIME: run,
      RELAY_DEMO_MODE: "1",
      GEMINI_API_KEY: "",
    },
    stdio: ["ignore", "ignore", "inherit"],
  },
);
const base = "http://127.0.0.1:" + port;
let browser;
try {
  for (let attempt = 0; attempt < 80; attempt++) {
    try {
      if ((await fetch(base + "/api/session")).ok) break;
    } catch {}
    await new Promise((done) => setTimeout(done, 200));
  }
  browser = await chromium.launch();
  const context = await browser.newContext({
    viewport: { width: 1360, height: 850 },
    recordVideo: { dir: run, size: { width: 1360, height: 850 } },
  });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const pause = () => page.waitForTimeout(1450);
  await page.goto(base);
  await expect(
    page.getByRole("heading", { name: "Case inbox", exact: true }),
  ).toBeVisible();
  await pause();
  await page.getByRole("button", { name: "Sandbox", exact: true }).click();
  await expect(page.getByText("₹95,000").first()).toBeVisible();
  await pause();
  await page
    .getByRole("button", { name: "Investigate this comparison" })
    .click();
  await pause();
  await page.getByRole("button", { name: "Open case", exact: true }).click();
  await expect(
    page.getByText("Awaiting review", { exact: true }),
  ).toBeVisible();
  await page.getByText("Code and test output").click();
  await pause();
  await page.getByText("Code and test output").click();
  await page.getByLabel("Demo role").selectOption("Engineer");
  await page.getByRole("button", { name: "Approve sandbox fix" }).click();
  await expect(
    page.getByText("Awaiting confirmation", { exact: true }),
  ).toBeVisible();
  await pause();
  await page.getByLabel("Demo role").selectOption("Requester");
  await page
    .getByLabel("Action evidence")
    .fill("Both Pune reports now show ₹1,00,000 for 10 December.");
  await page.getByRole("button", { name: "Confirm resolution" }).click();
  await expect(page.getByText("Closed", { exact: true })).toBeVisible();
  await pause();
  await page.getByRole("button", { name: "Knowledge", exact: true }).click();
  await expect(page.getByText(/Verified outcome/)).toBeVisible();
  await pause();
  await page.getByRole("button", { name: "Case inbox", exact: true }).click();
  await page
    .getByRole("button", { name: "Product requirement", exact: true })
    .click();
  await page.getByRole("button", { name: "Open case", exact: true }).click();
  await expect(page.getByText(/What task takes too long/)).toBeVisible();
  await page
    .getByLabel("Case update")
    .fill(
      "Problem: Writing call notes takes three minutes; users: Collection agents; goal: Reduce median writing time to two minutes",
    );
  await page.getByRole("button", { name: "Send update" }).click();
  await expect(page.getByText("Requirements · v1")).toBeVisible();
  await pause();
  await page.getByLabel("Demo role").selectOption("Product owner");
  await page.getByRole("button", { name: "Approve requirements" }).click();
  await expect(
    page.getByText("Engineering tickets", { exact: true }),
  ).toBeVisible();
  await pause();
  await page
    .getByRole("button", { name: "Case inbox", exact: true })
    .first()
    .click();
  await page.getByRole("button",{name:"Scenario lab",exact:true}).click();
  await expect(page.getByRole("button",{name:"Run scenario"})).toHaveCount(5);
  await page.locator("section").filter({has:page.getByRole("heading",{name:"Failed autonomous resolution"})}).getByRole("button",{name:"Run scenario"}).click();
  await expect(page.getByText("Escalated",{exact:true})).toBeVisible();
  await expect(page.locator(".case-aside").getByText("MSG-104",{exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Workflow queue",exact:true}).click();
  await expect(page.getByRole("button",{name:/Customers are missing WhatsApp/})).toBeVisible();
  await page.getByRole("button",{name:"Evaluations",exact:true}).click();
  await expect(page.getByRole("heading",{name:/checks passed/})).toBeVisible();
  await page.getByRole("button",{name:"Case inbox",exact:true}).click();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(
    page.getByRole("heading", { name: "Case inbox", exact: true }),
  ).toBeVisible();
  if (
    await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)
  )
    throw Error("Mobile inbox has horizontal overflow");
  await page.getByLabel("Open navigation").click();
  await page.getByRole("button", { name: "Sandbox", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Collection sandbox" }),
  ).toBeVisible();
  if (errors.length) throw Error(errors.join("\n"));
  await context.close();
  await page.video().saveAs(resolve(docs, "WorkspaceDemonstration.webm"));
  console.log(
    "Browser verification passed: intake, sandbox, review, closure, knowledge, PRD approval, mobile navigation. Video saved.",
  );
} finally {
  if (browser) await browser.close();
  server.kill();
}
