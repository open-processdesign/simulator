# T1538 design brief replay

Run from the worktree root in PowerShell.

```powershell
$env:PYTHONPATH = "$PWD\engine"
$env:OMP_NUM_THREADS = '1'
& ..\..\.venv\Scripts\python.exe validation/t1538/replay.py
& ..\..\.venv\Scripts\python.exe -m pytest -n 2 --basetemp .pt engine/tests/test_design_brief.py engine/tests/test_product_routes.py
```

Targets in the replay are caller inputs. The checks use exact route IDs,
presence of diagnostic codes, and hand-calculated annual amounts. They use
the limits recorded before the replay in [D987](../../DECISIONS.md#D987).

| Brief | Result |
| --- | --- |
| Benzene from toluene and hydrogen, 25 mol/s, minimum mole fraction 0.99, 8000 h/year | 720,000,000 mol/year agrees with the brief. Of three benzene routes only HDA matches the feed grades. The D961 fresh-feed upper bounds are 30.194444444444443 mol/s for the toluene feed and 83.61111111111111 mol/s for the hydrogen feed. HDA can proceed to a template specification check. |
| Acetone, 1 mol/s, minimum mole fraction 0.95, 8000 h/year | 28,800,000 mol/year. One fixed-point template matches both feed grades. Its stage columns lack module costing. |
| Contradictory benzene brief | Names purity 1.01, 700,000,000 mol/year against 720,000,000 mol/year implied by the rate and hours, and the unusable brine feed. Zero routes handed off. |
| Incomplete benzene brief | Names five missing entries. Zero routes handed off. |
| Propylene oxide | Zero catalog rows and zero routes handed off. |

The fresh-feed bounds come from the [HDA sidecar](../../examples/hda-benzene-plant-template.template.json).
Acetone and HDA both have `template_without_cost` coverage. The replay
does not establish a numerical product capacity or purity envelope, a
supported capital basis for either example, or a published comparison
at the requested specifications. Brief results remain not validated.
