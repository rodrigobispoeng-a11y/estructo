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
- só lajes maciças nesta fatia: treliçada e nervurada (armadura por nervura ou vigota) ficam com a taxa mínima e avisam
  (fila NL.1b).
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.analitico import els_grelha as eg
from estructo.lajes import dimensionamento as dm

TOL = 1e-6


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

    def cobre(self, x: float, y: float) -> bool:
        u, v = (x, y) if self.direcao == "x" else (y, x)
        return self.u0 - TOL <= u <= self.u1 + TOL and self.v0 - TOL <= v <= self.v1 + TOL


def _regioes(lp) -> list[_Regiao]:
    arm, dim = lp.armacao, lp.dimensionamento
    cob = dim.parametros.cobrimento
    principal = dim.camadas[0] if dim.camadas else None
    saida = []
    for pos in arm.posicoes:
        if pos.espacamento <= 0 or pos.bitola <= 0:
            continue
        phi = pos.bitola / 1000.0
        if pos.face == dm.INFERIOR and principal is not None and pos.direcao != principal.direcao:
            c = cob + principal.bitola / 1000.0 + phi / 2
        else:
            c = cob + phi / 2
        area = dm.area_barra(pos.bitola) / pos.espacamento * 1e-4          # cm²/m → m²/m
        for f in pos.faixas:
            k = 0 if pos.direcao == "x" else 1
            us = [p[k] for p in f.eixo]
            vs = (f.inicio[1 - k], f.fim[1 - k])
            meio = pos.espacamento / 2
            saida.append(_Regiao(lp.laje_id, pos.face, pos.direcao, min(us), max(us), min(vs) - meio, max(vs) + meio,
                                 area, c))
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
        if lp.trelicada is not None or lp.nervurada is not None:
            avisos.append(f"NL1-TIPO: {lp.nome} (treliçada ou nervurada) fica com a taxa mínima na grelha não linear "
                          "(D-820, fila NL.1b)")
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
            faces[face] = (menor.area_m * largura, menor.c)
        (ai, ci), (as_, cs) = faces[dm.INFERIOR], faces[dm.SUPERIOR]
        if ai <= 0.0 and as_ <= 0.0:
            continue                 # sem aço detalhado na barra: fica com a taxa mínima do critério
        saida[b.id] = eg.ArmaduraBarra(ai, as_, ci, cs)
    return saida, tuple(avisos)


__all__ = ["armaduras_das_lajes"]
