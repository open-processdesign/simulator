"""Pair parameters κ_ij of Lee–Kesler–Plöcker for the mixing rule of `adapters/lkp.py` (k_ij = 1 − κ_ij).

Published by Plöcker, Knapp & Prausnitz, Ind. Eng. Chem. Process Des. Dev. 17 (1978) 324, doi:10.1021/i260067a020; read from the table
`binaries/LK_kij.json` of ThermoPack (https://github.com/thermotools/thermopack, Apache-2.0, (c) thermotools and contributors).
Left out: pairs with water or methanol, which the method does not describe, and propane with nonane, whose value there (1.0115) does not
fit between octane (1.090) and decane (1.139).

`FITS` estimates a hydrocarbon that is not in the table. The authors found that κ depends on the ratio of T_c V_c; here
κ = 1 + a x + b x², x = |ln(T_i V_i / T_j V_j)|, is fitted to the table for each partner. Root mean square and largest deviation:
hydrocarbons 0.011 and 0.055, hydrogen (without propylene) 0.023 and 0.039, nitrogen 0.010 and 0.016, CO₂ 0.014 and 0.030.

Hydrogen is a quantum gas; its own critical point (33 K) makes it dissolve three to ten times too little with the published κ. The usual
effective constants, T_c = 43.6 K, P_c = 20.5 bar and ω = 0, are used instead. Two checks that share nothing with them: ln φ of hydrogen from
200 to 700 K and up to 20 MPa stays within 0.008 of GERG-2008 (0.021 with its own critical point), and a fit of T_c and P_c to GERG-2008 and to
the solubilities below gives 44.2 K and 20.6 bar.
`MEASURED` is fitted to the solubility of hydrogen at 303 K and 0.9 to 4.7 MPa, doi:10.1016/j.fluid.2004.07.013 (NIST ThermoML): largest
deviation 2 % in toluene, 0.6 % in methylcyclohexane and 6 % in cyclohexane; in benzene one of nine points is off by 24 %.
"""

HYDROGEN = "1333-74-0"
HYDROGEN_CONSTANTS = (43.6, 20.5e5, 0.0)  # K, Pa, acentric factor
MEASURED = {frozenset((HYDROGEN, "71-43-2")): 2.367, frozenset((HYDROGEN, "108-88-3")): 2.561, frozenset((HYDROGEN, "110-82-7")): 2.393,
            frozenset((HYDROGEN, "108-87-2")): 2.511}

#: Partner ("" is a hydrocarbon): a, b, largest x of the fit.
FITS = {"": (-0.0221, 0.0670, 2.98), "1333-74-0": (-0.1009, 0.0982, 4.64), "7727-37-9": (-0.0544, 0.0766, 2.81),
        "124-38-9": (-0.1305, 0.0750, 2.59)}

_TABLE = """
74-82-8 74-84-0 1.052
74-82-8 74-85-1 1.014
74-82-8 74-98-6 1.113
74-82-8 115-07-1 1.089
74-82-8 75-28-5 1.155
74-82-8 106-97-8 1.171
74-82-8 109-66-0 1.24
74-82-8 78-78-4 1.228
74-82-8 110-54-3 1.304
74-82-8 142-82-5 1.367
74-82-8 111-65-9 1.423
74-82-8 111-84-2 1.484
74-82-8 124-18-5 1.533
74-82-8 71-43-2 1.234
74-84-0 74-85-1 0.991
74-84-0 74-98-6 1.01
74-84-0 115-07-1 1.002
74-84-0 75-28-5 1.036
74-84-0 106-97-8 1.029
74-84-0 109-66-0 1.064
74-84-0 78-78-4 1.07
74-84-0 110-54-3 1.106
74-84-0 142-82-5 1.143
74-84-0 111-65-9 1.165
74-84-0 111-84-2 1.214
74-84-0 124-18-5 1.237
74-84-0 71-43-2 1.066
74-85-1 106-97-8 0.998
74-85-1 71-43-2 1.094
74-85-1 142-82-5 1.163
74-98-6 115-07-1 0.992
74-98-6 106-97-8 1.003
74-98-6 75-28-5 1.003
74-98-6 109-66-0 1.006
74-98-6 78-78-4 1.009
74-98-6 110-54-3 1.047
74-98-6 71-43-2 1.011
74-98-6 142-82-5 1.067
74-98-6 111-65-9 1.09
74-98-6 124-18-5 1.139
115-07-1 106-97-8 1.01
115-07-1 75-28-5 1.009
106-97-8 75-28-5 1.001
106-97-8 109-66-0 0.994
106-97-8 78-78-4 0.998
106-97-8 110-54-3 1.018
106-97-8 71-43-2 0.999
106-97-8 142-82-5 1.027
106-97-8 111-65-9 1.046
106-97-8 111-84-2 1.064
106-97-8 124-18-5 1.078
109-66-0 78-78-4 0.987
109-66-0 110-54-3 0.996
109-66-0 71-43-2 0.977
109-66-0 142-82-5 1.004
109-66-0 111-65-9 1.02
109-66-0 111-84-2 1.033
109-66-0 124-18-5 1.045
110-54-3 71-43-2 0.978
110-54-3 142-82-5 1.008
110-54-3 111-65-9 1.005
110-54-3 111-84-2 1.015
110-54-3 124-18-5 1.025
71-43-2 142-82-5 0.985
71-43-2 111-65-9 0.987
71-43-2 111-84-2 1.034
71-43-2 124-18-5 1.047
142-82-5 111-65-9 0.993
142-82-5 111-84-2 1.002
142-82-5 124-18-5 1.01
111-65-9 111-84-2 0.993
111-65-9 124-18-5 0.999
111-84-2 124-18-5 0.991
7727-37-9 74-82-8 0.977
7727-37-9 74-85-1 1.032
7727-37-9 74-84-0 1.082
7727-37-9 74-98-6 1.177
7727-37-9 115-07-1 1.151
7727-37-9 106-97-8 1.276
7727-37-9 109-66-0 1.372
7727-37-9 110-54-3 1.442
7727-37-9 7782-44-7 0.997
7727-37-9 630-08-0 0.987
7727-37-9 7783-06-4 0.983
7727-37-9 124-38-9 1.11
7727-37-9 10024-97-2 1.073
7727-37-9 7664-41-7 1.033
124-38-9 74-82-8 0.975
124-38-9 74-84-0 0.938
124-38-9 74-98-6 0.925
124-38-9 106-97-8 0.955
124-38-9 75-28-5 0.946
124-38-9 109-66-0 1.002
124-38-9 110-54-3 1.018
124-38-9 71-43-2 1.018
124-38-9 142-82-5 1.058
124-38-9 111-65-9 1.09
124-38-9 111-84-2 1.126
124-38-9 124-18-5 1.16
124-38-9 7783-06-4 0.922
124-38-9 75-71-8 0.969
1333-74-0 74-82-8 1.216
1333-74-0 74-84-0 1.604
1333-74-0 115-07-1 1.498
1333-74-0 74-98-6 1.826
1333-74-0 106-97-8 2.093
1333-74-0 109-66-0 2.335
1333-74-0 110-54-3 2.456
1333-74-0 142-82-5 2.634
1333-74-0 7727-37-9 1.08
1333-74-0 630-08-0 1.085
1333-74-0 124-38-9 1.624
7782-44-7 10024-97-2 1.057
630-08-0 74-82-8 0.974
7783-06-4 75-28-5 0.947
10024-97-2 74-82-8 1.017
"""

PAIRS = {frozenset(row.split()[:2]): float(row.split()[2]) for row in _TABLE.strip().splitlines()}
