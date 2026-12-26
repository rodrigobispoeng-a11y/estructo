"""Q.9e2: bloco sobre uma estaca, armação no modelo da prancha 005 do escritório (D-250). Sem Qt; kN, m; armaduras em
cm² e medidas das barras em cm.

Peças (D-250, regras deduzidas da prancha de 15/11/2026, privado/REF-PRANCHAS; hipóteses até a resposta):
- N1, estribos horizontais fechados de lado b − 2·c, de 6 cm acima do fundo a 4 cm abaixo do topo,
  n = ⌊(h − 10)/s⌋ + 1; comprimento 4·lado + 2·(5 + 5·φ);
- N2 (plano xz) e N3 (plano yz), estribos verticais fechados: 3 ø10 de cada, a 25 cm, largura b − 2c − 2φN1 − φv
  (D-436, BE4), altura N3 = h − 11
  e N2 = N3 − 2; comprimento 2·(largura + altura) + 23.

Cálculo do N1 (hipótese da D-250, regra 3): tração de fendilhamento da carga concentrada que desce do pilar ao bloco
(região de introdução de carga, NBR 6118:2023, 21.2), pela expressão clássica de Mörsch para a difusão de uma carga
concentrada em prisma (Leonhardt e Mönnig, Construções de concreto, vol. 2; Bastos, Blocos de fundação, UNESP,
bloco sobre uma estaca), T = 0,25·Nd·(1 − a/b), com a a dimensão do pilar e b a do bloco em cada direção (b do bloco, e
não o φ da estaca: dá T maior). Cada N1 fechado dá dois ramos por direção: n·2·Aφ ≥ T/fyd. Escolhe a menor bitola e,
nela, o maior espaçamento que atendem; mínimo construtivo ø5 C/25. Só a carga do pilar entra (a da estaca, de
φ menor contra o mesmo b, daria T menor). Os 23 cm de ganchos dos N2 e N3 são do modelo em ø10.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.fundacoes.blocos.armacao import ArmacaoBloco, Peca, _area, _mais_proximo, _numerar, _retangulo
from estructo.fundacoes.blocos.contrato import Bloco
from estructo.fundacoes.blocos.reacoes import ForaDoDominio

FATOR_FENDILHAMENTO = 0.25          # Mörsch: T = 0,25·N·(1 − a/b) (hipótese da D-250, regra 3)
HIPOTESE = ("bloco sobre uma estaca: medidas das peças e cálculo do N1 pelas hipóteses da D-250 (prancha 005 do "
            "escritório; fendilhamento T = 0,25·Nd·(1 − a/b))")


@dataclass(frozen=True)
class ParametrosUmaEstaca:
    fundo_n1: float = 6.0                   # cm acima do fundo do bloco (D-250, regra 1)
    topo_n1: float = 4.0                    # cm abaixo do topo
    bitolas_n1: tuple[float, ...] = (5.0, 6.3, 8.0, 10.0)
    espacamentos_n1: tuple[int, ...] = (25, 20, 15, 10)     # cm, do maior para o menor
    recuo_vertical: float = 4.0             # cm de cada lado: largura dos N2 e N3 = b − 8 (D-250, regra 2)
    desconto_n3: float = 11.0               # altura do N3 = h − 11
    desconto_n2: float = 2.0                # N2 = N3 − 2
    bitola_vertical: float = 10.0
    n_vertical: int = 3
    s_vertical: int = 25
    ganchos_vertical: int = 23              # cm, acréscimo dos ganchos dos estribos verticais de ø10 (modelo)
    gama_s: float = 1.15


@dataclass(frozen=True)
class Fendilhamento:
    tx: float                               # kN, tração na direção x
    ty: float
    as_nec: float                           # cm², máx(Tx, Ty)/fyd
    bitola: float                           # mm, N1 adotado
    espacamento: int                        # cm
    quantidade: int
    as_adotada: float                       # cm² por direção: n·2·Aφ


def ganchos_n1(phi: float) -> int:
    """Acréscimo dos ganchos do N1 (cm): 2·(5 + 5·φ), φ em cm (ø5 → 15, ø6.3 → 16, ø8 → 18, como a 005); em ø10, 23,
    o mesmo dos estribos verticais (BE4 do escritório, 22/11/2026: 5 N1 ø10 C=279 = 4·64 + 23; D-436)."""
    if phi >= 10.0 - 1e-9:
        return GANCHOS_10
    return int(math.floor(2 * (5 + 5 * phi / 10.0) + 0.5 + 1e-9))


GANCHOS_10 = 23                     # cm, ganchos de um estribo fechado de ø10 (005 e BE4 do escritório)


def n_estribos(h_cm: float, s: int, par: ParametrosUmaEstaca = ParametrosUmaEstaca()) -> int:
    return int(math.floor((h_cm - par.fundo_n1 - par.topo_n1) / s + 1e-9)) + 1


def fendilhamento(bloco: Bloco, nd: float, par: ParametrosUmaEstaca = ParametrosUmaEstaca()) -> Fendilhamento:
    if len(bloco.pilares) != 1:
        raise ForaDoDominio("fendilhamento do bloco sobre uma estaca: um pilar (D-250)")
    if nd < 0:
        raise ForaDoDominio("bloco sobre uma estaca tracionado: Nd < 0 fora do detalhe da D-250")
    x0, x1, y0, y1 = _retangulo(bloco)
    pilar = bloco.pilares[0].contorno()
    ax = max(x for x, _ in pilar) - min(x for x, _ in pilar)
    ay = max(y for _, y in pilar) - min(y for _, y in pilar)
    tx = FATOR_FENDILHAMENTO * nd * max(0.0, 1.0 - ax / (x1 - x0))
    ty = FATOR_FENDILHAMENTO * nd * max(0.0, 1.0 - ay / (y1 - y0))
    fyd = bloco.fyk / par.gama_s / 10.0                     # kN/cm², fyd = fyk/γs (NBR 6118, 12.4)
    as_nec = max(tx, ty) / fyd
    h = 100 * bloco.altura
    for phi in par.bitolas_n1:
        for s in par.espacamentos_n1:
            n = n_estribos(h, s, par)
            if n * 2 * _area(phi) >= as_nec - 1e-9:
                return Fendilhamento(tx, ty, as_nec, phi, s, n, n * 2 * _area(phi))
    raise ForaDoDominio(f"fendilhamento de {max(tx, ty):.0f} kN pede mais que ø{par.bitolas_n1[-1]:g} "
                        f"C/{par.espacamentos_n1[-1]} no N1: aumentar o bloco")


def armar(bloco: Bloco, nd: float, par: ParametrosUmaEstaca = ParametrosUmaEstaca()) -> tuple[ArmacaoBloco,
                                                                                               Fendilhamento]:
    """Armação do bloco sobre uma estaca para a maior normal de cálculo `nd` (kN) da envoltória."""
    if len(bloco.estacas) != 1 or len(bloco.pilares) != 1:
        raise ForaDoDominio("detalhe de bloco sobre uma estaca: um pilar e uma estaca (D-250)")
    x0, x1, y0, y1 = _retangulo(bloco)
    lx, ly, h, c = 100 * (x1 - x0), 100 * (y1 - y0), 100 * bloco.altura, 100 * bloco.cobrimento
    f = fendilhamento(bloco, nd, par)
    ax_, ay_ = _mais_proximo(lx - 2 * c), _mais_proximo(ly - 2 * c)
    n1 = Peca("estribo horizontal", f.bitola, f.quantidade, f.espacamento, (ax_, ay_, ax_, ay_, ganchos_n1(f.bitola)),
              as_req=f.as_nec / 2.0)               # por ramo: os dois ramos levam a tração
    h3 = _mais_proximo(h - par.desconto_n3)
    h2 = _mais_proximo(h3 - par.desconto_n2)
    # largura dos estribos verticais por dentro do N1: b − 2c − 2·φN1 − φv (D-436: dá 62 na 005, com N1 ø6.3, e 61
    # no BE4, com N1 ø10, nos dois blocos de 70 cm com c = 3)
    folga = 2 * c + 2 * f.bitola / 10.0 + par.bitola_vertical / 10.0
    b2 = _mais_proximo(lx - folga)
    b3 = _mais_proximo(ly - folga)
    n2 = Peca("estribo vertical x", par.bitola_vertical, par.n_vertical, None, (b2, h2, b2, h2, par.ganchos_vertical))
    n3 = Peca("estribo vertical y", par.bitola_vertical, par.n_vertical, None, (b3, h3, b3, h3, par.ganchos_vertical))
    return ArmacaoBloco(bloco.id, tuple(_numerar([n1, n2, n3])), (HIPOTESE,)), f
