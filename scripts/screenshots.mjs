// Capture dashboard screenshots for the README.
// Usage: node scripts/screenshots.mjs [baseUrl]   (default http://localhost:8080, the docker-compose web service)
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";

const require = createRequire(import.meta.url);
const { chromium, devices } = require("playwright");
const base = process.argv[2] ?? "http://localhost:8080";
const out = new URL("../docs/screenshots/", import.meta.url).pathname;
mkdirSync(out, { recursive: true });

const PAGES = [
  ["overview", "/"],
  ["latest-conditions", "/latest"],
  ["forecasting-studio", "/forecast?sensor=717462&h=30&as_of=2012-06-20T17:00:00"],
  ["geographic-intelligence", "/map?view=chronic&sensor=717453"],
  ["traffic-analytics", "/analytics"],
  ["anomaly-monitor", "/anomalies"],
  ["model-performance", "/models"],
];

// dark (default) desktop set, plus one light-theme and one phone view
const SHOTS = [
  ...PAGES.map(([name, path]) => ({ name, path, theme: "dark", device: "desktop" })),
  { name: "overview-light", path: "/", theme: "light", device: "desktop" },
  { name: "overview-phone", path: "/", theme: "dark", device: "phone" },
  { name: "forecasting-studio-phone", path: "/forecast?sensor=717462&h=30", theme: "dark", device: "phone" },
];

const browser = await chromium.launch();
const problems = [];
for (const s of SHOTS) {
  const ctx = s.device === "phone"
    ? await browser.newContext({ ...devices["iPhone 13"] })
    : await browser.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 2 });
  await ctx.addInitScript((t) => localStorage.setItem("urbanflow-theme", t), s.theme);
  const page = await ctx.newPage();
  page.on("pageerror", (e) => problems.push(e.message));
  await page.goto(base + s.path, { waitUntil: "networkidle" });
  await page.waitForTimeout(1200);
  if (await page.locator("[role=alert]").count()) problems.push(`${s.path}: error panel shown`);
  await page.screenshot({ path: `${out}${s.name}.png` });
  console.log("saved", s.name);
  await ctx.close();
}
await browser.close();
if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
