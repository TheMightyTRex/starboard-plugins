// Builds the studio to ../studio-dist/ (studio.js and studio.css), or runs its tests: node build.mjs [--test] [--out DIR].
// Run by CI and by ../../tools/tv_studio_build.sh; nothing here runs in the image.
import { build } from "esbuild";
import { copyFileSync, mkdirSync, readdirSync, statSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const flag = (n) => (args.includes(n) ? args[args.indexOf(n) + 1] : undefined);
const common = { bundle: true, jsx: "automatic", jsxImportSource: "preact", logLevel: "warning", target: "es2020", legalComments: "none" };

if (args.includes("--test")) {
  const out = join(here, ".test-build");
  const tests = readdirSync(join(here, "test")).filter((f) => /\.test\.jsx?$/.test(f)).map((f) => join(here, "test", f));
  await build({ ...common, entryPoints: tests, outdir: out, format: "esm", platform: "node", outExtension: { ".js": ".mjs" }, external: ["node:*"] });
  const r = spawnSync(process.execPath, ["--test", ...readdirSync(out).filter((f) => f.endsWith(".test.mjs")).map((f) => join(out, f))], { stdio: "inherit", env: { ...process.env, STUDIO_OUT: flag("--out") || join(out, "rendered.html") } });
  process.exit(r.status ?? 1);
}

const outdir = flag("--out") || join(here, "..", "studio-dist");
mkdirSync(outdir, { recursive: true });
await build({ ...common, entryPoints: { studio: join(here, "src/main.jsx") }, outdir, format: "iife", minify: true, sourcemap: false });
copyFileSync(join(here, "src/studio.css"), join(outdir, "studio.css"));
let total = 0;
for (const f of readdirSync(outdir)) total += statSync(join(outdir, f)).size;
console.log(`studio built to ${outdir}: ${total} bytes`);
