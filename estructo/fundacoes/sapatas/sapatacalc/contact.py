"""Contato afim unilateral, equilíbrio integrado exato; não é um modelo MEF."""
from dataclasses import dataclass, asdict
import math
import numpy as np
from .geometry import moments, clip_positive

SQUARE = [(-1., -1.), (1., -1.), (1., 1.), (-1., 1.)]


@dataclass(frozen=True)
class Contact:
    a: float
    b: float
    c: float
    area: float
    ratio: float
    qmin: float
    qmax: float
    ex: float
    ey: float
    residual: float
    iterations: int
    polygon: list

    def pressure(self, x, y):
        return np.maximum(0., self.a+self.b*np.asarray(x)+self.c*np.asarray(y))

    def to_dict(self):
        return asdict(self)


def integrate(coeff):
    poly = clip_positive(SQUARE, coeff)
    A, x, y, xx, xy, yy = moments(poly)
    J = np.array([[A, x, y], [x, xx, xy], [y, xy, yy]])
    return J @ coeff, J, poly


def solve_contact(B, L, N, Mx, My):
    """N compressivo; momentos externos na base: ex=My/N, ey=-Mx/N.

    Normalização remove escalas de força/comprimento do sistema de Newton.
    O jacobiano é ∫v vᵀ na área ativa (q=0 na fronteira móvel).
    """
    if any(isinstance(v, bool) or not math.isfinite(v) for v in (B, L, N, Mx, My)):
        raise ValueError('Contato: entradas devem ser números finitos.')
    if B <= 0 or L <= 0 or N <= 0:
        raise ValueError('Contato compressivo exige B, L e N positivos; tração não suportada.')
    ex, ey = My/N, -Mx/N
    u, v = 2*ex/B, 2*ey/L
    if abs(u) >= 1 or abs(v) >= 1:
        raise ValueError('Resultante fora ou sobre a borda: não há contato compressivo de área positiva.')
    target = np.array([4., 4*u, 4*v])
    coeff = np.array([1., 3*u, 3*v])
    for iteration in range(100):
        force, J, poly = integrate(coeff)
        residual = float(np.linalg.norm(force-target, ord=np.inf)/4)
        if residual < 1e-10:
            break
        try:
            step = np.linalg.solve(J, target-force)
        except np.linalg.LinAlgError as exc:
            raise ValueError('Contato: sistema singular; análise não concluída.') from exc
        base = np.linalg.norm(force-target)
        for k in range(30):
            candidate = coeff + step*(0.5**k)
            new_force, _, _ = integrate(candidate)
            if np.linalg.norm(new_force-target) < base:
                coeff = candidate
                break
        else:
            raise ValueError('Contato: busca numérica não convergiu; análise não concluída.')
    else:
        raise ValueError('Contato: limite de iterações; análise não concluída.')
    q0 = N/(B*L)
    a, b, c = float(coeff[0]*q0), float(coeff[1]*q0*2/B), float(coeff[2]*q0*2/L)
    pressures = [max(0., a+b*x*B/2+c*y*L/2) for x, y in SQUARE]
    ratio = min(1., moments(poly)[0]/4)
    return Contact(a, b, c, ratio*B*L, ratio, min(pressures), max(pressures),
                   ex, ey, residual, iteration, [(x*B/2, y*L/2) for x, y in poly])
