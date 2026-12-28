"""Redesenho adiado da planta, como o TQS (IU.F87, pedido do Eng. Rodrigo em 14/12/2026 03h09 UTC).

«Com a tela parada, mover ou modificar um objeto só altera aquele objeto, o entorno fica estático; o desenho inteiro só
é atualizado quando a tela é movida (pan ou rolagem do mouse).»

- Durante o Mover, o elemento continua desenhado no lugar e uma **cópia idêntica** (`CopiaDosItens`, na camada
  transitória) acompanha o cursor: a cópia pinta os próprios itens da planta, deslocados.
- No clique final, o modelo muda pelo comando de domínio de sempre; a planta só **desloca os itens** dos elementos
  movidos e deixa o contorno de origem em **linha pontilhada** (`_fantasmas`). O resto da planta (contornos das lajes,
  vigas esticadas, cortes, avisos) fica como estava.
- No primeiro zoom, arrasto ou Enquadrar (`_ao_mexer_na_tela`), a planta inteira é refeita, como no TQS; também antes
  de trocar de pavimento (a cena guardada não pode levar o desenho atrasado).

Desfazer, refazer e os demais comandos seguem pelo redesenho de sempre (`aplicar`), que tira os pontilhados.

IU.F94 (pedido do Eng. Rodrigo em 14/12/2026 16h17 UTC, com a tela do TQS): as propriedades da viga (seção,
excentricidade, nome) também esperam o zoom. No OK, a viga nova aparece na hora, desenhada sozinha (sem os recortes
nos pilares e nos encontros), a antiga fica em linha pontilhada e o resto da planta só se refaz no zoom ou arrasto.
"""
from __future__ import annotations

import copy
import dataclasses
import os

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainterPath, QPen
from PySide6.QtWidgets import (QGraphicsEllipseItem, QGraphicsItem, QGraphicsLineItem, QGraphicsPathItem,
                               QGraphicsPolygonItem, QGraphicsRectItem, QStyleOptionGraphicsItem)
from estructo.modelo.alveolares import e_de_paineis
from estructo_ui.planta import cubetas_juntas as cj
from estructo_ui.desenho2d.texto_romans import filhos_desenhados

# IU.F94: campos da viga cuja mudança espera o zoom (o traçado e as cargas, não: o redesenho de sempre)
CAMPOS_DA_VIGA_ADIADOS = frozenset({"b", "h", "nome", "excentricidade", "alinhamento", "mesa_largura",
                                    "revisao"})  # os cortes desenhados também esperam o zoom

# acima disto a cópia do Mover volta aos contornos tracejados (pintar milhares de itens a cada movimento do mouse)
MAX_ITENS_COPIA = 3000


def _com_filhos(itens) -> list:
    saida, pilha = [], list(itens)
    while pilha:
        item = pilha.pop(0)
        saida.append(item)
        pilha[0:0] = filhos_desenhados(item)        # IU.F138: sem o filho que pinta o texto (o texto vai)
    return saida


class CopiaDosItens(QGraphicsItem):
    """Cópia idêntica de itens da planta: pinta cada um com a transformação dele na cena (mais a posição da cópia)."""

    def __init__(self, itens) -> None:
        super().__init__()
        # IU.F131: a face tracejada da cubeta escondida porque a laje se pinta junta também vai na cópia
        self._itens = [(i, i.sceneTransform()) for i in _com_filhos(itens) if i.isVisible() or cj.oculta_pela_junta(i)]
        caixa = QRectF()
        for item, _t in self._itens:
            caixa = caixa.united(item.sceneBoundingRect())
        self._caixa = caixa
        self._opcao = QStyleOptionGraphicsItem()

    def __len__(self) -> int:
        return len(self._itens)

    def boundingRect(self) -> QRectF:  # noqa: N802 (nome do Qt)
        return self._caixa

    def paint(self, pintor, _opcao, widget=None) -> None:
        for item, transformacao in self._itens:
            pintor.save()
            pintor.setTransform(transformacao, True)
            item.paint(pintor, self._opcao, widget)
            pintor.restore()


def _caminho_na_cena(item) -> QPainterPath | None:
    """O traço do item (contorno), na cena; textos e hachuras ficam de fora do pontilhado."""
    if item.data(5) == "hachura":
        return None
    p = QPainterPath()
    if isinstance(item, QGraphicsPathItem):
        p = QPainterPath(item.path())
    elif isinstance(item, QGraphicsPolygonItem):
        p.addPolygon(item.polygon())
        p.closeSubpath()
    elif isinstance(item, QGraphicsRectItem):
        p.addRect(item.rect())
    elif isinstance(item, QGraphicsEllipseItem):
        p.addEllipse(item.rect())
    elif isinstance(item, QGraphicsLineItem):
        linha = item.line()
        p.moveTo(linha.p1())
        p.lineTo(linha.p2())
    else:
        return None
    if item.pen().style() == Qt.PenStyle.NoPen:
        return None
    return item.sceneTransform().map(p)


def _deslocar_ponto(p, dx: float, dy: float):
    return (p[0] + dx, p[1] + dy)


def figura_deslocada(f, dx: float, dy: float):
    """A figura da planta transladada (para os snaps e as caixas até o redesenho inteiro)."""
    d = lambda pts: tuple(_deslocar_ponto(q, dx, dy) for q in pts)       # noqa: E731
    mudancas = {"contornos": tuple(d(c) for c in f.contornos), "furos": tuple(d(c) for c in f.furos),
                "eixo": d(f.eixo), "posicao_rotulo": _deslocar_ponto(f.posicao_rotulo, dx, dy),
                "contorno_abaixo": d(f.contorno_abaixo),
                "apoios": tuple((a, _deslocar_ponto(q, dx, dy), ang) for a, q, ang in f.apoios),
                "marcas_apoio": tuple((a, _deslocar_ponto(q, dx, dy)) for a, q in f.marcas_apoio)}
    if f.pontas_rampa:
        mudancas["pontas_rampa"] = tuple((_deslocar_ponto(q, dx, dy), z) for q, z in f.pontas_rampa)
        mudancas["descida"] = tuple(d(x) for x in f.descida)
    if f.marcas_nivel is not None:
        mudancas["marcas_nivel"] = d(f.marcas_nivel)
    return dataclasses.replace(f, **mudancas)


class RedesenhoAdiadoMixin:
    """Mistura da `VistaPlanta`: cópia do Mover, deslocamento no clique e redesenho no próximo zoom ou arrasto."""
    redesenho_adiado = True                 # IU.F87: como o TQS (a planta inteira só no zoom, arrasto ou Enquadrar)
    _planta_desatualizada = False
    _mover_adiado = None                    # (ids, dx, dy) do clique final do Mover, até o `aplicar`
    # IU.F105: lançar, apagar, grip, propriedades de pilar e desfazer de pilares e vigas em duas etapas: o elemento
    # mexido aparece no quadro do clique e a planta inteira (vizinhos, cargas, lajes) se refaz logo depois do quadro
    redesenho_em_duas_etapas = os.environ.get("ESTRUCTO_PLANTA_DUAS_ETAPAS", "1") != "0"
    _etapa2_pendente = False
    # IU.F113: a 2ª etapa em duas voltas da tela (as figuras numa, o desenho na outra)
    etapa2_fatiada = os.environ.get("ESTRUCTO_PLANTA_ETAPA2_FATIADA", "1") != "0"
    _figuras_etapa2 = None
    _copia_mover = None

    # --- itens por elemento ---------------------------------------------------------------------------------------
    def _itens_dos_ids(self, ids) -> list | None:
        """Itens de cima (sem pai) dos elementos; None se algum id não tem item (o redesenho de sempre resolve)."""
        partes = getattr(self, "_partes", None)
        if partes is None:
            return None
        por_id: dict = {}
        for seg in partes["figuras"]:
            chave = seg[0]
            if chave[1] == "ativo" and chave[0] in ids:
                por_id.setdefault(chave[0], []).extend(seg[2])
        for ident in ids:
            por_id.setdefault(ident, []).extend(getattr(self, "itens_desenho", {}).get(ident, ()))
        if any(not v for v in por_id.values()):
            return None
        return [i for v in por_id.values() for i in v if i.parentItem() is None and i.scene() is self.cena]

    def _cubetas_mexidas(self, itens) -> None:
        """IU.F131: cubetas escondidas ou deslocadas fora do redesenho: a laje delas volta a pintar cada uma."""
        if cj.marcar_itens(self.cena, itens):
            self._cubetas_em_dia()

    # --- cópia que acompanha o cursor -------------------------------------------------------------------------------
    def _criar_copia_mover(self, ids) -> None:
        self._largar_copia_mover()
        if not self.redesenho_adiado:
            return
        itens = self._itens_dos_ids(set(ids))
        if not itens:
            return
        copia = CopiaDosItens(itens)
        if not len(copia) or len(copia) > MAX_ITENS_COPIA:
            return
        copia.setZValue(-1.0)                # debaixo do marcador e da leitura da camada
        copia.setVisible(False)
        self.canvas.camada.addItem(copia)
        self._copia_mover = copia

    def _largar_copia_mover(self) -> None:
        copia = self._copia_mover
        self._copia_mover = None
        if copia is not None and copia.scene() is not None:
            copia.scene().removeItem(copia)

    def _posicionar_copia_mover(self, dx: float, dy: float) -> bool:
        """A cópia no deslocamento do cursor; False sem cópia (a prévia volta aos contornos)."""
        copia = self._copia_mover
        if copia is None:
            return False
        copia.setPos(dx, dy)
        copia.setVisible(True)
        return True

    # --- o clique final ---------------------------------------------------------------------------------------------
    def _aplicar_adiado(self, diferenca) -> bool:
        """O Mover com a tela parada: desloca os itens movidos e deixa a origem pontilhada; o resto espera o próximo
        zoom ou arrasto. False: o redesenho de sempre."""
        pedido, self._mover_adiado = self._mover_adiado, None
        if pedido is None or not self.redesenho_adiado or diferenca is None or diferenca.criados \
                or diferenca.apagados or not diferenca.alterados:
            return False
        ids, dx, dy = pedido
        alterados = {e.id for e in diferenca.alterados}
        if not ids or not ids <= alterados:          # os cortes desenhados também esperam o redesenho
            return False
        itens = self._itens_dos_ids(ids)
        if not itens:
            return False
        self._deixar_fantasmas(itens)
        for item in itens:
            item.moveBy(dx, dy)
        self._cubetas_mexidas(itens)
        estilo_em_dia = getattr(self, "_estilo_pintado", None) == self._assinatura_do_estilo()
        self.figuras = [figura_deslocada(f, dx, dy) if f.camada == "ativo" and f.elemento_id in ids else f
                        for f in self.figuras]
        if estilo_em_dia:                           # os itens deslocados levam o estilo que tinham
            self._estilo_pintado = self._assinatura_do_estilo()
        self._partes["sujos"].update(ids)           # o próximo redesenho refaz os itens deslocados
        self._referencias_valor = None
        self._encontros_guardados = None
        self._planta_desatualizada = True
        self._mostrar_grip()
        self._atualizar_marcador()
        return True

    def _aplicar_adiado_viga(self, diferenca) -> bool:
        """IU.F94: OK nas propriedades da viga com a tela parada: a viga nova sozinha, a antiga pontilhada; o resto espera
        o próximo zoom ou arrasto. False: o redesenho de sempre."""
        if not self.redesenho_adiado or diferenca is None or diferenca.criados or diferenca.apagados \
                or not diferenca.alterados or self.edificio is None:
            return False
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        if pav is None:
            return False
        da_planta = {v.id: v for v in pav.vigas}
        novas = []
        for e in diferenca.alterados:
            antes, depois = e.antes, e.depois
            if type(depois).__name__ != "Viga" or depois.id not in da_planta or type(antes) is not type(depois):
                return False
            mudou = {c.name for c in dataclasses.fields(depois) if getattr(antes, c.name) != getattr(depois, c.name)}
            if not mudou or not mudou <= CAMPOS_DA_VIGA_ADIADOS:
                return False
            novas.append(da_planta[depois.id])
        ids = {v.id for v in novas}
        partes = getattr(self, "_partes", None)
        if partes is None or (self._planta_desatualizada and ids & partes["sujos"]):
            return False                             # a mesma viga de novo (desfazer antes do zoom): o de sempre
        itens = self._itens_dos_ids(ids)
        if not itens:
            return False
        from estructo import planta as pl
        sozinha = copy.copy(pav)
        sozinha.vigas = novas
        figuras = pl._figuras_vigas(sozinha, "ativo")
        if {f.elemento_id for f in figuras} != ids:
            return False
        estilo_em_dia = getattr(self, "_estilo_pintado", None) == self._assinatura_do_estilo()
        self._deixar_fantasmas(itens)
        for item in itens:
            item.setVisible(False)                   # o próximo redesenho refaz os itens (sujos)
        self._cubetas_mexidas(itens)
        novos = self._desenhar_sozinhas(figuras)
        self._fantasmas.extend(novos)                # saem com os pontilhados no redesenho inteiro
        novas_por_id = {f.elemento_id: f for f in figuras}
        self.figuras = [novas_por_id.get(f.elemento_id, f) if f.camada == "ativo" else f for f in self.figuras]
        if estilo_em_dia:              # o resto da planta não mudou: só a viga nova toma o estilo da seleção
            self._estilo_pintado = self._assinatura_do_estilo()
            self._estilo_selecao(somente=frozenset(ids))
        self._partes["sujos"].update(ids)
        self._referencias_valor = None
        self._encontros_guardados = None
        self._planta_desatualizada = True
        self._mostrar_grip()
        self._atualizar_marcador()
        return True

    def _desenhar_sozinhas(self, figuras, so_titulo: bool = False) -> list:
        """Os itens novos das figuras, fora do redesenho. As cores do esquema saem uma vez para todas, como em `_redesenhar_cena` (MT.2g)."""
        cena, cores_antes = self.cena, self._cores_fixas
        gravados_antes, cena.gravados = cena.gravados, []
        try:
            if cores_antes is None:
                self._cores_fixas = self._cores_do_esquema()
            fonte = self._fonte_base()
            for f in figuras:
                (self._rotular if so_titulo else self._desenhar_figura)(f, fonte)
            return cena.gravados
        finally:
            cena.gravados, self._cores_fixas = gravados_antes, cores_antes

    # --- IU.F105: duas etapas ---------------------------------------------------------------------------------------
    TIPOS_EM_DUAS_ETAPAS = frozenset({"Pilar", "Viga"})
    TIPOS_NA_2A_ETAPA = frozenset({"Laje"})     # as lajes que o comando ajusta (J.3c) ficam como estão até a 2ª etapa

    def _aplicar_em_duas_etapas(self, diferenca) -> bool:
        """1ª etapa: os itens antigos dos pilares e vigas mexidos saem de vista e as figuras novas deles, sozinhas, vão
        para a cena (como os pontilhados do Mover: saem no redesenho inteiro). A 2ª etapa é o redesenho de sempre,
        depois que o quadro com a 1ª chega à tela. A planta final é a mesma. False: o redesenho de sempre agora."""
        if not self.redesenho_em_duas_etapas or diferenca is None or self.edificio is None \
                or self._planta_desatualizada or self.modo_plotagem or self.ids_ocultos \
                or self.ids_isolados is not None or getattr(self, "_partes", None) is None:
            return False
        entradas = (*diferenca.criados, *diferenca.alterados, *diferenca.apagados)
        if not entradas or self.pavimento_ativo is None \
                or any(e.tipo not in self.TIPOS_EM_DUAS_ETAPAS | self.TIPOS_NA_2A_ETAPA for e in entradas) \
                or not all(self._layer_visivel(e.id, e.tipo) for e in entradas):      # IU.LM1
            return False
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        entradas = [e for e in entradas if e.tipo in self.TIPOS_EM_DUAS_ETAPAS and not self._so_apoios(e)]
        # IU.F106: a laje apagada sai de vista na 1ª etapa (com as cubetas, `<laje>#cubeta:<k>`)
        lajes_apagadas = {e.id for e in diferenca.apagados if e.tipo == "Laje"}
        # VI.10e7 (24/12/2026): a laje e a rampa lançadas entram sozinhas na 1ª etapa; as cubetas e os encontros, na 2ª
        criadas = {e.id for e in diferenca.criados if e.tipo == "Laje"}
        lajes_novas = [x for x in pav.lajes if x.id in criadas] if pav is not None and criadas else []
        # MT.2g: a laje de painéis que mudou sozinha (capa, armação, direção) entra na 1ª etapa com o título novo; os painéis, na 2ª
        mudadas = set() if entradas or lajes_apagadas or lajes_novas else {e.id for e in diferenca.alterados
                                                                          if e.tipo == "Laje" and e_de_paineis(e.antes) and e_de_paineis(e.depois)}
        if mudadas and len(mudadas) == len(diferenca.alterados) and pav is not None:
            lajes_novas = [x for x in pav.lajes if x.id in mudadas]
        if pav is None or not (entradas or lajes_apagadas or lajes_novas):
            return False
        if lajes_novas and mudadas and self._so_os_titulos(diferenca, pav, lajes_novas):
            return True
        todos = {e.id for e in (*diferenca.criados, *diferenca.alterados, *diferenca.apagados)}
        ids = {e.id for e in entradas}
        vigas = [v for v in pav.vigas if v.id in ids]
        pilares = [p for p in self.edificio.pilares if p.id in ids]
        velhos = ids - {e.id for e in diferenca.criados}
        itens = []
        desenhados = {seg[0][0] for seg in self._partes["figuras"] if seg[0][1] == "ativo"}
        if lajes_apagadas:
            velhos |= {i for i in desenhados if i.split("#", 1)[0] in lajes_apagadas}
        velhos |= {x.id for x in lajes_novas} & mudadas
        if velhos:
            velhos &= desenhados               # pilar que não chega a este pavimento: nada a esconder
            if velhos:
                itens = self._itens_dos_ids(velhos)
                if not itens:
                    return False
        from estructo import planta as pl
        figuras = []
        for pilar in pilares:
            f = pl._figura_do_pilar(self.edificio, pav, pilar)
            if f is not None:
                figuras.append(f)
        if vigas:
            sozinha = copy.copy(pav)
            sozinha.vigas = vigas
            figuras += pl._figuras_vigas(sozinha, "ativo")
        if lajes_novas:
            sozinha = copy.copy(pav)
            sozinha.lajes = lajes_novas
            figuras = pl._figuras_lajes(sozinha, "ativo") + figuras
        figuras = [pl.figura_na_escala(f, self.escala_vista) for f in figuras]
        for item in itens:
            item.setVisible(False)                   # o redesenho da 2ª etapa refaz os itens (sujos)
        self._cubetas_mexidas(itens)
        novos = self._desenhar_sozinhas(figuras)
        fantasmas = getattr(self, "_fantasmas", None)
        if fantasmas is None:
            fantasmas = self._fantasmas = []
        fantasmas.extend(novos)                      # saem com o redesenho inteiro
        self._partes["sujos"].update(todos | velhos)
        self._marcar_etapa2()
        return True

    def _so_os_titulos(self, diferenca, pav, lajes) -> bool:
        """MT.2h: a 1ª etapa das lajes de painéis em que o comando só mudou o que o título diz (capa, painel, armação): troca o título de cada
        uma e deixa contorno, símbolo da direção e marcas de nível como estão, que são os mesmos. False: as lajes inteiras."""
        if not all(self._so_o_titulo(e) for e in diferenca.alterados):
            return False
        ids = {x.id for x in lajes}
        titulos = [self.rotulos.get(i) for i in ids]
        if any(t is None or t.scene() is not self.cena for t in titulos):
            return False
        from estructo import planta as pl
        from estructo.modelo import pavimento_tipo as pt
        desenhadas = {f.elemento_id: f for f in self.figuras if f.elemento_id in ids and f.camada == "ativo"}
        if len(desenhadas) != len(ids):
            return False
        for titulo in titulos:
            titulo.setVisible(False)
        figuras = [dataclasses.replace(desenhadas[x.id], dimensao=pl.dimensao_da_laje(pt.ler(x, pav.id, 1))) for x in lajes]
        novos = self._desenhar_sozinhas(figuras, so_titulo=True)
        if getattr(self, "_fantasmas", None) is None:
            self._fantasmas = []
        self._fantasmas.extend(novos)
        self._partes["sujos"].update(ids)
        self._marcar_etapa2()
        return True

    @staticmethod
    def _so_o_titulo(entrada) -> bool:
        a, b = entrada.antes, entrada.depois
        if a.excecoes or b.excecoes or a.nervura.angulo != b.nervura.angulo or a.nervura.forma.tipo != b.nervura.forma.tipo:
            return False
        return all(getattr(a, f.name) == getattr(b, f.name) for f in dataclasses.fields(a) if f.name not in ("nervura", "espessura", "revisao"))

    def _marcar_etapa2(self) -> None:
        self._etapa2_pendente = True
        canvas = getattr(self, "canvas", None)
        if canvas is not None and hasattr(canvas, "depois_de_pintar"):
            canvas.depois_de_pintar(self._etapa2_depois_do_quadro)
        QTimer.singleShot(200, self._etapa2_depois_do_quadro)   # sem quadro (janela escondida): a 2ª etapa mesmo assim

    @staticmethod
    def _so_apoios(entrada) -> bool:
        """IU.F109 (15/12/2026, comandos ≤ 50 ms): a viga que o comando só muda na lista de apoios (a apagada saiu
        dos apoios dela) fica como está no 1º quadro e se refaz na 2ª etapa, com a planta inteira. As vizinhas são
        compridas: escondê-las e redesenhá-las sozinhas sujava faixas largas da tela (apagar viga no LAZER da OBRA-7:
        pintura do 1º quadro 38 → 22 ms)."""
        antes, depois = getattr(entrada, "antes", None), getattr(entrada, "depois", None)
        if entrada.tipo != "Viga" or antes is None or depois is None:
            return False
        return all(getattr(antes, f.name) == getattr(depois, f.name) for f in dataclasses.fields(antes)
                   if f.name not in ("apoios", "revisao"))

    def _completar_etapa2(self) -> None:
        """A 2ª etapa agora, de uma vez (outro comando chegou antes dela, ou quem pede não pode esperar)."""
        if not self._etapa2_pendente:
            return
        self._etapa2_pendente = False
        self._figuras_etapa2 = None
        self.redesenhar()

    def _etapa2_depois_do_quadro(self) -> None:
        """IU.F113 (15/12/2026, comandos ≤ 50 ms e a tela sem travar depois deles): a 2ª etapa em duas voltas da linha
        da tela. Nesta, só as figuras do pavimento (a conta das vigas, cubetas e pilares); na próxima, o redesenho com
        elas (o de sempre, com as figuras já calculadas). Entre as duas a tela atende o mouse e pinta. O modelo ou a vista
        que mudar no meio (`invalidar_cenas` conta) faz o redesenho refazer as figuras; outro comando completa a etapa
        na hora (`aplicar`); o redesenho inteiro que vier antes a dispensa. Grip de viga no LAZER da OBRA-7: um bloco de
        ~130 ms depois do quadro vira dois (~50 e ~80 ms)."""
        if not self._etapa2_pendente or self._figuras_etapa2 is not None:
            return
        if not self.etapa2_fatiada or self.edificio is None or not self.pavimento_ativo:
            self._completar_etapa2()
            return
        self._figuras_etapa2 = (self._geracao_cenas, self._figuras_do_pavimento())
        QTimer.singleShot(0, self._etapa2_preparar if self.etapa2_contas_a_parte else self._etapa2_desenhar)

    # IU.F126 (16/12/2026): entre as figuras e o desenho, mais uma volta da tela com as contas que só leem as figuras
    # (linhas dos vizinhos, arestas livres das lajes, caixa, índices; `_preparar_contas`). Mover a V423 no LAZER da OBRA-7:
    # o redesenho da 2ª etapa ~40 → ~30 ms
    etapa2_contas_a_parte = os.environ.get("ESTRUCTO_PLANTA_ETAPA2_CONTAS", "1") != "0"

    def _etapa2_preparar(self) -> None:
        pendente = self._figuras_etapa2
        if not self._etapa2_pendente or pendente is None:
            return
        if pendente[0] == self._geracao_cenas:
            self._preparar_contas(pendente[1])
        QTimer.singleShot(0, self._etapa2_desenhar)

    def _etapa2_desenhar(self) -> None:
        pendente, self._figuras_etapa2 = self._figuras_etapa2, None
        if not self._etapa2_pendente or pendente is None:
            return
        self._etapa2_pendente = False
        geracao, figuras = pendente
        self.redesenhar(figuras if geracao == self._geracao_cenas else None)

    def _deixar_fantasmas(self, itens) -> None:
        """A origem em linha pontilhada, na cor de cada traço (até o próximo redesenho)."""
        por_cor: dict = {}
        for item in _com_filhos(itens):
            caminho = _caminho_na_cena(item)
            if caminho is None or caminho.isEmpty():
                continue
            cor = item.pen().color().name()
            por_cor.setdefault(cor, QPainterPath()).addPath(caminho)
        fantasmas = getattr(self, "_fantasmas", None)
        if fantasmas is None:
            fantasmas = self._fantasmas = []
        for cor, caminho in por_cor.items():
            fantasma = QGraphicsPathItem(caminho)
            caneta = QPen(QColor(cor), 1.0, Qt.PenStyle.DotLine)
            caneta.setCosmetic(True)
            fantasma.setPen(caneta)
            fantasma.setData(1, "fantasma_mover")
            fantasma.setZValue(max(i.zValue() for i in itens))
            self.cena.addItem(fantasma)
            fantasmas.append(fantasma)

    def _tirar_fantasmas(self) -> None:
        for fantasma in getattr(self, "_fantasmas", None) or ():
            if fantasma.scene() is not None:
                fantasma.scene().removeItem(fantasma)
        self._fantasmas = []

    # --- o desenho inteiro no zoom, no arrasto ou no Enquadrar ------------------------------------------------------
    def _ao_mexer_na_tela(self) -> None:
        if self._planta_desatualizada:
            self.atualizar_planta_adiada()

    def atualizar_planta_adiada(self) -> None:
        """Refaz a planta inteira (contornos das lajes, vigas, cortes, avisos) depois dos comandos adiados."""
        if not self._planta_desatualizada:
            return
        self._planta_desatualizada = False
        self.redesenhar()
