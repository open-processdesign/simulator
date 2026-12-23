/** Derived stream properties in table order (T140), shared by the stream table, CSV and report. */
export const STREAM_PROPERTIES = [
    "mass_flow",
    "volumetric_flow",
    "molar_mass",
    "density",
    "molar_enthalpy",
    "enthalpy_flow",
    "molar_entropy",
    "molar_heat_capacity",
    "viscosity",
];
/** Rows that at least one stream has; files saved before T140 give none. */
export function propertyRows(streams, components) {
    const all = Object.values(streams);
    const rows = STREAM_PROPERTIES.filter((name) => all.some((s) => s[name])).map((name) => ({
        key: name, quantity: name, value: (id) => streams[id]?.[name]?.value
    }));
    if (!all.some((s) => s.mass_fractions))
        return rows;
    return [...rows, ...components.map((c) => ({
            key: "mass_fraction", quantity: null, component: c, value: (id) => streams[id]?.mass_fractions?.[c.id]
        }))];
}
