"""Cota auxiliar ao mover a ponta de um ferro (pedido do Eng. Rodrigo, 24/11/2026 22h41: «mover uma ponta de um ferro
faz com que uma cota auxiliar surja em relação à face mais próxima seguindo as regras que já definimos»).

Enquanto o grip da ponta do trecho reto anda, aparece na tela (só prévia, não entra no documento) a cota da ponta até a
face de apoio mais perto, pelas regras da cota da ponta solta da viga (`aplicacoes.viga_desenho._cotas_das_pontas`,
18/11/2026):
- a face é a de PILAR (s0 ou s1 de um apoio pilar);
- a cota não atravessa outro apoio (a ponta pode estar dentro do próprio pilar da face);
- a ponta amarrada na extremidade da viga (a menos de 5 cm) não se cota;
- valor em cm inteiros (round); abaixo de 1 cm, sem cota;
- o desenho é o da cota da ponta do detalhe (`viga_desenho._Viga._cota`), no estilo de cota dos detalhes
  (`estilos_cota.DETALHE`, 06/12/2026): linha tracejada como antes (nível 236), 4 mm acima da barra, 1,8 mm além das
  chamadas; chamadas de 1 mm da barra a 1,8 mm além da linha; tique de 1,5 mm a 45°; o valor (2 mm) do lado de fora.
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
    texto: tuple                   # (texto, canto de baixo à esquerda, altura mm)
    objetos: list = None           # ObjetoDesenho nos níveis da cota da ponta (236 a linha tracejada; chamadas, tiques e texto no 252)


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


def cota_da_ponta_movida(doc, ferro, ponta, ident: str = "") -> CotaAuxiliar | None:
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
    # o mesmo desenho da cota da ponta do detalhe (Eng. Rodrigo, 24/11/2026 23h11: «no mesmo padrão da cota que cota
    # as pontas de ferro hoje»): `viga_desenho._Viga._cota`, em cm de papel, com os mesmos níveis e o mesmo tracejado
    from types import SimpleNamespace

    from estructo.aplicacoes import pilar_detalhe as pd
    from estructo.aplicacoes import viga_desenho as vd
    det = pd._Det(int(doc.escala), int(doc.escala), pd.ESTILOS[pd.MODELO_LANCE])
    m = det.m                                        # m do documento por cm de papel
    a, b = sorted((px, face))
    yc = _posicao_livre(doc, ferro, ident, a, b, py, m)
    vd._Viga._cota(SimpleNamespace(d=det), a / m, b / m, yc / m, str(valor), py / m)
    objetos = det.objetos
    linhas = [o.primitiva for o in objetos if o.primitiva is not None]
    t = next(o.anotacao for o in objetos if o.anotacao is not None)
    texto = (t.texto, tuple(t.pontos[0]), t.altura_texto)
    return CotaAuxiliar((px, py), face, valor, linhas, texto, objetos)


def _caixas_ocupadas(doc, ident: str, m: float) -> list:
    """(x0, x1, y0, y1) em cm de papel dos objetos visíveis, fora o ferro movido: os textos pela largura em Romans."""
    from estructo.desenho import documento as dd
    from estructo.desenho import ferro_desenho as fdz
    from estructo.desenho.fonte_romans import largura_do_texto
    mm = m / 10.0                                    # m do documento por mm de papel
    saida = []
    for o in doc.visiveis():
        if o.id == ident:
            continue
        an = o.anotacao
        if an is not None and an.tipo == "Texto" and an.texto and an.pontos:
            x, y = map(float, an.pontos[0])
            h = float(an.altura_texto or 2.0)
            c = (x, y, x + largura_do_texto(an.texto, h) * mm, y + h * mm)
        elif o.ferro is not None:
            c = fdz.caixa(o.ferro)
        else:
            c = dd.caixa_objeto(o)
        if c is not None:
            saida.append((c[0] / m, c[2] / m, c[1] / m, c[3] / m))
    return saida


def _posicao_livre(doc, ferro, ident: str, a: float, b: float, py: float, m: float) -> float:
    """A altura (m) da linha da cota como o gerador a escolhe (`viga_desenho._Viga._colocar_cota`, pedido do Eng.
    Rodrigo, 24/11/2026 23h20: «a cota deve ocupar uma posição livre para não se sobrepor ao texto do ferro de cima»):
    logo acima da barra e, se bater, mais longe; na barra de cima, também abaixo da chamada (como a «69» da V1); a
    primeira sem choque com texto, ferro ou linha, senão a de menos choques."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho.ferramentas_ferro import categoria_do_ferro
    y = py / m
    xa, xb = a / m, b / m
    cand = [y + vd.COTA_SOBRE_BARRA, y + 0.75, y + 1.05, y + 1.4, y + 1.75]
    if categoria_do_ferro(doc, ferro).endswith("negativo"):
        cand += [y - vd.CHAMADA_SUP_2 - 0.2, y - vd.CHAMADA_SUP_2 - 0.55]
    else:
        cand += [y - vd.CHAMADA_INF - 0.2, y - vd.CHAMADA_INF - 0.55, y - vd.CHAMADA_INF - 0.9]
    ocupado = _caixas_ocupadas(doc, ident, m)

    def caixas(yc):
        cx = [(xa - 0.25, xb + 0.25 + (0.5 if xb - xa < 0.5 else 0.0),
               *((yc - 0.12, yc + 0.32) if yc > y else (yc - 0.32, yc + 0.12)))]   # o valor do lado de fora (06/12)
        lo, hi = sorted((yc, y))
        return cx + [(x - 0.03, x + 0.03, lo + 0.13, hi - 0.06) for x in (xa, xb)]

    def choques(yc):
        return sum(c[0] < o[1] and o[0] < c[1] and c[2] < o[3] and o[2] < c[3] for c in caixas(yc) for o in ocupado)

    melhor = min(cand, key=lambda c: (choques(c), cand.index(c)))
    return melhor * m
