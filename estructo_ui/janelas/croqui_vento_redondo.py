"""VN.4: a figura da calculadora de vento em cilindros, cúpulas e corpos de seção constante. `c` é o `CroquiVento`; nenhuma conta nova aqui."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen, QPolygonF

from estructo.cargas import calculadora_vento as cv
from estructo.cargas import vento_outras_formas as vo
from estructo.cargas import vento_redondas as vr
from estructo_ui.janelas import croqui_vento as base

LADO = 0.5                             # a parte da largura que fica com a elevação


def desenhar(c, p) -> None:
    d = c.dados
    alto, meio = c.height() - 40.0, c.width() * LADO
    c._rotulos = []
    na_frente = f"diâmetro {base._n(d.largura)} m" if d.tipo != cv.CORPO else f"ℓ1 = {base._n(d.largura)} m"
    c._titulo(p, 0, meio, f"{'Vista de frente para o vento' if d.deitado or d.tipo == cv.CORPO else 'Elevação'} · topo a {base._n(d.altura_total)} m")
    larg = d.comprimento if d.deitado else d.largura
    c._enquadrar(QRectF(110, 108, meio - (234 if d.tipo == cv.CUPULA else 200), alto - 162), larg, d.altura_total)
    _elevacao(c, p, larg)
    c._titulo(p, meio, c.width(), f"{'Planta' if d.tipo == cv.CUPULA else 'Seção'} · {na_frente}")
    if d.tipo == cv.CORPO:
        pontos = vr.contorno(d.secao)
        fundo = max(x for x, _y in pontos) - min(x for x, _y in pontos)
        c._enquadrar(QRectF(meio + 120, 80, c.width() - meio - 210, alto - 140), fundo * d.largura, d.largura)
        _secao(c, p, pontos, fundo)
    else:
        c._enquadrar(QRectF(meio + 110, 100, c.width() - meio - 210, alto - 178), d.largura, d.largura)
        _circulo(c, p)
    for centro, texto, cor in c._rotulos:
        c._rotulo(p, centro, texto, cor)


def _vento(c, p, de: QPointF) -> None:
    c._seta(p, de, de + QPointF(46, 0), c.cor("petroleo"), 3.0)
    p.setPen(c.cor("petroleo"))
    p.drawText(QRectF(de.x() - 7, de.y() - 24, 60, 16), Qt.AlignmentFlag.AlignCenter, "Vento")


def _perfil(d) -> list[tuple[float, float, float]]:
    """(x, z, s) da cobertura, da borda de barlavento à de sotavento."""
    z0, r = d.altura_total - (d.flecha if d.tipo == cv.CUPULA else d.altura_da_cobertura), d.largura / 2
    if d.tipo == cv.CILINDRO and d.cobertura == cv.TOPO_CONICO:
        return [(r * (1 + s), z0 + d.flecha * (1 - abs(s)), s) for s in (k / 6 - 1 for k in range(13))]
    return [(x, z0 + z, k / 6 - 1) for k, (x, z) in enumerate(vo.divisas_do_arco(d.largura, d.flecha, 12))]


def _elevacao(c, p, larg: float) -> None:
    d, inc = c.dados, c.incidencia
    p.setPen(QPen(c.cor("texto_secundario"), 1))
    p.drawLine(c.tela(0, 0) - QPointF(30, 0), c.tela(larg, 0) + QPointF(30, 0))
    if d.afastamento > 0.0 and d.tipo != cv.CUPULA:                      # o apoio só é indicado
        p.setPen(QPen(c.cor("texto_secundario"), 1, Qt.PenStyle.DashLine))
        for x in (0.15 * larg, 0.85 * larg):
            p.drawLine(c.tela(x, 0), c.tela(x, d.afastamento))
    if d.deitado and d.extremos != cv.DOIS_LIVRES:
        for x, fora in ((larg, 14.0), (0.0, -14.0))[:1 if d.extremos == cv.UM_LIVRE else 2]:
            p.fillRect(QRectF(c.tela(x, 1.05 * d.altura_total), c.tela(x, 0.0) + QPointF(fora, 0)).normalized(), c.cor("hachura_corte"))
    com_cobertura = d.tipo == cv.CUPULA or d.tipo == cv.CILINDRO and not d.deitado and d.cobertura != cv.TOPO_ABERTO
    base_z = 0.0 if d.tipo == cv.CUPULA else d.afastamento
    perfil = _perfil(d) if com_cobertura else [(0.0, d.altura_total, -1.0), (larg, d.altura_total, 1.0)]
    corpo = QPolygonF([c.tela(0, base_z)] + [c.tela(x, z) for x, z, _s in perfil] + [c.tela(larg, base_z)])
    p.setPen(QPen(c.cor("texto"), 2.0))
    p.setBrush(c.cor("bloco_concreto"))
    p.drawPolygon(corpo)
    p.setBrush(Qt.BrushStyle.NoBrush)
    if com_cobertura and d.tipo != cv.CUPULA:
        p.setPen(QPen(c.cor("texto_secundario"), 1))
        p.drawLine(c.tela(0, perfil[0][1]), c.tela(larg, perfil[0][1]))
    c.cota(p, (larg, 0), (0, 0), f"{base._n(larg)} m", 20.0)
    if d.tipo == cv.CUPULA:
        c.cota(p, (larg, d.flecha), (larg, 0), f"{base._n(d.flecha)} m", 92.0)
    else:
        alto = d.largura if d.deitado else d.altura
        c.cota(p, (larg, d.afastamento + alto), (larg, d.afastamento), f"{base._n(alto)} m", 58.0)
        if c.esc * d.afastamento > 40.0:
            c.cota(p, (larg, d.afastamento), (larg, 0), f"{base._n(d.afastamento)} m", 58.0)
    if d.deitado or d.tipo == cv.CORPO:
        return
    _vento(c, p, QPointF(12, 58))
    if inc is None:
        return
    telhado = [z for z in inc.zonas if z.face == cv.TELHADO]
    parede = {round(z.caixa[0]): z.ce - c.cpi for z in inc.zonas if z.face == cv.PAREDE}
    maior = max([abs(z.ce - c.cpi) for z in inc.zonas] + [0.1])
    if parede:
        for x, coef, fora in ((0.0, parede[0], (-1.0, 0.0)), (larg, parede[180], (1.0, 0.0))):
            c._carga(p, (x, base_z), (x, base_z + d.altura), coef, coef, fora, maior)
    if telhado:
        _na_cobertura(c, p, telhado, perfil, maior)


def _na_cobertura(c, p, telhado, perfil, maior: float) -> None:
    """O diagrama ao longo do vento, na normal da cobertura."""
    cpes = tuple(telhado[k].ce for k in (0, 2, 4))
    pontos = []                                                             # (na superfície, na ponta da seta, coeficiente)
    ultimo = len(perfil) - 1
    conica = c.dados.tipo == cv.CILINDRO and c.dados.cobertura == cv.TOPO_CONICO
    for k, (x, z, s) in enumerate(perfil):
        vertice = conica and k == ultimo // 2                               # no do cone, a normal de cada água
        for lado in ((k - 1, k), (k, k + 1)) if vertice else ((max(k - 1, 0), min(k + 1, ultimo)),):
            (xa, za, _a), (xb, zb, _b) = perfil[lado[0]], perfil[lado[1]]
            n = math.hypot(xb - xa, zb - za)
            fora = QPointF((za - zb) / n, (xa - xb) / n)
            coef = vr.no_arco(cpes, s) - c.cpi
            de = c.tela(x, z) + fora * 3
            pontos.append((de, de + fora * (abs(coef) / maior * base.SETA_MAX), coef, fora))
    p.setPen(Qt.PenStyle.NoPen)
    for (a0, e0, v0, _f0), (a1, e1, v1, _f1) in zip(pontos, pontos[1:]):
        fundo = _cor(v0 + v1)
        fundo.setAlpha(28)
        p.setBrush(fundo)
        p.drawPolygon(QPolygonF([a0, a1, e1, e0]))
    p.setBrush(Qt.BrushStyle.NoBrush)
    for (_a0, e0, v0, _f0), (_a1, e1, v1, _f1) in zip(pontos, pontos[1:]):
        p.setPen(QPen(_cor(v0 + v1), 1.0))
        p.drawLine(e0, e1)
    antes = None
    for k, (de, ate, coef, _fora) in enumerate(pontos):
        if antes is None or k == len(pontos) - 1 or math.hypot(de.x() - antes.x(), de.y() - antes.y()) >= 12.0:
            c._seta(p, *((ate, de) if coef > 0 else (de, ate)), _cor(coef))
            antes = de
    topo = min((q for _de, q, _c, _f in pontos), key=lambda q: q.y())
    for i, (_de, ate, coef, fora) in ((0, pontos[0]), (1, pontos[len(pontos) // 2]), (2, pontos[-1])):
        centro = QPointF(c.tela(perfil[ultimo // 2][0], 0).x(), topo.y() - 12) if i == 1 else QPointF(ate.x() + (-26 if i == 0 else 26), ate.y() + fora.y() * 6)
        c._rotulos.append((centro, base._c(coef), _cor(coef)))


def _cor(v: float) -> QColor:
    return QColor(base.PRESSAO if v > 0 else base.SUCCAO)


def _circulo(c, p) -> None:
    d, inc = c.dados, c.incidencia
    r = d.largura / 2
    centro, raio = c.tela(r, r), c.esc * r
    p.setPen(QPen(c.cor("texto"), 2.0))
    p.setBrush(c.cor("bloco_concreto"))
    p.drawEllipse(centro, raio, raio)
    p.setBrush(Qt.BrushStyle.NoBrush)
    _vento(c, p, QPointF(centro.x() - raio - 118, centro.y() - 34))
    if d.deitado:
        chao = centro.y() + raio + 52
        p.setPen(QPen(c.cor("texto_secundario"), 1))
        p.drawLine(QPointF(centro.x() - raio - 40, chao), QPointF(centro.x() + raio + 40, chao))
        c.rotulo(p, QPointF(centro.x(), chao + 12), f"terreno, {base._n(d.afastamento)} m abaixo", "texto_secundario", Qt.AlignmentFlag.AlignHCenter)
    if inc is None:
        return
    if d.tipo == cv.CUPULA:
        _faixas_da_cupula(c, p, centro, raio)
        return
    parede = [(z.caixa[0], z.ce - c.cpi) for z in inc.zonas if z.face == cv.PAREDE]
    if not parede:
        p.setPen(c.cor("texto_secundario"))
        p.drawText(QRectF(centro.x() - 90, centro.y() - 20, 180, 40), Qt.AlignmentFlag.AlignCenter, "Reynolds baixo:\nsó as forças")
        return
    maior = max(abs(v) for _b, v in parede)

    def ponto(beta: float, coef: float, lado: int) -> tuple[QPointF, QPointF]:
        t = math.radians(beta)
        ux, uy = -math.cos(t), -lado * math.sin(t)
        de = centro + QPointF(ux, uy) * (raio + 3)
        return de, de + QPointF(ux, uy) * (abs(coef) / maior * base.SETA_MAX)
    for lado in (1, -1):
        for (b0, v0), (b1, v1) in zip(parede, parede[1:]):
            n = max(1, round((b1 - b0) / 5))
            for k in range(n):
                va, vb = (v0 + (v1 - v0) * t / n for t in (k, k + 1))
                (a0, a1), (e0, e1) = (ponto(b0 + (b1 - b0) * t / n, v, lado) for t, v in ((k, va), (k + 1, vb)))
                cor = _cor(va + vb)
                fundo = QColor(cor)
                fundo.setAlpha(28)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(fundo)
                p.drawPolygon(QPolygonF([a0, a1, e1, e0]))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(cor, 1.0))
                p.drawLine(a1, e1)
        for b, v in parede:
            if lado == -1 and b in (0.0, 180.0):
                continue
            de, ate = ponto(b, v, lado)
            c._seta(p, *((ate, de) if v > 0 else (de, ate)), _cor(v))
    pior = min(parede, key=lambda x: x[1])[0]
    for b, v in parede:
        if b in (0, 30, 120, 180, pior):
            _de, ate = ponto(b, v, 1)
            ux, uy = (ate.x() - centro.x()) / raio, (ate.y() - centro.y()) / raio
            n = math.hypot(ux, uy)
            fora = centro + QPointF(ux, uy) / n * (math.hypot(ate.x() - centro.x(), ate.y() - centro.y()) + (26 if b in (0, 180) else 14))
            c._rotulos.append((fora, base._c(v), _cor(v)))
            t = math.radians(b)
            dentro = centro + QPointF(-math.cos(t), -math.sin(t)) * (raio - 20)
            p.setPen(c.cor("texto_secundario"))
            p.drawText(QRectF(dentro.x() - 20, dentro.y() - 9, 40, 18), Qt.AlignmentFlag.AlignCenter, f"{b:.0f}°")


def _faixas_da_cupula(c, p, centro: QPointF, raio: float) -> None:
    """A planta em faixas perpendiculares ao vento, cada uma com o coeficiente do meio dela."""
    telhado = [z for z in c.incidencia.zonas if z.face == cv.TELHADO]
    cpes = tuple(telhado[k].ce for k in (0, 2, 4))
    pontos = [2 * x / c.dados.largura - 1 for x, _z, _s in _perfil(c.dados)]
    for k, (x0, x1) in enumerate(zip(pontos, pontos[1:])):
        coef = vr.no_arco(cpes, (k + 0.5) / 6 - 1) - c.cpi
        cor = _cor(coef)
        cor.setAlpha(int(20 + 110 * min(abs(coef) / 1.2, 1.0)))
        p.setPen(QPen(c.cor("texto_secundario"), 0.6))
        p.setBrush(cor)
        lados = [(x0 + (x1 - x0) * t / 6) for t in range(7)]
        arco = [(x, math.sqrt(max(0.0, 1 - x * x))) for x in lados]
        p.drawPolygon(QPolygonF([centro + QPointF(x * raio, -y * raio) for x, y in arco] + [centro + QPointF(x * raio, y * raio) for x, y in reversed(arco)]))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(c.cor("texto"), 2.0))
    p.drawEllipse(centro, raio, raio)
    for zona, x in zip(telhado, (-1.0, pontos[3], 0.0, pontos[9], 1.0)):
        coef = zona.ce - c.cpi
        c._rotulos.append((centro + QPointF(x * raio + 28 * (x == 1.0) - 28 * (x == -1.0), 0), base._c(coef), _cor(coef)))


def _secao(c, p, pontos, fundo: float) -> None:
    d = c.dados
    x0, l1 = min(x for x, _y in pontos), d.largura
    y0 = min(y for _x, y in pontos)
    poligono = QPolygonF([c.tela((x - x0) * l1, (y - y0) * l1) for x, y in pontos])
    p.setPen(QPen(c.cor("texto"), 2.0))
    p.setBrush(c.cor("bloco_concreto"))
    p.drawPolygon(poligono)
    p.setBrush(Qt.BrushStyle.NoBrush)
    r = poligono.boundingRect()
    _vento(c, p, QPointF(r.left() - 76, r.center().y()))
    alto = d.largura                                                     # no triângulo arredondado, ℓ1 vai até o vértice sem arredondar
    meio = (max(y for _x, y in pontos) + min(y for _x, y in pontos)) / 2 - y0
    c.cota(p, (fundo * l1, meio * l1 + alto / 2), (fundo * l1, meio * l1 - alto / 2), f"ℓ1 = {base._n(l1)} m", 26.0)
    if c.incidencia is not None:
        c._rotulos.append((QPointF(r.center().x(), r.bottom() + 40), f"Ca = {base._n(c.incidencia.zonas[0].ce)}, com o q de Vk", c.cor("texto")))
