/**
 * Draws the equipment pictures of the app (T168) into web/src/flowsheet/pictures.
 *   npm install --no-save three@0.180 playwright   (in this folder)
 *   node render.cjs [name …]
 * OPD_THREE and OPD_CHROME can point to another copy of three and to an installed Chrome.
 */
const fs = require("fs"), http = require("http"), path = require("path");
const { chromium } = require("playwright");
const three = process.env.OPD_THREE || path.join(__dirname, "node_modules/three");
const target = process.env.OPD_OUT || path.join(__dirname, "../../web/src/flowsheet/pictures");
const TYPES = { ".html": "text/html", ".js": "text/javascript" };

const server = http.createServer((q, a) => {
  const url = q.url.split("?")[0];
  const file = url.startsWith("/three/") ? path.join(three, url.slice(7)) : path.join(__dirname, path.basename(url));
  fs.readFile(file, (e, d) => { a.writeHead(e ? 404 : 200, { "content-type": TYPES[path.extname(file)] || "text/plain" }); a.end(d); });
});
server.listen(0, "127.0.0.1", async () => {
  const browser = await chromium.launch({ executablePath: process.env.OPD_CHROME, args: ["--no-sandbox", "--no-proxy-server", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
  const page = await browser.newPage(); let failed = 0;
  page.on("pageerror", (e) => { failed = 1; console.log("ERROR", e.message); });
  await page.goto(`http://127.0.0.1:${server.address().port}/page.html`);
  await page.waitForFunction(() => window.ready, null, { timeout: 15000 }).catch(() => process.exit(1));
  fs.mkdirSync(target, { recursive: true });
  const wanted = process.argv.slice(2), names = (await page.evaluate(() => window.names)).filter((n) => !wanted.length || wanted.includes(n));
  let bytes = 0;
  for (const n of names) {
    try {
      const data = Buffer.from((await page.evaluate((x) => window.draw(x), n)).split(",")[1], "base64");
      fs.writeFileSync(path.join(target, `${n}.webp`), data); bytes += data.length;
    } catch (e) { failed = 1; console.log("FAILED", n, String(e).split("\n")[0]); }
  }
  console.log(`${names.length} pictures, ${(bytes / 1024).toFixed(0)} KB`);
  await browser.close(); server.close(); process.exit(failed);
});
