# User guide

Open Process Design runs in your browser: https://open-processdesign.github.io/simulator/
Results are for education and preliminary design. Verify them before use.

## 1. Components
Search by name, formula or CAS number and add the components of your process. The table shows molar mass and normal boiling point.

**Not in the database?** *Add your own component* takes the constants you know, or builds the molecule from Joback groups, and shows every value the engine will use with its source.

## 2. Thermodynamics
Choose a property method:
- **Ideal (Raoult)** — low pressure, similar molecules.
- **Peng–Robinson / SRK** — hydrocarbons and gases, also at high pressure.
- **NRTL** — polar, non-ideal liquids at low pressure (alcohol–water).
- **Wilson** — polar liquids that mix completely (alcohol–water, acetone–chloroform); it cannot describe two liquid phases.
- **UNIQUAC** — like NRTL, with molecular size and surface (r, q) from UNIFAC groups and two parameters per pair.
- **CPA** — SRK with hydrogen bonds: water, alcohols, glycols and acids with hydrocarbons and gases, also at high pressure, including the mutual solubility of water and hydrocarbons.
- **PC-SAFT** — chain molecules with bonds and dipoles; 914 components have parameters. Good liquid densities. It underestimates hydrocarbons dissolved in water and leaves acetic acid without dimers in the vapour; use CPA there. Both take longer than the cubic equations.

**Suggested method.** Above the list, the app suggests a method from your components and pressures, with the reason and any warnings (e.g. electrolytes, water with hydrocarbons, missing binary parameters). Rules of thumb: hydrocarbons and light gases → Peng–Robinson; polar liquids such as alcohol–water at low pressure → NRTL; polar components together with light gases (H₂, CO, CO₂) → Peng–Robinson. It never changes your choice; press *Use …* to apply it.

The table shows the binary parameters and where they come from (database, your value, or missing → neutral value). You can type your own value; "use database value" undoes it.

**Dissolved gases.** With NRTL or Wilson, tick the gases that only dissolve in the liquid; they then follow Henry's law. Constants in water come from the database.

## 3. Flowsheet
- Drag units from the palette (or click them). Connect an **outlet (right)** to an **inlet (left)** to make a stream.
- Click a unit to set it up under **Properties** on the right; click an empty spot to get the unit palette back. **Double click** a unit or stream to open its settings in a window; it opens on the settings only that equipment has. **Right click** a unit, a stream or the empty flowsheet for a menu: settings, results, equipment type, add a unit, copy, duplicate, delete.
- In the properties, **How to specify it** at the top says which inputs define the unit; unfold it for typical values, common mistakes and textbook sources. Click a feed to enter temperature (or vapour fraction), pressure, flow and composition.
- The small arrow on a palette tile lists the equipment types of a unit (for example centrifugal, gear or piston pump). **Equipment drawing** in the side panel changes the type or the colour of a placed unit. **Symbols** on the **View** tab sets the drawing style and the colours of all equipment. These choices change the drawing only, not the calculation.
- Status dot: grey = not checked yet, hollow green = inputs complete, amber = something missing, red = error, filled green = solved.
- Delete or Backspace removes the selected unit or stream.

**Several processes.** Files, examples and share links open in a tab of their own above the drawing. Each tab keeps its undo history and results while the app is open; copied units can be pasted into another tab. The book symbol opens the example library. Open processes are kept in this browser and come back after a reload, without their results; save a file for a permanent copy.

**Design goals.** An empty canvas offers ready design goals (binary distillation, HDA, cumene, DME). *Open* loads a checked example; with nothing selected, the side panel then shows the goal, its key specifications (current values) and what to check after Run.

## 4. Run
**Next input** in the command bar takes you to the next missing input; the **Messages** tab under the flowsheet lists all of them. Press **Run**: the flowsheet stays open and the results appear in the panel below it. Choose on the **View** tab, under *Show on flowsheet*, which values are written beside the streams.

## 5. Results
- The list on the left holds the sections: summary, stream table, unit results, profiles, balance check, calculation steps, studies, heat integration, project economics and assignment. A section without content for this run is left out.
- **Summary** shows whether the run was solved, total feed, heat added and removed, work, the balance errors, all feeds and products, and the messages. Click a stream or message to jump to it on the canvas.
- Below the composition, the stream table lists mass flow, volumetric flow, density, enthalpy, entropy, heat capacity, viscosity and mass fractions. Enthalpy and entropy use the property method's own reference state, so compare differences, not absolute values. A dash means the property is not available, for example the viscosity of a two-phase stream.
- **Balance check** shows mass, component and energy balances for the whole flowsheet and for each unit. Errors should be close to zero; a warning appears when a balance does not close.
- Columns and plug-flow reactors also show profiles (charts and a table).
- **Calculation steps** walk through how the engine solved a unit, step by step: the equation, the numbers it used and the result, with textbook sources. For a flash you see the K-values and the Rachford–Rice iterations. Available for flash, heater/cooler, mixer and splitter (reference engine).
- **CSV** in the command bar saves the results for Excel.
- **PDF** opens the print dialog with a report (process, property method, engine and version, flowsheet drawing, stream table, unit results, messages); choose *Save as PDF*. **Word** downloads the same report as a `.docx` file to edit for a lab or design report. Both use the current language and unit set.

### Assignments (instructor mode)

**Try it:** download the [flash drum classroom assignment](assignments/flash-drum.opd.json), open it with **File → Open…**, and enter the requested drum temperature. Results checks the vapour flow and benzene mole fraction.
- **Instructors:** solve the process, then open **Assignment** in Results. Tick the inputs students must find (they are left empty in the student file; every other input is locked), tick the results to check, set a tolerance (default 2 %) and save the assignment file or copy its link. Keep your own file: the assignment file holds no expected values.
- **Students:** an assignment shows its title and instructions under the top bar. Only the open inputs can be changed. After Run, Results lists each checked result as *within tolerance* or *not within tolerance*, never the expected value.
- The answers are hidden from someone reading the file (only a salted hash is stored), but this is not a secure exam tool.

## 6. Analysis
Calculations beside the flowsheet. Pick a tool on the left, fill in the form and press **Calculate**. Every answer has its numbers under **Table and CSV**.
- **Mixture:** phase diagrams of a pair, comparison of property models (diagrams, azeotropes, or the whole flowsheet with its streams and duties), phase envelope, residue curves, liquid–liquid triangle with extraction stages, fitting binary parameters to measured VLE data, and petroleum cuts from an ASTM D86 or TBP curve, which can be added to the flowsheet with the feed composition.
- **Equipment:** McCabe–Thiele, tray and packing hydraulics (both need a solved column; the packed height comes from your HETP or from mass transfer), evaporators, relief valves (flow or fire), storage tanks and pipe lines. The pipe line takes a solved stream, a steel size and schedule (ASME B36.10M/B36.19M) or an inside diameter, a pipe material and condition for the roughness, the rise and the fittings (2-K or 3-K tables). It gives the friction, fitting and static parts of the pressure drop, the outlet state, the flow regime of a two-phase flow and the erosional velocity. The *Pipe* unit of the flowsheet now also takes gas and two-phase flow and an optional rise; fittings can be added in the file as `options.fittings`. The pump and system curve tool takes your pump curve (flow, head and, if you have them, efficiency and NPSH required), the static head, the vessel pressures and the discharge pipe, and finds the operating point with shaft power and the NPSH margin; a speed ratio scales the curve by the affinity laws. The pipe network tool solves the flows and pressures of a network of liquid pipes from rows of nodes (elevation, fixed pressure or flow leaving) and pipes; the economic pipe diameter tool compares the yearly cost of pumping energy and pipe capital over every size of a schedule, with your own prices.
- **Equipment:** McCabe–Thiele, tray and packing hydraulics (both need a solved column; the packed height comes from your HETP or from mass transfer; trays also show their layout: areas, weir and downcomer width, number and pitch of holes, downcomer residence time), evaporators, relief valves (flow or fire), storage tanks and pipe lines. The pipe line takes a solved stream, a steel size and schedule (ASME B36.10M/B36.19M) or an inside diameter, a pipe material and condition for the roughness, the rise and the fittings (2-K or 3-K tables). It gives the friction, fitting and static parts of the pressure drop, the outlet state, the flow regime of a two-phase flow and the erosional velocity. The *Pipe* unit of the flowsheet now also takes gas and two-phase flow and an optional rise; fittings can be added in the file as `options.fittings`. The pump and system curve tool takes your pump curve (flow, head and, if you have them, efficiency and NPSH required), the static head, the vessel pressures and the discharge pipe, and finds the operating point with shaft power and the NPSH margin; a speed ratio scales the curve by the affinity laws.
- **Rate-based column:** takes a solved rigorous column with one feed, replaces its ideal stages by a random packing and calculates the products from mass transfer. Enter the packed heights or leave them empty to use the ones that match the ideal stages. Real packings often need about twice the calculated height.
- **Plate heat exchanger:** takes a solved two-stream exchanger without phase change and finds the number of chevron plates that transfers its duty while keeping both pressure drops under your limit, or rates a number of plates you give. Plate size, pressing depth, chevron angle, ports and fouling can be changed; the answer shows the area, U, over-design and the velocity, Reynolds number, film coefficient and pressure drop of each side.
- **Cooling tower:** needs no flowsheet. From the circulating water, its hot and cold temperatures and the air's wet and dry bulb it gives the air flow (as a multiple of the least air or from your L/G), the Merkel number of the fill, evaporation, drift, blowdown for your cycles of concentration and the make-up water, with the air enthalpy against the saturation curve.
- **Pressure vessel:** needs no flowsheet. From the inside diameter, length, design pressure and the allowable stress of your material it gives the shell and head plate thickness by ASME VIII Division 1 (with corrosion allowance and joint efficiency), the allowed working pressure, the hydrostatic test pressure, the empty mass and the volume. It is a preliminary size that a qualified engineer must review.
- **Batch:** batch reactor and simple batch distillation.
- **Studies:** sensitivity, design targets, formulas and optimisation. They are saved in the flowsheet and calculated with every run. Run the flowsheet once first; its results can then be chosen. **Compare processes** puts the open process beside another tab or a file: the inputs that differ, and both solutions. **Version history** keeps a version of the process with every converged run and whenever you ask; you can compare it with the present state, open it in a tab or restore it. Versions stay in your browser.
- **Uncertainty:** draws inputs from their uncertain ranges, solves the flowsheet for every sample and shows the spread of the results and which input matters. Your flowsheet is not changed.
- **Air cooler and fired heater:** choose a heater of the solved flowsheet. The air cooler gives the finned-tube area, air flow and fan power; the fired heater gives fuel, air, efficiency, flame temperature and CO₂.
- **Membrane and adsorption column:** choose a gas stream. The membrane needs a permeance for every component and gives the area, permeate and retentate; the adsorption column needs a Langmuir isotherm and a mass transfer coefficient and gives the breakthrough curve and time.
- **Solids:** a crystalliser (yield and crystal size), a filter (area or time), a batch dryer (drying time) and a cyclone (size, efficiency, pressure drop). Only the cyclone needs a solved gas stream; the others work with the numbers that you type.
- **Electrolyte solution:** salts, acids and bases in water. Gives pH, activity coefficients, boiling and freezing point and density, the solubility over temperature, and the solids that come out on cooling or evaporation. The flowsheet is not used.
- **PID control loop:** describe a process by its gain, time constants and dead time, pick a tuning rule or type your own values, and read the stability margins and the response to a setpoint or load step.
- **Dynamic flowsheet:** put vessels into streams, change an input at a chosen time and see how the results move; PI controllers can hold a result. The units themselves respond at once. A change can ramp over a time instead of stepping, so start-up and shut-down are a list of ramps. Under *Sensor, actuator, feedforward, cascade, split range* a controller can get a sensor lag and dead time, an actuator lag and rate limit, a feedforward from a measured result, an outer loop that moves its setpoint (cascade), or a second input for split-range control. The answer lists the largest change, the integral of the absolute error, the overshoot and the settling time of every result, and **Export CSV** saves all curves.
- **Utilities and cost:** steam, cooling and electricity for every duty with yearly cost and CO₂, and the cost of the equipment. A button copies the totals to the project economics in Results. **Cash flow by year** follows construction, start-up, operation and closing, with the net present value. **Carbon footprint** adds what you enter for the feeds, the utilities and burned or vented outlets, per kilogram of product.
- **Safety:** the HAZOP worksheet opens the usual deviations of each unit and stream; you write the causes, consequences, safeguards, actions and the review. The risk matrix below it starts from an example; replace its labels, size and classes with those of your organisation. Limits and alarms compares the design limits and alarm settings you enter with the last run. The safety report shows what is still open and prints the record; a button in the relief valve and tank tools adds that sizing. The record is saved in the flowsheet file and does not change the results. It checks what was entered; it does not assess the hazards.

- **Utilities and cost:** steam, cooling and electricity for every duty with yearly cost and CO₂, and the cost of the equipment. A button copies the totals to the project economics in Results. **Cash flow by year** follows construction, start-up, operation and closing, with the net present value. Turn on **Taxes, depreciation and loan** for the after-tax cash flows of the project and of its equity: tax rate, how losses are used, straight-line, declining-balance, sum-of-the-years'-digits or MACRS depreciation, and a loan drawn during construction. Turn on **Minimum selling price** for the price of the product that gives a target rate of return, before tax, after tax or on the equity. **Carbon footprint** adds what you enter for the feeds, the utilities and burned or vented outlets, per kilogram of product.
- **Utilities and cost:** steam, cooling and electricity for every duty with yearly cost and CO₂, and the cost of the equipment. A button copies the totals to the project economics in Results. **Cash flow by year** follows construction, start-up, operation and closing, with the net present value. **Carbon footprint** adds what you enter for the feeds, the utilities and burned or vented outlets, per kilogram of product. **Exergy analysis** gives the physical and chemical exergy of every stream and the exergy balance of every unit against moist air at 25 °C: what comes in, the products, the losses, what each unit destroys and the exergy efficiency. Mark outlets that are thrown away as losses; heat crosses the boundary at the temperature of its utility unless you enter one.
- **Green metrics:** mark each outlet as product, waste or recycled to get the E-factor (with and without water), the process mass intensity and the atom economy of every reaction. Pick a product component to count only it as product; the rest of a product stream is then waste.
- **Reliability:** the solution check shows which inputs of each unit are missing or given twice, and how a recycle loop approaches its solution, with a hint when it does not. It can try the loop with Wegstein (the default), direct substitution, Broyden or Newton. Data quality lists which numbers are measured, entered, estimated or missing, and which are used outside the temperature range of their data. The Validation Center solves published cases (measurements, CHEMCAD, textbooks, steam tables) in your browser and shows the error of every value. Known gaps are explained.
- **Learn:** short lessons: predict, check, compare.

## Units and language
Top right: unit set (SI, Metric, English) and language (English, Türkçe). Files are always stored in SI.

## Tour
On your first visit, a short tour offers to walk you through a flash-drum example: flowsheet, components, property method, Run and results. **File → Take the tour** starts it again.

## Files
**File → Save as file** keeps your process as `.opd.json`; **File → Open…** loads it again. **File → Examples** has ready-made processes. Your last process is also kept in this browser.

**File → Share by link…** puts the whole process into a link, with no account and nothing uploaded. Choose *Read-only* (the receiver can look and run it) or *Editable copy*. Results are not in the link; the receiver presses Run. Opening a read-only link keeps your own draft; **Make an editable copy** lets you change the shared process in its tab. Very large processes make long links: send the file instead.

## Units available
Feed, product, mixer, splitter, flash, heater/cooler, heat exchanger, valve, pump, compressor, component splitter, conversion reactor, yield reactor, CSTR, PFR, equilibrium reactor, shortcut column (FUG), distillation column (rigorous). Recycle loops are solved automatically.

**Feeds in mass.** Under *Composition* choose *Mass* to type mass fractions and a mass flow. The file keeps moles.

**Component splitter and yield reactor.** The splitter takes the fraction of each component that leaves at the top; the yield reactor takes kg of each component per kg of feed. Both close the balances but do not check that the separation or reaction is possible.

**More rate laws.** In a CSTR or PFR, open *Reversible, catalyst and adsorption terms* below a reaction for partial pressures, rates per kg of catalyst, reverse reactions, equilibrium and Langmuir–Hinshelwood adsorption.

**Equilibrium reactor.** Choose the reacting phase (gas or liquid). K comes from formation data, or from your own correlation ln K = a + b/T + c·ln T (e.g. from a paper). In the liquid phase, activities are x·γ against the pure liquid; use NRTL or UNIQUAC for polar mixtures. Example: *MTBE synthesis*.

**Shell-and-tube geometry.** In the heat exchanger's side panel, switch on *Shell-and-tube geometry* and enter tubes, passes, pitch, shell diameter, baffle spacing and fouling. Kern's method gives the film coefficients, U, area and both pressure drops (applied to the outlets unless you give them). Leave the thermal specification empty to rate the exchanger; give an outlet temperature or duty to see the over-design. Example: *Toluene cooler*.

**Flow direction.** An exchanger is counter-current unless you choose *Co-current* in its settings. Co-current needs one tube pass, and the cold outlet cannot get hotter than the hot outlet.

**Heat exchanger zones.** The exchanger splits its duty into zones (default 10, side panel → *Zone analysis*) and adds a zone boundary at every bubble or dew point inside it. UA is the sum over the zones, the *minimum approach* is the internal pinch, and the Results page draws the T–Q heat curves. A temperature cross inside the exchanger is reported even when both ends look fine. Example: *Steam-heated vaporizer*.

**Shortcut column: condenser and pressure drop.** *Column pressure* is the top pressure; *Column pressure drop* puts the bottoms at the top pressure + ΔP (e.g. 2.0 bar top, 0.1 bar drop → bottoms at 2.1 bar). If the distillate carries dissolved light gases (H₂, CH₄), it has no bubble point at low pressure and the engine asks for a *Condenser temperature*: the distillate then leaves at that temperature, partly as vapour; connect it to a flash at the same temperature to split off-gas and liquid product. Example: *HDA benzene plant — CHEMCAD-validated case* (column 15, condenser at 50 °C).

**Rigorous column pumparound.** Connect **Liquid side draw** to a heater/cooler and return its outlet to **Feed 2** or **Feed 3**. Set the draw stage and molar rate, the return feed stage, and a negative cooler duty or a lower cooler outlet temperature. Stages are counted from the condenser. The recycle solver closes the loop automatically.

**Isothermal absorber and gas stripper.** Connect the liquid feed at the top and the vapour feed at the bottom. Enter the stage count and common temperature. The column uses the lower feed pressure unless you specify a pressure. The result shows a gas product, a liquid product, stage flow profiles and the net heat duty to maintain that temperature.
