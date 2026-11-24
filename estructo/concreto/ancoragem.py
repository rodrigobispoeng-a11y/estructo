"""Ancoragem por aderência de armaduras passivas (NBR 6118:2023, 8.2.5, 9.3.2.1, 9.4.2.4 e 9.4.2.5). Sem Qt.

Unidades: MPa para resistências, mm para φ e comprimentos (como na norma).
  fct,m = 0,3·fck^(2/3) (fck ≤ 50) ou 2,12·ln[1 + 0,1·(fck + 8)] (fck > 50); fctk,inf = 0,7·fct,m (8.2.5)
  fctd = fctk,inf/γc; fbd = η1·η2·η3·fctd (9.3.2.1); η1 da tabela 8.2 (CA-25 1,00; CA-50 2,25; CA-60 1,00);
  η2 = 1,0 (boa aderência) ou 0,7 (má); η3 = 1,0 (φ < 32) ou (132 − φ)/100 (φ ≥ 32 mm)
  ℓb = (φ/4)·(fyd/fbd) ≥ 25φ (9.4.2.4)
  ℓb,nec = α·ℓb·As,calc/As,ef ≥ ℓb,mín = max(0,3·ℓb; 10φ; 100 mm) (9.4.2.5); α = 1,0 sem gancho, 0,7 com gancho e
  cobrimento normal ao gancho ≥ 3φ (ou barras transversais soldadas), 0,5 com os dois
"""
from __future__ import annotations

from estructo.normas import materiais_6118 as mt

# NBR 6118:2023, tabela 8.2: η1 pela superfície (lisa 1,0; entalhada 1,4; nervurada 2,25). CA-50 é nervurado; o CA-60
# pode ser liso ou entalhado (NBR 7480) e fica com 1,0, liso, a hipótese conservadora (D-572).
ETA1 = {"CA-25": 1.00, "CA-50": 2.25, "CA-60": 1.00}
FYK = {"CA-25": 250.0, "CA-50": 500.0, "CA-60": 600.0}     # MPa
GAMA_C, GAMA_S = 1.4, 1.15                                 # 12.4.1, combinações normais


def fctm(fck: float) -> float:
    """fct,m (MPa), 8.2.5, pelo perfil padrão (NBR 6118:2023): `normas.materiais_6118.resistencia_tracao_media`."""
    return mt.resistencia_tracao_media(fck, mt.NORMA_PADRAO)


def fctd(fck: float, gama_c: float = GAMA_C) -> float:
    return 0.7 * fctm(fck) / gama_c


def eta1(fyk: float, padrao: float | None = None) -> float | None:
    """η1 (tabela 8.2) pelo fyk em MPa (250, 500 ou 600); `padrao` se o fyk não for de CA-25, CA-50 ou CA-60."""
    return next((ETA1[a] for a, f in FYK.items() if abs(f - fyk) < 1e-6), padrao)


def eta3(phi_mm: float) -> float:
    """9.3.2.1: η3 = 1,0 (φ < 32 mm) ou (132 − φ)/100 (φ ≥ 32 mm)."""
    return 1.0 if phi_mm < 32 else (132.0 - phi_mm) / 100.0


def fbd_eta1(fck: float, phi_mm: float, eta_1: float, boa_aderencia: bool = True, gama_c: float = GAMA_C) -> float:
    """fbd = η1·η2·η3·fctd (MPa), 9.3.2.1, com η1 dado."""
    return eta_1 * (1.0 if boa_aderencia else 0.7) * eta3(phi_mm) * fctd(fck, gama_c)


def fbd(fck: float, phi_mm: float, aco: str = "CA-50", boa_aderencia: bool = True, gama_c: float = GAMA_C) -> float:
    return fbd_eta1(fck, phi_mm, ETA1[aco], boa_aderencia, gama_c)


def lb(fck: float, phi_mm: float, aco: str = "CA-50", boa_aderencia: bool = True, gama_c: float = GAMA_C,
       gama_s: float = GAMA_S) -> float:
    """mm (9.4.2.4)."""
    fyd = FYK[aco] / gama_s
    return max(phi_mm / 4.0 * fyd / fbd(fck, phi_mm, aco, boa_aderencia, gama_c), 25.0 * phi_mm)


def lb_nec(fck: float, phi_mm: float, as_calc_sobre_as_ef: float = 1.0, alfa: float = 1.0, aco: str = "CA-50",
           boa_aderencia: bool = True, gama_c: float = GAMA_C, gama_s: float = GAMA_S) -> float:
    """mm (9.4.2.5)."""
    if alfa not in (1.0, 0.7, 0.5):
        raise ValueError("α de 9.4.2.5: 1,0, 0,7 ou 0,5")
    base = lb(fck, phi_mm, aco, boa_aderencia, gama_c, gama_s)
    return max(alfa * base * as_calc_sobre_as_ef, 0.3 * base, 10.0 * phi_mm, 100.0)
