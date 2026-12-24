"""SE.7b: a linha das tabelas de coeficientes escolhida para uma camada da sondagem, no lugar da que o NSPT dá. Sem Qt.

Como no programa de referência, cada coeficiente da camada sai «conforme o NSPT» ou de uma linha fixada pelo engenheiro. A linha é um estado do solo
(NBR 6484) e vale o que a mesma tabela dá no NSPT do meio da faixa dele, em qualquer profundidade da camada. A capacidade de carga (Aoki e Velloso, N/4,
N/5) segue o tipo e o NSPT da camada: a linha só muda as molas e os recalques (D-2891).
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.fundacoes import kv_nspt
from estructo.fundacoes.estacas.calculadora import CamadaSolo
from estructo.fundacoes.estacas.fundacalc import parametros as pm

TENSAO, MODULO, HORIZONTAL = "tensao", "modulo", "horizontal"
GRANDEZAS = {TENSAO: "Tensão básica (CRV das bases)", MODULO: "Módulo E (recalques)", HORIZONTAL: "n_h (CRH)"}
# nome: (solo da tabela, NSPT do meio da faixa do estado)
ESTADOS = {"Areia fofa": ("Areia", 2), "Areia pouco compacta": ("Areia", 7), "Areia medianamente compacta": ("Areia", 14),
           "Areia compacta": ("Areia", 30), "Areia muito compacta": ("Areia", 50), "Argila muito mole": ("Argila", 1), "Argila mole": ("Argila", 4),
           "Argila média": ("Argila", 8), "Argila rija": ("Argila", 15), "Argila dura": ("Argila", 30)}
ROCHAS = {pm.ROCHA_ALTERADA: (pm.ROCHA_ALTERADA, 50), pm.ROCHA_SA: (pm.ROCHA_SA, 50)}
LINHAS = {TENSAO: {**ESTADOS, **ROCHAS}, MODULO: ESTADOS, HORIZONTAL: ESTADOS}


@dataclass
class CamadaComLinhas(CamadaSolo):
    linhas: tuple[tuple[str, str], ...] = ()          # (grandeza, linha); a que falta segue o NSPT


def camada(topo: float, base: float, solo: str, linhas=None):
    """A camada do perfil; sem linha fixada, a comum."""
    validas = tuple(sorted((g, v) for g, v in (linhas or {}).items() if v in LINHAS.get(g, ())))
    return CamadaComLinhas(topo, base, solo, validas) if validas else CamadaSolo(topo, base, solo)


def leitura(camadas, z: float, n: float, grandeza: str) -> tuple[str, float]:
    """(solo, NSPT) com que a tabela da `grandeza` é lida na profundidade `z` (m), onde o furo tem `n`."""
    c = next((c for c in camadas if c.topo - 1e-9 <= z <= c.base + 1e-9), None) or max(camadas, key=lambda c: c.base)
    linha = dict(getattr(c, "linhas", ())).get(grandeza)
    return LINHAS[grandeza][linha] if linha else (c.solo, n)


def valor(grandeza: str, linha: str) -> str:
    """O coeficiente da linha, para a tela."""
    from estructo.fundacoes.interacao import padrao, rasas
    from estructo.unidades import formatar_numero as f
    solo, n = LINHAS[grandeza][linha]
    if grandeza == TENSAO:
        return f"{f(rasas.sigma0(solo, n), 1)} kgf/cm²"
    par = padrao.parametros(0.4)
    if grandeza == MODULO:
        return f"{f(par.modulo_do_solo(solo, n)[0] / kv_nspt.KGF_CM2, 0)} kgf/cm²"
    return f"{f(par.coeficiente_horizontal(solo, n, 1.0) / padrao.TF, 0)} tf/m⁴"
