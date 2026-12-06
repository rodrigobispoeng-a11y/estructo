"""Armadura de fretagem atrás das placas de ancoragem da viga protendida (Eng. Rodrigo, 27/11/2026: «falta o detalhe
de armadura de fretagem»; «a fretagem deve ser gancho em U atrás da placa»).

Cálculo (NBR 6118:2023, 21.2.3: região de introdução da protensão por bielas e tirantes, fendilhamento anelar de cada
ancoragem): modelo do prisma simétrico de Leonhardt (Leonhardt & Mönnig, «Construções de Concreto», vol. 2, cap. 3,
1978; Fusco, «Técnica de Armar as Estruturas de Concreto», 1995, cap. 13), em cada direção transversal da placa:

    Tbd = 0,25 · Pd · (1 − a / a1)

- a: lado da placa na direção (13 cm em pé na vertical, 5,6 cm na horizontal; deitada ao contrário);
- a1: lado do prisma simétrico na direção = o menor entre a distância ao eixo da placa vizinha na mesma fila e o
  dobro da distância do eixo à face do concreto;
- Pd = γp · P0, com P0 = σpi · Ap a força na saída do macaco (σpi do critério `protensao_frac_fptk`) e γp = 1,2
  (NBR 6118:2023, 17.2.4.3 / tabela 11.1, protensão desfavorável): HIPÓTESE CONSERVADORA para a passiva também,
  que recebe a mesma força (D-536);
- As = Tbd / fyd, fyd = fyk / 1,15 (CA-50), distribuída de 0,1·a1 a a1 atrás da placa (Leonhardt), com no mínimo
  `MIN_GRAMPOS` grampos U por direção (construtivo, D-536). Cada grampo U atravessa o plano de fendilhamento com as
  duas pernas: 2·Aφ por grampo.

Unidades: cm, kN, kN/cm².
"""
from __future__ import annotations

import math
from dataclasses import dataclass

GAMA_P = 1.2                 # NBR 6118:2023, tabela 11.1 (protensão desfavorável no ELU local); hipótese, D-536
FYK = 50.0                   # kN/cm², CA-50
GAMA_S = 1.15
PHI_PADRAO = 10.0            # mm, grampo de fretagem (critério `protensao_fretagem_phi`, D-536)
MIN_GRAMPOS = 2              # construtivo por direção (D-536)
AP_CORDOALHA = 0.987         # cm², CP190 RB 12,7 (NBR 7483:2021, tabela 2)
FPTK = 190.0                 # kN/cm², CP190


@dataclass(frozen=True)
class Direcao:
    nome: str                # "vertical" ou "horizontal"
    a: float                 # lado da placa (cm)
    a1: float                # lado do prisma simétrico (cm)
    tbd: float               # kN
    as_nec: float            # cm²
    n_grampos: int
    posicoes: tuple          # distâncias (cm) atrás da face de apoio da placa, de cada grampo


@dataclass(frozen=True)
class FretagemDaPlaca:
    indice: int              # índice da ancoragem no `modelo_3d`
    pd: float                # kN
    phi: float               # mm
    direcoes: tuple          # (vertical, horizontal)


def area_barra(phi_mm: float) -> float:
    return math.pi * (phi_mm / 10.0) ** 2 / 4.0


def forca_p0(frac_fptk: float = 0.70, ap: float = AP_CORDOALHA, fptk: float = FPTK) -> float:
    """P0 = σpi · Ap (kN), σpi = frac · fptk (o limite de 9.6.1.2.1 já vem aplicado no critério)."""
    return frac_fptk * fptk * ap


def tracao_de_fendilhamento(pd: float, a: float, a1: float) -> float:
    """Leonhardt: Tbd = 0,25 · Pd · (1 − a/a1); zero se a placa ocupa todo o prisma."""
    if a1 <= a:
        return 0.0
    return 0.25 * pd * (1.0 - a / a1)


def _prisma(ancs: list[dict], k: int, eixo: str, limite: float) -> float:
    """Lado do prisma simétrico da placa k na direção `eixo` («y» vertical, «z» horizontal), no plano da face."""
    an = ancs[k]
    outro = "z" if eixo == "y" else "y"
    c = an[eixo]
    lado = 2.0 * min(c, limite - c)
    for j, b in enumerate(ancs):
        if j == k or b["x"] != an["x"]:
            continue
        if abs(b[outro] - an[outro]) < 1.0 and abs(b[eixo] - c) > 1e-6:      # mesma fila na direção
            lado = min(lado, abs(b[eixo] - c))
    return lado


def _lados_da_placa(an: dict) -> tuple[float, float]:
    """(vertical, horizontal) da placa: em pé 13 × 5,6; deitada 5,6 × 13."""
    from estructo.protensao.vigacalc import protensao_detalhe as pd
    if an.get("deitada"):
        return pd.PLACA_LARGURA, pd.PLACA_ALTURA
    return pd.PLACA_ALTURA, pd.PLACA_LARGURA


def posicoes(n: int, a1: float) -> tuple:
    """n grampos de 0,1·a1 a a1 atrás da placa, igualmente espaçados (um só: no meio da faixa)."""
    u0, u1 = 0.1 * a1, a1
    if n == 1:
        return (round((u0 + u1) / 2, 2),)
    return tuple(round(u0 + (u1 - u0) * i / (n - 1), 2) for i in range(n))


def dimensionar(m: dict, frac_fptk: float = 0.70, phi: float = PHI_PADRAO, gama_p: float = GAMA_P,
                min_grampos: int = MIN_GRAMPOS) -> list[FretagemDaPlaca]:
    """Fretagem de cada placa do `modelo_3d` da viga (`protensao.cabos.modelo_3d`)."""
    ancs = m["ancoragens"]
    pd_ = gama_p * forca_p0(frac_fptk)
    fyd = FYK / GAMA_S
    a2 = 2.0 * area_barra(phi)
    saida = []
    for k, an in enumerate(ancs):
        av, ah = _lados_da_placa(an)
        dirs = []
        for nome, a, eixo, limite in (("vertical", av, "y", m["h"]), ("horizontal", ah, "z", m["bw"])):
            a1 = _prisma(ancs, k, eixo, limite)
            t = tracao_de_fendilhamento(pd_, a, a1)
            as_nec = t / fyd
            n = max(min_grampos, math.ceil(as_nec / a2 - 1e-9))
            dirs.append(Direcao(nome, a, a1, t, as_nec, n, posicoes(n, max(a1, a))))
        saida.append(FretagemDaPlaca(k, pd_, phi, tuple(dirs)))
    return saida


# ------------------------------------------------------------------ geometria (detalhe genérico do escritório)
# «DETALHE GENÉRICO DAS ANCORAGENS» (Eng. Rodrigo, 27/11/2026, 00h07 Cuiabá): grampo U vertical (no plano da
# elevação) Ø10 com a curva a 5 cm atrás da placa e as pernas de 25 cm voltadas para dentro da viga, de 3 cm do fundo a
# H − 3 (dentro do estribo); barras transversais Ø10 nos cantos de dentro do U: em cima, no canto e a 15 cm dele; embaixo,
# no canto e a 15 cm dele (06/12/2026: 4 por U). Um U entre cada coluna de placas e um de cada lado do grupo (D-536).
PHI_U = 10.0                 # mm
ATRAS_DA_PLACA = 5.0         # cm da face interna da placa (u = 5,62 da face da viga) até o eixo da curva do U
PERNA_U = 25.0               # cm, da curva até a ponta da perna
TRANSVERSAL_A = 15.0         # cm da curva até a 2ª barra transversal de cima
CAPA = 1.5                   # cm, capa da monocordoalha (`protensao_3d.D_CAPA`)


def _u_placa() -> float:
    from estructo.protensao.vigacalc import protensao_3d as p3
    return p3.PLACA[1]


def zs_dos_grampos(ancs: list[dict], bw: float, limite: float, phi: float = PHI_U) -> list[float]:
    """z dos grampos U de uma ponta: no meio de cada folga entre colunas de placas e por fora das colunas da ponta,
    encostados na capa das cordoalhas delas, sempre do lado de dentro do estribo (`limite`)."""
    cols = sorted({round(a["z"], 2) for a in ancs})
    if not cols:
        return []
    meios = [(a + b) / 2 for a, b in zip(cols, cols[1:])]
    # o U de fora encosta na capa da cordoalha da coluna da ponta (abraça a coluna) e fica assim longe do canto do
    # estribo, onde a barra de canto e o gancho de 135° entram uns 5 cm na diagonal (9.4.6.1); dentro do estribo sempre
    lim_cord = CAPA / 2 + phi / 20 + 0.25
    dentro = limite + phi / 20 + 0.25
    z0 = max(cols[0] - lim_cord, dentro)
    z1 = min(cols[-1] + lim_cord, bw - dentro)
    zs = [z0, *meios, z1]
    return [round(z, 2) for z in zs]


def geometria(m: dict, cobrimento: float, phi_estribo: float, phi: float = PHI_U, phi_inf: float = 0.0,
              phi_sup: float = 0.0) -> dict:
    """Grampos U e barras transversais da fretagem nas pontas com placa, em cm do detalhe (x da face do 1º apoio, y do
    fundo, z da face esquerda): {"grampos": [{"ponta", "pontos": [(x, y, z), ...]}], "transversais": [...]}.
    Pontos pelo eixo da barra; as dobras saem do pino na colocação. As pernas do U ficam por dentro das barras
    longitudinais da passiva (`phi_inf`, `phi_sup` em mm, as maiores de cada face), apoiadas nelas, e as transversais
    por dentro dos cantos do U: nada cruza as barras da passiva (o «3» e o «H − 6» do detalhe genérico são o mínimo)."""
    L, bw, h = m["L"], m["bw"], m["h"]
    r = phi / 20.0
    dentro = cobrimento + phi_estribo / 10.0            # face interna do estribo
    y0 = dentro + phi_inf / 10.0 + r                       # eixos das pernas, por dentro das longitudinais
    y1 = h - dentro - phi_sup / 10.0 - r
    grampos, transv = [], []
    for ponta, x_face, s in (("ini", 0.0, 1.0), ("fim", L, -1.0)):
        ancs = [a for a in m["ancoragens"] if abs(a["x"] - x_face) < 1e-6]
        if not ancs:
            continue
        xb = x_face + s * (_u_placa() + ATRAS_DA_PLACA)
        xp = xb + s * PERNA_U
        for z in zs_dos_grampos(ancs, bw, dentro, phi):
            grampos.append({"ponta": ponta, "pontos": [(xp, y0, z), (xb, y0, z), (xb, y1, z), (xp, y1, z)]})
        z0, z1 = dentro + r, bw - dentro - r
        d = 2 * r                                          # tangente por dentro da perna do U
        # no canto, a transversal encosta por dentro da dobra (raio interno = pino/2, NBR 6118 9.4.2.3), na
        # bissetriz: centro a pino/2 − φ/2 do centro da dobra (como a barra no canto do estribo)
        from estructo.vigas import armacao as am
        pino = am.pino(phi) * phi / 10.0                   # cm (diâmetro do pino)
        R = pino / 2 + r                                   # raio do eixo da dobra
        e = (pino / 2 - r) / math.sqrt(2.0)                # do centro da dobra até a transversal, por eixo
        cx = R - e                                         # do canto teórico (eixos) até a transversal
        # pelo menos 4 transversais por U (Eng. Rodrigo, 06/12/2026: «deixe pelo menos 4 ferros N8 para cada U»): os 2
        # cantos e, nas duas pernas, a 15 cm da curva (antes só a de cima)
        for x, y in ((xb + s * cx, y1 - cx), (xb + s * TRANSVERSAL_A, y1 - d), (xb + s * cx, y0 + cx),
                     (xb + s * TRANSVERSAL_A, y0 + d)):
            transv.append({"ponta": ponta, "pontos": [(x, y, z0), (x, y, z1)]})
    return {"phi": phi, "grampos": grampos, "transversais": transv}


def verificar(dim: list[FretagemDaPlaca], geo: dict) -> list[str]:
    """Avisos quando os grampos U do detalhe genérico não cobrem a tração vertical das placas de uma fila (soma das
    placas da fila contra os U da ponta, um ramo cada) — D-536."""
    avisos = []
    a1 = area_barra(geo["phi"])
    fyd = FYK / GAMA_S
    for ponta in ("ini", "fim"):
        n_u = sum(1 for g in geo["grampos"] if g["ponta"] == ponta)
        if not n_u:
            continue
        nec = max((d.direcoes[0].tbd for d in dim), default=0.0)
        cols = len({round(g["pontos"][0][2], 2) for g in geo["grampos"] if g["ponta"] == ponta}) - 1
        if cols * nec / fyd > n_u * a1 + 1e-9:
            avisos.append(f"Fretagem ({ponta}): {n_u} U ø{geo['phi']:g} não cobrem a tração de fendilhamento "
                          f"vertical da fila ({cols} placas × {nec:.1f} kN); aumentar a bitola")
    return avisos
