"""Painel «Detalhe BIM» da janela 3D única (Eng. Rodrigo, 01/12/2026): «dentro dessa janela o usuário posiciona a vista
e escala como quiser, configura transparências, cores, sombra e cor do fundo; então ele "trava" a vista, e daí pode
inserir cotas, tags, descrição, título e subtítulo»; «as cotas e textos permanecem em tamanho fixo do tamanho
configurado impresso»; «na prancha ele entra como detalhe típico em uma categoria especial».

- Escala e altura do texto (mm de papel): o texto aparece na tela com a altura que terá na prancha (o que se vê é o
  que sai): `altura_px = altura_mm × px por mm de papel` da escala escolhida.
- Travar vista: a câmera para (girar, arrastar, zoom e os botões de vista desligados); os cliques vão para as
  ferramentas. Tag: 1º clique na peça (texto sugerido pela janela: nos ferros, a descrição da posição; senão o nome
  da peça; ou texto livre), 2º clique onde vai o texto. Cota: três cliques (início, fim, por onde passa a linha).
  Clicar no texto de uma tag escolhe e arrasta; Delete apaga a escolhida.
- Grips (Eng. Rodrigo, 05/12/2026: «faça grips de ajuste»): a tag escolhida mostra a ponta (onde a linha toca a peça,
  arrastada pousa na face sob o cursor) e o texto; a cota escolhida (clique na linha) mostra os dois pontos medidos e o
  meio da linha (o afastamento). Esc solta a escolha, Delete apaga, Ctrl+Z desfaz (inserir, apagar e arrastar).
- Salvar no modelo: documento do projeto com o estado (câmera, escala, textos, tags e cotas) para reabrir e editar;
  fica na lista dos detalhes típicos da prancha, na categoria «Detalhes BIM (do modelo)».
"""
from __future__ import annotations

from dataclasses import asdict, replace

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from estructo.colisao import anotacoes3d as an
from estructo.desenho import detalhe3d_folha as d3

FUNDOS = (("Branco", ((1.0, 1.0, 1.0), None)),
          ("Degradê claro", ((1.0, 1.0, 1.0), (0.89, 0.90, 0.92))),
          ("Cinza claro", ((0.93, 0.94, 0.95), None)))
ESCALA_PADRAO = 25
ALTURA_TEXTO_PADRAO_MM = 2.5
EVENTOS_DA_CAMERA = ("LeftButtonPressEvent", "LeftButtonReleaseEvent", "MouseMoveEvent", "MouseWheelForwardEvent",
                     "MouseWheelBackwardEvent", "MiddleButtonPressEvent", "MiddleButtonReleaseEvent",
                     "RightButtonPressEvent", "RightButtonReleaseEvent")
BOTOES_DA_CAMERA = ("vistas", "projecao", "camera")


class EditorDetalheBIM(QWidget):
    def __init__(self, janela) -> None:
        super().__init__()
        self.setObjectName("editorDetalheBim")
        self.janela = janela
        self.camada = None
        self.tags: list[an.Chamada3D] = []
        self.cotas: list[an.Cota3D] = []
        self.travada = False
        self.ferramenta: str | None = None
        self._pontos: list = []
        self._arrasto: tuple | None = None        # (tipo, índice, grip) que o botão esquerdo arrasta
        self._antes_do_arrasto = None
        self.historico: list[tuple[list, list]] = []      # (tags, cotas) antes de cada mudança: o Ctrl+Z volta uma
        self._observadores: list = []
        self.salvo_id: str | None = None           # o detalhe salvo que esta edição refaz

        col = QVBoxLayout(self)
        col.setContentsMargins(8, 8, 8, 8)
        titulo = QLabel("Detalhe BIM")
        titulo.setObjectName("tituloPainel")
        col.addWidget(titulo)
        form = QFormLayout()
        self.escala = QComboBox()
        self.escala.setObjectName("escalaDetalheBim")
        for e in d3.ESCALAS:
            self.escala.addItem(f"1:{e}", e)
        self.escala.setCurrentIndex(self.escala.findData(ESCALA_PADRAO))
        self.escala.setToolTip("Escala do desenho na prancha: muda o tamanho do 3D; textos e cotas ficam com a altura "
                               "impressa configurada")
        self.escala.currentIndexChanged.connect(lambda _i: self._redesenhar())
        form.addRow("Escala", self.escala)
        self.altura = QDoubleSpinBox()
        self.altura.setObjectName("alturaTextoBim")
        self.altura.setRange(1.5, 6.0)
        self.altura.setSingleStep(0.5)
        self.altura.setDecimals(1)
        self.altura.setSuffix(" mm")
        self.altura.setValue(ALTURA_TEXTO_PADRAO_MM)
        self.altura.setToolTip("Altura impressa dos textos das tags e das cotas")
        self.altura.valueChanged.connect(lambda _v: self._redesenhar())
        form.addRow("Texto", self.altura)
        self.fundo = QComboBox()
        self.fundo.setObjectName("fundoDetalheBim")
        for nome, _cores in FUNDOS:
            self.fundo.addItem(nome)
        self.fundo.currentIndexChanged.connect(self._fundo_mudou)
        form.addRow("Fundo", self.fundo)
        self.sombra = QCheckBox("Sombra no chão")
        self.sombra.setObjectName("sombraDetalheBim")
        self.sombra.setChecked(True)
        self.sombra.toggled.connect(self._sombra_mudou)
        form.addRow("", self.sombra)
        col.addLayout(form)

        self.botao_travar = QPushButton("Travar vista")
        self.botao_travar.setObjectName("travarVistaBim")
        self.botao_travar.setCheckable(True)
        self.botao_travar.setToolTip("Trava a câmera; com ela travada, insira tags e cotas")
        self.botao_travar.toggled.connect(self.travar)
        col.addWidget(self.botao_travar)
        ferr = QHBoxLayout()
        self.botao_tag = QPushButton("Tag")
        self.botao_tag.setObjectName("tagBim")
        self.botao_tag.setToolTip("Tag: clique na peça e depois onde vai o texto (descrição do ferro ou texto livre)")
        self.botao_cota = QPushButton("Cota")
        self.botao_cota.setObjectName("cotaBim")
        self.botao_cota.setToolTip("Cota: clique no início, no fim e por onde passa a linha de cota")
        self.botao_apagar = QPushButton("Apagar")
        self.botao_apagar.setObjectName("apagarAnotacaoBim")
        self.botao_apagar.setToolTip("Apaga a tag ou a cota escolhida (Delete); sem escolha, a última cota")
        for b, f in ((self.botao_tag, "tag"), (self.botao_cota, "cota")):
            b.setCheckable(True)
            b.toggled.connect(lambda m, f=f: self.escolher_ferramenta(f if m else None))
            ferr.addWidget(b)
        self.botao_apagar.clicked.connect(self.apagar)
        ferr.addWidget(self.botao_apagar)
        col.addLayout(ferr)

        form2 = QFormLayout()
        self.titulo = QLineEdit()
        self.titulo.setObjectName("tituloBim")
        self.titulo.setPlaceholderText("DETALHE 3D - …")
        self.subtitulo = QLineEdit()
        self.subtitulo.setObjectName("subtituloBim")
        self.descricao = QPlainTextEdit()
        self.descricao.setObjectName("descricaoBim")
        self.descricao.setMaximumHeight(72)
        form2.addRow("Título", self.titulo)
        form2.addRow("Subtítulo", self.subtitulo)
        form2.addRow("Descrição", self.descricao)
        col.addLayout(form2)
        acoes = QHBoxLayout()
        self.botao_salvar = QPushButton("Salvar no modelo")
        self.botao_salvar.setObjectName("salvarDetalheBim")
        self.botao_salvar.setToolTip("Guarda o detalhe no projeto; na prancha ele está em Detalhes típicos › "
                                     + d3.CATEGORIA_BIM)
        self.botao_salvar.clicked.connect(self.salvar)
        acoes.addWidget(self.botao_salvar)
        col.addLayout(acoes)
        self.mensagem = QLabel("")
        self.mensagem.setWordWrap(True)
        col.addWidget(self.mensagem)
        col.addStretch(1)
        self._ferramentas_ligadas()
        self._criar_atalhos()

    # --- atalhos (só ligam com a vista travada e algo a fazer, para não disputar a tecla com as marcações) -----------
    def _criar_atalhos(self) -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QKeySequence, QShortcut
        dono = getattr(self.janela, "vista", None) or self
        self.atalhos = {}
        for nome, tecla, acao in (("apagar", QKeySequence(Qt.Key.Key_Delete), self.apagar),
                                  ("desfazer", QKeySequence(QKeySequence.StandardKey.Undo), self.desfazer),
                                  ("soltar", QKeySequence(Qt.Key.Key_Escape), lambda: self.escolher(None))):
            a = QShortcut(tecla, dono)
            a.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            a.activated.connect(acao)
            a.setEnabled(False)
            self.atalhos[nome] = a

    def _ligar_atalhos(self) -> None:
        if not hasattr(self, "atalhos"):
            return
        c = self.camada
        escolha = self.travada and self.ferramenta is None and c is not None and c.escolha is not None
        self.atalhos["apagar"].setEnabled(escolha)
        self.atalhos["soltar"].setEnabled(escolha)
        self.atalhos["desfazer"].setEnabled(self.travada and bool(self.historico))

    def _guardar(self) -> None:
        """O estado antes de uma mudança, para o Ctrl+Z."""
        self.historico.append((list(self.tags), list(self.cotas)))
        del self.historico[:-50]
        self._ligar_atalhos()

    def desfazer(self) -> bool:
        if not self.historico:
            return False
        self.tags, self.cotas = (list(x) for x in self.historico.pop())
        self.tags, _ = self._tags_vivas()              # o modelo pode ter mudado depois: a descrição é a de agora
        self.escolher(None)
        self._aviso("Desfeito")
        return True

    def escolher(self, escolha: tuple | None) -> None:
        """Escolhe ("tag" | "cota", índice) ou solta (None): a escolhida fica azul, com os grips."""
        c = self.garantir_camada()
        if c is not None:
            c.escolha = escolha
        self._ligar_atalhos()
        self._redesenhar()

    # --- estado ---------------------------------------------------------------------------------------------------
    def escala_atual(self) -> int:
        return int(self.escala.currentData())

    def altura_mm(self) -> float:
        return float(self.altura.value())

    def cores_do_fundo(self):
        return FUNDOS[max(0, self.fundo.currentIndex())][1]

    def _r(self):
        return self.janela.vista.renderer

    def garantir_camada(self):
        if self.camada is None and hasattr(self._r(), "ren"):
            from estructo_ui.vista3d.anotacoes_bim import CamadaAnotacoesBIM
            self.camada = CamadaAnotacoesBIM(self._r())
            self.janela.camada_bim = self.camada
        if self.camada is not None:
            self.camada.escala = self.escala_atual()
            self.camada.altura_mm = self.altura_mm()
        return self.camada

    def _tags_vivas(self) -> tuple[list, bool]:
        from estructo.desenho import tag_inteligente as ti
        try:
            return ti.tags_3d_vivas(getattr(self.janela, "edificio", None), self.tags)
        except Exception:  # noqa: BLE001 (as tags ficam com o último texto)
            return self.tags, False

    def atualizar_tags_vivas(self) -> bool:
        """O modelo mudou (comando, desfazer): as tags vivas recebem a descrição atual do elemento."""
        self.tags, mudou = self._tags_vivas()
        if mudou:
            self._redesenhar()
        return mudou

    def _redesenhar(self) -> None:
        c = self.garantir_camada()
        if c is not None:
            c.definir(self.tags if self.janela.detalhe_bim() else [],
                      self.cotas if self.janela.detalhe_bim() else [])
        self.janela.vista.desenhar()

    def _fundo_mudou(self, _i=None) -> None:
        r = self._r()
        if hasattr(r, "fundo_bim"):
            r.fundo_bim = self.cores_do_fundo()
            r._aplicar_fundo()
        self.janela.vista.desenhar()

    def _sombra_mudou(self, ligada: bool) -> None:
        self.janela.sombra_bim = bool(ligada)
        if self.janela.detalhe_bim():
            self.janela.atualizar_sombra_bim()

    def estilo_ligado(self, ligado: bool) -> None:
        """A janela ligou ou desligou o Detalhe BIM: o fundo escolhido e as anotações acompanham."""
        if ligado:
            self._fundo_mudou()
        elif self.travada:
            self.botao_travar.setChecked(False)
        self._redesenhar()

    # --- travar ---------------------------------------------------------------------------------------------------
    def travar(self, travada: bool) -> None:
        if travada and not self.janela.detalhe_bim():
            self.janela.definir_detalhe_bim(True)
        self.travada = bool(travada)
        if self.botao_travar.isChecked() != self.travada:
            self.botao_travar.blockSignals(True)
            self.botao_travar.setChecked(self.travada)
            self.botao_travar.blockSignals(False)
        self.botao_travar.setText("Destravar vista" if self.travada else "Travar vista")
        for chave in BOTOES_DA_CAMERA:
            if chave in self.janela.botoes:
                self.janela.botoes[chave].setEnabled(not self.travada)
        self._ligar_observadores(self.travada)
        if getattr(self.janela.vista, "cubo_vistas", None) is not None:
            self.janela.vista.cubo_vistas.travado = self.travada
        if not self.travada:
            self.escolher_ferramenta(None)
        self._ferramentas_ligadas()
        if not self.travada and self.camada is not None:
            self.camada.escolha = None
        elif hasattr(self.janela.vista, "desselecionar_marcacao"):
            self.janela.vista.desselecionar_marcacao()     # Delete/Esc/Ctrl+Z passam a ser do Detalhe BIM
        self._ligar_atalhos()
        self._aviso("Vista travada: insira tags e cotas" if self.travada else "")

    def _ferramentas_ligadas(self) -> None:
        for b in (self.botao_tag, self.botao_cota):
            b.setEnabled(self.travada)

    def _ligar_observadores(self, ligar: bool) -> None:
        it = self.janela.vista.interator
        if it is None:
            return
        estilo = it.GetInteractorStyle()
        for tag in self._observadores:
            estilo.RemoveObserver(tag)
        self._observadores = []
        if not ligar:
            return
        tags = {}

        def tratar(obj, ev):
            x, y = it.GetEventPosition()
            if ev == "LeftButtonPressEvent":
                self.apertou(x, y)
            elif ev == "MouseMoveEvent":
                self.moveu(x, y)
            elif ev == "LeftButtonReleaseEvent":
                self.soltou()
            obj.GetCommand(tags[ev]).SetAbortFlag(1)      # a câmera fica parada
        for ev in EVENTOS_DA_CAMERA:
            tags[ev] = estilo.AddObserver(ev, tratar, 20.0)
        self._observadores = list(tags.values())

    # --- ferramentas ----------------------------------------------------------------------------------------------
    def escolher_ferramenta(self, f: str | None) -> None:
        self.ferramenta = f
        self._pontos = []
        self._sem_previa()
        for b, nome in ((self.botao_tag, "tag"), (self.botao_cota, "cota")):
            if b.isChecked() != (f == nome):
                b.blockSignals(True)
                b.setChecked(f == nome)
                b.blockSignals(False)
        if f is not None and self.camada is not None and self.camada.escolha is not None:
            self.camada.escolha = None
            self._redesenhar()
        self._ligar_atalhos()
        self._aviso({"tag": "Tag: clique na peça", "cota": "Cota: clique no início"}.get(f, ""))

    def _ponto(self, x: float, y: float) -> tuple:
        """O ponto 3D do pixel: na face sob o cursor; no vazio, no plano do foco da câmera."""
        r = self._r()
        achado = r.ponto_na_superficie(int(round(x)), int(round(y))) if hasattr(r, "ponto_na_superficie") else None
        if achado is not None:
            return tuple(float(c) for c in achado[0])
        self.garantir_camada()
        return self.camada.ponto_no_plano(x, y, tuple(r.ren.GetActiveCamera().GetFocalPoint()))

    def apertou(self, x: float, y: float) -> None:
        if self.ferramenta == "tag":
            self._clique_tag(x, y)
        elif self.ferramenta == "cota":
            self._clique_cota(x, y)
        else:
            c = self.garantir_camada()
            if c is None:
                return
            grip = c.grip_em(x, y) if c.escolha is not None else None
            if grip is not None:                          # grip da escolhida
                self._arrasto = (*c.escolha, grip)
            elif (i := c.chamada_em(x, y)) is not None:   # texto da tag: escolhe e arrasta o texto
                self.escolher(("tag", i))
                self._arrasto = ("tag", i, "texto")
            elif (k := c.cota_em(x, y)) is not None:      # linha da cota: escolhe e arrasta a linha
                self.escolher(("cota", k))
                self._arrasto = ("cota", k, "linha")
            else:
                self._arrasto = None
                self.escolher(None)
            self._antes_do_arrasto = (list(self.tags), list(self.cotas)) if self._arrasto else None

    def moveu(self, x: float, y: float) -> None:
        if self.ferramenta == "tag" and self._pontos:
            self.previa_da_tag(x, y)
            return
        if self._arrasto is None:
            return
        tipo, i, grip = self._arrasto
        if tipo == "tag" and i < len(self.tags):
            t = self.tags[i]
            if grip == "ponta":                           # pousa na face sob o cursor (ou no plano da ponta)
                self.tags[i] = replace(t, ancora=self._ponto_arrastado(x, y, t.ancora))
            else:
                self.tags[i] = replace(t, posicao=self.camada.ponto_no_plano(x, y, t.posicao or t.ancora))
        elif tipo == "cota" and i < len(self.cotas):
            c = self.cotas[i]
            meio = tuple((c.linha[0][k] + c.linha[1][k]) / 2 for k in range(3))
            if grip == "linha":
                nova = an.cota_manual(c.a, c.b, self.camada.ponto_no_plano(x, y, meio))
            else:
                a, b = (self._ponto_arrastado(x, y, c.a), c.b) if grip == "a" else (c.a, self._ponto_arrastado(x, y, c.b))
                nova = an.cota_manual(a, b, meio)         # a linha continua passando pelo mesmo lugar
            if nova is not None:
                self.cotas[i] = replace(nova, peca=c.peca)
        self._redesenhar()

    def soltou(self) -> None:
        if self._arrasto is not None and self._antes_do_arrasto is not None and \
                self._antes_do_arrasto != (self.tags, self.cotas):
            self.historico.append(self._antes_do_arrasto)
            del self.historico[:-50]
        self._arrasto = self._antes_do_arrasto = None
        self._ligar_atalhos()

    def _ponto_arrastado(self, x: float, y: float, referencia) -> tuple:
        """Grip de ponto da peça: na face sob o cursor; no vazio, no plano da tela que passa pelo ponto de antes."""
        r = self._r()
        achado = r.ponto_na_superficie(int(round(x)), int(round(y))) if hasattr(r, "ponto_na_superficie") else None
        if achado is not None:
            return tuple(float(c) for c in achado[0])
        return self.camada.ponto_no_plano(x, y, tuple(referencia))

    def _clique_tag(self, x: float, y: float) -> None:
        if not self._pontos:
            r = self._r()
            ident = r.escolher(int(round(x)), int(round(y))) if hasattr(r, "escolher") else None
            sugestao = self.janela.texto_da_tag(ident or "") if ident else None
            ancora = self.janela.ancora_da_tag(ident) if ident else None
            self._pontos = [(ident or "", ancora or self._ponto(x, y), sugestao or "")]
            self._aviso("Tag: clique onde vai o texto")
            return
        self.inserir_tag(self._pontos[0], x, y)

    def previa_da_tag(self, x: float, y: float) -> None:
        """20/12/2026 (Eng. Rodrigo: «todas as linhas de chamada e tags»): depois do clique na peça, a tag como vai
        ficar (o texto sugerido, ou «TEXTO» quando a janela ainda vai pedir), com o texto preso ao cursor."""
        c = self.garantir_camada()
        if c is None:
            return
        _ident, ancora, sugestao = self._pontos[0]
        c.previa = an.Chamada3D(sugestao or "TEXTO", tuple(ancora), posicao=c.ponto_no_plano(x, y, tuple(ancora)))
        c.atualizar()
        self.janela.vista.desenhar()

    def _sem_previa(self) -> None:
        if self.camada is not None and self.camada.previa is not None:
            self.camada.previa = None
            self.camada.atualizar()

    def inserir_tag(self, alvo, x: float, y: float, texto: str | None = None):
        """`alvo` = (id da peça, âncora 3D, texto sugerido)."""
        ident, ancora, sugestao = alvo
        self.escolher_ferramenta(None)                   # comando concluído volta ao Selecionar
        texto = texto if texto is not None else self.janela.pedir_texto(sugestao)
        if not texto:
            return None
        self.garantir_camada()
        # tag viva (fila CD, 05/12/2026): com a descrição sugerida, a tag acompanha o elemento; texto livre fica fixo
        vinculo = self.janela.vinculo_da_tag(ident) if ident and sugestao and texto.split() == sugestao.split() \
            else ""
        t = an.Chamada3D(texto, tuple(ancora), ident, None, self.camada.ponto_no_plano(x, y, tuple(ancora)),
                         vinculo=vinculo)
        self._guardar()
        self.tags.append(t)
        self._redesenhar()
        self._aviso(f"Tag «{texto}» inserida")
        return t

    def _clique_cota(self, x: float, y: float) -> None:
        self._pontos.append(self._ponto(x, y))
        if len(self._pontos) < 3:
            self._aviso("Cota: clique no fim" if len(self._pontos) == 1 else "Cota: clique por onde passa a linha")
            return
        self.inserir_cota(*self._pontos)

    def inserir_cota(self, a, b, p):
        self.escolher_ferramenta(None)
        c = an.cota_manual(a, b, p)
        if c is None:
            return None
        self._guardar()
        self.cotas.append(c)
        self._redesenhar()
        self._aviso(f"Cota {c.texto} inserida")
        return c

    def apagar(self) -> None:
        """Apaga a tag ou a cota escolhida; sem escolha, a última cota."""
        c = self.camada
        escolha = c.escolha if c is not None else None
        if escolha is not None and escolha[1] < len(self.tags if escolha[0] == "tag" else self.cotas):
            self._guardar()
            del (self.tags if escolha[0] == "tag" else self.cotas)[escolha[1]]
        elif self.cotas:
            self._guardar()
            self.cotas.pop()
        self.escolher(None)

    # --- salvar e reabrir -----------------------------------------------------------------------------------------
    def estado(self) -> dict:
        cam = self._r().camera() if hasattr(self._r(), "camera") else None
        return {"camera": asdict(cam) if cam is not None else None, "escala": self.escala_atual(),
                "altura_texto_mm": self.altura_mm(), "fundo": self.fundo.currentText(),
                "sombra": self.sombra.isChecked(), "titulo": self.titulo.text().strip(),
                "subtitulo": self.subtitulo.text().strip(), "descricao": self.descricao.toPlainText().strip(),
                "tags": [asdict(t) for t in self.tags], "cotas": [asdict(c) for c in self.cotas],
                "contexto": self.janela.contexto, "origem": getattr(self.janela, "documento_origem", None),
                "janela": self.janela.estado_da_janela()}

    def restaurar(self, estado: dict, salvo_id: str | None = None, alvo: str | None = None) -> None:
        """Reabre um detalhe salvo (ou enviado à prancha) para editar: estilo, corte e visibilidade, câmera, textos,
        tags e cotas (a vista volta travada). `alvo`: o documento da folha que o envio refaz no lugar (05/12/2026)."""
        from estructo.cena3d import Camera
        self.salvo_id = salvo_id
        if hasattr(self.janela, "definir_alvo_prancha"):
            self.janela.definir_alvo_prancha(alvo, salvo=salvo_id is not None)
        self.janela.definir_detalhe_bim(True)
        self.janela.aplicar_estado_da_janela(estado.get("janela") or {})
        self.escala.setCurrentIndex(max(0, self.escala.findData(int(estado.get("escala", ESCALA_PADRAO)))))
        self.altura.setValue(float(estado.get("altura_texto_mm", ALTURA_TEXTO_PADRAO_MM)))
        self.fundo.setCurrentIndex(max(0, self.fundo.findText(estado.get("fundo", "Branco"))))
        self.sombra.setChecked(bool(estado.get("sombra", True)))
        self.titulo.setText(estado.get("titulo", ""))
        self.subtitulo.setText(estado.get("subtitulo", ""))
        self.descricao.setPlainText(estado.get("descricao", ""))
        self.tags = [an.Chamada3D(**{k: tuple(v) if isinstance(v, list) else v for k, v in t.items()})
                     for t in estado.get("tags", [])]
        self.cotas = [an.Cota3D(**{k: tuple(v) if isinstance(v, list) else v for k, v in c.items()})
                      for c in estado.get("cotas", [])]
        self.tags, _ = self._tags_vivas()                  # reabre com a descrição atual dos elementos
        self.historico = []
        if self.camada is not None:
            self.camada.escolha = None
        cam = estado.get("camera")
        if cam and hasattr(self._r(), "definir_camera"):
            self._r().definir_camera(Camera(**{k: tuple(v) if isinstance(v, list) else v for k, v in cam.items()}))
        self.botao_travar.setChecked(True)
        self._redesenhar()

    def documento(self):
        """O documento do detalhe (imagem 3D a 300 dpi ou mais, anotações vetoriais) com o estado para reeditar."""
        from estructo_ui.vista3d import estilo_bim as eb
        self.garantir_camada()
        img, largura_m, anotacoes = eb.imagem_alta(self.janela.vista, self.camada, escala=self.escala_atual())
        nome = self.titulo.text().strip() or self.janela.windowTitle().split(" • ")[-1]
        return d3.documento_do_detalhe(eb.jpeg(img), img.width(), img.height(), largura_m, nome,
                                       self.escala_atual(), anotacoes, self.subtitulo.text(),
                                       self.descricao.toPlainText(), self.altura_mm(),
                                       titulo=self.titulo.text().strip() or None, estado=self.estado())

    def salvar(self):
        """Guarda no modelo pelo gancho da janela (`salvar_detalhe_bim(doc, substituir)` → aviso)."""
        if self.janela.salvar_detalhe_bim is None:
            self._aviso("Salvar no modelo: abra esta vista pelo projeto (modelador ou editor do detalhe).")
            return None
        doc = self.documento()
        try:
            aviso = self.janela.salvar_detalhe_bim(doc, self.salvo_id)
        except ValueError as erro:
            aviso = f"Salvar no modelo: {erro}"
            doc = None
        else:
            self.salvo_id = doc.id if self.salvo_id is None else self.salvo_id
        self._aviso(aviso)
        return doc

    def _aviso(self, texto: str) -> None:
        self.mensagem.setText(texto)
        if texto:
            self.janela.aviso(texto)
