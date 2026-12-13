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
      RELAY_DEMO_MODE: "0",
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

  });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));

  await page.goto(base);
  await expect(page.getByRole("heading",{name:"Welcome back"})).toBeVisible();
  await page.getByRole("button",{name:"Create account"}).click();
  await page.getByLabel("Full name").fill("Browser Test");
  await page.getByLabel("Email address").fill("browser@example.org");
  await page.getByLabel("Password",{exact:true}).fill("Temporary test account passphrase");
  await page.getByRole("button",{name:"Create account",exact:true}).click();
  await expect(page.getByRole("heading",{name:"Case inbox",exact:true})).toBeVisible();
  await page.reload();
  await expect(page.getByText("Browser Test · Requester")).toBeVisible();
  await page.getByRole("button",{name:"Sign out"}).click();
  await page.getByLabel("Email address").fill("browser@example.org");
  await page.getByLabel("Password",{exact:true}).fill("Temporary test account passphrase");
  await page.getByRole("button",{name:"Sign in",exact:true}).click();
  await expect(page.getByRole("heading",{name:"Case inbox",exact:true})).toBeVisible();
  if(errors.length) throw Error(errors.join("; "));
  console.log("Browser signup, session restore, logout and password sign-in passed.");
} finally {
  if(browser) await browser.close();
  server.kill();
}
