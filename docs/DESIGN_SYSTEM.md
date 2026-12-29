# Design system

Calm, simple, easy on the eyes. **Colour only where it means something.**
Tokens live in [`design/tokens.css`](../design/tokens.css); components must use tokens, never raw hex values.

## Principles
1. **Quiet surfaces.** Warm off-white background, white panels, soft black text. The title bar is soft black. No pure black, no pure white backgrounds, no harsh contrast.
2. **One accent.** Orange marks the primary action, the selection and the current workflow step. Never decoration.
3. **Meaningful colour only:** equipment families (symbols), stream phases (canvas lines), status dots, temperature heat-map after a run.
4. **Numbers are first-class.** Tabular, monospaced, right-aligned, units always visible.
5. **CHEMCAD habits.** Unit palette on the left, canvas in the centre, a **side panel** on the right, movable equipment windows, and case data in a panel below. The reasons are in [`UI_STUDY.md`](UI_STUDY.md).

## Colour
| Role | Token | Value |
|---|---|---|
| Background | `--opd-bg` | #FAF8F4 |
| Panel | `--opd-surface` | #FFFFFF |
| Muted panel | `--opd-surface-muted` | #F3F0EA |
| Border | `--opd-border` | #E6E1D8 |
| Text | `--opd-text` | #1F1D1A (soft black) |
| Secondary text | `--opd-text-muted` | #6B655C |
| Accent | `--opd-accent` | #D9733B (lines, icons and marks; never text) |
| Accent soft | `--opd-accent-soft` | #F8E6DA |
| Title bar | `--opd-chrome` | #2A2825 (soft black) |
| Accent behind white text (buttons) | `--opd-accent-fill` | #B85A26 |
| Warning as text | `--opd-warn-text` | #855A0D |
| Accent as small text | `--opd-accent-strong` | #A84A1C |

Status: solved `--opd-ok`, missing input `--opd-warn`, error `--opd-error`, info `--opd-info`.
Phases: vapour, liquid, mixed, solid — see tokens. Status is never colour-only: dots carry an icon/tooltip.

**Equipment families** (`--opd-eq-*`, each with shadow, body and highlight): columns blue, vessels yellow, reactors green, heat equipment copper, pumps, compressors and valves red, mixing and pipes grey, feeds orange, products light blue.

## Equipment symbols (T167)
Own SVG drawings: geometry in `web/src/flowsheet/equipment.tsx`, styles and colours in `icons.tsx`. Nothing is copied or traced from another product.

Pictures of the real equipment (`web/src/flowsheet/pictures`) come from our own 3D models in `tools/equipment-pictures`, in the family colours. Do not edit them by hand; change the model and draw it again.
- Box 64 wide and 64 high; contact columns 96 and distillation columns 112 high.
- Every unit type has several equipment subtypes. Each must be recognisable by its shape or internals, not by its label.
- Soft-black outline of 2 (accent when selected), internals 1.35 and fully opaque. Lines grow up to 1.7 times when the flowsheet is zoomed out.
- Default style: hard-edged shading from three tones per family; upright cylinders are lit from the left, lying ones from above. The user can choose another style and other colours.
- Subtypes keep each port on the same side and at the same height. Unused ports are not drawn as pipes.
- Unit ids sit in a rounded tag with the status dot, stream numbers in a square one.

## Typography
All fonts are free (SIL Open Font License) and self-hosted. Languages with another script add Noto Sans for that script behind these fonts.
- **Geist** — UI text, labels, buttons. Base 14 px, line height 1.5.
- **Geist Mono** — numbers in tables and inputs (`font-variant-numeric: tabular-nums`).
- **Source Serif 4** — page titles and empty-state headings only; gives a calm, editorial feel.

Scale: 12 / 13 / 14 / 16 / 20 / 26 px. Weights: 400, 500, 600.

## Spacing, shape, depth
4 px grid (4, 8, 12, 16, 24, 32). Radius 6 / 10 / 14 px. One soft shadow for floating elements; panels use borders, not shadows.

## Layout
Wide windows (from 1080 px), T170:
```
├ title strip (36, soft black): logo · save, undo, redo · process name · unit set · language ──┤
├ ribbon tabs (30, soft black): File │ Home │ View │ the selected unit or stream ──────────────┤
├ ribbon (58): Run, Next input │ the tools of the tab ─────────────────────────────────────────┤
├ explorer ──────┬──────────── canvas ───────────────┬ units │ properties (336) ───────────────┤
│ tree of the    │ units, streams, values, title block│ palette, or inputs and results of      │
│ case, ticked   ├────────────────────────────────────┤ the selected unit or stream            │
│ when complete  │ Streams │ Unit results │ Messages  │                                        │
│ ── views ──    │ │ Diagnostics                      │                                        │
├────────────────┴ status bar (28): engine · run state · missing inputs · size · method ───────┤
```
- Canvas first (T104, D044): the app opens on the flowsheet. The views are at the foot of the explorer, which is there in every view; hidden, it leaves a strip of icons.
- The ribbon tab of the selected unit or stream appears with the selection but does not open by itself.
- **Run** keeps the flowsheet open and shows the results in the bottom panel (T161); in an assignment it opens Results, where the answers are checked.
- Double click opens the settings window, right click a menu (T169). Both follow the soft-black header and orange accent. The window never blocks the flowsheet and applies changes at once.
- The feed window (T1552) opens directly to one table. Row headers name each input, compact unit selectors sit beside quantities, and calculated values use muted grey. The component search occupies the last row. The table scrolls within the window on a phone.
- Equipment windows (T1553) open on **Inputs**. Put solve specifications first, below the drawing with its streams (`flowsheet/window/`, D1005), and the main results in muted grey below them. The line at the bottom names what is missing, with a sign beside the colour. Give each mutually exclusive specification its own field. Use a full-width row for compound controls, such as reaction and performance data. All results and profiles are the second section; optional sizing, cost, tag, hints and drawing the third. No window has more than three.
- Phones (below 640 px wide, or on their side below 480 px high; T172): one top bar (file, name and state, undo, run, More), the
  views at the foot, and the drawing tools above them. A selected unit or stream replaces those tools with its own: settings,
  results, delete, menu. Settings fill the screen; what the ribbon holds is in More. Limits: `usePhone` and `studio.css`.
- Touch screens of any size get targets of about 40 px, and ports with a larger area than they show.
- Narrow windows: the views join the ribbon tabs, and the explorer and the right pane open over the drawing, one at a time.
- The arrangement of the panels is remembered per browser, not in the process file.

## Components (shadcn/ui, themed with tokens)
Button (primary = accent, secondary = outline, ghost), Input with unit suffix, Select, Tabs, Table (sticky header, zebra off), Badge, Status dot, Tooltip, Toast, Side panel, Command palette (search units/components).

## Messages
Plain language, say **where** and **what**: "Flash F-101: outlet pressure is missing." not "Convergence failed". Each message links to the unit/stream it refers to.

## Language
English default, Turkish second. No hard-coded strings; keys in `web/locales/{en,tr}.json`. Numbers formatted by locale (decimal comma in Turkish).

## Accessibility
WCAG AA contrast for text, visible focus ring (`--opd-focus`), full keyboard use of the canvas palette and side panel.
