"""V.8c a V.8e: os ferros da viga para a conferência (`conferencia_viga`), do desenho ou direto da armação do cálculo.

Os dois chegam na mesma forma: x ao longo da viga em verdadeira grandeza, o que está embaixo com y < 0 e o que está em cima acima da
elevação. Na viga inclinada o desenho é girado (`viga_desenho._inclinar`) e aqui ele volta à horizontal."""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.desenho import relacao_ferros as rf
from estructo.desenho.ferro_desenho import Ferro


@dataclass
class Ferros:
    topo: float
    lista: list                                     # [(id, ferro)]
    pele: dict | None = None                        # {id: alturas próprias ou None}; None: pelos ids das exigências
    grampos: list | None = None                     # ids dos grampos de ancoragem; None: idem
    barras: dict = field(default_factory=dict)      # por face, guardadas entre as linhas da conferência

    def especiais(self, ex: dict) -> tuple[dict, set]:
        """({id da pele: alturas}, {ids dos grampos de ancoragem}), com as cópias feitas no editor (mesma marca)."""
        if self.pele is not None:
            return self.pele, set(self.grampos or ())
        pele, grampos = (ex.get("pele") or {}).get("ferros") or {}, set(ex.get("ids_grampos") or ())
        if not pele and not grampos:
            return {}, set()
        conhecidos = set(ex["outros"]) | set(ex["estribos"])
        marcas = {f.marca: pele if i in pele else grampos for i, f in self.lista if i in pele or i in grampos}
        copias = {i: marcas[f.marca] for i, f in self.lista if i not in conhecidos and f.faixa is None and f.marca in marcas}
        return ({i: pele.get(i) for i, _f in self.lista if i in pele or copias.get(i) is pele},
                {i for i, _f in self.lista if i in grampos or copias.get(i) is grampos})


def do_desenho(doc) -> Ferros:
    """Os ferros do documento; na viga inclinada, desfeito o giro."""
    if isinstance(doc, Ferros):
        return doc
    aplicacao = doc.aplicacao or {}
    alfa = float(aplicacao.get("inclinacao") or 0.0)
    lista = rf._ferros(doc)
    if abs(alfa) > 1e-9:
        lista = [(i, _na_horizontal(f, alfa)) for i, f in lista]
    return Ferros(float(aplicacao.get("elevacao_topo") or 0.0), lista)


def _na_horizontal(f, alfa: float):
    """O inverso de `viga_desenho._inclinar`: o ferro girou rígido de α em volta da imagem S(a) = (a.x·cos α, a.y + a.x·sen α) do
    começo `a` do trecho mais longo; a faixa dos estribos, em volta da imagem da primeira ponta dela."""
    c, sn = math.cos(alfa), math.sin(alfa)

    def voltar(pts, a):
        ax = a[0] / c
        ay = a[1] - ax * sn
        return [(ax + (x - a[0]) * c + (y - a[1]) * sn, ay - (x - a[0]) * sn + (y - a[1]) * c) for x, y in pts]
    pts = [tuple(p) for p in f.pontos]
    trechos = [math.dist(p, q) for p, q in zip(pts, pts[1:])]
    k = next((i for i, t in enumerate(trechos) if t >= max(trechos) - 1e-6), 0)
    novo = replace(f, pontos=voltar(pts, pts[k]))
    if f.faixa:
        novo.faixa = voltar(f.faixa[:2], f.faixa[0]) + list(f.faixa[2:])
    return novo


def do_calculo(arm, topo: float, ent, c: float) -> Ferros:
    """As barras, a pele e os grampos de ancoragem da armação, como se fossem desenhados. `c`: cobrimento em cm."""
    from estructo.vigas import armacao as am
    saida = Ferros(topo, [], {}, [])
    for k, b in enumerate(arm.barras):
        cima = b.face == am.SUPERIOR
        y, perna = (topo + 1.0, -1.0) if cima else (-1.0, 1.0)
        pts = [(b.s0, y), (b.s1, y)]
        if b.gancho_e:
            pts.insert(0, (b.s0, y + perna * b.gancho_e / 100.0))
        if b.gancho_d:
            pts.append((b.s1, y + perna * b.gancho_d / 100.0))
        saida.lista.append((f"b{k}", Ferro(pontos=pts, bitola=b.phi, quantidade=b.qtd, tipo="reto")))
        if b.face == am.PELE:
            saida.pele[f"b{k}"] = alturas_proprias(b, ent, c)
    for k, g in enumerate(arm.grampos_ancoragem):
        y = topo + 1.0 if g.face == am.SUPERIOR else -1.0
        xc, xp = (g.s0, g.s1) if g.sentido > 0 else (g.s1, g.s0)
        saida.lista.append((f"g{k}", Ferro(pontos=[(xp, y), (xc, y), (xc, y), (xp, y)], bitola=g.phi, quantidade=g.qtd, tipo="reto")))
        saida.grampos.append(f"g{k}")
    return saida


def alturas_proprias(b, ent, c: float) -> list | None:
    """cm, da face de baixo, das barras de uma face da pele que não estão igualmente espaçadas (`armacao.alturas_da_pele`)."""
    from estructo.vigas import armacao as am
    if not (b.alturas or (b.s_acima > 0 and b.s_abaixo > 0)):
        return None
    return [round(float(y), 3) for y in am.alturas_da_pele(b, ent.secao(0.5 * (b.s0 + b.s1))[1] * 100.0, c)]


def perna(f, lado: str, face: str) -> float:
    """m, a perna a 90° da ponta do lado, dobrada para dentro do concreto; 0 sem ela."""
    pts = f.pontos
    if len(pts) < 3:
        return 0.0
    if (pts[0][0] > pts[-1][0] + 1e-6) or (abs(pts[0][0] - pts[-1][0]) <= 1e-6 and pts[1][0] > pts[-2][0]):
        pts = pts[::-1]                              # desenhada da direita para a esquerda
    (px, py), (cx, cy) = (pts[0], pts[1]) if lado == "esq" else (pts[-1], pts[-2])
    dy = (py - cy) * (1.0 if face == "inferior" else -1.0)
    return dy if dy > 0.0 and abs(px - cx) <= 0.02 * dy + 1e-6 else 0.0


def gancho(f, lado: str, face: str, fyk: float) -> float:
    """m, a `perna` que serve de gancho: 8φ retos depois da curva (9.4.2.3), com 5 mm de acerto de desenho; 0 se for menor."""
    from estructo.vigas import armacao as am
    p = perna(f, lado, face)
    return p if p >= (9.0 + am.pino(f.bitola, fyk) / 2.0) * f.bitola / 1000.0 - 0.005 else 0.0


def pernas_do_grampo(f, lado: str) -> list[tuple[float, float, bool]]:
    """[(x da ponta, x da curva, tem a curva?)] de cada perna do grampo de ancoragem do apoio da ponta `lado` da viga. No desenho a perna
    de trás vai deslocada a 45° (`viga_desenho._grampos_iso`): as duas se medem pela curva da perna da frente, a mais baixa."""
    pts = f.pontos
    pernas = []
    for p, q in zip(pts, pts[1:]):
        if abs(p[0] - q[0]) > 2.0 * abs(p[1] - q[1]):                # as pernas; o fundo do U é o trecho a 45°
            ponta, curva = (p, q) if (q[0] > p[0]) is (lado == "dir") else (q, p)
            pernas.append((ponta, curva))
    if not pernas:
        return []
    frente = min(pernas, key=lambda pq: pq[1][1])[1][0]
    return [(frente + ponta[0] - curva[0], frente, len(pernas) > 1) for ponta, curva in pernas]
