"""P.6g1: arranjo da armação da escada lisa (lance reto entre dois apoios). Sem Qt.

Armação proposta por arranjo, sem esforços (D-266, validado em 13/11/2026: «a lisa primeiro, por arranjo, com a
prancha de escada do escritório como referência»); a verificação só entra com esforços validados (G04, K.9d). As
famílias e o desenho seguem a prancha de escada do escritório (privado/REF-ESCADAS, fora do repositório):

- N1, longitudinal inferior: paralela ao fundo da laje, de ponta a ponta do lance (cobrimento c nas pontas), com um
  gancho a 90° em cada ponta subindo até a face de cima (h − 2c; na referência, «11» na laje de 15 cm com c = 2);
- N2, negativa nas duas pontas (apoios): paralela à face de cima, em 1/4 do vão em projeção a partir de cada ponta,
  com ganchos a 90° descendo h − 2c (hipótese D-352: o lance apoiado nas vigas, sem patamar; a referência tem as
  barras dobradas na quebra lance–patamar);
- N3, distribuição transversal: reta, na largura menos 2c, sob a N1 em todo o lance e sob a N2 nas duas pontas.
  Padrão ø 6.3 C/20, que atende à armadura de distribuição de laje armada em uma direção (NBR 6118, 20.1: ao menos
  20 % da principal e 0,9 cm²/m, espaçamento até 33 cm) com a N1 de ø 8 C/15.

Geometria (`modelo.escadas`): tg α = espelho / piso, 1/cos α = `um_sobre_cos`; comprimentos inclinados = projeção ×
1/cos α. Quantidades: n = ⌊trecho / s⌋ + 1. Comprimentos em cm inteiros arredondados para cima (D-352). Só o lance
reto sem patamar e sem ajuste de piso; o resto fica fora (aviso).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.modelo import escadas as es


class ForaDoArranjo(ValueError):
    pass


@dataclass(frozen=True)
class ParametrosEscada:
    bitola_principal: float = 8.0          # mm, N1
    espacamento_principal: float = 0.15    # m
    bitola_negativa: float = 8.0           # mm, N2
    espacamento_negativa: float = 0.15
    fracao_negativa: float = 0.25          # do vão em projeção, a partir de cada ponta (D-352)
    bitola_distribuicao: float = 6.3       # mm, N3
    espacamento_distribuicao: float = 0.20


@dataclass(frozen=True)
class PecaEscada:
    marca: int
    familia: str                   # "inferior", "negativa", "distribuicao"
    bitola: float                  # mm
    espacamento: float             # m
    quantidade: int
    reto_cm: float                 # trecho reto (inclinado na N1 e na N2)
    gancho_cm: float               # cada gancho a 90° (0 na reta)
    comprimento_cm: int


@dataclass
class ArmacaoEscada:
    nome: str
    largura: float                 # m
    espessura: float               # m
    cobrimento: float              # m
    vao: float                     # m, projeção horizontal do lance
    subida: float                  # m
    um_sobre_cos: float
    pecas: list = field(default_factory=list)

    def peca(self, familia: str) -> PecaEscada:
        return next(p for p in self.pecas if p.familia == familia)


def _n(trecho: float, s: float) -> int:
    return int(math.floor(trecho / s + 1e-9)) + 1


def _cm(v_m: float) -> float:
    return round(v_m * 100.0, 1)


def _comprimento(reto_cm: float, gancho_cm: float, ganchos: int) -> int:
    return int(math.ceil(round(reto_cm + ganchos * gancho_cm, 1) - 1e-9))


def armar(escada, cobrimento: float, par: ParametrosEscada = ParametrosEscada()) -> ArmacaoEscada:
    """Armação de partida da escada lisa `escada` (`modelo.Escada`) com o cobrimento `cobrimento` (m)."""
    if es.tipo(escada) != "Lisa":
        raise ForaDoArranjo(f"{escada.nome}: só a escada lisa tem arranjo (D-266)")
    if es.indice_do_patamar(escada) is not None or len(es.trechos_da_linha(escada)) != 1:
        raise ForaDoArranjo(f"{escada.nome}: lance com patamar ou pisos diferentes ainda não tem arranjo (P.6g4)")
    h, b, c = float(escada.espessura), float(escada.largura), float(cobrimento)
    if h - 2 * c <= 0 or b - 2 * c <= 0:
        raise ForaDoArranjo(f"{escada.nome}: espessura ou largura menor que dois cobrimentos")
    L, u = es.comprimento(escada), es.um_sobre_cos(escada)
    gancho = _cm(h - 2 * c)
    n_larg = _n(b - 2 * c, par.espacamento_principal)
    reto1 = _cm((L - 2 * c) * u)
    n1 = PecaEscada(1, "inferior", par.bitola_principal, par.espacamento_principal, n_larg, reto1, gancho,
                    _comprimento(reto1, gancho, 2))
    reto2 = _cm(par.fracao_negativa * L * u)
    n2 = PecaEscada(2, "negativa", par.bitola_negativa, par.espacamento_negativa,
                    2 * _n(b - 2 * c, par.espacamento_negativa), reto2, gancho, _comprimento(reto2, gancho, 2))
    sd = par.espacamento_distribuicao
    n_dist = _n(reto1 / 100.0, sd) + 2 * _n(reto2 / 100.0, sd)
    reto3 = _cm(b - 2 * c)
    n3 = PecaEscada(3, "distribuicao", par.bitola_distribuicao, sd, n_dist, reto3, 0.0, _comprimento(reto3, 0.0, 0))
    return ArmacaoEscada(escada.nome, b, h, c, L, es.subida(escada), u, [n1, n2, n3])


def cobrimento_da_escada(edificio) -> float:
    """m: o do usuário no edifício para "laje"; senão o nominal da Tabela 7.2 (linha laje) pela CAA e pela edição do
    edifício, como o `pilares.dimensionamento.cobrimento_do_pilar` (a escada lisa é uma laje inclinada)."""
    usuario = getattr(edificio, "cobrimentos_usuario", {}).get("laje")
    if usuario is not None:
        return float(usuario) / 1000.0
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    c = cobrimento_nominal(edificio.caa, "laje", edificio.norma, controle_rigoroso=edificio.controle_rigoroso)
    return c.valor / 1000.0


def documentos(edificio, pavimento) -> tuple[list, list[str]]:
    """Os documentos de armação das escadas lisas do pavimento, com o multiplicador das repetições do pavimento (a
    prancha de escada do escritório escreve «(X14)» no pavimento tipo de 14 andares); as que estão fora do arranjo
    vão para os avisos."""
    from estructo.aplicacoes import escada_desenho as ed
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    c = cobrimento_da_escada(edificio)
    docs, avisos = [], []
    for e in getattr(pavimento, "escadas", []):
        try:
            doc = ed.documento(e, armar(e, c))
        except ForaDoArranjo as erro:
            avisos.append(str(erro))
            continue
        doc.multiplicador = max(1, int(getattr(pavimento, "repeticoes", 1) or 1))
        marcar_multiplicador(doc)              # «6X» ao lado do nome, como o «14X» da referência (P.7q)
        docs.append(doc)
    return docs, avisos
