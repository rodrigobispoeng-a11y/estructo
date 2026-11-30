"""Estilos de visualização do 3D (I.6c e I.6d, pedidos VIS-06 e VIS-07 de 09/11/2026).

Aba **Elementos**:
- por tipo (pilar, viga, laje): cor e transparência que valem para todo o modelo, inclusive para os elementos lançados
  depois; a linha "Todos os tipos" copia a mesma cor e a mesma transparência para os três;
- elementos selecionados na vista que abriu a janela: cor e transparência próprias, aplicadas na hora e só nessa
  vista (como o botão Cor e o Transparência da barra, D-27).

Aba **Seção cortada**: cor de preenchimento, hachura, cor da hachura, espaçamento e contorno da seção que o plano e a
caixa de corte mostram, e a cor de destaque da borda cortada (10/11/2026). Na aba Elementos, a cor de fundo da vista.
As cores saem de uma paleta fixa, com a cor personalizada pelo RGB (pedido de 10/11/2026).

O estilo por tipo e o da seção ficam no projeto (`Projeto.estilo_3d`) e entram pela pilha das configurações
(MOD-21): marcam o projeto como alterado, sem entrar no Ctrl+Z do modelo e sem invalidar o processamento.
"""
from __future__ import annotations

import copy

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap, QUndoCommand
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout,
    QLabel, QPushButton, QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)

from estructo.cena3d import OPACIDADE_TRANSPARENTE
from estructo.estilo3d import (
    CORES_BORDA_CORTADA, ESPACAMENTO_MAX, ESPACAMENTO_MIN, FUNDO_AUTOMATICO, FUNDOS, HACHURAS, OPACIDADE_MINIMA,
    PALETA, TIPOS_ESTILO, Cor, EstiloVisualizacao,
)
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.vista3d import hachura
from estructo_ui.tema.qt import pintar

TRANSPARENCIA_MAX = int(round((1.0 - OPACIDADE_MINIMA) * 100))     # %


class SubstituirEstilo3D(QUndoCommand):
    """Configuração do projeto (MOD-21): só troca o estilo; visualização não muda a revisão do modelo."""

    def __init__(self, projeto, estilo: EstiloVisualizacao) -> None:
        super().__init__("Alterar estilos de visualização")
        self.projeto = projeto
        self.antes, self.depois = copy.deepcopy(projeto.estilo_3d), copy.deepcopy(estilo)

    def redo(self) -> None:
        self.projeto.estilo_3d = copy.deepcopy(self.depois)

    def undo(self) -> None:
        self.projeto.estilo_3d = copy.deepcopy(self.antes)


class JanelaPaleta(QDialog):
    """Paleta de cores (10/11/2026): as cores da paleta fixa e "Personalizado…" pelo RGB."""

    def __init__(self, cor: Cor, titulo: str, cores=PALETA, colunas: int = 6, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaPaleta")
        self.setWindowTitle(titulo)
        self.cor = tuple(cor)
        col = QVBoxLayout(self)
        grade = QGridLayout()
        grade.setSpacing(6)
        self.amostras: list[QPushButton] = []
        for i, c in enumerate(cores):
            b = QPushButton()
            b.setFixedSize(26, 26)
            q = QColor.fromRgbF(*c)
            marcada = all(abs(a - x) < 1e-3 for a, x in zip(c, self.cor))
            b.setStyleSheet(f"QPushButton {{ background:{q.name()}; border-radius:13px; "
                            f"border:{3 if marcada else 1}px solid {CORES.texto if marcada else CORES.borda}; }}")
            b.setToolTip(q.name().upper())
            b.clicked.connect(lambda _=False, c=c: self.escolher(c))
            grade.addWidget(b, i // colunas, i % colunas)
            self.amostras.append(b)
        col.addLayout(grade)
        pers = QPushButton("Personalizado…")
        pers.setObjectName("corPersonalizada")
        pers.clicked.connect(self._personalizado)
        col.addWidget(pers)

    def escolher(self, cor: Cor) -> None:
        self.cor = tuple(float(c) for c in cor)
        self.accept()

    def _personalizado(self) -> None:
        q = QColorDialog.getColor(QColor.fromRgbF(*self.cor), self, "Cor personalizada (RGB)")
        if q.isValid():
            self.escolher((q.redF(), q.greenF(), q.blueF()))


class BotaoCor(QPushButton):
    """Amostra da cor; o clique abre a paleta (com a cor personalizada pelo RGB)."""

    paleta = PALETA

    def __init__(self, cor: Cor, titulo: str, ao_mudar=None) -> None:
        super().__init__()
        self.titulo = titulo
        self.ao_mudar = ao_mudar
        self.setFixedSize(56, 24)
        self.setToolTip(titulo)
        self.definir(cor)
        self.clicked.connect(self.escolher)

    def definir(self, cor: Cor) -> None:
        self.cor = tuple(float(c) for c in cor)
        q = QColor.fromRgbF(*self.cor)
        self.setStyleSheet(f"QPushButton {{ background:{q.name()}; border:1px solid {CORES.borda}; }}")

    def escolher(self) -> None:
        janela = JanelaPaleta(self.cor, self.titulo, self.paleta, pai=self)
        if janela.exec():
            self.definir(janela.cor)
            if self.ao_mudar is not None:
                self.ao_mudar()


def _transparencia(opacidade: float) -> int:
    return int(round((1.0 - opacidade) * 100))


def _spin_transparencia(valor: int = 0) -> QSpinBox:
    s = QSpinBox()
    s.setRange(0, TRANSPARENCIA_MAX)
    s.setSuffix(" %")
    s.setToolTip(f"Transparência: 0 % = opaco; até {TRANSPARENCIA_MAX} % (para tirar da vista, use Ocultar)")
    s.setValue(valor)
    return s


class JanelaEstilos3D(QDialog):
    def __init__(self, estilo: EstiloVisualizacao, vista=None, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaEstilos3D")
        self.setWindowTitle("Estilos de visualização")
        self.resize(560, 460)
        self.estilo = copy.deepcopy(estilo)
        self._inicial = copy.deepcopy(estilo)
        self.vista = vista
        coluna = QVBoxLayout(self)
        # perfis (pedido de 10/11/2026): pré-definidos e do usuário; aplicar troca os campos abaixo
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Perfil"))
        self.perfil = QComboBox()
        self.perfil.setObjectName("perfilEstilo3D")
        linha.addWidget(self.perfil, 1)
        b = QPushButton("Aplicar perfil")
        b.setObjectName("aplicarPerfilEstilo3D")
        b.clicked.connect(lambda: self.aplicar_perfil(self.perfil.currentText()))
        linha.addWidget(b)
        b = QPushButton("Salvar como perfil…")
        b.setObjectName("salvarPerfilEstilo3D")
        b.clicked.connect(self._pedir_nome_do_perfil)
        linha.addWidget(b)
        self.excluir_perfil_botao = QPushButton("Excluir")
        self.excluir_perfil_botao.setObjectName("excluirPerfilEstilo3D")
        self.excluir_perfil_botao.clicked.connect(lambda: self.excluir_perfil(self.perfil.currentText()))
        linha.addWidget(self.excluir_perfil_botao)
        coluna.addLayout(linha)
        self.perfil.currentTextChanged.connect(
            lambda nome: self.excluir_perfil_botao.setEnabled(nome in self.estilo.perfis))
        self._listar_perfis()
        self.abas = QTabWidget()
        coluna.addWidget(self.abas, 1)
        self.abas.addTab(self._aba_elementos(), "Elementos")
        self.abas.addTab(self._aba_corte(), "Seção cortada")
        self.erros = QLabel()
        self.erros.setObjectName("errosEstilos3D")
        self.erros.setWordWrap(True)
        pintar(self.erros, lambda: f"color:{CORES.vermelho};")
        coluna.addWidget(self.erros)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self._ok)
        self.barra.cancelar.connect(self.reject)
        self._atualizar_previa()
        self._atualizar_barra()

    # --- perfis ---------------------------------------------------------------------------------
    def _listar_perfis(self, escolhido: str | None = None) -> None:
        from estructo.estilo3d import nomes_dos_perfis
        self.perfil.blockSignals(True)
        self.perfil.clear()
        self.perfil.addItems(nomes_dos_perfis(self.estilo))
        if escolhido:
            self.perfil.setCurrentText(escolhido)
        self.perfil.blockSignals(False)
        self.excluir_perfil_botao.setEnabled(self.perfil.currentText() in self.estilo.perfis)

    def aplicar_perfil(self, nome: str) -> None:
        from estructo.estilo3d import aplicar_perfil
        self.estilo = aplicar_perfil(self.estilo, nome)
        self._mostrar_estilo()

    def salvar_como_perfil(self, nome: str) -> bool:
        from estructo.estilo3d import salvar_perfil
        self._guardar_tipos()
        self._guardar_corte()
        try:
            salvar_perfil(self.estilo, nome)
        except ValueError as erro:
            self.erros.setText(str(erro))
            return False
        self._listar_perfis(nome.strip())
        self._atualizar_barra()
        return True

    def _pedir_nome_do_perfil(self) -> None:
        from PySide6.QtWidgets import QInputDialog
        nome, ok = QInputDialog.getText(self, "Salvar como perfil", "Nome do perfil")
        if ok:
            self.salvar_como_perfil(nome)

    def excluir_perfil(self, nome: str) -> bool:
        if nome not in self.estilo.perfis:
            return False
        del self.estilo.perfis[nome]
        self._listar_perfis()
        self._atualizar_barra()
        return True

    def _mostrar_estilo(self) -> None:
        """Campos das abas a partir de self.estilo (depois de aplicar um perfil)."""
        for tipo in TIPOS_ESTILO:
            self.cor_tipo[tipo].definir(self.estilo.cor(tipo))
            self.transp_tipo[tipo].blockSignals(True)
            self.transp_tipo[tipo].setValue(_transparencia(self.estilo.opacidade(tipo)))
            self.transp_tipo[tipo].blockSignals(False)
        c = self.estilo.corte
        for w in (self.hachura, self.espacamento, self.contorno, self.destaque, self.fundo):
            w.blockSignals(True)
        self.destaque.setChecked(c.cor_contorno is not None)
        if c.cor_contorno is not None:
            self.cor_destaque.definir(c.cor_contorno)
        self.fundo.setCurrentText(self.estilo.fundo)
        self.preenchimento.definir(c.preenchimento)
        self.cor_hachura.definir(c.cor_hachura)
        self.hachura.setCurrentText(c.hachura)
        self.espacamento.setValue(c.espacamento * 100)
        self.contorno.setChecked(c.contorno)
        for w in (self.hachura, self.espacamento, self.contorno, self.destaque, self.fundo):
            w.blockSignals(False)
        self._guardar_tipos()
        self._guardar_corte()

    # --- aba Elementos ---------------------------------------------------------------------------
    def _aba_elementos(self) -> QWidget:
        aba = QWidget()
        col = QVBoxLayout(aba)
        caixa = QGroupBox("Por tipo (todo o modelo, inclusive os elementos novos)")
        grade = QGridLayout(caixa)
        grade.addWidget(QLabel("Cor"), 0, 1)
        grade.addWidget(QLabel("Transparência"), 0, 2)
        self.cor_tipo: dict[str, BotaoCor] = {}
        self.transp_tipo: dict[str, QSpinBox] = {}
        for i, tipo in enumerate(TIPOS_ESTILO, start=1):
            grade.addWidget(QLabel(tipo), i, 0)
            self.cor_tipo[tipo] = BotaoCor(self.estilo.cor(tipo), f"Cor de {tipo.lower()}", self._guardar_tipos)
            grade.addWidget(self.cor_tipo[tipo], i, 1)
            self.transp_tipo[tipo] = _spin_transparencia(_transparencia(self.estilo.opacidade(tipo)))
            self.transp_tipo[tipo].setObjectName(f"transparencia{tipo}")
            self.transp_tipo[tipo].valueChanged.connect(lambda *_: self._guardar_tipos())
            grade.addWidget(self.transp_tipo[tipo], i, 2)
        n = len(TIPOS_ESTILO) + 1
        grade.addWidget(QLabel("Todos os tipos"), n, 0)
        self.cor_todos = BotaoCor(self.estilo.cor("Viga"), "Cor de todos os elementos")
        grade.addWidget(self.cor_todos, n, 1)
        self.transp_todos = _spin_transparencia(0)
        self.transp_todos.setObjectName("transparenciaTodos")
        grade.addWidget(self.transp_todos, n, 2)
        aplicar_todos = QPushButton("Aplicar a todos")
        aplicar_todos.setObjectName("aplicarTodosTipos")
        aplicar_todos.clicked.connect(self.aplicar_a_todos)
        grade.addWidget(aplicar_todos, n, 3)
        restaurar = QPushButton("Restaurar padrão")
        restaurar.setObjectName("restaurarEstiloTipos")
        restaurar.clicked.connect(self.restaurar_tipos)
        grade.addWidget(restaurar, n + 1, 3)
        col.addWidget(caixa)

        n_sel = len(self.vista.cena.selecao) if self.vista is not None else 0
        self.caixa_selecao = QGroupBox(f"Elementos selecionados nesta vista ({n_sel})")
        self.caixa_selecao.setObjectName("caixaSelecaoEstilos")
        grade = QGridLayout(self.caixa_selecao)
        self.cor_selecao = BotaoCor((0.80, 0.33, 0.16), "Cor dos elementos selecionados")
        grade.addWidget(QLabel("Cor"), 0, 0)
        grade.addWidget(self.cor_selecao, 0, 1)
        b = QPushButton("Aplicar cor")
        b.setObjectName("aplicarCorSelecao")
        b.clicked.connect(self.aplicar_cor_selecao)
        grade.addWidget(b, 0, 2)
        b = QPushButton("Cor do tipo")
        b.clicked.connect(lambda: self._na_vista(lambda v: v.definir_cor_selecao(None)))
        grade.addWidget(b, 0, 3)
        grade.addWidget(QLabel("Transparência"), 1, 0)
        self.transp_selecao = _spin_transparencia(_transparencia(OPACIDADE_TRANSPARENTE))
        self.transp_selecao.setObjectName("transparenciaSelecao")
        grade.addWidget(self.transp_selecao, 1, 1)
        b = QPushButton("Aplicar transparência")
        b.setObjectName("aplicarTransparenciaSelecao")
        b.clicked.connect(self.aplicar_transparencia_selecao)
        grade.addWidget(b, 1, 2)
        b = QPushButton("Opaco")
        b.clicked.connect(lambda: self._na_vista(lambda v: v.cena.definir_transparencia(v.cena.selecao, False)))
        grade.addWidget(b, 1, 3)
        nota = QLabel("Estes botões agem na hora, só nesta vista, e não ficam gravados no projeto (Cancelar não os desfaz).")
        nota.setWordWrap(True)
        grade.addWidget(nota, 2, 0, 1, 4)
        self.caixa_selecao.setEnabled(n_sel > 0)
        col.addWidget(self.caixa_selecao)
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Cor de fundo da vista"))
        self.fundo = QComboBox()
        self.fundo.setObjectName("fundoEstilo3D")
        self.fundo.addItem(FUNDO_AUTOMATICO)
        for nome, (pe, topo) in FUNDOS.items():
            img = QPixmap(28, 14)
            img.fill(QColor.fromRgbF(*(topo or pe)))
            pintor = QPainter(img)
            pintor.fillRect(0, 7, 28, 7, QColor.fromRgbF(*pe))
            pintor.setPen(QColor(CORES.borda))
            pintor.drawRect(0, 0, 27, 13)
            pintor.end()
            self.fundo.addItem(QIcon(img), nome)
        self.fundo.setToolTip("Automático segue o tema; os esmaecidos são um degradê do pé para o topo")
        self.fundo.setCurrentText(self.estilo.fundo)
        self.fundo.currentTextChanged.connect(lambda *_: self._guardar_fundo())
        linha.addWidget(self.fundo, 1)
        col.addLayout(linha)
        col.addStretch(1)
        return aba

    def _guardar_fundo(self) -> None:
        self.estilo.fundo = self.fundo.currentText()
        self._atualizar_barra()

    def _guardar_tipos(self) -> None:
        for tipo in TIPOS_ESTILO:
            self.estilo.cores[tipo] = self.cor_tipo[tipo].cor
            self.estilo.opacidades[tipo] = round(1.0 - self.transp_tipo[tipo].value() / 100.0, 4)
        self._atualizar_barra()

    def aplicar_a_todos(self) -> None:
        for tipo in TIPOS_ESTILO:
            self.cor_tipo[tipo].definir(self.cor_todos.cor)
            self.transp_tipo[tipo].blockSignals(True)
            self.transp_tipo[tipo].setValue(self.transp_todos.value())
            self.transp_tipo[tipo].blockSignals(False)
        self._guardar_tipos()

    def restaurar_tipos(self) -> None:
        padrao = EstiloVisualizacao()
        for tipo in TIPOS_ESTILO:
            self.cor_tipo[tipo].definir(padrao.cor(tipo))
            self.transp_tipo[tipo].blockSignals(True)
            self.transp_tipo[tipo].setValue(0)
            self.transp_tipo[tipo].blockSignals(False)
        self._guardar_tipos()

    def _na_vista(self, acao) -> None:
        if self.vista is not None and self.vista.cena.selecao:
            acao(self.vista)
            self.vista.desenhar()

    def aplicar_cor_selecao(self) -> None:
        self._na_vista(lambda v: v.definir_cor_selecao(self.cor_selecao.cor))

    def aplicar_transparencia_selecao(self) -> None:
        opacidade = round(1.0 - self.transp_selecao.value() / 100.0, 4)
        if opacidade >= 1.0:
            self._na_vista(lambda v: v.cena.definir_transparencia(v.cena.selecao, False))
        else:
            self._na_vista(lambda v: v.cena.definir_transparencia(v.cena.selecao, True, opacidade))

    # --- aba Seção cortada -----------------------------------------------------------------------
    def _aba_corte(self) -> QWidget:
        aba = QWidget()
        col = QHBoxLayout(aba)
        form = QFormLayout()
        c = self.estilo.corte
        self.preenchimento = BotaoCor(c.preenchimento, "Cor de preenchimento da seção", self._guardar_corte)
        self.hachura = QComboBox()
        self.hachura.setObjectName("hachuraCorte")
        self.hachura.addItems(HACHURAS)
        self.hachura.setCurrentText(c.hachura)
        self.cor_hachura = BotaoCor(c.cor_hachura, "Cor da hachura", self._guardar_corte)
        self.espacamento = QDoubleSpinBox()
        self.espacamento.setObjectName("espacamentoHachura")
        self.espacamento.setRange(ESPACAMENTO_MIN * 100, ESPACAMENTO_MAX * 100)
        self.espacamento.setDecimals(1)
        self.espacamento.setSuffix(" cm")
        self.espacamento.setToolTip("Distância entre as linhas da hachura, medida no modelo (acompanha o zoom)")
        self.espacamento.setValue(c.espacamento * 100)
        self.contorno = QCheckBox("Linha de contorno da seção")
        self.contorno.setChecked(c.contorno)
        self.destaque = QCheckBox("Destacar a borda cortada")
        self.destaque.setObjectName("destaqueBordaCortada")
        self.destaque.setChecked(c.cor_contorno is not None)
        self.cor_destaque = BotaoCor(c.cor_contorno or CORES_BORDA_CORTADA[0], "Cor de destaque da borda cortada",
                                     self._guardar_corte)
        self.cor_destaque.paleta = CORES_BORDA_CORTADA
        self.cor_destaque.setEnabled(self.destaque.isChecked())
        form.addRow("Preenchimento", self.preenchimento)
        form.addRow("Hachura", self.hachura)
        form.addRow("Cor da hachura", self.cor_hachura)
        form.addRow("Espaçamento", self.espacamento)
        form.addRow("", self.contorno)
        linha = QHBoxLayout()
        linha.addWidget(self.destaque)
        linha.addWidget(self.cor_destaque)
        linha.addStretch(1)
        form.addRow("", linha)
        col.addLayout(form, 1)
        self.previa = QLabel()
        self.previa.setObjectName("previaHachura")
        self.previa.setFixedSize(128, 128)
        pintar(self.previa, lambda: f"border:1px solid {CORES.borda};")
        col.addWidget(self.previa, 0, Qt.AlignmentFlag.AlignTop)
        self.hachura.currentIndexChanged.connect(lambda *_: self._guardar_corte())
        self.espacamento.valueChanged.connect(lambda *_: self._guardar_corte())
        self.contorno.toggled.connect(lambda *_: self._guardar_corte())
        self.destaque.toggled.connect(lambda *_: self._guardar_corte())
        return aba

    def _guardar_corte(self) -> None:
        c = self.estilo.corte
        c.preenchimento = self.preenchimento.cor
        c.hachura = self.hachura.currentText()
        c.cor_hachura = self.cor_hachura.cor
        c.espacamento = round(self.espacamento.value() / 100.0, 4)
        c.contorno = self.contorno.isChecked()
        self.cor_destaque.setEnabled(self.destaque.isChecked())
        c.cor_contorno = self.cor_destaque.cor if self.destaque.isChecked() else None
        self._atualizar_previa()
        self._atualizar_barra()

    def _atualizar_previa(self) -> None:
        c = self.estilo.corte
        img = np.tile(hachura.imagem(c.hachura, c.preenchimento, c.cor_hachura), (2, 2, 1))[::-1].copy()
        q = QImage(img.data, img.shape[1], img.shape[0], img.shape[1] * 3, QImage.Format.Format_RGB888)
        self.previa.setPixmap(QPixmap.fromImage(q.copy()))

    # --- fim ------------------------------------------------------------------------------------
    def _atualizar_barra(self) -> None:
        if not hasattr(self, "barra"):
            return
        erros = self.estilo.validar()
        alterado = self.estilo != self._inicial
        self.barra.botao_aplicar.setEnabled(alterado and not erros)
        self.barra.motivo.setText(f"Corrija {len(erros)} campo(s)" if erros else ("" if alterado else "Nada alterado"))

    def _ok(self) -> None:
        self._guardar_tipos()
        self._guardar_corte()
        erros = self.estilo.validar()
        self.erros.setText("\n".join(erros))
        if not erros:
            self.accept()
