"""Projeto de estruturas de concreto em situação de incêndio (NBR 15200). Sem Qt e sem o modelo do edifício: só as
dimensões mínimas do método tabular (8.2) e o tempo de resistência ao fogo do método analítico de pilares (8.3).

Itens e números da edição de 2012. A edição de 2024 foi publicada como revisão de texto, sem mudar critérios, fórmulas
nem valores das tabelas (D-2770). As tabelas de pilares da edição de 2004, por μfi, ficam disponíveis como escolha
(critério `incendio_pilares_metodo`): são as que muitos projetos antigos usaram.

Medidas em mm e tempos em min, como na norma (as conversões ficam em `estructo.incendio`).
"""
from __future__ import annotations

from dataclasses import dataclass

TRRF_TABELADO = (30, 60, 90, 120, 180)

# 8.2.1, Tabelas 4 (biapoiada) e 5 (contínua ou de pórtico): ((bmín, c1), ...) por TRRF
VIGA_BIAPOIADA = {30: ((80, 25), (120, 20), (160, 15), (190, 15)),
                  60: ((120, 40), (160, 35), (190, 30), (300, 25)),
                  90: ((140, 60), (190, 45), (300, 40), (400, 35)),
                  120: ((190, 68), (240, 60), (300, 55), (500, 50)),
                  180: ((240, 80), (300, 70), (400, 65), (600, 60))}
VIGA_CONTINUA = {30: ((80, 15), (160, 12)),
                 60: ((120, 25), (190, 12)),
                 90: ((140, 37), (250, 25)),
                 120: ((190, 45), (300, 35), (450, 35), (500, 30)),
                 180: ((240, 60), (400, 50), (550, 50), (600, 40))}
VIGA_BW_MIN = {30: 80, 60: 100, 90: 100, 120: 120, 180: 140}          # Tabelas 4 e 5, coluna bwmín
ACRESCIMO_LATERAL = 10.0          # 8.2.1: c1ℓ da barra de canto = c1 + 10 mm (uma camada, viga estreita)
_COLUNA_LATERAL = {False: 2, True: 1}      # índice da combinação que limita a viga estreita: 3ª da Tab. 4, 2ª da Tab. 5

# 8.2.2, Tabelas 6 a 8: h e c1 das lajes
LAJE_APOIADA = {30: (60, 10, 10, 10), 60: (80, 10, 15, 20), 90: (100, 15, 20, 30), 120: (120, 20, 25, 40),
                180: (150, 30, 40, 55)}    # (h, c1 com ℓy/ℓx ≤ 1,5; ≤ 2; > 2 ou uma direção)
LAJE_CONTINUA = {30: (60, 10), 60: (80, 10), 90: (100, 15), 120: (120, 20), 180: (150, 30)}
LAJE_LISA = {30: (150, 10), 60: (180, 15), 90: (200, 25), 120: (200, 35), 180: (200, 45)}

# Tabelas 9 a 11: nervuras ((bmín, c1), ...)
NERVURA_APOIADA = {30: ((80, 15),), 60: ((100, 35), (120, 25), (190, 15)), 90: ((120, 45), (160, 40), (250, 30)),
                   120: ((160, 60), (190, 55), (300, 40)), 180: ((220, 75), (260, 70), (410, 60))}
NERVURA_CONTINUA = {30: ((80, 10),), 60: ((100, 25), (120, 15), (190, 10)), 90: ((120, 35), (160, 25), (250, 15)),
                    120: ((160, 45), (190, 40), (300, 30)), 180: ((310, 60), (600, 50))}
NERVURA_UMA_DIRECAO = {30: ((80, 25), (100, 20)), 60: ((100, 45), (120, 40)), 90: ((130, 60), (150, 50)),
                       120: ((160, 65), (220, 50)), 180: ((220, 80),)}

# 8.2.3, Tabela 12 (uma face exposta) e Tabela 13 (pilar-parede: μfi → (uma face, duas faces))
PILAR_UMA_FACE = {30: (155, 25), 60: (155, 25), 90: (155, 25), 120: (175, 35), 180: (230, 55)}
PILAR_PAREDE = {30: {0.35: ((100, 10), (120, 10)), 0.7: ((120, 10), (120, 10))},
                60: {0.35: ((110, 10), (120, 10)), 0.7: ((130, 10), (140, 10))},
                90: {0.35: ((120, 20), (140, 10)), 0.7: ((140, 25), (170, 25))},
                120: {0.35: ((140, 25), (160, 25)), 0.7: ((160, 35), (220, 35))},
                180: {0.35: ((180, 40), (200, 45)), 0.7: ((210, 50), (270, 55))}}
# Edição de 2004, pilares com mais de uma face exposta: μfi → (bmín, c1)
PILAR_2004 = {30: {0.2: (190, 25), 0.5: (190, 25), 0.7: (190, 30)},
              60: {0.2: (190, 25), 0.5: (190, 35), 0.7: (250, 45)},
              90: {0.2: (190, 30), 0.5: (300, 45), 0.7: (450, 40)},
              120: {0.2: (250, 40), 0.5: (350, 45), 0.7: (450, 50)}}
PILAR_2004_UMA_FACE = {30: (140, 25), 60: (140, 25), 90: (155, 25), 120: (175, 35)}

EFICIENCIA_REVESTIMENTO = {"Cal e areia": 0.67, "Cimento e areia": 1.00}      # 8.2, sobre a espessura no c1
ACRESCIMO_PROTENDIDA_BARRA, ACRESCIMO_PROTENDIDA_CORDOALHA = 10.0, 15.0       # 8.2, no c1 das armaduras ativas


class ForaDaTabela(ValueError):
    """O TRRF, o μfi ou o elemento não está coberto pela tabela pedida."""


@dataclass(frozen=True)
class Minimo:
    """Dimensões mínimas para a dimensão que o elemento tem: `b` (ou h) e o c1 que ela pede."""
    b: float
    c1: float


def _linha(tabela: dict, trrf: int):
    try:
        return tabela[trrf]
    except KeyError:
        raise ForaDaTabela(f"TRRF de {trrf} min fora da tabela") from None


def c1_para_largura(combinacoes, b: float, interpolar: bool = True) -> Minimo:
    """c1 mínimo para a largura b, interpolado entre as combinações (8.2); sem interpolar, o da combinação de largura menor.
    Abaixo da menor largura a tabela não atende:
    volta a menor combinação. Acima da maior vale o c1 dela."""
    if b <= combinacoes[0][0]:
        return Minimo(float(combinacoes[0][0]), float(combinacoes[0][1]))
    for (b0, c0), (b1, c1) in zip(combinacoes, combinacoes[1:]):
        if b < b1 and not interpolar:
            return Minimo(float(combinacoes[0][0]), float(c0))
        if b <= b1:
            return Minimo(float(combinacoes[0][0]), c0 + (c1 - c0) * (b - b0) / (b1 - b0))
    return Minimo(float(combinacoes[0][0]), float(combinacoes[-1][1]))


def viga(trrf: int, b: float, continua: bool, interpolar: bool = True) -> Minimo:
    return c1_para_largura(_linha(VIGA_CONTINUA if continua else VIGA_BIAPOIADA, trrf), b, interpolar)


def viga_pede_acrescimo_lateral(trrf: int, b: float, continua: bool, camadas: int) -> bool:
    """8.2.1: uma camada e largura até a da coluna 3 da Tabela 4 (ou 2 da Tabela 5): barra de canto a c1 + 10 mm da
    face lateral."""
    linha = _linha(VIGA_CONTINUA if continua else VIGA_BIAPOIADA, trrf)
    return camadas == 1 and b <= linha[_COLUNA_LATERAL[continua]][0] + 1e-6


def laje_apoiada(trrf: int, lam: float, uma_direcao: bool = False) -> Minimo:
    """Tabela 6. `lam` = ℓy/ℓx."""
    h, c15, c20, c1d = _linha(LAJE_APOIADA, trrf)
    return Minimo(float(h), float(c1d if uma_direcao or lam > 2.0 + 1e-9 else c15 if lam <= 1.5 + 1e-9 else c20))


def laje_continua(trrf: int) -> Minimo:
    return Minimo(*map(float, _linha(LAJE_CONTINUA, trrf)))


def laje_lisa(trrf: int) -> Minimo:
    return Minimo(*map(float, _linha(LAJE_LISA, trrf)))


def nervura(trrf: int, b: float, continua: bool, uma_direcao: bool, interpolar: bool = True) -> Minimo:
    tabela = NERVURA_UMA_DIRECAO if uma_direcao else NERVURA_CONTINUA if continua else NERVURA_APOIADA
    return c1_para_largura(_linha(tabela, trrf), b, interpolar)


def pilar_uma_face(trrf: int, edicao_2004: bool = False) -> Minimo:
    return Minimo(*map(float, _linha(PILAR_2004_UMA_FACE if edicao_2004 else PILAR_UMA_FACE, trrf)))


def _por_mi(colunas: dict, mi: float) -> tuple[float, float]:
    """(bmín, c1) interpolados em μfi; abaixo do menor μfi vale o dele, acima do maior a tabela não cobre."""
    mis = sorted(colunas)
    if mi > mis[-1] + 1e-9:
        raise ForaDaTabela(f"μfi = {mi:.2f} acima de {mis[-1]:g}, o maior da tabela".replace(".", ","))
    if mi <= mis[0]:
        return tuple(map(float, colunas[mis[0]]))
    for m0, m1 in zip(mis, mis[1:]):
        if mi <= m1 + 1e-9:
            f = min((mi - m0) / (m1 - m0), 1.0)
            return tuple(a + (b - a) * f for a, b in zip(colunas[m0], colunas[m1]))
    raise AssertionError("inalcançável")


def pilar_parede(trrf: int, mi: float, faces: int = 2) -> Minimo:
    k = 0 if faces == 1 else 1
    return Minimo(*_por_mi({m: v[k] for m, v in _linha(PILAR_PAREDE, trrf).items()}, mi))


def pilar_2004(trrf: int, mi: float) -> Minimo:
    return Minimo(*_por_mi(_linha(PILAR_2004, trrf), mi))


def reducao_c1(razao_esforcos: float, razao_as: float) -> float:
    """8.2: Δc1 (mm) que se desconta do c1 da armadura em uma direção com folga: Sd,fi/Sd entre 0,4 e 0,7 e
    As,calc/As,ef entre 0,7 e 1,0. Acima desses limites não há desconto."""
    if razao_esforcos > 0.7 + 1e-9 or razao_as > 1.0 + 1e-9:
        return 0.0
    return max(0.0, 24.5 - 35.0 * max(razao_esforcos, 0.4) * max(razao_as, 0.7))


# ------------------------------------------------------------------------------- método analítico de pilares (8.3)
C1_MIN, C1_MAX, B_LINHA_MIN, B_LINHA_MAX = 25.0, 80.0, 190.0, 450.0       # mm
TAXA_MAX, EXCENTRICIDADE_MAX, LEF_MAX, GAMA_Z_MAX, GAMA_Z_NOS_FIXOS = 0.04, 0.15, 6.0, 1.3, 1.1


@dataclass(frozen=True)
class TempoPilar:
    """TRF de 8.3 com as parcelas."""
    r_mi: float
    r_a: float
    r_l: float
    r_b: float
    r_n: float
    b_linha: float

    @property
    def soma(self) -> float:
        return self.r_mi + self.r_a + self.r_l + self.r_b + self.r_n

    @property
    def trf(self) -> float:
        return 120.0 * (max(self.soma, 0.0) / 120.0) ** 1.8


def b_linha(area: float, b: float, h: float) -> float:
    """b′ (mm) de 8.3: `area` em mm², b e h a menor e a maior dimensão em mm."""
    return 2.0 * area / (b + h) if h <= 1.5 * b else 1.2 * b


def tempo_do_pilar(mi: float, c1: float, lef_fi: float, bl: float, n_barras: int) -> TempoPilar:
    """8.3: c1 e b′ em mm, ℓef,fi em m. Os limites de validade ficam em `limites_do_pilar`; aqui c1 acima de 80 mm entra
    como 80 (a favor da segurança)."""
    return TempoPilar(83.0 * (1.0 - mi), 1.60 * (min(c1, C1_MAX) - 30.0), 9.60 * (5.0 - lef_fi),
                      0.09 * bl if bl <= B_LINHA_MAX else 40.5, 12.0 if n_barras > 4 else 0.0, bl)


def limites_do_pilar(*, taxa: float, c1: float, bl: float, e: float, b: float, lef_fi: float,
                     gama_z: float | None) -> list[str]:
    """Condições de validade de 8.3 que o pilar não respeita (vazio: o método vale). e e b na mesma unidade."""
    fora = []
    if taxa > TAXA_MAX + 1e-9:
        fora.append(f"As/Ac = {100 * taxa:.1f} % acima de 4 %")
    if c1 < C1_MIN - 1e-6:
        fora.append(f"c1 = {c1:.0f} mm abaixo de 25 mm")
    if bl < B_LINHA_MIN - 1e-6:
        fora.append(f"b′ = {bl:.0f} mm abaixo de 190 mm")
    if e > EXCENTRICIDADE_MAX * b + 1e-9:
        fora.append(f"e/b = {e / b:.2f} acima de 0,15")
    if lef_fi > LEF_MAX + 1e-9:
        fora.append(f"ℓef,fi = {lef_fi:.2f} m acima de 6 m")
    if gama_z is not None and gama_z > GAMA_Z_MAX + 1e-9:
        fora.append(f"γz = {gama_z:.2f} acima de 1,3")
    return [t.replace(".", ",") for t in fora]
