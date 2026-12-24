"""Original tube-side fouling measurements with source and test conditions."""

from math import pi

_FLOW_M3_H = 0.3
_BORE_MM = 20
_VELOCITY = (_FLOW_M3_H / 3600) / (pi * (_BORE_MM / 2000) ** 2)
_INLET_C = 30

FOULING = ({
    "id": "calcium_carbonate_scaling_water_untreated",
    "service": "calcium carbonate scaling water",
    "side": "tube",
    "conditions": {
        "treatment": "No electromagnetic treatment",
        "tube_material": "Copper",
        "tube_inner_diameter": {"value": _BORE_MM / 1000, "unit": "m"},
        "volume_flow": {"value": _FLOW_M3_H / 3600, "unit": "m^3/s"},
        "velocity": {"value": _VELOCITY, "unit": "m/s"},
        "inlet_temperature": {"value": _INLET_C + 273.15, "unit": "K"},
        "bath_temperature": {"value": 60 + 273.15, "unit": "K"},
        "experimental_fluid_hardness": {"value": 1.0, "unit": "kg/m^3"},
    },
    "validity": {"velocity": [_VELOCITY, _VELOCITY],
                 "temperature": [_INLET_C + 273.15, _INLET_C + 273.15]},
    "resistance_kind": "asymptotic",
    "published_resistance": {"value": 10.15, "unit": "10^-5 m^2 K/W"},
    "source": {
        "publisher": "MDPI (Entropy)",
        "title": ("Influence of an Axial-Electromagnetic Field Treatment Device with a Solenoid "
                  "Structure on Crystallization Fouling on the Tube Side of a Shell-and-Tube Heat Exchanger"),
        "year": 2023,
        "url": "https://www.mdpi.com/1099-4300/25/7/962",
        "license": "CC BY 4.0",
        "attribution": "Yaxuan Peng, Xuefei Xu and Yandong Liang",
        "location": "Tables 1–3 (Experiment-0), sections 2.1–2.2 and flow rate near equation 12",
        "note": "The experimental procedure and uncertainty analysis use m³/h. Table 1 prints m³/s.",
    },
},)

# Tables 2–3, treated experiments under the same hydraulic and thermal conditions.
FOULING += tuple({
    **FOULING[0],
    "id": f"calcium_carbonate_scaling_water_experiment_{experiment}",
    "conditions": {**FOULING[0]["conditions"], "treatment": "Axial electromagnetic field",
                   "frequency": {"value": frequency * 1000, "unit": "Hz"},
                   "voltage": {"value": 40, "unit": "V"}},
    "published_resistance": {"value": resistance, "unit": "10^-5 m^2 K/W"},
    "source": {**FOULING[0]["source"],
               "location": f"Tables 1–3 (Experiment-{experiment}), sections 2.1–2.2 and flow rate near equation 12"},
} for experiment, frequency, resistance in (
    (1, 0.5, 6.43), (2, 1, 4.64), (3, 1.5, 2.93), (4, 2, 5.59), (5, 2.5, 6.07),
))
