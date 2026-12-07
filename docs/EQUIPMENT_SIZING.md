# Preliminary equipment sizing

## Vertical gas–liquid separator (T118A)

In a two-phase flash, enter the gas capacity factor, liquid retention time, straight-side height to diameter ratio, and normal liquid level fraction. The larger diameter from Souders–Brown gas capacity and cylindrical liquid hold-up sets the estimate. The results give inside diameter, straight-side height, available liquid volume, and allowable superficial gas velocity. [Svrcek and Monnery, Chemical Engineering Progress 89(10)](https://pascal-francis.inist.fr/vibad/index.php?action=getRecordDetail&idt=3751492&lang=en) · [PR #109](https://github.com/open-processdesign/simulator/pull/109)

## Distillation column internals (T118B)

Select trays or packing on a rigorous column and provide an allowable superficial vapour velocity. The engine uses the highest solved volumetric vapour flow in the active column to calculate an inside diameter. Choose the velocity for the intended internals and process conditions.

For trays, supply an overall tray efficiency and spacing. The actual tray count is rounded up from the internal equilibrium stage count divided by efficiency. Active height allocates one spacing per actual tray. For packing, supply HETP, which the engine multiplies by the internal equilibrium stage count. The end stages represent the external condenser and reboiler. Mechanical allowances and hydraulic checks are separate. [Smith, Chemical Process Design and Integration](https://elmoukrie.com/wp-content/uploads/2022/06/robinm.smith-chemicalprocessdesignandintegration-wiley2005.pdf#page=198)

The regression compares tray and packing heights, checks the diameter against the solved stage profile, and validates the required design inputs. Next in T118 are shell-and-tube, driver, and valve sizing.

## Shell-side heat-transfer corrections (T118C)

The first increment applies Bell–Delaware corrections to shell-side heat transfer.
