"""Cortes do edifício lidos das plantas de fôrmas do TQS (EO.2, 07/12/2026; revisão: «ponha as linhas de corte nas
posições da entrega, lidas do original»). Sem Qt; ezdxf (MIT). Só lê.

A prancha de fôrmas do TQS em DXF (na pasta da planta, ex. `008-...-FOR-TER-R00.DXF`) marca cada corte com dois
blocos `_CORTEA` (a seta) nas pontas da linha e a letra ao lado (camada 226 na OBRA-3). A planta está nas coordenadas
do modelo em cm (conferido na OBRA-3: o nome de cada pilar fica a menos de 50 cm do centro dele). A seta do bloco sem
rotação aponta para +y (o lado que o corte vê, como a marca «▲A» da folha 009 da entrega); com a rotação ρ do INSERT,
v = (−sen ρ, cos ρ). O `CortePlanta` guarda a vista à esquerda de a → b, então d = (v_y, −v_x) e `a` é a ponta de
menor projeção em d. Profundidade 0 = até a borda do edifício (`cortes_edificio.geometria`).
"""
from __future__ import annotations

import math
from pathlib import Path

BLOCO = "_CORTEA"
CM = 0.01
RAIO_LETRA = 1.5          # m: a letra do corte fica junto da seta
# D-1477 (10/12/2026, OBRA-2 × entrega): a ponta da linha de corte fica no máximo a esta distância (m) além do retângulo
# dos centros dos pilares. A prancha do TQS da OBRA-2 levava a seta do corte C a 10 m do prédio, a planta em 1:50 não
# cabia nem na A0 e caía para 1:100 na A1; na entrega o escritório encurtou a linha (as outras ficam a até ~6 m do
# prédio na entrega e a até 2,66 m nas da OBRA-1, que não mudam; 2,7 m põe a planta da OBRA-2 em 1:50 na A0)
ALEM_DO_PREDIO = 2.7


def cortes_do_dxf(caminho) -> list:
    """Os cortes (`CortePlanta`, tipo «edificio») marcados na prancha DXF; [] se não há marcas ou o arquivo não lê."""
    import ezdxf
    from estructo.modelo import CortePlanta
    try:
        doc = ezdxf.readfile(str(caminho))
    except (OSError, ezdxf.DXFError):
        return []
    msp = doc.modelspace()
    setas = [e for e in msp.query("INSERT") if e.dxf.name.upper().startswith(BLOCO)]
    if not setas:
        return []
    letras = []
    for t in msp.query("TEXT MTEXT"):
        txt = (t.dxf.text if t.dxftype() == "TEXT" else t.text).strip()
        if len(txt) == 1 and txt.isalpha():
            letras.append((txt.upper(), t.dxf.insert[0] * CM, t.dxf.insert[1] * CM))
    por_letra: dict[str, list] = {}
    for s in setas:
        x, y = s.dxf.insert[0] * CM, s.dxf.insert[1] * CM
        perto = [(math.hypot(lx - x, ly - y), le) for le, lx, ly in letras]
        perto = [p for p in perto if p[0] <= RAIO_LETRA]
        if not perto:
            continue
        letra = min(perto)[1]
        rho = math.radians(float(s.dxf.get("rotation", 0.0) or 0.0))
        por_letra.setdefault(letra, []).append(((x, y), (-math.sin(rho), math.cos(rho))))
    cortes = []
    for letra in sorted(por_letra):
        pontas = por_letra[letra]
        if len(pontas) != 2:
            continue
        v = pontas[0][1]
        d = (v[1], -v[0])
        (p, _), (q, _) = sorted(pontas, key=lambda s: s[0][0] * d[0] + s[0][1] * d[1])
        if math.dist(p, q) < 0.5:
            continue
        cortes.append(CortePlanta(letra, (round(p[0], 4), round(p[1], 4)), (round(q[0], 4), round(q[1], 4)),
                                  "edificio", 0.0))
    return cortes


def importar_cortes(edificio, pastas: dict) -> list[str]:
    """Na importação pela pasta do TQS: sem corte do edifício, os das pranchas de fôrmas: os da prancha que marca mais
    cortes (empate: a mais baixa). D-1476 (10/12/2026, obra real): a locação da fundação marcava só A, C e D, e as
    fôrmas dos pavimentos A a E; a primeira planta de baixo para cima deixava B e E de fora. Devolve os avisos."""
    if any(getattr(c, "tipo", "") == "edificio" for c in edificio.cortes):
        return []
    melhor, origem = [], None
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        pasta = pastas.get(pav.id)
        if pasta is None or not Path(pasta).is_dir():
            continue
        for arq in sorted(Path(pasta).glob("*")):
            if arq.suffix.upper() != ".DXF" or "FOR" not in arq.stem.upper():
                continue
            cortes = cortes_do_dxf(arq)
            if len(cortes) > len(melhor):
                melhor, origem = cortes, arq
    if not melhor:
        return []
    pilares = [(p.x, p.y) for p in getattr(edificio, "pilares", [])]
    if pilares:
        caixa = (min(x for x, _ in pilares) - ALEM_DO_PREDIO, min(y for _, y in pilares) - ALEM_DO_PREDIO,
                 max(x for x, _ in pilares) + ALEM_DO_PREDIO, max(y for _, y in pilares) + ALEM_DO_PREDIO)
        for c in melhor:
            c.a, c.b = encurtar(c.a, c.b, caixa)
    edificio.cortes = list(edificio.cortes) + melhor
    return [f"cortes do edifício {', '.join(c.titulo for c in melhor)} lidos de {origem.name}"]


def encurtar(a, b, caixa) -> tuple:
    """(a, b) do segmento recortado pelo retângulo `caixa` (x0, y0, x1, y1), Liang–Barsky; só encurta. O segmento que
    não cruza o retângulo fica como está."""
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, ax - caixa[0]), (dx, caixa[2] - ax), (-dy, ay - caixa[1]), (dy, caixa[3] - ay)):
        if abs(p) < 1e-12:
            if q < 0:
                return a, b
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
    if t0 >= t1:
        return a, b
    return ((round(ax + t0 * dx, 4), round(ay + t0 * dy, 4)), (round(ax + t1 * dx, 4), round(ay + t1 * dy, 4)))
