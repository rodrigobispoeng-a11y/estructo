"""IU.LM1: liga os layers do modelador (`estructo.modelo.layers_modelo`) às telas da janela principal: as plantas de lançamento, os 3D e
as vistas de trabalho. O estado de cada edifício fica nas preferências do programa, fora do projeto (não muda resultado nem prancha)."""
from __future__ import annotations

import json

import shiboken6
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QMenu

from estructo.modelo import layers_modelo as lm
from estructo_ui.tema.qt import icone


class ControleLayers(QObject):
    mudou = Signal()                # o estado dos layers mudou

    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.j = janela
        self._por_edificio: dict[str, lm.LayersDoEdificio] = {}
        self.caixa = None

    # --- estado -------------------------------------------------------------------------------------------------------
    def do(self, edificio) -> lm.LayersDoEdificio | None:
        if edificio is None:
            return None
        achado = self._por_edificio.get(edificio.id)
        if achado is None:
            achado = self._por_edificio[edificio.id] = lm.LayersDoEdificio(edificio, self._guardado(edificio.id))
        elif achado.edificio is not edificio:               # o projeto foi reaberto
            achado = self._por_edificio[edificio.id] = lm.LayersDoEdificio(edificio, achado.estado)
        return achado

    def atual(self) -> lm.LayersDoEdificio | None:
        return self.do(self.j._edificio_de_trabalho())  # noqa: SLF001

    def modelo_mudou(self) -> None:
        """O layer de cada elemento se refaz na próxima consulta."""
        for x in self._por_edificio.values():
            x.esquecer()
            if x.estado.so_pecas and not x.isoladas:          # MET.26: apagadas as isoladas, o resto volta
                QTimer.singleShot(0, lambda e=x.edificio: self.aplicar("reexibir_pecas", edificio=e))
        if self.caixa is not None and shiboken6.isValid(self.caixa) and self.caixa.isVisible():
            self.caixa.atualizar_logo()

    def _guardado(self, ident: str) -> lm.EstadoLayers:
        try:
            return lm.EstadoLayers.de_dados(json.loads(self.j.configuracoes.value(f"layers/{ident}", "") or "{}"))
        except (TypeError, ValueError):
            return lm.EstadoLayers()

    def _guardar(self, layers) -> None:
        chave = f"layers/{layers.edificio.id}"
        if not any(layers.estado.para_dados().values()):         # só peças ocultas: não se guardam
            self.j.configuracoes.remove(chave)
        else:
            self.j.configuracoes.setValue(chave, json.dumps(layers.estado.para_dados()))

    # --- telas --------------------------------------------------------------------------------------------------------
    def ligar_planta(self, planta) -> None:
        planta.conjunto = self.j.conjuntos.marcado               # MET.26
        planta.layers_de = self.do
        if planta.edificio is not None and not self.do(planta.edificio).estado.padrao:
            planta.layers_mudaram()

    def ligar_3d(self, vista) -> None:
        vista.conjunto = self.j.conjuntos.marcado
        vista.mostrar_atalhos_da_exibicao(self.j._teclas_da_exibicao())  # noqa: SLF001
        vista.cena.layers_de = self.do
        if vista.cena.edificio is not None and not self.do(vista.cena.edificio).estado.padrao:
            vista.layers_mudaram()

    def _telas(self) -> list:
        j = self.j
        vistas = [v for v in j._vistas_3d() if getattr(v.cena, "layers_de", None) is not None]  # noqa: SLF001
        return [*(p for p in j._plantas() if p.layers_de is not None), *vistas,  # noqa: SLF001
                *(x for x in j.vistas_de_trabalho if shiboken6.isValid(x))]

    def aplicar(self, acao: str, chaves=None, edificio=None) -> bool:
        """`acao`: o nome de um método de `EstadoLayers`; sem `edificio`, no de trabalho. As telas abertas seguem na hora."""
        layers = self.atual() if edificio is None else self.do(edificio)
        if layers is None:
            return False
        funcao = getattr(layers.estado, acao)
        if not (funcao() if chaves is None else funcao(chaves)):
            return False
        self._guardar(layers)
        for tela in self._telas():
            tela.layers_mudaram()
        self._soltar_o_que_sumiu(layers)
        self.avisar_estado()
        self.mudou.emit()
        return True

    def _soltar_o_que_sumiu(self, layers) -> None:
        """MET.26: o Delete não pode alcançar o que deixou de aparecer."""
        if layers.estado.esconde and layers is self.atual():
            somem = {i for i in self.j._selecao_3d if layers.layer(i) and not layers.visivel(i)}  # noqa: SLF001
            if somem:
                self.j._selecionar_do_3d(self.j._selecao_3d - somem)  # noqa: SLF001

    # --- pela seleção -------------------------------------------------------------------------------------------------
    def da_selecao(self) -> list[str]:
        """Os layers dos elementos escolhidos, na ordem da caixa."""
        layers = self.atual()
        if layers is None:
            return []
        achados = {layers.layer(i) for i in self.j._selecao_3d}  # noqa: SLF001
        return [x.chave for x in lm.LAYERS if x.chave in achados]

    def pela_selecao(self, acao: str) -> bool:
        chaves = self.da_selecao()
        if not chaves:
            self.j.statusBar().showMessage("Layers: escolha antes um elemento na planta ou no 3D", 5000)
            return False
        self.aplicar(acao, chaves)
        nomes = ", ".join(lm.POR_CHAVE[c].nome for c in chaves)
        feito = {"ocultar": "oculto", "congelar": "congelado", "bloquear": "bloqueado", "isolar": "isolado"}[acao]
        self.j.statusBar().showMessage(f"Layer {feito}: {nomes}", 6000)
        return True

    # --- bloqueio -----------------------------------------------------------------------------------------------------
    def bloqueado(self, ident: str) -> bool:
        """O elemento está em layer bloqueado: avisa, e quem perguntou não o escolhe."""
        layers = self.atual() if ident else None
        if layers is None or not layers.bloqueado(ident):
            return False
        onde = layers.onde_travou(ident)
        caixa = "grupos" if onde.startswith("o grupo") else "layers"
        self.j.statusBar().showMessage(f"{onde[0].upper()}{onde[1:]} está bloqueado; desbloqueie na caixa de {caixa} para escolher", 6000)
        return True

    def recusa(self, edificio, diferenca) -> str:
        layers = self.do(edificio)
        return layers.recusa(diferenca) if layers is not None else ""

    def avisar_criados(self, edificio, diferenca) -> None:
        """O que se lança num layer oculto não aparece: a barra de estado diz onde foi parar."""
        layers = self.do(edificio)
        if layers is None or not layers.estado.esconde or not diferenca.criados:
            return
        if layers.isoladas and not all(layers.visivel(e.id) for e in diferenca.criados if layers.layer(e.id)):
            self.j.statusBar().showMessage("Lançado, mas há peças isoladas e só elas aparecem. «Reexibir peças» traz o resto de volta", 8000)
            return
        escondidos = {c for e in diferenca.criados if (c := layers.layer(e.id)) and not layers.ligado(c)}
        if escondidos:
            nomes = ", ".join(x.nome for x in lm.LAYERS if x.chave in escondidos)
            self.j.statusBar().showMessage(f"Lançado em layer que não está à vista: {nomes}", 8000)

    # --- barra de estado e caixa --------------------------------------------------------------------------------------
    def texto_do_estado(self) -> str:
        layers = self.atual()
        if layers is None or layers.estado.padrao:
            return ""
        tem = lm.existem(layers.edificio, lm.contagem(layers.edificio, layers.mapa))      # os vazios não escondem nada
        estado = layers.estado
        partes = [f"{len(quais & tem)} {um if len(quais & tem) == 1 else varios}" for quais, um, varios in (
            (estado.ocultos - estado.congelados, "oculto", "ocultos"), (estado.congelados, "congelado", "congelados"),
            (estado.bloqueados, "bloqueado", "bloqueados")) if quais & tem]
        textos = [f"Layers: {', '.join(partes)}"] if partes else []
        for quais, um, varias in ((layers.isoladas, "peça isolada", "peças isoladas"), (estado.pecas, "peça oculta", "peças ocultas")):   # MET.26
            if n := len(quais & layers.mapa.keys()):
                textos.append(f"{n} {um if n == 1 else varias}")
        grupos = [g for g in layers.edificio.grupos_3d if g.chaves]                       # MET.22g
        partes = [f"{n} {um if n == 1 else varios}" for n, um, varios in ((sum(not g.visivel for g in grupos), "oculto", "ocultos"),
                                                                          (sum(g.bloqueado for g in grupos), "bloqueado", "bloqueados")) if n]
        if partes:
            textos.append(f"Grupos: {', '.join(partes)}")
        return " · ".join(textos)

    def avisar_estado(self) -> None:
        botao = self.j.botao_layers
        texto = self.texto_do_estado()
        botao.setText(texto)
        botao.setVisible(bool(texto))

    def menu(self, pai) -> QMenu:
        """O que se faz com o layer do elemento escolhido, sem abrir a caixa."""
        menu = QMenu("Layers", pai)
        menu.setObjectName("menuLayers")
        nomes = [lm.POR_CHAVE[c].nome for c in self.da_selecao()]
        alvo = f"o layer {nomes[0]}" if len(nomes) == 1 else f"os {len(nomes)} layers da seleção" if nomes else "o layer da seleção"
        for acao, verbo, desenho in (("ocultar", "Ocultar", "lampada_apagada"), ("isolar", "Isolar", "isolar"),
                                     ("congelar", "Congelar", "congelar"), ("bloquear", "Bloquear", "cadeado_fechado")):
            item = menu.addAction(icone(desenho), f"{verbo} {alvo}", lambda a=acao: self.pela_selecao(a))
            item.setEnabled(bool(nomes))
        menu.addSeparator()
        layers = self.atual()
        estado = layers.estado if layers is not None else lm.EstadoLayers()
        menu.addAction(icone("lampada_acesa"), "Reexibir todos os layers", lambda: self.aplicar("reexibir")).setEnabled(
            bool(estado.ocultos or estado.pecas or estado.so_pecas))
        menu.addAction(icone("descongelar"), "Descongelar todos", lambda: self.aplicar("descongelar")).setEnabled(bool(estado.congelados))
        menu.addAction(icone("cadeado_aberto"), "Desbloquear todos", lambda: self.aplicar("desbloquear")).setEnabled(bool(estado.bloqueados))
        menu.addAction(icone("desfazer"), "Estado anterior dos layers", lambda: self.aplicar("anterior")).setEnabled(bool(estado.anteriores))
        menu.addSeparator()
        menu.addAction(icone("layers"), "Caixa de layers…", self.abrir_caixa)
        return menu

    def abrir_caixa(self):
        from estructo_ui.janelas.caixa_layers import CaixaLayers
        if self.atual() is None:
            self.j.statusBar().showMessage("Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)", 5000)
            return None
        if self.caixa is None or not shiboken6.isValid(self.caixa):
            self.caixa = CaixaLayers(self, self.j)
        self.caixa.atualizar()
        self.caixa.show()
        self.caixa.raise_()
        self.caixa.activateWindow()
        return self.caixa
