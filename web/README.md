# web — Open Process Design front-end

Vite + React + TypeScript + Tailwind CSS v4 + shadcn/ui (themed with `../design/tokens.css`), i18next (EN/TR).

```bash
npm ci
npm run dev      # http://localhost:5173
npm test         # Vitest
npm run build    # type-check + production build to dist/
```

- Design tokens are imported from `design/tokens.css` and exposed to Tailwind in `src/index.css` (`bg-surface`, `text-muted`, `text-accent`, …). Never use raw hex values in components.
- Fonts (Geist, Geist Mono, Source Serif 4; SIL OFL) are self-hosted via Fontsource packages and bundled into `dist/`. Hindi, Chinese, Japanese, Korean and Arabic load Noto Sans for their script (SIL OFL as well) when they are chosen (`src/i18n/scripts.ts`).
- `npm run languages -- es` lists what a further language lacks and what a reader should look at.
- Write `left` and `right` as usual: the build turns them into start and end, so that Arabic goes from right to left (`src/css/logical.ts`).
- All user-visible strings live in `locales/en.json` and `locales/tr.json`; a test checks both files have the same keys.
- Workflow step routing uses the URL hash (`#/flowsheet`) so the static build works on GitHub Pages.
- New shadcn/ui components: copy from the shadcn registry into `src/components/ui/` and theme them with tokens (see `components.json`).

## Engine in the browser (T03)

The Python engine (`engine/opd_engine` + MIT `thermo`) runs in a Web Worker on Pyodide (`src/engine/`).
`startEngine()` (`src/engine/client.ts`) boots it and exposes `simulate(doc)`; the worker solves the
flash-drum example once during boot so the first real run is fast.

- Developer page: `engine-test.html` (`npm run dev`, then open `/engine-test.html`).
- Pyodide comes from jsDelivr, and `thermo`, `chemicals`, `fluids`, `ht` as wheels from PyPI. Versions and addresses are pinned in
  `src/engine/versions.ts`; the Pyodide version must match the `pyodide` npm package.
- Offline use (T173): the build writes `sw.js` from `src/sw/worker.js`. It keeps the app's files and the engine, named after their
  versions. `npm run dev` has no service worker; use `npm run build` and `npm run preview`.
- Engine pack (T1305): `npm run build` first runs `scripts/engine-pack.mjs`, which compiles the Python files that the start needs and
  writes them to `.engine-pack/`. It downloads the packages once and does nothing while the engine is unchanged.
  `PYODIDE_DIST=<unpacked release> WHEEL_DIR=<wheels>` read them from folders. Without a pack the site works, but starts more slowly.
- Self-hosting / offline: build with `VITE_PYODIDE_URL=/pyodide/` (absolute URL or root-relative path to an unpacked
  Pyodide release) and `VITE_WHEELS=/wheels/thermo-….whl,…` (comma-separated wheel URLs).
- Load measurement in a browser: `npm run load-time` (`docs/LOAD_TIME.md`); under Node: `PYODIDE_DIST=<unpacked release> WHEEL_DIR=<wheels> npm run spike:engine`.
- Solution times in Pyodide under Node 22.18 or later: `node scripts/measure-solve.mjs [names] [--save f.json] [--compare f.json]`; natively: `python engine/scripts/measure_solve.py`.

## End-to-end tests in a browser (T1017)

`e2e/` opens the built site in Chrome with the real engine: it solves examples, checks the balance in the stream table,
saves and reopens a file, and opens every view in both languages and at phone width. `browser.yml` runs it on every pull request.

```bash
npx playwright install chromium   # once
npm run build && npm run test:e2e
```

After a change to the engine or to several views, and after a round of releases, try the whole published site (T1332):

```bash
npm run try-site                                       # the live site: examples, reboilers, tools, offline, phone, both languages
npm run try-site -- dist --before ../../old/web/dist   # a build, with every number beside those of an older one
```

The workflow *try site* does it on GitHub, started by hand (*Actions*, *try site*, *Run workflow*) with a commit to compare with.
The head of `scripts/try-site.mjs` says what is tried and what counts as a problem.

Without access to the CDN, build with `VITE_PYODIDE_URL` and `VITE_WHEELS` (above) and copy or link both folders into `dist/`.
`E2E_CHROME=/usr/bin/google-chrome` uses an installed browser, `E2E_BROWSER=firefox` or `webkit` another one (weekly in CI). A new screen needs a test here only if it depends on the
engine or on several views; the rest belongs in Vitest.
