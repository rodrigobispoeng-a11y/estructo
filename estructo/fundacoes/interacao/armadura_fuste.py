"""SE.8a: a armadura do fuste das estacas com os esforços do modelo conjunto. Sem Qt.

O dimensionamento é o do motor das estacas do escritório (`fundacalc.armadura`: NBR 6122:2022, Tabela 4, e NBR 6118, flexo-compressão ou
flexo-tração e cisalhamento da seção circular), em todas as combinações de ELU, nos modelos de molas mínimas e máximas e em cada nó do fuste. N, M
e V de um ponto são os da mesma combinação; M e V são as resultantes dos dois planos. Cada estaca sai com a sua armadura ou, pelo critério
`estacas_armadura_por`, o bloco inteiro com uma só (D-2798).

Para não verificar milhares de seções iguais, de cada nó só vão ao motor os pontos que podem governar: a envoltória convexa superior de
(N, M), porque MRd(N) é côncavo, e os cortantes sem outro maior com normal menor, separados pela parcela Vc do concreto (NBR 6118, 17.4.2.2):
na compressão ela cresce com N; na tração é constante com a linha neutra na seção e zero sem ela, o que depende de M.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.fundacoes.estacas.fundacalc import armadura as ar


@dataclass(frozen=True)
class Ponto:
    """Uma seção com esforços característicos (os de cálculo ÷ γf, que o motor volta a multiplicar)."""
    s: float                              # m, da cabeça
    z: float                              # m, da boca do furo
    n: float                              # kN, compressão positiva
    m: float                              # kN·m
    v: float                              # kN


@dataclass(frozen=True)
class _Winkler:
    nos: tuple[Ponto, ...]


@dataclass(frozen=True)
class ArmaduraDoFuste:
    adotada: ar.Armadura | None           # None: nenhum arranjo atende
    resultado: ar.ResultadoArmadura       # as verificações da adotada; sem ela, as do arranjo inicial
    do_topo: tuple[ar.Verificacao, ...] = ()                                    # SE.6d: contato do pilar e fretagem, no tubulão

    @property
    def verificacoes(self) -> list[ar.Verificacao]:
        """As da armadura; a carga admissível é a do modelo conjunto, com a média das sondagens."""
        return [v for v in self.resultado.verificacoes if not v.item.startswith(("Compressão: Fz", "Tração geotécnica"))] + list(self.do_topo)

    @property
    def texto(self) -> str:
        a = self.adotada
        if a is None:
            return "Não dimensiona"
        from estructo.unidades import formatar_numero as n
        return (f"{a.n_barras} ø{n(a.phi_l_mm, 1 if a.phi_l_mm % 1 else 0)} L = {n(a.comprimento_m, 2)} m, estribo "
                f"ø{n(a.phi_t_mm, 1 if a.phi_t_mm % 1 else 0)} " + (f"{a.n_topo} c/{n(a.s_topo_cm, 1 if a.s_topo_cm % 1 else 0)} no topo e " if a.n_topo else "")
                + f"c/{n(a.s_cm, 0)}")


def pontos_do_fuste(esforcos, topo: float, gama_f: float) -> list[Ponto]:
    """Os nós de um fuste numa combinação de cálculo: normal e cortante são os maiores dos dois trechos vizinhos (a normal, também o menor)."""
    vx, vy = np.abs(esforcos.vx), np.abs(esforcos.vy)
    v, m = np.hypot(vx, vy), np.hypot(esforcos.mx, esforcos.my)
    saida = []
    for i, z in enumerate(esforcos.z):
        vizinhos = range(max(i - 1, 0), min(i, len(v) - 1) + 1)
        for n in {float(esforcos.n[k]) for k in vizinhos}:
            saida.append(Ponto(float(z), topo + float(z), n / gama_f, float(m[i]) / gama_f, max(float(v[k]) for k in vizinhos) / gama_f))
    return saida


def que_governam(pontos, d: float) -> list[Ponto]:
    """Dos `pontos` de uma mesma seção circular de diâmetro `d` (m), os que podem dar o maior M/MRd ou o maior V/VRd."""
    ordem = sorted(pontos, key=lambda p: (p.n, -p.m))
    cima: list[Ponto] = []
    for p in ordem:
        if cima and p.n - cima[-1].n < 1e-9:
            continue
        while len(cima) > 1 and ((cima[-1].m - cima[-2].m) * (p.n - cima[-2].n) <= (p.m - cima[-2].m) * (cima[-1].n - cima[-2].n)):
            cima.pop()
        cima.append(p)
    cortante, maior = [], {}
    for p in sorted(pontos, key=lambda p: (p.n, -p.v)):
        regime = "compressão" if p.n >= 0.0 else "tração com linha neutra" if p.m > abs(p.n) * d / 8.0 else "tração"
        if p.v > maior.get(regime, -1.0) + 1e-9:
            cortante.append(p)
            maior[regime] = p.v
    return list(dict.fromkeys(cima + cortante))


def dimensionar(res, par, casos, nk_max: float, nk_min: float, comprimento: float, cobrimento_cm: float = ar.COBRIMENTO_PADRAO_CM,
                bitolas=None, barras_min: int = 6, do_topo=None, bitolas_estribo=None) -> ArmaduraDoFuste:
    """`res`: a estaca calculada (`fundacalc.calculo.Resultado`). `casos`: [`EsforcosFuste` de cálculo], da estaca ou de todas as do bloco. `nk_max` e
    `nk_min` (kN): as cargas características da cabeça; com tração a armadura vai até a ponta. `comprimento` (m): o mínimo da gaiola.
    `bitolas`: as longitudinais permitidas (None: todas as do motor). `do_topo` (`topo_tubulao.Topo`): no tubulão, a fretagem entra nos estribos."""
    gama_f, topo = par.tipos[res.estaca.tipo]["gama_f"], res.estaca.topo
    por_no: dict[float, list[Ponto]] = {}
    fim = comprimento
    for e in casos:
        nos = pontos_do_fuste(e, topo, gama_f)
        for escolha in (min, max):                                # a menor normal traciona e tira cortante; a maior comprime
            um_por_no = tuple(escolha((p for p in nos if p.s == s), key=lambda p: p.n) for s in dict.fromkeys(p.s for p in nos))
            fim = max(fim, ar.comprimento_por_tensoes(res, _Winkler(um_por_no), par, gama_f)[0] or 0.0)
        for p in nos:
            por_no.setdefault(round(p.s, 6), []).append(p)
    tracao = nk_min < 0.0 or min(p.n for nos in por_no.values() for p in nos) < 0.0
    fim = max(fim, ar.comprimento_minimo(res, par, tracao)[0])
    base = ar.Armadura(cobrimento_cm=cobrimento_cm, comprimento_m=min(fim, res.geometria.comprimento), barras_min=barras_min,
                       n_barras=max(barras_min, 6))
    wk = _Winkler(tuple(p for _s, nos in sorted(por_no.items()) for p in que_governam(nos, res.geometria.d)))
    cargas = ar.Cargas(fz=nk_min if nk_min < 0.0 else nk_max)
    adotada = ar.armadura_minima(res, base, par, cargas, wk, bitolas)
    if do_topo is not None:
        return com_o_topo(res, par, cargas, adotada, base, do_topo, wk, bitolas_estribo)
    return ArmaduraDoFuste(adotada, ar.verificar(res, adotada or base, par, cargas, wk))


def verificacoes_do_topo(topo, a, fuste: float) -> tuple[ar.Verificacao, ...]:
    """SE.6d: `topo` (`topo_tubulao.Topo`) com a gaiola `a`; None: só o contato."""
    from estructo import unidades as un
    from estructo.fundacoes import topo_tubulao as tt
    n = un.formatar_numero
    saida = [ar.Verificacao(f"Contato do pilar {c.pilar} no topo do fuste: σ máxima", f"{n(c.sigma / 1000.0, 1)} MPa" + (f" ({c.combinacao})" if c.combinacao else "")
                            + ("; em alguma combinação, parte da seção traciona" if c.tracionado else ""),
                            f"≤ {n(c.limite / 1000.0, 1)} MPa ({n(c.fator, 2)}·fcd)", c.atende, "NBR 6118, 21.2.1") for c in topo.contatos]
    if a is not None:
        tem, pede = tt.as_da_fretagem(a, fuste), tt.as_necessaria(topo.tracao)
        saida.append(ar.Verificacao(f"Fretagem: estribos em {n(100.0 * fuste, 0)} cm do topo", f"{n(tem, 2)} cm²",
                                    f"≥ {n(pede, 2)} cm² (T = {n(un.em_apresentacao(topo.tracao, 'forca'), 1)} {un.unidade_de_apresentacao('forca')})",
                                    tem >= pede - 1e-6, "Mörsch; NBR 6118, 21.2"))
    return tuple(saida)


def com_o_topo(res, par, cargas, adotada, base, topo, wk=None, bitolas_estribo=None) -> ArmaduraDoFuste:
    """SE.6d: a `adotada` com os estribos da fretagem do topo do tubulão e as verificações dele. Sem estribo que leve a tração, `adotada` None."""
    from estructo.fundacoes import topo_tubulao as tt
    fuste, final = res.geometria.d, None
    if adotada is not None:
        if not adotada.comprimento_m:
            adotada = replace(adotada, comprimento_m=ar.verificar(res, adotada, par, cargas, wk).comp_adotado)
        final = tt.estribos(adotada, fuste, topo.tracao, lambda a: all(v.ok for v in ar.verificar(res, a, par, cargas, wk).verificacoes
                                                                      if not v.item.startswith(ar._FORA_DO_ARRANJO)), bitolas_estribo)
    return ArmaduraDoFuste(final, ar.verificar(res, final or adotada or base, par, cargas, wk), verificacoes_do_topo(topo, final or adotada, fuste))


def razao(a: ArmaduraDoFuste) -> float:
    """O maior aproveitamento, na flexão ou no cisalhamento."""
    return max(a.resultado.uso_flexao, a.resultado.uso_cisalhamento, 0.0) if a.resultado.aplicavel else math.nan


__all__ = ["ArmaduraDoFuste", "Ponto", "dimensionar", "pontos_do_fuste", "que_governam", "razao"]
