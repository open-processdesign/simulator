# How process simulators lay out their workspace

Study for the workspace redesign (T160, December 2026). Goal: the app should feel familiar to someone who has used a commercial simulator, in our own design system and with our own artwork.
**What we take is layout patterns only.** No icons, logos, colours or wording are copied.

"Read" below means the cited page says so. "From general knowledge" marks what the pages we could open did not cover.

## What the programs do
| Program | Workspace | On the flowsheet | Status and results |
|---|---|---|---|
| **CHEMCAD 6** [1] | Explorer tree on the left, unit palette with search on the right, messages pane along the bottom (*Errors and Warnings*, *Run Trace*, *Notes*); panes resize and pin | Data boxes for streams, units and temperature/pressure can be placed on the drawing [1, 2]; grid and snap in the View menu | Errors and run trace stay visible under the flowsheet |
| **Aspen Plus** [3, 4] | Ribbon with contextual tabs, navigation tree on the left, tabbed workspace, model palette with tabs along the bottom, status bar with zoom | Stream temperature, pressure and other values are switched on from the *Modify* tab [5] | *Next* goes to the next missing input; tree symbols say complete, incomplete, results, warnings or out of date; a control panel shows convergence |
| **Aspen HYSYS** [6] | Flowsheet with a floating object palette; a separate *Workbook* window | Stream colour says known or not fully known; a unit has a coloured outline until it is defined; hovering shows a summary | Workbook tabs: material streams, compositions, energy streams, unit operations. Each property window has a status bar: red, yellow, green |
| **DWSIM** [7] | Menu bar on top, log panel along the bottom | Object palette and property tables on the flowsheet (from general knowledge) | Log panel |
| **ProMax** [8] | Runs inside Microsoft Visio, with unit shapes in stencils | Stream names can be dragged; tooltips have configurable content | Reports built from selected streams and blocks |

## Patterns they share, and where we stand
| Pattern | Our app today | Task |
|---|---|---|
| One command bar with grouped tools, visible in every view | Run and four links in the top bar; no canvas tools | T161 |
| Status bar: engine, run state, what is missing | Engine text at the top, a disclaimer at the bottom | T161 |
| Running keeps you on the flowsheet | Run jumps to another page and hides the flowsheet | T161 |
| *Next* missing input | A collapsed list | T161 |
| Compact, searchable palette | One long list; half of it is below the fold | T162 |
| Tree of everything in the case, with status | None | T162 |
| Bottom pane with tabs: streams, units, messages | Stream table only, takes 38 % of the height, cannot be closed | T163 |
| Stream numbers in a tag, with T, P and flow beside them | Small plain text, no values | T164 |
| Title block and legend on the drawing | None; line colours are unexplained | T164 |
| Unit window with inputs and results together | Inputs only; results are on another page | T165 |
| Results grouped in sections | One long page, messages first | T166 |
| Equipment drawings that look like the equipment | Small line symbols | T167, T168 |

## Second pass: menus, double click and where things sit (T169, T170)
Read in the same sources and in [9]. CHEMCAD facts are for version 6; nothing readable was found on version 7.

| Pattern | CHEMCAD 6 | Aspen Plus | Ours |
|---|---|---|---|
| Commands | Menus and toolbars | File button, quick access, ribbon tabs, contextual tabs while the flowsheet is active | Quick access, File, Home, View, a tab for the selected unit or stream |
| Tree of the case | Explorer on the left | Navigation pane on the left with completion marks | Explorer on the left in every view, with completion marks |
| Switch of views | From the explorer | Environment buttons at the lower left | Views at the foot of the explorer |
| Units | Palette on the right, groups, search, right click for a variant | Model palette along the bottom | Palette on the right; gives way to the properties of a selected unit |
| Double click | Feed: temperature, pressure, flow. Unit: its specification dialog. Product: its properties | Input form with tabs | Settings window with tabs, open on what is special to the equipment |
| Right click on a unit | Delete | Cut, copy, paste, rotate and change icon, rename, open form | Settings, results, equipment type and colour, add unit, copy, duplicate, delete |
| Right click on a stream | Reroute | Similar | Settings, results, insert a unit, delete |

## Kept different on purpose
- The settings window does not block the flowsheet and has no OK button: changes apply at once and can be undone.
- Few commands. The command bar holds only what a student uses in a normal case; everything else stays in the panels.
- Status is never colour-only.

## Sources
Opened on 23 December 2026.
1. [CHEMCAD 6 User Guide](https://people.utm.my/zakiyamani/wp-content/blogs.dir/865/files/2014/12/CHEMCAD_6_User_Guide_-_online.pdf) (partly read)
2. [CHEMCAD product page](https://www.datacor.com/products/chemcad)
3. [Aspen Plus user interface, University of Trieste](https://moodle2.units.it/pluginfile.php/390008/mod_resource/content/1/2020_05-PS-UserInterface.pdf)
4. [Aspen Plus 10 User Guide, vol. 1](https://user.eng.umd.edu/~nsw/chbe446/AspenPlusV10UserGuide1.pdf) (partly read)
5. [Aspen Plus lecture 13, Seoul National University](https://ocw.snu.ac.kr/sites/default/files/NOTE/Lecture13.pdf)
6. [HYSYS manual, UC Santa Barbara](https://sites.chemengr.ucsb.edu/~ceweb/courses/che184a/pdfs/HYSYS%20MANUAL.pdf) (partly read)
7. [DWSIM cross-platform help: interface](https://dwsim.org/docs/crossplatform/help/gui.htm)
8. [ProMax FAQ](https://bre.com/Support-ProMax-FAQ.aspx)
9. [CHEMCAD heat exchanger tutorial, FAMU-FSU](https://web1.eng.famu.fsu.edu/~palanki/design/chemcad/heat_exchanger.doc)
