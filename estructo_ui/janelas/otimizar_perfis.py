"""MET.21b: «Otimizar perfis»: o perfil mais leve que atende em cada grupo de peças de aço, com os aproveitamentos e a massa de antes e
de depois. A conta é `estructo.aco.troca_perfis`; o Aplicar entrega as trocas a quem abriu a janela."""
from __future__ import annotations

import math

from PySide6.QtCore import QLocale, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDoubleSpinBox, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QPushButton,
                               QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo.aco import troca_perfis as tp
from estructo.unidades import formatar_numero
from estructo_ui.janelas import em_segundo_plano as sp
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Peças", "Tipo", "Perfil de agora", "Aprov.", "Perfil proposto", "Aprov.", "Massa agora (kg)", "Massa proposta (kg)", "Observação")
LETRAS_DOS_NOMES = 42
NOTA = ("A proposta fica na família do perfil de agora e refaz o pórtico a cada troca. O deslocamento lateral do edifício e as ligações não "
        "entram na escolha. Depois de processar, confira a Estabilidade global, as soldas lançadas e a alma dos pilares.")


def _nomes(nomes) -> str:
    """Os nomes que cabem na célula e quantos ficaram de fora (a dica da célula mostra todos)."""
    cabem = 1
    while cabem < len(nomes) and len(", ".join(nomes[:cabem + 1])) <= LETRAS_DOS_NOMES:
        cabem += 1
    return ", ".join(nomes[:cabem]) + (f" e mais {len(nomes) - cabem}" if len(nomes) > cabem else "")


def _pct(v: float | None) -> str:
    return "—" if v is None else "não resiste" if not math.isfinite(v) else f"{100 * v:.0f} %"


class JanelaOtimizarPerfis(QDialog):
    def __init__(self, projeto, edificio, selecao=(), aplicar=None, pai: QWidget | None = None) -> None:
        """`selecao`: ids das peças de aço selecionadas. `aplicar(trocas)`: executa a troca; True se o modelo mudou."""
        super().__init__(pai)
        self.setObjectName("janelaOtimizarPerfis")
        self.setWindowTitle(f"Otimizar perfis — {edificio.nome}")
        self.resize(1180, 620)
        self.projeto, self.edificio, self.selecao, self._aplicar = projeto, edificio, frozenset(selecao), aplicar
        self.proposta: tp.Proposta | None = None
        coluna = QVBoxLayout(self)
        coluna.setSpacing(10)
        campos = QGridLayout()
        campos.setHorizontalSpacing(12)
        self.pecas = QComboBox()
        self.pecas.addItem("Edifício inteiro", None)
        if self.selecao:
            self.pecas.addItem(f"Só a seleção ({len(self.selecao)})", self.selecao)
            self.pecas.setCurrentIndex(1)
        self.agrupar = QComboBox()
        for chave, rotulo in tp.AGRUPAR:
            self.agrupar.addItem(rotulo, chave)
        self.maximo = QSpinBox()
        self.maximo.setRange(30, 100)
        self.maximo.setValue(100)
        self.maximo.setSuffix(" %")
        self.maximo.setToolTip("O maior aproveitamento aceito em qualquer verificação, com a flecha e a esbeltez")
        self.altura = QDoubleSpinBox()
        self.altura.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
        self.altura.setRange(0.0, 250.0)
        self.altura.setDecimals(1)
        self.altura.setSuffix(" cm")
        self.altura.setSpecialValueText("Sem limite")
        self.altura.setToolTip("Maior altura de perfil que a escolha pode usar")
        for c, (rotulo, w, nome) in enumerate((("Peças", self.pecas, "pecas"), ("Agrupamento", self.agrupar, "agrupar"),
                                               ("Aproveitamento máximo", self.maximo, "maximo"), ("Altura máxima do perfil", self.altura, "altura"))):
            w.setObjectName(f"otimizar_{nome}")
            campos.addWidget(QLabel(rotulo), 0, c)
            campos.addWidget(w, 1, c)
        for w, sinal in ((self.pecas, "currentIndexChanged"), (self.agrupar, "currentIndexChanged"), (self.maximo, "valueChanged"),
                         (self.altura, "valueChanged")):
            getattr(w, sinal).connect(lambda *_: self._mostrar(None))
        self.calcular_bt = QPushButton("Calcular")
        self.calcular_bt.setObjectName("otimizarCalcular")
        self.calcular_bt.setDefault(True)
        self.calcular_bt.clicked.connect(lambda *_: self.calcular())
        campos.addWidget(self.calcular_bt, 1, 4)
        campos.setColumnStretch(5, 1)
        coluna.addLayout(campos)

        self.tabela = t = QTableWidget(0, len(COLUNAS))
        t.setObjectName("otimizarTabela")
        t.setHorizontalHeaderLabels(COLUNAS)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.verticalHeader().hide()
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        t.horizontalHeader().setStretchLastSection(True)
        coluna.addWidget(t, 1)
        self.total, self.aviso, nota = QLabel(), QLabel(), QLabel(NOTA)
        self.total.setObjectName("otimizarTotal")
        self.total.setStyleSheet("font-weight:600;")
        self.aviso.setObjectName("otimizarAviso")
        for w in (self.total, self.aviso, nota):
            w.setWordWrap(True)
            coluna.addWidget(w)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        rodape = QHBoxLayout()
        rodape.addStretch(1)
        self.aplicar_bt = QPushButton("Aplicar e processar")
        self.aplicar_bt.setObjectName("otimizarAplicar")
        self.aplicar_bt.setToolTip("Troca os perfis no modelo (Ctrl+Z desfaz) e refaz o processamento global")
        self.aplicar_bt.clicked.connect(lambda *_: self.aplicar())
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.reject)
        rodape.addWidget(self.aplicar_bt)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)
        self._mostrar(None)

    def calcular(self) -> tp.Proposta | None:
        ids, agrupar = self.pecas.currentData(), self.agrupar.currentData()
        limite, altura = self.maximo.value() / 100.0, self.altura.value() / 100.0 or None
        try:
            proposta = sp.executar(lambda aviso: tp.otimizar(self.projeto, self.edificio, agrupar, ids, limite, altura,
                                                             avisar=lambda texto: aviso(0, 0, texto), cancelar=aviso.cancelar),
                                   "Escolhendo os perfis", self, "Otimizar perfis", com_aviso=True, cancelavel=True)
        except tp.Cancelado:
            self._mostrar(None)
            return None
        except Exception as erro:                        # noqa: BLE001 (o pórtico que não monta diz por quê)
            proposta = tp.Proposta(impedimento=f"Não foi possível calcular: {erro}")
        self._mostrar(proposta)
        return proposta

    def aplicar(self) -> bool:
        if self.proposta is None or not self.aplicar_bt.isEnabled() or self._aplicar is None or not self._aplicar(self.proposta.trocas):
            return False
        self.accept()
        return True

    def _mostrar(self, proposta: tp.Proposta | None) -> None:
        self.proposta = proposta
        grupos = proposta.grupos if proposta else []
        self.tabela.setRowCount(len(grupos))
        for r, g in enumerate(grupos):
            textos = (_nomes(g.nomes), g.tipo, g.atual, _pct(g.antes), g.novo if g.muda else "o mesmo", _pct(g.depois), formatar_numero(g.massa_antes, 0),
                      formatar_numero(g.massa_depois, 0), g.motivo[:1].upper() + g.motivo[1:])
            for c, texto in enumerate(textos):
                celula = QTableWidgetItem(texto)
                if c in (3, 5, 6, 7):
                    celula.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if c in (3, 5) and (v := g.antes if c == 3 else g.depois) is not None:
                    celula.setForeground(QColor(CORES.vermelho if v > 1.0 + 1e-6 else CORES.verde_ok))
                if c == 4 and g.muda:
                    fonte = celula.font()
                    fonte.setBold(True)
                    celula.setFont(fonte)
                celula.setToolTip(", ".join(g.nomes) if c == 0 else texto)
                self.tabela.setItem(r, c, celula)
        mudam = sum(g.muda for g in grupos)
        if proposta is None:
            self.total.setText("Clique em Calcular para ver a proposta. Nada muda no modelo até Aplicar.")
        elif grupos:
            a, d = sum(g.massa_antes for g in grupos), sum(g.massa_depois for g in grupos)
            delta = f" ({'+' if d > a else '−'}{formatar_numero(abs(d - a) / a * 100, 0)} %)" if a and round(d) != round(a) else ""
            self.total.setText(f"Massa de aço: {formatar_numero(a, 0)} kg agora, {formatar_numero(d, 0)} kg na proposta{delta}."
                               if mudam else "Os perfis de agora já são os mais leves que atendem.")
            if not mudam and any(g.motivo for g in grupos):
                self.total.setText("Nenhuma troca a propor: veja a observação de cada linha.")
        else:
            self.total.setText("")
        self.aviso.setText("\n".join([t for t in (proposta.impedimento, *proposta.avisos) if t] if proposta else []))
        self.aviso.setVisible(bool(self.aviso.text()))
        pintar(self.aviso, lambda: f"color:{CORES.vermelho if self.proposta and self.proposta.impedimento else CORES.ambar};")
        self.aplicar_bt.setEnabled(bool(mudam) and not proposta.impedimento)
