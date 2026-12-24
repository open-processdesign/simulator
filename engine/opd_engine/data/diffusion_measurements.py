"""NBS tracer measurements at reference pressure 1 atm.

Table 1: temperature in K, D and 90% confidence half-width in cm2/s.
"""

SOURCE = {
    "publisher": "National Bureau of Standards",
    "title": "Measurements of Gaseous Diffusion Coefficients by a Gas Chromatographic Technique",
    "year": 1969,
    "url": "https://nvlpubs.nist.gov/nistpubs/jres/73A/jresv73An2p207_A1b.pdf",
    "license": "Public domain in the United States (U.S. government work)",
    "attribution": "S. P. Wasik and K. E. McCulloh",
    "table": "Table 1",
}
ARGON_IN_HELIUM = (
    (77.2, 0.0710, 0.0009),
    (298, 0.7335, 0.004),
    (334, 0.8890, 0.006),
    (357, 0.9917, 0.006),
)


# Omit N2 at 296 K (unclear uncertainty sign) and the final O2 point
# (temperature differs between the NBS PDF and PMC transcription).
HELIUM_TRACERS = {
    "7440-37-1": ("argon", ARGON_IN_HELIUM),
    "7727-37-9": ("nitrogen", ((77.2, 0.0725, 0.001), (321, 0.8171, 0.005),
                             (348, 0.9251, 0.007), (370, 1.030, 0.006))),
    "7439-90-9": ("krypton", ((298, 0.6491, 0.004), (322, 0.7372, 0.004),
                            (341, 0.813, 0.005), (366, 0.904, 0.006))),
    "7782-44-7": ("oxygen", ((298, 0.7361, 0.005), (320, 0.8472, 0.006))),
}
