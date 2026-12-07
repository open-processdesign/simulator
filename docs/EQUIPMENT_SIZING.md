# Preliminary equipment sizing

## Vertical gas–liquid separator (T118A)

In a two-phase flash, enter the gas capacity factor, liquid retention time, straight-side height to diameter ratio, and normal liquid level fraction. The larger diameter from Souders–Brown gas capacity and cylindrical liquid hold-up sets the estimate. The results give inside diameter, straight-side height, available liquid volume, and allowable superficial gas velocity. [Svrcek and Monnery, Chemical Engineering Progress 89(10)](https://pascal-francis.inist.fr/vibad/index.php?action=getRecordDetail&idt=3751492&lang=en) · [PR #109](https://github.com/open-processdesign/simulator/pull/109)

## Distillation column internals (T118B)

Select trays or packing on a rigorous column and provide an allowable superficial vapour velocity. The engine uses the highest solved volumetric vapour flow in the active column to calculate an inside diameter. Choose the velocity for the intended internals and process conditions.

For trays, supply an overall tray efficiency and spacing. The actual tray count is rounded up from the internal equilibrium stage count divided by efficiency. Active height allocates one spacing per actual tray. For packing, supply HETP, which the engine multiplies by the internal equilibrium stage count. The end stages represent the external condenser and reboiler. Mechanical allowances and hydraulic checks are separate. [Smith, Chemical Process Design and Integration](https://elmoukrie.com/wp-content/uploads/2022/06/robinm.smith-chemicalprocessdesignandintegration-wiley2005.pdf#page=198)

The regression compares tray and packing heights, checks the diameter against the solved stage profile, and validates the required design inputs.

## Shell-and-tube exchanger film (T118C)

For a single-phase E-shell with equal segmental baffle spacing, the optional shell film model combines an ideal Žukauskas tube bank with Bell–Delaware window, leakage, bypass and low-Reynolds-number corrections. Enter the minimum crossflow area, fraction of tubes in crossflow, shell-to-baffle and tube-to-baffle leakage areas, bundle bypass area divided by minimum crossflow area, sealing-strip pairs per side, central crossflow tube rows and total rows crossed across all baffle spaces. Use the actual exchanger geometry or a mechanical layout to determine these values. The film updates overall U and rating duty. The hydraulic pressure drop and associated velocity and Reynolds number use Kern. The calculation uses bulk properties and equal end spacing. [ht tube-bank correlations](https://ht.readthedocs.io/en/latest/ht.conv_tube_bank.html)

## Pump and compressor driver sizing (T118D)

To estimate driver load, enter a shaft design factor of at least 1 and a driver efficiency greater than 0 and at most 1. Rated shaft power is the solved equipment shaft power multiplied by the design factor. Rated driver input power is the rated shaft power divided by the driver efficiency. This applies to pumps and isentropic, polytropic and intercooled compressors. The calculation uses the specified operating point. Motor nameplate selection and the operating envelope require equipment data.

## Control valve flow coefficient (T118E)

Choose pure liquid or gas service and enter the valve and line diameter, the liquid pressure recovery factor FL, the valve style modifier Fd and, for gas, the pressure drop ratio factor xT. Use factors supplied for the intended trim and travel. The IEC 60534 calculation uses one diameter for the valve and the adjacent pipe. Gas volumetric flow is referred to 273.15 K and 101325 Pa. The result is the required metric Kv as m³/h of reference water. The simulator flags a choked regime and retains the isenthalpic valve balance. Multiphase inlet service, liquid mixtures, reducers and vendor trim selection are outside the model. [fluids control valve documentation and IEC examples](https://fluids.readthedocs.io/fluids.control_valve.html)

## Preliminary project economics (T119A)

Open **Preliminary project economics** on the Results page. Enter the total purchased-equipment estimate from quotes or a separate cost model. Use CEPCI values from the same index series for the reference and estimate dates. The model multiplies the purchase cost by the estimate-to-reference index ratio and then applies the installation multiplier. Other CAPEX is added at the estimate date. [NETL capital cost scaling methodology](https://www.osti.gov/servlets/purl/2570959)

Enter annual revenue, OPEX and any other CAPEX at the estimate-date price level in the same currency as the reference cost. Enter the discount rate as a fraction. The scenario treats annual net cash flow as a constant year-end amount and CAPEX as a year-zero outlay. NPV is the pre-tax present value of those cash flows. Exchange rates, taxes, financing and terminal value are outside this model. The assumptions are saved in the OPD file. [NIST Handbook 135, present-value factors](https://nvlpubs.nist.gov/nistpubs/hb/2025/NIST.HB.135e2025.pdf#page=56)

## Equipment purchase correlations (T119B)

In **Preliminary project economics**, choose **Turton equipment correlations** and select the solved units whose mechanical designs match the correlations. A centrifugal pump uses rated shaft power if available and operating shaft power otherwise. Its supported range is 1–300 kW. A fixed-tube-sheet shell-and-tube exchanger uses its outside tube area, which is available when its geometry has been entered and solved. Its supported range is 10–1,000 m².

The selected purchase costs are summed at the carbon-steel, ambient-pressure basis in 2001 USD, with a source CEPCI of 397. Enter the estimate-date CEPCI and other project inputs in USD. The same installation multiplier and cash-flow calculation apply. Pump drivers, pressure and material factors, and other equipment classes require separate estimates. Solve the current flowsheet and keep all selected sizes inside the published ranges for the estimate to run. [Turton et al., Appendix A](https://www.oreilly.com/library/view/analysis-synthesis-and/9780134177502/app01.xhtml) · [Published centrifugal pump coefficients](https://repository.uantwerpen.be/docman/irua/2b6609/98c00664.pdf#page=10) · [Published fixed-tube-sheet coefficients](https://iris.polito.it/retrieve/handle/11583/2967679/3e5c55c4-0056-481e-aa97-8b1f1b8efd09/1-s2.0-S0038092X22003097-main.pdf#page=15)
