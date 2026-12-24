"""Lee–Kesler–Plöcker residual Helmholtz energy, SI.

Plöcker, Knapp & Prausnitz (1978), doi:10.1021/i260067a020.
Coefficients and TREND check: https://pages.nist.gov/teqp-docs/en/main/models/LKP.html
OPD stores a correction, so the multiplier used by teqp is 1 - kij.
"""
import numpy as np

_SIMPLE = (.1181193, .265728, .154790, .030323, .0236744, .0186984, 0.,
           .042724, .155428e-4, .623689e-4, .653920, .060167)
_REF = (.2026579, .331511, .027655, .203488, .0313385, .0503618, .016901,
        .041577, .48736e-4, .740336e-5, 1.226, .03754)


def _fluid(t, y, constants):
    b1, b2, b3, b4, c1, c2, c3, c4, d1, d2, beta, gamma = constants
    b = b1 - t * (b2 + t * (b3 + b4 * t))
    c = c1 - c2 * t + c3 * t**3
    d = d1 + d2 * t
    g = gamma * y**2
    e = np.exp(-g)
    tail = c4 * t**3
    a = (b*y + c*y**2/2 + d*y**5/5
         + tail/(2*gamma) * (-(beta+1)*np.expm1(-g) - g*e))
    z = b*y + c*y**2 + d*y**5 + tail*y**2*(beta+g)*e
    # t times the partial derivative of a with respect to t at fixed y.
    dt = (-t*(b2+2*b3*t+3*b4*t*t)*y + t*(-c2+3*c3*t*t)*y*y/2
          + d2*t*y**5/5 + 3*tail/(2*gamma)*(-(beta+1)*np.expm1(-g)-g*e))
    return a, z, dt


class LKP:
    last_liquid = None
    dense = .55

    def __init__(self, tc, pc, omega, kij, gas_constant=8.31446261815324):
        tc, pc, self.omega, k = [np.asarray(v, dtype=float) for v in (tc, pc, omega, kij)]
        n = tc.size
        if (not n or tc.shape != (n,) or pc.shape != (n,) or self.omega.shape != (n,)
                or k.shape != (n, n) or not np.allclose(k, k.T) or np.any(k.diagonal())
                or not all(np.isfinite(v).all() for v in (tc, pc, self.omega, k))
                or np.any(tc <= 0) or np.any(pc <= 0) or np.any(k >= 1)):
            raise ValueError("Invalid LKP critical data or pair corrections")
        v = (.2905 - .085*self.omega) * gas_constant * tc / pc
        if np.any(v <= 0):
            raise ValueError("Nonpositive LKP critical volume")
        self.vij = (np.add.outer(np.cbrt(v), np.cbrt(v))/2)**3
        self.tij = self.vij**.25 * np.sqrt(np.outer(tc, tc)) * (1-k)

    def _mix(self, n):
        x = n/n.sum()
        v = x @ self.vij @ x
        return v, (x @ self.tij @ x)/v**.25, x @ self.omega

    def limit(self, T, n):
        # Numerical high-density bracket for the shared phase root search.
        return .12 * self._mix(n)[0]

    def _energy(self, T, V, n):
        v, tc, w = self._mix(n)
        total = n.sum()
        y = v * total / ((.2905 - .085*w)*V)
        a, z, _ = _fluid(tc/T, y, _SIMPLE)
        ar, zr, _ = _fluid(tc/T, y, _REF)
        return total*(a+w/.3978*(ar-a)), -total*(z+w/.3978*(zr-z))/V

    def terms(self, T, V, n, x=None):
        # Analytic mole-number gradient preserves the imaginary perturbations
        # used by HelmholtzPhase to differentiate fugacity at constant pressure.
        total = n.sum()
        fractions = n/total
        v, tc, w = self._mix(n)
        zc = .2905 - .085*w
        y = v*total/(zc*V)
        a, z, dt = _fluid(tc/T, y, _SIMPLE)
        ar, zr, dtr = _fluid(tc/T, y, _REF)
        weight = w/.3978
        alpha = a + weight*(ar-a)
        pressure = z + weight*(zr-z)
        slope = dt + weight*(dtr-dt)
        dw = self.omega - w
        dlogv = 2*((self.vij @ fractions)/v - 1)
        dlogt = 2*((self.tij @ fractions)/(tc*v**.25) - 1) - .25*dlogv
        dlogy = 1 + dlogv + .085*dw/zc
        dn = alpha + pressure*dlogy + slope*dlogt + (ar-a)*dw/.3978
        return total*alpha, -total*pressure/V, dn, None

    def isotherm(self, T, n):
        return lambda volume: self._energy(T, volume, n)[1]
