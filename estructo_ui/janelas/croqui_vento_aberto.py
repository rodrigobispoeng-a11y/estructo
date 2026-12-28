"""VN.5: a figura da calculadora de vento em barras, reticulados planos e torres. `c` é o `CroquiVento`; nenhuma conta nova aqui."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen, QPolygonF

from estructo import unidades as un
from estructo.cargas import calculadora_vento as cv
from estructo.cargas import vento_reticulados as vt
from estructo_ui.janelas import croqui_vento as base

LADO = 0.52
PAINEL_MAX = 24                         # divisões desenhadas ao longo do reticulado


def desenhar(c, p) -> None:
    alto, meio = c.height() - 40.0, c.width() * LADO
    {cv.BARRA: _barra, cv.RETICULADO: _reticulado, cv.TORRE: _torre}[c.dados.tipo](c, p, QRectF(0, 0, meio, alto), QRectF(meio, 0, c.width() - meio, alto))


def _texto(valor: float, metro: bool = False, fina: bool = False) -> str:
    """`fina`: uma casa a mais, para as forças pequenas das barras."""
    grandeza = "forca_por_comprimento" if metro else "forca"
    unidade = un.unidade_de_apresentacao(grandeza)
    return f"{un.formatar_numero(un.de_interna(valor, grandeza, unidade), (3 if metro else 2) + fina)} {unidade}".replace("-", "−")


def _valor(c, nome: str) -> float | None:
    return next((f.valor for f in c.incidencia.forcas if f.nome == nome), None) if c.incidencia is not None else None


def _terreno(c, p, larg: float) -> None:
    p.setPen(QPen(c.cor("texto_secundario"), 1))
    p.drawLine(c.tela(0, 0) - QPointF(34, 0), c.tela(larg, 0) + QPointF(34, 0))


def _vento(c, p, centro: QPointF, graus: float, distancia: float) -> None:
    """A seta do vento chegando ao `centro`, parada a `distancia` dele; 0° anda para a direita e 90° para cima."""
    u = QPointF(math.cos(math.radians(graus)), -math.sin(math.radians(graus)))
    ate = centro - u * distancia
    de = ate - u * 46
    c._seta(p, de, ate, c.cor("petroleo"), 3.0)
    p.setPen(c.cor("petroleo"))
    onde = de - u * 26 if abs(u.x()) > 0.3 else de - u * 12
    if abs(u.y()) < 0.3:
        onde = (de + ate) / 2 + QPointF(0, -16)
    p.drawText(QRectF(onde.x() - 30, onde.y() - 9, 60, 18), Qt.AlignmentFlag.AlignCenter, "Vento")


def _carga(p, c, de: QPointF, u: QPointF, tamanho: float, texto: str, lado: QPointF | None = None) -> None:
    cor = QColor(base.PRESSAO)
    ate = de + u * tamanho
    c._seta(p, de, ate, cor, 2.2)
    c._rotulo(p, ate + (lado if lado is not None else u * 30), texto, cor)


# --- barra -----------------------------------------------------------------------------------------------------------
def _barra(c, p, esq: QRectF, dir_: QRectF) -> None:
    d = c.dados
    fio, topo = d.perfil in vt.FIOS, d.altura_total
    c._titulo(p, esq.left(), esq.right(), f"Elevação · {base._n(d.comprimento)} m de comprimento")
    larg, alt = (d.comprimento, topo) if d.eixo_horizontal else (d.barra, topo)
    c._enquadrar(esq.adjusted(80, 88, -110, -58), larg, alt)
    _terreno(c, p, larg)
    grossa = max(c.esc * d.barra, 4.0)
    a, b = (c.tela(0, topo), c.tela(larg, topo)) if d.eixo_horizontal else (c.tela(larg / 2, d.afastamento), c.tela(larg / 2, topo))
    p.setPen(QPen(c.cor("texto"), grossa + 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
    p.drawLine(a, b)
    p.setPen(QPen(c.cor("bloco_concreto"), grossa - 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
    p.drawLine(a, b)
    if not fio and d.extremos != cv.DOIS_LIVRES:                          # as placas que fecham os extremos
        p.setPen(QPen(c.cor("texto"), 4))
        lado = QPointF(0, 16) if d.eixo_horizontal else QPointF(16, 0)
        for ponto in (a, b)[:1 if d.extremos == cv.UM_LIVRE else 2]:
            p.drawLine(ponto - lado, ponto + lado)
    if d.eixo_horizontal:
        c.cota(p, (0, topo), (larg, topo), f"{base._n(d.comprimento)} m", 30.0)
        if c.esc * topo > 40.0:
            c.cota(p, (larg, topo), (larg, 0), f"{base._n(topo)} m", 34.0)
    else:
        c.cota(p, (larg, topo), (larg, d.afastamento), f"{base._n(d.comprimento)} m", 44.0)
        if c.esc * d.afastamento > 40.0:
            c.cota(p, (larg, d.afastamento), (larg, 0), f"{base._n(d.afastamento)} m", 44.0)
    metro = _valor(c, "Força por metro")
    c._titulo(p, dir_.left(), dir_.right(), f"Seção · {'c' if d.perfil in vt.PERFIS else 'd'} = {f'{1000 * d.barra:.4g}'.replace('.', ',')} mm"
              + (f" · {_texto(metro, True, True)}" if metro is not None else ""))
    if d.perfil not in vt.PERFIS:
        c._enquadrar(dir_.adjusted(150, 110, -150, -90), 1.0, 1.0)
        centro, raio = c.tela(0.5, 0.5), c.esc / 2
        p.setPen(QPen(c.cor("texto"), 2.0))
        p.setBrush(c.cor("bloco_concreto"))
        p.drawEllipse(centro, raio, raio)
        p.setBrush(Qt.BrushStyle.NoBrush)
        _vento(c, p, centro, 0.0, raio + 16)
        total = _valor(c, "Força perpendicular à corda" if fio else "Arrasto")
        if total is not None:
            _carga(p, c, centro + QPointF(raio + 8, 0), QPointF(1, 0), 46, _texto(total, fina=True), QPointF(0, -18))
        return
    perfil = vt.PERFIS[d.perfil]
    xs, ys = ([q[k] for parte in perfil.partes for q in parte] for k in (0, 1))
    c._enquadrar(dir_.adjusted(140, 120, -140, -110), max(xs) - min(xs), max(ys) - min(ys))
    secao = QPainterPath()
    for parte in perfil.partes:
        caminho = QPainterPath()
        caminho.addPolygon(QPolygonF([c.tela(x - min(xs), y - min(ys)) for x, y in parte]))
        caminho.closeSubpath()
        secao = secao.united(caminho)
    p.setPen(QPen(c.cor("texto"), 1.6))
    p.setBrush(c.cor("bloco_concreto"))
    p.drawPath(secao.simplified())
    p.setBrush(Qt.BrushStyle.NoBrush)
    caixa = secao.boundingRect()
    centro, raio = caixa.center(), math.hypot(caixa.width(), caixa.height()) / 2
    _vento(c, p, centro, c.incidencia.angulo if c.incidencia is not None else 0.0, raio + 10)
    fx, fy = _valor(c, "Força Fx"), _valor(c, "Força Fy")
    if fx is None or fy is None:
        return
    maior = max(abs(fx), abs(fy))
    for nome, f, graus in (("Fx", fx, perfil.eixo), ("Fy", fy, perfil.eixo + 90.0)):
        if abs(f) < 1e-9:
            continue
        s = 1.0 if f > 0 else -1.0
        u = QPointF(math.cos(math.radians(graus)), -math.sin(math.radians(graus))) * s
        _carga(p, c, centro, u, raio + 14 + 26 * abs(f) / maior, f"{nome} = {_texto(f, fina=True)}", QPointF(u.x() * 48, u.y() * 14))


# --- reticulado plano ------------------------------------------------------------------------------------------------
def _trelica(c, p, cantos, n: int) -> None:
    """Contorno com `n` painéis em Z entre as linhas de baixo e de cima. `cantos`: (baixo esquerda, baixo direita, cima direita, cima esquerda)."""
    a, b, cc, dd = cantos
    embaixo = [a + (b - a) * k / n for k in range(n + 1)]
    em_cima = [dd + (cc - dd) * k / n for k in range(n + 1)]
    p.setPen(QPen(c.cor("texto"), 1.2))
    for k in range(n):
        p.drawLine(*((embaixo[k], em_cima[k + 1]) if k % 2 == 0 else (em_cima[k], embaixo[k + 1])))
        p.drawLine(embaixo[k], em_cima[k])
    p.setPen(QPen(c.cor("texto"), 2.4))
    p.drawPolygon(QPolygonF([a, b, cc, dd]))


def _reticulado(c, p, esq: QRectF, dir_: QRectF) -> None:
    d = c.dados
    topo, z0 = d.altura_total, d.afastamento
    area = d.comprimento * d.altura
    c._titulo(p, esq.left(), esq.right(), f"Vista de frente · Ae = {base._n(d.indice * area)} m², ϕ = {base._n(d.indice)}")
    c._enquadrar(esq.adjusted(50, 60, -110, -58), d.comprimento, topo)
    _terreno(c, p, d.comprimento)
    em_pe = d.altura > d.comprimento
    n = max(1, min(PAINEL_MAX, round(max(d.altura, d.comprimento) / min(d.altura, d.comprimento))))
    a, b, cc, dd = (c.tela(x, z) for x, z in ((0, z0), (d.comprimento, z0), (d.comprimento, topo), (0, topo)))
    _trelica(c, p, (a, dd, cc, b) if em_pe else (a, b, cc, dd), n)
    c.cota(p, (0, topo), (d.comprimento, topo), f"{base._n(d.comprimento)} m", 24.0)
    c.cota(p, (d.comprimento, topo), (d.comprimento, z0), f"{base._n(d.altura)} m", 44.0)
    if c.esc * z0 > 40.0:
        c.cota(p, (d.comprimento, z0), (d.comprimento, 0), f"{base._n(z0)} m", 44.0)
    c._titulo(p, dir_.left(), dir_.right(), "Perfil" + (f" · {d.planos} planos a cada {base._n(d.entre_planos)} m" if d.planos > 1 else ""))
    larg = max(d.entre_planos * (d.planos - 1), 0.01)
    c._enquadrar(dir_.adjusted(120, 78, -110, -58), larg, topo)
    _terreno(c, p, larg)
    for k in range(d.planos):
        x = d.entre_planos * k if d.planos > 1 else larg / 2
        p.setPen(QPen(c.cor("texto"), 4.0))
        p.drawLine(c.tela(x, z0), c.tela(x, topo))
    meio = z0 + d.altura / 2
    primeiro = c.tela(0 if d.planos > 1 else larg / 2, meio)
    _vento(c, p, primeiro, 0.0, 14)
    um, outros = _valor(c, "Arrasto" if d.planos == 1 else "Arrasto no plano de barlavento"), _valor(c, "Arrasto em cada plano protegido")
    if um is None:
        return
    for k in range(d.planos):
        de = c.tela(d.entre_planos * k if d.planos > 1 else larg / 2, topo) + QPointF(0, -8)
        f = um if k == 0 else outros
        cor = QColor(base.PRESSAO)
        c._seta(p, de, de + QPointF(14 + 22 * f / um, 0), cor, 2.2)
        if k in (0, 1) or k == d.planos - 1 and c.esc * larg / max(d.planos - 1, 1) > 90:
            c._rotulo(p, de + QPointF(24, -15 if k == 0 or c.esc * d.entre_planos > 90 else -33), _texto(f), cor)


# --- torre -----------------------------------------------------------------------------------------------------------
def _torre(c, p, esq: QRectF, dir_: QRectF) -> None:
    d, inc = c.dados, c.incidencia
    larg = max(d.largura, d.largura_topo)
    c._titulo(p, esq.left(), esq.right(), f"Elevação · topo a {base._n(d.altura_total)} m")
    c._enquadrar(esq.adjusted(140, 40, -120, -58), larg, d.altura_total)
    _terreno(c, p, larg)
    trechos = cv.trechos_da_torre(d)
    forcas = [f.valor for f in inc.forcas if f.nome.startswith("Arrasto") and f.nome != "Arrasto total"] if inc is not None else []
    maior = max(forcas, default=1.0)
    antes = None
    for k, (z0, z1, b0, b1, *_fi) in enumerate(trechos):
        cantos = [c.tela(larg / 2 + s * b / 2, z) for s, b, z in ((-1, b0, z0), (1, b0, z0), (1, b1, z1), (-1, b1, z1))]
        n = max(1, min(PAINEL_MAX // len(trechos) + 1, round(2 * (z1 - z0) / (b0 + b1))))
        _trelica(c, p, (cantos[0], cantos[3], cantos[2], cantos[1]), n)
        if k < len(forcas):
            ate = (cantos[0] + cantos[3]) / 2 - QPointF(4, 0)
            de = ate - QPointF(16 + 30 * forcas[k] / maior, 0)
            if antes is None or antes - de.y() >= 9.0:
                c._seta(p, de, ate, QColor(base.PRESSAO), 2.0)
                if antes is None or antes - de.y() >= 18.0:
                    c._rotulo(p, de - QPointF(34, 0), _texto(forcas[k]), QColor(base.PRESSAO))
                antes = de.y()
    c.cota(p, (larg, d.altura_total), (larg, d.afastamento), f"{base._n(d.altura)} m", 44.0)
    if c.esc * d.afastamento > 40.0:
        c.cota(p, (larg, d.afastamento), (larg, 0), f"{base._n(d.afastamento)} m", 44.0)
    base_x = (larg - d.largura) / 2
    c.cota(p, (base_x + d.largura, 0), (base_x, 0), f"{base._n(d.largura)} m", 20.0)
    c._titulo(p, dir_.left(), dir_.right(), "Planta · partes do arrasto em cada face" if inc is not None else "Planta")
    quadrada = d.secao_torre == vt.QUADRADA
    h = 1.0 if quadrada else math.sqrt(3) / 2
    c._enquadrar(dir_.adjusted(130, 100, -130, -110), 1.0, h)
    cantos = ((0, 0), (0, 1), (1, 1), (1, 0)) if quadrada else ((0, 0), (0.5, h), (1, 0))
    # as faces na ordem da Tabela 30: I embaixo, II à esquerda e as outras no sentido horário
    lados = [(cantos[-1], cantos[0]), *zip(cantos, cantos[1:])]
    p.setPen(QPen(c.cor("texto"), 2.4))
    p.setBrush(c.cor("bloco_concreto"))
    p.drawPolygon(QPolygonF([c.tela(*q) for q in cantos]))
    p.setBrush(c.cor("texto"))
    for q in cantos:
        p.drawEllipse(c.tela(*q), 5, 5)
    p.setBrush(Qt.BrushStyle.NoBrush)
    centro = c.tela(0.5, 0.5 if quadrada else h / 3)
    vento = next((v for v in vt.VENTOS[d.secao_torre] if inc is not None and v.nome == inc.nome), vt.VENTOS[d.secao_torre][0])
    raio = c.esc * (0.5 if quadrada and vento.direcao == 90.0 else math.sqrt(0.5) if quadrada else h / 3 if vento.direcao == 90.0 else 2 * h / 3)
    w = (math.cos(math.radians(vento.direcao)), math.sin(math.radians(vento.direcao)))
    partes = {f.nome: f.valor for f in inc.forcas if f.nome.startswith("Face ")} if inc is not None else {}
    total = sum(forcas) or 1.0
    for nome, ((xa, ya), (xb, yb)) in zip(cv.FACES_DA_TORRE, lados):
        a, b = c.tela(xa, ya), c.tela(xb, yb)
        m = (a + b) / 2
        para_dentro = centro - m
        dentro = m + para_dentro / math.hypot(para_dentro.x(), para_dentro.y()) * 20
        p.setPen(c.cor("texto_secundario"))
        p.drawText(QRectF(dentro.x() - 14, dentro.y() - 9, 28, 18), Qt.AlignmentFlag.AlignCenter, nome)
        comp = math.hypot(xb - xa, yb - ya)
        t = ((xb - xa) / comp, (yb - ya) / comp)
        fora = QPointF(-para_dentro.x(), -para_dentro.y()) / math.hypot(para_dentro.x(), para_dentro.y())
        ao_longo, cor = QPointF(t[0], -t[1]), QColor(base.PRESSAO)
        normal, no_plano = (partes.get(f"Face {nome}, {chave}", 0.0) / total for chave in ("perpendicular a ela", "no plano dela"))
        ventilada = fora.x() * w[0] - fora.y() * w[1] < 0.0                 # o vento chega por fora desta face
        lugar = c.esc * 0.24 if no_plano > 0.0 or ventilada else 0.0                     # as setas ficam por fora da torre, lado a lado
        if normal > 0.0:
            de, ate = m - ao_longo * lugar + fora * 4, m - ao_longo * lugar + fora * (22 + 50 * normal)
            c._seta(p, *((ate, de) if ventilada else (de, ate)), cor, 2.0)
            c._rotulo(p, ate + QPointF(fora.x() * 20, fora.y() * 12), base._n(normal), cor)
        if no_plano > 0.0:
            s = 1.0 if t[0] * w[0] + t[1] * w[1] > 0 else -1.0
            onde, meia = m + ao_longo * lugar + fora * 10, ao_longo * (s * (11 + 25 * no_plano))
            c._seta(p, onde - meia, onde + meia, cor, 2.0)
            c._rotulo(p, onde + QPointF(fora.x() * 24, fora.y() * 16), base._n(no_plano), cor)
    if vento.direcao == 60.0:                                                # na linha da face II, a que é paralela a ele
        _vento(c, p, c.tela(0, 0), 60.0, 12)
    else:
        _vento(c, p, centro, vento.direcao, raio + 22)
