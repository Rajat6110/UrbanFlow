// Capture dashboard screenshots for the README.
// Usage: node scripts/screenshots.mjs [baseUrl]   (default http://localhost:8080, the docker-compose web service)
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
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

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 2 });
const problems = [];
page.on("pageerror", (e) => problems.push(e.message));
for (const [name, path] of PAGES) {
  await page.goto(base + path, { waitUntil: "networkidle" });
  await page.waitForTimeout(1200);
  if (await page.locator("[role=alert]").count()) problems.push(`${path}: error panel shown`);
  await page.screenshot({ path: `${out}${name}.png` });
  console.log("saved", name);
}
await browser.close();
if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
