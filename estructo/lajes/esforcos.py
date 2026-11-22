"""Momentos fletores por metro da laje maciça pela grelha do pavimento (fatia 1 de lajes; D-131: a grelha é a fonte,
tabelas de placa só como oráculo). Sem Qt; kN·m/m.

A grelha (K.3) põe barras de laje nas linhas da malha, com a largura tributária de cada uma (`largura_tributaria`).
O momento por metro numa estação é m = M/b (M da barra, b a largura tributária), M > 0 tracionando embaixo
(na grelha, eixo local z = global z: M = −My, como em `vigas.leitura`).

Regra da região (hipótese conservadora da D-440, até a L.3 completa com faixas e suavização):
- positivo de cada direção: o MAIOR m positivo entre as barras da malha nessa direção, em todas as combinações de ELU;
- negativo de cada borda: o MAIOR |m| negativo entre as estações das barras perpendiculares à borda que ficam a até
  meia largura da viga + uma malha do eixo dela (o trecho sobre a viga é plastificado pelo G11/G12 e fica quase nulo
  na laje simplesmente apoiada).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb


@dataclass
class MomentosLaje:
    """kN·m/m, de cálculo (ELU), em módulo. `origem`: combinação que deu cada valor."""
    positivo: dict = field(default_factory=dict)      # direção ("x"/"y") → m
    negativo: dict = field(default_factory=dict)      # lado → m (≥ 0)
    origem: dict = field(default_factory=dict)        # "x", "y", "y0"... → nome da combinação
    barras: int = 0


def _direcao(b) -> str | None:
    m = b.origem[0].motivo
    if m.startswith("malha_x"):
        return "x"
    if m.startswith("malha_y"):
        return "y"
    return None


def momentos(proc, painel, malha: float) -> MomentosLaje:
    """Envoltória de ELU dos momentos por metro do `painel` na grelha resolvida `proc`
    (`vigas.processamento.ProcessamentoGrelha`). `malha`: espaçamento da malha (critério da grelha), m."""
    snap = proc.snapshot
    barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == painel.laje_id
              and _direcao(b) is not None and (b.largura_tributaria or 0) > 0]
    if not barras:
        raise ValueError(f"{painel.nome}: nenhuma barra da laje na grelha")
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    if not elu:
        raise ValueError("sem combinação de ELU no projeto")
    res = MomentosLaje(positivo={"x": 0.0, "y": 0.0}, negativo={lado: 0.0 for lado in painel.apoios},
                       barras=len(barras))
    for c in elu:
        cm.combinar(proc.resultados, c)                # as mesmas recusas da superposição
    casos = sorted({caso for c in elu for caso, _f in c.parcelas})
    for b in barras:
        d = _direcao(b)
        largura = float(b.largura_tributaria)
        for e in cm.estacoes(snap, b.id):
            p = cm.ponto_da_estacao(snap, e)
            # My de cada caso uma vez; as combinações são lineares (superposição)
            my = {caso: float(cm.esforcos_na_estacao(snap, proc.resultados[caso], e)[4]) for caso in casos}
            for c in elu:
                m = -sum(f * my[caso] for caso, f in c.parcelas) / largura
                if m > res.positivo[d]:
                    res.positivo[d] = m
                    res.origem[d] = c.nome
                if m < 0:
                    for lado in painel.lados_da_direcao(d):
                        ap = painel.apoios[lado]
                        eixo = {"x0": painel.x0, "x1": painel.x1, "y0": painel.y0, "y1": painel.y1}[lado]
                        coord = p[0] if d == "x" else p[1]
                        if abs(coord - eixo) <= ap.b / 2 + malha + 1e-6 and -m > res.negativo[lado]:
                            res.negativo[lado] = -m
                            res.origem[lado] = c.nome
    return res
