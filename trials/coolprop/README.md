# Trial: CoolProp 8.1.0 in the browser engine (T1325)

**Recommendation: do not add it now.** This branch is not for `main`, so `TASKS.md` and `PROGRESS.md` do not mention it. Asked for by the maintainer on 26 December 2026.

- CoolProp loads in the site's Python (Pyodide 314.0.8) and is far more accurate for refrigerants and near the critical point.
- For carbon dioxide, propane and the other gases of GERG-2008 the site already has a method as accurate; for water it has IF97.
- Everybody would wait 5 s longer at each visit, with 50 MiB more memory and 10.4 MB more to download, for a gain that only refrigeration needs.
- Installed next to `thermo` it ends Python during the first solve, and natively it changes viscosities without a word. A guard is needed.
- The largest error found, liquids above 0.95 Tc under pressure, can be repaired without CoolProp (below).

If refrigeration cycles become a goal: load it only when a user picks a separate property method for pure refrigerants, with the guard of
`web/src/engine/bootstrap.ts` on this branch, and leave every other method as it is.

## Start and memory

Chrome on a GitHub runner (ubuntu-latest), files from jsDelivr and PyPI, base 65f3a4d, 26 December 2026, workflow `coolprop-trial`
(run 51970659437). Median of 5 (smallest to largest).

| | today, first visit | with CoolProp | today, second visit | with CoolProp |
|---|---|---|---|---|
| Engine ready, s | 15.2 (15.07–15.7) | 20.25 (20.11–20.79) | 9.23 (9.14–9.37) | 14.43 (14.35–14.46) |
| of which import of CoolProp, s | – | 4.63 | – | 4.62 |
| of which unpacking of the wheels, s | 1.55 | 2.03 | 1.5 | 1.98 |
| Memory of the engine, MiB | 270 | 320 | 220 | 270 |
| Files to download, MB (size of the files, before compression on the way) | 67.5 | 77.9 | 0 if kept | 0 if kept |

The second visit gains nothing for CoolProp: its time goes into reading the data of its fluids, not into compiling Python.
Loaded only on demand, the same 5 s and the 10.4 MB fall on the first use of each visit.

Under Node on a 4-core machine, 5 runs each: 20.1 against 26.8 s, second start 11.5 against 18.5 s, 269 against 322 MiB.

    | Step | today, first | with CoolProp, first | today, second | with CoolProp, second |
    |---|---|---|---|---|
    | total | 20096 (18947–21824) | 26832 (24978–31251) | 11469 (10098–12607) | 18521 (17616–20435) |
    | load Python runtime | 2412 (2299–2512) | 2315 (2118–2515) | 1978 (1855–2173) | 2137 (2019–2283) |
    | load numpy/scipy/pandas/pydantic | 4237 (3904–4865) | 4190 (3788–4852) | 4056 (3511–4663) | 4334 (4125–5300) |
    | install thermo/chemicals/fluids | 1664 (1575–1965) | 2219 (2023–2529) | 1608 (1509–1843) | 2244 (1977–2671) |
    | write opd_engine sources | 80 (71–91) | 81 (73–141) | 79 (71–87) | 76 (67–89) |
    | load compiled engine | 1 (1–2) | 1 (1–2) | 373 (349–441) | 374 (350–447) |
    | import engine | 7650 (7146–8101) | 7554 (7246–10821) | 1632 (1525–1832) | 1645 (1504–1819) |
    | warm-up solve | 4026 (3692–4260) | 3912 (3546–4816) | 1400 (1251–1603) | 1394 (1245–1480) |
    | memory (MiB) | 269 (269–269) | 322 (322–322) | 224 (224–224) | 269 (269–269) |
    | memory before CoolProp (MiB) | – | 187 (187–187) | – | 155 (155–155) |
    | import CoolProp | – | 6224 (6138–6514) | – | 6142 (6012–6440) |
    | first CoolProp call | – | 13 (9–17) | – | 8 (8–10) |

## Accuracy

406 published measurements from 9 articles (`points.py`: sources, and which points could be read). None is output of CoolProp or of another equation.
Mean / largest deviation in per cent. The engine is asked for what a stream shows; "heat (duty)" is the slope of the enthalpy.

| Fluids | Region | Quantity | Points | CoolProp | engine, PR | engine, PC-SAFT | engine, GERG-2008 |
|---|---|---|---|---|---|---|---|
| refrigerants | liquid below 0.9 Tc | boiling pressure | 32 | 0.20 / 0.74 | 0.47 / 1.07 | 0.35 / 1.01 | – |
| refrigerants | liquid below 0.9 Tc | boiling density | 11 | 0.02 / 0.03 | 0.02 / 0.03 | 0.02 / 0.03 | – |
| refrigerants | liquid below 0.9 Tc | density | 26 | 0.05 / 0.14 | 0.99 / 2.66 | 0.99 / 2.66 | – |
| refrigerants | liquid below 0.9 Tc | heat capacity | 38 | 0.81 / 3.94 | 4.73 / 11.97 | 4.73 / 11.97 | – |
| refrigerants | liquid below 0.9 Tc | heat (duty) | 38 | 0.81 / 3.94 | 7.31 / 13.25 | 3.78 / 6.47 | – |
| refrigerants | near-critical liquid, 0.9 to 1 Tc | boiling pressure | 11 | 0.08 / 0.21 | 0.76 / 1.16 | 0.28 / 0.58 | – |
| refrigerants | near-critical liquid, 0.9 to 1 Tc | density | 41 | 0.07 / 0.24 | 11.35 / 39.44 | 11.35 / 39.44 | – |
| refrigerants | near-critical liquid, 0.9 to 1 Tc | heat capacity | 26 | 3.19 / 7.43 | 12.59 / 22.41 | 12.59 / 22.41 | – |
| refrigerants | near-critical liquid, 0.9 to 1 Tc | heat (duty) | 26 | 3.19 / 7.43 | 16.91 / 46.56 | 10.40 / 16.89 | – |
| refrigerants | above Tc | density | 16 | 0.11 / 0.28 | 11.99 / 16.38 | 2.59 / 4.22 | – |
| refrigerants | above Tc | heat capacity | 5 | 10.04 / 24.26 | 19.59 / 22.66 | 19.32 / 34.31 | – |
| refrigerants | above Tc | heat (duty) | 5 | 10.04 / 24.26 | 19.59 / 22.66 | 19.30 / 34.28 | – |
| CO2, propane | liquid below 0.9 Tc | boiling pressure | 31 | 0.07 / 0.30 | 0.31 / 0.84 | 0.24 / 0.52 | 0.06 / 0.35 |
| CO2, propane | liquid below 0.9 Tc | boiling density | 19 | 0.01 / 0.03 | 0.01 / 0.03 | 0.01 / 0.03 | 0.04 / 0.08 |
| CO2, propane | near-critical liquid, 0.9 to 1 Tc | boiling pressure | 12 | 0.11 / 0.42 | 0.50 / 0.97 | 0.15 / 0.27 | 0.09 / 0.41 |
| CO2, propane | near-critical liquid, 0.9 to 1 Tc | boiling density | 7 | 0.14 / 0.69 | 0.37 / 1.21 | 0.39 / 1.21 | 0.19 / 0.78 |
| CO2, propane | near-critical liquid, 0.9 to 1 Tc | density | 14 | 0.14 / 0.47 | 5.99 / 14.60 | 5.99 / 14.60 | 0.32 / 0.38 |
| CO2, propane | above Tc | density | 117 | 0.19 / 1.97 | 3.30 / 13.82 | 1.25 / 7.75 | 0.20 / 2.21 |

- **Dense pure gas:** CoolProp 0.03 % for CO2 up to 160 MPa, today's GERG-2008 0.02 %, Peng–Robinson 3.8 %. No gain where GERG-2008 applies.
- **Refrigerants:** not in GERG-2008. Density of R32 above Tc: 0.11 % against 12 % (PR) and 2.6 % (PC-SAFT). Duties of R22, R143a, R125 and
  R32 with PR are 7 % off on average below 0.9 Tc and 17 % above it (up to 47 %); Lee–Kesler–Plöcker is the best method the site has for them
  (1.8 and 2.8 % on average, CoolProp 0.8 and 3.2 %).
- **On the boiling curve** the engine is as good already (0.02 % in density): the library behind it holds fits to the same reference equations.
- **Heat capacity of R125 at 5 MPa near its peak:** CoolProp is 6 % off on average and 24 % at 350 K. These measurements state 5 %.
- Independence: the articles on CO2, R134a, R32, R143a, R125 and R22 appeared after the equations in CoolProp. Those on propane (1984 to 2005)
  and on ammonia (2008) appeared before its equation (2009, 2023) and may have been fitted. (Years from the references that CoolProp prints.)
- Not checked: viscosity, conductivity, mixtures, speed of sound.

All ten methods, by fluid:

| Region | Fluid | Quantity | Points | CoolProp | PR | SRK | PRSV | TCPR | BWRS | LKP | PCSAFT | CPA | PSRK | GERG2008 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dense gas (T > Tc) | CO2 | density | 49 | 0.03 / 0.09 | 3.81 / 9.31 | 4.73 / 17.31 | 3.94 / 9.65 | 2.76 / 10.78 | 1.49 / 6.92 | 0.93 / 2.22 | 1.33 / 4.60 | 2.99 / 5.46 | 4.80 / 17.36 | 0.02 / 0.06 |
| dense gas (T > Tc) | R125 | heat (duty) | 4 | 11.52 / 24.26 | 19.79 / 22.66 | 18.83 / 21.14 | 18.05 / 19.70 | 19.43 / 22.37 | 30.44 / 37.14 | 18.38 / 40.20 | 19.88 / 34.28 | 18.83 / 21.14 | – | – |
| dense gas (T > Tc) | R125 | heat capacity | 4 | 11.52 / 24.26 | 19.79 / 22.66 | 18.83 / 21.14 | 18.05 / 19.70 | 19.43 / 22.37 | 30.43 / 37.14 | 18.38 / 40.14 | 19.90 / 34.31 | 18.83 / 21.13 | – | – |
| dense gas (T > Tc) | R143a | heat (duty) | 1 | 4.11 / 4.11 | 18.81 / 18.81 | 17.64 / 17.64 | 18.17 / 18.17 | 18.51 / 18.51 | 62.85 / 62.85 | 14.96 / 14.96 | 16.98 / 16.98 | 17.64 / 17.64 | 25.00 / 25.00 | – |
| dense gas (T > Tc) | R143a | heat capacity | 1 | 4.11 / 4.11 | 18.81 / 18.81 | 17.64 / 17.64 | 18.17 / 18.17 | 18.51 / 18.51 | 62.82 / 62.82 | 14.99 / 14.99 | 17.00 / 17.00 | 17.65 / 17.65 | 25.01 / 25.01 | – |
| dense gas (T > Tc) | R32 | density | 16 | 0.11 / 0.28 | 11.99 / 16.38 | 20.78 / 24.44 | 12.00 / 16.41 | 3.59 / 7.90 | 6.49 / 7.65 | 14.98 / 16.55 | 2.59 / 4.22 | 20.78 / 24.44 | – | – |
| dense gas (T > Tc) | propane | density | 68 | 0.31 / 1.97 | 2.94 / 13.82 | 5.98 / 21.30 | 3.19 / 13.81 | 3.41 / 15.57 | 2.05 / 27.81 | 0.74 / 6.93 | 1.20 / 7.76 | 5.98 / 21.30 | 6.56 / 21.33 | 0.33 / 2.21 |
| liquid below 0.9 Tc | CO2 | boiling density | 10 | 0.02 / 0.03 | 0.02 / 0.03 | 0.02 / 0.04 | 0.02 / 0.03 | 1.59 / 4.13 | 1.00 / 1.90 | 0.02 / 0.03 | 0.02 / 0.03 | 0.02 / 0.03 | 0.02 / 0.03 | 0.03 / 0.04 |
| liquid below 0.9 Tc | CO2 | boiling pressure | 10 | 0.03 / 0.07 | 0.63 / 0.84 | 0.56 / 0.89 | 1.63 / 1.90 | 0.51 / 0.67 | 2.37 / 2.85 | 1.51 / 1.66 | 0.15 / 0.26 | 0.12 / 0.34 | 0.41 / 0.70 | 0.03 / 0.07 |
| liquid below 0.9 Tc | R134a | boiling density | 11 | 0.02 / 0.03 | 0.02 / 0.03 | 0.02 / 0.03 | 0.02 / 0.03 | 1.20 / 1.81 | 0.61 / 1.16 | 0.02 / 0.03 | 0.02 / 0.03 | 0.02 / 0.03 | – | – |
| liquid below 0.9 Tc | R134a | boiling pressure | 18 | 0.25 / 0.74 | 0.41 / 0.91 | 1.01 / 1.60 | 0.64 / 1.00 | 0.37 / 0.69 | 1.39 / 2.60 | 0.71 / 1.07 | 0.25 / 0.67 | 1.01 / 1.60 | – | – |
| liquid below 0.9 Tc | R134a | density | 21 | 0.04 / 0.07 | 0.64 / 1.14 | 0.64 / 1.14 | 0.64 / 1.14 | 2.64 / 4.62 | 1.28 / 2.69 | 0.64 / 1.14 | 0.64 / 1.14 | 0.64 / 1.14 | – | – |
| liquid below 0.9 Tc | R143a | heat (duty) | 1 | 1.41 / 1.41 | 8.85 / 8.85 | 10.74 / 10.74 | 9.28 / 9.28 | 8.53 / 8.53 | 3.24 / 3.24 | 0.65 / 0.65 | 6.47 / 6.47 | 10.74 / 10.74 | 4.26 / 4.26 | – |
| liquid below 0.9 Tc | R143a | heat capacity | 1 | 1.41 / 1.41 | 11.97 / 11.97 | 11.97 / 11.97 | 11.97 / 11.97 | 11.97 / 11.97 | 11.97 / 11.97 | 11.97 / 11.97 | 11.97 / 11.97 | 11.97 / 11.97 | 11.97 / 11.97 | – |
| liquid below 0.9 Tc | R22 | heat (duty) | 35 | 0.63 / 1.67 | 7.00 / 13.25 | 9.91 / 16.30 | 9.48 / 15.24 | 6.88 / 12.89 | 2.08 / 4.21 | 1.81 / 2.35 | 3.70 / 6.19 | 9.91 / 16.30 | 4.44 / 11.16 | – |
| liquid below 0.9 Tc | R22 | heat capacity | 35 | 0.63 / 1.67 | 4.60 / 10.09 | 4.60 / 10.09 | 4.60 / 10.09 | 4.60 / 10.09 | 4.60 / 10.09 | 4.60 / 10.09 | 4.60 / 10.09 | 4.60 / 10.09 | 4.60 / 10.09 | – |
| liquid below 0.9 Tc | R32 | boiling pressure | 7 | 0.14 / 0.25 | 0.68 / 1.07 | 2.00 / 2.29 | 0.53 / 0.91 | 0.86 / 1.19 | 10.75 / 11.55 | 0.32 / 0.34 | 0.23 / 0.41 | 2.00 / 2.29 | – | – |
| liquid below 0.9 Tc | R32 | density | 5 | 0.11 / 0.14 | 2.47 / 2.66 | 2.47 / 2.66 | 2.47 / 2.66 | 3.94 / 5.31 | 6.97 / 8.03 | 2.47 / 2.66 | 2.47 / 2.66 | 2.47 / 2.66 | – | – |
| liquid below 0.9 Tc | R32 | heat (duty) | 2 | 3.59 / 3.94 | 11.86 / 13.17 | 14.87 / 16.12 | 10.61 / 11.98 | 11.52 / 12.78 | 2.96 / 4.23 | 1.72 / 1.95 | 3.85 / 4.74 | 14.87 / 16.12 | – | – |
| liquid below 0.9 Tc | R32 | heat capacity | 2 | 3.59 / 3.94 | 3.49 / 4.41 | 3.49 / 4.41 | 3.49 / 4.41 | 3.49 / 4.41 | 3.49 / 4.41 | 3.49 / 4.41 | 3.49 / 4.41 | 3.49 / 4.41 | – | – |
| liquid below 0.9 Tc | ammonia | boiling pressure | 7 | 0.14 / 0.18 | 0.40 / 0.72 | 1.55 / 1.94 | 0.38 / 0.67 | 0.52 / 0.81 | 9.24 / 10.20 | 0.44 / 0.63 | 0.74 / 1.01 | 1.55 / 1.94 | 0.18 / 0.33 | – |
| liquid below 0.9 Tc | propane | boiling density | 9 | 0.01 / 0.03 | 0.01 / 0.03 | 0.01 / 0.04 | 0.01 / 0.03 | 1.66 / 3.99 | 1.45 / 2.60 | 0.01 / 0.03 | 0.01 / 0.03 | 0.01 / 0.04 | 0.01 / 0.03 | 0.05 / 0.08 |
| liquid below 0.9 Tc | propane | boiling pressure | 21 | 0.09 / 0.30 | 0.16 / 0.43 | 1.01 / 1.49 | 0.55 / 0.93 | 0.19 / 0.40 | 0.83 / 1.36 | 0.90 / 1.18 | 0.28 / 0.52 | 1.01 / 1.49 | 0.16 / 0.42 | 0.08 / 0.35 |
| near-critical liquid (0.9 to 1 Tc) | CO2 | boiling density | 4 | 0.02 / 0.02 | 0.28 / 0.46 | 0.25 / 0.46 | 0.28 / 0.46 | 8.71 / 10.59 | 1.20 / 1.79 | 0.28 / 0.46 | 0.28 / 0.46 | 0.28 / 0.46 | 0.26 / 0.46 | 0.03 / 0.04 |
| near-critical liquid (0.9 to 1 Tc) | CO2 | boiling pressure | 4 | 0.01 / 0.02 | 0.14 / 0.22 | 0.82 / 0.90 | 0.47 / 0.71 | 0.15 / 0.23 | 0.44 / 0.78 | 1.13 / 1.33 | 0.07 / 0.12 | 0.38 / 0.55 | 0.61 / 0.62 | 0.02 / 0.03 |
| near-critical liquid (0.9 to 1 Tc) | R125 | heat (duty) | 7 | 6.19 / 7.43 | 15.06 / 18.24 | 15.93 / 18.32 | 15.86 / 17.98 | 14.66 / 17.82 | 14.56 / 27.17 | 3.30 / 5.10 | 11.64 / 13.64 | 15.93 / 18.32 | – | – |
| near-critical liquid (0.9 to 1 Tc) | R125 | heat capacity | 7 | 6.19 / 7.43 | 18.94 / 22.40 | 18.94 / 22.40 | 18.94 / 22.40 | 18.94 / 22.40 | 18.94 / 22.40 | 18.94 / 22.40 | 18.94 / 22.40 | 18.94 / 22.40 | – | – |
| near-critical liquid (0.9 to 1 Tc) | R134a | boiling pressure | 6 | 0.02 / 0.03 | 0.59 / 0.64 | 1.37 / 1.64 | 0.98 / 1.11 | 0.67 / 0.71 | 3.64 / 4.05 | 0.86 / 1.00 | 0.21 / 0.23 | 1.37 / 1.64 | – | – |
| near-critical liquid (0.9 to 1 Tc) | R134a | density | 13 | 0.07 / 0.17 | 12.21 / 35.76 | 12.21 / 35.76 | 12.21 / 35.76 | 3.99 / 8.18 | 1.01 / 2.39 | 12.21 / 35.76 | 12.21 / 35.76 | 12.21 / 35.76 | – | – |
| near-critical liquid (0.9 to 1 Tc) | R143a | heat (duty) | 8 | 2.04 / 4.35 | 14.46 / 20.28 | 15.18 / 19.92 | 14.46 / 19.90 | 14.04 / 19.89 | 23.29 / 54.18 | 2.82 / 8.07 | 11.38 / 16.89 | 15.18 / 19.92 | 12.52 / 20.97 | – |
| near-critical liquid (0.9 to 1 Tc) | R143a | heat capacity | 8 | 2.04 / 4.35 | 12.07 / 15.94 | 12.07 / 15.94 | 12.07 / 15.94 | 12.07 / 15.94 | 12.07 / 15.94 | 12.07 / 15.94 | 12.07 / 15.94 | 12.07 / 15.94 | 12.07 / 15.94 | – |
| near-critical liquid (0.9 to 1 Tc) | R22 | heat (duty) | 6 | 1.54 / 1.84 | 12.65 / 14.40 | 14.86 / 16.27 | 14.24 / 15.61 | 12.20 / 13.91 | 3.56 / 6.47 | 1.35 / 1.60 | 7.01 / 7.96 | 14.86 / 16.27 | 10.25 / 12.32 | – |
| near-critical liquid (0.9 to 1 Tc) | R22 | heat capacity | 6 | 1.54 / 1.84 | 11.27 / 12.89 | 11.27 / 12.89 | 11.27 / 12.89 | 11.27 / 12.89 | 11.27 / 12.89 | 11.27 / 12.89 | 11.27 / 12.89 | 11.27 / 12.89 | 11.27 / 12.89 | – |
| near-critical liquid (0.9 to 1 Tc) | R32 | boiling pressure | 4 | 0.13 / 0.19 | 0.98 / 1.16 | 1.82 / 2.20 | 0.86 / 1.02 | 1.04 / 1.23 | 12.04 / 12.33 | 0.37 / 0.49 | 0.44 / 0.58 | 1.82 / 2.20 | – | – |
| near-critical liquid (0.9 to 1 Tc) | R32 | density | 28 | 0.07 / 0.24 | 10.95 / 39.44 | 10.95 / 39.44 | 10.95 / 39.44 | 3.25 / 7.90 | 5.80 / 7.79 | 10.95 / 39.44 | 10.95 / 39.44 | 10.95 / 39.44 | – | – |
| near-critical liquid (0.9 to 1 Tc) | R32 | heat (duty) | 5 | 2.81 / 6.58 | 28.53 / 46.56 | 31.38 / 49.95 | 27.80 / 46.21 | 28.02 / 46.10 | 21.47 / 49.10 | 3.66 / 10.10 | 11.17 / 14.45 | 31.38 / 49.95 | – | – |
| near-critical liquid (0.9 to 1 Tc) | R32 | heat capacity | 5 | 2.81 / 6.58 | 6.10 / 11.23 | 6.10 / 11.23 | 6.10 / 11.23 | 6.10 / 11.23 | 6.28 / 12.12 | 6.10 / 11.23 | 6.10 / 11.23 | 6.10 / 11.23 | – | – |
| near-critical liquid (0.9 to 1 Tc) | ammonia | boiling pressure | 1 | 0.21 / 0.21 | 0.83 / 0.83 | 1.83 / 1.83 | 0.78 / 0.78 | 0.89 / 0.89 | 10.69 / 10.69 | 0.61 / 0.61 | 0.06 / 0.06 | 1.83 / 1.83 | 0.48 / 0.48 | – |
| near-critical liquid (0.9 to 1 Tc) | propane | boiling density | 3 | 0.29 / 0.69 | 0.50 / 1.21 | 0.47 / 1.21 | 0.48 / 1.21 | 9.27 / 12.99 | 1.83 / 2.71 | 0.53 / 1.21 | 0.53 / 1.21 | 0.47 / 1.21 | 0.51 / 1.21 | 0.42 / 0.78 |
| near-critical liquid (0.9 to 1 Tc) | propane | boiling pressure | 8 | 0.16 / 0.42 | 0.68 / 0.97 | 1.40 / 1.60 | 1.01 / 1.22 | 0.65 / 0.95 | 0.74 / 1.42 | 0.56 / 0.76 | 0.18 / 0.27 | 1.40 / 1.60 | 0.47 / 0.81 | 0.13 / 0.41 |
| near-critical liquid (0.9 to 1 Tc) | propane | density | 14 | 0.14 / 0.47 | 5.99 / 14.60 | 5.99 / 14.60 | 5.99 / 14.60 | 5.85 / 10.64 | 1.43 / 2.01 | 5.99 / 14.60 | 5.99 / 14.60 | 5.99 / 14.60 | 5.99 / 14.60 | 0.32 / 0.37 |
no answer: BWRS R32 boiling pressure Converged to trivial solution 1

### Found on the way: liquids above 0.95 Tc under pressure

The engine's density of a compressed liquid is that of the boiling liquid times a factor for pressure (COSTALD), and the factor is dropped above
0.95 Tc (`transport.compression`). There every method except TCPR, BWRS, GERG-2008 and IAPWS97 gives the density at the boiling point for any
pressure: R134a at 362.7 K is 9 % too light at 5 MPa and 36 % at 80 MPa, R32 at 343 K 17 % at 10 MPa, propane at 360 K 5 % at 4 MPa.
At the points from 0.9 Tc up PC-SAFT's own volume is within 2.4 % (R134a 1.5, R32 2.4, propane 1.0 %). A repair needs no CoolProp. Not begun: proposed as T1326.

## Faults of the package in the browser

- **It ends Python in some calls.** `PropsSI` for the boiling point at 1 atm of MD3M and of propylene glycol stops with "memory access out of
  bounds"; the page would have to be loaded again. Natively both calls answer. The other 1505 of 1507 calls (137 fluids, `calls.py`) agree with
  the native build to 1e-6, except carbon dioxide at 1 atm, below its triple point, and cyclopropane (8e-6).
- **`thermo` takes it into use by itself.** It asks CoolProp for the boiling points of its own list of fluids at the first solve. MD3M is one of
  them, so the site would not start.
- **Results change by installing it.** Natively, 15 of the 21 examples changed: viscosities by up to 1.5 %, and in 32 streams the viscosity
  disappears (`installed.py`). Of the engine's 7391 tests 95 fail with the package installed that pass without it, among them rate-based and
  packed columns that no longer converge for want of a viscosity (main at 65f3a4d, native Python 3.13). With
  `thermo.coolprop._has_CoolProp = False` before the first use the flash example gives today's numbers again. That is a private name of the library.

## Tests that would lose their independence

If CoolProp feeds a method, a test of that method against numbers of CoolProp only shows that the call works. Tests of the other methods keep
their worth as long as these do not use it. Taken from CoolProp (`list_tests.py`):

| File | Test | Cases |
|---|---|---|
| `test_near_critical.py` | `test_saturated_liquid_up_to_the_critical_point` | 10 |
| `test_val_equations.py` | `test_boiling_against_the_reference_equation` | 19 |
| `test_val_equations.py` | `test_translated_volumes_of_the_boiling_liquid` | 5 |
| `test_val_equations.py` | `test_bwrs_volumes_on_the_boiling_curve` | 1 |
| `test_val_equations.py` | `test_a_constant_of_its_own_serves_polar_components` | 3 |
| `test_val_equations.py` | `test_natural_gas_density_to_200_bar` | 6 |
| `test_val_equations.py` | `test_bwrs_enthalpy_of_natural_gas_to_200_bar` | 1 |
| `test_val_equations.py` | `test_dense_hydrogen_with_srk` | 1 |
| `test_val_equations.py` | `test_lkp_is_the_equation_of_lee_and_kesler` | 2 |
| `test_val_equations.py` | `test_gerg_boils_like_the_reference_equation` | 4 |
| `test_val_equations.py` | `test_gerg_with_the_ideal_gas_heat_of_the_data_bank` | 1 |
| `test_val_method_ranges.py` | `test_raoult_at_both_ends_of_the_boiling_range` | 2 |
| `test_val_method_ranges.py` | `test_vapour_pressure_equation_at_the_ends_of_its_range` | 20 |
| `test_val_method_ranges.py` | `test_boiling_temperature_at_low_and_high_pressure` | 2 |
| `test_val_method_ranges.py` | `test_slope_of_the_vapour_pressure` | 4 |
| `test_val_method_ranges.py` | `test_prsv_from_a_few_kilopascals_to_the_critical_point` | 9 |
| `test_val_method_ranges.py` | `test_density_and_enthalpy_of_dense_and_thin_fluids` | 8 |
| `test_val_method_ranges.py` | `test_a_component_from_five_constants_boils_like_benzene` | 4 |
| `test_val_method_ranges.py` | `test_a_cut_boils_like_its_substance` | 4 |
| `test_val_phase_cases.py` | `test_letdown_of_a_refrigerant` | 5 |
| `test_val_phase_cases.py` | `test_water_and_oil_boil_together` | 6 |
| `test_val_properties.py` | `test_density_and_heat_capacity_of_mixtures` | 44 |
| `test_val_properties.py` | `test_enthalpy_and_entropy_between_two_states` | 12 |
| `test_val_properties.py` | `test_methods_part_under_pressure_and_the_cubic_ones_are_right` | 1 |

24 tests, 174 cases

The same equations by another door: Wolfram ThermodynamicData evaluates the published equations that CoolProp has. The 65 densities of
`test_val_properties.py` read from it agree with CoolProp to 0.0001 % (median). So these would lose it too: `reference_fluids.py` with
`test_val_heat_streams.py`, `test_val_hydraulics.py` and `test_liquid_enthalpy.py`; the pure fluids of `test_val_properties.py` and `test_transport.py`; single
values in `test_shell_and_tube.py`, `test_val_heat_equipment.py`, `test_val_fits.py` and `test_solids_units.py`; and in the Validation Center `heating-srk`,
`heating-nrtl`, `heating-gerg` and `isentropic-compression-srk`. The measurements in `points.py` could take their place.

Many vapour pressures, liquid densities and heat capacities of the engine are fits to these equations already (`HEOS_FIT` in `property_data.py`).

## Run it again

```bash
pip install -e "engine[reference]" CoolProp==8.1.0      # in an environment of its own
python trials/coolprop/accuracy.py                       # tables; --points for each point
python trials/coolprop/list_tests.py
python trials/coolprop/installed.py > with.json          # and without CoolProp > without.json, then: installed.py without.json with.json
trials/coolprop/boot.sh                                  # Node; needs the Pyodide release and the wheels, see its head
python trials/coolprop/calls.py > calls.json && node trials/coolprop/browser_calls.mjs …   # see its head
```

`browser.mjs` runs in the workflow `coolprop-trial` when this branch is pushed.
