"""Estilo das perspectivas (G.10; pedido do Eng. Rodrigo de 26/11/2026 23h22 Cuiabá: «opções de cor e de realismo,
com sombras, simulação de ambient occlusion, luz do sol, textura realista de concreto»).

Documentação › Folhas › Estilo das perspectivas. Grava `estilo_perspectiva` nos critérios de pranchas (OK numa
alteração só, Ctrl+Z). Os dois pontos de partida («Esquemático», o da prancha 001 do escritório, e «Realista») enchem
os campos; cada campo se ajusta depois. A prévia renderiza o edifício pela quina frontal esquerda com o estilo da tela.
"""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from estructo import perspectiva as pv
from estructo.modelo import Projeto
from estructo.modelo.pranchas import validar_criterios_pranchas
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

LADO_PREVIA = 360            # px da prévia (altura)


class BotaoCor(QPushButton):
    """Botão que mostra a cor e abre o seletor; `cor` em #RRGGBB."""

    def __init__(self, cor: str, mudou, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self._mudou = mudou
        self.setFixedWidth(64)
        self.definir(cor)
        self.clicked.connect(self._escolher)

    def definir(self, cor: str) -> None:
        self.cor = cor.upper()
        self.setText(self.cor)
        claro = QColor(self.cor).lightness() > 140
        self.setStyleSheet(f"background:{self.cor}; color:{'#000' if claro else '#FFF'};")

    def _escolher(self) -> None:
        c = QColorDialog.getColor(QColor(self.cor), self, "Cor")
        if c.isValid():
            self.definir(c.name())
            self._mudou()


class JanelaEstiloPerspectiva(QDialog):
    def __init__(self, projeto: Projeto, pai: QWidget | None = None, edificio=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaEstiloPerspectiva")
        self.setWindowTitle("Estilo das perspectivas")
        self._original = projeto.criterios_pranchas
        self.edificio = edificio if edificio is not None else (projeto.edificios[0] if projeto.edificios else None)
        estilo = pv.EstiloPerspectiva.de_dict(self._original.estilo_perspectiva or
                                              pv.EstiloPerspectiva().para_dict())
        self._estilo_original = estilo         # sem estilo nos critérios: o padrão (não conta como alteração)
        linha = QHBoxLayout(self)
        coluna = QVBoxLayout()
        linha.addLayout(coluna)
        aviso = QLabel("Vale para a folha «Perspectivas» gerada pelo «Gerar detalhamento». Trimble: a aparência da vista "
                       "3D da tela (luz, concreto e arestas do Trimble Connect). Esquemático: cores chapadas "
                       "como a prancha 001 do escritório. Realista: luz do sol com sombras, oclusão de ambiente e "
                       "textura de concreto.")
        aviso.setWordWrap(True)
        pintar(aviso, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(aviso)
        topo = QFormLayout()
        self.estilo = QComboBox()
        self.estilo.setObjectName("estiloPerspectiva")
        self.estilo.addItems(pv.ESTILOS)
        self.estilo.setCurrentText(estilo.estilo)
        topo.addRow("Estilo", self.estilo)
        self.partir = QPushButton("Valores padrão do estilo")
        self.partir.setObjectName("padraoDoEstilo")
        self.partir.setToolTip("Troca cores, sol e acabamento pelos do estilo escolhido")
        self.partir.clicked.connect(lambda: self._carregar(pv.estilo_pre_definido(self.estilo.currentText()),
                                                         chamadas=False))
        topo.addRow("", self.partir)
        # Ray tracing (08/12/2026): o preset do render físico e as amostras por pixel
        from estructo.render import raytracing as rt
        self.preset_raytracing = QComboBox()
        self.preset_raytracing.setObjectName("presetRaytracing")
        for nome in pv.PRESETS_RAYTRACING:
            self.preset_raytracing.addItem(rt.PRESETS[nome].rotulo, nome)
        self.preset_raytracing.setCurrentIndex(max(0, self.preset_raytracing.findData(estilo.preset_raytracing)))
        self.preset_raytracing.currentIndexChanged.connect(self._atualizar)
        topo.addRow("Preset do ray tracing", self.preset_raytracing)
        self.amostras_raytracing = QSpinBox()
        self.amostras_raytracing.setRange(8, 4096)
        self.amostras_raytracing.setSingleStep(32)
        self.amostras_raytracing.setValue(estilo.amostras_raytracing)
        self.amostras_raytracing.setToolTip("Mais amostras: menos granulado e render mais lento")
        self.amostras_raytracing.valueChanged.connect(self._atualizar)
        topo.addRow("Amostras por pixel", self.amostras_raytracing)
        # a montagem da folha como a entrega 001 do escritório (08/12/2026)
        self.titulos_numerados = QCheckBox("Título em cada perspectiva («PERSPECTIVA DA ESTRUTURA n»)")
        self.bloco_viewer = QCheckBox("Bloco do Viewer 3D (QR code, instruções e nota)")
        self.nota = QCheckBox("Nota de perspectiva ilustrativa (folha antiga)")
        for caixa, valor in ((self.titulos_numerados, estilo.titulos_numerados),
                             (self.bloco_viewer, estilo.bloco_viewer), (self.nota, estilo.nota)):
            caixa.setChecked(valor)
            caixa.toggled.connect(self._atualizar)
            topo.addRow("", caixa)
        coluna.addLayout(topo)
        cores = QGroupBox("Cores")
        grade = QGridLayout(cores)
        self.cores: dict[str, BotaoCor] = {}
        for k, g in enumerate(pv.GRUPOS):
            b = BotaoCor(estilo.cores[g], self._atualizar)
            b.setObjectName(f"cor_{g}")
            self.cores[g] = b
            grade.addWidget(QLabel(g), k // 2, 2 * (k % 2))
            grade.addWidget(b, k // 2, 2 * (k % 2) + 1)
        n = (len(pv.GRUPOS) + 1) // 2
        self.lateral_clara = BotaoCor(estilo.lateral_clara, self._atualizar)
        self.lateral_escura = BotaoCor(estilo.lateral_escura, self._atualizar)
        self.cor_aresta = BotaoCor(estilo.cor_aresta, self._atualizar)
        self.fundo = BotaoCor(estilo.fundo, self._atualizar)
        for k, (rotulo, b) in enumerate((("Lateral clara (esquemático)", self.lateral_clara),
                                         ("Lateral escura (esquemático)", self.lateral_escura),
                                         ("Arestas", self.cor_aresta), ("Fundo", self.fundo))):
            grade.addWidget(QLabel(rotulo), n + k // 2, 2 * (k % 2))
            grade.addWidget(b, n + k // 2, 2 * (k % 2) + 1)
        coluna.addWidget(cores)
        luz = QGroupBox("Luz e acabamento")
        form = QFormLayout(luz)
        self.arestas = QCheckBox("Desenhar as arestas")
        self.sombras = QCheckBox("Sombras do sol (realista)")
        self.oclusao = QCheckBox("Oclusão de ambiente (realista)")
        self.sol_na_vista = QCheckBox("Sol acompanha a vista (as quatro quinas iluminadas igual)")
        self.azimute = QDoubleSpinBox()
        self.azimute.setRange(0.0, 359.0)
        self.azimute.setSuffix("°")
        self.altura = QDoubleSpinBox()
        self.altura.setRange(5.0, 90.0)
        self.altura.setSuffix("°")
        self.textura = QComboBox()
        self.textura.addItems(pv.TEXTURAS)
        self.dpi = QSpinBox()
        self.dpi.setRange(72, 600)
        self.dpi.setSuffix(" dpi")
        for nome, w in (("arestas", self.arestas), ("sombras", self.sombras), ("oclusao", self.oclusao),
                        ("solNaVista", self.sol_na_vista), ("azimuteSol", self.azimute), ("alturaSol", self.altura),
                        ("texturaConcreto", self.textura), ("resolucao", self.dpi)):
            w.setObjectName(nome)
        form.addRow(self.arestas)
        form.addRow(self.sombras)
        form.addRow(self.oclusao)
        form.addRow(self.sol_na_vista)
        form.addRow("Azimute do sol", self.azimute)
        form.addRow("Altura do sol", self.altura)
        form.addRow("Textura do concreto (realista)", self.textura)
        form.addRow("Resolução na folha", self.dpi)
        coluna.addWidget(luz)
        # G.10b1 (28/11/2026): as chamadas automáticas das quinas, com o nome da rua de cada lado do edifício
        grupo_ch = QGroupBox("Chamadas")
        form_ch = QFormLayout(grupo_ch)
        self.chamadas = QCheckBox("Chamadas automáticas (fachadas, reservatório, contenções, escadas)")
        self.chamadas.setObjectName("chamadasAutomaticas")
        form_ch.addRow(self.chamadas)
        self.fachadas: dict[str, QLineEdit] = {}
        for lado in pv.LADOS_DO_EDIFICIO:
            campo = QLineEdit()
            campo.setObjectName("fachada_" + lado.replace(" ", "_"))
            campo.setPlaceholderText("nome da rua (opcional)")
            campo.setToolTip(f"Sai como «FACHADA {lado.upper()} (NOME)». O lado frontal é o de y mínimo da planta.")
            self.fachadas[lado] = campo
            form_ch.addRow(f"Fachada {lado.lower()}", campo)
        self.altura_chamada = QDoubleSpinBox()
        self.altura_chamada.setObjectName("alturaChamada")
        self.altura_chamada.setRange(1.0, 5.0)
        self.altura_chamada.setSingleStep(0.5)
        self.altura_chamada.setSuffix(" mm")
        form_ch.addRow("Altura do texto", self.altura_chamada)
        coluna.addWidget(grupo_ch)
        # G.10b2: a perspectiva isolada de um pavimento, no alto à direita da folha
        self.pavimento_isolado = QComboBox()
        self.pavimento_isolado.setObjectName("pavimentoIsolado")
        self.pavimento_isolado.addItems(["Automático", "Nenhum"] + [p.nome for p in (
            getattr(self.edificio, "pavimentos", []) or []) if p.nome not in ("Automático", "Nenhum")])
        self.pavimento_isolado.setToolTip("Automático: o pavimento de maior área de laje que não é o tipo nem a "
                                          "fundação. Sai com título e escala usual no alto à direita da folha.")
        form_ch.addRow("Perspectiva isolada do pavimento", self.pavimento_isolado)
        # G.10b3: detalhes ampliados (contenções, escadas, reservatório) em moldura tracejada
        self.detalhes_ampliados = QSpinBox()
        self.detalhes_ampliados.setObjectName("detalhesAmpliados")
        self.detalhes_ampliados.setRange(0, 4)
        self.detalhes_ampliados.setToolTip("Quantos detalhes ampliados a folha leva (0 = nenhum): a região da "
                                           "contenção, da escada ou do reservatório marcada em tracejado numa "
                                           "perspectiva geral e mostrada sozinha, ampliada, numa moldura tracejada.")
        form_ch.addRow("Detalhes ampliados", self.detalhes_ampliados)
        # G.10b4: o link do modelo 3D (QR code e instruções acima da NOTA)
        self.link_modelo = QLineEdit()
        self.link_modelo.setObjectName("linkModelo3d")
        self.link_modelo.setPlaceholderText("https://... (opcional: sem link, sem QR code)")
        self.link_modelo.setToolTip("Endereço do modelo 3D (Trimble Connect ou outro visualizador web). Com ele, a "
                                    "folha leva o QR code e as instruções acima da NOTA.")
        form_ch.addRow("Link do modelo 3D", self.link_modelo)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        lado = QVBoxLayout()
        self.previa = QLabel("Prévia")
        self.previa.setObjectName("previaPerspectiva")
        self.previa.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.previa.setMinimumSize(LADO_PREVIA * 3 // 4, LADO_PREVIA)
        pintar(self.previa, lambda: f"border:1px solid {CORES.borda};")
        lado.addWidget(self.previa, 1)
        self.botao_previa = QPushButton("Atualizar prévia")
        self.botao_previa.setObjectName("atualizarPrevia")
        self.botao_previa.clicked.connect(self.atualizar_previa)
        self.botao_previa.setEnabled(self.edificio is not None)
        lado.addWidget(self.botao_previa)
        linha.addLayout(lado)
        self._carregar(estilo)
        self.estilo.currentIndexChanged.connect(lambda *_: self._atualizar())
        for w in (self.arestas, self.sombras, self.oclusao, self.sol_na_vista):
            w.toggled.connect(lambda *_: self._atualizar())
        for w in (self.azimute, self.altura, self.dpi):
            w.valueChanged.connect(lambda *_: self._atualizar())
        self.textura.currentIndexChanged.connect(lambda *_: self._atualizar())
        self.chamadas.toggled.connect(lambda *_: self._atualizar())
        self.altura_chamada.valueChanged.connect(lambda *_: self._atualizar())
        self.pavimento_isolado.currentIndexChanged.connect(lambda *_: self._atualizar())
        self.detalhes_ampliados.valueChanged.connect(lambda *_: self._atualizar())
        self.link_modelo.textChanged.connect(lambda *_: self._atualizar())
        for campo in self.fachadas.values():
            campo.textChanged.connect(lambda *_: self._atualizar())

    def _carregar(self, e: pv.EstiloPerspectiva, chamadas: bool = True) -> None:
        self._carregando = True
        self.estilo.setCurrentText(e.estilo)
        for g, b in self.cores.items():
            b.definir(e.cores[g])
        self.lateral_clara.definir(e.lateral_clara)
        self.lateral_escura.definir(e.lateral_escura)
        self.cor_aresta.definir(e.cor_aresta)
        self.fundo.definir(e.fundo)
        self.arestas.setChecked(e.arestas)
        self.sombras.setChecked(e.sombras)
        self.oclusao.setChecked(e.oclusao)
        self.sol_na_vista.setChecked(e.sol_na_vista)
        self.azimute.setValue(e.sol_azimute)
        self.altura.setValue(e.sol_altura)
        self.textura.setCurrentText(e.textura)
        self.dpi.setValue(e.dpi)
        self.preset_raytracing.setCurrentIndex(max(0, self.preset_raytracing.findData(e.preset_raytracing)))
        self.amostras_raytracing.setValue(e.amostras_raytracing)
        if chamadas:                 # os valores padrão do estilo não apagam os nomes das ruas
            self.chamadas.setChecked(e.chamadas)
            self.altura_chamada.setValue(e.altura_chamada)
            for lado, campo in self.fachadas.items():
                campo.setText(e.fachadas.get(lado, ""))
            if self.pavimento_isolado.findText(e.pavimento_isolado) < 0:
                self.pavimento_isolado.addItem(e.pavimento_isolado)
            self.pavimento_isolado.setCurrentText(e.pavimento_isolado)
            self.detalhes_ampliados.setValue(e.detalhes_ampliados)
            self.link_modelo.setText(e.link_modelo)
            self.titulos_numerados.setChecked(e.titulos_numerados)
            self.bloco_viewer.setChecked(e.bloco_viewer)
            self.nota.setChecked(e.nota)
        self._carregando = False
        self._atualizar()

    def estilo_atual(self) -> pv.EstiloPerspectiva:
        # o que a janela não mostra (a ordem das quinas) fica como estava
        return replace(self._estilo_original,
            estilo=self.estilo.currentText(), cores={g: b.cor for g, b in self.cores.items()},
            lateral_clara=self.lateral_clara.cor, lateral_escura=self.lateral_escura.cor,
            arestas=self.arestas.isChecked(), cor_aresta=self.cor_aresta.cor,
            sol_azimute=float(self.azimute.value()), sol_altura=float(self.altura.value()),
            sol_na_vista=self.sol_na_vista.isChecked(), sombras=self.sombras.isChecked(),
            oclusao=self.oclusao.isChecked(), textura=self.textura.currentText(), fundo=self.fundo.cor,
            dpi=int(self.dpi.value()), chamadas=self.chamadas.isChecked(),
            fachadas={k: c.text().strip() for k, c in self.fachadas.items() if c.text().strip()},
            altura_chamada=float(self.altura_chamada.value()),
            pavimento_isolado=self.pavimento_isolado.currentText(),
            detalhes_ampliados=int(self.detalhes_ampliados.value()),
            link_modelo=self.link_modelo.text().strip(),
            preset_raytracing=self.preset_raytracing.currentData(),
            amostras_raytracing=int(self.amostras_raytracing.value()),
            titulos_numerados=self.titulos_numerados.isChecked(), bloco_viewer=self.bloco_viewer.isChecked(),
            nota=self.nota.isChecked())

    def criterios(self):
        return replace(self._original, estilo_perspectiva=self.estilo_atual().para_dict())

    def alterado(self) -> bool:
        return self.estilo_atual() != self._estilo_original

    def _atualizar(self) -> None:
        if getattr(self, "_carregando", False):
            return
        realista = self.estilo.currentText() == "Realista"
        trimble = self.estilo.currentText() == "Trimble"
        raytracing = self.estilo.currentText() == "Ray tracing"
        self.preset_raytracing.setEnabled(raytracing)
        self.amostras_raytracing.setEnabled(raytracing)
        for w in (self.sombras, self.oclusao, self.textura, self.azimute, self.altura, self.sol_na_vista):
            w.setEnabled(realista)
        for b in (self.lateral_clara, self.lateral_escura):
            b.setEnabled(not realista and not trimble)
        for b in (*self.cores.values(), self.cor_aresta):      # Trimble: as cores e as arestas da vista 3D da tela
            b.setEnabled(not trimble and not raytracing)       # ray tracing: as do preset
        self.lateral_clara.setEnabled(not realista and not trimble and not raytracing)
        self.lateral_escura.setEnabled(not realista and not trimble and not raytracing)
        for w in (*self.fachadas.values(), self.altura_chamada):
            w.setEnabled(self.chamadas.isChecked())
        erros = validar_criterios_pranchas(self.criterios())
        alterado = self.alterado()
        self.barra.botao_aplicar.setEnabled(alterado and not erros)
        self.barra.motivo.setText(erros[0][1].capitalize() if erros else "" if alterado else "Nada alterado")

    def atualizar_previa(self) -> bool:
        """Renderiza a quina frontal esquerda com o estilo da tela; False sem edifício ou sem renderizador."""
        funcao = pv.renderizador()
        if funcao is None or self.edificio is None:
            self.previa.setText("Prévia indisponível (sem renderizador 3D)")
            return False
        prismas = pv.prismas_da_perspectiva(self.edificio)
        if not prismas:
            self.previa.setText("O edifício não tem elementos")
            return False
        e = self.estilo_atual()
        e = replace(e, dpi=96, amostras_raytracing=min(32, e.amostras_raytracing))   # prévia rápida
        ext = pv.extensao_projetada(pv.vertices_dos_prismas(prismas), "Frontal esquerda")
        altura = LADO_PREVIA
        largura = max(1, int(altura * (ext[2] - ext[0]) / max(ext[3] - ext[1], 1e-9)))
        dados = funcao(prismas, "Frontal esquerda", e, largura, altura, pv.ELEVACAO_ISOMETRICA, ext)
        img = QPixmap()
        img.loadFromData(dados, "PNG")
        self.previa.setPixmap(img)
        return True
