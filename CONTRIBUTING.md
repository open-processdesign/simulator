# Contributing to Open Process Design

You can help by [trying the simulator](https://open-processdesign.github.io/simulator/) and telling us where you got stuck. Look for [good first issues](https://github.com/open-processdesign/simulator/labels/good%20first%20issue), or use [Discussions](https://github.com/open-processdesign/simulator/discussions) for questions and ideas.

- **Check a result.** Share the flowsheet, the reference inputs and values, their source, and any differences.
- **Add an example.** Share an `.opd.json` file with a short description of the problem, inputs, and expected result.
- **Find literature parameters.** Include the citation, component order, units, model convention, and conditions for the data.
- **Report a bug.** Use **File** → **Save as file** to attach the flowsheet and say what you expected.

## Open your first pull request

Fork the repository on GitHub, clone your fork, and create a branch. Use Python 3.12 and Node 22, as in CI. From the repository root, install the Python dependencies and run the tests relevant to your change. The README count check is one example.

```bash
python -m pip install -e "./engine[dev,reference]"
python -m pytest engine/tests/test_readme.py
```

For web changes, install dependencies, test, and build.

```bash
cd web
python -m pip install openpyxl==3.1.5
npm ci
npm test
npm run build
npm run budget
```

Commit the change, push the branch to your fork, and open a pull request against `main`. Fill in the pull request template.

Keep each pull request to one task, use English for code and documentation, and put interface text in the locale files. For calculation changes, use SI internally and add an independent reference test with its source and acceptance limits. See [AGENTS.md](AGENTS.md) for the repository’s workflow and calculation rules.

## Correct or add a language

- English and Turkish use matching keys in [`web/locales/en.json`](web/locales/en.json) and [`web/locales/tr.json`](web/locales/tr.json). [`web/locales/tools.json`](web/locales/tools.json) holds paired English and Turkish texts in that order.
- Other languages use [`web/locales/more/<language>.json`](web/locales/more). In `texts`, map the exact English text to its translation. In `plurals`, key extra forms such as `few` and `many` by the English plural text. In `places`, use a dotted locale key when the same English text needs a different translation in one place. Keep placeholders such as `{{count}}`, numbers, formulas, and units. Missing text appears in English.
- For a new language, register the locale and its display name in [`web/src/i18n/languages.ts`](web/src/i18n/languages.ts) and add its JSON file. Add its guide in `docs/` and update the README counts. The [language tests](web/src/i18n/languages.test.ts) check catalog structure, plural forms, and preserved tokens. From `web/`, run these checks, then open the URL printed by Vite and choose the language in the app.

```bash
npm test -- src/i18n/languages.test.ts src/i18n/further.test.ts
npm run languages -- es
npm run dev
```

Use your locale code in place of `es` when checking another language in `web/locales/more/`. You can also [open a translation issue](https://github.com/open-processdesign/simulator/issues/new/choose) with the language, screen, current text, and suggested wording.

## Refresh the README screenshots

From `web/`, build and serve the app in one terminal.

```bash
npm run build
npm run preview -- --port 4173 --strictPort
```

From `web/` in a second terminal, install Chromium once and capture the solved example.

```bash
npx playwright install chromium
node --experimental-strip-types e2e/tools/readme-screenshots.mjs
```

## Licence

By contributing you agree that your code is released under the repository’s [GPL v3 licence](LICENSE) and your data under CC BY 4.0 (D001 in [DECISIONS.md](DECISIONS.md)). Do not copy DWSIM source code. For new data, identify the source and its licence in the pull request.
