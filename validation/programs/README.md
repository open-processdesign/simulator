# Results of other programs

`opd compare` holds the engine against the stream table of another simulator:

    opd compare examples/hda-chemcad-validation.opd.json validation/programs/hda-chemcad.csv

**Whose results.** Only tables from a person who ran the program with a licence and agrees to share them. Printed results only: no databank, no files of the program, nothing fetched from it by a script. Another simulator shows agreement, not truth.

**Format.** CSV with commas and decimal points. `hda-chemcad.csv` is a complete example.

| Row | Content |
|---|---|
| `# program:`, `# method:` | name and version; the property method by its name in the OPD file (`SRK`, `NRTL`, …) |
| `# source:`, `# rights:` | who ran it and when; that it may be shared |
| `stream,unit,1,2,…` | names of the streams in the other program |
| `here,,S1,S2,…` | names of the same streams in the flowsheet; not needed if they are equal |
| `temperature`, `pressure`, `molar_flow`, `mass_flow`, `vapor_fraction`, `density`, … | any result of a stream, by its name in the OPD file, with the unit of the table |
| `mass_flow.toluene`, `mole_fractions.toluene`, … | one component, by its ID in the flowsheet |
| `enthalpy_flow` and `enthalpy_from` | see below |

An empty cell is not compared.

**The same problem.** Feeds must agree within the digits that a table prints (0.1 K, 0.001 in fractions, 0.2 % in flows and pressures), and the property method must be the same. Otherwise the report says so and the command ends with code 1. Parameters of pairs and options that the table does not name have to be compared by hand; record them under `# source:`.

**Enthalpies.** Each program has its own zero. `enthalpy_from` names the stream before a heater, pump or compressor, and the change between the two is compared. If the content changes in between, the row is left out.

**Limits.** 1 K, 0.01 in fractions, 2 % in everything else, unless `--temperature`, `--fraction` or `--relative` say otherwise. A component flow below 0.1 % of its stream is compared with this 0.1 %. Set the limits before you look at the result.

DWSIM is compared with in another way: `engine/scripts/dwsim_shadow.py` runs it in the workflow `dwsim-smoke`, and `engine/tests/test_val_plants.py` holds the engine against the record of such a run.
