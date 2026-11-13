"""Catálogo de arranjos de armadura longitudinal e busca do arranjo de menor peso no lance (U.10b; D-228).

Primeira parte: seção retangular com armadura simétrica, mesma bitola em todas as barras, barras distribuídas por
igual em cada face com uma em cada canto (18.4.2.2). Um arranjo passa quando:
- o detalhamento passa em todas as verificações do U.10a (`verificacao.verificar_arranjo`, com As,mín da 17.3.5.3.1
  pelo maior Nd do lance);
- todas as seções de verificação do lance do U.9c (topo, base, intermediária, máximo de 1ª ordem e envoltória
  mínima) têm aproveitamento ≤ 1 com N constante (D-224).

Menor peso = menor área de aço (o comprimento é o mesmo no lance); empate fica com menos barras e, depois, com a
bitola maior. A uniformização entre lances vizinhos e as bitolas do escritório são critérios da D-228 (aberta):
aqui só a lista de bitolas é parâmetro, com as barras CA-50 da NBR 7480 a partir de 10 mm como padrão (18.4.2.1 pede
φ ≥ 10 mm; o φ ≤ bmín/8 elimina as grossas na verificação). Empate de área: menos barras, depois bitola maior e,
por fim, mais barras na face mais longa. A emenda por traspasse em cada lance é o padrão (17.3.5.3.2 com 2·As). L, U, vazadas e pilar-parede ficam para as próximas partes do U.10b.
Unidades: m, mm nas bitolas, kN e kN·m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.desenho.ferros import BITOLAS as _BITOLAS_NBR7480
from estructo.unidades import mm_para_m

BITOLAS_PADRAO = tuple(b for b in _BITOLAS_NBR7480["50A"] if b >= 10.0)   # 18.4.2.1: φ ≥ 10 mm


@dataclass(frozen=True)
class ArranjoRetangular:
    """`nx` barras em cada face paralela a x (as de y = ±h/2) e `ny` em cada face paralela a y, cantos incluídos."""
    nx: int
    ny: int
    bitola_mm: float

    @property
    def n_barras(self) -> int:
        return 2 * self.nx + 2 * (self.ny - 2)

    @property
    def area(self) -> float:
        return self.n_barras * math.pi * mm_para_m(self.bitola_mm) ** 2 / 4.0

    def descricao(self) -> str:
        return f"{self.n_barras} φ {self.bitola_mm:g} ({self.nx} por face em x, {self.ny} por face em y)"

    def barras(self, b: float, h: float, *, cobrimento: float, estribo_mm: float, aco=None):
        """Barras na seção b (em x) × h (em y) centrada na origem: eixo a c + φt + φl/2 das faces."""
        from estructo.concreto.secao import Barra

        d = cobrimento + mm_para_m(estribo_mm) + mm_para_m(self.bitola_mm) / 2.0
        ax, ay = b / 2.0 - d, h / 2.0 - d
        if ax <= 0.0 or ay <= 0.0:
            raise ValueError("a seção não comporta o cobrimento, o estribo e a barra")
        xs, ys = np.linspace(-ax, ax, self.nx), np.linspace(-ay, ay, self.ny)
        pos = [(float(x), y) for y in (-ay, ay) for x in xs] + [(x, float(y)) for x in (-ax, ax) for y in ys[1:-1]]
        kw = {} if aco is None else {"aco": aco}
        return [Barra(x, y, self.bitola_mm, **kw) for x, y in pos]


def catalogo_retangular(b: float, h: float, *, bitolas=BITOLAS_PADRAO, cobrimento: float = 0.03,
                        estribo_mm: float = 5.0, dmax_agregado_mm: float = 19.0) -> list[ArranjoRetangular]:
    """Arranjos que cabem com o espaçamento livre mínimo da 18.4.2.2 (máx(20 mm, φ, 1,2·dmáx)), em ordem de peso."""
    out = []
    for phi in bitolas:
        d = cobrimento + mm_para_m(estribo_mm) + mm_para_m(phi) / 2.0
        livre = mm_para_m(max(20.0, phi, 1.2 * dmax_agregado_mm))
        vx, vy = b - 2.0 * d, h - 2.0 * d
        if vx <= 0.0 or vy <= 0.0:
            continue
        nmx = math.floor(vx / (livre + mm_para_m(phi)) + 1e-9) + 1
        nmy = math.floor(vy / (livre + mm_para_m(phi)) + 1e-9) + 1
        out += [ArranjoRetangular(nx, ny, phi) for nx in range(2, nmx + 1) for ny in range(2, nmy + 1)]
    longa_x = b >= h
    return sorted(out, key=lambda a: (round(a.area, 12), a.n_barras, -a.bitola_mm,
                                      -(a.nx if longa_x else a.ny)))


@dataclass(frozen=True)
class Escolha:
    arranjo: ArranjoRetangular
    secao: object                    # SecaoConcreto com as barras do arranjo
    resultado: object                # secoes_lance.ResultadoLance
    recusados: tuple[tuple[ArranjoRetangular, str], ...]   # mais leves que o escolhido, com a razão


class SemArranjo(ValueError):
    """Nenhum arranjo do catálogo passa (a razão do mais pesado vai na mensagem)."""


def _primeira_falha_de_secao(secao, secoes) -> str | None:
    """Razão da primeira seção do lance que não passa, ou None; uma varredura por N e parada na primeira falha."""
    from collections import defaultdict

    from estructo.concreto.secao.elu import aproveitamentos_n_constante

    grupos = defaultdict(list)
    for s in secoes:
        grupos[s.n].append(s)
    for n, ss in grupos.items():
        for s, u in zip(ss, aproveitamentos_n_constante(secao, n, [(s.mx, s.my) for s in ss])):
            if u > 1.0 + 1e-9:
                return f"{s.estacao} ({s.combinacao}): aproveitamento {u:.3f} > 1"
    return None


def menor_arranjo(lance, esforcos, rotacao: float, *, metodo: str, bitolas=BITOLAS_PADRAO, cobrimento: float = 0.03,
                  estribo_mm: float = 5.0, dmax_agregado_mm: float = 19.0, emenda_traspasse: bool = True,
                  fator_vertice: float = 1.25, **kw_lance) -> Escolha:
    """Arranjo de menor peso do catálogo que passa no detalhamento (U.10a) e em todas as seções do lance (U.9c).

    `lance.secao` dá o concreto e o contorno (retângulo b × h centrado, b em x, lidos da própria seção); as barras
    dela são ignoradas. Contorno que não seja esse retângulo é recusado.
    Com o N-M-1/r as seções dependem da armadura e são refeitas por arranjo; com os outros métodos do pilar-padrão
    são calculadas uma vez. `kw_lance` vai para `secoes_lance.analisar_lance_pilar_padrao`."""
    from estructo.pilares.obliqua import METODO_NM1R
    from estructo.pilares.pilar_padrao import ForaDoDominio
    from estructo.pilares.secoes_lance import (
        _retangulo_simetrico,
        analisar_lance_pilar_padrao,
        verificar_secoes_lance,
    )
    from estructo.pilares.verificacao import verificar_arranjo

    if not _retangulo_simetrico(replace(lance.secao, barras=[]))[0]:
        raise ValueError("a busca do U.10b1 é só para seção retangular centrada (outras no U.10b2)")
    ext = lance.secao.extremos()
    b, h = float(ext[:, 0].max() - ext[:, 0].min()), float(ext[:, 1].max() - ext[:, 1].min())

    def com(arr):
        s = replace(lance.secao, barras=arr.barras(b, h, cobrimento=cobrimento, estribo_mm=estribo_mm))
        return s, replace(lance, secao=s)

    cat = catalogo_retangular(b, h, bitolas=bitolas, cobrimento=cobrimento, estribo_mm=estribo_mm,
                              dmax_agregado_mm=dmax_agregado_mm)
    if not cat:
        raise SemArranjo("nenhum arranjo cabe na seção")
    secoes = None
    if metodo != METODO_NM1R:                    # Md,tot não depende da armadura
        _, la0 = com(cat[0])
        secoes, _ = analisar_lance_pilar_padrao(la0, esforcos, rotacao, metodo=metodo, verificar=False, **kw_lance)
    nd = max((s.n for s in secoes), default=0.0) if secoes is not None else None
    recusados = []
    for arr in cat:
        sec, la = com(arr)
        if secoes is None or metodo == METODO_NM1R:
            try:
                ss, _ = analisar_lance_pilar_padrao(la, esforcos, rotacao, metodo=metodo, verificar=False, **kw_lance)
            except ForaDoDominio as erro:        # o N-M-1/r recusa esta armadura
                recusados.append((arr, f"2ª ordem: {erro}"))
                continue
            nd_arr = max((s.n for s in ss), default=0.0)
        else:
            ss, nd_arr = secoes, nd
        det = verificar_arranjo(sec, [("Nd", nd_arr, 0.0, 0.0)], dmax_agregado_mm=dmax_agregado_mm,
                                emenda_traspasse=emenda_traspasse, cobrimento=cobrimento, estribo_mm=estribo_mm,
                                aproveitamento=False, fator_vertice=fator_vertice)
        falha = next((v for v in det if not v.ok), None)
        if falha is not None:
            recusados.append((arr, f"{falha.item}: {falha.porque}"))
            continue
        razao = _primeira_falha_de_secao(sec, ss)
        if razao is not None:
            recusados.append((arr, razao))
            continue
        return Escolha(arr, sec, verificar_secoes_lance(sec, ss), tuple(recusados))
    raise SemArranjo(f"nenhum dos {len(cat)} arranjos passa; o mais pesado: {recusados[-1][1]}")
