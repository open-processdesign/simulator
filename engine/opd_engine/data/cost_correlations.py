"""Purchased air pollution control equipment cost correlations from the U.S. EPA."""

SOURCE = {
    "publisher": "U.S. Environmental Protection Agency",
    "title": "EPA Air Pollution Control Cost Manual, Section 6, Chapter 2 (EPA/452/B-02-001)",
    "year": 2002,
    "url": "https://www.epa.gov/sites/default/files/2020-07/documents/c_allchs.pdf",
    "licence": "U.S. government work (public domain in the U.S.)",
    "attribution": "U.S. EPA Office of Air Quality Planning and Standards",
    "location": "Section 2.6 and Table 2.5",
}

CFM = 0.3048**3 / 60  # ft³/min in m³/s, using the exact international foot.
CORRELATIONS = tuple(
    {"equipment": equipment, "material": material, "basis": "purchased_fob",
     "pressure": "Design pressure unspecified in Table 2.5",
     "size_variable": "saturated_actual_gas_flow", "unit": "m3/s",
     "size_range": [low * CFM, high * CFM], "base_date": "2002", "currency": "USD",
     "indices": ["CEPCI", "VAPCCI venturi scrubbers"],
     "equation": {"size_unit": "ft3/min", "coefficient": coefficient, "exponent": exponent, "offset": offset},
     "source": SOURCE}
    for equipment, material, low, high, coefficient, exponent, offset in (
        ("low_energy_venturi", "carbon_steel", 1000, 90000, 150, 0.56, 0),
        ("low_energy_venturi", "alloy_c276", 1000, 90000, 900, 0.5, 0),
        ("high_energy_venturi", "carbon_steel", 1000, 90000, 170, 0.56, 0),
        ("high_energy_venturi", "alloy_c276", 1000, 90000, 1300, 0.5, 0),
        ("packaged_jet_venturi", "carbon_steel", 100, 10000, 4.5, 1, 19000),
    )
)

# Apply Table 2.6 factors to the fixed-throat carbon-steel reference.
CORRELATIONS += tuple(
    {**row, "material": material, "material_factor_range": [low, high],
     "source": {**SOURCE, "location": "§2.6 and Tables 2.5–2.6"}}
    for row in CORRELATIONS
    if row["equipment"] in ("low_energy_venturi", "high_energy_venturi") and row["material"] == "carbon_steel"
    for material, low, high in (
        ("stainless_steel_304l", 1.08, 1.16), ("stainless_steel_316l", 1.25, 1.40),
        ("frp", 1.6, 1.6), ("rubber_lined_steel", 1.6, 1.6), ("epoxy_coated_steel", 1.1, 1.1),
    )
)

# EPA Section 2, Chapter 1, §1.4: second-quarter 1993 USD, FOB vendor.
CORRELATIONS += tuple(
    {"equipment": equipment, "material": material, "basis": "purchased_fob",
     "pressure": "Design pressure unspecified", "size_variable": variable, "unit": unit,
     "size_range": [low * scale, high * scale], "base_date": "1993-Q2", "currency": "USD",
     "indices": ["VAPCCI"],
     "equation": {"size_unit": source_unit, "coefficient": a, "exponent": b, "offset": 0,
                  "form": form, "size_scale": scale},
     "source": {**SOURCE, "title": "EPA Air Pollution Control Cost Manual, Section 2, Chapter 1",
                "location": f"§1.4 and Table {table}"}}
    for equipment, material, variable, unit, source_unit, scale, low, high, a, b, form, table in (
        ("circular_canopy_hood", "frp", "inlet_area", "m2", "ft2", 0.3048**2, 2, 200, 128, 0.577, "power", "1.8"),
        ("rectangular_canopy_hood", "frp", "inlet_area", "m2", "ft2", 0.3048**2, 2, 200, 306, 0.506, "power", "1.8"),
        ("push_pull_hood", "frp", "inlet_area", "m2", "ft2", 0.3048**2, 2, 200, 620, 0.321, "power", "1.8"),
        ("side_draft_hood", "frp", "inlet_area", "m2", "ft2", 0.3048**2, 2, 200, 497, 0.336, "power", "1.8"),
        ("slotted_backdraft_hood", "frp", "slot_opening_area", "m2", "ft2", 0.3048**2, 1.1, 2.1, 956, 0.519, "power", "1.8"),
        ("duct_elbow", "pvc", "diameter", "m", "in", 0.0254, 6, 48, 3.02, 1.49, "power", "1.11"),
        ("duct_elbow", "frp", "diameter", "m", "in", 0.0254, 4, 36, 34.9, 0.0841, "exponential", "1.11"),
        ("manual_butterfly_damper", "pvc", "diameter", "m", "in", 0.0254, 4, 48, 10.6, 1.25, "power", "1.11"),
        ("pneumatic_butterfly_damper", "pvc", "diameter", "m", "in", 0.0254, 4, 48, 299, 0.0439, "exponential", "1.11"),
        ("blast_gate_damper", "pvc", "diameter", "m", "in", 0.0254, 4, 48, 8.14, 1.10, "power", "1.11"),
        ("manual_louvered_damper", "aluminized_carbon_steel", "diameter", "m", "in", 0.0254, 18, 48, 78.4, 0.860, "power", "1.10"),
    )
)

# EPA Section 5.2, Chapter 1, equations 1.40 and 1.41: tower without packing, third-quarter 1991 USD.
CORRELATIONS += tuple(
    {"equipment": "packed_tower_absorber", "material": material, "basis": "purchased_fob",
     "pressure": "Design pressure unspecified", "size_variable": "tower_surface_area", "unit": "m2",
     "size_range": [69 * 0.3048**2, 1507 * 0.3048**2], "base_date": "1991-Q3", "currency": "USD",
     "indices": ["CEPCI", "VAPCCI"],
     "equation": {"size_unit": "ft2", "coefficient": 115, "exponent": 1, "offset": 0, "form": "power", "size_scale": 0.3048**2},
     **({"material_factor_range": band} if band else {}),
     "source": {**SOURCE, "title": "EPA Air Pollution Control Cost Manual, Section 5.2, Chapter 1",
                "url": "https://www.epa.gov/sites/default/files/2020-11/documents/cs5-2ch1.pdf", "location": "Equations 1.40 and 1.41"}}
    for material, band in (("frp", None), ("stainless_steel_304", [1.10, 1.75]), ("polypropylene", [0.80, 1.10]), ("pvc", [0.50, 0.90]))
)
