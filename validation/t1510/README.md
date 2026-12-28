# Repeated separations and time to first cost comparison

Run from the root with the development and reference dependencies installed.

    PYTHONPATH=engine:engine/tests python validation/t1510/measure.py
    python -m pytest -q engine/tests/test_separation_store.py

These are repository test fixtures, with no published validation claim. The script runs the ordinary uncached adapter on every candidate for the equimolar alkane cases from test_sequences.case. Group each column first by its intended products and then by its actual inlet stream. The test counts real shortcut calls with reuse enabled and checks exact equality of every screening figure and reason against the full adapter.

| Components | Columns | Distinct cuts | Cuts with distinct feeds | Cached calls |
|---|---:|---:|---:|---:|
| 4 | 15 | 10 | 13 | 13 |
| 5 | 56 | 20 | 40 | 40 |

For example the same pentane/hexane cut in the four-component case needs 1836630.8894422571 and 1838559.554510766 W in different trees. For five components the isopentane versus pentane and hexane cut ranges from 6207254.920763893 to 6207796.526282136 W. Upstream losses and non-key distribution change the inlet. A cache keyed only by intended products would report a wrong duty on at least one path.

The first T1374 comparison on test_sequence_evaluate.case with test_sequence_cost.SETTINGS took 20.751 s in one local Python run, from generation through screening, rigorous evaluation and costing, excluding imports and additional search. Both candidates were costed. This exceeds 5 s. A single native timing cannot predict a browser time. The ternary comparison has no repeated cuts. D959 changes only the four- and five-component shortcut path.
