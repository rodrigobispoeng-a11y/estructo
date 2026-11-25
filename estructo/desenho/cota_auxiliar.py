"""Cota auxiliar ao mover a ponta de um ferro (pedido do Eng. Rodrigo, 24/11/2026 22h41: «mover uma ponta de um ferro
faz com que uma cota auxiliar surja em relação à face mais próxima seguindo as regras que já definimos»).

Enquanto o grip da ponta do trecho reto anda, aparece na tela (só prévia, não entra no documento) a cota da ponta até a
face de apoio mais perto, pelas regras da cota da ponta solta da viga (`aplicacoes.viga_desenho._cotas_das_pontas`,
18/11/2026):
- a face é a de PILAR (s0 ou s1 de um apoio pilar);
- a cota não atravessa outro apoio (a ponta pode estar dentro do próprio pilar da face);
- a ponta amarrada na extremidade da viga (a menos de 5 cm) não se cota;
- valor em cm inteiros (round); abaixo de 1 cm, sem cota;
- a linha fica 4 mm de papel acima da barra (COTA_SOBRE_BARRA), passa 1,8 mm além das pontas (COTA_ALEM), com tiques
  de 45° e linhas de chamada da barra e da face.
As faces vêm de `aplicacao["apoios_elevacao"]` (detalhes novos de viga); nos detalhes antigos, das linhas auxiliares das
faces (nível 234, traço longo-traço curto) que cruzam a altura da barra, todas tratadas como face de pilar.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.desenho.detalhes_tipicos import Primitiva

NIVEL_FACES = 234                  # `viga_desenho.N_FACES`
COTA_SOBRE_BARRA_MM, COTA_ALEM_MM, TIQUE_MM, PONTA_AMARRADA = 4.0, 1.8, 1.5, 0.05
AFASTA_TEXTO_MM, ALTURA_TEXTO_MM = 1.0, 2.0


@dataclass
class CotaAuxiliar:
    ponta: tuple
    face: float                    # x da face (m do documento)
    valor: int                     # cm
    linhas: list                   # Primitiva («Linha»)
    texto: tuple                   # (texto, ponto centro-baixo, altura mm)


def _apoios(doc, y: float):
    """[(s0, s1, pilar)] dos apoios na elevação: os gravados pelo detalhe ou, sem eles, as linhas das faces."""
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    gravados = ap.get("apoios_elevacao")
    if gravados:
        return [(float(a["s0"]), float(a["s1"]), bool(a.get("pilar", True))) for a in gravados]
    xs = set()
    for o in doc.objetos:
        p = o.primitiva
        if o.nivel != NIVEL_FACES or p is None or p.tipo != "Linha" or len(p.pontos) != 2:
            continue
        (x0, y0), (x1, y1) = p.pontos
        if abs(x0 - x1) < 1e-6:
            xs.add(round(float(x0), 6))
    return [(x, x, True) for x in sorted(xs)]


def cota_da_ponta_movida(doc, ferro, ponta) -> CotaAuxiliar | None:
    """A cota auxiliar da `ponta` (m) do ferro já com a ponta nova; None se a barra não é horizontal, a ponta está
    amarrada na extremidade, não há face de pilar alcançável ou o valor fica abaixo de 1 cm."""
    pts = [tuple(map(float, q)) for q in getattr(ferro, "pontos", ()) or ()]
    if len(pts) < 2:
        return None
    px, py = float(ponta[0]), float(ponta[1])
    # o trecho reto que termina na ponta precisa ser horizontal (barra longitudinal da elevação)
    viz = next((q for q in (pts[1], pts[-2]) if (pts[0] if q is pts[1] else pts[-1]) == (px, py)), None)
    reto = [(a, b) for a, b in zip(pts, pts[1:]) if (px, py) in (a, b) and abs(a[1] - b[1]) < 1e-6
            and abs(a[0] - b[0]) > 1e-6]
    if not reto and viz is None:
        reto = [(a, b) for a, b in zip(pts, pts[1:]) if abs(a[1] - b[1]) < 1e-6 and abs(a[0] - b[0]) > 1e-6
                and min(math.dist((px, py), a), math.dist((px, py), b)) < 1e-6]
    if not reto:
        return None
    apoios = _apoios(doc, py)
    if not apoios:
        return None
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    comprimento = ap.get("comprimento_elevacao")
    if comprimento is not None and (px < PONTA_AMARRADA or px > float(comprimento) - PONTA_AMARRADA):
        return None
    opcoes = []
    for k, (s0, s1, pilar) in enumerate(apoios):
        if not pilar:
            continue
        for f in {s0, s1}:
            lo, hi = sorted((px, f))
            if any(j != k and o0 < hi - 1e-6 and o1 > lo + 1e-6 for j, (o0, o1, _p) in enumerate(apoios)):
                continue                             # não atravessa outro apoio
            opcoes.append((abs(f - px), f))
    if not opcoes:
        return None
    dist, face = min(opcoes)
    valor = round(dist * 100.0)
    if valor < 1:
        return None
    mm = float(doc.escala) / 1000.0
    yc = py + COTA_SOBRE_BARRA_MM * mm
    a, b = sorted((px, face))
    alem = COTA_ALEM_MM * mm
    t = TIQUE_MM * mm / math.sqrt(2.0)
    linhas = [Primitiva("Linha", [(a - alem, yc), (b + alem, yc)]),
              Primitiva("Linha", [(px, py + 0.5 * mm), (px, yc + alem)]),
              Primitiva("Linha", [(face, py), (face, yc + alem)])]
    linhas += [Primitiva("Linha", [(x - t, yc - t), (x + t, yc + t)]) for x in (a, b)]
    texto = (str(valor), ((a + b) / 2, yc + AFASTA_TEXTO_MM * mm), ALTURA_TEXTO_MM)
    return CotaAuxiliar((px, py), face, valor, linhas, texto)
