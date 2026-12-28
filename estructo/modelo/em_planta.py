"""O que a laje e o reservatório guardam em coordenadas da planta e tem de acompanhar o mover, o copiar, o girar e o espelhar (revisão de
26/12/2026). Um lugar só para as três transformações: campo novo com coordenada entra aqui."""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace

_SENTIDO = {"x0": (-1.0, 0.0), "x1": (1.0, 0.0), "y0": (0.0, -1.0), "y1": (0.0, 1.0)}      # para onde cada lado olha


def _mesmo(v):
    return v


def _eixo(v) -> str | None:
    """"x" ou "y" quando o vetor unitário é paralelo ao eixo; None quando é oblíquo."""
    return "x" if abs(v[1]) < 1e-9 else "y" if abs(v[0]) < 1e-9 else None


def _faixas(edicoes, ponto: Callable, vetor: Callable) -> list[dict]:
    """As faixas de esforços editadas (`Laje.faixas_editadas`) no lugar novo: o retângulo, a direção das barras e o lado do negativo.
    Elas são paralelas aos eixos da planta: num giro oblíquo saem, e a laje volta às faixas automáticas."""
    if _eixo(vetor((1.0, 0.0))) is None:
        return []
    saida = []
    for e in edicoes:
        chave = e["chave"]
        ao_longo_de_x = chave[0] == "x"
        cantos = [ponto((a, t) if ao_longo_de_x else (t, a)) for a, t in ((e["a0"], e["t0"]), (e["a1"], e["t1"]))]
        eixo = _eixo(vetor((1.0, 0.0) if ao_longo_de_x else (0.0, 1.0)))
        if chave in _SENTIDO:
            v = vetor(_SENTIDO[chave])
            chave = eixo + ("1" if v[0] + v[1] > 0 else "0")
        else:
            chave = eixo
        a, t = (0, 1) if eixo == "x" else (1, 0)
        a0, a1 = sorted(round(q[a], 4) for q in cantos)
        t0, t1 = sorted(round(q[t], 4) for q in cantos)
        saida.append({**e, "chave": chave, "t0": t0, "t1": t1, "a0": a0, "a1": a1})
    return saida


def _nervura(n, ponto: Callable, vetor: Callable, espelhada: bool) -> None:
    n.vazios = [replace(v, centro=ponto(v.centro)) for v in n.vazios]
    n.capiteis = [[ponto(p) for p in c] for c in n.capiteis]
    n.justapostas = [replace(j, inicio=ponto(j.inicio), fim=ponto(j.fim)) for j in n.justapostas]
    if vetor is not _mesmo:
        a = math.radians(n.angulo)
        v = vetor((math.cos(a), math.sin(a)))
        n.angulo = round(math.degrees(math.atan2(v[1], v[0])), 9) % 360.0
    if n.painel is not None:                                    # PRE.8
        from estructo.modelo.alveolares import transformar
        transformar(n, ponto, espelhada=espelhada)


def transformar_laje(laje, ponto: Callable, vetor: Callable = _mesmo, espelhada: bool = False) -> None:
    """`ponto` leva um ponto da planta ao lugar novo; `vetor`, uma direção (sem ele, a laje só anda)."""
    laje.contorno = [ponto(p) for p in laje.contorno]
    laje.furos = [[ponto(p) for p in f] for f in laje.furos]
    laje.capiteis_macica = [[ponto(p) for p in c] for c in laje.capiteis_macica]
    laje.bordas_articuladas = [[ponto(p) for p in b] for b in laje.bordas_articuladas]
    laje.bordas_livres = [[ponto(p) for p in b] for b in laje.bordas_livres]
    laje.faixas_editadas = _faixas(laje.faixas_editadas, ponto, vetor)
    for carga in laje.cargas_lineares:                          # K.4d: a parede anda com a laje
        carga.pontos = [ponto(p) for p in carga.pontos]
    for carga in laje.cargas:                                   # D-468: a região da carga também
        if getattr(carga, "regiao", None):
            carga.regiao = [ponto(p) for p in carga.regiao]
    for e in laje.estacas:                                      # SE.5: as estacas do radier
        e.x, e.y = ponto((e.x, e.y))
    if laje.ponto_titulo is not None:                           # J.3c: laje só com o título
        laje.ponto_titulo = ponto(laje.ponto_titulo)
    if _eixo(vetor((1.0, 0.0))) == "y" and len(laje.base_elastica_horizontal) == 2:       # kx e ky do radier
        laje.base_elastica_horizontal = laje.base_elastica_horizontal[::-1]
    if laje.nervura is not None:
        _nervura(laje.nervura, ponto, vetor, espelhada)


def transformar_piscina(pis, ponto: Callable, vetor: Callable = _mesmo) -> None:
    """As inspeções da tampa e as linhas de corte; as paredes e o fundo são elementos próprios. No giro oblíquo a inspeção, que é paralela
    aos eixos, fica com as medidas que tinha."""
    troca = _eixo(vetor((1.0, 0.0))) == "y"
    for a in pis.aberturas:
        a["x"], a["y"] = ponto((a["x"], a["y"]))
        if troca:
            a["lx"], a["ly"] = a["ly"], a["lx"]
    for c in pis.cortes:
        c["p0"], c["p1"] = list(ponto(c["p0"])), list(ponto(c["p1"]))
