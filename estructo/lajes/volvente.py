"""FR.5c2 (procedimento França 9501, D-1240): cantos da laje maciça junto a cortina, muro de arrimo ou pilar rígido.
Sem Qt; m.

O checklist 9501 pede, «junto a cortina ou pilar rígido», a armadura do momento volvente com o As do maior positivo,
cobrindo ℓx/3 e com ℓx/3 de trecho reto. A armadura vem de `lajes.cantos` (a mesma da L.7c5, com outra fração e outra
extensão); aqui só se acha quais cantos do painel ficam junto de um elemento rígido. HIPÓTESES (D-1240):

1. lado junto a cortina: a viga do lado com «simula cortina» (`Viga.simula_cortina`, como no TQS); ou um muro de
   arrimo da mesma planta (`Pavimento.muros`) com a linha do meio do topo do fuste a até (b da viga + espessura do
   topo)/2 + `folga` do eixo do lado; ou uma cortina de estacas da mesma planta (`Pavimento.cortinas`) com o eixo das
   estacas a até (b da viga + largura da viga de coroamento)/2 + `folga` (a viga de coroamento é a viga do lado);
2. o canto é «junto à cortina» quando ela acompanha o lado ao longo de ao menos metade da região do canto
   (`extensao` × ℓx a partir do eixo da viga da outra ponta);
3. pilar rígido = pilar-parede (14.4.2.4: numa lâmina a maior dimensão passa de 5 vezes a menor) no canto: a seção
   dele a até meia largura da maior viga do canto + `folga` do encontro dos eixos;
4. a borda livre não tem canto (sem viga que segure o canto).
"""
from __future__ import annotations

import math

TOL = 1e-6
FOLGA = 0.05             # m: tolerância de lançamento entre o eixo da viga e o elemento rígido


def _proj(a, b, p) -> tuple[float, float]:
    """(t ao longo de a→b em m, distância de p à reta) do ponto p."""
    L = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    vx, vy = p[0] - a[0], p[1] - a[1]
    return vx * ux + vy * uy, abs(vx * uy - vy * ux)


def _cobertura(a, b, linhas, alcance: float) -> list[tuple[float, float]]:
    """Trechos [t0, t1] (m, a partir de a) do segmento a→b acompanhados por alguma polilinha a até `alcance` dele e
    paralela a ele."""
    L = math.dist(a, b)
    saida = []
    for pts in linhas:
        for p, q in zip(pts, pts[1:]):
            if math.dist(p, q) <= TOL:
                continue
            tp, dp = _proj(a, b, p)
            tq, dq = _proj(a, b, q)
            if dp > alcance + TOL or dq > alcance + TOL:
                continue
            t0, t1 = max(min(tp, tq), 0.0), min(max(tp, tq), L)
            if t1 > t0 + TOL:
                saida.append((t0, t1))
    return saida


def _linhas_rigidas(pavimento) -> list[tuple[str, list, float]]:
    """(motivo, polilinha, meia largura) dos elementos rígidos da planta (muros e cortinas de estacas)."""
    from estructo.modelo import muros as mu
    saida = []
    for m in getattr(pavimento, "muros", ()) or ():
        if mu.problema_da_linha(m) or not mu._trechos(m.pontos):
            continue
        tt = float(m.espessura_topo)
        linha = [tuple(q) for q in mu.paralela(m.pontos, mu.deslocamento_esquerda(m, float(m.ponta) + tt / 2.0))]
        saida.append((f"muro {m.nome}", linha, tt / 2.0))
    for c in getattr(pavimento, "cortinas", ()) or ():
        if len(c.pontos) >= 2:
            saida.append((f"cortina {c.nome}", [tuple(map(float, q)) for q in c.pontos], float(c.largura_viga) / 2.0))
    return saida


def _segmento(painel, lado: str):
    x0, y0, x1, y1 = painel.x0, painel.y0, painel.x1, painel.y1
    return {"y0": ((x0, y0), (x1, y0)), "y1": ((x0, y1), (x1, y1)), "x0": ((x0, y0), (x0, y1)),
            "x1": ((x1, y0), (x1, y1))}[lado]


def lados_rigidos(pavimento, painel, extensao: float, folga: float = FOLGA) -> dict:
    """{lado: {canto: motivo}} dos lados do painel junto a cortina ou muro (hipóteses 1 e 2)."""
    from estructo.lajes import painel as pn
    vigas = {v.id: v for v in getattr(pavimento, "vigas", ())}
    rigidas = _linhas_rigidas(pavimento)
    a_reg = extensao * painel.lx
    saida = {}
    for lado in pn.LADOS:
        ap = painel.apoios[lado]
        if ap.livre:
            continue
        a, b = _segmento(painel, lado)
        L = math.dist(a, b)
        v = vigas.get(ap.viga_id)
        motivos = []
        if v is not None and getattr(v, "simula_cortina", False):
            motivos.append((f"cortina (viga {ap.viga})", [(0.0, L)]))
        for motivo, linha, meia in rigidas:
            cob = _cobertura(a, b, [linha], ap.b / 2.0 + meia + folga)
            if cob:
                motivos.append((motivo, cob))
        cantos = {}
        for motivo, cob in motivos:
            # a região do canto vai do eixo da viga da ponta até a face + a (hipótese 2)
            for ponta, (r0, r1) in ((0, (0.0, a_reg)), (1, (L - a_reg, L))):
                junto = sum(max(0.0, min(t1, r1) - max(t0, r0)) for t0, t1 in cob)
                if junto < 0.5 * (r1 - r0) - TOL:
                    continue
                outro = (("x0", "x1") if lado.startswith("y") else ("y0", "y1"))[ponta]
                canto = (outro, lado) if lado.startswith("y") else (lado, outro)
                cantos.setdefault(canto, motivo)
        if cantos:
            saida[lado] = cantos
    return saida


def _pilar_parede(pilar, lance) -> bool:
    from estructo.pilares import laminas as lm
    from estructo.pilares.pilar_parede import eh_pilar_parede
    try:
        return eh_pilar_parede(lm.laminas_do_pilar(pilar, lance))
    except ValueError:
        return False


def cantos_rigidos(edificio, pavimento, painel, extensao: float, folga: float = FOLGA) -> dict:
    """{(lado em x, lado em y): motivo} dos cantos do painel junto a cortina, muro ou pilar-parede."""
    from estructo.geometria import poligonos as pg
    from estructo.puncao import do_modelo as pdm
    saida = {}
    for cantos in lados_rigidos(pavimento, painel, extensao, folga).values():
        for canto, motivo in cantos.items():
            saida.setdefault(canto, motivo)
    for p in sorted(getattr(edificio, "pilares", ()), key=lambda x: x.nome):
        sec = pdm.secao_do_pilar(edificio, pavimento, p)
        if sec is None or not _pilar_parede(p, sec[1]):
            continue
        poli = [tuple(map(float, q)) for q in sec[0]]
        for lx in ("x0", "x1"):
            for ly in ("y0", "y1"):
                ax, ay = painel.apoios[lx], painel.apoios[ly]
                if ax.livre or ay.livre:
                    continue
                q = (painel.x0 if lx == "x0" else painel.x1, painel.y0 if ly == "y0" else painel.y1)
                dist = 0.0 if pg.ponto_no_poligono(q, poli) != pg.FORA else min(
                    pg.distancia_ponto_segmento(q, poli[i], poli[(i + 1) % len(poli)]) for i in range(len(poli)))
                if dist <= max(ax.b, ay.b) / 2.0 + folga + TOL:
                    saida.setdefault((lx, ly), f"pilar-parede {p.nome}")
    return saida
