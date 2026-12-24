# File format: what stays the same

A flowsheet is saved as `*.opd.json`, described by [`schema/flowsheet.schema.json`](../schema/flowsheet.schema.json). The format has version **0.1**.

## Promise

A file saved with any release opens in every later one, and gives the same result when its inputs and parameters are the same.

- `engine/tests/saved_files/<release>/` holds the example files of each release with the results its own engine gave, and its schema. `test_saved_files.py` opens and solves them all.
- A file states only the interaction parameters the user entered. The rest comes from the data bank, which gets better: a benzene–toluene flash saved in November gives 1.6 % less vapour today, because the pair now has a k_ij (D120). The kept files therefore also hold the parameters of their time. With these, all of them give the old results to within 0.0001 %.
- To keep a result independent of later data, enter the parameters on the Thermodynamics page. They are then saved in the file.

## Changing the format

| Change | Version | What to do |
|---|---|---|
| New optional field, new unit type, new value of a list | stays | Add it to the schema and the models. Older programs refuse a file that uses it; that is accepted. |
| Field renamed or removed, new required field, other meaning or unit | goes up | Add a step, below. Ask the maintainer first if information would be lost. |

A step turns a document of one version into the next:

1. Raise the version in `schema/flowsheet.schema.json`, `models.py`, `migrate.py` and `web/src/opd/upgrade.ts`.
2. Add the same step to `STEPS` in `migrate.py` (engine, command line) and `upgrade.ts` (web app: files, shared links, open tabs, versions, blocks).
3. Never change a step that has been released, and never edit a kept file. Steps run one after the other, so a file of any age arrives at the present version.

A file of a later version than the program is not guessed at: the web app asks the user to reload the page.

## With every release

Run `python engine/scripts/keep_saved_files.py <version>` and commit the new folder. Files that did not change since an earlier release are not kept twice.

If a kept result changes because the engine was wrong before, do not edit the file: add it to `CORRECTED` in the test, with the decision that explains the change, then run the script again so that the new results are kept from then on.
