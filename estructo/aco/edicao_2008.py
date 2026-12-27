"""Edição de 2008 da NBR 8800, só para comparar com programas, livros e obras antigas (D-3040). Vale para I e H de dupla simetria.

O resto das resistências (tração, flexão no eixo fraco, interação) não mudou para estas seções: use `barras.py`. O que muda:

- compressão: fator Q = Qs·Qa dentro de λ0 e da resistência (5.3.2 e Anexo F), no lugar da área efetiva;
- flambagem lateral: Cb multiplica a resistência inteira, e λr não depende dele (Anexos G e H);
- cortante: kv = 5,0 na alma sem enrijecedor (5.4.3.1.1).
"""
from __future__ import annotations

import math

from estructo.aco import barras as ba
from estructo.aco.barras import KN, NaoPrevisto, Passo, Resistencia
from estructo.aco.materiais import GAMA_A1, Aco, E
from estructo.aco.secoes import SecaoAco


def _so_i(s: SecaoAco) -> None:
    if s.forma != "I" or s.mesas:
        raise NaoPrevisto("a edição de 2008 só está implementada para I e H de dupla simetria")


def fator_qs(s: SecaoAco, aco: Aco) -> float:
    """F.2: mesas, com uma borda livre."""
    lam = s.b / 2 / s.tf
    k, a, b, c, d = (ba.kc(s), 0.64, 1.17, 0.65, 0.90) if s.soldado else (1.0, 0.56, 1.03, 0.74, 0.69)
    raiz = math.sqrt(E * k / aco.fy)
    if lam <= a * raiz:
        return 1.0
    return 1.415 - c * lam / raiz if lam <= b * raiz else d * (raiz / lam) ** 2


def fator_qa(s: SecaoAco, aco: Aco) -> float:
    """F.3: alma, com as duas bordas apoiadas. σ = fy, a simplificação a favor da segurança que o MetalCheck também usa."""
    h = ba.altura_plana(s)
    if h / s.tw <= 1.49 * math.sqrt(E / aco.fy):
        return 1.0
    raiz = math.sqrt(E / aco.fy)
    hef = min(1.92 * s.tw * raiz * (1 - 0.34 * s.tw / h * raiz), h)
    return 1 - (h - hef) * s.tw / s.area


def compressao(s: SecaoAco, aco: Aco, lx: float, ly: float, lz: float | None = None) -> Resistencia:
    """5.3.2 a 5.3.5."""
    _so_i(s)
    qs, qa = fator_qs(s, aco), fator_qa(s, aco)
    modos, contas = [], []
    for nome, ne in ba.forcas_de_flambagem(s, lx, ly, lz or max(lx, ly)):
        lambda0 = math.sqrt(qs * qa * s.area * aco.fy / ne)
        chi = ba.fator_chi(lambda0)
        modos.append((nome, chi * qs * qa * s.area * aco.fy / GAMA_A1 * KN))
        contas.append((ne, lambda0, chi))
    r = ba._resistencia(modos, [])
    ne, lambda0, chi = contas[modos.index((r.modo, r.rd))]
    return Resistencia(r.rd, r.modo, r.modos, (
        Passo("Ne", ne * KN, "kN", "Anexo E"), Passo("Qs", qs, "", "F.2"), Passo("Qa", qa, "", "F.3"), Passo("λ0", lambda0, "", "5.3.3.2"),
        Passo("χ", chi, "", "5.3.3.1"), Passo("Ag", s.area * 1e4, "cm²")))


def flexao_x(s: SecaoAco, aco: Aco, lb: float, cb: float = 1.0) -> Resistencia:
    """Anexos G e H: a FLT de Cb = 1,0 vezes Cb, até a plastificação; os outros modos não mudam."""
    _so_i(s)
    r = ba.flexao_x(s, aco, lb, 1.0)
    esbelta = ba.altura_plana(s) / s.tw > 5.70 * math.sqrt(E / aco.fy)
    teto = r.passo("kpg") * aco.fy * s.wx * KN if esbelta else r.passo("Mpl")
    modos = [(n, min(cb * m, teto / GAMA_A1) if "FLT" in n else m) for n, m in r.modos]
    novo = ba._resistencia(modos, [Passo(p.simbolo, cb if p.simbolo == "Cb" else p.valor, p.unidade) for p in r.passos])
    if not esbelta and abs(novo.rd * GAMA_A1 - teto) < 1e-9 * teto:
        return Resistencia(novo.rd, "Plastificação da seção", novo.modos, novo.passos)
    return novo


def cortante_y(s: SecaoAco, aco: Aco, enrijecedores: float = ba.SEM_ENRIJECEDOR) -> Resistencia:
    """5.4.3.1.1."""
    _so_i(s)
    h = ba.altura_plana(s)
    a = enrijecedores / h
    kv = 5.0 if a > 3 or a > (260 * s.tw / h) ** 2 else 5 + 5 / a ** 2
    return ba._cortante(s.h * s.tw, h / s.tw, kv, aco.fy, "5.4.3.1")
