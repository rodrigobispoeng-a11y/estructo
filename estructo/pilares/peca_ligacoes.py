"""O pilar pré-moldado onde as vigas chegam (PRE.13b, D-2977 e D-2978): a face atrás do consolo e o cintamento do topo. Sem Qt; m, kN, MPa, áreas em m².

- Face (NBR 9062:2017, 7.3.3.14): as barras longitudinais da face de que o consolo sai têm pelo menos a área do tirante dele.
- Topo (6.2.3): a viga que assenta no topo entra por uma área menor que a do pilar e abre o concreto. Em cada direção,
  As = γn·(0,25·Σ Fd·(1 − a/lado) + Hd)/fyd, com a expressão de Mörsch (D-250) e Hd só na direção da viga. Os estribos dão As na altura
  h1 = menor lado, com 2/3 no terço de cima. Contam só os dois ramos do estribo, sem os grampos (CONSERVADOR).
- Almofada no topo (7.2.1.6, D-3626): a reação em serviço, Fd/1,4, na almofada recuada das bordas, até 7 MPa na simples.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.fundacoes.blocos.uma_estaca import FATOR_FENDILHAMENTO
from estructo.unidades import mm_para_m

FYD_MAX = 435.0                                     # MPa
BITOLAS = (5.0, 6.3, 8.0, 10.0, 12.5)               # mm
ESPACAMENTOS = (15.0, 12.5, 10.0, 7.5, 5.0)         # cm
GAMA_F = 1.4                                        # da reação de cálculo para a de serviço, como no consolo
RECUO_MINIMO = 0.03                                 # m, da almofada à borda (6.2.3): 1,5 vez o cobrimento e pelo menos isto


@dataclass(frozen=True)
class TiranteNaFace:
    consolo: str
    eixo: str                       # "x" ou "y": o eixo da seção para onde o consolo sai
    area: float                     # m², a calculada


@dataclass(frozen=True)
class VigaNoTopo:
    viga: str
    fd: float                       # kN, reação de cálculo
    eixo: str                       # "x" ou "y": o eixo da seção ao longo do qual a viga chega
    contato: float                  # m, do encontro da viga com o topo, ao longo dela
    largura: float                  # m, do encontro, de través


@dataclass(frozen=True)
class LigacoesDoPilar:
    tirantes: tuple[TiranteNaFace, ...] = ()
    topo: tuple[VigaNoTopo, ...] = ()
    avisos: tuple[str, ...] = ()
    bainhas: tuple = ()             # `modelo.bainhas_da_capa.BainhaDaCapa`, da armadura da capa que passa por ele
    consolos: tuple = ()            # (id, nome, `ResultadoConsolo`) dos que dimensionam, para «Ferros em 3D» (PRE.13f)
    esperas: tuple = ()             # `lajes.diafragma_armadura.EsperaDoTopo`, que ligam o topo dele à capa do piso (PRE.23o)


@dataclass(frozen=True)
class Cintamento:
    altura: float                   # m, h1
    fendilhamento: tuple[float, float]        # kN, nas direções x e y
    hd: tuple[float, float]         # kN
    gama_n: float
    area: float                     # m², a maior das duas direções
    phi: float                      # mm
    espacamento_cm: float
    adotada: float                  # m², dos estribos em h1
    no_terco: float                 # m², dos estribos no terço de cima

    @property
    def atende(self) -> bool:
        return self.adotada >= self.area * (1.0 - 1e-9) and self.no_terco >= 2.0 / 3.0 * self.area * (1.0 - 1e-9)


@dataclass(frozen=True)
class ContatoNoTopo:
    viga: str
    fk: float                       # kN, a reação em serviço
    a: float                        # m, da almofada, ao longo da viga
    b: float                        # m, de través
    limite: float                   # MPa

    @property
    def tensao(self) -> float:
        """MPa; infinita quando não sobra lugar para a almofada."""
        area = self.a * self.b
        return self.fk / area / 1000.0 if area > 0.0 else math.inf

    @property
    def atende(self) -> bool:
        return self.tensao <= self.limite * (1.0 + 1e-9)


def _area(phi: float) -> float:
    return math.pi * mm_para_m(phi) ** 2 / 4.0


def area_da_face(arranjo, eixo: str) -> float:
    """m² das barras da face perpendicular ao `eixo`, cantos incluídos."""
    n = arranjo.ny if eixo == "x" else arranjo.nx
    return 2.0 * _area(arranjo.phi_canto) + (n - 2) * _area(arranjo.bitola_mm)


def pior_da_face(tirantes) -> list[TiranteNaFace]:
    """O consolo de maior tirante de cada direção da seção."""
    return [max(dele, key=lambda t: t.area) for eixo in ("x", "y") if (dele := [t for t in tirantes if t.eixo == eixo])]


def faces_fracas(arranjo, tirantes) -> list[tuple[TiranteNaFace, float]]:
    """[(tirante, área da face)] do pior consolo de cada direção em que a face tem menos aço que o tirante."""
    return [(t, area) for t in pior_da_face(tirantes) if (area := area_da_face(arranjo, t.eixo)) < t.area * (1.0 - 1e-9)]


def _camadas(altura: float, cobrimento: float, s_cm: float) -> int:
    """Estribos em `altura` a partir do topo, com o primeiro no cobrimento."""
    return 0 if altura < cobrimento else math.floor((altura - cobrimento) * 100.0 / s_cm + 1e-9) + 1


def recuo_da_almofada(cobrimento: float) -> float:
    """m, da borda do encontro até a almofada (6.2.3)."""
    return max(1.5 * cobrimento, RECUO_MINIMO)


def contatos(vigas, cobrimento: float, limite: float) -> list[ContatoNoTopo]:
    """A tensão na almofada de cada viga que assenta no topo; `limite` em MPa, 0 não confere."""
    recuo = recuo_da_almofada(cobrimento)
    return [ContatoNoTopo(v.viga, v.fd / GAMA_F, *(max(m - 2.0 * recuo, 0.0) for m in (v.contato, v.largura)), limite)
            for v in vigas if v.fd > 0.0] if limite > 0.0 else []


def cintar(b: float, h: float, vigas, *, cobrimento: float, estribo_mm: float, espacamento_cm: float, fracao_hd: float, gama_n: float,
           fyk: float = 500.0) -> Cintamento | None:
    """O cintamento do topo do pilar b (x) × h (y): a menor bitola, a partir da do estribo da peça, com o maior espaçamento que dá a área, nunca
    acima do que a peça já tem ali. Sem viga no topo, None. Quando nem a maior bitola a cada 5 cm dá a área, sai ela, e `atende` é falso."""
    if not vigas:
        return None
    recuo = recuo_da_almofada(cobrimento)
    fendilhamento, hd = {"x": 0.0, "y": 0.0}, {"x": 0.0, "y": 0.0}
    for v in vigas:
        outro = "y" if v.eixo == "x" else "x"
        for eixo, medida in ((v.eixo, v.contato), (outro, v.largura)):
            almofada = max(medida - 2.0 * recuo, 0.0)
            fendilhamento[eixo] += FATOR_FENDILHAMENTO * v.fd * (1.0 - almofada / (b if eixo == "x" else h))
        hd[v.eixo] = max(hd[v.eixo], fracao_hd * v.fd)              # as vigas opostas puxam para lados opostos: a tração não se soma
    fyd = min(fyk / 1.15, FYD_MAX) * 1000.0
    area = gama_n * max(fendilhamento[k] + hd[k] for k in ("x", "y")) / fyd
    altura = min(b, h)
    bitolas = [x for x in BITOLAS if x > estribo_mm + 1e-9]
    passos = [espacamento_cm, *(s for s in ESPACAMENTOS if s < espacamento_cm - 1e-9)]
    for phi in (estribo_mm, *bitolas):
        for s in passos:
            c = Cintamento(altura, tuple(fendilhamento.values()), tuple(hd.values()), gama_n, area, phi, s,
                           2.0 * _area(phi) * _camadas(altura, cobrimento, s), 2.0 * _area(phi) * _camadas(altura / 3.0, cobrimento, s))
            if c.atende:
                return c
    return c
