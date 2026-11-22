"""Planta do pavimento com as faixas de esforços das lajes, como o editor de lajes do TQS (pedido do Eng. Rodrigo,
22/11/2026: «a edição da faixa deve ser sobre a planta do pavimento correspondente»). Sem Qt; m.

A cena tem a forma (vigas e pilares em planta, nomes das lajes) e as faixas de todas as lajes processadas do
pavimento (`lajes.faixas.desenho_da_laje`), filtradas por tipo (momentos positivos ou negativos) e direção das barras.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.lajes import faixas as fx

POSITIVOS, NEGATIVOS = "M+", "M-"


@dataclass
class CenaFaixas:
    pavimento_id: str
    vigas: list = field(default_factory=list)       # [(nome, polígono)]
    pilares: list = field(default_factory=list)     # [(nome, polígono)]
    lajes: list = field(default_factory=list)       # [(nome, (x, y) centro, laje_id)]
    faixas: list = field(default_factory=list)      # [fx.FaixaDesenho]

    def limites(self) -> tuple[float, float, float, float]:
        pts = [p for _n, poli in self.vigas + self.pilares for p in poli]
        pts += [(r.retangulo[0], r.retangulo[1]) for r in self.faixas] + \
            [(r.retangulo[2], r.retangulo[3]) for r in self.faixas]
        if not pts:
            return (0.0, 0.0, 1.0, 1.0)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return min(xs), min(ys), max(xs), max(ys)


def forma(edificio, pavimento) -> CenaFaixas:
    """Vigas, pilares e lajes do pavimento em planta (sem as faixas)."""
    from estructo.geometria.solidos import contorno_do_pilar, faixa_viga
    from estructo.modelo.elementos import plantas_do_pilar
    cena = CenaFaixas(pavimento.id)
    for v in pavimento.vigas:
        for a, b in zip(v.pontos, v.pontos[1:]):
            try:
                cena.vigas.append((v.nome, faixa_viga(tuple(a), tuple(b), float(v.b), v.alinhamento,
                                                      float(v.excentricidade))))
            except ValueError:
                continue
    ordem = sorted(edificio.pavimentos, key=lambda p: p.cota)
    abaixo = {ordem[i + 1].id: ordem[i].id for i in range(len(ordem) - 1)}
    for p in edificio.pilares:
        ids = [x.id for x in plantas_do_pilar(edificio, p)]
        if not p.lances or (pavimento.id not in ids and abaixo.get(pavimento.id) not in ids):
            continue
        lance = next((lc for lc in p.lances if lc.pavimento_id == pavimento.id), p.lances[-1])
        cena.pilares.append((p.nome, contorno_do_pilar(p, lance)))
    for laje in pavimento.lajes:
        pts = [tuple(map(float, q)) for q in laje.contorno]
        if pts:
            cena.lajes.append((laje.nome, (sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)),
                               laje.id))
    return cena


def cena(edificio, pavimento, processamento, tipo: str = POSITIVOS, direcao: str = "x",
         malha: float = 0.0) -> CenaFaixas:
    """A planta com as faixas das lajes de `processamento` (`lajes.processamento.ProcessamentoLajes`): positivos da
    `direcao` (barras em x ou em y) ou negativos com barras na `direcao`. Negativo de continuidade uma vez só."""
    c = forma(edificio, pavimento)
    modelo = {la.id: la for la in pavimento.lajes}
    for lp in processamento.lajes.values():         # as edições do modelo valem sem reprocessar a grelha
        if lp.laje_id in modelo:
            lp.faixas_editadas = [dict(e) for e in modelo[lp.laje_id].faixas_editadas]
    vistos = set()
    for lp in sorted(processamento.lajes.values(), key=lambda x: x.nome):
        for r in fx.desenho_da_laje(lp, malha, processamento.lajes):
            if r.direcao != direcao or r.negativo != (tipo == NEGATIVOS):
                continue
            chave = (r.zona, tuple(round(v, 4) for v in r.retangulo))
            if chave in vistos:
                continue
            vistos.add(chave)
            c.faixas.append(r)
    return c


def faixa_no_ponto(c: CenaFaixas, x: float, y: float) -> fx.FaixaDesenho | None:
    """A faixa sob o ponto (a menor, se há sobreposição), para a janela de propriedades."""
    dentro = [r for r in c.faixas if r.retangulo[0] - 1e-9 <= x <= r.retangulo[2] + 1e-9
              and r.retangulo[1] - 1e-9 <= y <= r.retangulo[3] + 1e-9]
    return min(dentro, key=lambda r: (r.retangulo[2] - r.retangulo[0]) * (r.retangulo[3] - r.retangulo[1]),
               default=None)
