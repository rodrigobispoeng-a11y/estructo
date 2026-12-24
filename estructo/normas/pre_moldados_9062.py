"""Pré-moldados pela NBR 9062:2017: cobrimento e resistência mínima nas situações transitórias (PRE.3). Sem Qt.

Leitura da norma por item em `docs/normas/ficha-9062-2017.md`. Unidades: mm (cobrimento) e MPa (resistência).
"""
from __future__ import annotations

from estructo.normas import durabilidade_6118 as dur

# 12.1.2 (e 3.8, 3.9): a classificação muda o cobrimento aqui e, nas fatias do dimensionamento, γc, γs e γn
PRE_MOLDADO, PRE_FABRICADO = "Pré-moldado", "Pré-fabricado"
FABRICACOES = (PRE_MOLDADO, PRE_FABRICADO)
VIGA, PILAR, LAJE = "viga", "pilar", "laje"
ELEMENTOS = (VIGA, PILAR, LAJE)

FCK_MINIMO_TRANSITORIO = 15.0      # 8.2.2.2 e 9.2.5.3: saque, manuseio, transporte e montagem, concreto armado
FCK_MINIMO_REDUCAO = 40.0          # 9.2.1.1: classe a partir da qual o pré-fabricado reduz mais 5 mm
REDUCAO_PRE_FABRICADO = 5.0        # 9.2.1.1, além do Δc = 5 mm
PISO_PRE_FABRICADO = {LAJE: 15.0, VIGA: 20.0, PILAR: 20.0}      # 9.2.1.1, concreto armado


def cobrimento_minimo(caa: str, elemento: str, norma: str, fabricacao: str = PRE_MOLDADO, fck: float = 0.0,
                      ac_ate_045: bool = False) -> dur.Cobrimento:
    """Cobrimento nominal da peça de concreto armado (9.2.1.1): o da NBR 6118 com Δc = 5 mm; no pré-fabricado com
    fck ≥ 40 MPa e a/c ≤ 0,45, mais 5 mm a menos, sem passar do piso do elemento."""
    if elemento not in ELEMENTOS:
        raise ValueError(f"elemento pré-moldado desconhecido: {elemento}")
    if fabricacao not in FABRICACOES:
        raise ValueError(f"fabricação desconhecida: {fabricacao}")
    base = dur.cobrimento_nominal(caa, "laje" if elemento == LAJE else "viga/pilar", norma, controle_rigoroso=True)
    if fabricacao == PRE_FABRICADO and fck >= FCK_MINIMO_REDUCAO and ac_ate_045:
        valor = max(base.valor - REDUCAO_PRE_FABRICADO, PISO_PRE_FABRICADO[elemento])
        return dur.Cobrimento(elemento, valor, "NBR 9062:2017 9.2.1.1 (pré-fabricado, fck ≥ 40 MPa e a/c ≤ 0,45: "
                                               f"piso de {PISO_PRE_FABRICADO[elemento]:g} mm)")
    return dur.Cobrimento(elemento, base.valor, "NBR 9062:2017 9.2.1.1 (NBR 6118, tabela 7.2, com Δc = 5 mm)")
