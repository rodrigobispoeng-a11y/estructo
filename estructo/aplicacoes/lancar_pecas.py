"""Chapas e parafusos lançados na vista de trabalho (MET.25). Sem Qt.

A chapa fica no plano da vista ou encostada na face da peça que está atrás ou na frente dele; se encosta numa peça, já nasce soldada nela.
O grupo de parafusos é uma grade de linhas e colunas, perpendicular à vista.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.vistas_trabalho import VistaTrabalho

NO_PLANO, FACE_DA_FRENTE, FACE_DE_TRAS = "Plano da vista", "Face da frente", "Face de trás"
RETANGULAR, CIRCULAR = "Retangular", "Circular"
ARRANJOS = (RETANGULAR, CIRCULAR)
ONDE = (NO_PLANO, FACE_DA_FRENTE, FACE_DE_TRAS)
ALCANCE = 0.80                   # m, do plano da vista à face procurada


@dataclass(frozen=True)
class ValoresDaChapa:
    espessura: float = 9.5                           # mm
    aco: str = "ASTM A36"
    onde: str = NO_PLANO
    soldar: bool = True


@dataclass(frozen=True)
class ValoresDosParafusos:
    diametro: str = '3/4"'
    classe: str = "ASTM A325"
    linhas: int = 2
    colunas: int = 2
    passo_v: float = 0.070                           # m entre linhas
    passo_h: float = 0.070                           # m entre colunas
    onde: str = NO_PLANO
    arranjo: str = RETANGULAR                        # AS.7b: ou em círculo, com `linhas` e `colunas` sem uso
    quantidade: int = 6
    circulo: float = 0.200                           # m, o diâmetro que passa no centro dos parafusos
    inicio: float = 0.0                              # °, do primeiro, a partir da horizontal da vista


@dataclass(frozen=True)
class Lancado:
    diferenca: cm.Diferenca
    nome: str
    texto: str                                       # o que dizer a quem lançou
    ids: tuple[str, ...] = field(default=())


def retangulo(a, b) -> list[tuple[float, float]]:
    (x0, x1), (y0, y1) = sorted((a[0], b[0])), sorted((a[1], b[1]))
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def grade(centro, v: ValoresDosParafusos) -> list[tuple[float, float]]:
    """Os lugares, no plano da vista, em volta do centro."""
    if v.arranjo == CIRCULAR:
        gs = [math.radians(v.inicio) + 2 * math.pi * k / v.quantidade for k in range(v.quantidade)]
        return [(centro[0] + v.circulo / 2 * math.cos(g), centro[1] + v.circulo / 2 * math.sin(g)) for g in gs]
    return [(centro[0] + (k - (v.colunas - 1) / 2) * v.passo_h, centro[1] + (i - (v.linhas - 1) / 2) * v.passo_v)
            for i in range(v.linhas) for k in range(v.colunas)]


def _face(edificio, vista: VistaTrabalho, pontos, onde: str) -> float:
    """m do plano da vista à face das peças que passam por estes pontos dele."""
    if onde == NO_PLANO:
        return 0.0
    n = np.array(vista.normal, float)
    espaco = np.array([vista.no_espaco(*q) for q in pontos], float)
    caixa = np.vstack([espaco - ALCANCE * n, espaco + ALCANCE * n])
    vizinhos = pa.prismas(edificio, perto=(caixa.min(0) - 0.01, caixa.max(0) + 0.01))
    trechos = [t for p in espaco for x in vizinhos for t in x.trechos(p, n) if t[1] > -ALCANCE and t[0] < ALCANCE]
    if not trechos:
        raise cm.ComandoRecusado("não há peça de aço nesse lugar para encostar")
    return max(t[1] for t in trechos) if onde == FACE_DA_FRENTE else min(t[0] for t in trechos)


def _amostras(contorno) -> list[tuple[float, float]]:
    """O miolo e pontos logo para dentro dos cantos e dos lados."""
    from shapely.geometry import Polygon
    g = Polygon(contorno).representative_point()
    n = len(contorno)
    borda = [*contorno, *(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in ((contorno[k], contorno[(k + 1) % n]) for k in range(n)))]
    return [(g.x, g.y), *((x + 0.05 * (g.x - x), y + 0.05 * (g.y - y)) for x, y in borda)]


def chapa(edificio, vista: VistaTrabalho, contorno, v: ValoresDaChapa) -> Lancado:
    """A diferença que cria a chapa com este contorno (m, no plano da vista) e, se ela encosta numa peça, a solda dela nessa peça."""
    from shapely.geometry import Polygon
    contorno = [(float(x), float(y)) for x, y in contorno]
    if len(contorno) < 3 or not Polygon(contorno).is_valid or Polygon(contorno).area < 1e-6:
        raise cm.ComandoRecusado("o contorno da chapa se cruza ou não tem área")
    z = _face(edificio, vista, _amostras(contorno), v.onde)
    x0, y0 = min(x for x, _y in contorno), min(y for _x, y in contorno)
    origem = tuple(round(c + z * n, 6) + 0.0 for c, n in zip(vista.no_espaco(x0, y0), vista.normal))
    if ps._area(contorno) < 0:
        contorno = contorno[::-1]
    nova = ps.ChapaMetalica(ps.proximo_nome(edificio, "chapas_metalicas"), origem=origem, u=vista.u, v=vista.v,
                            contorno=[(round(x - x0, 6), round(y - y0, 6)) for x, y in contorno], espessura=float(v.espessura), aco=v.aco,
                            posicao={FACE_DA_FRENTE: ps.FRENTE, FACE_DE_TRAS: ps.ATRAS}.get(v.onde, ps.CENTRADA))
    if min(nova.medidas) < ps.LADO_MINIMO:
        raise cm.ComandoRecusado("a chapa precisa de pelo menos 10 mm de lado")
    dif = cm.criar(edificio, nova)
    texto = f"Chapa {nova.nome}, {nova.descricao} mm"
    dona = apoio_da_chapa(edificio, nova) if v.soldar else None
    if dona is None:
        return Lancado(dif, nova.nome, texto + (", solta: não encosta em nenhuma peça." if v.soldar else "."), (nova.id,))
    ident, nome = dona
    solda = ps.SoldaMetalica(ps.proximo_nome(edificio, "soldas_metalicas"), principal=ident, secundarias=[nova.id])
    dif = cm.Diferenca(f"Criar {nova.nome} soldada em {nome}", dif.edificio_id, criados=(*dif.criados, *cm.criar(edificio, solda).criados))
    return Lancado(dif, nova.nome, f"{texto}, soldada em {nome}.", (nova.id,))


def apoio_da_chapa(edificio, nova: ps.ChapaMetalica) -> tuple[str, str] | None:
    """(id, nome) da peça em que a chapa encosta: a mais pesada, de preferência um perfil."""
    p = pa.da_chapa(nova)
    vizinhos: dict[str, list] = {}
    for x in pa.prismas(edificio, perto=(p.caixa[0] - pa.CONTATO, p.caixa[1] + pa.CONTATO)):
        if x.id != nova.id:
            vizinhos.setdefault(x.id, []).append(x)
    todas = ps.pecas(edificio)
    tocam = [i for i, xs in vizinhos.items() if pa.folga([p], xs) <= pa.CONTATO]
    dona = max(tocam, key=lambda i: (todas[i][0] != ps.CHAPA, ps.massa(edificio, *todas[i])), default=None)
    return (dona, todas[dona][1].nome) if dona is not None else None


def parafusos(edificio, vista: VistaTrabalho, centro, v: ValoresDosParafusos) -> Lancado:
    """A diferença que cria o grupo de parafusos com o centro neste ponto do plano."""
    lugares = grade(centro, v)
    if v.arranjo == CIRCULAR:
        from estructo.aco.fabricacao import PARAFUSOS
        d = PARAFUSOS[v.diametro][0]
        entre = 1000 * v.circulo * math.sin(math.pi / v.quantidade)
        if v.quantidade > 1 and entre < 2.7 * d - 0.05:       # NBR 8800:2024, 6.3.9: a distância mínima entre centros de furos
            raise cm.ComandoRecusado(f"os parafusos ficam a {entre:.0f} mm um do outro, menos que 2,7 diâmetros ({2.7 * d:.0f} mm): aumente o círculo")
    z = _face(edificio, vista, lugares, v.onde)
    no_espaco = [tuple(round(c + z * n, 6) + 0.0 for c, n in zip(vista.no_espaco(*q), vista.normal)) for q in lugares]
    novo = ps.ParafusosMetalicos(ps.proximo_nome(edificio, "parafusos_metalicos"), lugares=no_espaco, direcao=tuple(-c + 0.0 for c in vista.normal),
                                 diametro=v.diametro, classe=v.classe)
    presos = pa.pegas(edificio, novo)
    vazios = sum(not g.trechos for g in presos)
    if vazios == len(presos):
        raise cm.ComandoRecusado("não há peça de aço nesse lugar para parafusar")
    todas = ps.pecas(edificio)
    nomes = list(dict.fromkeys(todas[i][1].nome for g in presos for i in g.ids))
    texto = f"{len(lugares)} parafusos {v.diametro} em {', '.join(nomes)}"
    aviso = f"; {vazios} fora das peças" if vazios else "; prendem uma peça só" if len(nomes) == 1 else ""
    return Lancado(cm.criar(edificio, novo), novo.nome, texto + aviso + ".", (novo.id,))


def medidas(a, b) -> str:
    """«300 × 200 mm», do retângulo que o traço faz."""
    return f"{round(1000 * math.fabs(b[0] - a[0]))} × {round(1000 * math.fabs(b[1] - a[1]))} mm"
