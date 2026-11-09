"""Planta de lançamento (J.1, ADR-0006): o que se desenha na planta de um pavimento. Sem Qt.

A planta é uma vista do modelo (PLANEJAMENTO 5.1), não um desenho paralelo: cada figura nasce de um elemento e leva o
ID dele. A geometria em planta é a mesma dos sólidos do 3D (`geometria.solidos`), então planta e 3D não divergem.

O que entra (hipóteses DUVIDAS D-30, até o Eng. Rodrigo confirmar):
- pilares que tocam o nível da planta, na ocorrência 1:
  - "passa": tem lance na planta e no pavimento de baixo; contorno cheio e preenchido;
  - "nasce": tem lance na planta e nenhum no de baixo; contorno cheio, preenchido e com as diagonais;
  - "morre": tem lance só no pavimento de baixo (chega e para); contorno tracejado, sem preenchimento;
  a seção mostrada é a do lance que sobe, ou a do lance que chega quando o pilar morre;
- vigas da planta: a faixa de cada trecho (largura, alinhamento e excentricidade) e o eixo, que é o que o snap pega;
- lajes da planta com os furos, e as aberturas hospedadas nelas (marcadas com as diagonais, como o furo);
- vizinhos esmaecidos: vigas, lajes e aberturas do pavimento de baixo (padrão) ou de cima, como referência; não se
  selecionam nem dão snap.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Sequence

from estructo.geometria import poligonos as pg
from estructo.geometria import snaps
from estructo.geometria.solidos import _anti_horario, faixa_viga, retangulo_pilar

Ponto = tuple[float, float]

CAMADAS = ("ativo", "abaixo", "acima")
VIZINHOS = ("Nenhum", "Abaixo", "Acima", "Abaixo e acima")
VIZINHOS_PADRAO = "Abaixo"
SITUACOES_PILAR = ("passa", "nasce", "morre")


@dataclass(frozen=True)
class Figura:
    elemento_id: str
    tipo: str                               # "Pilar", "Viga", "Laje", "Abertura"
    nome: str
    contornos: tuple[tuple[Ponto, ...], ...]   # anti-horários; viga = um por trecho
    furos: tuple[tuple[Ponto, ...], ...] = ()
    camada: str = "ativo"
    situacao: str = ""                      # pilar: passa, nasce ou morre
    eixo: tuple[Ponto, ...] = ()            # viga: polilinha do eixo; pilar: ponto de inserção
    rotulo: str = ""
    posicao_rotulo: Ponto = (0.0, 0.0)

    @property
    def tracejado(self) -> bool:
        return self.situacao == "morre"

    @property
    def diagonais(self) -> bool:
        return self.situacao == "nasce" or self.tipo == "Abertura"


def _cm(valor: float) -> str:
    return f"{valor * 100:.4g}"


def _ordenados(edificio):
    return sorted(edificio.pavimentos, key=lambda p: p.cota)


def vizinhos_do_pavimento(edificio, pavimento_id: str, vizinhos: str = VIZINHOS_PADRAO) -> list[tuple[str, object]]:
    """(camada, pavimento) dos vizinhos pedidos."""
    if vizinhos not in VIZINHOS:
        raise ValueError(f"vizinhos desconhecido: {vizinhos}")
    ordem = _ordenados(edificio)
    ids = [p.id for p in ordem]
    if pavimento_id not in ids:
        return []
    i = ids.index(pavimento_id)
    saida = []
    if vizinhos in ("Abaixo", "Abaixo e acima") and i > 0:
        saida.append(("abaixo", ordem[i - 1]))
    if vizinhos in ("Acima", "Abaixo e acima") and i + 1 < len(ordem):
        saida.append(("acima", ordem[i + 1]))
    return saida


def situacao_do_pilar(edificio, pilar, pavimento_id: str) -> tuple[str, object] | None:
    """(situação, pavimento do lance mostrado) do pilar na planta; None se ele não toca o nível dela."""
    from estructo.modelo.elementos import plantas_do_pilar
    plantas = plantas_do_pilar(edificio, pilar)
    ids = [p.id for p in plantas]
    ordem = [p.id for p in _ordenados(edificio)]
    if pavimento_id not in ordem:
        return None
    i = ordem.index(pavimento_id)
    sobe = pavimento_id in ids
    chega = i > 0 and ordem[i - 1] in ids
    if sobe:
        return ("passa" if chega else "nasce"), plantas[ids.index(pavimento_id)]
    if chega:
        return "morre", plantas[ids.index(ordem[i - 1])]
    return None


def _figuras_pilares(edificio, pavimento) -> list[Figura]:
    from estructo.modelo import pavimento_tipo as pt
    saida = []
    for pilar in edificio.pilares:
        sit = situacao_do_pilar(edificio, pilar, pavimento.id)
        if sit is None:
            continue
        situacao, planta = sit
        indice = 1 if situacao != "morre" else max(int(planta.repeticoes), 1)   # o lance que chega é o último
        p = pt.resolver(pilar, planta.id, indice)
        lance = p.lance(planta.id)
        if lance is None:
            continue
        base = _anti_horario(retangulo_pilar(p.x, p.y, lance.b, lance.h, p.angulo, p.insercao))
        saida.append(Figura(pilar.id, "Pilar", pilar.nome, (base,), situacao=situacao, eixo=((p.x, p.y),),
                            rotulo=f"{pilar.nome} {_cm(lance.b)}x{_cm(lance.h)}",
                            posicao_rotulo=(max(q[0] for q in base), max(q[1] for q in base))))   # canto de cima à direita
    return saida


def _figuras_vigas(pavimento, camada: str) -> list[Figura]:
    from estructo.modelo import pavimento_tipo as pt
    saida = []
    for viga in pavimento.vigas:
        v = pt.resolver(viga, pavimento.id, 1)
        pontos = tuple((float(x), float(y)) for x, y in v.pontos)
        trechos = [(a, b) for a, b in zip(pontos, pontos[1:]) if math.hypot(b[0] - a[0], b[1] - a[1]) > pg.TOL]
        if not trechos:
            continue
        faixas = tuple(faixa_viga(a, b, v.b, v.alinhamento, v.excentricidade) for a, b in trechos)
        a, b = max(trechos, key=lambda t: math.hypot(t[1][0] - t[0][0], t[1][1] - t[0][1]))
        rotulo = f"{viga.nome} {_cm(v.b)}x{_cm(v.h)}" + (f" dfs {_cm(v.dfs)}" if abs(v.dfs) > pg.TOL else "")
        saida.append(Figura(viga.id, "Viga", viga.nome, faixas, camada=camada, eixo=pontos, rotulo=rotulo,
                            posicao_rotulo=((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)))
    return saida


def _figuras_lajes(pavimento, camada: str) -> list[Figura]:
    from estructo.modelo import pavimento_tipo as pt
    saida = []
    for laje in pavimento.lajes:
        lj = pt.resolver(laje, pavimento.id, 1)
        if len(lj.contorno) < 3 or pg.area(lj.contorno) <= pg.TOL_AREA:
            continue
        contorno = _anti_horario(lj.contorno)
        furos = tuple(_anti_horario(f) for f in lj.furos if len(f) >= 3)
        rotulo = f"{laje.nome} h={_cm(lj.espessura)}" + (f" reb. {_cm(lj.rebaixo)}" if abs(lj.rebaixo) > pg.TOL else "")
        saida.append(Figura(laje.id, "Laje", laje.nome, (contorno,), furos, camada=camada, rotulo=rotulo,
                            posicao_rotulo=pg.centroide(contorno)))
    for ab in pavimento.aberturas:
        a = pt.resolver(ab, pavimento.id, 1)
        if len(a.contorno) < 3 or pg.area(a.contorno) <= pg.TOL_AREA:
            continue
        contorno = _anti_horario(a.contorno)
        saida.append(Figura(ab.id, "Abertura", ab.nome, (contorno,), camada=camada, rotulo=ab.nome,
                            posicao_rotulo=pg.centroide(contorno)))
    return saida


def figuras_da_planta(edificio, pavimento_id: str, vizinhos: str = VIZINHOS_PADRAO) -> list[Figura]:
    """Figuras da planta do pavimento: as do ativo e as dos vizinhos esmaecidos. Ordem de desenho: vizinhos,
    lajes, aberturas, vigas, pilares."""
    pavimento = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pavimento is None:
        return []
    saida: list[Figura] = []
    for camada, viz in vizinhos_do_pavimento(edificio, pavimento_id, vizinhos):
        saida += _figuras_lajes(viz, camada) + _figuras_vigas(viz, camada)
    saida += _figuras_lajes(pavimento, "ativo")
    saida += _figuras_vigas(pavimento, "ativo")
    saida += _figuras_pilares(edificio, pavimento)
    return saida


def referencias_de_snap(figuras: Iterable[Figura]) -> snaps.Referencias:
    """Pontos e segmentos das figuras do pavimento ativo (os vizinhos não dão snap)."""
    pontos: list[Ponto] = []
    segmentos: list[tuple[Ponto, Ponto]] = []
    for f in figuras:
        if f.camada != "ativo":
            continue
        for anel in f.contornos + f.furos:
            pontos += anel
            segmentos += list(zip(anel, anel[1:] + anel[:1]))
        pontos += f.eixo
        segmentos += list(zip(f.eixo, f.eixo[1:]))
    return snaps.referencias(pontos, segmentos)


def caixa(figuras: Sequence[Figura]) -> tuple[float, float, float, float] | None:
    """(xmin, ymin, xmax, ymax) de todas as figuras."""
    pts = [p for f in figuras for anel in f.contornos for p in anel]
    if not pts:
        return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def passo_grade(metros_por_pixel: float, minimo_px: float = 24.0) -> float:
    """Menor passo da série 1, 2, 5 × 10ⁿ (m) com pelo menos `minimo_px` pixels entre as linhas da grade."""
    if not metros_por_pixel > 0:
        raise ValueError("escala inválida")
    alvo = metros_por_pixel * minimo_px
    n = math.floor(math.log10(alvo))
    for k in (n, n + 1):
        for m in (1, 2, 5):
            passo = m * 10.0 ** k
            if passo >= alvo * (1 - 1e-12):
                return passo
    return 10.0 ** (n + 2)
