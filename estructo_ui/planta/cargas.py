"""Cargas na planta (`VistaPlanta`).

Métodos da `VistaPlanta` (item 10b da revisão de otimização, 27/11/2026), copiados sem mudança de
`planta/vista.py`; a vista herda deste mixin, e `self` é sempre a `VistaPlanta`.
"""
from __future__ import annotations

import math
from PySide6.QtCore import QPointF
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush
from PySide6.QtGui import QColor
from PySide6.QtGui import QFont
from PySide6.QtGui import QPainterPath
from PySide6.QtGui import QPen
from PySide6.QtGui import QPolygonF
from PySide6.QtWidgets import QGraphicsEllipseItem
from PySide6.QtWidgets import QGraphicsPathItem
from PySide6.QtWidgets import QGraphicsPolygonItem
from estructo import planta as pl
from estructo.modelo.elementos import FONTE_PADRAO
from estructo_ui.desenho2d.texto_romans import TextoCad, filhos_desenhados
from estructo_ui.planta.comum import (CORES_CARGAS, Z, Z_ROTULO)
import shiboken6


def _valor(obj):
    """M3: o valor de uma carga para a chave do grupo (`assinaturas.assinatura`; o repr se não for dataclass)."""
    from estructo.modelo.assinaturas import assinatura
    try:
        return assinatura(obj)
    except TypeError:
        return repr(obj)


class CargasPlantaMixin:
    # --- cargas (fatia 1 da frente de cargas, 22/11/2026; modelo do TQS enviado pelo Eng. Rodrigo) --------------
    def _cargas_visiveis(self) -> bool:
        # 23/11/2026 10h26: item «Cargas» dos parâmetros de visualização; ligado no modelo, desligado nas fôrmas
        return (self.edificio is not None and bool(self.pavimento_ativo) and self.parte_visivel("Carga", "simbolo")
                and self.visivel_no_modelo("Carga") and self._layer_ligado("cargas"))

    def _pavimento_ativo_obj(self):
        return next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None) \
            if self.edificio is not None else None

    def _lajes_carregadas(self) -> set:
        """Lajes da planta com carga por área (o preenchimento verde)."""
        if not self._cargas_visiveis():
            return set()
        pav = self._pavimento_ativo_obj()
        return {lj.id for lj in (pav.lajes if pav is not None else ())
                if any(not getattr(c, "regiao", None) for c in lj.cargas)}     # D-468: só a região não pinta a laje

    def _texto_carga(self, texto: str, ponto, angulo: float, cor: str, pai, alinhar: str = "centro") -> TextoCad:
        """Texto Romans de `ALTURA_TEXTO_MM` com o meio da altura em `ponto`: centrado, começando ou terminando nele."""
        from estructo.desenho import cargas_planta as cp
        t = TextoCad(texto, pai)
        fonte = QFont(FONTE_PADRAO)
        fonte.setPointSizeF(10.0)
        t.setFont(fonte)
        t.setBrush(QColor(cor))
        t.setData(7, cor)
        k = self._anotacao(t, cp.ALTURA_TEXTO_MM, fonte)
        caixa = t.boundingRect()
        w, h = caixa.width() * k, caixa.height() * k
        dx = {"centro": -w / 2, "direita": -w}.get(alinhar, 0.0)
        c, s_ = math.cos(angulo), math.sin(angulo)
        t.setRotation(-math.degrees(angulo))
        t.setPos(ponto[0] + c * dx - s_ * (h / 2), ponto[1] + s_ * dx + c * (h / 2))
        t.setData(5, "texto_carga")
        return t

    def _ponto_texto_carga_laje(self, laje_id: str, folga: float):
        """Pedidos de 22/11/2026 (Cuiabá): «CD» abaixo do título e da dimensão da laje, centrado no título (20h22), e
        abaixo da marca de nível (20h46) quando ela está logo embaixo do título (a automática ou uma levada para perto).
        Devolve (ponto do meio do texto, alinhamento) ou (None, None) quando o título não está na planta."""
        titulo = self.rotulos.get(laje_id)
        if titulo is None or not titulo.isVisible():
            return None, None
        if titulo.data(3):                                # VI.10e4: rampa: embaixo da dimensão, no sentido do título
            local = titulo.boundingRect()
            meio = local.center().x()
            for filho in filhos_desenhados(titulo):
                if filho.isVisible():
                    local = local.united(filho.mapRectToParent(filho.boundingRect()))
            p, ang = titulo.mapToScene(QPointF(meio, local.bottom())), math.radians(titulo.data(3))
            return (p.x() + math.sin(ang) * 0.9 * folga, p.y() - math.cos(ang) * 0.9 * folga), "centro"
        caixa = titulo.sceneBoundingRect()
        for filho in filhos_desenhados(titulo):           # dimensão, desnível: o que estiver visível embaixo
            if filho.isVisible():
                caixa = caixa.united(filho.sceneBoundingRect())
        centro = titulo.sceneBoundingRect().center().x()
        perto = pl.altura_no_modelo(pl.MARCA_NIVEL_ABAIXO_MM + 4.0, self.escala_vista)
        for ident, marca in getattr(self, "marcas_nivel_itens", {}).items():
            if not ident.startswith(laje_id + pl.SEPARADOR_MARCA_NIVEL) or not marca.isVisible():
                continue
            m = marca.sceneBoundingRect()
            for filho in filhos_desenhados(marca):
                m = m.united(filho.sceneBoundingRect())
            # embaixo do título (até a distância da automática e um pouco) e cruzando a vertical do centro
            if caixa.top() - perto <= m.bottom() <= caixa.top() + 1e-9 and m.left() <= centro <= m.right():
                caixa = caixa.united(m)
        return (centro, caixa.top() - 0.9 * folga), "centro"   # y para cima: top() é a borda de baixo

    def _fora_dos_circulos_das_vigas(self, ponto, texto: str, pav, folga: float):
        """VI.10e4: no patamar curto o «CD» encosta no círculo do desnível da viga de baixo: anda para a esquerda dele."""
        meia, x, y = len(texto) * 0.85 * folga / 2, ponto[0], ponto[1]
        for viga in pav.vigas:
            rotulo = self.rotulos.get(viga.id)
            for filho in filhos_desenhados(rotulo) if rotulo is not None else ():
                r = filho.sceneBoundingRect() if filho.data(1) == "circulo_desnivel" and filho.isVisible() else None
                if r is not None and r.top() < y + folga / 2 and r.bottom() > y - folga / 2 and x < r.left() < x + meia:
                    x = r.left() - folga / 4 - meia
        return x, y

    def _desenhar_cargas(self, antes=()) -> None:
        """M3 (12/12/2026, Eng. Rodrigo: comando abaixo de 100 ms): no redesenho por partes (`CenaPlanta.gravados`),
        cada grupo de carga (o retângulo da viga, o «CD» da laje, a carga pontual…) com os mesmos valores lidos da vez
        anterior volta à cena com os itens dele, no mesmo ponto da pilha, em vez de refeito; só o grupo que mudou é
        desenhado de novo (12 ms no OBRA-7 a cada comando, refazendo todas). A chave de cada grupo leva tudo o que o
        desenho dele lê; a escala, o fundo e a cena entram no contexto (outro contexto: tudo refeito).

        IU.F98 (14/12/2026, cortar os tempos do modelador): o grupo igual nem sai da cena. Antes os ~160 grupos do OBRA-7
        TÉRREO saíam com o resto (`_tirar_o_que_nao_fica`) e voltavam a cada comando: a região a repintar pegava a
        planta inteira em ~600 retângulos (pintura ~50 ms em todo comando). Os itens das cargas ficam fora do `resto`
        (gravados à parte); o grupo que mudou ou sumiu sai aqui. A pilha fica a da planta desenhada inteira: o grupo
        refeito vai antes do próximo que ficou (de mesmo Z), e o que entrou antes das cargas neste redesenho (`antes`)
        vai antes do primeiro de mesmo Z que ficou."""
        import shiboken6
        cena = self.cena
        gravados = getattr(cena, "gravados", None)
        contexto = (id(cena), self.escala_vista, self.fundo_e_escuro())
        guardado = getattr(self, "_cargas_guardadas", None)
        velhas = {}
        if guardado is not None:
            if guardado[0] == contexto and gravados is not None:
                velhas = dict(guardado[1])
            else:
                for achado in guardado[1].values():
                    self._tirar_carga(achado)
        self._cargas_velhas = velhas
        self._cargas_ordem = {lugar: k for k, lugar in enumerate(velhas)}   # o grupo que fica segue a ordem de antes
        self._cargas_ultima = -1
        self._cargas_novas = novas = {} if gravados is not None else None
        self._cargas_ficaram = ficaram = set()
        if gravados is not None:
            cena.gravados = []                         # fora do `resto`: o grupo igual fica na cena
        try:
            self._desenhar_cargas_inteiras()
        finally:
            for achado in self._cargas_velhas.values():  # grupos que sumiram (ou não foram desenhados agora)
                self._tirar_carga(achado)
            if gravados is not None:
                cena.gravados = gravados
            self._cargas_guardadas = (contexto, novas) if novas is not None else None
            self._cargas_velhas = self._cargas_novas = self._cargas_ficaram = None
        if not novas or not ficaram:
            return
        self._desenhos_mantidos = set(getattr(self, "_desenhos_mantidos", ())) | {
            a[2] for lugar, a in novas.items() if lugar in ficaram and a[2] is not None}
        # a pilha: cada item de grupo refeito vai antes do primeiro item de mesmo Z do próximo grupo que ficou (só a ordem
        # entre itens de mesmo Z conta no Qt), como na planta desenhada inteira
        alvos: dict = {}
        for lugar, achado in reversed(novas.items()):
            if lugar in ficaram:
                for item in reversed(achado[1]):
                    alvos[item.zValue()] = item
            else:
                for item in achado[1]:
                    alvo = alvos.get(item.zValue())
                    if alvo is not None:
                        item.stackBefore(alvo)
                for item in reversed(achado[1]):        # o grupo refeito antes deste vai antes dele
                    alvos[item.zValue()] = item
        for item in antes:
            alvo = alvos.get(item.zValue()) if shiboken6.isValid(item) and item.scene() is cena else None
            if alvo is not None:
                item.stackBefore(alvo)

    def _tirar_carga(self, achado) -> None:
        import shiboken6
        for item in achado[1]:
            if shiboken6.isValid(item) and item.scene() is self.cena:
                self.cena.removeItem(item)

    def _repor_carga(self, chave) -> bool:
        """O grupo da vez anterior com a mesma chave fica na cena (True); senão False, o grupo velho sai e quem chama
        desenha."""
        novas = getattr(self, "_cargas_novas", None)
        if novas is None:
            return False
        lugar = chave[:2]                                  # (tipo, id): a chave inteira tem listas (não é hashável)
        achado = self._cargas_velhas.pop(lugar, None)
        if achado is None:
            return False
        k = self._cargas_ordem[lugar]
        if (achado[0] != chave or k <= self._cargas_ultima
                or not all(shiboken6.isValid(i) and i.scene() is self.cena for i in achado[1])):
            self._tirar_carga(achado)
            return False
        self._cargas_ultima = k
        if achado[2] is not None:
            self.itens_desenho[achado[2]] = achado[3]
        novas[lugar] = achado
        self._cargas_ficaram.add(lugar)
        return True

    def _marca_carga(self) -> int:
        gravados = getattr(self.cena, "gravados", None)
        return len(gravados) if gravados is not None else 0

    def _gravar_carga(self, chave, marca: int, sid) -> None:
        novas = getattr(self, "_cargas_novas", None)
        gravados = getattr(self.cena, "gravados", None)
        if novas is None or gravados is None:
            return
        novas[chave[:2]] = (chave, list(gravados[marca:]), sid, self.itens_desenho.get(sid) if sid is not None else None)

    def _desenhar_cargas_inteiras(self) -> None:
        """Cargas da planta, no modelo do TQS (pedidos de 22/11/2026): «CD» na laje carregada (que fica verde, ver
        `_estilo_selecao`), faixa com «CL» na parede sobre a laje, retângulo interno com «CL» na viga carregada e os
        dois círculos com as componentes na carga pontual. Só no modelador (o modelo de vista «Fôrmas» não mostra
        cargas). A carga pontual vai em `itens_desenho` (o clique escolhe, a seleção pinta, Mover leva)."""
        from estructo.desenho import cargas_planta as cp
        from estructo.modelo import cargas_internas as ci
        if not self._cargas_visiveis():
            return
        pav = self._pavimento_ativo_obj()
        if pav is None:
            return
        cores = CORES_CARGAS[self.fundo_e_escuro()]

        def escolhivel(item, sid: str, textos) -> None:
            """23/11/2026: a carga de dentro da laje ou da viga se escolhe, pinta, arrasta e apaga como as soltas."""
            item.setData(4, sid)
            self.itens_desenho[sid] = [item, *[t for t in textos if t is not None]]
        mm = lambda v: pl.altura_no_modelo(v, self.escala_vista)       # noqa: E731
        for laje in pav.lajes:
            inteiras = [c for c in laje.cargas if not getattr(c, "regiao", None)]
            for k, c in enumerate(laje.cargas):         # D-468: região com contorno tracejado, véu e «CD» no centroide
                if getattr(c, "regiao", None) and len(c.regiao) >= 3:
                    sid = ci.id_da_carga(laje.id, "cargas", k)
                    chave = ("regiao", sid, _valor(c))
                    if self._repor_carga(chave):
                        continue
                    marca = self._marca_carga()
                    pts = [tuple(map(float, q)) for q in c.regiao]
                    item = QGraphicsPolygonItem(QPolygonF([QPointF(*q) for q in pts]))
                    caneta = QPen(QColor(cores["texto"]), 0)
                    caneta.setStyle(Qt.PenStyle.DashLine)
                    item.setPen(caneta)
                    veu = QColor(cores["regiao"])      # cor própria: a laje inteira carregada também fica verde
                    veu.setAlpha(170)
                    item.setBrush(QBrush(veu))
                    item.setZValue(Z["Laje"] + 0.5)
                    item.setData(1, "carga_regiao")
                    self.cena.addItem(item)
                    # junto do vértice de cima mais à esquerda, por dentro (longe do título da laje, no centro)
                    folga = mm(cp.ALTURA_TEXTO_MM)
                    topo = min(pts, key=lambda q: (-round(q[1], 6), q[0]))
                    texto = self._texto_carga(cp.rotulo_area([c]), (topo[0] + 0.5 * folga, topo[1] - 1.2 * folga),
                                              0.0, cores["texto"], item, alinhar="esquerda")
                    escolhivel(item, sid, [texto])
                    self._gravar_carga(chave, marca, sid)
            if inteiras and len(laje.contorno) >= 3:
                xs, ys = [q[0] for q in laje.contorno], [q[1] for q in laje.contorno]
                folga = mm(cp.ALTURA_TEXTO_MM)
                ponto, alinhar = self._ponto_texto_carga_laje(laje.id, folga)
                if ponto is not None and laje.id in getattr(self, "_patamares_marca_acima", ()):
                    ponto = self._fora_dos_circulos_das_vigas(ponto, cp.rotulo_area(inteiras), pav, folga)
                if ponto is None:      # título escondido: junto da borda de baixo, à direita (como era até 22/11)
                    ponto, alinhar = (max(xs) - folga, min(ys) + 2.5 * folga), "direita"
                sid = ci.id_da_carga(laje.id, "cargas", [k for k, c in enumerate(laje.cargas)
                                                         if not getattr(c, "regiao", None)])
                titulo = self.rotulos.get(laje.id)
                ang = math.radians(titulo.data(3) or 0.0) if titulo is not None and alinhar == "centro" else 0.0
                chave = ("area", sid, tuple(map(_valor, inteiras)), tuple(ponto), alinhar, ang)
                if max(xs) - min(xs) > 0 and not self._repor_carga(chave):
                    marca = self._marca_carga()
                    raiz = QGraphicsPathItem()
                    raiz.setData(1, "carga_area")
                    raiz.setZValue(Z_ROTULO - 0.6)
                    self.cena.addItem(raiz)
                    texto = self._texto_carga(cp.rotulo_area(inteiras), ponto, ang, cores["texto"], raiz,
                                              alinhar=alinhar)
                    escolhivel(raiz, sid, [texto])
                    self._gravar_carga(chave, marca, sid)
            for k, c in enumerate(getattr(laje, "cargas_lineares", ()) or ()):
                pts = [tuple(map(float, q)) for q in c.pontos]
                if len(pts) < 2:
                    continue
                sid = ci.id_da_carga(laje.id, "cargas_lineares", k)
                chave = ("linear", sid, _valor(c))
                if self._repor_carga(chave):
                    continue
                marca = self._marca_carga()
                caminho = QPainterPath()
                caminho.setFillRule(Qt.FillRule.WindingFill)
                for a, b in zip(pts, pts[1:]):
                    quad = cp.faixa(a, b, mm(cp.FAIXA_LINEAR_MM) / 2)
                    if quad:
                        caminho.addPolygon(QPolygonF([QPointF(*q) for q in quad]))
                        caminho.closeSubpath()
                item = QGraphicsPathItem(caminho)
                item.setPen(QPen(Qt.PenStyle.NoPen))
                item.setBrush(QBrush(QColor(cores["faixa"])))
                item.setZValue(Z["Laje"] + 0.6)
                item.setData(1, "carga_linear")
                self.cena.addItem(item)
                a, b = cp.trecho_mais_longo(pts)
                meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                texto = self._texto_carga(cp.rotulo_linear([c]), meio, cp.angulo_legivel(a, b), cores["texto"], item)
                escolhivel(item, sid, [texto])
                self._gravar_carga(chave, marca, sid)
        eixos = {f.elemento_id: (f.eixo_centroide or f.eixo) for f in pl.figuras_ativas(self.figuras, ("Viga",))}
        for viga in pav.vigas:
            # D-467: a carga do trecho tem o retângulo e o «CL» só no trecho (pelo eixo do lançamento); D-1017: a carga
            # por área na viga inteira tem o seu grupo («CD … tf/m2»)
            eixo = [tuple(map(float, q)) for q in eixos.get(viga.id, ())]
            grupos = []
            for area in (False, True):
                ks = [k for k, c in enumerate(viga.cargas) if getattr(c, "trecho", None) is None
                      and bool(getattr(c, "por_area", False)) == area]
                if ks:
                    grupos.append((eixo, [viga.cargas[k] for k in ks], ks))
            grupos += [(cp.subpolilinha(viga.pontos, *c.trecho), [c], [k]) for k, c in enumerate(viga.cargas)
                       if getattr(c, "trecho", None) is not None]
            meia = float(viga.b) * (0.5 - cp.RECUO_VIGA)
            for pts, cargas, ks in grupos:
                if len(pts) < 2:
                    continue
                sid = ci.id_da_carga(viga.id, "cargas", ks)
                chave = ("viga", sid, tuple(tuple(q) for q in pts), tuple(map(_valor, cargas)), meia)
                if self._repor_carga(chave):
                    continue
                marca = self._marca_carga()
                caminho = QPainterPath()
                caminho.setFillRule(Qt.FillRule.WindingFill)
                for a, b in zip(pts, pts[1:]):
                    quad = cp.faixa(a, b, meia)
                    if quad:
                        caminho.addPolygon(QPolygonF([QPointF(*q) for q in quad]))
                        caminho.closeSubpath()
                item = QGraphicsPathItem(caminho)
                item.setPen(QPen(Qt.PenStyle.NoPen))
                item.setBrush(QBrush(QColor(cores["viga"])))
                item.setZValue(Z["Viga"] + 0.3)
                item.setData(1, "carga_viga")
                self.cena.addItem(item)
                a, b = cp.trecho_mais_longo(pts)
                meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                texto = self._texto_carga(cp.rotulo_linear(cargas), meio, cp.angulo_legivel(a, b), cores["texto"],
                                          item)
                escolhivel(item, sid, [texto])
                self._gravar_carga(chave, marca, sid)
        for c in getattr(pav, "cargas_pontuais", ()):
            if not c.pontos:
                continue
            chave = ("pontual", c.id, _valor(c))
            if self._repor_carga(chave):
                continue
            marca = self._marca_carga()
            x, y = map(float, c.ponto)
            caminho = QPainterPath()
            for r in cp.RAIOS_PONTUAL_MM:
                caminho.addEllipse(QPointF(x, y), mm(r), mm(r))
            raiz = QGraphicsPathItem(caminho)
            raiz.setData(4, c.id)
            raiz.setData(1, "carga_pontual")
            raiz.setData(6, cores["texto"])
            caneta = QPen(QColor(cores["texto"]), 1.0)
            caneta.setCosmetic(True)
            raiz.setPen(caneta)
            raiz.setZValue(Z_ROTULO)
            itens = [raiz]
            linhas = cp.linhas_pontual(c)
            passo = mm(cp.ALTURA_TEXTO_MM) * 1.6
            x0 = x + mm(cp.RAIOS_PONTUAL_MM[1]) + mm(0.6)
            for n, linha in enumerate(linhas):
                yl = y + (len(linhas) - 1) / 2 * passo - n * passo
                itens.append(self._texto_carga(linha, (x0, yl), 0.0, cores["texto"], raiz, alinhar="esquerda"))
            self.cena.addItem(raiz)
            self.itens_desenho[c.id] = itens
            self._gravar_carga(chave, marca, c.id)
        centros = {f.elemento_id: f.contornos[0] for f in pl.figuras_ativas(self.figuras, ("Pilar",)) if f.contornos}
        for c in getattr(pav, "impactos_pilar", ()):       # D-465: seta na direção do tráfego e «IMP Fx/Fy tf»
            contorno = centros.get(c.pilar_id)
            if not contorno:
                continue
            chave = ("impacto", c.id, _valor(c), tuple(tuple(q) for q in contorno))
            if self._repor_carga(chave):
                continue
            marca = self._marca_carga()
            x = sum(q[0] for q in contorno) / len(contorno)
            y = sum(q[1] for q in contorno) / len(contorno)
            t = math.radians(float(c.angulo))
            u = (math.cos(t), math.sin(t))
            r0 = max(math.dist((x, y), q) for q in contorno) + mm(1.0)
            comp, ponta = mm(7.0), mm(1.6)
            a0 = (x + u[0] * r0, y + u[1] * r0)
            a1 = (a0[0] + u[0] * comp, a0[1] + u[1] * comp)
            caminho = QPainterPath(QPointF(*a0))
            caminho.lineTo(QPointF(*a1))
            for lado in (1, -1):
                caminho.moveTo(QPointF(*a1))
                caminho.lineTo(QPointF(a1[0] - u[0] * ponta - lado * u[1] * ponta * 0.5,
                                       a1[1] - u[1] * ponta + lado * u[0] * ponta * 0.5))
            raiz = QGraphicsPathItem(caminho)
            raiz.setData(4, c.id)
            raiz.setData(1, "impacto_pilar")
            raiz.setData(6, cores["impacto"])
            caneta = QPen(QColor(cores["impacto"]), 1.6)
            caneta.setCosmetic(True)
            raiz.setPen(caneta)
            raiz.setZValue(Z_ROTULO)
            texto = (a1[0] + u[0] * mm(1.0), a1[1] + u[1] * mm(1.0) - mm(cp.ALTURA_TEXTO_MM) / 2)
            alinhar = "esquerda" if u[0] >= -1e-9 else "direita"
            itens = [raiz, self._texto_carga(cp.rotulo_impacto(c), texto, 0.0, cores["impacto"], raiz, alinhar=alinhar)]
            self.cena.addItem(raiz)
            self.itens_desenho[c.id] = itens
            self._gravar_carga(chave, marca, c.id)
        for c in getattr(pav, "cargas_empuxo", ()):        # EMP.1 (D-2274): setas do aterro (esquerda de a→b, como o
            if len(c.pontos) < 2:                          # TQS) até a linha, saindo de uma paralela (Rodrigo 13/12)
                continue
            chave = ("empuxo", c.id, _valor(c))
            if self._repor_carga(chave):
                continue
            marca = self._marca_carga()
            a, b = c.pontos[0], c.pontos[-1]
            comp = math.dist(a, b)
            if comp <= 0:
                continue
            u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
            nrm = (-u[1], u[0])
            afast, ponta = mm(8.0), mm(1.4)
            a2 = (a[0] + nrm[0] * afast, a[1] + nrm[1] * afast)
            b2 = (b[0] + nrm[0] * afast, b[1] + nrm[1] * afast)
            caminho = QPainterPath(QPointF(*a))
            caminho.lineTo(QPointF(*b))
            caminho.moveTo(QPointF(*a2))
            caminho.lineTo(QPointF(*b2))
            n = max(2, int(comp / 0.5) + 1)
            for i in range(n):
                p = (a[0] + (b[0] - a[0]) * i / (n - 1), a[1] + (b[1] - a[1]) * i / (n - 1))
                caminho.moveTo(QPointF(p[0] + nrm[0] * afast, p[1] + nrm[1] * afast))
                caminho.lineTo(QPointF(*p))
                for lado in (1, -1):
                    caminho.moveTo(QPointF(*p))
                    caminho.lineTo(QPointF(p[0] + nrm[0] * ponta + lado * u[0] * ponta * 0.45,
                                           p[1] + nrm[1] * ponta + lado * u[1] * ponta * 0.45))
            raiz = QGraphicsPathItem(caminho)
            raiz.setData(4, c.id)
            raiz.setData(1, "carga_empuxo")
            raiz.setData(6, cores["impacto"])
            caneta = QPen(QColor(cores["impacto"]), 1.4)
            caneta.setCosmetic(True)
            raiz.setPen(caneta)
            raiz.setZValue(Z_ROTULO)
            # depois da paralela, do lado do aterro, empilhado: TOPO na 1ª linha e BASE na 2ª (Rodrigo 13/12)
            passo = mm(cp.ALTURA_TEXTO_MM) * 1.6
            fora = afast + mm(2.5) + passo
            meio = ((a[0] + b[0]) / 2 + nrm[0] * fora, (a[1] + b[1]) / 2 + nrm[1] * fora)
            ang = cp.angulo_legivel(a, b)
            baixo = (math.sin(ang), -math.cos(ang))         # «para baixo» na leitura do texto
            from estructo.desenho.fonte_romans import largura_do_texto
            nome, linhas = cp.linhas_empuxo(c)
            alt = mm(cp.ALTURA_TEXTO_MM)
            frente = (math.cos(ang), math.sin(ang))         # sentido da leitura
            w_nome, folga = largura_do_texto(nome, alt), alt * 0.8
            total = w_nome + folga + max(largura_do_texto(t, alt) for t in linhas)
            ini = -total / 2 + w_nome + folga               # TOPO e BASE começam no mesmo ponto, depois do nome
            itens = [raiz, self._texto_carga(nome, (meio[0] + frente[0] * (ini - folga),
                                                    meio[1] + frente[1] * (ini - folga)), ang, cores["impacto"], raiz,
                                             alinhar="direita")]
            for k, linha in enumerate(linhas):
                d = (k - 0.5) * passo
                q = (meio[0] + baixo[0] * d + frente[0] * ini, meio[1] + baixo[1] * d + frente[1] * ini)
                itens.append(self._texto_carga(linha, q, ang, cores["impacto"], raiz, alinhar="esquerda"))
            self.cena.addItem(raiz)
            self.itens_desenho[c.id] = itens
            self._gravar_carga(chave, marca, c.id)
        for c in getattr(pav, "cargas_reservatorio", ()):  # D-470: base cheia, tampa tracejada, «RS1 1.000 L» e o peso
            if not c.pontos or not c.diametro > 0:
                continue
            chave = ("reservatorio", c.id, _valor(c))
            if self._repor_carga(chave):
                continue
            marca = self._marca_carga()
            cx, cy = c.ponto
            rb = float(c.diametro) / 2
            raiz = QGraphicsEllipseItem(cx - rb, cy - rb, 2 * rb, 2 * rb)
            raiz.setData(4, c.id)
            raiz.setData(1, "carga_reservatorio")
            raiz.setData(6, cores["reservatorio"])
            caneta = QPen(QColor(cores["reservatorio"]), 1.4)
            caneta.setCosmetic(True)
            raiz.setPen(caneta)
            veu = QColor(cores["reservatorio"])
            veu.setAlpha(40)
            raiz.setBrush(QBrush(veu))
            raiz.setZValue(Z_ROTULO - 0.8)
            itens = [raiz]
            from estructo.cargas.reservatorios import POR_CODIGO
            modelo = POR_CODIGO.get(c.modelo)
            if modelo is not None and modelo.diametro_tampa > c.diametro:
                rt = modelo.diametro_tampa / 2
                tampa = QGraphicsEllipseItem(cx - rt, cy - rt, 2 * rt, 2 * rt, raiz)
                tracejada = QPen(QColor(cores["reservatorio"]), 1.0, Qt.PenStyle.DashLine)
                tracejada.setCosmetic(True)
                tampa.setPen(tracejada)
                tampa.setBrush(QBrush(Qt.BrushStyle.NoBrush))
            passo = mm(cp.ALTURA_TEXTO_MM) * 1.6
            l1, l2 = cp.rotulo_reservatorio(c)
            itens += [self._texto_carga(l1, (cx, cy + passo / 2), 0.0, cores["reservatorio"], raiz),
                      self._texto_carga(l2, (cx, cy - passo / 2), 0.0, cores["reservatorio"], raiz)]
            self.cena.addItem(raiz)
            self.itens_desenho[c.id] = itens
            self._gravar_carga(chave, marca, c.id)
        for c in getattr(pav, "cargas_cobertura", ()):     # D-464: contorno tracejado, véu leve e «CB g/q tf/m2»
            pts = [tuple(map(float, q)) for q in c.pontos]
            if len(pts) < 3:
                continue
            chave = ("cobertura", c.id, _valor(c))
            if self._repor_carga(chave):
                continue
            marca = self._marca_carga()
            caminho = QPainterPath()
            caminho.addPolygon(QPolygonF([QPointF(*q) for q in pts]))
            caminho.closeSubpath()
            raiz = QGraphicsPathItem(caminho)
            raiz.setData(4, c.id)
            raiz.setData(1, "carga_cobertura")
            raiz.setData(6, cores["cobertura"])
            caneta = QPen(QColor(cores["cobertura"]), 1.4, Qt.PenStyle.DashLine)
            caneta.setCosmetic(True)
            raiz.setPen(caneta)
            veu = QColor(cores["cobertura"])
            veu.setAlpha(28)
            raiz.setBrush(QBrush(veu))
            raiz.setZValue(Z_ROTULO - 0.8)
            xs, ys = [q[0] for q in pts], [q[1] for q in pts]
            # no canto de cima à esquerda, por dentro (o meio é do título da laje)
            passo = mm(cp.ALTURA_TEXTO_MM) * 1.6
            canto = (min(xs) + mm(1.5), max(ys) - passo)
            itens = [raiz,
                     self._texto_carga(c.nome, canto, 0.0, cores["cobertura"], raiz, alinhar="esquerda"),
                     self._texto_carga(cp.rotulo_cobertura(c), (canto[0], canto[1] - passo), 0.0,
                                       cores["cobertura"], raiz, alinhar="esquerda")]
            self.cena.addItem(raiz)
            self.itens_desenho[c.id] = itens
            self._gravar_carga(chave, marca, c.id)

    def _volumetria_do_pavimento(self) -> list:
        if self.edificio is None or not self.pavimento_ativo:
            return []
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        return list(getattr(pav, "volumetria", ())) if pav is not None else []

    def _desenhar_volumetria(self) -> None:
        """N.2 (PLANEJAMENTO 15.4): a projeção dos sólidos de volumetria, tracejada, na parte Volumetria › Projeção do
        esquema (liga e desliga nos Parâmetros de visualização; de fábrica, fora das fôrmas). Vai em `itens_desenho`:
        o clique e a caixa escolhem, a seleção pinta, Mover/Copiar/Rodar/Espelhar/Escalar levam a silhueta na prévia."""
        if not self.parte_visivel("Volumetria", "projecao") or not self._layer_ligado("volumetria"):
            return
        from estructo.geometria.volumetria import projecao_planta
        for obj in self._volumetria_do_pavimento():
            try:
                aneis = projecao_planta(obj)
            except (TypeError, ValueError, IndexError):
                continue                                  # sólido inválido (a consistência acusa): fica sem desenho
            caminho = QPainterPath()
            for anel in aneis:
                caminho.addPolygon(QPolygonF([QPointF(*q) for q in anel]))
                caminho.closeSubpath()
            raiz = QGraphicsPathItem(caminho)
            raiz.setData(4, obj.id)
            raiz.setData(1, "volumetria")
            raiz.setData(6, self.cor_parte("Volumetria", "projecao"))
            raiz.setZValue(Z_ROTULO)
            raiz.setPen(self.caneta_parte("Volumetria", "projecao"))
            self.cena.addItem(raiz)
            self.itens_desenho[obj.id] = [raiz]
