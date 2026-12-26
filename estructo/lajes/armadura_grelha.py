"""NL.1 (frente «Flechas por grelha não linear», 28/11/2026): armadura real das lajes nas barras da grelha não linear.
Sem Qt; m, m².

A grelha não linear (S.4c, `analitico.els_grelha.resolver`) calcula a rigidez de Branson de cada barra
(NBR 6118:2023, 17.3.2.1.1) com o estádio II da armadura da barra; sem armadura informada, usa a taxa mínima do
critério `grelha_nl_taxa_minima_lajes` (D-189). Daqui sai a armadura das posições detalhadas das lajes
(`lajes.processamento`), para a grelha usar o aço real, como a grelha não linear do TQS, que lê a armadura
detalhada das lajes.

Regras (hipóteses conservadoras da D-820: menos aço → menos rigidez → mais flecha):
- a região de cada faixa de distribuição é o retângulo do trecho reto da barra (`Faixa.eixo`) na direção das barras e
  da primeira à última barra (`Faixa.inicio`/`Faixa.fim`) mais meio espaçamento de cada lado na outra direção;
- a barra da grelha recebe, em cada face, a armadura das posições da mesma direção cuja região cobre o ponto; em cada
  ponto vale a MAIOR das posições que se sobrepõem (não soma: duas regiões da mesma face e direção são alternativas do
  detalhamento, não camadas somadas); na barra vale a MENOR entre as pontas e o meio (como `vigas.servico
  .armadura_no_trecho`);
- positivos (face inferior) só nas barras da própria laje; negativos (face superior) em qualquer laje do pavimento, pela
  posição em planta (o negativo de continuidade é guardado na laje de nome menor e cobre as duas);
- área da barra da grelha = (área da bitola / espaçamento) × largura tributária da barra;
- CG à face: cobrimento + ø/2 na camada de baixo da face inferior (a principal, `dimensionamento.camadas[0]`) e na face
  superior; na outra direção da face inferior, cobrimento + ø da principal + ø/2 (a camada apoiada na de baixo);
- maciça, nervurada (L.6f: `por_nervura` barras a cada intereixo) e treliçada (L.6f: banzo inferior da treliça mais a
  adicional de cada vigota, `_regioes_vigotas`); a área por metro vezes a largura tributária dá a da barra, e a grelha
  (`els_grelha.fator_branson`) a leva ao intereixo da nervura.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.analitico import els_grelha as eg
from estructo.lajes import dimensionamento as dm

TOL = 1e-6
TOL_FACE = 1e-3      # o trecho da vigota é guardado com 4 casas


@dataclass(frozen=True)
class _Regiao:
    laje_id: str
    face: str
    direcao: str
    u0: float          # na direção das barras
    u1: float
    v0: float          # na outra direção
    v1: float
    area_m: float      # m²/m
    c: float           # m, CG à face
    total: float = float("inf")    # m²: o aço das barras todas da faixa maciça (D-2640)

    def cobre(self, x: float, y: float) -> bool:
        u, v = (x, y) if self.direcao == "x" else (y, x)
        return self.u0 - TOL <= u <= self.u1 + TOL and self.v0 - TOL <= v <= self.v1 + TOL


def _regioes(lp) -> list[_Regiao]:
    arm, dim = lp.armacao, lp.dimensionamento
    cob = dim.parametros.cobrimento
    # a camada de baixo é a 1ª posição inferior (N1: a principal na maciça, a do menor vão na nervurada)
    principal = next((p for p in arm.posicoes if p.face == dm.INFERIOR), None)
    saida = _regioes_vigotas(lp, dim.parametros.cobrimento_da_vigota) if lp.trelicada is not None else []
    for pos in arm.posicoes:
        if pos.espacamento <= 0 or pos.bitola <= 0:
            continue
        phi = pos.bitola / 1000.0
        if pos.face == dm.INFERIOR and principal is not None and pos.direcao != principal.direcao:
            c = cob + principal.bitola / 1000.0 + phi / 2
        else:
            c = cob + phi / 2
        # L.6f: na nervurada, `por_nervura` barras a cada intereixo (o espaçamento da posição)
        area = dm.area_barra(pos.bitola) * max(pos.por_nervura, 1) / pos.espacamento * 1e-4    # cm²/m → m²/m
        for f in pos.faixas:
            k = 0 if pos.direcao == "x" else 1
            us = [p[k] for p in f.eixo]
            vs = (f.inicio[1 - k], f.fim[1 - k])
            meio = pos.espacamento / 2
            saida.append(_Regiao(lp.laje_id, pos.face, pos.direcao, min(us), max(us), min(vs) - meio, max(vs) + meio,
                                 area, c, f.quantidade * dm.area_barra(pos.bitola) * 1e-4
                                 if lp.nervurada is not None and f.parcial and not pos.por_nervura else float("inf")))
    return saida


def _regioes_vigotas(lp, cob: float) -> list[_Regiao]:
    """L.6f: a treliçada leva o banzo inferior da treliça mais a adicional de cada vigota (`trelicada.Vigota`), da
    linha da vigota ± meio intereixo e de eixo a eixo das vigas na direção das vigotas (o trecho, se a vigota foi
    cortada por abertura). CG: cobrimento da laje + ø/2 do banzo (hipótese D-820; a vigota de fábrica costuma ter
    cobrimento menor, o que daria mais rigidez)."""
    tr = lp.trelicada
    d = tr.direcao
    i = tr.secao.intereixo
    e0, e1 = lp.painel.eixos(d)
    f0, f1 = lp.painel.faces(d)
    saida = []
    for v in tr.vigotas:
        area = (v.as_trelica + v.as_adicional) / i * 1e-4                        # cm² por vigota → m²/m
        if area <= 0:
            continue
        u0, u1 = e0, e1
        if v.trecho is not None:                   # D-3313: na viga, até o eixo dela, como a inteira; no furo, até a ponta da vigota
            a, b, apoio_e, apoio_d = v.trecho
            u0 = e0 if abs(a - f0) < TOL_FACE else a - apoio_e / 100.0
            u1 = e1 if abs(b - f1) < TOL_FACE else b + apoio_d / 100.0
        saida.append(_Regiao(lp.laje_id, dm.INFERIOR, d, u0, u1, v.coord - i / 2, v.coord + i / 2, area,
                             cob + tr.trelica.phi_inferior / 2000.0))
    return saida


def _direcao(b) -> str | None:
    m = b.origem[0].motivo
    return "x" if m.startswith("malha_x") else "y" if m.startswith("malha_y") else None


def armaduras_das_lajes(proc_lajes, snapshot) -> tuple[dict[str, eg.ArmaduraBarra], tuple[str, ...]]:
    """Barra de laje da grelha → `els_grelha.ArmaduraBarra` com o aço detalhado (ver o cabeçalho), e os avisos.
    `proc_lajes`: `lajes.processamento.ProcessamentoLajes` do pavimento; `snapshot`: o da grelha resolvida."""
    avisos = []
    regioes: list[_Regiao] = []
    macicas = set()
    for lp in sorted(proc_lajes.lajes.values(), key=lambda x: x.nome):
        if not lp.ok:
            continue
        macicas.add(lp.laje_id)
        regioes += _regioes(lp)
    saida: dict[str, eg.ArmaduraBarra] = {}
    for b in snapshot.barras:
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id not in macicas:
            continue
        d = _direcao(b)
        largura = float(b.largura_tributaria or 0.0)
        if d is None or largura <= 0:
            continue
        ni, nj = snapshot.no(b.no_i), snapshot.no(b.no_j)
        pontos = ((ni.x, ni.y), ((ni.x + nj.x) / 2, (ni.y + nj.y) / 2), (nj.x, nj.y))
        faces = {}
        for face in (dm.INFERIOR, dm.SUPERIOR):
            cand = [r for r in regioes if r.face == face and r.direcao == d
                    and (face == dm.SUPERIOR or r.laje_id == b.origem[0].elemento_id)]
            no_ponto = []
            for x, y in pontos:
                cobre = [r for r in cand if r.cobre(x, y)]
                no_ponto.append(max(cobre, key=lambda r: r.area_m) if cobre else None)
            if any(r is None for r in no_ponto):
                faces[face] = (0.0, cand[0].c if cand else 0.0)
                continue
            menor = min(no_ponto, key=lambda r: r.area_m)
            # D-2640: a linha da faixa junto da viga pode levar largura maior que a das barras; o aço dela é o que existe
            faces[face] = (min(menor.area_m * largura, menor.total), menor.c)
        (ai, ci), (as_, cs) = faces[dm.INFERIOR], faces[dm.SUPERIOR]
        if ai <= 0.0 and as_ <= 0.0:
            continue                 # sem aço detalhado na barra: fica com a taxa mínima do critério
        saida[b.id] = eg.ArmaduraBarra(ai, as_, ci, cs)
    return saida, tuple(avisos)


__all__ = ["armaduras_das_lajes"]
