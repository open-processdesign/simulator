---
title: 'Open Process Design: a chemical process simulator that runs in the browser and shows its calculations'
tags:
  - chemical engineering
  - process simulation
  - thermodynamics
  - education
  - Python
  - WebAssembly
authors:
  - name: Berkay Hepgülsün
    orcid: 0009-0001-3685-1531
    affiliation: 1
affiliations:
  - name: Marmara University, Türkiye
    index: 1
date: 24 December 2026
bibliography: paper.bib
---

# Summary

A process simulator calculates what goes in and out of every piece of equipment in a chemical plant: flows, temperatures, pressures, compositions and energy. The user draws a flowsheet, chooses a model for the behaviour of the mixtures and lets the program solve all balances together, including streams that return to an earlier unit.

Open Process Design is such a simulator, free and open source. It opens as a web page, needs no installation or account, and calculates on the user's own computer, so no process data leave it. After the first visit it also works without an internet connection. It has 63 unit types, from mixers and pumps to rate-based columns, catalytic reactors, membranes and dryers, and 24 property methods, from Raoult's law to equations of state with association. For common units it shows the equations with the numbers of the run, so that a result can be followed by hand. Text and documentation are in English and Turkish.

# Statement of need

Process simulation belongs to every chemical engineering curriculum and to most research on process design. The programs in common use are commercial. Their licences are tied to campus computers, their files can be opened only with the same program, and their models cannot be read. A student sees that a column needs 14 stages, but not how that number came about. A reader of a paper that reports a simulated process usually cannot repeat it.

Open Process Design is written for two groups. The first is students and instructors, who need to solve coursework anywhere and to compare the program with their own calculation. Six worked problems show a solution by hand beside the program's result, guided lessons ask for a prediction before a run, and an instructor can check a class of files at once. The second is researchers who want to publish a process model that others can open. A flowsheet is one readable JSON file with a published schema. It can be solved in the browser, in Python or on the command line, and every binary parameter in the result carries its source: entered, from a data bank, or estimated.

# State of the field

DWSIM is the established open-source simulator with a graphical interface, and it has been compared with Aspen Plus [@tangsriwong2020]. It is a program to install, and it reports results rather than the calculation behind them. BioSTEAM [@cortespena2020] and IDAES [@lee2021] are Python frameworks. They are strong in techno-economic analysis under uncertainty and in equation-oriented optimisation, and they require programming. Cantera [@cantera] covers reaction kinetics and equilibrium, not flowsheets with separation.

None of these offers a drawn flowsheet that opens from a link and shows its working. To add this to an existing program was not practical: a desktop simulator on .NET does not run in a browser, and the Python frameworks have no layer for a user who does not program. We therefore built the interface and the flowsheet solver, and took pure-component data and many property correlations from the open libraries `thermo` and `chemicals` [@bell]. DWSIM serves as a second engine to compare against, and its files can be opened.

# Software design

**One engine, three places.** The engine is a Python package. In the browser it runs through Pyodide [@pyodide], a build of CPython for WebAssembly; the same code runs in the tests and on the command line. The price is a first download of about 70 MB and a speed below that of native code. In return there is no server that must be paid for, secured and kept alive, and the calculation a student sees is the one that was tested.

**Sequential solution with a choice of methods.** Units are solved in the order of the flow. Recycles are found by graph analysis and converged by Wegstein's, Broyden's or Newton's method. This keeps every step explainable, and an error message can name the unit in which a calculation failed. Rigorous columns are the exception: all stages are solved together.

**Engines behind an interface.** The document format and an adapter separate the flowsheet from the engine, so that another engine can solve the same file.

**Units as data.** A new unit is one module with its equations and one description of its ports, inputs and results. Checks, input forms, file format and unit conversion follow from the description.

**Traceable numbers.** Estimated parameters, extrapolated correlations and missing data are reported with the result. The theory manual states equations, assumptions and limits for every property method and unit, and a test fails if a new one is not described.

# Validation

About 4,850 automated tests run on every change. Published cases are kept as data files and can be repeated by the user in the program's Validation Center: 68 cases with 972 values from measurements, standards, textbooks and other simulators. At the time of writing 863 values lie within the limits that were set for them. The other 109 are listed, with the reason where it is known; 46 of them belong to four sets of boiling data of hydrocarbon mixtures. A plant for the hydrodealkylation of toluene with two recycles was rebuilt from a CHEMCAD case: the main flows agree within 0.2 % and the duties within 1 %.

# Research impact statement

The software is archived with a DOI and released with files that later versions must still open with the same results. It has been used to rebuild a plant design project of a university course and two published process cases.

*To be completed by the author before submission: courses or groups that used the software, results published with it, contributions from outside the project.*

# AI usage disclosure

Generative AI was used throughout. Most of the source code, tests, documentation and the first draft of this paper were written by AI agents (Anthropic Claude through Claude Code, and OpenAI models) that worked on tasks set by the author. The author set the scope, the audience, the design rules and the acceptance criteria, and supplied the CHEMCAD reference case. Results were checked against published data, exact solutions and a second simulator by the automated tests described above; the decisions and their reasons are recorded in the repository.

*To be confirmed by the author before submission: names and versions of the models, and which parts the author reviewed in person.*

# Acknowledgements

We thank the developers of `thermo`, `chemicals`, `fluids`, `ht`, Pyodide and DWSIM. No funding was received.

# References
