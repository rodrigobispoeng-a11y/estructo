"""SE.7b e SE.7e: a linha das tabelas de coeficientes escolhida para uma camada da sondagem, no lugar da que o NSPT dá. Sem Qt.

Como no programa de referência, a escolha é separada para sapatas, tubulões e estacas, e cada coeficiente da camada sai «conforme o NSPT» ou de uma
linha fixada pelo engenheiro. A linha é um estado do solo (NBR 6484) e vale o que a mesma tabela dá no NSPT do meio da faixa dele, em qualquer
profundidade da camada. Nas estacas a capacidade de carga também tem linha: o tipo de solo de Aoki e Velloso, com o K e o α dele, no NSPT do furo.
A tensão admissível das bases sai do NSPT, sem o tipo do solo: não tem linha (D-2891, D-2892).
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.fundacoes import kv_nspt
from estructo.fundacoes.estacas.calculadora import CamadaSolo
from estructo.fundacoes.estacas.fundacalc import parametros as pm

SAPATA, TUBULAO, ESTACA = "sapata", "tubulao", "estaca"
TIPOS = {SAPATA: "Sapatas", TUBULAO: "Tubulões", ESTACA: "Estacas"}
TENSAO, MODULO, HORIZONTAL, CAPACIDADE = "tensao", "modulo", "horizontal", "capacidade"
GRANDEZAS = {TENSAO: "Tensão básica (CRV)", CAPACIDADE: "Capacidade de carga (Aoki e Velloso)", HORIZONTAL: "n_h (CRH)", MODULO: "Módulo E (recalques)"}
DO_TIPO = {SAPATA: (TENSAO, MODULO), TUBULAO: (TENSAO, HORIZONTAL, MODULO), ESTACA: (CAPACIDADE, HORIZONTAL, MODULO)}
# nome: (solo da tabela, NSPT do meio da faixa do estado)
ESTADOS = {"Areia fofa": ("Areia", 2), "Areia pouco compacta": ("Areia", 7), "Areia medianamente compacta": ("Areia", 14),
           "Areia compacta": ("Areia", 30), "Areia muito compacta": ("Areia", 50), "Argila muito mole": ("Argila", 1), "Argila mole": ("Argila", 4),
           "Argila média": ("Argila", 8), "Argila rija": ("Argila", 15), "Argila dura": ("Argila", 30)}
ROCHAS = {pm.ROCHA_ALTERADA: (pm.ROCHA_ALTERADA, 50), pm.ROCHA_SA: (pm.ROCHA_SA, 50)}
_DA_GRANDEZA = {TENSAO: {**ESTADOS, **ROCHAS}, MODULO: ESTADOS, HORIZONTAL: ESTADOS, CAPACIDADE: {s: (s, None) for s in pm.SOLOS}}


def chave(tipo: str, grandeza: str) -> str:
    """A chave da escolha na camada: «estaca.capacidade»."""
    return f"{tipo}.{grandeza}"


LINHAS = {chave(t, g): _DA_GRANDEZA[g] for t, gs in DO_TIPO.items() for g in gs}


@dataclass
class CamadaComLinhas(CamadaSolo):
    linhas: tuple[tuple[str, str], ...] = ()          # (chave, linha); a que falta segue o NSPT


def separadas(linhas: dict[str, str]) -> dict[str, str]:
    """As escolhas da SE.7b, uma por grandeza para todos os tipos, separadas por tipo."""
    saida = {}
    for k, v in linhas.items():
        saida.update({chave(t, k): v for t, gs in DO_TIPO.items() if k in gs} or {k: v})
    return saida


def validas(solo: str | None, linhas) -> dict[str, str]:
    """As escolhas que entram no cálculo. A rocha não tem linha de Aoki e Velloso."""
    return {k: v for k, v in (linhas or {}).items() if v in LINHAS.get(k, ()) and not (solo in ROCHAS and k == chave(ESTACA, CAPACIDADE))}


def camada(topo: float, base: float, solo: str, linhas=None):
    """A camada do perfil; sem linha fixada, a comum."""
    valem = tuple(sorted(validas(solo, linhas).items()))
    return CamadaComLinhas(topo, base, solo, valem) if valem else CamadaSolo(topo, base, solo)


def leitura(camadas, z: float, n: float, tipo: str, grandeza: str) -> tuple[str, float]:
    """(solo, NSPT) com que a tabela da `grandeza` é lida no `tipo` de fundação, na profundidade `z` (m), onde o furo tem `n`."""
    c = next((c for c in camadas if c.topo - 1e-9 <= z <= c.base + 1e-9), None) or max(camadas, key=lambda c: c.base)
    linha = dict(getattr(c, "linhas", ())).get(chave(tipo, grandeza))
    return LINHAS[chave(tipo, grandeza)][linha] if linha else (c.solo, n)


def para_a_capacidade(camadas) -> list[CamadaSolo]:
    """As camadas com o tipo de solo da linha de Aoki e Velloso, para a resistência da estaca."""
    return [CamadaSolo(c.topo, c.base, dict(getattr(c, "linhas", ())).get(chave(ESTACA, CAPACIDADE), c.solo)) for c in camadas]


def valor(grandeza: str, linha: str) -> str:
    """O coeficiente da linha, para a tela."""
    from estructo.fundacoes.interacao import padrao, rasas
    from estructo.unidades import formatar_numero as f
    solo, n = _DA_GRANDEZA[grandeza][linha]
    if grandeza == TENSAO:
        return f"{f(rasas.sigma0(solo, n), 1)} kgf/cm²"
    par = padrao.parametros(0.4)
    if grandeza == CAPACIDADE:
        return f"K {f(par.solos[solo]['K'], 2)} MPa, α {f(par.solos[solo]['alfa'], 1)} %"
    if grandeza == MODULO:
        return f"{f(par.modulo_do_solo(solo, n)[0] / kv_nspt.KGF_CM2, 0)} kgf/cm²"
    return f"{f(par.coeficiente_horizontal(solo, n, 1.0) / padrao.TF, 0)} tf/m⁴"
