"""Seções (ENT-05), item C.5: forma paramétrica, prévia desenhada e propriedades calculadas.

Cada propriedade mostra o valor calculado e aceita um valor substituto (override), que fica
identificado como "usuário". A prévia é só desenho da forma, não resultado de cálculo.
"""
from __future__ import annotations

import copy

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF, QUndoCommand
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)

from estructo.geometria import secoes as g
from estructo.modelo import ERRO, Projeto, Secao, validar
from estructo.unidades import de_interna, formatar_numero, unidade_de_apresentacao
from estructo_ui.entrada import BarraAplicarCancelar, CampoNumerico
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

PROPRIEDADES = (  # chave, rótulo, grandeza
    ("area", "Área A", "area_secao"),
    ("iy", "Inércia Iy (eixo horizontal)", "inercia"),
    ("iz", "Inércia Iz (eixo vertical)", "inercia"),
    ("iyz", "Produto de inércia Iyz", "inercia"),
    ("j", "Constante de torção J", "inercia"),
)


class SubstituirSecoes(QUndoCommand):
    muda_vistas = False      # o catálogo não aparece na planta nem no 3D: as vistas não remontam (11/12/2026)

    def __init__(self, projeto: Projeto, novas: list[Secao]) -> None:
        super().__init__("Alterar seções")
        self.projeto = projeto
        self.antes, self.depois = copy.deepcopy(projeto.secoes), copy.deepcopy(novas)

    def redo(self) -> None:
        self.projeto.secoes = copy.deepcopy(self.depois)
        self.projeto.registrar_alteracao()

    def undo(self) -> None:
        self.projeto.secoes = copy.deepcopy(self.antes)
        self.projeto.registrar_alteracao()


class PreviaSecao(QWidget):
    """Desenho em escala da seção, com o centroide marcado."""

    def __init__(self, perfil: str | None = None) -> None:
        super().__init__()
        self.perfil = perfil
        self.setMinimumSize(220, 220)
        self.forma, self.parametros, self.erro = "retangular", {}, ""

    def definir(self, forma: str, parametros: dict[str, float]) -> None:
        self.forma, self.parametros = forma, dict(parametros)
        try:
            g.validar_parametros(forma, parametros)
            self.erro = ""
        except g.SecaoInvalida as erro:
            self.erro = str(erro)
        self.update()

    def paintEvent(self, _evento) -> None:  # noqa: N802
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.fillRect(self.rect(), QColor(CORES.fundo_vista))
        if self.erro:
            pintor.setPen(QColor(CORES.vermelho))
            pintor.drawText(self.rect().adjusted(8, 8, -8, -8), Qt.TextFlag.TextWordWrap, f"Sem prévia: {self.erro}")
            return
        p = self.parametros
        if self.forma == "circular":
            largura = altura = p["d"]
        else:
            vertices = g.contorno(self.forma, p)
            largura = max(v[0] for v in vertices)
            altura = max(v[1] for v in vertices)
        margem = 24
        escala = min((self.width() - 2 * margem) / largura, (self.height() - 2 * margem) / altura)
        x0 = (self.width() - largura * escala) / 2
        y0 = (self.height() - altura * escala) / 2
        pintor.setPen(QPen(QColor(CORES.texto), 1.5))
        pintor.setBrush(QBrush(QColor("#DDE3EA")))
        if self.forma == "circular":
            pintor.drawEllipse(QRectF(x0, y0, largura * escala, altura * escala))
        else:
            pintor.drawPolygon(QPolygonF([QPointF(x0 + y * escala, y0 + z * escala) for y, z in vertices]))
        prop = g.propriedades(self.forma, p)
        cx, cy = x0 + prop.yc * escala, y0 + prop.zc * escala
        pintor.setPen(QPen(QColor(CORES.petroleo), 1.5))
        pintor.drawLine(QPointF(cx - 8, cy), QPointF(cx + 8, cy))
        pintor.drawLine(QPointF(cx, cy - 8), QPointF(cx, cy + 8))
        pintor.setPen(QColor(CORES.texto_secundario))
        un = unidade_de_apresentacao("dimensao_secao", self.perfil)
        pintor.drawText(QPointF(x0, y0 - 6), f"{formatar_numero(de_interna(largura, 'dimensao_secao', un), 1)} {un}")
        pintor.save()
        pintor.translate(x0 - 8, y0 + altura * escala)
        pintor.rotate(-90)
        pintor.drawText(QPointF(0, 0), f"{formatar_numero(de_interna(altura, 'dimensao_secao', un), 1)} {un}")
        pintor.restore()


class JanelaSecoes(QDialog):
    def __init__(self, projeto: Projeto, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaSecoes")
        self.setWindowTitle("Seções")
        self.resize(980, 600)
        self.projeto = projeto
        self.secoes = copy.deepcopy(projeto.secoes)
        self._carregando = False
        self._parametros_guardados: dict[int, dict[str, float]] = {}
        linha = QHBoxLayout(self)

        esquerda = QVBoxLayout()
        self.lista = QListWidget()
        self.lista.setObjectName("listaSecoes")
        esquerda.addWidget(self.lista, 1)
        botoes = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar")
        self.botao_remover = QPushButton("Remover")
        botoes.addWidget(self.botao_adicionar)
        botoes.addWidget(self.botao_remover)
        esquerda.addLayout(botoes)
        linha.addLayout(esquerda, 1)

        direita = QVBoxLayout()
        topo = QHBoxLayout()
        dados = QGroupBox("Seção")
        self.form = QFormLayout(dados)
        self.nome = QLineEdit()
        self.forma = QComboBox()
        self.forma.addItems(g.FORMAS)
        self.form.addRow("Nome", self.nome)
        self.form.addRow("Forma", self.forma)
        self.campos_parametros: dict[str, CampoNumerico] = {}
        for chave in ("b", "h", "bw", "bf", "hf", "d"):
            campo = CampoNumerico("dimensao_secao", None, minimo=0.0, minimo_inclusivo=False, casas=1,
                                  unidade=unidade_de_apresentacao("dimensao_secao", projeto.perfil_unidades))
            campo.setObjectName(f"param_{chave}")
            self.campos_parametros[chave] = campo
            self.form.addRow(g.ROTULOS[chave], campo)
            campo.valorAlterado.connect(lambda *_: self._ao_editar())
            campo.validadeAlterada.connect(lambda *_: self._atualizar_estado())
        topo.addWidget(dados, 1)
        self.previa = PreviaSecao(projeto.perfil_unidades)
        self.previa.setObjectName("previaSecao")
        caixa_previa = QGroupBox("Prévia (desenho da forma)")
        QVBoxLayout(caixa_previa).addWidget(self.previa)
        topo.addWidget(caixa_previa, 1)
        direita.addLayout(topo)

        grupo_prop = QGroupBox("Propriedades geométricas")
        grade = QGridLayout(grupo_prop)
        for k, titulo in enumerate(("Propriedade", "Calculado", "Substituir por (opcional)", "Origem")):
            rotulo = QLabel(f"<b>{titulo}</b>")
            grade.addWidget(rotulo, 0, k)
        self.rotulos_calculados: dict[str, QLabel] = {}
        self.campos_override: dict[str, CampoNumerico] = {}
        self.rotulos_origem: dict[str, QLabel] = {}
        for r, (chave, rotulo, grandeza) in enumerate(PROPRIEDADES, start=1):
            grade.addWidget(QLabel(rotulo), r, 0)
            calc = QLabel("—")
            calc.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.rotulos_calculados[chave] = calc
            grade.addWidget(calc, r, 1)
            override = CampoNumerico(grandeza, None, minimo=0.0, minimo_inclusivo=False, casas=1, obrigatorio=False,
                                     unidade=unidade_de_apresentacao(grandeza, projeto.perfil_unidades))
            override.setObjectName(f"override_{chave}")
            if chave == "iyz":
                override.setEnabled(False)   # produto de inércia não se substitui
            self.campos_override[chave] = override
            grade.addWidget(override, r, 2)
            origem = QLabel()
            pintar(origem, lambda: f"color:{CORES.texto_secundario};")
            self.rotulos_origem[chave] = origem
            grade.addWidget(origem, r, 3)
            override.valorAlterado.connect(lambda *_: self._ao_editar())
            override.editor.textEdited.connect(lambda *_: self._ao_editar())
            override.validadeAlterada.connect(lambda *_: self._atualizar_estado())
        direita.addWidget(grupo_prop)
        self.pendencias = QLabel()
        self.pendencias.setWordWrap(True)
        pintar(self.pendencias, lambda: f"color:{CORES.texto_secundario};")
        direita.addWidget(self.pendencias)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        direita.addWidget(self.barra)
        linha.addLayout(direita, 3)

        self.lista.currentRowChanged.connect(self._carregar)
        self.nome.textEdited.connect(lambda *_: self._ao_editar())
        self.forma.activated.connect(self._ao_trocar_forma)
        self.botao_adicionar.clicked.connect(self.adicionar)
        self.botao_remover.clicked.connect(self.remover)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._preencher_lista()
        if self.secoes:
            self.lista.setCurrentRow(0)
        else:
            self._carregar(-1)

    # --- lista -------------------------------------------------------------------------
    def _preencher_lista(self) -> None:
        atual = self.lista.currentRow()
        self.lista.blockSignals(True)
        self.lista.clear()
        for s in self.secoes:
            self.lista.addItem(QListWidgetItem(s.nome or "(sem nome)"))
        self.lista.blockSignals(False)
        if 0 <= atual < len(self.secoes):
            self.lista.setCurrentRow(atual)

    def atual(self) -> Secao | None:
        r = self.lista.currentRow()
        return self.secoes[r] if 0 <= r < len(self.secoes) else None

    def adicionar(self) -> None:
        nomes = {s.nome for s in self.secoes}
        k = len(self.secoes) + 1
        while f"S{k}" in nomes:
            k += 1
        self.secoes.append(Secao(f"S{k}", "retangular", dict(g.PADROES["retangular"])))
        self._preencher_lista()
        self.lista.setCurrentRow(len(self.secoes) - 1)
        self._atualizar_estado()

    def remover(self) -> None:
        r = self.lista.currentRow()
        if r >= 0:
            del self.secoes[r]
            self._preencher_lista()
            self.lista.setCurrentRow(min(r, len(self.secoes) - 1))
            self._atualizar_estado()

    # --- edição ------------------------------------------------------------------------
    def _carregar(self, _linha: int) -> None:
        s = self.atual()
        self._carregando = True
        habilitado = s is not None
        for w in (self.nome, self.forma, *self.campos_parametros.values(), *self.campos_override.values()):
            w.setEnabled(habilitado and w is not self.campos_override.get("iyz"))
        if s is not None:
            self.nome.setText(s.nome)
            self.forma.setCurrentText(s.forma)
            for chave, campo in self.campos_parametros.items():
                campo.definir_valor(s.parametros.get(chave))
                campo.marcar_como_original()
            for chave, campo in self.campos_override.items():
                campo.definir_valor(s.overrides.get(chave))
        self._mostrar_parametros()
        self._carregando = False
        self._atualizar_estado()

    def _mostrar_parametros(self) -> None:
        forma = self.forma.currentText()
        for chave, campo in self.campos_parametros.items():
            visivel = chave in g.PARAMETROS[forma]
            campo.setVisible(visivel)
            self.form.labelForField(campo).setVisible(visivel)

    def _ao_trocar_forma(self, _indice: int) -> None:
        s = self.atual()
        if s is None:
            return
        forma = self.forma.currentText()
        if forma != s.forma:
            # guarda os parâmetros da forma anterior para voltar a ela sem perder b, h... (revisão C.5)
            guardados = self._parametros_guardados.setdefault(id(s), {})
            guardados.update(s.parametros)
            s.forma = forma
            s.parametros = {k: guardados.get(k, v) for k, v in g.PADROES[forma].items()}
            s.overrides = {}   # override de outra forma não vale para a nova (revisão C.5)
            self._carregar(self.lista.currentRow())

    def _ao_editar(self) -> None:
        if self._carregando or self.atual() is None:
            return
        s = self.atual()
        s.nome = self.nome.text().strip()
        for chave in g.PARAMETROS[s.forma]:
            valor = self.campos_parametros[chave].valor()
            if isinstance(valor, float):
                s.parametros[chave] = valor
        s.overrides = {}
        for chave, campo in self.campos_override.items():
            valor = campo.valor()
            if campo.valido() and isinstance(valor, float) and campo.editor.text().strip():
                s.overrides[chave] = valor
        self.lista.item(self.lista.currentRow()).setText(s.nome or "(sem nome)")
        self._atualizar_estado()

    # --- estado ------------------------------------------------------------------------
    def _atualizar_estado(self) -> None:
        s = self.atual()
        if s is not None:
            self.previa.definir(s.forma, s.parametros)
            try:
                prop = g.propriedades(s.forma, s.parametros)
            except g.SecaoInvalida:
                prop = None
            for chave, _rotulo, grandeza in PROPRIEDADES:
                un = unidade_de_apresentacao(grandeza, self.projeto.perfil_unidades)
                if prop is None:
                    self.rotulos_calculados[chave].setText("—")
                else:
                    valor = de_interna(getattr(prop, chave), grandeza, un)
                    self.rotulos_calculados[chave].setText(f"{formatar_numero(valor, 1)} {un}")
                if chave in s.overrides:
                    origem = "usuário (substitui o calculado)"
                elif chave == "j" and prop is not None and prop.j_aproximado:
                    origem = "calculado, aproximado (soma de retângulos, Roark tab. 10.7)"
                elif chave == "j":
                    origem = "calculado (Roark tab. 10.7)" if s.forma != "circular" else "calculado (exato)"
                else:
                    origem = "calculado (exato)"
                self.rotulos_origem[chave].setText(origem)
        else:
            self.previa.definir("retangular", {})
        campos_validos = all(c.valido() for c in (*self.campos_parametros.values(), *self.campos_override.values())
                             if c.isVisible() or c is self.campos_override.get("j"))
        erros = [p.mensagem for p in validar(Projeto(secoes=self.secoes))
                 if p.severidade == ERRO and p.caminho.startswith("secoes")]
        alterado = self.secoes != self.projeto.secoes
        self.barra.botao_aplicar.setEnabled(campos_validos and alterado and not erros)
        if not campos_validos:
            self.barra.motivo.setText("Há campo inválido")
        elif erros:
            self.barra.motivo.setText("Há pendências")
        else:
            self.barra.motivo.setText("" if alterado else "Nada alterado")
        texto = ("Pendências: " + " • ".join(erros)) if erros else "Sem pendências nas seções."
        if s is not None and s.overrides:
            texto += " Valores substituídos são fixos: não acompanham mudanças nas dimensões."
        self.pendencias.setText(texto)
