"""«Gerar detalhamento» (pedido do Eng. Rodrigo, 25/11/2026): a escolha livre do que vira folha (fôrmas e armaduras
por tipo de elemento) e de quais pavimentos. A montagem é `estructo.desenho.gerar_folhas`."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
    QRadioButton, QVBoxLayout, QWidget,
)

from estructo.desenho.gerar_folhas import METALICAS, PRE_MOLDADOS, categorias_do_edificio
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar


class JanelaGerarDetalhamento(QDialog):
    def __init__(self, edificio, pai: QWidget | None = None, metalica=None) -> None:
        """`metalica` (MET.22e): o `EscolhaMetalica` do edifício metálico."""
        super().__init__(pai)
        self.setObjectName("janelaGerarDetalhamento")
        self.setWindowTitle(f"Gerar detalhamento — {edificio.nome}")
        self.resize(560, 510)
        coluna = QVBoxLayout(self)
        # GD.1 (Eng. Rodrigo, 11/12/2026): as etapas do detalhamento, uma, várias ou todas
        aviso = QLabel("Escolha as etapas: uma, várias ou todas. Cada etapa faz o acabamento dos desenhos que saíram "
                       "do processamento global (refino dos textos; o detalhe editado à mão não é refeito) e monta as "
                       "folhas: os detalhes que ainda não estão em folha entram na folha do mesmo tipo e pavimento "
                       "ainda não emitida, ou numa folha nova com o nome e o formato da Nomenclatura das folhas; o que "
                       "não couber vai para as folhas de continuação. O desenho tirado da folha de propósito (fora do "
                       "projeto) não entra. Fôrmas: a arquitetura ligada como referência externa sai ao fundo "
                       "(Critérios das pranchas).")
        aviso.setWordWrap(True)
        pintar(aviso, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(aviso)
        self.opcoes_armaduras: dict[str, QRadioButton] = {}
        self._opcoes_das_armaduras(edificio, coluna)
        linha = QHBoxLayout()
        caixa = QGroupBox("Etapas")
        lista = QVBoxLayout(caixa)
        self.caixas: dict[str, QCheckBox] = {}
        for chave, rotulo in categorias_do_edificio(edificio):
            c = QCheckBox(rotulo)
            c.setObjectName(f"gerar_{chave}")
            c.toggled.connect(lambda *_: self._atualizar())
            lista.addWidget(c)
            self.caixas[chave] = c
        lista.addStretch(1)
        # pedido do Eng. Rodrigo (26/11/2026 22h12 Cuiabá): «Marcar todos» e «Desmarcar todos» no pé da lista
        lista.addLayout(_botoes_todos(self, "gerar", lambda v: self._todas_categorias(v)))
        linha.addWidget(caixa)
        caixa_pav = QGroupBox("Pavimentos")
        lp = QVBoxLayout(caixa_pav)
        self.lista_pavimentos = QListWidget()
        for p in sorted(edificio.pavimentos, key=lambda p: -p.cota):
            item = QListWidgetItem(p.nome)
            item.setData(Qt.ItemDataRole.UserRole, p.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.lista_pavimentos.addItem(item)
        self.lista_pavimentos.itemChanged.connect(lambda *_: self._atualizar())
        lp.addWidget(self.lista_pavimentos)
        lp.addLayout(_botoes_todos(self, "pavimentos", lambda v: self._todos_pavimentos(v)))
        nota = QLabel(("Pilares, fundações, contenções e peças pré-moldadas" if PRE_MOLDADOS in self.caixas
                       else "Pilares, fundações, contenções e estrutura metálica" if METALICAS in self.caixas
                       else "Pilares, fundações e contenções") + " são do edifício e saem sempre.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        lp.addWidget(nota)
        linha.addWidget(caixa_pav, 1)
        coluna.addLayout(linha, 1)
        self.metalica = metalica
        if metalica is not None:
            coluna.addWidget(metalica, 4)
            metalica.setEnabled(False)
            self.lista_pavimentos.setMinimumHeight(90)
            self.resize(780, 860)
        # SF.1 (Eng. Rodrigo, 19/12/2026): as folhas já geradas que ficaram para trás do modelo ou dos detalhes são
        # atualizadas junto (planta, corte e notas refeitos, textos das lajes otimizados), sem mexer na disposição
        self.edificio = edificio
        self.atualizar_desatualizadas = QCheckBox()
        self.atualizar_desatualizadas.setObjectName("gerar_atualizar_desatualizadas")
        self.atualizar_desatualizadas.setChecked(True)
        self.atualizar_desatualizadas.setToolTip(
            "As folhas marcadas ⚠ Desatualizada (o modelo ou um detalhe mudou depois que foram montadas), das etapas "
            "e pavimentos escolhidos, ficam em dia: planta, corte e notas refeitos pelo modelo de agora (cotas e "
            "anotações vêm junto), textos das lajes otimizados; a posição e a escala dos desenhos na folha ficam")
        self.atualizar_desatualizadas.toggled.connect(lambda *_: self._atualizar())
        coluna.addWidget(self.atualizar_desatualizadas)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("Gerar")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._atualizar()

    def _opcoes_das_armaduras(self, edificio, coluna) -> None:
        """T.7e (Eng. Rodrigo, 30/12/2026): na obra importada com as armaduras, de onde saem os detalhes."""
        from estructo.aplicacoes import origem_armaduras as oa
        if not oa.tem_armadura_do_tqs(edificio):
            return
        caixa = QGroupBox("Armaduras")
        caixa.setObjectName("gerar_armaduras")
        lista = QVBoxLayout(caixa)
        for chave, texto in ((oa.TQS, "As armaduras importadas saem como estão, sem calcular nem completar. No fim, a lista "
                                      "mostra os elementos que não têm armadura no TQS."),
                             (oa.ESTRUCTO, "O edifício é processado e os detalhes saem do cálculo. As armaduras importadas "
                                           "ficam guardadas para voltar à outra opção.")):
            r = QRadioButton(oa.ROTULOS[chave])
            r.setObjectName(f"gerar_armaduras_{chave}")
            r.setChecked(chave == oa.em_uso(edificio))
            lista.addWidget(r)
            nota = QLabel(texto)
            nota.setWordWrap(True)
            nota.setContentsMargins(22, 0, 0, 4)
            pintar(nota, lambda: f"color:{CORES.texto_secundario};")
            lista.addWidget(nota)
            self.opcoes_armaduras[chave] = r
        coluna.addWidget(caixa)
        self.resize(560, 640)

    def origem_das_armaduras(self) -> str:
        """`origem_armaduras.TQS` ou `ESTRUCTO`; "" na obra sem armadura do TQS (não há o que escolher)."""
        return next((k for k, r in self.opcoes_armaduras.items() if r.isChecked()), "")

    def marcar(self, categorias, pavimentos=None) -> None:
        """Escolhe as categorias (e os pavimentos, ids; None = todos). Testes e MCP."""
        for chave, c in self.caixas.items():
            c.setChecked(chave in categorias)
        for k in range(self.lista_pavimentos.count()):
            item = self.lista_pavimentos.item(k)
            ligado = pavimentos is None or item.data(Qt.ItemDataRole.UserRole) in pavimentos
            item.setCheckState(Qt.CheckState.Checked if ligado else Qt.CheckState.Unchecked)

    def _todas_categorias(self, ligado: bool) -> None:
        for c in self.caixas.values():
            c.setChecked(ligado)

    def _todos_pavimentos(self, ligado: bool) -> None:
        estado = Qt.CheckState.Checked if ligado else Qt.CheckState.Unchecked
        for k in range(self.lista_pavimentos.count()):
            self.lista_pavimentos.item(k).setCheckState(estado)

    def categorias(self) -> set[str]:
        return {k for k, c in self.caixas.items() if c.isChecked()}

    def pavimentos(self) -> list[str]:
        return [self.lista_pavimentos.item(k).data(Qt.ItemDataRole.UserRole)
                for k in range(self.lista_pavimentos.count())
                if self.lista_pavimentos.item(k).checkState() == Qt.CheckState.Checked]

    def folhas_a_atualizar(self) -> list[str]:
        """SF.1: os ids das folhas desatualizadas que esta geração atualiza (vazio com a caixa desmarcada)."""
        if not self.atualizar_desatualizadas.isChecked():
            return []
        from estructo.desenho.gerar_folhas import desatualizadas_das_etapas
        return desatualizadas_das_etapas(self.edificio, self.categorias(), self.pavimentos())

    def _atualizar(self) -> None:
        if hasattr(self, "atualizar_desatualizadas"):
            from estructo.desenho.gerar_folhas import desatualizadas_das_etapas
            n = len(desatualizadas_das_etapas(self.edificio, self.categorias(), self.pavimentos()))
            total = sum(bool(f.desatualizada) for f in self.edificio.folhas)
            self.atualizar_desatualizadas.setText(
                f"Atualizar as folhas já geradas que ficaram desatualizadas ({n} de {total})" if total
                else "Atualizar as folhas já geradas que ficaram desatualizadas (nenhuma)")
            self.atualizar_desatualizadas.setEnabled(bool(total))
        ok = bool(self.categorias())
        motivo = "" if ok else "Escolha ao menos uma etapa."
        if getattr(self, "metalica", None) is not None:
            ligada = METALICAS in self.categorias()
            self.metalica.setEnabled(ligada)
            if ligada and not self.metalica.marcados():
                ok, motivo = False, "Marque ao menos um desenho da estrutura metálica."
        self.barra.botao_aplicar.setEnabled(ok)
        self.barra.motivo.setText(motivo)


def _botoes_todos(pai: QWidget, prefixo: str, acao) -> QHBoxLayout:
    """«Marcar todos» e «Desmarcar todos» lado a lado (nomes `<prefixo>_marcar_todos` / `<prefixo>_desmarcar_todos`)."""
    linha = QHBoxLayout()
    for nome, rotulo, valor in (("marcar_todos", "Marcar todos", True), ("desmarcar_todos", "Desmarcar todos", False)):
        b = QPushButton(rotulo, pai)
        b.setObjectName(f"{prefixo}_{nome}")
        b.clicked.connect(lambda _=False, v=valor: acao(v))
        linha.addWidget(b)
    return linha
