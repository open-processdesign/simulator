# T1511 four-component reference audit

Status: not validated. No source below supplies a matched finite-stage case
for all five simple sequences with enough inputs to reproduce its ranking.
No reference values were compared with engine output. See D977 for the
comparison basis and the numerical acceptance limits.

| Original opened | Available in the original | Missing for T1511 |
| --- | --- | --- |
| [Méndez-Valencia et al. (2008), Fig. 1 and Tables 2–8](https://hrcak.srce.hr/file/42370) | Five simple trains, Aspen Plus 11.1 and Chao–Seader, feed components and rates, product purity targets, 98% **column key** recovery for shortcut sizing, and aggregate reboiler duty and TAC for the cases shown. Table 4 gives the direct M1 train's stages, feed stages, rates, reflux and top pressures. | Fresh feed thermal state and unambiguous rate and identity for M1, Aspen property and stage conventions, intercolumn feed conditioning, product recoveries on a common fresh-feed basis, and corresponding column designs for the other four trains. Table 5 is a side-stream case. Individual column duties are absent from the conventional comparison. |
| [Ghadrdan, Halvorsen and Skogestad (2011), Fig. 1, Tables 1–2](https://skoge.folk.ntnu.no/publications/2011/ghadrdan_cherd/ghadran-final.pdf) | Equimolar methanol, ethanol, 1-propanol and 1-butanol. Table 1 gives Underwood minimum boilup per fresh feed for the five simple trains at 95% recovery. Table 2 gives a saturated-liquid feed, product results and duty for the rigorous Kaibel case. | The simple trains have no corresponding finite-stage designs, column feed states, reflux, rigorous property and pressure basis, matched final product purities, or rigorous duties. The Kaibel results cannot fill these gaps. |
| [Guzmán-Martínez et al. (2026), Fig. 1 and Tables 1–3](https://psecommunity.org/wp-content/plugins/wpor/includes/file/2606/LAPSE-2026.0444-1v1.pdf#page=10) | A rigorous direct Aspen train and a double dividing-wall design. The paper gives the saturated-liquid feed, Chao–Seader, target recovery, pressure drop and the condenser-temperature basis for estimating pressure. Table 3 gives aggregate direct-train duties and total stages. | Direct-train per-column stages and feed stages, pressures, active specification values and full stream results. Tables 1–2 give manipulated variables for the dividing-wall designs. The other four simple trains are outside the comparison. |

The 2008 paper's prose states 45.5 kmol/h for all feeds, while Table 4
lists 100 kmol/h for M1 and the Table 2 component entries sum to 100 kmol/h.
Table 2's caption and the discussion identify the initial series with
n-heptane, while the table body labels component D n-octane. Table 3 is
separately captioned n-octane. Preserve these discrepancies pending an
original simulation deck or clarification.

Access attempts with no values used:

- Kin and Wankat, *Quaternary Distillation Systems with Less than N − 1
  Columns*. The web tool could not open the [ACS full-text DOI](https://pubs.acs.org/doi/10.1021/ie030640l).
- Errico et al., *The Importance of the Sequential Synthesis Methodology in
  the Optimal Distillation Sequences Design*. The web tool could not open
  the [publisher article](https://www.sciencedirect.com/science/article/abs/pii/S009813541300361X).
  The publisher's indexed record offered institutional access or purchase.
- *Performance Indices to Design a Multicomponent Batch Distillation Column
  Using a Shortcut Method*. The
  [SciELO article URL](https://www.scielo.br/j/bjce/a/QxSL6hTkY4hrr5WtY66xmsG/?lang=en)
  returned a browser security challenge. No challenge was attempted.
