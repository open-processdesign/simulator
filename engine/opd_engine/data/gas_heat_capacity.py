"""Heat capacity of gases above the range of their reference equation of state, where the tables of `chemicals` do not fit on (T1320).

Dimethyl ether: TRC and Poling et al. are 2.4 % below the reference equation of state at 525 K and 3.3 % below NASA at 1000 K; NASA joins within
0.5 %. Coefficients of Cp/R = a1 + a2 T + a3 T² + a4 T³ + a5 T⁴: McBride, Gordon and Reno, NASA TM-4513 (1993), a work of the United States
government in the public domain, as distributed with Cantera (`nasa_gas.yaml`, species CH3OCH3).
"""

#: CAS number: ((T_min, T_max, (a1 … a5)), …)
NASA_GAS: dict[str, tuple[tuple[float, float, tuple[float, ...]], ...]] = {
    "115-10-6": ((200.0, 1000.0, (5.30562279, -0.00214254272, 5.30873244e-05, -6.23147136e-08, 2.30731036e-11)),
                 (1000.0, 6000.0, (5.64844183, 0.0163381899, -5.86802367e-06, 9.46836869e-10, -5.66504738e-14))),
}
