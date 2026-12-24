# Equipment pictures

Draws the pictures of real equipment that the app shows in the settings of a unit (T168).

- `parts.js`: building blocks (shells with a cut-out window, nozzles, supports, motors, internals).
- `models.js`: one model per picture. Own designs; do not trace or copy other products.
- `render.cjs`: draws the models with three.js in Chrome and writes `web/src/flowsheet/pictures/*.webp`.

```sh
cd tools/equipment-pictures
npm install --no-save --no-package-lock three@0.180 playwright
npx playwright install chromium      # or set OPD_CHROME to an installed Chrome
node render.cjs                      # all pictures, about half a minute
node render.cjs kettle cyclone       # only these
```

A new equipment subtype needs a picture in `web/src/flowsheet/pictures.ts`; a test checks it. three.js is
used here only and is not part of the app.
