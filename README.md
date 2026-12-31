# Open Process Design

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24826381.svg)](https://doi.org/10.5281/zenodo.24826381)

Open Process Design is an open-source chemical process simulator. Draw a flowsheet by connecting equipment with streams, then calculate how much material and energy move through it.

**[Open the simulator](https://open-processdesign.github.io/simulator/)**. Calculations run in your browser.

**For education and preliminary design only.** Check results against independent data before using them.

![HDA process with a recycle loop, solved](docs/screenshots/readme-hda.png)

## Try a flash drum

1. Open the simulator and click **File**.
2. Under **Examples**, choose **Benzene-toluene flash drum**.
3. Click **Run** and wait for the status to read **Current**.
4. Click **Streams** to see the vapour and liquid outlet flows and compositions.
5. Choose **File** → **Save as file** to keep a copy you can reopen.

![Solved benzene-toluene flash drum on the flowsheet](docs/screenshots/readme-flowsheet.png)

[See the solved stream table](docs/screenshots/readme-streams.png).

## What you can do

- Start from 21 examples or build a flowsheet with 30 unit types, including flash drums, columns, reactors, heat exchangers, pumps, and compressors. The component search has 1,394 entries. Choose from 24 property methods, including Peng–Robinson, NRTL, and steam tables.
- Browse 37 process templates and use 125 Analysis tools, including phase diagrams, sensitivity studies, and property-method comparisons.
- Inspect stream and equipment results, check balances, make charts, and export spreadsheets or reports. The report designer has four starting layouts and exports to PDF through the print preview or to Word.

The interface is available in 15 languages. English and Turkish are written by the project. The other 13 are unreviewed machine translations, with English shown where a translation is missing. There are 15 user guides, including the [English guide](docs/USER_GUIDE.md) and [Turkish guide](docs/USER_GUIDE.tr.md).

The measured first download to engine readiness was about 43 MB. Once **File** says it works without internet, you can reopen the app, solve flowsheets, view results, and export local files offline. Open the 3D view and any additional languages online first so the browser can cache them. [Load measurements](docs/LOAD_TIME.md)

## How results are checked

The [Validation Center](https://open-processdesign.github.io/simulator/#/analysis/validation) reruns reference cases in the browser and shows the source value, calculated value, deviation, and acceptance limit. [Validation notes](docs/VALIDATION.md) document the comparisons and known gaps. A passing comparison applies to the conditions tested.

- **Distillation sequence comparisons** in the app are marked **Not validated**. The four- and five-component comparisons still lack passing published checks.
- **3D plant** is a concept view, with schematic dimensions identified where needed. Engineering layout, piping design, safety design, and construction are outside its scope.
- **Process templates** marked partial still have gaps in inputs, operating limits, or reference comparisons. Read the evidence for each template before using it.
- **DWSIM** is used for comparison in CI. The browser app uses its own engine and has no DWSIM connection.

## How it is built

The interface (React) sends the flowsheet as JSON to a Python engine that runs in the browser through Pyodide, so there is no server. The same engine works from the command line and in scripts (Python 3.12 or newer):

```bash
pip install "opd-engine[reference] @ git+https://github.com/open-processdesign/simulator#subdirectory=engine"
opd solve examples/flash-drum.opd.json --set F-101.temperature=370 --csv streams.csv
```

More in [Architecture](docs/ARCHITECTURE.md) and [Decisions](DECISIONS.md).

## Contribute

You can help by checking a textbook result, sharing a coursework example, correcting a translation, or reporting a confusing step. [Contributing guide](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md)

## Cite and license

Use GitHub’s **Cite this repository** button or [CITATION.cff](CITATION.cff). The Zenodo DOI covers all versions. [10.5281/zenodo.24826381](https://doi.org/10.5281/zenodo.24826381)

The simulator code is licensed under the [GNU General Public License v3](LICENSE). See each data source for its licence.
