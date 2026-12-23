# Design system

Calm, simple, easy on the eyes. **Colour only where it means something.**
Tokens live in [`design/tokens.css`](../design/tokens.css); components must use tokens, never raw hex values.

## Principles
1. **Quiet surfaces.** Warm off-white background, white panels, soft black text. The title bar is soft black. No pure black, no pure white backgrounds, no harsh contrast.
2. **One accent.** Orange marks the primary action, the selection and the current workflow step. Never decoration.
3. **Meaningful colour only:** equipment families (symbols), stream phases (canvas lines), status dots, temperature heat-map after a run.
4. **Numbers are first-class.** Tabular, monospaced, right-aligned, units always visible.
5. **CHEMCAD habits.** Unit palette on the left, canvas in the centre, settings and results in a **side panel** on the right (no pop-up windows), case data in a panel below. The reasons are in [`UI_STUDY.md`](UI_STUDY.md).

## Colour
| Role | Token | Value |
|---|---|---|
| Background | `--opd-bg` | #FAF8F4 |
| Panel | `--opd-surface` | #FFFFFF |
| Muted panel | `--opd-surface-muted` | #F3F0EA |
| Border | `--opd-border` | #E6E1D8 |
| Text | `--opd-text` | #1F1D1A (soft black) |
| Secondary text | `--opd-text-muted` | #6B655C |
| Accent | `--opd-accent` | #D9733B |
| Accent soft | `--opd-accent-soft` | #F8E6DA |
| Title bar | `--opd-chrome` | #2A2825 (soft black) |
| Accent as small text | `--opd-accent-strong` | #A84A1C |

Status: solved `--opd-ok`, missing input `--opd-warn`, error `--opd-error`, info `--opd-info`.
Phases: vapour, liquid, mixed, solid — see tokens. Status is never colour-only: dots carry an icon/tooltip.

**Equipment families** (`--opd-eq-*`, each with shadow, body and highlight): columns blue, vessels yellow, reactors green, heat equipment copper, pumps, compressors and valves red, mixing and pipes grey, feeds orange, products light blue.

## Equipment symbols (T167)
Own SVG drawings: geometry in `web/src/flowsheet/equipment.tsx`, styles and colours in `icons.tsx`. Nothing is copied or traced from another product.
- Box 64 wide and 64 high; contact columns 96 and distillation columns 112 high.
- Every unit type has several equipment subtypes. Each must be recognisable by its shape or internals, not by its label.
- Soft-black outline of 2 (accent when selected), internals 1.35 and fully opaque. Lines grow up to 1.7 times when the flowsheet is zoomed out.
- Default style: hard-edged shading from three tones per family; upright cylinders are lit from the left, lying ones from above. The user can choose another style and other colours.
- Subtypes keep each port on the same side and at the same height. Unused ports are not drawn as pipes.
- Unit ids sit in a rounded tag with the status dot, stream numbers in a square one.

## Typography
All fonts are free (SIL Open Font License) and self-hosted.
- **Geist** — UI text, labels, buttons. Base 14 px, line height 1.5.
- **Geist Mono** — numbers in tables and inputs (`font-variant-numeric: tabular-nums`).
- **Source Serif 4** — page titles and empty-state headings only; gives a calm, editorial feel.

Scale: 12 / 13 / 14 / 16 / 20 / 26 px. Weights: 400, 500, 600.

## Spacing, shape, depth
4 px grid (4, 8, 12, 16, 24, 32). Radius 6 / 10 / 14 px. One soft shadow for floating elements; panels use borders, not shadows.

## Layout
```
┌──── title bar (40, soft black): logo · File · process name · Flowsheet · Components · Thermo · Results · unit set · language ────┐
├──── command bar (60): Solve (Run, Next input) · Show on flowsheet · Report ──────────────────────────────────────────────────────┤
├ left panel (248) ┬──────────── canvas ───────────────┬──────── side panel (336) ─────────┤
│ Units │ Explorer │ units, streams, values, title block│ Inputs │ Results                   │
│                  ├───────────────────────────────────┤ of the selected unit or stream    │
│                  │ Streams │ Unit results │ Messages  │                                   │
├──────────────────┴── status bar (26): engine · run state · missing inputs · size · method ┤
```
Canvas first (T104, D044): the app opens on the flowsheet canvas. The views are in the title bar. **Run** keeps the flowsheet open and shows the results in the bottom panel (T161); in an assignment it opens Results, where the answers are checked. The arrangement of the panels is remembered per browser, not in the process file.

## Components (shadcn/ui, themed with tokens)
Button (primary = accent, secondary = outline, ghost), Input with unit suffix, Select, Tabs, Table (sticky header, zebra off), Badge, Status dot, Tooltip, Toast, Side panel, Command palette (search units/components).

## Messages
Plain language, say **where** and **what**: "Flash F-101: outlet pressure is missing." not "Convergence failed". Each message links to the unit/stream it refers to.

## Language
English default, Turkish second. No hard-coded strings; keys in `web/locales/{en,tr}.json`. Numbers formatted by locale (decimal comma in Turkish).

## Accessibility
WCAG AA contrast for text, visible focus ring (`--opd-focus`), full keyboard use of the canvas palette and side panel.
